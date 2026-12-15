# -*- coding: utf-8 -*-
"""
essai_03_origine_course.py : prise d'origine, course, capteur intermédiaire, distance d'arrêt.

Translation = driver 2 (config.py, 14/12). À faire APRÈS l'essai 1 (sens + reporté dans
config.py). Sans menu : origine, puis course jusqu'au galet de coupe, puis origine.
Utilise le vrai code des axes (vitis_rpi/axes.py) : mêmes sécurités que la production
(galets surveillés, budget de pas, arrêt sûr). --simulation : déroulé sur PC.
DANGER : pas de butée mécanique après les fins de course. Main sur l'AU.
À la fin : lignes à reporter dans config.py (jamais écrites automatiquement).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import commun_essais as ce

from vitis_rpi import base, impulsions as imp
from vitis_rpi import config as cfg
from vitis_rpi.axes import MODE_TRAJET, Axes, ErreurAxe, lire_capteurs_bruts
from vitis_rpi.materiel import autre_programme_actif, creer_materiel

T, R = cfg.AXE_TRANSLATION, cfg.AXE_ROTATION


class Espion:
    """Lecture des galets qui note où (en pas émis) chaque galet change d'état."""

    def __init__(self, axes: Axes, materiel) -> None:
        self.axes, self.materiel = axes, materiel
        self.reinitialiser()

    def reinitialiser(self) -> None:
        self.precedent: dict | None = None
        self.changements: list[tuple[str, bool, int]] = []   # (capteur, actionné, pas émis)

    def __call__(self) -> dict:
        etats = lire_capteurs_bruts(self.materiel)
        pas = self.axes.generateurs[T].pas_estimes   # palier en cours compris (tx_pulse)
        if self.precedent is not None:
            for nom, valeur in etats.items():
                if valeur != self.precedent[nom]:
                    self.changements.append((nom, valeur, pas))
        self.precedent = dict(etats)
        return etats

    def premier(self, nom: str, actionne: bool = True) -> int | None:
        for capteur, valeur, pas in self.changements:
            if capteur == nom and valeur == actionne:
                return pas
        return None


def partie_origine(axes: Axes, rapport: ce.Rapport) -> bool:
    ce.etape("1. PRISE D'ORIGINE")
    ce.info(f"Recherche du galet d'origine à {cfg.VITESSE_ORIGINE_RECHERCHE_MM_S:g} mm/s, recul, "
            f"passe lente à {cfg.VITESSE_ORIGINE_LENTE_MM_S:g} mm/s (elle fixe le 0), puis arrêt à "
            f"{cfg.MARGE_LIMITE_LOGICIELLE_MM} mm. Main sur l'AU.")
    ce.info("Si le chariot part vers le galet de COUPE : appuyer sur l'AU, sens à corriger (essai 1).")
    if not ce.taper_mot("Prêt ?", "ORIGINE"):
        return False
    try:
        bilan = axes.origine()
    except ErreurAxe as e:
        rapport.mesure(False, f"origine : {e.code} {e}")
        return False
    rapport.mesure(True, f"origine faite en {bilan.duree_s:.1f} s ; position {bilan.position_mm:.3f} mm")
    return True


