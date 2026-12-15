# -*- coding: utf-8 -*-
"""
essai_04_distances_capteurs.py : distances entre les trois capteurs de translation.

Demande de Julien (14/12/2026) : mesurer la distance relative entre chaque capteur
(galet d'origine, capteur intermédiaire, galet de coupe), et sa répétabilité.

Translation = driver 2 (config.py, 14/12). À faire APRÈS l'essai 3,
parties 1 à 3 (sens de la translation juste, prise d'origine qui marche).
Lancement sans argument (Geany : F5). --simulation : déroulé sur PC (géométrie FICTIVE).
Utilise le vrai code des axes (vitis_rpi/axes.py) : galets surveillés, budget de
pas, arrêt sûr, position enregistrée avant chaque mouvement.

Déroulé :
  1. Prise d'origine (ordre 1 de production) : 0 = galet d'origine.
  2. N allers-retours à vitesse constante et lente :
       aller  : origine → galet de COUPE (arrêt dessus, comme en production : E20) ;
       retour : galet de coupe → galet d'ORIGINE (arrêt dessus, E20).
     À chaque passage, l'essai note en pas où chaque capteur s'actionne et se relâche.
  3. Bilan : distances origine ↔ intermédiaire ↔ coupe, dans les deux sens, avec
     moyenne, mini, maxi et dispersion ; hystérésis de chaque capteur ; distance
     d'arrêt après chaque galet. Puis nouvelle prise d'origine.

Ce que la mesure contient : l'écart aller / retour d'un même capteur mélange
l'hystérésis du galet et le jeu de la vis ; l'essai ne peut pas les séparer.
Les distances d'un même sens (aller avec aller) ne contiennent pas le jeu.

DANGER : pas de butée mécanique après les fins de course. Main sur l'AU.
À la fin : lignes à reporter dans config.py (jamais écrites automatiquement).
"""

from __future__ import annotations

import statistics
import sys
import tempfile
from pathlib import Path

import commun_essais as ce

from vitis_rpi import base, impulsions as imp
from vitis_rpi import config as cfg
from vitis_rpi.axes import MODE_TRAJET, Axes, ErreurAxe, lire_capteurs_bruts
from vitis_rpi.materiel import autre_programme_actif, creer_materiel

T = cfg.AXE_TRANSLATION
O, I, F = cfg.CAPTEUR_ORIGINE, cfg.CAPTEUR_INTERMEDIAIRE, cfg.CAPTEUR_COUPE
NOMS = {O: "origine", I: "intermédiaire", F: "coupe"}
ALLERS_RETOURS_DEFAUT = 3
VITESSE_MESURE_MM_S = 5.0     # choix de l'essai (15/12) : galet situé à v / FREQUENCE_LECTURE_ENTREES_HZ près


class Espion:
    """Lecture des galets qui note chaque changement d'état et le nombre de pas
    émis à ce moment depuis le début du mouvement en cours."""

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

    def premier(self, nom: str, actionne: bool) -> int | None:
        for capteur, valeur, pas in self.changements:
            if capteur == nom and valeur == actionne:
                return pas
        return None


def passage(axes: Axes, espion: Espion, sens: int, v_sps: float, depart_pas: int) -> dict:
    """Un passage complet jusqu'au galet devant (arrêt E20). Renvoie les positions
    (en pas, repère de l'origine) des changements vus, et le total émis."""
    devant = F if sens > 0 else O
    budget = round(cfg.COURSE_MAX_RECHERCHE_MM * cfg.pas_par_mm())
    espion.reinitialiser()
    erreur = None
    with axes._mouvement_exclusif():
        axes._exciter_moteurs()
        axes._enregistrer_avant(destination_mm=None)
        try:
            axes._mouvement(T, sens, imp.profil_ouvert_axe(T, v_sps), budget, MODE_TRAJET, None)
        except ErreurAxe as e:
            erreur = e
    total = axes.generateurs[T].pas
    if erreur is None or erreur.code != "E20" or espion.premier(devant, True) is None:
        quoi = f"{erreur.code} {erreur}" if erreur else "aucun galet atteint"
        raise ErreurAxe("E21", f"galet {NOMS[devant]} non atteint proprement : {quoi} "
                               f"(COURSE_MAX_RECHERCHE_MM = {cfg.COURSE_MAX_RECHERCHE_MM})")
    vus = {}
    for nom in (O, I, F):
        for actionne in (True, False):
            p = espion.premier(nom, actionne)
            if p is not None:
                vus[(nom, actionne)] = depart_pas + sens * p
    return {"vus": vus, "total": total, "arret": total - espion.premier(devant, True),
            "fin_pas": depart_pas + sens * total}


