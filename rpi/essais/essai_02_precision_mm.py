#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_02_precision_mm.py : distance commandée (mm) contre distance réelle mesurée.

Translation seulement (driver 2, config.py). À faire après l'essai 1 (sens + reporté
dans config.py : DIR_SENS_POSITIF). Mesure : comparateur sur le chariot (conseillé),
sinon réglet.

Chaîne : moteur → COUPLEUR → vis 1,5 mm → chariot. Erreurs possibles :
  - pas de la vis différent de 1,5 mm : erreur PROPORTIONNELLE à la distance ;
  - jeu de la vis et du coupleur, torsion du coupleur : erreur CONSTANTE, surtout au
    changement de sens (jeu à l'inversion) ;
  - pas perdus par le moteur (décrochage) : écart qui grandit, retour qui ne revient pas.
L'essai sépare les deux premières : droite mesuré = a × commandé + b (a : vis, b : jeu,
coupleur), et il mesure le jeu à l'inversion à chaque distance.

Cycle pour chaque distance D (toujours la même approche) :
  1. prise de jeu (−1 mm puis +1 mm, non mesurés) ; comparateur remis à 0 ;
  2. +D : lecture du comparateur (= distance aller) ;
  3. −D : lecture du comparateur (= ce qui reste : le jeu à l'inversion).
Pas : les pas ENVOYÉS sont exacts (lgpio.tx_pulse en émet le nombre demandé). Pour
compter les pas réellement SORTIS, fil de bouclage : banc_moteurs.GPIO_BOUCLAGE.
--simulation : faux matériel (PC).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import banc_moteurs as bm      # noqa: E402
import commun_essais as ce     # noqa: E402

DISTANCES_MM = (1, 2, 5, 10, 20, 50)     # choix de l'essai ; celles qui dépassent la place sont sautées
VITESSE_MM_S = 1.0                       # choix de l'essai : lent, propre (essai 1 : à confirmer)
PRISE_JEU_MM = 1.0                       # choix de l'essai


def droite(points: list[tuple[float, float]]) -> tuple[float, float] | None:
    """Moindres carrés : mesuré = a × commandé + b."""
    if len(points) < 2:
        return None
    n = len(points)
    sx = sum(x for x, _ in points)
    sy = sum(y for _, y in points)
    sxx = sum(x * x for x, _ in points)
    sxy = sum(x * y for x, y in points)
    den = n * sxx - sx * sx
    if den == 0:
        return None
    a = (n * sxy - sx * sy) / den
    return a, (sy - a * sx) / n


def texte_pas(mv: bm.Mouvement) -> str:
    if mv.pas_relus is None:
        return f"{mv.pas_demandes} pas envoyés"
    ok = "OK" if mv.pas_relus == mv.pas_demandes else "ÉCART"
    return f"{mv.pas_demandes} pas envoyés, {mv.pas_relus} relus ({ok})"


def bilan(rapport: ce.Rapport, mesures: list[dict], pas_vis: float) -> None:
    ce.etape("BILAN")
    print(f"  {'commandé':>9} {'pas':>7} {'mesuré':>8} {'erreur':>9} {'erreur':>7} {'jeu inv.':>9}")
    print(f"  {'mm':>9} {'':>7} {'mm':>8} {'µm':>9} {'%':>7} {'mm':>9}")
    for x in mesures:
        err = x["aller"] - x["d"]
        print(f"  {x['d']:>9g} {x['pas']:>7} {x['aller']:>8.3f} {err * 1000:>9.0f} "
              f"{err / x['d'] * 100:>7.2f} {x['jeu']:>9.3f}")
        rapport.ecrire(f"MESURE : commande={x['d']} mm pas={x['pas']} aller={x['aller']:.3f} "
                       f"retour_lecture={x['jeu']:.3f} relus={x['relus']}")
    d = droite([(x["d"], x["aller"]) for x in mesures])
    if d is None:
        rapport.mesure(None, "pas assez de mesures pour séparer vis et jeu (au moins 2 distances)")
        return
    a, b = d
    rapport.mesure(abs(a - 1) < 0.002, f"erreur proportionnelle (vis) : {(a - 1) * 100:+.2f} % "
                                       f"= pas de vis effectif {pas_vis * a:.4f} mm")
    rapport.mesure(abs(b) < 0.02, f"erreur constante par mouvement (jeu, coupleur, démarrage) : {b * 1000:+.0f} µm")
    jeux = [x["jeu"] for x in mesures]
    jeu = sum(jeux) / len(jeux)
    rapport.mesure(None, f"jeu à l'inversion (vis + coupleur) : moyenne {jeu:.3f} mm, "
                         f"de {min(jeux):.3f} à {max(jeux):.3f} mm")
    if max(jeux) - min(jeux) > max(0.02, 0.5 * abs(jeu)):
        rapport.mesure(False, "jeu très variable : pas perdus possibles, ou mesure à refaire")
    if abs(a - 1) >= 0.002:
        rapport.proposer_config(f"PAS_VIS_MM = {pas_vis * a:.4f}   # pas effectif mesuré (essai 2), à confirmer")
    rapport.proposer_config(f"DEPASSEMENT_APPROCHE_MM = {max(0.1, round(jeu * 2 + 0.05, 1)):.1f}"
                            f"   # [H] 2 × jeu à l'inversion mesuré ({jeu:.3f} mm, essai 2)")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 2 : PRÉCISION DE LA TRANSLATION (mm commandés / mm mesurés)"
             + ("  (SIMULATION)" if simulation else ""))
    banc = bm.Banc(simulation)
    rapport = ce.Rapport("essai_02", simulation)
    code = 0
    mesures: list[dict] = []
    pas_vis = None
    try:
        banc.ouvrir()
        T = banc.T
        plus = int(banc.cfg.DIR_SENS_POSITIF[T])
        moins = 1 - plus
        pas_vis = banc.cfg.PAS_VIS_MM
        ppm = banc.pas_par_mm()
        ce.info(f"Translation = driver {banc.numero_driver(T)} ; {banc.pas_par_tour(T)} pas/tr, vis {pas_vis} mm "
                f"= {ppm:.1f} pas/mm ({1000 / ppm:.3f} µm par pas) ; {VITESSE_MM_S:g} mm/s.")
        ce.info(f"Sens + = DIR {plus} (config.py, essai 1) : le chariot s'ÉLOIGNE de l'origine. Sinon : q.")
        ce.info("Comparateur sur le chariot, dans l'axe. Main sur l'AU.")
        libre = ce.nombre("Place libre jusqu'au galet de FIN (mm, mesurée)", None, 0.0, 1000.0)
        course = libre - bm.MARGE_GALET_MM - PRISE_JEU_MM
        distances = [d for d in DISTANCES_MM if d <= course]
        if not distances:
            rapport.mesure(False, "place trop courte")
            raise ce.Quitter()
        ce.info("Distances : " + ", ".join(f"{d:g}" for d in distances) + " mm (Entrée pour chacune).")
        banc.exciter(T)
        rapport.ecrire(f"driver={banc.numero_driver(T)} dir_plus={plus} pas_vis={pas_vis} "
                       f"vitesse={VITESSE_MM_S} place_fin={libre}")
        for d in distances:
            ce.etape(f"{d:g} mm ({round(d * ppm)} pas)")
            banc.deplacer_mm(moins, PRISE_JEU_MM, VITESSE_MM_S)
            mv = banc.deplacer_mm(plus, PRISE_JEU_MM, VITESSE_MM_S)
            if mv.galet:
                rapport.mesure(False, f"galet actionné ({mv.galet}) : arrêt")
                break
            ce.demander("Comparateur à 0, puis Entrée", "")
            aller = banc.deplacer_mm(plus, d, VITESSE_MM_S)
            if aller.galet:
                rapport.mesure(False, f"galet actionné ({aller.galet}) : arrêt")
                break
            ce.info(texte_pas(aller))
            m_aller = ce.nombre(f"Lecture du comparateur après +{d:g} mm (mm)", None, -1000.0, 1000.0)
            retour = banc.deplacer_mm(moins, d, VITESSE_MM_S)
            ce.info(texte_pas(retour))
            m_retour = ce.nombre(f"Lecture du comparateur après −{d:g} mm (mm ; 0 = revenu pile)",
                                 None, -1000.0, 1000.0)
            relus = None if aller.pas_relus is None else f"{aller.pas_relus}/{retour.pas_relus}"
            mesures.append({"d": d, "pas": aller.pas_demandes, "aller": m_aller, "jeu": m_retour,
                            "relus": relus})
            err = m_aller - d
            ce.info(f"Erreur aller : {err * 1000:+.0f} µm ({err / d * 100:+.2f} %) ; "
                    f"reste après retour : {m_retour * 1000:+.0f} µm.")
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
    if mesures:
        bilan(rapport, mesures, pas_vis)
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
