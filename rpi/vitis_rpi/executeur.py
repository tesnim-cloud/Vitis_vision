# -*- coding: utf-8 -*-
"""
executeur.py : service d'ordres. Ordres 0 à 10 de rpi/PROTOCOLE.md, un à la fois,
vérifiés avant ACK, ARRET prioritaire, id déjà reçu jamais refait, défauts,
enregistrement en base de chaque ordre.

Écrit par la tâche N7 (11/12/2026, rattrapage par la session N6).
Logique : rpi/LOGIQUE.md (§ 3, § 5, § 6, § 7).

Place dans le programme (P § 12) : couche « service d'ordres », entre le
pilotage technique (axes.py, actionneurs.py) et le transport (serveur.py, N8).
Ce module ne connaît pas TCP : il reçoit des messages déjà décodés (dict) et
envoie ses réponses par `envoyer(message: dict)`, une fonction sûre entre fils
fournie par le serveur (une file de sortie).

Fils :
  - le fil réseau appelle `soumettre(message, session)` : réponses immédiates
    (ETAT, ARRET, id déjà reçu, E04 occupé, E14 en défaut, format) ; les autres
    ordres partent dans la file de l'exécuteur ;
  - le fil « executeur » vérifie (Refus → ERR sans ACK), envoie ACK, exécute,
    attend la stabilisation, envoie DONE ou ERR, enregistre la fin en base ;
  - le fil des entrées (actionneurs.Entrees) appelle `signaler_defaut` et
    `signaler_evenement`.

Choix [H] de la tâche N7 :
  - pas d'ACK pour les ordres immédiats 0 (ETAT) et 8 (ARRET) : DONE tout de
    suite (LOGIQUE.md § 5.1, § 5.7). ACK pour tous les autres ordres acceptés ;
  - le drapeau d'arrêt commun est remis à zéro quand un ordre est ACCEPTÉ dans
    la file (fil réseau), pas quand il commence : un ARRET reçu juste après
    n'est jamais perdu ;
  - un ordre arrêté finit en E23 (ARRET), E24 (chien de garde) ou avec le code
    du défaut qui a posé le drapeau (E12, E30…) ;
  - base indisponible à la réception d'un ordre : ordre refusé (E31), car la
    protection « id déjà reçu » (P § 6.3) en dépend. ETAT reste toujours servi.
"""

from __future__ import annotations

import math
import queue
import threading
import time
from datetime import datetime
from typing import Any, Callable

from vitis_rpi import base as base_mod
from vitis_rpi import config as cfg
from vitis_rpi import journal
from vitis_rpi.actionneurs import Actionneurs, Entrees
from vitis_rpi.axes import Axes, ErreurAxe, MouvementArrete, Refus, _nombre

_log = journal.obtenir("executeur")

# Numéros des ordres (P § 5).
ETAT, ORIGINE, TRANSLATION_ABS, TRANSLATION_REL, ROTATION_REL = 0, 1, 2, 3, 4
MANDRIN_SERRER, MANDRIN_DESSERRER, COUPE, ARRET, ACQUITTER, ZERO_ROTATION = 5, 6, 7, 8, 9, 10
NOMS_ORDRES = {ETAT: "ETAT", ORIGINE: "ORIGINE", TRANSLATION_ABS: "TRANSLATION_ABS",
               TRANSLATION_REL: "TRANSLATION_REL", ROTATION_REL: "ROTATION_REL",
               MANDRIN_SERRER: "MANDRIN_SERRER", MANDRIN_DESSERRER: "MANDRIN_DESSERRER",
               COUPE: "COUPE", ARRET: "ARRET", ACQUITTER: "ACQUITTER", ZERO_ROTATION: "ZERO_ROTATION"}

# Paramètres permis par ordre (P § 5) ; tout autre paramètre → E03.
PARAMETRES = {
    ETAT: (), ARRET: (), ACQUITTER: (), ZERO_ROTATION: (),
    ORIGINE: ("vitesse_mm_s",),
    TRANSLATION_ABS: ("position_mm", "vitesse_mm_s", "stabilisation_s"),
    TRANSLATION_REL: ("distance_mm", "vitesse_mm_s", "stabilisation_s"),
    ROTATION_REL: ("angle_deg", "vitesse_deg_s", "stabilisation_s"),
    MANDRIN_SERRER: ("duree_s",), MANDRIN_DESSERRER: ("duree_s",),
    COUPE: ("attente_avant_s", "duree_coupe_s", "attente_apres_s"),
}
OBLIGATOIRES = {TRANSLATION_ABS: ("position_mm",), TRANSLATION_REL: ("distance_mm",),
                ROTATION_REL: ("angle_deg",)}
