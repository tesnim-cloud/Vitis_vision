#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_01_sens_vitesse.py : sens et vitesse d'un moteur. Court, sans menu.

Machine (14/12, config.py) : translation = driver 2, rotation = driver 1.
Déroulé :
  1. Choix du moteur : t (translation) ou r (rotation). Translation : place libre jusqu'au
     galet le plus proche (mesurée).
  2. SENS : petit mouvement avec DIR = 0 (1/4 de tour moteur ou 90° du mandrin), on dit dans
     quel sens, retour.
  3. ÉTALONNAGE (translation) : 1 tour moteur exact, on mesure l'avance du chariot (pied à
     coulisse). Les vitesses en mm/s qui suivent utilisent cette mesure.
  4. VITESSES : aller-retour court à chaque vitesse ; on répond o (propre), s (saccade,
     bruit) ou d (décroché). Entrée = vitesse suivante proposée ; f = fin.
À la fin : lignes à reporter dans config.py (jamais écrites automatiquement).
Émission : lgpio.tx_pulse (banc_moteurs.py). --simulation : faux matériel (PC).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import banc_moteurs as bm      # noqa: E402
import commun_essais as ce     # noqa: E402

SENS_TOUR = 0.25                         # choix de l'essai : 1/4 de tour moteur, quel que soit le pas
SENS_TOURS_S = 0.25                      # lent, visible
ETALON_TOURS = 1                         # étalonnage : 1 tour moteur exact
ETALON_TOURS_S = 0.25                    # lent (4 s)
PLACE_MIN_MM = 12.0                      # choix de l'essai : place pour 1 tour si l'avance va jusqu'à 10 mm
SENS_DEG, SENS_DEG_S = 90.0, 45.0
VITESSES_MM_S = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15)   # paliers proposés (choix de l'essai)
VITESSES_TR_MIN = (10, 30, 60, 90, 120, 180, 240, 300)
COURSE_VITESSE_MAX_MM = 20.0             # aller-retour court (choix de l'essai)
TOURS_VITESSE = 2                        # rotation : 2 tours aller, 2 tours retour
MARGE_FREQUENCE = 0.8                    # [H] limite retenue = 80 % de la plus haute propre


def choix(question: str, permis: str, defaut: str | None = None) -> str:
    while True:
        r = ce.demander(question, defaut).lower()
        if r and r in permis:
            return r
        ce.info(f"Répondre : {', '.join(permis)}.")


def sens(banc: bm.Banc, axe: str, rapport: ce.Rapport) -> bool:
    ce.etape("1. SENS")
    T = axe == banc.T
    if T:
        ce.info(f"DIR = 0 : le moteur va faire {SENS_TOUR:g} tour ({round(SENS_TOUR * banc.pas_par_tour(axe))} pas), puis revenir.")
    else:
        ce.info(f"DIR = 0 : le mandrin va tourner de {SENS_DEG:g}°, puis revenir.")
    ce.demander("Entrée pour lancer", "")
    mv = tours(banc, axe, 0, SENS_TOUR, SENS_TOURS_S) if T else banc.tourner_deg(0, SENS_DEG, SENS_DEG_S)
    if mv.galet:
        rapport.mesure(False, f"galet actionné ({mv.galet}) : chariot trop près, le ramener au milieu")
        return False
    if T:
        r = choix("Le chariot s'est : e = ÉLOIGNÉ du galet d'origine, r = RAPPROCHÉ, n = pas bougé", "ern")
    else:
        r = choix("Vu de l'ARRIÈRE du moteur, il a tourné : h = horaire, a = antihoraire, n = pas bougé", "han")
    if r == "n":
        rapport.mesure(False, f"rien n'a bougé (48 V ? câble ? driver {banc.numero_driver(axe)})")
        return False
    if T:
        tours(banc, axe, 1, SENS_TOUR, SENS_TOURS_S)
        banc.dir_plus = 0 if r == "e" else 1      # sens + = s'éloigner de l'origine
        rapport.mesure(True, f"translation (driver {banc.numero_driver(axe)}) : DIR = 0 "
                             f"{'ÉLOIGNE du' if r == 'e' else 'RAPPROCHE du'} galet d'origine")
        rapport.proposer_config(f"DIR_SENS_POSITIF[AXE_TRANSLATION] = {0 if r == 'e' else 1}"
                                "   # sens + = s'éloigner de l'origine")
    else:
        banc.tourner_deg(1, SENS_DEG, SENS_DEG_S)
        rapport.mesure(True, f"rotation (driver {banc.numero_driver(axe)}) : DIR = 0 = "
                             f"{'horaire' if r == 'h' else 'antihoraire'} vu de l'arrière du moteur")
        ce.info("Sens + de la rotation : à convenir avec Tesnim. Si + = horaire :")
        rapport.proposer_config(f"DIR_SENS_POSITIF[AXE_ROTATION] = {0 if r == 'h' else 1}"
                                "   # si sens + = horaire (à convenir)")
    return True


