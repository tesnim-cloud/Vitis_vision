# -*- coding: utf-8 -*-
"""
essai_05_validation_translation.py : validation de la translation en un seul lancement.

Demandé par Julien le 15/12 : les essais 3 et 4 refaits sans rien régler, après les
corrections du jour (paquets tx_pulse sans trou, galets jamais dépassés, origine plus rapide).
  1. Prise d'origine chronométrée (recherche, dégagement, recul, passe lente).
  2. ALLERS_RETOURS allers-retours à VITESSE_MM_S entre le galet d'origine et le galet de coupe.
  3. Bilan :
     - course (galet de coupe vu à l'aller) comparée à COURSE_NOMINALE_MM ;
     - capteur intermédiaire vu dans les deux sens (galet à roulette : position selon le sens),
       milieu et tolérance proposés ;
     - arrêt après chaque galet d'origine ou de coupe : au plus la moitié de SURCOURSE_GALET_MM,
       et galet encore actionné moteur arrêté (sinon E22 : galet dépassé) ;
     - origine revue au retour : écart au 0.
  4. Prise d'origine finale (la machine reste prête).
Réutilise le code de l'essai 4 (passages, espion, bilan). Rien n'est écrit dans config.py.
--simulation : déroulé sur PC.
"""

from __future__ import annotations

import statistics
import sys
import tempfile
import time
from pathlib import Path

import commun_essais as ce
import essai_04_distances_capteurs as e4

from vitis_rpi import base, impulsions as imp
from vitis_rpi import config as cfg
from vitis_rpi.axes import Axes, ErreurAxe
from vitis_rpi.materiel import autre_programme_actif, creer_materiel

T = cfg.AXE_TRANSLATION
O, I, C = cfg.CAPTEUR_ORIGINE, cfg.CAPTEUR_INTERMEDIAIRE, cfg.CAPTEUR_COUPE
VITESSE_MM_S = 5.0            # choix de l'essai (15/12) : vitesse proposée des essais 3 et 4
ALLERS_RETOURS = 3            # choix de l'essai (15/12)
ORIGINE_MAX_S = 90.0          # [H] objectif après le dégagement à 2 mm/s (avant : 97 s depuis la coupe)
ECART_COURSE_MAX_MM = 0.5     # [H] course revue / COURSE_NOMINALE_MM


def origine_chronometree(axes: Axes, rapport: ce.Rapport, quand: str) -> bool:
    try:
        b = axes.origine()
    except ErreurAxe as e:
        rapport.mesure(False, f"origine ({quand}) : {e.code} {e}")
        return False
    rapport.mesure(b.duree_s <= ORIGINE_MAX_S, f"origine ({quand}) en {b.duree_s:.1f} s "
                                                f"(objectif {ORIGINE_MAX_S:g} s) ; position {b.position_mm:.3f} mm")
    return True