# Ordres permis en défaut (P § 6.4) et pendant un autre ordre (P § 6.1).
PERMIS_EN_DEFAUT = (ETAT, ARRET, ACQUITTER)
IMMEDIATS = (ETAT, ARRET)

# Modes (P § 7).
DEMARRAGE, PRET, OCCUPE, DEFAUT = "DEMARRAGE", "PRET", "OCCUPE", "DEFAUT"

# Défauts qui rendent la position de translation douteuse (LOGIQUE.md § 7).
DEFAUTS_ORIGINE_PERDUE = ("E12", "E20", "E21", "E22", "E30", "E31")


class _RegistreMemoire:
    """Remplace la base quand il n'y en a pas (essais, tests) : mêmes méthodes,
    en mémoire seulement. La protection « id déjà reçu » reste assurée."""

    def __init__(self) -> None:
        self._ordres: dict[tuple, dict] = {}
        self._verrou = threading.Lock()

    def nouvel_ordre(self, session, id_ordre, ordre, parametres, **_):
        with self._verrou:
            cle = (session, id_ordre)
            if cle in self._ordres:
                raise base_mod.IdDejaRecu(dict(self._ordres[cle]))
            self._ordres[cle] = {"session": session, "id_ordre": id_ordre, "ordre": ordre,
                                 "statut": base_mod.STATUT_RECU, "ack": None, "reponse": None}
            return len(self._ordres)

    def ordre_accepte(self, session, id_ordre, ack):
        with self._verrou:
            self._ordres[(session, id_ordre)].update(statut=base_mod.STATUT_EN_COURS, ack=ack)

    def ordre_termine(self, session, id_ordre, reponse, **_):
        with self._verrou:
            self._ordres[(session, id_ordre)].update(statut=reponse["type"], reponse=reponse)

    def retrouver_ordre(self, session, id_ordre):
        with self._verrou:
            o = self._ordres.get((session, id_ordre))
            return None if o is None else dict(o)

    def enregistrer_session(self, *_, **__):
        pass

    def ajouter_evenement(self, *_, **__):
        pass

    def ajouter_mesure(self, *_, **__):
        pass