def tours(banc: bm.Banc, axe: str, niveau_dir: int, nb: float, tours_s: float) -> bm.Mouvement:
    """Nombre exact de tours moteur, indépendant du pas de la vis."""
    ppt = banc.pas_par_tour(axe)
    return banc.deplacer(axe, niveau_dir, round(nb * ppt), tours_s * ppt)


def etalonnage(banc: bm.Banc, rapport: ce.Rapport) -> bool:
    """1 tour moteur en s'éloignant de l'origine, l'opérateur mesure l'avance."""
    ce.etape("2. ÉTALONNAGE")
    T = banc.T
    plus = getattr(banc, "dir_plus", int(banc.cfg.DIR_SENS_POSITIF[T]))   # réponse de l'étape 1
    ppt = banc.pas_par_tour(T)
    ce.info(f"Le moteur va faire {ETALON_TOURS} tour exact ({ETALON_TOURS * ppt} pas) en s'ÉLOIGNANT de l'origine (DIR {plus}).")
    ce.info(f"config.py suppose {banc.cfg.PAS_VIS_MM:g} mm par tour. Pied à coulisse ou comparateur sur le chariot.")
    ce.demander("Repère ou mesure à 0, puis Entrée", "")
    mv = tours(banc, T, plus, ETALON_TOURS, ETALON_TOURS_S)
    if mv.galet:
        rapport.mesure(False, f"galet actionné ({mv.galet}) : ramener le chariot au milieu")
        return False
    if mv.pas_relus is not None:
        ce.info(f"Pas envoyés : {mv.pas_demandes}, relus sur le fil : {mv.pas_relus}.")
    mesure = ce.nombre(f"Avance MESURÉE du chariot pour {ETALON_TOURS} tour (mm)", None, 0.05, 100.0)
    mm_tour = mesure / ETALON_TOURS
    tours(banc, T, 1 - plus, ETALON_TOURS, ETALON_TOURS_S)
    banc.mm_par_tour = mm_tour
    ecart = (mm_tour / banc.cfg.PAS_VIS_MM - 1) * 100
    rapport.mesure(abs(ecart) < 1, f"avance = {mm_tour:.3f} mm par tour moteur ({ecart:+.1f} % par rapport à "
                                   f"{banc.cfg.PAS_VIS_MM:g} mm) ; {ppt / mm_tour:.1f} pas/mm")
    rapport.ecrire(f"MESURE : etalonnage pas={ETALON_TOURS * ppt} avance_mm={mesure}")
    if mm_tour > 1.2 * banc.cfg.PAS_VIS_MM:
        ce.info("Avance bien plus grande que le pas : vis à plusieurs filets, ou autre vis (à vérifier sur la vis).")
    rapport.proposer_config(f"PAS_VIS_MM = {mm_tour:.3f}   # avance par tour moteur, étalonnage essai 1 (affiner : essai 2)")
    ce.info("La suite de l'essai utilise cette avance.")
    return True


