# -*- coding: utf-8 -*-
"""
axes.py : translation M1 (origine, limites logicielles, fins de course, approche
dans un sens, position enregistrée avant chaque mouvement) et rotation M2 (angle
cumulé, sans capteur).

Écrit par la tâche N5 (11/12/2026). Logique : rpi/LOGIQUE.md (§ 4, § 5.2 à 5.4,
§ 5.7, § 7). Inspiré (sans copie) de Vitis-Optima/indus_V3/libs/machine.py
(prise d'origine en deux passes, recul compté depuis le relâchement).

Ce module parle en mm et en degrés. Il s'appuie sur :
  - impulsions.py : les pas (un fil par mouvement, budget de pas, arrêt) ;
  - materiel.py / simulation.py : DIR, ENA, lecture des galets ;
  - base.py : l'état persistant (position + destination, écriture atomique).
Il ne connaît ni le réseau, ni les ordres numérotés, ni la base SQLite :
l'exécuteur (N7) appelle les fonctions ci-dessous et traduit ErreurAxe en ERR.

Surveillance pendant un mouvement (LOGIQUE.md § 5.3, étape 4) : le fil qui
appelle (l'exécuteur) lit les galets à FREQUENCE_LECTURE_ENTREES_HZ tant que le
fil d'impulsions tourne. Un capteur est « vu » après CAPTEUR_LECTURES_ARRET
lectures brutes consécutives. La lecture passe par `lire_capteurs`, une fonction
injectable : par défaut une lecture directe des MCP (lire_capteurs_bruts) ; la
tâche N6 (actionneurs.py, fil des entrées) pourra fournir la sienne.
[H] La surveillance tourne dans le fil de l'appelant, pas dans le fil des
entrées : axes.py reste testable seul. Le budget de pas reste la borne dure si
ce fil est figé.

Sécurité :
  - jamais translation et rotation ensemble (un seul mouvement à la fois, E04) ;
  - état enregistré AVANT chaque mouvement (sinon mouvement refusé) et après ;
  - cible bornée par les limites logicielles ; course inconnue → E11 ;
  - fin de course dans le sens du mouvement → arrêt, E20, origine perdue ;
  - ARRET (drapeau commun) → arrêt au pas suivant, position comptée gardée.
"""

from __future__ import annotations

import math
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable

from vitis_rpi import base
from vitis_rpi import config as cfg
from vitis_rpi import impulsions as imp
from vitis_rpi import journal
from vitis_rpi.materiel import PORTS, bit_de

_log = journal.obtenir("axes")

# Modes de surveillance d'un mouvement de translation.
MODE_TRAJET = "trajet"          # aller à une cible : fin de course devant → E20
MODE_CHERCHER = "chercher"      # vers −, jusqu'au galet d'origine
MODE_DEGAGER = "degager"        # vers +, jusqu'au relâchement du galet d'origine
MODE_ROTATION = "rotation"      # pas de capteur

# Événements de fin d'un mouvement surveillé.
VU = "vu"                       # galet d'origine vu (MODE_CHERCHER)
RELACHE = "relache"             # galet d'origine relâché (MODE_DEGAGER)


# ═══════════════════════════════════════════════════════════════════════════
#  ERREURS ET BILANS
# ═══════════════════════════════════════════════════════════════════════════

class ErreurAxe(Exception):
    """Refus ou défaut d'un mouvement. `code` : code du protocole (P § 8).

    `origine_perdue` : la position de translation n'est plus sûre (ordre 1 à
    refaire). `defaut` : l'exécuteur doit passer en DEFAUT (False pour un refus
    avant mouvement et pour un ARRET).
    """

    def __init__(self, code: str, texte: str, origine_perdue: bool = False,
                 defaut: bool = True, details: dict | None = None) -> None:
        super().__init__(f"{code} : {texte}")
        self.code = code
        self.texte = texte
        self.origine_perdue = origine_perdue
        self.defaut = defaut
        self.details = details or {}


class Refus(ErreurAxe):
    """Ordre refusé avant tout mouvement (E03, E04, E10, E11, E12) : rien n'a bougé."""

    def __init__(self, code: str, texte: str) -> None:
        super().__init__(code, texte, origine_perdue=False, defaut=False)


class MouvementArrete(ErreurAxe):
    """Arrêt demandé de l'extérieur (ARRET, chien de garde). Pas de défaut ici :
    l'exécuteur choisit le code final (E23 pour ARRET, E24 pour le chien de garde)."""

    def __init__(self, texte: str = "mouvement arrêté", origine_perdue: bool = False,
                 details: dict | None = None) -> None:
        super().__init__("E23", texte, origine_perdue=origine_perdue, defaut=False, details=details)


@dataclass
class BilanMouvement:
    """Résultat d'un ordre de mouvement réussi."""

    axe: str
    pas: int                            # pas émis (tous les mouvements de l'ordre)
    duree_s: float
    position_mm: float | None = None    # translation
    angle_deg: float | None = None      # rotation (cumulé)
    details: dict = field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════════════════
#  LECTURE DES GALETS
# ═══════════════════════════════════════════════════════════════════════════

def lire_capteurs_bruts(materiel) -> dict[str, bool]:
    """État brut des trois galets (True = actionné), polarité de config.py.

    Une transaction I2C par MCP (les deux ports du même instant). Lève OSError
    si le bus ne répond pas.
    """
    ports_lus: dict[int, tuple[int, int]] = {}
    etats = {}
    for nom, entree in cfg.CAPTEURS_TRANSLATION.items():
        mcp = entree["mcp"]
        if mcp not in ports_lus:
            ports_lus[mcp] = materiel.lire_ports(mcp)
        niveau = bit_de(ports_lus[mcp][PORTS[entree["port"]]], entree["bit"])
        etats[nom] = niveau == cfg.niveau_actionne(entree["contact"])
    return etats