class Executeur:
    """Service d'ordres. Construit et relie les couches techniques.

    Paramètres :
      materiel        : InterfaceMateriel (réel ou simulation), déjà ouvert ;
      envoyer         : (message: dict) → None, sûr entre fils (file du serveur) ;
      base            : base.Base ouverte, ou None (registre en mémoire) ;
      bilan_demarrage : base.BilanDemarrage (passe rapide de la 1re origine) ;
      enregistrer_etat: transmis à Axes (défaut : base.ecrire_etat) ;
      methode         : méthode d'impulsions (essais, tests).
    """

    def __init__(self, materiel, envoyer: Callable[[dict], None] | None = None,
                 base: base_mod.Base | None = None,
                 bilan_demarrage: base_mod.BilanDemarrage | None = None,
                 enregistrer_etat: Callable | None = None, methode: str | None = None) -> None:
        self.materiel = materiel
        self._envoyer = envoyer or (lambda _m: None)
        self.base = base if base is not None else _RegistreMemoire()
        self.arret_commun = threading.Event()
        self.entrees = Entrees(materiel, self.arret_commun, evenement=self.signaler_evenement,
                               defaut=self.signaler_defaut, sur_coupure=self._sur_coupure)
        self.axes = Axes(materiel, self.arret_commun, puissance=self.entrees.puissance,
                         enregistrer_etat=enregistrer_etat, progression=self._progression,
                         bilan_demarrage=bilan_demarrage, methode=methode)
        self.actionneurs = Actionneurs(materiel, self.arret_commun, puissance=self.entrees.puissance,
                                       axes_en_mouvement=lambda: self.axes.en_mouvement)
        self._verrou = threading.RLock()
        self._file: queue.Queue = queue.Queue()
        self._fil: threading.Thread | None = None
        self._mode = DEMARRAGE
        self._defauts: list[dict] = []
        self._ordre_en_cours: dict | None = None
        self._cause_arret: str | None = None
        self.liaison_ok = True
        self.heure_source = "aucune"     # "internet", "pc", "aucune" (réglé par main / serveur)
        self.session: str | None = None

    # ═══════════════════════════════════════════════════════════════════════
    #  Cycle de vie
    # ═══════════════════════════════════════════════════════════════════════

    def demarrer(self) -> None:
        """Fil des entrées puis fil exécuteur ; mode PRET (LOGIQUE.md § 8)."""
        self.entrees.demarrer()
        self._fil = threading.Thread(target=self._boucle, name="executeur", daemon=True)
        self._fil.start()
        with self._verrou:
            if self._mode == DEMARRAGE:
                self._mode = DEFAUT if self._defauts else PRET
        if cfg.KM1_CONTACT_PRESENT is False:
            _log.warning("contact de KM1 absent : la RPi ne voit pas l'AU (puissance = null). "
                         "Refaire l'origine après tout AU.")

    def arreter(self, delai_s: float = 5.0) -> bool:
        """Arrête l'ordre en cours et les fils. La mise en sécurité des sorties
        reste à faire par main (materiel.fermer). Renvoie False si un fil reste."""
        self.arret_commun.set()
        with self._verrou:
            self._cause_arret = self._cause_arret or "E23"
        self._file.put(None)
        ok = True
        if self._fil is not None:
            self._fil.join(delai_s)
            ok = not self._fil.is_alive()
        return self.entrees.arreter() and ok

    # ═══════════════════════════════════════════════════════════════════════
    #  État (P § 7)
    # ═══════════════════════════════════════════════════════════════════════

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def defauts(self) -> list[dict]:
        with self._verrou:
            return [dict(d) for d in self._defauts]

    def etat(self) -> dict:
        axes = self.axes.etat()
        with self._verrou:
            en_cours = None if self._ordre_en_cours is None else {
                k: self._ordre_en_cours[k] for k in ("id", "ordre", "debut")}
            defauts = [{"code": d["code"], "texte": d["texte"]} for d in self._defauts]
            mode = self._mode
        return {
            "mode": mode,
            "puissance": self.entrees.puissance(),
            "origine_faite": axes["origine_faite"],
            "position_mm": _arrondi(axes["position_mm"]),
            "position_douteuse": axes["position_douteuse"],
            "course_mm": axes["course_mm"],
            "angle_deg": _arrondi(axes["angle_deg"]),
            **self.actionneurs.etat(),
            "capteurs": self.entrees.capteurs(),
            "ordre_en_cours": en_cours,
            "defauts": defauts,
            "heure_rpi": base_mod.maintenant_iso(),
            "heure_source": self.heure_source,
        }

    # ═══════════════════════════════════════════════════════════════════════
    #  Liaison (appelé par le serveur, N8)
    # ═══════════════════════════════════════════════════════════════════════

    def nouvelle_session(self, session: str, heure_pc: str | None = None,
                         ecart_s: float | None = None) -> None:
        """HELLO reçu (P § 4.1) : session enregistrée ; liaison rétablie."""
        self.session = session
        self.liaison_ok = True
        try:
            self.base.enregistrer_session(session, heure_pc=heure_pc, ecart_s=ecart_s)
        except base_mod.ErreurBase as erreur:
            _log.error("session non enregistrée : %s", erreur)

    def liaison_perdue(self, raison: str = "plus de message du PC") -> None:
        """Chien de garde (P § 4.5) : arrêt du mouvement, défaut E24. Les EV ne
        changent pas (une coupe en cours remonte sa lame : actionneurs.py)."""
        self.liaison_ok = False
        self._lever_arret("E24")
        self.signaler_defaut("E24", f"liaison perdue : {raison}")

    # ═══════════════════════════════════════════════════════════════════════
    #  Réception d'un ordre (fil réseau)
    # ═══════════════════════════════════════════════════════════════════════

    def soumettre(self, message: Any, session: str | None = None) -> None:
        """Un message {"type": "ORDRE", ...} décodé. Répond tout de suite si
        l'ordre est immédiat ou refusé d'emblée, sinon le met en file."""
        session = session if session is not None else (self.session or "")
        id_ordre, ordre, params, erreur = _lire_ordre(message)
        if erreur is not None:
            code, texte = erreur
            self._repondre_err_sans_base(id_ordre, ordre, code, texte)
            return

        # ARRET : le mouvement s'arrête AVANT toute écriture en base. Une base en
        # panne ou un id déjà reçu (ARRET renvoyé) ne doit jamais le retarder (revue N10).
        if ordre == ARRET:
            self._lever_arret("E23")

        # Enregistrement AVANT tout (P § 1.7) ; id déjà reçu → jamais refait (P § 6.3).
        try:
            self.base.nouvel_ordre(session, id_ordre, ordre, params,
                                   position_mm=self.axes.position_mm(), angle_deg=self.axes.angle_deg(),
                                   capteurs=self.entrees.capteurs())
        except base_mod.IdDejaRecu as deja:
            self._renvoyer(deja.enregistrement, id_ordre, ordre)
            return
        except base_mod.ErreurBase as erreur_base:
            _log.error("ordre %s non enregistré : %s", id_ordre, erreur_base)
            if ordre == ETAT:
                self._envoyer_final(None, id_ordre, ordre, self._done(id_ordre, ordre, self.etat()))
            else:
                self._envoyer_final(None, id_ordre, ordre,
                                    self._err(id_ordre, ordre, "E31", f"base indisponible : {erreur_base}"))
            return

        if ordre == ETAT:
            self._terminer(session, id_ordre, ordre, self._done(id_ordre, ordre, self.etat(), time.time()))
            return
        if ordre == ARRET:
            self._arret(session, id_ordre)
            return

        with self._verrou:
            if self._ordre_en_cours is not None:
                refus = ("E04", f"ordre {self._ordre_en_cours['id']} en cours")
            elif self._mode == DEFAUT and ordre not in PERMIS_EN_DEFAUT:
                refus = ("E14", "en défaut : " + ", ".join(d["code"] for d in self._defauts)
                         + " (ordre 9 ACQUITTER)")
            elif self._mode == DEMARRAGE:
                refus = ("E04", "démarrage en cours")
            elif not self.liaison_ok:
                refus = ("E24", "liaison perdue : HELLO puis ordre 9 ACQUITTER")
            elif ordre != ACQUITTER and self.arret_commun.is_set() and self._cause_arret != "E23":
                # Drapeau levé par un défaut pas encore enregistré (E24, E30, E12…) :
                # ne jamais l'effacer en acceptant un ordre (revue N10).
                refus = ("E14", f"défaut en cours ({self._cause_arret or 'entrées'})")
            else:
                refus = None
                # Accepté dans la file : le drapeau d'arrêt d'un ordre précédent est oublié ici.
                self.arret_commun.clear()
                self._cause_arret = None
                self._ordre_en_cours = {"id": id_ordre, "ordre": ordre, "debut": base_mod.maintenant_iso(),
                                        "session": session}
                self._mode = OCCUPE
        if refus is not None:
            self._terminer(session, id_ordre, ordre, self._err(id_ordre, ordre, *refus))
            return
        self._file.put((session, id_ordre, ordre, params))

    def _lever_arret(self, cause: str) -> None:
        """Pose la cause (si aucune) et lève le drapeau d'arrêt commun, sous le verrou."""
        with self._verrou:
            if self._cause_arret is None:
                self._cause_arret = cause
            self.arret_commun.set()

    def _arret(self, session: str, id_ordre: int) -> None:
        """Ordre 8 : toujours accepté, traité tout de suite (LOGIQUE.md § 5.7)."""
        self._lever_arret("E23")
        with self._verrou:
            en_cours = self._ordre_en_cours
        _log.warning("ARRET reçu (ordre en cours : %s)", None if en_cours is None else en_cours["id"])
        self.base.ajouter_evenement("ARRET", {"ordre_en_cours": None if en_cours is None else en_cours["id"]},
                                    session=session)
        self._terminer(session, id_ordre, ARRET, self._done(id_ordre, ARRET, {}, time.time()))

    def _renvoyer(self, enregistrement: dict, id_ordre: int, ordre: int | None) -> None:
        """Ordre renvoyé (P § 6.3) : réponse finale enregistrée, ou ACK s'il est en cours."""
        statut = enregistrement.get("statut")
        _log.info("id %s déjà reçu (statut %s) : pas refait", id_ordre, statut)
        if statut in (base_mod.STATUT_DONE, base_mod.STATUT_ERR) and enregistrement.get("reponse"):
            self._envoyer(enregistrement["reponse"])
        elif statut == base_mod.STATUT_EN_COURS and enregistrement.get("ack"):
            self._envoyer(enregistrement["ack"])
        elif statut == base_mod.STATUT_INTERROMPU:
            self._envoyer(self._err(id_ordre, ordre, "E31",
                                    "ordre interrompu par un arrêt du programme de la RPi : non refait"))
        # Statut « reçu » : l'ACK ou l'ERR va partir, rien à renvoyer.

    # ═══════════════════════════════════════════════════════════════════════
    #  Fil exécuteur
    # ═══════════════════════════════════════════════════════════════════════

    def _boucle(self) -> None:
        while True:
            element = self._file.get()
            if element is None:
                return
            session, id_ordre, ordre, params = element
            try:
                self._executer(session, id_ordre, ordre, params)
            except Exception as erreur:                  # noqa: BLE001 : dernier filet
                _log.exception("exécuteur : erreur inattendue")
                self._fin_ordre()
                self.signaler_defaut("E31", f"exécuteur : {erreur!r}")
                # Une réponse finale par ordre, toujours (P § 4.3, revue N10).
                try:
                    self._terminer(session, id_ordre, ordre,
                                   self._err(id_ordre, ordre, "E31", f"erreur du programme : {erreur!r}"))
                except Exception:                        # noqa: BLE001
                    _log.exception("réponse E31 impossible")

    def _executer(self, session: str, id_ordre: int, ordre: int, params: dict) -> None:
        debut = time.time()
        try:
            utilises, duree_estimee = self._verifier(ordre, params)
        except Refus as refus:
            self._fin_ordre()
            self._terminer(session, id_ordre, ordre, self._err(id_ordre, ordre, refus.code, refus.texte))
            return
        duree_max = round(duree_estimee * cfg.DUREE_MAX_FACTEUR + cfg.DUREE_MAX_MARGE_S, 3)
        if not math.isfinite(duree_max):
            self._fin_ordre()
            self._terminer(session, id_ordre, ordre,
                           self._err(id_ordre, ordre, "E03", "durée estimée infinie (vitesse trop faible)"))
            return
        ack = {"type": "ACK", "id": id_ordre, "ordre": ordre, "params": utilises, "duree_max_s": duree_max}
        try:
            self.base.ordre_accepte(session, id_ordre, ack)
        except base_mod.ErreurBase as erreur:
            _log.error("ACK de l'ordre %s non enregistré : %s", id_ordre, erreur)
        self._envoyer(ack)
        pas = None
        try:
            resultat, pas = self._faire(ordre, utilises, duree_max)
            stabilisation = utilises.get("stabilisation_s", 0.0)
            if stabilisation:
                self._stabiliser(stabilisation)
            reponse = self._done(id_ordre, ordre, resultat, debut)
        except Refus as refus:            # condition changée entre la vérification et l'exécution
            reponse = self._err(id_ordre, ordre, refus.code, refus.texte)
        except MouvementArrete as arret:
            reponse = self._err(id_ordre, ordre, self._code_arret(), arret.texte)
            pas = arret.details.get("pas")
        except ErreurAxe as erreur:
            pas = erreur.details.get("pas")
            if erreur.defaut:
                self.signaler_defaut(erreur.code, erreur.texte, origine_perdue=erreur.origine_perdue)
            reponse = self._err(id_ordre, ordre, erreur.code, erreur.texte)
        except Exception as erreur:                     # noqa: BLE001
            _log.exception("ordre %s : erreur du programme", id_ordre)
            self.arret_commun.set()
            self.actionneurs.tout_au_repos()
            self.signaler_defaut("E31", f"erreur du programme : {erreur!r}", origine_perdue=True)
            reponse = self._err(id_ordre, ordre, "E31", f"erreur du programme : {erreur!r}")
        self._fin_ordre()
        reponse["etat"] = self.etat()
        if reponse["type"] == "DONE":
            reponse["duree_s"] = round(time.time() - debut, 3)
        self._terminer(session, id_ordre, ordre, reponse, pas=pas, etat_deja=True)

    def _verifier(self, ordre: int, p: dict) -> tuple[dict, float]:
        """Paramètres réellement utilisés et durée estimée. Lève Refus (P § 6.2)."""
        a, ev = self.axes, self.actionneurs
        if ordre == ORIGINE:
            v = a.verifier_origine(p.get("vitesse_mm_s"))
            return {"vitesse_mm_s": v}, a.duree_estimee_origine(v)
        if ordre in (TRANSLATION_ABS, TRANSLATION_REL):
            if ordre == TRANSLATION_ABS:
                cible, v = a.verifier_translation_abs(p["position_mm"], p.get("vitesse_mm_s"))
                utilises = {"position_mm": cible}
            else:
                cible, v = a.verifier_translation_rel(p["distance_mm"], p.get("vitesse_mm_s"))
                # Cible absolue non arrondie : elle a été vérifiée dans les limites telle quelle.
                utilises = {"distance_mm": _nombre("distance_mm", p["distance_mm"]), "position_mm": cible}
            s = _stabilisation(p.get("stabilisation_s"))
            utilises.update(vitesse_mm_s=v, stabilisation_s=s)
            return utilises, a.duree_estimee_translation(cible, v) + s
        if ordre == ROTATION_REL:
            angle, v = a.verifier_rotation(p["angle_deg"], p.get("vitesse_deg_s"))
            s = _stabilisation(p.get("stabilisation_s"))
            return ({"angle_deg": angle, "vitesse_deg_s": v, "stabilisation_s": s},
                    a.duree_estimee_rotation(angle, v) + s)
        if ordre in (MANDRIN_SERRER, MANDRIN_DESSERRER, COUPE):
            if a.en_mouvement:
                raise Refus("E04", "un axe est en mouvement")
            if ordre == MANDRIN_SERRER:
                d = ev.verifier_serrer(p.get("duree_s"))
                return {"duree_s": d}, d
            if ordre == MANDRIN_DESSERRER:
                d = ev.verifier_desserrer(p.get("duree_s"))
                return {"duree_s": d}, d
            durees = ev.verifier_coupe(p.get("attente_avant_s"), p.get("duree_coupe_s"),
                                       p.get("attente_apres_s"))
            return durees, ev.duree_estimee_coupe(durees)
        if ordre == ACQUITTER:
            return {}, 0.0
        if ordre == ZERO_ROTATION:
            if a.en_mouvement:
                raise Refus("E04", "un axe est en mouvement")
            return {}, 0.0
        raise Refus("E02", f"ordre {ordre} inconnu")    # ne devrait pas arriver (déjà filtré)

    def _faire(self, ordre: int, u: dict, duree_max: float) -> tuple[dict, int | None]:
        """Exécute l'ordre vérifié. Renvoie (resultat du DONE, pas émis)."""
        a, ev = self.axes, self.actionneurs
        if ordre == ORIGINE:
            b = a.origine(u["vitesse_mm_s"], duree_max_s=duree_max)
            return {"position_mm": _arrondi(b.position_mm), "course_mm": b.details.get("course_mm")}, b.pas
        if ordre in (TRANSLATION_ABS, TRANSLATION_REL):
            b = a.translation_abs(u["position_mm"], u["vitesse_mm_s"], duree_max_s=duree_max)
            return {"position_mm": _arrondi(b.position_mm), "pas": b.pas}, b.pas
        if ordre == ROTATION_REL:
            b = a.rotation_rel(u["angle_deg"], u["vitesse_deg_s"], duree_max_s=duree_max)
            return {"angle_deg": _arrondi(b.angle_deg), "pas": b.pas}, b.pas
        if ordre == MANDRIN_SERRER:
            return {"mandrin": ev.serrer(u["duree_s"])["mandrin"]}, None
        if ordre == MANDRIN_DESSERRER:
            return {"mandrin": ev.desserrer(u["duree_s"])["mandrin"]}, None
        if ordre == COUPE:
            return {"lame": ev.coupe(**u)["lame"]}, None
        if ordre == ACQUITTER:
            return self._acquitter(), None
        if ordre == ZERO_ROTATION:
            a.zero_rotation()
            return {"angle_deg": 0.0}, None
        raise Refus("E02", f"ordre {ordre} inconnu")

    def _acquitter(self) -> dict:
        """Ordre 9 (LOGIQUE.md § 5.8) : chaque cause vérifiée ; une cause encore là → ERR."""
        causes = list(self.entrees.causes_presentes())
        with self._verrou:
            codes = {d["code"] for d in self._defauts}
        if "E24" in codes and not self.liaison_ok:
            causes.append(("E24", "liaison pas encore rétablie (HELLO)"))
        if causes:
            raise Refus(causes[0][0], "cause toujours présente : " + " ; ".join(t for _, t in causes))
        with self._verrou:
            effaces = [d["code"] for d in self._defauts]
            self._defauts.clear()
        _log.warning("défauts acquittés : %s", ", ".join(effaces) or "aucun")
        self.base.ajouter_evenement("ACQUITTER", {"defauts": effaces}, session=self.session)
        return {"defauts": [], "origine_faite": self.axes.origine_faite}

    def _stabiliser(self, duree: float) -> None:
        """Attente après l'arrêt du moteur, avant DONE (P § 5). Interrompue par l'arrêt."""
        fin = time.monotonic() + duree
        while (reste := fin - time.monotonic()) > 0:
            if self.arret_commun.wait(min(reste, cfg.ATTENTE_MAX_SANS_CONTROLE_S)):
                raise MouvementArrete("arrêté pendant la stabilisation")

    def _code_arret(self) -> str:
        with self._verrou:
            return self._cause_arret or "E23"

    def _fin_ordre(self) -> None:
        with self._verrou:
            self._ordre_en_cours = None
            self._mode = DEFAUT if self._defauts else PRET

    # ═══════════════════════════════════════════════════════════════════════
    #  Défauts et événements (n'importe quel fil)
    # ═══════════════════════════════════════════════════════════════════════

    def signaler_defaut(self, code: str, texte: str, origine_perdue: bool | None = None) -> None:
        """Nouveau défaut : mode DEFAUT, EVT DEFAUT, journal, base (LOGIQUE.md § 7).
        Le même code déjà actif n'est pas répété."""
        if origine_perdue is None:
            origine_perdue = code in DEFAUTS_ORIGINE_PERDUE
        if origine_perdue:
            self.axes.perdre_origine(f"défaut {code}")
        if code in ("E30", "E31"):
            self.actionneurs.tout_au_repos()        # relais à 0 si le bus répond (LOGIQUE.md § 7)
        with self._verrou:
            if any(d["code"] == code for d in self._defauts):
                return
            self._defauts.append({"code": code, "texte": texte, "heure": base_mod.maintenant_iso()})
            if self._cause_arret is None and self._ordre_en_cours is not None:
                self._cause_arret = code
            if self._mode != DEMARRAGE and self._ordre_en_cours is None:
                self._mode = DEFAUT
        _log.error("défaut %s : %s", code, texte)
        self.base.ajouter_evenement("DEFAUT", {"texte": texte}, code=code, session=self.session)
        self._envoyer_evt("DEFAUT", {"code": code, "texte": texte})

    def signaler_evenement(self, code: str, detail: dict) -> None:
        """EVT CAPTEUR / PUISSANCE du fil des entrées (P § 4.4)."""
        self.base.ajouter_evenement(code, detail, session=self.session)
        self._envoyer_evt(code, detail)

    def _sur_coupure(self) -> None:
        """Coupure de puissance (fil des entrées) : EV au repos, origine perdue (P § 6.5)."""
        self.actionneurs.tout_au_repos()
        self.axes.perdre_origine("coupure de puissance")

    def _progression(self, axe: str, valeur: float | None) -> None:
        cle = "position_mm" if axe == cfg.AXE_TRANSLATION else "angle_deg"
        self._envoyer_evt("PROGRESSION", {"axe": axe, cle: _arrondi(valeur)}, avec_etat=False)

    def _envoyer_evt(self, code: str, detail: dict, avec_etat: bool = True) -> None:
        message = {"type": "EVT", "code": code, "heure": base_mod.maintenant_iso(), "detail": detail}
        if avec_etat:
            message["etat"] = self.etat()
        self._envoyer(message)

    # ═══════════════════════════════════════════════════════════════════════
    #  Réponses
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def _err(id_ordre, ordre, code: str, texte: str) -> dict:
        return {"type": "ERR", "id": id_ordre, "ordre": ordre, "code": code, "texte": texte}

    @staticmethod
    def _done(id_ordre, ordre, resultat: dict, debut: float | None = None) -> dict:
        debut = time.time() if debut is None else debut
        return {"type": "DONE", "id": id_ordre, "ordre": ordre,
                "debut": _iso(debut), "fin": base_mod.maintenant_iso(),
                "duree_s": round(time.time() - debut, 3), "resultat": resultat}

    def _terminer(self, session: str, id_ordre, ordre, reponse: dict, pas: int | None = None,
                  etat_deja: bool = False) -> None:
        """Réponse finale : état joint, base, envoi. Exactement une par ordre (P § 4.3)."""
        if not etat_deja:
            reponse["etat"] = self.etat()
        if reponse["type"] == "ERR":
            _log.warning("ordre %s (%s) : ERR %s %s", id_ordre, NOMS_ORDRES.get(ordre, ordre),
                         reponse["code"], reponse["texte"])
        try:
            self.base.ordre_termine(session, id_ordre, reponse, position_mm=self.axes.position_mm(),
                                    angle_deg=self.axes.angle_deg(), capteurs=self.entrees.capteurs(),
                                    pas=pas)
        except base_mod.ErreurBase as erreur:
            _log.error("fin de l'ordre %s non enregistrée : %s", id_ordre, erreur)
        self._envoyer(reponse)

    def _envoyer_final(self, _session, id_ordre, ordre, reponse: dict) -> None:
        reponse.setdefault("etat", self.etat())
        self._envoyer(reponse)

    def _repondre_err_sans_base(self, id_ordre, ordre, code: str, texte: str) -> None:
        """Message illisible : pas d'enregistrement d'ordre (pas d'id sûr), un événement."""
        _log.warning("message refusé (%s) : %s", code, texte)
        self.base.ajouter_evenement("REFUS", {"id": id_ordre, "ordre": ordre, "texte": texte},
                                    code=code, session=self.session)
        self._envoyer_final(None, id_ordre, ordre, self._err(id_ordre, ordre, code, texte))


