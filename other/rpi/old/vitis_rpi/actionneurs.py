# -*- coding: utf-8 -*-
"""
actionneurs.py : entrées (anti-rebond, polarité par capteur), puissance (contact
de KM1), surveillance des MCP, mandrin, coupe, défauts matériels.

Écrit par la tâche N6 (11/12/2026). Logique : rpi/LOGIQUE.md (§ 2, § 5.5, § 5.6,
§ 5.8, § 7, § 7.1, § 7.2). Inspiré (sans copie) de Vitis-Optima/indus_V3/libs/
entrees.py (anti-rebond par temps de stabilité, première lecture sans front)
et de config.py de la V3 (l. 98-102 : relecture des MCP ; l. 443-450 : temps des EV).

Deux classes :
  - Entrees : le fil des entrées. Lit les MCP à FREQUENCE_LECTURE_ENTREES_HZ,
    filtre chaque entrée (anti-rebond), envoie les changements (EVT CAPTEUR,
    PUISSANCE), relit la configuration des MCP, signale les défauts matériels
    (E12 puissance perdue, E22 deux fins de course au repos, E30 bus I2C / MCP).
    Sur coupure de puissance ou E30 : drapeau d'arrêt commun posé tout de suite.
  - Actionneurs : les deux électrovannes (mandrin, coupe). Vérifications avant
    ACK (Refus), séquences des ordres 5, 6, 7, relais à 0 sur coupure ou défaut.

Ce module ne connaît ni le réseau ni les numéros d'ordre. L'exécuteur (N7)
branche les rappels `evenement` et `defaut` et traduit les ErreurAxe en ERR.
Les erreurs sont celles de axes.py (ErreurAxe, Refus, MouvementArrete) : une
seule famille d'exceptions pour l'exécuteur.

[H] La surveillance des galets PENDANT un mouvement reste dans axes.py (lecture
directe, CAPTEUR_LECTURES_ARRET lectures brutes, arrêt sans attendre
l'anti-rebond, comme la V3). Ce fil-ci sert à l'état au repos, aux événements,
à la puissance et à la santé du bus. Le bus est partagé sous verrou (materiel.py).

Pas de capteur sur le mandrin ni sur la lame : leur état est celui commandé,
retenu à la fin du temps de manœuvre (V3 : l'état ne change qu'à la fin de l'action).
"""

from __future__ import annotations

import threading
import time
from typing import Callable

from vitis_rpi import config as cfg
from vitis_rpi import journal
from vitis_rpi.axes import ErreurAxe, MouvementArrete, Refus, _nombre
from vitis_rpi.materiel import PORTS, bit_de

_log = journal.obtenir("actionneurs")

# États du mandrin et de la lame (P § 7).
SERRE, DESSERRE, INCONNU = "serre", "desserre", "inconnu"
HAUTE, BASSE = "haute", "basse"

ENTREE_KM1 = "km1"     # nom interne de l'entrée du contact de KM1


# ═══════════════════════════════════════════════════════════════════════════
#  ANTI-REBOND
# ═══════════════════════════════════════════════════════════════════════════

class FiltreAntiRebond:
    """Anti-rebond par temps de stabilité, non bloquant.

    `stable` ne change qu'après `delai_s` sans changement de la valeur brute.
    La première lecture devient l'état stable, sans changement signalé (un
    galet déjà actionné au démarrage n'est pas un événement).
    """

    def __init__(self, delai_s: float) -> None:
        self.delai_s = delai_s
        self.brut: bool | None = None
        self.stable: bool | None = None
        self._depuis = 0.0

    def maj(self, valeur: bool, maintenant: float) -> bool:
        """Nouvelle lecture brute. Renvoie True si `stable` vient de changer."""
        if self.stable is None:
            self.brut = self.stable = valeur
            self._depuis = maintenant
            return False
        if valeur != self.brut:
            self.brut = valeur
            self._depuis = maintenant
        if valeur != self.stable and maintenant - self._depuis >= self.delai_s:
            self.stable = valeur
            return True
        return False


def _description_entrees() -> dict[str, tuple[dict, float]]:
    """{nom: (entrée de config.py avec 'contact', délai d'anti-rebond)}, KM1 compris s'il est câblé."""
    entrees = {nom: (dict(e), cfg.ANTI_REBOND_CAPTEUR_S) for nom, e in cfg.CAPTEURS_TRANSLATION.items()}
    if cfg.KM1_CONTACT_PRESENT:
        entrees[ENTREE_KM1] = (dict(cfg.KM1_ENTREE, contact=cfg.KM1_CONTACT), cfg.ANTI_REBOND_KM1_S)
    return entrees