def stats(valeurs: list[float]) -> str:
    if not valeurs:
        return "non vu"
    moy = statistics.fmean(valeurs)
    return (f"moy {moy:.3f} mm, mini {min(valeurs):.3f}, maxi {max(valeurs):.3f}, "
            f"dispersion {max(valeurs) - min(valeurs):.3f} mm (n = {len(valeurs)})")


def bilan(passages_aller: list[dict], passages_retour: list[dict], rapport: ce.Rapport,
          marge_fin: float, marge_origine: float, v: float) -> None:
    ppm = cfg.pas_par_mm()

    def pos(p: dict, nom: str, actionne: bool) -> float | None:
        x = p["vus"].get((nom, actionne))
        return None if x is None else x / ppm

    def serie(liste, nom, actionne):
        return [x for x in (pos(p, nom, actionne) for p in liste) if x is not None]

    ce.etape("BILAN (positions en mm, 0 = galet d'origine vu par la prise d'origine)")
    lignes = [
        ("aller  : intermédiaire actionné", serie(passages_aller, I, True)),
        ("aller  : intermédiaire relâché", serie(passages_aller, I, False)),
        ("aller  : coupe actionné", serie(passages_aller, F, True)),
        ("aller  : origine relâché", serie(passages_aller, O, False)),
        ("retour : coupe relâché", serie(passages_retour, F, False)),
        ("retour : intermédiaire actionné", serie(passages_retour, I, True)),
        ("retour : intermédiaire relâché", serie(passages_retour, I, False)),
        ("retour : origine actionné", serie(passages_retour, O, True)),
    ]
    for libelle, valeurs in lignes:
        rapport.mesure(None, f"{libelle} : {stats(valeurs)}")
    ce.info("(Au 1er aller, l'origine est déjà relâchée au départ : son relâchement n'est vu qu'aux allers suivants.)")

    # Distances relatives dans un même sens (sans le jeu de la vis).
    def ecarts(liste, a, b):
        res = []
        for p in liste:
            xa, xb = pos(p, *a), pos(p, *b)
            if xa is not None and xb is not None:
                res.append(xb - xa)
        return res

    ce.etape("DISTANCES ENTRE CAPTEURS (même sens : sans le jeu de la vis)")
    # Aller : l'origine n'est vue que par son relâchement ; au retour, par son actionnement.
    course = []
    for aller, retour in zip(passages_aller, passages_retour):
        xf, xo = pos(aller, F, True), pos(retour, O, True)
        if xf is not None and xo is not None:
            course.append(xf - xo)
    distances = {
        "origine → intermédiaire (aller, relâché origine → actionné inter.)": ecarts(passages_aller, (O, False), (I, True)),
        "intermédiaire → coupe (aller, actionnements)": ecarts(passages_aller, (I, True), (F, True)),
        "origine → intermédiaire (retour, actionnements)": ecarts(passages_retour, (O, True), (I, True)),
        "intermédiaire → coupe (retour, relâché coupe → actionné inter.)": [-x for x in ecarts(passages_retour, (F, False), (I, True))],
        "course : origine actionné (retour n) → coupe actionné (aller n)": course,
    }
    for libelle, valeurs in distances.items():
        rapport.mesure(None, f"{libelle} : {stats(valeurs)}")

    ce.etape("ÉCART ALLER / RETOUR d'un même capteur (largeur actionnée ou hystérésis, + jeu de la vis)")
    ia, ir = serie(passages_aller, I, True), serie(passages_retour, I, True)
    if ia and ir:
        h_inter = statistics.fmean(ia) - statistics.fmean(ir)
        rapport.mesure(None, f"intermédiaire : actionné à l'aller {statistics.fmean(ia):.3f} mm, "
                             f"au retour {statistics.fmean(ir):.3f} mm, écart {h_inter:+.3f} mm "
                             "(largeur de la zone où il est actionné + jeu)")
    fa, fr = serie(passages_aller, F, True), serie(passages_retour, F, False)
    if fa and fr:
        rapport.mesure(None, f"coupe : actionné {statistics.fmean(fa):.3f} mm, relâché au retour "
                             f"{statistics.fmean(fr):.3f} mm, écart {statistics.fmean(fa) - statistics.fmean(fr):+.3f} mm")
    oa, orr = serie(passages_aller, O, False), serie(passages_retour, O, True)
    if oa and orr:
        rapport.mesure(None, f"origine : relâché à l'aller {statistics.fmean(oa):.3f} mm, actionné au retour "
                             f"{statistics.fmean(orr):.3f} mm, écart {statistics.fmean(oa) - statistics.fmean(orr):+.3f} mm")

    ce.etape(f"DISTANCE D'ARRÊT APRÈS LE GALET à {v:g} mm/s")
    arret_fin = [p["arret"] / ppm for p in passages_aller]
    arret_or = [p["arret"] / ppm for p in passages_retour]
    if arret_fin:
        rapport.mesure(max(arret_fin) < marge_fin, f"après le galet de coupe : {stats(arret_fin)} "
                                                    f"(place libre {marge_fin:g} mm)")
    if arret_or:
        rapport.mesure(max(arret_or) < marge_origine, f"après le galet d'origine : {stats(arret_or)} "
                                                       f"(place libre {marge_origine:g} mm)")

    # Lignes de config proposées.
    if fa:
        course = statistics.fmean(fa)
        rapport.proposer_config(f"COURSE_NOMINALE_MM = {course:.1f}   # galet de coupe vu à l'aller (essai_04)")
        rapport.proposer_config(f"COURSE_MAX_RECHERCHE_MM = {course * 1.1:.0f}   # course + 10 %")
    if ia or ir:
        toutes = ia + ir
        milieu = (min(toutes) + max(toutes)) / 2
        demi = (max(toutes) - min(toutes)) / 2
        rapport.proposer_config(f"POSITION_INTERMEDIAIRE_MM = {milieu:.1f}   # milieu aller / retour (essai_04)")
        # [H] tolérance : demi-écart vu + 1 mm de marge, jamais sous la valeur actuelle.
        tol = max(cfg.TOLERANCE_INTERMEDIAIRE_MM, round(demi + 1.0, 1))
        rapport.proposer_config(f"TOLERANCE_INTERMEDIAIRE_MM = {tol:.1f}   # demi-écart vu {demi:.2f} mm + 1 mm [H]")


