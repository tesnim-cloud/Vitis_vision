# -*- coding: utf-8 -*-
"""
essai_03_sens_origine_course.py : sens des moteurs, prise d'origine, course, distance d'arrêt.

Machine (14/12, config.py) : translation = driver 2, rotation = driver 1 ; galets NF
sur 0x26 (origine GPB3, fin GPB2, intermédiaire GPB4).
Lancement sans argument (Geany : F5). --simulation : déroulé sur PC (géométrie FICTIVE).
Utilise le vrai code des axes (vitis_rpi/axes.py) : mêmes sécurités que la production
(galets surveillés, budget de pas, arrêt sûr).

DANGER : pas de butée mécanique après les fins de course. Chaque partie demande une
confirmation écrite. Avoir la main sur l'AU pendant les mouvements de translation.

Parties (menu) :
  1. Sens de la rotation : +90°, on dit dans quel sens le mandrin a tourné.
  2. Sens de la translation : +2 mm lents ; le chariot doit s'ÉLOIGNER du galet d'origine.
  3. Prise d'origine (ordre 1 de production).
  4. Course, capteur intermédiaire, distance d'arrêt : depuis l'origine, avance lente
     jusqu'au galet de fin ; mesure où les galets sont vus et la distance parcourue
     après la détection. Puis nouvelle prise d'origine.
  5. Tout, translation seulement : 2, 3, 4 (14/12, demande de Julien : la rotation a un
     défaut mécanique ; elle reste disponible au choix 1 seul).
Le moteur de rotation est seulement excité (tenu), comme en production : il ne tourne pas.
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
DEPLACEMENT_SENS_MM = 2.0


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
        pas = self.axes.generateurs[T].pas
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


def partie_rotation(axes: Axes, rapport: ce.Rapport) -> None:
    ce.etape("1. SENS DE LA ROTATION")
    ce.info("Le mandrin va tourner de +90° (sens positif du code). Mains hors du mandrin.")
    if not ce.taper_mot("Prêt ?", "ROTATION"):
        return
    axes.rotation_rel(90.0)
    r = ce.demander("Vu depuis l'arrière du moteur, il a tourné : h = horaire, a = antihoraire, "
                    "n = pas bougé").lower()
    if r == "n":
        rapport.mesure(False, "rotation : rien n'a bougé (48 V ? driver ? DRIVER_DE_L_AXE ?)")
        return
    rapport.mesure(True, f"rotation : +90° = {'horaire' if r == 'h' else 'antihoraire'} "
                         "vu depuis l'arrière du moteur")
    if not ce.oui_non("Ce sens convient-il comme sens positif (à convenir avec Tesnim) ?", "o"):
        rapport.proposer_config(f"DIR_SENS_POSITIF[AXE_ROTATION] = {1 - cfg.DIR_SENS_POSITIF[R]}")
    axes.rotation_rel(-90.0)


def partie_sens_translation(axes: Axes, rapport: ce.Rapport) -> bool:
    ce.etape("2. SENS DE LA TRANSLATION")
    ce.info(f"Le chariot va avancer de {DEPLACEMENT_SENS_MM} mm LENTEMENT dans le sens positif du code.")
    ce.info("Il doit S'ÉLOIGNER du galet d'origine. Placer le chariot à au moins 10 mm des deux galets.")
    if not ce.taper_mot("Chariot loin des galets, main sur l'AU ?", "TRANSLATION"):
        return False
    ppm = cfg.pas_par_mm()
    n = max(1, round(DEPLACEMENT_SENS_MM * ppm))
    v = cfg.VITESSE_ORIGINE_LENTE_MM_S * 5 * ppm          # lent, mais visible
    v = min(v, cfg.FREQUENCE_PAS_MAX_SPS)
    with axes._mouvement_exclusif():
        axes._exciter_moteurs()
        axes._enregistrer_avant(destination_mm=None)
        axes._mouvement(T, +1, imp.profil_ferme_axe(T, n, v), n, MODE_TRAJET, None)
    r = ce.demander("Le chariot s'est-il ÉLOIGNÉ du galet d'origine ? o = oui, n = non (rapproché), "
                    "x = pas bougé").lower()
    if r == "o":
        rapport.mesure(True, "translation : le sens positif éloigne de l'origine")
        return True
    if r == "n":
        rapport.mesure(False, "translation : sens INVERSÉ. Reporter la ligne ci-dessous, relancer l'essai")
        rapport.proposer_config(f"DIR_SENS_POSITIF[AXE_TRANSLATION] = {1 - cfg.DIR_SENS_POSITIF[T]}")
    else:
        rapport.mesure(False, "translation : rien n'a bougé (48 V ? driver ? DRIVER_DE_L_AXE ?)")
    return False


def partie_origine(axes: Axes, rapport: ce.Rapport) -> bool:
    ce.etape("3. PRISE D'ORIGINE")
    ce.info("Recherche LENTE du galet d'origine, recul, passe lente, puis arrêt à "
            f"{cfg.MARGE_LIMITE_LOGICIELLE_MM} mm. Main sur l'AU.")
    ce.info("Si le chariot part vers le galet de FIN : appuyer sur l'AU, sens à corriger (partie 2).")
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
    ce.etape("4. COURSE, CAPTEUR INTERMÉDIAIRE, DISTANCE D'ARRÊT")
    if not axes.origine_faite:
        ce.info("Faire d'abord la prise d'origine (partie 3).")
        return
    ce.info("Le chariot va avancer jusqu'au galet de FIN et s'arrêter dessus.")
    ce.info("Mesurer AVANT, à la main, la place libre entre le galet de fin et le choc mécanique.")
    marge = ce.nombre("Place libre après le galet de fin (mm, mesurée)", None, 0.0, 1000.0)
    v_max = cfg.vitesse_max_mm_s()
    v = ce.nombre("Vitesse d'approche (mm/s ; commencer lent)", min(cfg.VITESSE_ORIGINE_RAPIDE_MM_S, v_max),
                  cfg.VITESSE_ORIGINE_LENTE_MM_S, v_max)
    if not ce.taper_mot(f"Avance jusqu'au galet de fin à {v:g} mm/s, main sur l'AU ?", "COURSE"):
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
    vu_fin = espion.premier(cfg.CAPTEUR_FIN)
    if erreur is None or erreur.code != "E20" or vu_fin is None:
        rapport.mesure(False, f"galet de fin non atteint proprement : {erreur.code if erreur else 'pas d’erreur'} "
                              f"{erreur or ''} (COURSE_MAX_RECHERCHE_MM = {cfg.COURSE_MAX_RECHERCHE_MM})")
        return
    course = depart_mm + vu_fin / ppm
    arret = (total - vu_fin) / ppm
    rapport.mesure(True, f"galet de fin vu à {course:.2f} mm de l'origine")
    rapport.mesure(arret < marge, f"distance d'arrêt après détection à {v:g} mm/s : {arret:.3f} mm "
                                  f"(place libre {marge:g} mm)")
    rapport.ecrire(f"MESURE : vitesse={v} mm/s course_galet_fin={course:.3f} mm arret={arret:.3f} mm")
    rapport.proposer_config(f"COURSE_NOMINALE_MM = {course:.1f}   # galet de fin vu (essai_03)")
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
    ce.titre("ESSAI 3 : SENS, ORIGINE, COURSE, DISTANCE D'ARRÊT" + ("  (SIMULATION)" if simulation else ""))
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
        ce.info("Vérifier que les DIP des DM860H donnent bien ces pas par tour.")
        ce.info(f"Translation sur le driver {cfg.DRIVER_DE_L_AXE[T]}, rotation sur le driver "
                f"{cfg.DRIVER_DE_L_AXE[R]} (config.py). La rotation est tenue, elle ne tourne pas, sauf choix 1.")
        while True:
            choix = ce.menu("Menu", [("1", "Sens de la rotation"), ("2", "Sens de la translation"),
                                     ("3", "Prise d'origine"), ("4", "Course et distance d'arrêt"),
                                     ("5", "Tout, translation seulement (2, 3, 4)")])
            try:
                if choix == "1":
                    partie_rotation(axes, rapport)
                if choix in ("2", "5"):
                    if not partie_sens_translation(axes, rapport) and choix == "5":
                        continue
                if choix in ("3", "5"):
                    if not partie_origine(axes, rapport) and choix == "5":
                        continue
                if choix in ("4", "5"):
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