def partie_course(axes: Axes, espion: Espion, rapport: ce.Rapport) -> None:
    ce.etape("2. COURSE, CAPTEUR INTERMÉDIAIRE, DISTANCE D'ARRÊT")
    if not axes.origine_faite:
        ce.info("Faire d'abord la prise d'origine.")
        return
    ce.info("Le chariot va avancer jusqu'au galet de COUPE et s'arrêter dessus.")
    ce.info("Mesurer AVANT, à la main, la place libre entre le galet de coupe et le choc mécanique.")
    marge = ce.nombre("Place libre après le galet de coupe (mm, mesurée)", None, 0.0, 1000.0)
    v_max = cfg.vitesse_max_mm_s()
    d = 2 * cfg.DUREE_SEGMENT_TRAIN_S
    ce.info(f"tx_pulse : arrêt jusqu'à vitesse x {d:g} s après le galet (à 5 mm/s : {5 * d:.2f} mm, "
            f"à 10 mm/s : {10 * d:.2f} mm). Position du galet : à vitesse / "
            f"{cfg.FREQUENCE_LECTURE_ENTREES_HZ} près.")
    v = ce.nombre("Vitesse d'approche (mm/s ; commencer lent)", min(cfg.VITESSE_ORIGINE_RAPIDE_MM_S, v_max),
                  cfg.VITESSE_ORIGINE_LENTE_MM_S, v_max)
    if not ce.taper_mot(f"Avance jusqu'au galet de coupe à {v:g} mm/s, main sur l'AU ?", "COURSE"):
        return
    ppm = cfg.pas_par_mm()
    depart_mm = axes.position_mm() or 0.0
    budget = round(cfg.COURSE_MAX_RECHERCHE_MM * ppm)
    espion.reinitialiser()
    gen = axes.generateurs[T]
    erreur = None
    with axes._mouvement_exclusif():
        axes._enregistrer_avant(destination_mm=None)
        try:
            axes._mouvement(T, +1, imp.profil_ouvert_axe(T, v * ppm), budget, MODE_TRAJET, None)
        except ErreurAxe as e:
            erreur = e
    total = gen.pas
    vu_fin = espion.premier(cfg.CAPTEUR_COUPE)
    if erreur is None or erreur.code != "E20" or vu_fin is None:
        rapport.mesure(False, f"galet de coupe non atteint proprement : {erreur.code if erreur else 'pas d’erreur'} "
                              f"{erreur or ''} (COURSE_MAX_RECHERCHE_MM = {cfg.COURSE_MAX_RECHERCHE_MM})")
        return
    course = depart_mm + vu_fin / ppm
    arret = (total - vu_fin) / ppm
    rapport.mesure(True, f"galet de coupe vu à {course:.2f} mm de l'origine")
    rapport.mesure(arret < marge, f"distance d'arrêt après détection à {v:g} mm/s : {arret:.3f} mm "
                                  f"(place libre {marge:g} mm)")
    rapport.ecrire(f"MESURE : vitesse={v} mm/s course_galet_fin={course:.3f} mm arret={arret:.3f} mm")
    rapport.proposer_config(f"COURSE_NOMINALE_MM = {course:.1f}   # galet de coupe vu (essai_03)")
    inter = espion.premier(cfg.CAPTEUR_INTERMEDIAIRE, True)
    inter_off = espion.premier(cfg.CAPTEUR_INTERMEDIAIRE, False)
    if inter is not None:
        pos = depart_mm + inter / ppm
        texte = f"capteur intermédiaire actionné à {pos:.2f} mm"
        if inter_off is not None:
            texte += f", relâché à {depart_mm + inter_off / ppm:.2f} mm"
        rapport.mesure(True, texte)
        rapport.proposer_config(f"POSITION_INTERMEDIAIRE_MM = {pos:.1f}   # essai_03")
    else:
        rapport.mesure(None, "capteur intermédiaire jamais vu sur la course")
    rapport.proposer_config(f"COURSE_MAX_RECHERCHE_MM = {course * 1.1:.0f}   # course + 10 %")
    ce.info("L'origine est perdue (arrêt sur un fin de course, comme en production).")
    if ce.oui_non("Refaire la prise d'origine maintenant ?", "o"):
        partie_origine(axes, rapport)


def appliquer_simulation() -> None:
    """Réglages FICTIFS du simulateur (client_pc/simulateur_rpi.py) : déroulé rapide sur PC."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client_pc"))
    from simulateur_rpi import appliquer_reglages_simulateur   # noqa: PLC0415
    appliquer_reglages_simulateur()
    cfg.COURSE_NOMINALE_MM = None          # la course est ce que l'essai mesure


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 3 : ORIGINE, COURSE, DISTANCE D'ARRÊT" + ("  (SIMULATION)" if simulation else ""))
    if simulation:
        appliquer_simulation()
    else:
        occupe = autre_programme_actif()
        if occupe:
            ce.info(f"NON LANCÉ : {occupe}")
            ce.attendre_fin_fenetre()
            return 3
    cfg.verifier_config()
    imp.preparer_processus()
    rapport = ce.Rapport("essai_03", simulation)
    rapport.ecrire(f"réglages : PAS_PAR_TOUR={cfg.PAS_PAR_TOUR} DRIVER_DE_L_AXE={cfg.DRIVER_DE_L_AXE} "
                   f"DIR_SENS_POSITIF={cfg.DIR_SENS_POSITIF}")
    chemin_etat = (Path(tempfile.gettempdir()) / "vitis_essai03_etat.json") if simulation else cfg.CHEMIN_ETAT
    m = creer_materiel(simulation)
    code = 0
    try:
        m.ouvrir()
        axes = Axes(m, enregistrer_etat=lambda e: base.ecrire_etat(e, chemin_etat))
        espion = Espion(axes, m)
        axes._lire_capteurs = espion
        ce.info(f"Translation : {cfg.PAS_PAR_TOUR[T]} pas/tr, vis {cfg.PAS_VIS_MM} mm "
                f"= {cfg.pas_par_mm():.1f} pas/mm ; vitesse max {cfg.vitesse_max_mm_s():.2f} mm/s.")
        ce.info("Vérifier que les DIP des DM860T donnent bien ces pas par tour.")
        ce.info(f"Translation sur le driver {cfg.DRIVER_DE_L_AXE[T]}, rotation sur le driver "
                f"{cfg.DRIVER_DE_L_AXE[R]} (config.py). La rotation est tenue, elle ne tourne pas.")
        try:
            if partie_origine(axes, rapport):
                partie_course(axes, espion, rapport)
        except ErreurAxe as e:
            rapport.mesure(False, f"mouvement interrompu : {e.code} {e}")
    except ce.Quitter:
        ce.info("Fin demandée.")
    except KeyboardInterrupt as e:
        ce.info(f"ARRÊT ({e.__class__.__name__}).")
    except OSError as e:
        rapport.mesure(False, f"erreur matérielle : {e}")
        code = 1
    finally:
        if m.fermer():
            ce.info("État sûr : relais à 0, moteurs libres.")
        else:
            ce.info("ATTENTION : état sûr non confirmé. Appuyer sur l'AU.")
            code = 1
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