# ═══════════════════════════════════════════════════════════════════════════
#  FIL DES ENTRÉES
# ═══════════════════════════════════════════════════════════════════════════

class Entrees:
    """Lecture des entrées, puissance, santé des MCP.

    Paramètres :
      materiel     : InterfaceMateriel (réel ou simulation), déjà ouvert ;
      arret_commun : drapeau d'arrêt partagé, posé sur coupure de puissance et sur E30 ;
      evenement    : (code, detail) → None ; code "CAPTEUR" ou "PUISSANCE" (P § 4.4) ;
      defaut       : (code, texte) → None ; "E12", "E22", "E30" (LOGIQUE.md § 7) ;
      sur_coupure  : () → None, appelée à la coupure de puissance (Actionneurs.tout_au_repos) ;
      horloge      : () → secondes (tests).
    Les rappels sont appelés depuis le fil des entrées : ils doivent être courts
    (poser dans une file). Une exception dans un rappel est journalisée, le fil continue.
    """

    def __init__(self, materiel, arret_commun: threading.Event | None = None,
                 evenement: Callable[[str, dict], None] | None = None,
                 defaut: Callable[[str, str], None] | None = None,
                 sur_coupure: Callable[[], None] | None = None,
                 horloge: Callable[[], float] = time.monotonic) -> None:
        self.materiel = materiel
        self.arret_commun = arret_commun if arret_commun is not None else threading.Event()
        self._evenement = evenement
        self._defaut = defaut
        self._sur_coupure = sur_coupure
        self._horloge = horloge
        self._entrees = _description_entrees()
        self._filtres = {nom: FiltreAntiRebond(delai) for nom, (_, delai) in self._entrees.items()}
        self._mcp_lus = sorted({e["mcp"] for e, _ in self._entrees.values()})
        self._verrou = threading.Lock()
        self._fil: threading.Thread | None = None
        self._stop = threading.Event()
        # Santé du bus et des MCP.
        self.bus_en_panne = False
        self.lectures = 0
        self.erreurs_lecture = 0
        self._ecarts_consecutifs = {a: 0 for a in materiel.adresses()}
        self.mcp_en_defaut: set[int] = set()
        self._prochaine_relecture = 0.0
        self._deux_fdc_signale = False

    # ═══════════════════════════════════════════════════════════════════════
    #  Lecture de l'état (n'importe quel fil)
    # ═══════════════════════════════════════════════════════════════════════

    def capteurs(self) -> dict[str, bool | None]:
        """État filtré des galets (True = actionné ; None = jamais lu)."""
        with self._verrou:
            return {nom: self._filtres[nom].stable for nom in cfg.CAPTEURS}

    def capteurs_bruts(self) -> dict[str, bool | None]:
        """Dernière lecture brute des galets, sans anti-rebond."""
        with self._verrou:
            return {nom: self._filtres[nom].brut for nom in cfg.CAPTEURS}

    def puissance(self) -> bool | None:
        """True / False selon le contact de KM1 filtré ; None si le contact n'est
        pas câblé (KM1_CONTACT_PRESENT = False) ou pas encore lu (P § 7)."""
        if ENTREE_KM1 not in self._filtres:
            return None
        with self._verrou:
            return self._filtres[ENTREE_KM1].stable

    def causes_presentes(self) -> list[tuple[str, str]]:
        """Causes de défaut encore là, pour ACQUITTER (LOGIQUE.md § 5.8) :
        [(code, texte)], vide si tout est revenu."""
        causes = []
        if self.puissance() is False:
            causes.append(("E12", "puissance toujours absente (contact de KM1 ouvert)"))
        etats = self.capteurs()
        if etats[cfg.CAPTEUR_ORIGINE] and etats[cfg.CAPTEUR_FIN]:
            causes.append(("E22", "les deux fins de course sont actionnés"))
        if self.bus_en_panne:
            causes.append(("E30", "bus I2C toujours en erreur"))
        if self.mcp_en_defaut:
            liste = ", ".join(f"0x{a:02X}" for a in sorted(self.mcp_en_defaut))
            causes.append(("E30", f"configuration des MCP pas encore relue sans écart ({liste})"))
        return causes

    def lire_capteurs_frais(self) -> dict[str, bool]:
        """Lecture directe des galets (une transaction par MCP), sans anti-rebond.
        Même résultat que axes.lire_capteurs_bruts ; lève OSError."""
        ports = {a: self.materiel.lire_ports(a) for a in self._mcp_lus}
        return {nom: self._actionne(self._entrees[nom][0], ports) for nom in cfg.CAPTEURS}

    # ═══════════════════════════════════════════════════════════════════════
    #  Un tour de lecture (appelé par le fil, ou directement par les tests)
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def _actionne(entree: dict, ports: dict[int, tuple[int, int]]) -> bool:
        niveau = bit_de(ports[entree["mcp"]][PORTS[entree["port"]]], entree["bit"])
        return niveau == cfg.niveau_actionne(entree["contact"])

    def lire_une_fois(self, maintenant: float | None = None) -> bool:
        """Lit toutes les entrées, met à jour les filtres, signale les changements.
        Renvoie False si le bus n'a pas répondu."""
        t = self._horloge() if maintenant is None else maintenant
        try:
            ports = {a: self.materiel.lire_ports(a) for a in self._mcp_lus}
        except OSError as erreur:
            self.erreurs_lecture += 1
            if not self.bus_en_panne:
                self.bus_en_panne = True
                self.arret_commun.set()
                _log.error("lecture des entrées impossible : %s", erreur)
                self._signaler_defaut("E30", f"lecture des entrées impossible : {erreur}")
            return False
        if self.bus_en_panne:
            self.bus_en_panne = False
            _log.warning("bus I2C relu sans erreur après une panne")
        self.lectures += 1
        changements = []
        with self._verrou:
            for nom, (entree, _) in self._entrees.items():
                if self._filtres[nom].maj(self._actionne(entree, ports), t):
                    changements.append((nom, self._filtres[nom].stable))
            deux_fdc = bool(self._filtres[cfg.CAPTEUR_ORIGINE].stable and self._filtres[cfg.CAPTEUR_FIN].stable)
        for nom, valeur in changements:
            if nom == ENTREE_KM1:
                self._puissance_changee(valeur)
            else:
                _log.info("capteur %s : %s", nom, "actionné" if valeur else "relâché")
                self._signaler_evenement("CAPTEUR", {"capteur": nom, "actionne": valeur})
        # Deux fins de course ensemble, même au repos : incohérent (E22), signalé une fois.
        if deux_fdc and not self._deux_fdc_signale:
            self._deux_fdc_signale = True
            self._signaler_defaut("E22", "les deux fins de course sont actionnés")
        elif not deux_fdc:
            self._deux_fdc_signale = False
        return True

    def _puissance_changee(self, presente: bool) -> None:
        if presente:
            _log.warning("puissance revenue (contact de KM1 fermé)")
            self._signaler_evenement("PUISSANCE", {"presente": True})
            return
        # Coupure : arrêt du mouvement tout de suite, EV au repos (LOGIQUE.md § 7.1).
        self.arret_commun.set()
        _log.error("puissance coupée (contact de KM1 ouvert) : arrêt, relais à 0")
        if self._sur_coupure is not None:
            try:
                self._sur_coupure()
            except Exception:                       # noqa: BLE001 : le fil ne doit pas mourir
                _log.exception("rappel de coupure de puissance en erreur")
        self._signaler_evenement("PUISSANCE", {"presente": False})
        self._signaler_defaut("E12", "puissance coupée (contact de KM1 ouvert)")

    # ═══════════════════════════════════════════════════════════════════════
    #  Relecture de la configuration des MCP (V3 l. 98-102)
    # ═══════════════════════════════════════════════════════════════════════

    def relire_config_mcp(self) -> None:
        """Relit IODIR, GPPU et latchs des trois MCP. Un écart : reconfiguration et
        avertissement ; deux relectures fausses de suite sur le même MCP : E30.
        Une relecture juste remet son compteur à 0 (et lève son défaut)."""
        for adresse in self.materiel.adresses():
            try:
                ecarts = self.materiel.ecarts_config(adresse)
            except OSError as erreur:
                # La lecture des entrées signale déjà le bus en panne ; ici on journalise seulement.
                _log.error("relecture du MCP 0x%02X impossible : %s", adresse, erreur)
                continue
            if not ecarts:
                self._ecarts_consecutifs[adresse] = 0
                if adresse in self.mcp_en_defaut:
                    self.mcp_en_defaut.discard(adresse)
                    _log.warning("MCP 0x%02X relu sans écart", adresse)
                continue
            self._ecarts_consecutifs[adresse] += 1
            _log.warning("MCP 0x%02X déconfiguré (%s) : reconfiguration", adresse, "; ".join(ecarts))
            try:
                self.materiel.reconfigurer(adresse)
            except OSError as erreur:
                _log.error("reconfiguration du MCP 0x%02X impossible : %s", adresse, erreur)
            if self._ecarts_consecutifs[adresse] >= 2 and adresse not in self.mcp_en_defaut:
                self.mcp_en_defaut.add(adresse)
                self.arret_commun.set()
                self._signaler_defaut("E30", f"MCP 0x{adresse:02X} déconfiguré deux fois de suite")

    # ═══════════════════════════════════════════════════════════════════════
    #  Fil
    # ═══════════════════════════════════════════════════════════════════════

    def demarrer(self) -> None:
        """Première lecture (état initial sans événement), puis le fil."""
        if self._fil is not None and self._fil.is_alive():
            return
        self._stop.clear()
        self.lire_une_fois()
        self._prochaine_relecture = self._horloge() + cfg.RELECTURE_CONFIG_MCP_PERIODE_S
        self._fil = threading.Thread(target=self._boucle, name="entrees", daemon=True)
        self._fil.start()

    def arreter(self) -> bool:
        """Arrête le fil. Renvoie False s'il ne s'est pas arrêté à temps."""
        self._stop.set()
        fil = self._fil
        if fil is None:
            return True
        fil.join(timeout=max(1.0, 10 * cfg.ARRET_THREAD_MAX_S))
        return not fil.is_alive()

    @property
    def en_marche(self) -> bool:
        return self._fil is not None and self._fil.is_alive()

    def _boucle(self) -> None:
        periode = 1.0 / cfg.FREQUENCE_LECTURE_ENTREES_HZ
        prochaine = time.monotonic()
        while not self._stop.is_set():
            try:
                self.lire_une_fois()
                if self._horloge() >= self._prochaine_relecture:
                    self._prochaine_relecture = self._horloge() + cfg.RELECTURE_CONFIG_MCP_PERIODE_S
                    self.relire_config_mcp()
            except Exception as erreur:              # noqa: BLE001 : le fil ne doit pas mourir
                _log.exception("fil des entrées : erreur inattendue")
                self.arret_commun.set()
                self._signaler_defaut("E31", f"fil des entrées : {erreur!r}")
                self._stop.wait(0.1)
            # Cadence fixe ; en retard (bus lent), on repart de maintenant (pas de rafale).
            prochaine += periode
            attente = prochaine - time.monotonic()
            if attente > 0:
                self._stop.wait(attente)
            else:
                prochaine = time.monotonic()

    # ── Rappels protégés
    def _signaler_evenement(self, code: str, detail: dict) -> None:
        if self._evenement is not None:
            try:
                self._evenement(code, detail)
            except Exception:                        # noqa: BLE001
                _log.exception("rappel d'événement %s en erreur", code)

    def _signaler_defaut(self, code: str, texte: str) -> None:
        if self._defaut is not None:
            try:
                self._defaut(code, texte)
            except Exception:                        # noqa: BLE001
                _log.exception("rappel de défaut %s en erreur", code)