def vitesses(banc: bm.Banc, axe: str, course_mm: float | None, rapport: ce.Rapport) -> None:
    ce.etape("3. VITESSES")
    T = axe == banc.T
    unite = "mm/s" if T else "tr/min"
    proposees = list(VITESSES_MM_S if T else VITESSES_TR_MIN)
    if T:
        dist = min(COURSE_VITESSE_MAX_MM, course_mm)
        ce.info(f"Chaque vitesse : aller-retour de {dist:g} mm. Repère fin sur le chariot.")
        pas = round(dist * banc.pas_par_mm())
    else:
        ce.info(f"Chaque vitesse : {TOURS_VITESSE} tours aller, {TOURS_VITESSE} tours retour. Repère sur le mandrin.")
        pas = TOURS_VITESSE * banc.pas_par_tour(axe)
    ce.info("Réponses : o = propre, s = saccade ou bruit, d = décroché ou pas revenu au repère.")
    bilan = []
    while True:
        defaut = f"{proposees[0]:g}" if proposees else None
        r = ce.demander(f"Vitesse en {unite} (f = fin)", defaut).lower()
        if r == "f":
            break
        try:
            v = float(r.replace(",", "."))
        except ValueError:
            ce.info("Nombre attendu.")
            continue
        proposees = [p for p in proposees if p > v]
        sps = v * banc.pas_par_mm() if T else v / 60 * banc.pas_par_tour(axe)
        largeur = bm.largeur_us(sps, bm.LARGEUR_IMPULSION_US)
        if largeur < bm.LARGEUR_MIN_US:
            ce.info(f"Refusé : {sps:.0f} pas/s, impulsion de {largeur:.2f} µs < {bm.LARGEUR_MIN_US} µs.")
            continue
        ce.info(f"{v:g} {unite} = {sps:.0f} pas/s.")
        mv = banc.deplacer(axe, 0, pas, sps)
        if not mv.galet:
            mv = banc.deplacer(axe, 1, pas, sps)
        if mv.galet:
            rapport.mesure(False, f"{v:g} {unite} : galet actionné ({mv.galet}), arrêt. Ramener le chariot au milieu.")
            break
        etat = choix("Résultat : o = propre, s = saccade / bruit, d = décroché", "osd")
        texte = {"o": "propre", "s": "saccade / bruit", "d": "décroché"}[etat]
        bilan.append((v, sps, etat))
        rapport.mesure(etat == "o", f"{v:g} {unite} ({sps:.0f} pas/s) : {texte}")
        rapport.ecrire(f"MESURE : axe={axe} vitesse={v} {unite} pas_s={sps:.0f} etat={etat}")
    propres = [s for _v, s, e in bilan if e == "o"]
    if propres:
        maxi = max(propres)
        ce.info(f"Plus haute vitesse propre : {maxi:.0f} pas/s.")
        rapport.proposer_config(f"FREQUENCE_PAS_MAX_SPS = {int(maxi * MARGE_FREQUENCE)}"
                                f"   # {int(MARGE_FREQUENCE * 100)} % de {maxi:.0f} pas/s ({axe}, essai 1)")
        rapport.proposer_config('METHODE_IMPULSIONS = "train"   # lgpio.tx_pulse, comme l\'essai 1')


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 1 : SENS ET VITESSE" + ("  (SIMULATION)" if simulation else ""))
    banc = bm.Banc(simulation)
    rapport = ce.Rapport("essai_01", simulation)
    code = 0
    try:
        banc.ouvrir()
        ce.info(f"Translation = driver {banc.numero_driver(banc.T)}, rotation = driver "
                f"{banc.numero_driver(banc.R)} ; {banc.pas_par_tour(banc.T)} pas/tr ; émission tx_pulse.")
        r = choix("Moteur : t = translation, r = rotation", "tr", "t")
        axe = banc.T if r == "t" else banc.R
        course = None
        if axe == banc.T:
            ce.info("Pas de butée après les galets : main sur l'AU.")
            libre = ce.nombre("Place libre jusqu'au galet le PLUS PROCHE (mm, mesurée)", None, 0.0, 1000.0)
            course = libre - bm.MARGE_GALET_MM
            if libre < PLACE_MIN_MM:
                rapport.mesure(False, f"place trop courte : il faut au moins {PLACE_MIN_MM:g} mm")
                raise ce.Quitter()
        else:
            ce.info("Mandrin vide, mains hors du mandrin.")
        banc.exciter(axe)
        rapport.ecrire(f"axe={axe} driver={banc.numero_driver(axe)} place_libre_mm={course}")
        if sens(banc, axe, rapport) and (axe != banc.T or etalonnage(banc, rapport)):
            vitesses(banc, axe, course, rapport)
    except ce.Quitter:
        ce.info("Fin demandée.")
    except KeyboardInterrupt as e:
        ce.info(f"ARRÊT ({e}).")
    except (OSError, RuntimeError) as e:
        rapport.mesure(False, f"erreur : {e}")
        code = 1
    finally:
        if banc.fermer():
            ce.info("État sûr : PUL à 0, moteurs libres, relais à 0.")
        else:
            ce.info("ATTENTION : état sûr non confirmé. Appuyer sur l'AU.")
            code = 1
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