# ═══════════════════════════════════════════════════════════════════════════
#  Outils
# ═══════════════════════════════════════════════════════════════════════════

def _lire_ordre(message: Any) -> tuple[Any, Any, dict, tuple[str, str] | None]:
    """(id, ordre, params, erreur). Erreur : (code, texte) ou None (P § 4.2, § 8)."""
    if not isinstance(message, dict):
        return None, None, {}, ("E01", "message : objet JSON attendu")
    id_ordre = message.get("id")
    ordre = message.get("ordre")
    if message.get("type") != "ORDRE":
        return id_ordre, ordre, {}, ("E01", f"type {message.get('type')!r} : ORDRE attendu")
    if isinstance(id_ordre, bool) or not isinstance(id_ordre, int):
        return None, ordre, {}, ("E01", f"id {id_ordre!r} : entier attendu")
    if isinstance(ordre, bool) or not isinstance(ordre, int) or ordre not in PARAMETRES:
        return id_ordre, ordre, {}, ("E02", f"ordre {ordre!r} inconnu (0 à 10)")
    params = message.get("params", {})
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return id_ordre, ordre, {}, ("E03", "params : objet attendu")
    inconnus = sorted(set(params) - set(PARAMETRES[ordre]))
    if inconnus:
        return id_ordre, ordre, params, ("E03", f"paramètre(s) inconnu(s) pour l'ordre {ordre} : "
                                                f"{', '.join(map(str, inconnus))}")
    manquants = [n for n in OBLIGATOIRES.get(ordre, ()) if params.get(n) is None]
    if manquants:
        return id_ordre, ordre, params, ("E03", f"paramètre(s) obligatoire(s) manquant(s) : "
                                                f"{', '.join(manquants)}")
    return id_ordre, ordre, params, None


def _stabilisation(valeur) -> float:
    """stabilisation_s dans [0, DUREE_EV_MAX_S] [H : même borne que les durées des EV]."""
    s = cfg.STABILISATION_DEFAUT_S if valeur is None else _nombre("stabilisation_s", valeur)
    if not 0 <= s <= cfg.DUREE_EV_MAX_S:
        raise Refus("E03", f"stabilisation_s = {s} : attendu dans [0, {cfg.DUREE_EV_MAX_S}]")
    return s


def _arrondi(valeur: float | None, chiffres: int = 4) -> float | None:
    if valeur is None or not math.isfinite(valeur):
        return valeur
    return round(valeur, chiffres)


def _iso(horodatage: float) -> str:
    return datetime.fromtimestamp(horodatage).astimezone().isoformat(timespec="milliseconds")