def mesurer(axes: Axes, espion: Espion, rapport: ce.Rapport) -> None:
    ce.etape("1. PRÉPARATION")
    ce.info("Mesurer AVANT, à la main, la place libre entre chaque galet et le choc mécanique.")
    marge_fin = ce.nombre("Place libre après le galet de COUPE (mm)", None, 0.0, 1000.0)
    marge_origine = ce.nombre("Place libre après le galet d'ORIGINE (mm)", None, 0.0, 1000.0)
    v_max = cfg.vitesse_max_mm_s()
    ce.info(f"Précision d'une position de galet : vitesse / lecture des galets "
            f"({cfg.FREQUENCE_LECTURE_ENTREES_HZ} par s, à vérifier) ; à {VITESSE_MESURE_MM_S:g} mm/s : "
            f"{VITESSE_MESURE_MM_S / cfg.FREQUENCE_LECTURE_ENTREES_HZ:.3f} mm.")
    v = ce.nombre("Vitesse constante des passages (mm/s ; lente = mesure plus fine)",
                  max(cfg.VITESSE_ORIGINE_LENTE_MM_S, min(VITESSE_MESURE_MM_S, v_max)),
                  cfg.VITESSE_ORIGINE_LENTE_MM_S, v_max)
    n = int(ce.nombre("Nombre d'allers-retours", ALLERS_RETOURS_DEFAUT, 1, 20))
    course_est = cfg.COURSE_NOMINALE_MM or cfg.COURSE_MAX_RECHERCHE_MM
    duree_min = 2 * n * course_est / v / 60
    ce.info(f"Durée estimée : environ {duree_min:.0f} min (course {'connue' if cfg.COURSE_NOMINALE_MM else 'inconnue : borne haute'} "
            f"{course_est:g} mm à {v:g} mm/s).")
    ce.info(f"Résolution : {1 / cfg.pas_par_mm():.5f} mm par pas ; lecture des galets toutes les "
            f"{1000 / cfg.FREQUENCE_LECTURE_ENTREES_HZ:g} ms = {v / cfg.FREQUENCE_LECTURE_ENTREES_HZ:.4f} mm à cette vitesse.")
    rapport.ecrire(f"MESURE : vitesse={v} mm/s allers_retours={n} place_fin={marge_fin} place_origine={marge_origine}")

    ce.etape("2. PRISE D'ORIGINE")
    if not ce.taper_mot("Prise d'origine, main sur l'AU ?", "ORIGINE"):
        return
    try:
        b = axes.origine()
    except ErreurAxe as e:
        rapport.mesure(False, f"origine : {e.code} {e} (faire l'essai 3, parties 2 et 3)")
        return
    rapport.mesure(True, f"origine faite ; position {b.position_mm:.3f} mm")

    ce.etape("3. ALLERS-RETOURS")
    if not ce.taper_mot(f"{n} aller(s)-retour(s) entre les galets à {v:g} mm/s, main sur l'AU ?", "DISTANCES"):
        return
    ppm = cfg.pas_par_mm()
    v_sps = v * ppm
    position = round((axes.position_mm() or 0.0) * ppm)
    allers, retours = [], []
    try:
        for i in range(1, n + 1):
            ce.info(f"Aller {i}/{n} vers le galet de coupe…")
            p = passage(axes, espion, +1, v_sps, position)
            position = p["fin_pas"]
            allers.append(p)
            rapport.ecrire(f"aller {i} : " + ", ".join(f"{NOMS[k]} {'act' if a else 'rel'}={x / ppm:.3f}"
                                                    for (k, a), x in sorted(p["vus"].items())))
            ce.info(f"Retour {i}/{n} vers le galet d'origine…")
            p = passage(axes, espion, -1, v_sps, position)
            position = p["fin_pas"]
            retours.append(p)
            rapport.ecrire(f"retour {i} : " + ", ".join(f"{NOMS[k]} {'act' if a else 'rel'}={x / ppm:.3f}"
                                                     for (k, a), x in sorted(p["vus"].items())))
            # Dérive : l'origine revue au retour doit rester près de 0.
            x_o = p["vus"].get((O, True))
            if x_o is not None:
                ce.info(f"  origine revue à {x_o / ppm:+.3f} mm (0 attendu : écart = jeu + hystérésis + pas perdus)")
    except ErreurAxe as e:
        rapport.mesure(False, f"passage interrompu : {e.code} {e}")
    finally:
        if allers or retours:
            bilan(allers, retours, rapport, marge_fin, marge_origine, v)
    ce.info("L'origine est perdue (arrêt sur un galet, comme en production).")
    if ce.oui_non("Refaire la prise d'origine maintenant ?", "o"):
        try:
            axes.origine()
            rapport.mesure(True, "origine refaite")
        except ErreurAxe as e:
            rapport.mesure(False, f"origine : {e.code} {e}")