def _nombre(nom: str, valeur) -> float:
    """Nombre fini (pas un booléen), sinon Refus E03."""
    try:
        ok = not isinstance(valeur, bool) and isinstance(valeur, (int, float)) and math.isfinite(valeur)
        nombre = float(valeur) if ok else None
    except (OverflowError, TypeError, ValueError):   # ex. entier de 400 chiffres (revue N10)
        ok, nombre = False, None
    if not ok:
        texte = repr(valeur)
        raise Refus("E03", f"{nom} = {texte[:40]}{'…' if len(texte) > 40 else ''} : nombre attendu")
    return nombre


# ═══════════════════════════════════════════════════════════════════════════
#  LES DEUX AXES
# ═══════════════════════════════════════════════════════════════════════════

class Axes:
    """Translation et rotation, un mouvement à la fois.

    Paramètres :
      materiel        : InterfaceMateriel (réel ou simulation), déjà ouvert ;
      arret_commun    : drapeau d'arrêt partagé (ARRET, défauts, chien de garde) ;
      lire_capteurs   : () → {nom: actionné} ; défaut : lire_capteurs_bruts ;
      puissance       : () → True / False / None (contact de KM1 ; None = inconnu) ;
      enregistrer_etat: (EtatPersistant) → None, lève OSError ; défaut : base.ecrire_etat ;
      progression     : (axe, valeur) → None, appelée toutes les PERIODE_PROGRESSION_S
                        (valeur : position en mm, None si inconnue, ou angle en degrés) ;
      bilan_demarrage : base.BilanDemarrage, pour la passe rapide de la 1re origine ;
      methode, horloge: transmis aux générateurs d'impulsions (essais, tests).
    """

    def __init__(self, materiel, arret_commun: threading.Event | None = None,
                 lire_capteurs: Callable[[], dict] | None = None,
                 puissance: Callable[[], bool | None] | None = None,
                 enregistrer_etat: Callable[[base.EtatPersistant], None] | None = None,
                 progression: Callable[[str, float | None], None] | None = None,
                 bilan_demarrage: base.BilanDemarrage | None = None,
                 methode: str | None = None, horloge: imp.Horloge | None = None) -> None:
        self.materiel = materiel
        self.arret_commun = arret_commun if arret_commun is not None else threading.Event()
        self._lire_capteurs = lire_capteurs or (lambda: lire_capteurs_bruts(materiel))
        self._puissance = puissance or (lambda: None)
        self._enregistrer = enregistrer_etat or base.ecrire_etat
        self._progression = progression
        self.generateurs = {
            axe: imp.GenerateurImpulsions(materiel, cfg.DRIVER_DE_L_AXE[axe], self.arret_commun,
                                          methode=methode or cfg.METHODE_IMPULSIONS_AXES,
                                          horloge=horloge)
            for axe in cfg.AXES
        }
        self._verrou_mouvement = threading.Lock()   # un seul mouvement à la fois
        self._verrou_etat = threading.Lock()        # lecture de l'état par d'autres fils
        # Translation : pas depuis l'origine. None = inconnue (pas d'origine).
        self._pas_translation: int | None = None
        self._origine_faite = False
        self._position_douteuse = True
        # Base de la translation en cours (pour la position pendant le mouvement).
        self._mvt_axe: str | None = None
        self._mvt_depart: int | None = None
        self._mvt_sens = 0
        # Rotation : pas cumulés depuis le dernier zéro (remis à 0 au démarrage, [H]).
        self._pas_rotation = 0
        # Position supposée, pour la passe rapide de la prise d'origine (LOGIQUE.md § 4).
        self._indication_mm: float | None = None
        if bilan_demarrage is not None and bilan_demarrage.fiable:
            self._indication_mm = bilan_demarrage.position_mm
        self._moteurs_excites = False

    # ═══════════════════════════════════════════════════════════════════════
    #  Lecture de l'état (n'importe quel fil)
    # ═══════════════════════════════════════════════════════════════════════

    @property
    def origine_faite(self) -> bool:
        return self._origine_faite

    @property
    def position_douteuse(self) -> bool:
        return self._position_douteuse

    @property
    def indication_mm(self) -> float | None:
        """Position supposée utilisée par la prochaine prise d'origine."""
        return self._indication_mm

    @property
    def en_mouvement(self) -> bool:
        return any(g.en_marche for g in self.generateurs.values())

    def position_mm(self) -> float | None:
        """Position de translation (mm), pendant un mouvement comprise. None si inconnue."""
        with self._verrou_etat:
            if self._mvt_axe == cfg.AXE_TRANSLATION and self._mvt_depart is not None:
                pas = self._mvt_depart + self._mvt_sens * self.generateurs[cfg.AXE_TRANSLATION].pas
            else:
                pas = self._pas_translation
        return None if pas is None else pas / cfg.pas_par_mm()

    def angle_deg(self) -> float:
        """Angle cumulé (degrés) depuis le dernier zéro, pendant une rotation comprise."""
        with self._verrou_etat:
            pas = self._pas_rotation
            if self._mvt_axe == cfg.AXE_ROTATION:
                pas += self._mvt_sens * self.generateurs[cfg.AXE_ROTATION].pas
        return pas / cfg.pas_par_degre()

    @staticmethod
    def course_mm() -> float | None:
        return cfg.COURSE_NOMINALE_MM

    def etat(self) -> dict:
        """Champs de l'état du protocole (P § 7) qui viennent des axes."""
        return {"origine_faite": self._origine_faite, "position_mm": self.position_mm(),
                "position_douteuse": self._position_douteuse, "course_mm": self.course_mm(),
                "angle_deg": self.angle_deg(), "en_mouvement": self.en_mouvement}

    # ═══════════════════════════════════════════════════════════════════════
    #  Vérifications avant ACK (aucun mouvement, aucune écriture)
    # ═══════════════════════════════════════════════════════════════════════

    def _verifier_commun(self) -> None:
        if self._verrou_mouvement.locked() or self.en_mouvement:
            raise Refus("E04", "un mouvement est en cours")
        if self._puissance() is False:
            raise Refus("E12", "puissance absente (contact de KM1 ouvert)")

    @staticmethod
    def _vitesse(nom: str, valeur, defaut: float, maximum: float) -> float:
        v = defaut if valeur is None else _nombre(nom, valeur)
        minimum = maximum * cfg.VITESSE_MIN_FRACTION
        if not minimum <= v <= maximum + 1e-9:
            raise Refus("E03", f"{nom} = {v} : attendu dans [{minimum:.4g}, {maximum:.3f}]")
        return v

    def verifier_origine(self, vitesse_mm_s=None) -> float:
        """Vitesse de la passe rapide de l'ordre 1. Lève Refus."""
        self._verifier_commun()
        v = self._vitesse("vitesse_mm_s", vitesse_mm_s, cfg.VITESSE_ORIGINE_RAPIDE_MM_S,
                          cfg.vitesse_max_mm_s())
        # La passe rapide ne descend pas sous la vitesse lente (profil avec ralenti).
        return max(v, cfg.VITESSE_ORIGINE_LENTE_MM_S)

    def verifier_translation_abs(self, position_mm, vitesse_mm_s=None) -> tuple[float, float]:
        """(cible, vitesse) des ordres 2 et 3. Lève Refus (E03, E04, E10, E11, E12)."""
        cible = _nombre("position_mm", position_mm)
        v = self._vitesse("vitesse_mm_s", vitesse_mm_s, cfg.VITESSE_TRANSLATION_DEFAUT_MM_S,
                          cfg.vitesse_max_mm_s())
        self._verifier_commun()
        if not self._origine_faite or self._position_douteuse or self._pas_translation is None:
            raise Refus("E10", "origine à faire (ordre 1)")
        limites = cfg.limites_translation()
        if limites is None:
            raise Refus("E11", "course inconnue (COURSE_NOMINALE_MM à mesurer, essai 3)")
        bas, haut = limites
        if not bas - 1e-9 <= cible <= haut + 1e-9:
            raise Refus("E11", f"position {cible:.3f} mm hors course autorisée "
                               f"({bas:.3f} à {haut:.3f} mm)")
        return cible, v

    def verifier_translation_rel(self, distance_mm, vitesse_mm_s=None) -> tuple[float, float]:
        """(cible absolue, vitesse) de l'ordre 3."""
        distance = _nombre("distance_mm", distance_mm)
        if not self._origine_faite or self._pas_translation is None:
            self._verifier_commun()
            raise Refus("E10", "origine à faire (ordre 1)")
        return self.verifier_translation_abs(self.position_mm() + distance, vitesse_mm_s)

    def verifier_rotation(self, angle_deg, vitesse_deg_s=None) -> tuple[float, float]:
        """(angle, vitesse) de l'ordre 4. Lève Refus."""
        angle = _nombre("angle_deg", angle_deg)
        v = self._vitesse("vitesse_deg_s", vitesse_deg_s, cfg.VITESSE_ROTATION_DEFAUT_DEG_S,
                          cfg.vitesse_max_deg_s())
        if abs(angle) > cfg.ANGLE_MAX_PAR_ORDRE_DEG:
            raise Refus("E03", f"angle_deg = {angle} : |angle| <= {cfg.ANGLE_MAX_PAR_ORDRE_DEG}")
        if round(abs(angle) * cfg.pas_par_degre()) == 0:
            raise Refus("E03", f"angle_deg = {angle} : plus petit qu'un pas "
                               f"({1 / cfg.pas_par_degre():.4f} °)")
        self._verifier_commun()
        return angle, v

    # ── Durées estimées (pour duree_max_s de l'ACK, P § 4.3)
    def duree_estimee_translation(self, cible_mm: float, vitesse_mm_s: float) -> float:
        if self._pas_translation is None:
            return 0.0
        duree, depart = 0.0, self._pas_translation
        for etape in self._etapes(depart, round(cible_mm * cfg.pas_par_mm())):
            n = abs(etape - depart)
            if n:
                profil = imp.profil_ferme_axe(cfg.AXE_TRANSLATION, n, vitesse_mm_s * cfg.pas_par_mm())
                duree += profil.duree_s(n)
            depart = etape
        return duree

    def duree_estimee_rotation(self, angle_deg: float, vitesse_deg_s: float) -> float:
        n = round(abs(angle_deg) * cfg.pas_par_degre())
        if n == 0:
            return 0.0
        return imp.profil_ferme_axe(cfg.AXE_ROTATION, n, vitesse_deg_s * cfg.pas_par_degre()).duree_s(n)

    def duree_estimee_origine(self, vitesse_mm_s: float) -> float:
        """Pire cas raisonnable : recherche sur toute la course de recherche si la
        position n'est pas connue, sinon passe rapide puis marge en lent."""
        lente = cfg.VITESSE_ORIGINE_LENTE_MM_S
        lent_mm = cfg.RECUL_ORIGINE_MM + cfg.TOLERANCE_CONFIRMATION_ORIGINE_MM
        rapide = 2 * (cfg.DEGAGEMENT_MAX_MM + cfg.RECUL_ORIGINE_MM) / cfg.VITESSE_ORIGINE_DEGAGEMENT_MM_S
        if self._indication_mm is not None and self._indication_mm > cfg.MARGE_ORIGINE_RAPIDE_MM:
            rapide += (self._indication_mm - cfg.MARGE_ORIGINE_RAPIDE_MM) / vitesse_mm_s
            lent_mm += cfg.MARGE_ORIGINE_RAPIDE_MM
        else:
            rapide += cfg.COURSE_MAX_RECHERCHE_MM / cfg.VITESSE_ORIGINE_RECHERCHE_MM_S
        retour = (cfg.MARGE_LIMITE_LOGICIELLE_MM + cfg.DEPASSEMENT_APPROCHE_MM) / vitesse_mm_s
        return rapide + lent_mm / lente + retour + 2 * cfg.DUREE_RAMPE_TRANSLATION_S

    # ═══════════════════════════════════════════════════════════════════════
    #  Ordres de mouvement (appelés par l'exécuteur, bloquants)
    # ═══════════════════════════════════════════════════════════════════════

    def origine(self, vitesse_mm_s=None, duree_max_s: float | None = None) -> BilanMouvement:
        """Ordre 1 (LOGIQUE.md § 5.2). Fixe la position 0 sur l'arrêt lent du galet
        d'origine, puis va à MARGE_LIMITE_LOGICIELLE_MM. Lève ErreurAxe."""
        v_rapide = self.verifier_origine(vitesse_mm_s)
        debut = time.monotonic()
        echeance = None if duree_max_s is None else debut + duree_max_s
        ppm = cfg.pas_par_mm()
        lente_sps = cfg.VITESSE_ORIGINE_LENTE_MM_S * ppm
        total = 0
        with self._mouvement_exclusif():
            self._exciter_moteurs()
            etats = self._lire_confirme()
            if etats[cfg.CAPTEUR_ORIGINE] and etats[cfg.CAPTEUR_COUPE]:
                self._perdre_origine("deux fins de course actionnés")
                raise ErreurAxe("E22", "les deux fins de course sont actionnés",
                                origine_perdue=True, details={"capteurs": etats})
            indication = self._indication_mm
            self._perdre_origine("prise d'origine commencée")
            self._pas_translation = None
            self._enregistrer_avant(destination_mm=0.0)

            # 3. Déjà sur l'origine : dégager, reculer.
            if etats[cfg.CAPTEUR_ORIGINE]:
                _log.info("origine : galet d'origine déjà actionné, dégagement")
                total += self._degager_et_reculer(echeance)
                indication = None           # position proche de 0 : passe lente directe

            # 4. Passe de recherche (rapide si la position supposée est fiable).
            budget = round(cfg.COURSE_MAX_RECHERCHE_MM * ppm)
            if indication is not None:
                # Position supposée fiable : ne pas chercher plus loin que là où l'origine
                # doit être (+ marge). Un galet muet (fil coupé) ne fait alors pas toute
                # la course de recherche vers le choc (revue N10).
                budget = min(budget, round((indication + cfg.MARGE_BUDGET_ORIGINE_MM) * ppm))
            if indication is not None and indication > cfg.MARGE_ORIGINE_RAPIDE_MM:
                avant_ralenti = round((indication - cfg.MARGE_ORIGINE_RAPIDE_MM) * ppm)
                profil = imp.profil_avec_ralenti_axe(cfg.AXE_TRANSLATION, avant_ralenti,
                                                     v_rapide * ppm, lente_sps)
                _log.info("origine : passe rapide à %.3f mm/s jusqu'à ~%.3f mm (position supposée %.3f mm)",
                          v_rapide, cfg.MARGE_ORIGINE_RAPIDE_MM, indication)
            else:
                recherche_sps = cfg.VITESSE_ORIGINE_RECHERCHE_MM_S * ppm
                profil = imp.profil_ouvert_axe(cfg.AXE_TRANSLATION, recherche_sps)
                _log.info("origine : position inconnue, recherche à %.3f mm/s",
                          cfg.VITESSE_ORIGINE_RECHERCHE_MM_S)
            res, evenement = self._mouvement(cfg.AXE_TRANSLATION, -1, profil, budget,
                                             MODE_CHERCHER, echeance)
            total += res.pas
            if evenement != VU:
                self._indication_mm = None          # prochaine fois : recherche complète
                self._defaut_origine("E21", f"origine non vue après {res.pas / ppm:.1f} mm "
                                            f"(COURSE_MAX_RECHERCHE_MM = {cfg.COURSE_MAX_RECHERCHE_MM}, "
                                            "ou position supposée fausse : refaire l'origine)")

            # 5. Relâchement puis recul compté depuis le relâchement.
            total += self._degager_et_reculer(echeance)

            # 6. Passe lente : son arrêt fixe la position 0.
            budget = round((cfg.RECUL_ORIGINE_MM + cfg.TOLERANCE_CONFIRMATION_ORIGINE_MM) * ppm)
            res, evenement = self._mouvement(cfg.AXE_TRANSLATION, -1,
                                             imp.profil_ouvert_axe(cfg.AXE_TRANSLATION, lente_sps),
                                             budget, MODE_CHERCHER, echeance)
            total += res.pas
            if evenement != VU:
                self._defaut_origine("E21", "origine non confirmée par la passe lente "
                                            f"(recul {cfg.RECUL_ORIGINE_MM} mm + tolérance "
                                            f"{cfg.TOLERANCE_CONFIRMATION_ORIGINE_MM} mm)")
            with self._verrou_etat:
                self._pas_translation = 0
                self._origine_faite = True
                self._position_douteuse = False
            _log.info("origine : position 0 fixée")

            # 7. Dégagement vers la course autorisée, arrivée dans le sens d'approche.
            total += self._aller_a(round(cfg.MARGE_LIMITE_LOGICIELLE_MM * ppm), v_rapide * ppm, echeance)
            self._indication_mm = self.position_mm()
            self._enregistrer_apres()
        return BilanMouvement(cfg.AXE_TRANSLATION, total, time.monotonic() - debut,
                              position_mm=self.position_mm(),
                              details={"course_mm": self.course_mm()})

    def translation_abs(self, position_mm, vitesse_mm_s=None,
                        duree_max_s: float | None = None) -> BilanMouvement:
        """Ordre 2 (LOGIQUE.md § 5.3). Lève Refus ou ErreurAxe."""
        cible, v = self.verifier_translation_abs(position_mm, vitesse_mm_s)
        return self._translation(cible, v, duree_max_s)

    def translation_rel(self, distance_mm, vitesse_mm_s=None,
                        duree_max_s: float | None = None) -> BilanMouvement:
        """Ordre 3 : cible = position + distance, mêmes règles que l'ordre 2."""
        cible, v = self.verifier_translation_rel(distance_mm, vitesse_mm_s)
        return self._translation(cible, v, duree_max_s)

    def rotation_rel(self, angle_deg, vitesse_deg_s=None,
                     duree_max_s: float | None = None) -> BilanMouvement:
        """Ordre 4 (LOGIQUE.md § 5.4) : angle signé, cumulé. Lève Refus ou ErreurAxe."""
        angle, v = self.verifier_rotation(angle_deg, vitesse_deg_s)
        debut = time.monotonic()
        echeance = None if duree_max_s is None else debut + duree_max_s
        ppd = cfg.pas_par_degre()
        n = round(abs(angle) * ppd)
        sens = 1 if angle > 0 else -1
        with self._mouvement_exclusif():
            self._exciter_moteurs()
            self._enregistrer_avant(destination_mm=self._position_enregistrable())
            profil = imp.profil_ferme_axe(cfg.AXE_ROTATION, n, v * ppd)
            res, _ = self._mouvement(cfg.AXE_ROTATION, sens, profil, n, MODE_ROTATION, echeance)
            self._enregistrer_apres()
        return BilanMouvement(cfg.AXE_ROTATION, res.pas, time.monotonic() - debut,
                              angle_deg=self.angle_deg())

    def zero_rotation(self) -> None:
        """Ordre 10 : angle cumulé remis à 0 (axes arrêtés)."""
        if self._verrou_mouvement.locked() or self.en_mouvement:
            raise Refus("E04", "un mouvement est en cours")
        with self._verrou_etat:
            self._pas_rotation = 0
        self._enregistrer_apres()

    def perdre_origine(self, raison: str) -> None:
        """Appelé de l'extérieur (coupure de puissance, défaut) : ordre 1 à refaire."""
        self._perdre_origine(raison)

    # ═══════════════════════════════════════════════════════════════════════
    #  Translation : étapes et approche dans un sens
    # ═══════════════════════════════════════════════════════════════════════

    def _translation(self, cible_mm: float, v_mm_s: float, duree_max_s: float | None) -> BilanMouvement:
        debut = time.monotonic()
        echeance = None if duree_max_s is None else debut + duree_max_s
        with self._mouvement_exclusif():
            self._exciter_moteurs()
            total = self._aller_a(round(cible_mm * cfg.pas_par_mm()), v_mm_s * cfg.pas_par_mm(), echeance)
            self._indication_mm = self.position_mm()
            self._enregistrer_apres()
        return BilanMouvement(cfg.AXE_TRANSLATION, total, time.monotonic() - debut,
                              position_mm=self.position_mm())

    @staticmethod
    def _etapes(depart: int, cible: int) -> list[int]:
        """Points de passage (pas) : arrivée toujours dans le sens SENS_APPROCHE
        (jeu de la vis, P § 5). Sens contraire : dépasser de DEPASSEMENT_APPROCHE_MM
        puis revenir. Le point de dépassement reste dans la course (verifier_config)."""
        if cible == depart:
            return []
        sens = 1 if cible > depart else -1
        if sens == cfg.SENS_APPROCHE:
            return [cible]
        depassement = round(cfg.DEPASSEMENT_APPROCHE_MM * cfg.pas_par_mm())
        return [cible - cfg.SENS_APPROCHE * depassement, cible]

    def _aller_a(self, cible_pas: int, v_sps: float, echeance: float | None) -> int:
        """Translation jusqu'à `cible_pas`, en une ou deux étapes. Renvoie les pas émis."""
        total = 0
        for etape in self._etapes(self._pas_translation, cible_pas):
            n = etape - self._pas_translation
            if n == 0:
                continue
            sens = 1 if n > 0 else -1
            self._enregistrer_avant(destination_mm=etape / cfg.pas_par_mm())
            profil = imp.profil_ferme_axe(cfg.AXE_TRANSLATION, abs(n), v_sps)
            res, _ = self._mouvement(cfg.AXE_TRANSLATION, sens, profil, abs(n), MODE_TRAJET, echeance)
            total += res.pas
        return total

    def _degager_et_reculer(self, echeance: float | None) -> int:
        """Vers + jusqu'au relâchement du galet d'origine (au plus DEGAGEMENT_MAX_MM,
        sinon E22), puis RECUL_ORIGINE_MM comptés depuis le relâchement. À
        VITESSE_ORIGINE_DEGAGEMENT_MM_S : ne fixe pas le 0 (15/12, avant : vitesse lente)."""
        ppm = cfg.pas_par_mm()
        lente_sps = cfg.VITESSE_ORIGINE_DEGAGEMENT_MM_S * ppm
        budget = round(cfg.DEGAGEMENT_MAX_MM * ppm)
        res, evenement = self._mouvement(cfg.AXE_TRANSLATION, +1,
                                         imp.profil_ouvert_axe(cfg.AXE_TRANSLATION, lente_sps),
                                         budget, MODE_DEGAGER, echeance)
        if evenement != RELACHE:
            self._defaut_origine("E22", f"galet d'origine encore actionné après {res.pas / ppm:.2f} mm "
                                        "(moteur qui ne tourne pas, sens inversé ou capteur collé)")
        n = round(cfg.RECUL_ORIGINE_MM * ppm)
        profil = imp.profil_ferme(n, lente_sps, lente_sps, 0.0)
        recul, _ = self._mouvement(cfg.AXE_TRANSLATION, +1, profil, n, MODE_TRAJET, echeance)
        return res.pas + recul.pas

    def _defaut_origine(self, code: str, texte: str) -> None:
        self._perdre_origine(texte)
        self._enregistrer_apres()
        raise ErreurAxe(code, texte, origine_perdue=True)

    # ═══════════════════════════════════════════════════════════════════════
    #  Un mouvement surveillé (cœur du module)
    # ═══════════════════════════════════════════════════════════════════════

    def _niveau_dir(self, axe: str, sens: int) -> int:
        positif = cfg.DIR_SENS_POSITIF[axe]
        return positif if sens > 0 else 1 - positif

    def _mouvement(self, axe: str, sens: int, profil: imp.Profil, budget: int, mode: str,
                   echeance: float | None) -> tuple[imp.Resultat, str | None]:
        """Lance le fil d'impulsions et surveille jusqu'à la fin. Met à jour la
        position avec les pas réellement émis, dans tous les cas. Renvoie
        (résultat, événement) ou lève ErreurAxe après l'arrêt du moteur."""
        gen = self.generateurs[axe]
        translation = axe == cfg.AXE_TRANSLATION
        if self.arret_commun.is_set():
            raise MouvementArrete("arrêt demandé avant le mouvement")
        with self._verrou_etat:
            self._mvt_axe = axe
            self._mvt_depart = self._pas_translation if translation else None
            self._mvt_sens = sens
        try:
            gen.lancer(self._niveau_dir(axe, sens), profil, budget)
        except OSError as erreur:
            self._fin_mouvement(axe, sens, 0)
            self._perdre_origine("DIR non écrit")
            raise ErreurAxe("E30", f"écriture de DIR impossible : {erreur}", origine_perdue=True) from None
        except RuntimeError as erreur:
            self._fin_mouvement(axe, sens, 0)
            if self.arret_commun.is_set():
                raise MouvementArrete("arrêt demandé avant le mouvement") from None
            raise ErreurAxe("E31", f"lancement impossible : {erreur}", origine_perdue=True) from None

        erreur: ErreurAxe | None = None
        evenement: str | None = None
        n_vus = cfg.CAPTEUR_LECTURES_ARRET
        periode = 1.0 / cfg.FREQUENCE_LECTURE_ENTREES_HZ
        compte = {nom: 0 for nom in cfg.CAPTEURS}   # lectures « actionné » consécutives
        compte_relache = 0
        intermediaire: bool | None = None           # état confirmé du capteur intermédiaire
        compte_inter = 0
        prochaine_progression = time.monotonic() + cfg.PERIODE_PROGRESSION_S
        lectures_apres_fin = 0
        fin_a_quitter: bool | None = None           # MODE_CHERCHER : galet de coupe actionné au départ
        compte_fin_relache = 0
        devant = cfg.CAPTEUR_COUPE if sens > 0 else cfg.CAPTEUR_ORIGINE
        derriere = cfg.CAPTEUR_ORIGINE if sens > 0 else cfg.CAPTEUR_COUPE
        derriere_au_depart: bool | None = None      # MODE_TRAJET : état du galet opposé au départ
        try:
            while True:
                # Le drapeau commun arrête aussi le fil d'impulsions : le regarder
                # avant la fin du fil, sinon un arrêt passerait pour un mouvement incomplet.
                if self.arret_commun.is_set():
                    erreur = MouvementArrete()
                    break
                if not gen.en_marche:
                    # Quelques lectures après le dernier pas : un galet atteint sur
                    # les derniers pas est vu aussi.
                    lectures_apres_fin += 1
                    if lectures_apres_fin > n_vus or not translation:
                        break
                if translation:
                    try:
                        etats = self._lire_capteurs()
                    except OSError as e:
                        erreur = ErreurAxe("E30", f"lecture des galets impossible : {e}", origine_perdue=True)
                        break
                    for nom in cfg.CAPTEURS:
                        compte[nom] = compte[nom] + 1 if etats[nom] else 0
                    vu = {nom: compte[nom] >= n_vus for nom in cfg.CAPTEURS}
                    if vu[cfg.CAPTEUR_ORIGINE] and vu[cfg.CAPTEUR_COUPE]:
                        erreur = ErreurAxe("E22", "les deux fins de course sont actionnés",
                                           origine_perdue=True, details={"capteurs": etats})
                        break
                    if mode == MODE_TRAJET and vu[devant]:
                        erreur = ErreurAxe("E20", f"fin de course {devant} atteint pendant la translation",
                                           origine_perdue=True, details={"capteurs": etats})
                        break
                    if mode == MODE_TRAJET:
                        # Le galet qu'on quitte ne peut pas s'actionner : sinon le moteur
                        # tourne à l'envers et pousse vers le choc (revue N10).
                        if derriere_au_depart is None:
                            derriere_au_depart = etats[derriere]
                        elif vu[derriere] and not derriere_au_depart:
                            erreur = ErreurAxe("E22", f"galet {derriere} actionné en s'en éloignant "
                                                      "(sens du moteur inversé ? DIR_SENS_POSITIF)",
                                               origine_perdue=True, details={"capteurs": etats})
                            break
                    if mode == MODE_CHERCHER and fin_a_quitter is None:
                        # Chariot sur le galet de coupe au départ (après un E20 par
                        # exemple) : la recherche vers − doit le relâcher.
                        fin_a_quitter = etats[cfg.CAPTEUR_COUPE]
                    if mode == MODE_CHERCHER and fin_a_quitter:
                        compte_fin_relache = 0 if etats[cfg.CAPTEUR_COUPE] else compte_fin_relache + 1
                        if compte_fin_relache >= n_vus:
                            fin_a_quitter = False
                            _log.info("origine : galet de coupe relâché")
                        elif gen.pas > cfg.DEGAGEMENT_MAX_MM * cfg.pas_par_mm():
                            erreur = ErreurAxe("E22", "galet de coupe encore actionné après "
                                                      f"{cfg.DEGAGEMENT_MAX_MM} mm vers l'origine "
                                                      "(sens du moteur inversé ou capteur collé ?)",
                                               origine_perdue=True, details={"capteurs": etats})
                            break
                    elif mode in (MODE_CHERCHER, MODE_DEGAGER) and vu[cfg.CAPTEUR_COUPE]:
                        erreur = ErreurAxe("E22", "fin de course de fin vu pendant la prise d'origine "
                                                  "(sens du moteur ou capteurs inversés ?)",
                                           origine_perdue=True, details={"capteurs": etats})
                        break
                    if mode == MODE_CHERCHER and vu[cfg.CAPTEUR_ORIGINE]:
                        evenement = VU
                        break
                    if mode == MODE_DEGAGER:
                        compte_relache = 0 if etats[cfg.CAPTEUR_ORIGINE] else compte_relache + 1
                        if compte_relache >= n_vus:
                            evenement = RELACHE
                            break
                    # Capteur intermédiaire : changement d'état confirmé.
                    brut = etats[cfg.CAPTEUR_INTERMEDIAIRE]
                    if intermediaire is None:
                        intermediaire = brut
                    elif brut != intermediaire:
                        compte_inter += 1
                        if compte_inter >= n_vus:
                            intermediaire, compte_inter = brut, 0
                            erreur = self._controler_intermediaire(brut)
                            if erreur is not None:
                                break
                    else:
                        compte_inter = 0
                if self._puissance() is False:
                    erreur = ErreurAxe("E12", "puissance perdue pendant le mouvement", origine_perdue=True)
                    break
                maintenant = time.monotonic()
                if echeance is not None and maintenant > echeance:
                    erreur = ErreurAxe("E25", "durée maximale de l'ordre dépassée",
                                       origine_perdue=translation)
                    break
                if self._progression is not None and maintenant >= prochaine_progression:
                    prochaine_progression = maintenant + cfg.PERIODE_PROGRESSION_S
                    self._signaler_progression(axe)
                time.sleep(periode)
        except Exception as e:                       # noqa: BLE001 : arrêter le moteur d'abord
            erreur = ErreurAxe("E31", f"erreur pendant la surveillance : {e!r}", origine_perdue=True)
        finally:
            arrete = gen.arreter()
            res = gen.resultat or imp.Resultat(pas=gen.pas, budget=budget, raison=imp.FIN_ERREUR,
                                               duree_s=0.0, retard_max_s=0.0, pas_exacts=False)
            self._fin_mouvement(axe, sens, res.pas)

        # Règle de Julien (15/12) : les galets d'origine et de coupe ne sont JAMAIS dépassés.
        # Arrêté sur l'un d'eux : il doit encore être actionné moteur arrêté. Sinon le chariot
        # est passé au-delà (arrêt trop long, vitesse trop haute) : défaut.
        sur_galet = None
        if translation and arrete:
            if isinstance(erreur, ErreurAxe) and erreur.code == "E20":
                sur_galet = devant
            elif evenement == VU:
                sur_galet = cfg.CAPTEUR_ORIGINE
        if sur_galet is not None:
            depasse = self._galet_depasse(sur_galet)
            if depasse:
                evenement = None
                erreur = ErreurAxe("E22", f"galet {sur_galet} dépassé : relâché moteur arrêté "
                                          "(arrêt trop long après le galet, vitesse trop haute ?)",
                                   origine_perdue=True, details={"galet_depasse": sur_galet})
        if not arrete:
            erreur = ErreurAxe("E31", "le fil d'impulsions ne s'arrête pas (PUL forcé à 0)",
                               origine_perdue=True)
        elif res.erreur is not None and erreur is None:
            erreur = ErreurAxe("E30", f"émission des pas impossible : {res.erreur!r}", origine_perdue=True)
        if not res.pas_exacts:
            # Arrêt au milieu d'un train (méthode « train ») : pas estimés.
            erreur = erreur or MouvementArrete()
            erreur.origine_perdue = True
        if erreur is None and evenement is None and mode in (MODE_CHERCHER, MODE_DEGAGER):
            pass                                     # budget épuisé : décidé par l'appelant
        elif erreur is None and mode in (MODE_TRAJET, MODE_ROTATION) and not res.complet:
            erreur = ErreurAxe("E31", f"mouvement incomplet : {res.pas} pas sur {res.budget} "
                                      f"({res.raison})", origine_perdue=translation)
        if erreur is not None:
            if erreur.origine_perdue:
                self._perdre_origine(erreur.texte)
            erreur.details.setdefault("pas", res.pas)
            erreur.details.setdefault("position_mm", self.position_mm())
            self._enregistrer_apres()
            _log.warning("%s %s : %s (pas %d, position %s)", axe, erreur.code, erreur.texte,
                         res.pas, erreur.details["position_mm"])
            raise erreur
        return res, evenement

    def _galet_depasse(self, nom: str) -> bool:
        """True si le galet est relâché sur CAPTEUR_LECTURES_ARRET lectures de suite,
        moteur arrêté (le chariot l'a dépassé). Lecture impossible : False (déjà signalé ailleurs)."""
        periode = 1.0 / cfg.FREQUENCE_LECTURE_ENTREES_HZ
        for _ in range(cfg.CAPTEUR_LECTURES_ARRET):
            try:
                if self._lire_capteurs()[nom]:
                    return False
            except OSError:
                return False
            time.sleep(periode)
        _log.error("galet %s dépassé : relâché moteur arrêté", nom)
        return True

    def _controler_intermediaire(self, actionne: bool) -> ErreurAxe | None:
        """Changement du capteur intermédiaire : E22 s'il est loin de sa position
        connue (seulement si la position est sûre)."""
        position = self.position_mm()
        _log.info("capteur intermédiaire %s à %s mm", "actionné" if actionne else "relâché", position)
        attendue = cfg.POSITION_INTERMEDIAIRE_MM
        if (attendue is None or position is None or not self._origine_faite
                or self._position_douteuse):
            return None
        largeur = getattr(cfg, "LARGEUR_INTERMEDIAIRE_MM", 0.0)   # copie vitis_machine : zone actionnée du galet
        tol = cfg.TOLERANCE_INTERMEDIAIRE_MM
        if not attendue - tol <= position <= attendue + largeur + tol:
            return ErreurAxe("E22", f"capteur intermédiaire vu à {position:.2f} mm, attendu entre "
                                    f"{attendue - tol:.1f} et {attendue + largeur + tol:.1f} mm",
                             origine_perdue=True)
        return None

    def _fin_mouvement(self, axe: str, sens: int, pas: int) -> None:
        """Reporte les pas émis sur la position, sous verrou (lecteurs d'état)."""
        with self._verrou_etat:
            if axe == cfg.AXE_TRANSLATION:
                if self._pas_translation is not None:
                    self._pas_translation += sens * pas
            else:
                self._pas_rotation += sens * pas
            self._mvt_axe = None
            self._mvt_depart = None
            self._mvt_sens = 0

    def _signaler_progression(self, axe: str) -> None:
        valeur = self.position_mm() if axe == cfg.AXE_TRANSLATION else self.angle_deg()
        try:
            self._progression(axe, valeur)
        except Exception as e:                       # noqa: BLE001 : ne jamais gêner le mouvement
            _log.error("progression : %r", e)

    # ═══════════════════════════════════════════════════════════════════════
    #  Outils
    # ═══════════════════════════════════════════════════════════════════════

    @contextmanager
    def _mouvement_exclusif(self):
        """Un seul mouvement à la fois : jamais translation et rotation ensemble."""
        if not self._verrou_mouvement.acquire(blocking=False):
            raise Refus("E04", "un mouvement est en cours")
        try:
            if self.en_mouvement:
                raise Refus("E04", "un fil d'impulsions tourne encore")
            yield
        finally:
            self._verrou_mouvement.release()

    def _exciter_moteurs(self) -> None:
        """Les deux moteurs excités au premier mouvement, jusqu'à l'arrêt du
        programme (LOGIQUE.md § 8) : la rotation tient la branche pendant une
        translation, et inversement."""
        change = False
        try:
            for axe in cfg.AXES:
                driver = cfg.DRIVER_DE_L_AXE[axe]
                if not self.materiel.est_excite(driver):
                    self.materiel.ecrire_ena(driver, True)
                    change = True
        except OSError as erreur:
            raise ErreurAxe("E30", f"écriture de ENA impossible : {erreur}", origine_perdue=True) from None
        if change:
            time.sleep(cfg.MOTEUR_ENA_AVANT_DIR_S)    # rotor calé avant DIR (V3 l. 281)
        self._moteurs_excites = True

    def _lire_confirme(self) -> dict[str, bool]:
        """État des galets confirmé par CAPTEUR_LECTURES_ARRET lectures identiques
        (au plus 10 essais) ; un galet instable est pris comme actionné (prudence)."""
        derniers: list[dict] = []
        try:
            for _ in range(10 * cfg.CAPTEUR_LECTURES_ARRET):
                derniers.append(self._lire_capteurs())
                derniers = derniers[-cfg.CAPTEUR_LECTURES_ARRET:]
                if len(derniers) == cfg.CAPTEUR_LECTURES_ARRET and all(d == derniers[0] for d in derniers):
                    return dict(derniers[0])
                time.sleep(1.0 / cfg.FREQUENCE_LECTURE_ENTREES_HZ)
        except OSError as erreur:
            raise ErreurAxe("E30", f"lecture des galets impossible : {erreur}", origine_perdue=True) from None
        return {nom: any(d[nom] for d in derniers) for nom in cfg.CAPTEURS}

    def _perdre_origine(self, raison: str) -> None:
        with self._verrou_etat:
            deja = not self._origine_faite and self._position_douteuse
            self._origine_faite = False
            self._position_douteuse = True
            self._indication_mm = None
        if not deja:
            _log.warning("origine perdue : %s", raison)

    def _position_enregistrable(self) -> float | None:
        return None if self._pas_translation is None else self._pas_translation / cfg.pas_par_mm()

    def _etat_persistant(self, en_mouvement: bool, destination_mm: float | None) -> base.EtatPersistant:
        return base.EtatPersistant(position_mm=self._position_enregistrable(),
                                   destination_mm=destination_mm,
                                   origine_faite=self._origine_faite and not self._position_douteuse,
                                   en_mouvement=en_mouvement, angle_deg=self.angle_deg())

    def _enregistrer_avant(self, destination_mm: float | None) -> None:
        """Position et destination enregistrées AVANT le mouvement (D 09/12).
        Échec : mouvement refusé (on ne bouge pas sans avoir noté la destination)."""
        try:
            self._enregistrer(self._etat_persistant(True, destination_mm))
        except OSError as erreur:
            raise ErreurAxe("E31", f"état non enregistré, mouvement refusé : {erreur}") from None

    def _enregistrer_apres(self) -> None:
        """État à l'arrêt. Un échec est journalisé (le mouvement est déjà fait)."""
        try:
            self._enregistrer(self._etat_persistant(False, self._position_enregistrable()))
        except OSError as erreur:
            _log.error("état non enregistré après le mouvement : %s", erreur)