def valider(axes: Axes, espion: e4.Espion, rapport: ce.Rapport, v: float = VITESSE_MM_S,
            n: int = ALLERS_RETOURS) -> None:
    v = min(v, cfg.vitesse_max_mm_s())
    marge = cfg.SURCOURSE_GALET_MM / 2
    course = cfg.COURSE_NOMINALE_MM or cfg.COURSE_MAX_RECHERCHE_MM
    ce.etape("0. CE QUE FAIT L'ESSAI")
    ce.info(f"Origine chronométrée, puis {n} allers-retours à {v:g} mm/s entre les galets d'origine "
            f"et de coupe (course {course:g} mm), bilan, puis origine finale.")
    ce.info(f"Durée : environ {(2 * n * course / v + 2 * ORIGINE_MAX_S) / 60:.0f} min. "
            f"Arrêt après un galet : au plus {marge:g} mm (moitié de la surcourse "
            f"{cfg.SURCOURSE_GALET_MM:g} mm), galet encore actionné.")
    rapport.ecrire(f"MESURE : vitesse={v} mm/s allers_retours={n} course_config={cfg.COURSE_NOMINALE_MM} "
                   f"surcourse={cfg.SURCOURSE_GALET_MM}")
    if not ce.taper_mot("Main sur l'AU, programme de Tesnim fermé ?", "VALIDATION"):
        return

    ce.etape("1. PRISE D'ORIGINE")
    if not origine_chronometree(axes, rapport, "départ"):
        return

    ce.etape("2. ALLERS-RETOURS")
    ppm = cfg.pas_par_mm()
    v_sps = v * ppm
    position = round((axes.position_mm() or 0.0) * ppm)
    allers, retours = [], []
    try:
        for i in range(1, n + 1):
            ce.info(f"Aller {i}/{n} vers le galet de coupe…")
            p = e4.passage(axes, espion, +1, v_sps, position)
            position = p["fin_pas"]
            allers.append(p)
            ce.info(f"  coupe vue à {p['vus'][(C, True)] / ppm:.3f} mm, arrêt {p['arret'] / ppm:.3f} mm après")
            ce.info(f"Retour {i}/{n} vers le galet d'origine…")
            p = e4.passage(axes, espion, -1, v_sps, position)
            position = p["fin_pas"]
            retours.append(p)
            ce.info(f"  origine vue à {p['vus'][(O, True)] / ppm:+.3f} mm (0 attendu), "
                    f"arrêt {p['arret'] / ppm:.3f} mm après")
    except ErreurAxe as e:
        rapport.mesure(False, f"passage interrompu : {e.code} {e}")
    if allers or retours:
        e4.bilan(allers, retours, rapport, marge, marge, v)

    ce.etape("3. VALIDATION")
    coupe = [p["vus"][(C, True)] / ppm for p in allers if (C, True) in p["vus"]]
    if coupe and cfg.COURSE_NOMINALE_MM is not None:
        ecart = statistics.fmean(coupe) - cfg.COURSE_NOMINALE_MM
        rapport.mesure(abs(ecart) <= ECART_COURSE_MAX_MM,
                       f"course revue {statistics.fmean(coupe):.2f} mm, config {cfg.COURSE_NOMINALE_MM} mm, "
                       f"écart {ecart:+.2f} mm (au plus {ECART_COURSE_MAX_MM} mm)")
    zero = [p["vus"][(O, True)] / ppm for p in retours if (O, True) in p["vus"]]
    if zero:
        rapport.mesure(None, f"origine revue au retour à {v:g} mm/s : {e4.stats(zero)} "
                             "(0 = passe lente à 0,2 mm/s ; même sens d'arrivée)")
    inter = [p["vus"][(I, True)] / ppm for p in allers + retours if (I, True) in p["vus"]]
    if inter:
        rapport.mesure(None, f"intermédiaire vu de {min(inter):.2f} à {max(inter):.2f} mm selon le sens "
                             "(seul galet traversé)")
    arrets = [p["arret"] / ppm for p in allers + retours]
    if arrets:
        rapport.mesure(max(arrets) <= marge, f"arrêt après galet au plus {max(arrets):.3f} mm "
                                             f"(limite {marge:g} mm) ; aucun galet dépassé")

    ce.etape("4. ORIGINE FINALE")
    origine_chronometree(axes, rapport, "fin")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 5 : VALIDATION DE LA TRANSLATION" + ("  (SIMULATION)" if simulation else ""))
    if simulation:
        e4.appliquer_simulation()
    else:
        occupe = autre_programme_actif()
        if occupe:
            ce.info(f"NON LANCÉ : {occupe}")
            ce.attendre_fin_fenetre()
            return 3
    cfg.verifier_config()
    imp.preparer_processus()
    rapport = ce.Rapport("essai_05", simulation)
    chemin_etat = (Path(tempfile.gettempdir()) / "vitis_essai05_etat.json") if simulation else cfg.CHEMIN_ETAT
    m = creer_materiel(simulation)
    code = 0
    debut = time.monotonic()
    try:
        m.ouvrir()
        axes = Axes(m, enregistrer_etat=lambda e: base.ecrire_etat(e, chemin_etat))
        espion = e4.Espion(axes, m)
        axes._lire_capteurs = espion
        valider(axes, espion, rapport)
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
    ce.info(f"Durée totale : {(time.monotonic() - debut) / 60:.1f} min.")
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