# ═══════════════════════════════════════════════════════════════════════════
#  ÉLECTROVANNES : MANDRIN ET COUPE
# ═══════════════════════════════════════════════════════════════════════════

class Actionneurs:
    """Mandrin (ordres 5, 6) et coupe (ordre 7). Une action à la fois.

    Paramètres :
      materiel          : InterfaceMateriel, déjà ouvert (relais à 0 = état sûr) ;
      arret_commun      : drapeau d'arrêt partagé (ARRET, défaut, chien de garde) ;
      puissance         : () → True / False / None (Entrees.puissance) ;
      axes_en_mouvement : () → bool (jamais d'EV pendant un mouvement, P § 5).
    """

    def __init__(self, materiel, arret_commun: threading.Event | None = None,
                 puissance: Callable[[], bool | None] | None = None,
                 axes_en_mouvement: Callable[[], bool] | None = None) -> None:
        self.materiel = materiel
        self.arret_commun = arret_commun if arret_commun is not None else threading.Event()
        self._puissance = puissance or (lambda: None)
        self._axes_en_mouvement = axes_en_mouvement or (lambda: False)
        self._verrou_action = threading.Lock()    # une action d'EV à la fois
        self._verrou_etat = threading.RLock()     # relais + état, entre fils
        # Relais à 0 à l'ouverture du matériel : mandrin desserré, lame haute.
        self._mandrin = DESSERRE
        self._lame = HAUTE

    # ── État (n'importe quel fil)
    @property
    def mandrin(self) -> str:
        return self._mandrin

    @property
    def lame(self) -> str:
        return self._lame

    @property
    def en_action(self) -> bool:
        return self._verrou_action.locked()

    def etat(self) -> dict:
        """Champs de l'état du protocole (P § 7) qui viennent des EV."""
        return {"mandrin": self._mandrin, "lame": self._lame}

    # ═══════════════════════════════════════════════════════════════════════
    #  Vérifications avant ACK (rien ne bouge)
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def _duree(nom: str, valeur, defaut: float, nulle_permise: bool) -> float:
        d = defaut if valeur is None else _nombre(nom, valeur)
        bas_ok = d >= 0 if nulle_permise else d > 0
        if not bas_ok or d > cfg.DUREE_EV_MAX_S:
            borne = "[0" if nulle_permise else "]0"
            raise Refus("E03", f"{nom} = {d} : attendu dans {borne}, {cfg.DUREE_EV_MAX_S}]")
        return d

    def _verifier_commun(self, puissance_requise: bool) -> None:
        if self.en_action:
            raise Refus("E04", "une action d'électrovanne est en cours")
        if self._axes_en_mouvement():
            raise Refus("E04", "un axe est en mouvement")
        if puissance_requise and self._puissance() is False:
            raise Refus("E12", "puissance absente (contact de KM1 ouvert)")

    def verifier_serrer(self, duree_s=None) -> float:
        """Ordre 5. Renvoie la durée utilisée. Lève Refus (E03, E04, E12)."""
        self._verifier_commun(puissance_requise=True)
        return self._duree("duree_s", duree_s, cfg.TEMPS_MANOEUVRE_MANDRIN_S, nulle_permise=False)

    def verifier_desserrer(self, duree_s=None) -> float:
        """Ordre 6. Desserrer est le sens sûr : permis sans puissance (LOGIQUE.md § 5.5)."""
        self._verifier_commun(puissance_requise=False)
        return self._duree("duree_s", duree_s, cfg.TEMPS_MANOEUVRE_MANDRIN_S, nulle_permise=False)

    def verifier_coupe(self, attente_avant_s=None, duree_coupe_s=None, attente_apres_s=None) -> dict:
        """Ordre 7. Renvoie les durées utilisées. Lève Refus (E03, E04, E12, E13)."""
        self._verifier_commun(puissance_requise=True)
        if self._mandrin != SERRE:
            raise Refus("E13", f"mandrin {self._mandrin} : coupe refusée")
        return {
            "attente_avant_s": self._duree("attente_avant_s", attente_avant_s, cfg.TEMPS_AVANT_COUPE_S, True),
            "duree_coupe_s": self._duree("duree_coupe_s", duree_coupe_s, cfg.TEMPS_COUPE_S, False),
            "attente_apres_s": self._duree("attente_apres_s", attente_apres_s, cfg.TEMPS_APRES_COUPE_S, True),
        }

    @staticmethod
    def duree_estimee_coupe(durees: dict) -> float:
        return durees["attente_avant_s"] + durees["duree_coupe_s"] + durees["attente_apres_s"]

    # ═══════════════════════════════════════════════════════════════════════
    #  Ordres
    # ═══════════════════════════════════════════════════════════════════════

    def serrer(self, duree_s=None) -> dict:
        """Ordre 5 : relais du mandrin à 1, `inconnu` pendant la manœuvre, puis `serre`."""
        duree = self.verifier_serrer(duree_s)
        return self._manoeuvre_mandrin(1, duree, SERRE)

    def desserrer(self, duree_s=None) -> dict:
        """Ordre 6 : relais du mandrin à 0, `inconnu` pendant la manœuvre, puis `desserre`."""
        duree = self.verifier_desserrer(duree_s)
        return self._manoeuvre_mandrin(0, duree, DESSERRE)

    def coupe(self, attente_avant_s=None, duree_coupe_s=None, attente_apres_s=None) -> dict:
        """Ordre 7 (V3 l. 442-445) : attente, relais de coupe à 1 (`lame: basse`),
        relais à 0, attente, `lame: haute`. ARRET, coupure ou défaut pendant la
        séquence : relais de coupe à 0 tout de suite (LOGIQUE.md § 5.6)."""
        durees = self.verifier_coupe(attente_avant_s, duree_coupe_s, attente_apres_s)
        with self._action():
            debut = time.monotonic()
            self._attendre(durees["attente_avant_s"], puissance_requise=True)
            try:
                with self._verrou_etat:
                    self._ecrire_relais(cfg.EV_COUPE, 1)
                    self._lame = BASSE
                self._attendre(durees["duree_coupe_s"], puissance_requise=True)
            finally:
                # Toujours remonter la lame, quelle que soit la sortie (ARRET, E12, exception).
                self._remonter_lame()
            self._attendre(durees["attente_apres_s"], puissance_requise=False)
            return {"lame": self._lame, "duree_s": time.monotonic() - debut, **durees}

    def tout_au_repos(self) -> bool:
        """Relais des deux EV à 0 : mandrin desserré, lame haute (coupure de
        puissance, défaut E30 / E31, arrêt du programme). Ne lève jamais.
        Renvoie False si une écriture a échoué."""
        ok = True
        with self._verrou_etat:
            for nom in (cfg.EV_COUPE, cfg.EV_MANDRIN):
                try:
                    self.materiel.ecrire_relais(cfg.EV_BIT[nom], 0)
                except (OSError, ValueError) as erreur:
                    ok = False
                    _log.error("relais %s non remis à 0 : %s", nom, erreur)
            if ok:
                self._mandrin, self._lame = DESSERRE, HAUTE
            else:
                self._mandrin = INCONNU
        return ok

    # ═══════════════════════════════════════════════════════════════════════
    #  Interne
    # ═══════════════════════════════════════════════════════════════════════

    def _action(self):
        """Contexte « une action à la fois »."""
        actionneurs = self

        class _Contexte:
            def __enter__(self_):
                if not actionneurs._verrou_action.acquire(blocking=False):
                    raise Refus("E04", "une action d'électrovanne est en cours")
                return self_

            def __exit__(self_, *exc):
                actionneurs._verrou_action.release()
                return False

        return _Contexte()

    def _manoeuvre_mandrin(self, niveau: int, duree: float, etat_final: str) -> dict:
        with self._action():
            debut = time.monotonic()
            with self._verrou_etat:
                self._ecrire_relais(cfg.EV_MANDRIN, niveau)
                self._mandrin = INCONNU
            try:
                # Desserrer reste permis sans puissance (bobine coupée = desserré).
                self._attendre(duree, puissance_requise=(niveau == 1))
            except MouvementArrete:
                # ARRET : EV inchangées (P § 5) ; mors peut-être pas au bout : état inconnu [H].
                _log.warning("manœuvre du mandrin interrompue : mandrin inconnu, relais inchangé")
                raise
            with self._verrou_etat:
                self._mandrin = etat_final
            return {"mandrin": etat_final, "duree_s": time.monotonic() - debut}

    def _ecrire_relais(self, nom: str, niveau: int) -> None:
        try:
            self.materiel.ecrire_relais(cfg.EV_BIT[nom], niveau)
        except OSError as erreur:
            self.tout_au_repos()
            raise ErreurAxe("E30", f"relais {nom} non écrit : {erreur}") from None

    def _remonter_lame(self) -> None:
        with self._verrou_etat:
            try:
                self.materiel.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 0)
                # Pas de capteur de lame : relais coupé = lame qui remonte (bobine unique, D 09/12).
                self._lame = HAUTE
            except OSError as erreur:
                _log.error("relais de coupe non remis à 0 : %s", erreur)
                self.tout_au_repos()
                raise ErreurAxe("E30", f"relais de coupe non remis à 0 : {erreur}") from None

    def _attendre(self, duree: float, puissance_requise: bool) -> None:
        """Attente interruptible : ARRET (drapeau) → MouvementArrete ; coupure de
        puissance → ErreurAxe E12 (relais à 0). Regarde le drapeau au moins toutes
        les ATTENTE_MAX_SANS_CONTROLE_S."""
        fin = time.monotonic() + duree
        while True:
            if self.arret_commun.is_set():
                raise MouvementArrete("action d'électrovanne arrêtée")
            if puissance_requise and self._puissance() is False:
                self.tout_au_repos()
                raise ErreurAxe("E12", "puissance perdue pendant l'action d'électrovanne")
            reste = fin - time.monotonic()
            if reste <= 0:
                return
            self.arret_commun.wait(min(reste, cfg.ATTENTE_MAX_SANS_CONTROLE_S))