def appliquer_simulation() -> None:
    """Réglages FICTIFS du simulateur (client_pc/simulateur_rpi.py) : déroulé rapide sur PC."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client_pc"))
    from simulateur_rpi import appliquer_reglages_simulateur   # noqa: PLC0415
    appliquer_reglages_simulateur()
    cfg.POSITION_INTERMEDIAIRE_MM = None   # ce que l'essai mesure


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 4 : DISTANCES ENTRE LES CAPTEURS DE TRANSLATION" + ("  (SIMULATION)" if simulation else ""))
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
    rapport = ce.Rapport("essai_04", simulation)
    rapport.ecrire(f"réglages : PAS_PAR_TOUR={cfg.PAS_PAR_TOUR} DRIVER_DE_L_AXE={cfg.DRIVER_DE_L_AXE} "
                   f"DIR_SENS_POSITIF={cfg.DIR_SENS_POSITIF} CAPTEURS={cfg.CAPTEURS_TRANSLATION}")
    chemin_etat = (Path(tempfile.gettempdir()) / "vitis_essai04_etat.json") if simulation else cfg.CHEMIN_ETAT
    m = creer_materiel(simulation)
    code = 0
    try:
        m.ouvrir()
        axes = Axes(m, enregistrer_etat=lambda e: base.ecrire_etat(e, chemin_etat))
        espion = Espion(axes, m)
        axes._lire_capteurs = espion
        ce.info(f"Translation : {cfg.PAS_PAR_TOUR[T]} pas/tr, vis {cfg.PAS_VIS_MM} mm "
                f"= {cfg.pas_par_mm():.1f} pas/mm ; vitesse max {cfg.vitesse_max_mm_s():.2f} mm/s.")
        mesurer(axes, espion, rapport)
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
