#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_02_precision_mm.py : déplacement commandé (mm) contre déplacement réel mesuré.

Translation seulement (driver 2, config.py). Simple, à la demande de Julien (15/12) :
  à chaque mouvement, on tape la distance (+ = s'éloigner de l'origine, - = s'en
  rapprocher) et la vitesse ; le chariot bouge ; on tape la distance RÉELLE mesurée
  (pied à coulisse, comparateur, réglet). Entrée reprend la dernière valeur. f = fin.
Mode TOURS (diagnostic) : taper par exemple 3t ou -3t = 3 tours moteur exacts ; on compte
  les tours sur un repère posé sur le coupleur. Sépare l'électrique (impulsions -> tours)
  de la mécanique (tours -> mm).
Les galets ne sont PAS lus : rien n'arrête le chariot. Vérifier la place avant chaque
mouvement, main sur l'AU (pas de butée après les galets).
Bilan : écart de chaque mouvement, écart proportionnel (avance par tour réelle) et
écart constant (jeu de la vis, coupleur moteur / vis, démarrage).
Pas : les pas ENVOYÉS sont exacts (lgpio.tx_pulse). Pour compter ceux réellement
SORTIS : fil de bouclage, banc_moteurs.GPIO_BOUCLAGE.
--simulation : faux matériel (PC).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import banc_moteurs as bm      # noqa: E402
import commun_essais as ce     # noqa: E402

DISTANCE_DEFAUT_MM = 10.0                # choix de l'essai (première proposition)
VITESSE_DEFAUT_MM_S = 1.0                # choix de l'essai : lent
DISTANCE_MAX_MM = 400.0                  # garde-fou de saisie (course réelle à mesurer)
TOURS_MAX = 50                           # garde-fou de saisie en mode tours (choix de l'essai)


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


def lire_nombre(question: str, defaut: float, mini: float, maxi: float) -> float | None:
    """Nombre, ou None si f (fin)."""
    while True:
        r = ce.demander(question + " (f = fin)", f"{defaut:g}").lower()
        if r == "f":
            return None
        try:
            v = float(r.replace(",", "."))
        except ValueError:
            ce.info("Nombre attendu.")
            continue
        if not mini <= abs(v) <= maxi:
            ce.info(f"Entre {mini:g} et {maxi:g}.")
            continue
        return v


def lire_deplacement(defaut: str) -> tuple[float, bool] | None:
    """(valeur, en_tours) ; 3t = 3 tours moteur ; None si f (fin)."""
    while True:
        r = ce.demander("Déplacement en mm, ou en tours avec t (ex. -3t) "
                        "(+ = s'éloigner, - = se rapprocher de l'origine) (f = fin)", defaut).lower()
        if r == "f":
            return None
        tours = r.endswith("t")
        try:
            v = float(r.rstrip("t").replace(",", "."))
        except ValueError:
            ce.info("Nombre attendu (ou nombre suivi de t).")
            continue
        maxi = TOURS_MAX if tours else DISTANCE_MAX_MM
        if not 0.01 <= abs(v) <= maxi:
            ce.info(f"Entre 0.01 et {maxi:g}.")
            continue
        return v, tours


def texte_pas(mv: bm.Mouvement) -> str:
    if mv.pas_relus is None:
        return f"{mv.pas_demandes} pas envoyés"
    ok = "OK" if mv.pas_relus == mv.pas_demandes else "ÉCART"
    return f"{mv.pas_demandes} pas envoyés, {mv.pas_relus} relus ({ok})"


def bilan(rapport: ce.Rapport, mesures: list[dict], pas_vis: float, tours: list[dict] | None = None) -> None:
    ce.etape("BILAN")
    for x in tours or []:
        rapport.mesure(abs(x["comptes"] - abs(x["n"])) < 0.05,
                       f"{x['n']:+g} tours à {x['v']:g} mm/s ({x['sps']:.0f} pas/s) : {x['comptes']:g} tours comptés "
                       f"(x {x['comptes'] / abs(x['n']):.2f})")
    if not mesures:
        rapport.mesure(None, "aucune mesure")
        return
    print(f"  {'commandé':>9} {'vitesse':>8} {'pas':>8} {'mesuré':>9} {'écart':>8} {'écart':>7}")
    print(f"  {'mm':>9} {'mm/s':>8} {'':>8} {'mm':>9} {'µm':>8} {'%':>7}")
    for x in mesures:
        err = abs(x["mesure"]) - abs(x["d"])
        print(f"  {x['d']:>+9g} {x['v']:>8g} {x['pas']:>8} {abs(x['mesure']):>9.3f} "
              f"{err * 1000:>8.0f} {err / abs(x['d']) * 100:>7.2f}")
    d = droite([(abs(x["d"]), abs(x["mesure"])) for x in mesures])
    if d is None or len({abs(x["d"]) for x in mesures}) < 2:
        rapport.mesure(None, "au moins 2 distances différentes pour séparer vis et jeu")
        return
    a, b = d
    rapport.mesure(abs(a - 1) < 0.002, f"écart proportionnel : {(a - 1) * 100:+.2f} % "
                                       f"= avance réelle {pas_vis * a:.4f} mm par tour moteur")
    rapport.mesure(abs(b) < 0.02, f"écart constant par mouvement (jeu, coupleur, démarrage) : {b * 1000:+.0f} µm")
    if abs(a - 1) >= 0.002:
        rapport.proposer_config(f"PAS_VIS_MM = {pas_vis * a:.4f}   # avance mesurée (essai 2), à confirmer")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 2 : DÉPLACEMENT COMMANDÉ / MESURÉ (translation)" + ("  (SIMULATION)" if simulation else ""))
    banc = bm.Banc(simulation)
    rapport = ce.Rapport("essai_02", simulation)
    code = 0
    mesures: list[dict] = []
    tours_comptes: list[dict] = []
    pas_vis = None
    try:
        banc.ouvrir()
        T = banc.T
        plus = int(banc.cfg.DIR_SENS_POSITIF[T])
        pas_vis = banc.cfg.PAS_VIS_MM
        ppm = banc.pas_par_mm()
        ce.info(f"Translation = driver {banc.numero_driver(T)} ; {banc.pas_par_tour(T)} pas/tr, {pas_vis:g} mm/tr "
                f"= {ppm:.1f} pas/mm. + = s'ÉLOIGNER de l'origine (DIR {plus}).")
        ce.info("Galets NON lus : rien n'arrête le chariot. Vérifier la place, main sur l'AU.")
        banc.exciter(T)
        rapport.ecrire(f"driver={banc.numero_driver(T)} dir_plus={plus} pas_vis={pas_vis}")
        dist, vit = f"{DISTANCE_DEFAUT_MM:g}", VITESSE_DEFAUT_MM_S
        n_mv = 0
        while True:
            n_mv += 1
            ce.etape(f"Mouvement {n_mv}")
            lu = lire_deplacement(dist)
            if lu is None:
                break
            val, en_tours = lu
            d = val * banc.cfg.PAS_VIS_MM if en_tours else val     # mm (théoriques en mode tours)
            v = lire_nombre("Vitesse en mm/s", vit, 0.01, 100.0)
            if v is None:
                break
            v = abs(v)
            sps = v * ppm
            largeur = bm.largeur_us(sps, bm.LARGEUR_IMPULSION_US)
            if largeur < bm.LARGEUR_MIN_US:
                ce.info(f"Refusé : {sps:.0f} pas/s, impulsion de {largeur:.2f} µs < {bm.LARGEUR_MIN_US} µs.")
                continue
            dist, vit = f"{val:g}" + ("t" if en_tours else ""), v
            pas = max(1, round(abs(val) * banc.pas_par_tour(T))) if en_tours else max(1, round(abs(d) * ppm))
            if en_tours:
                ce.info(f"{val:+g} tours (= {d:+g} mm théoriques) à {v:g} mm/s : {pas} pas à {sps:.0f} pas/s.")
            else:
                ce.info(f"{d:+g} mm à {v:g} mm/s : {pas} pas à {sps:.0f} pas/s.")
            mv = banc.deplacer(T, plus if d > 0 else 1 - plus, pas, sps, galets=False)
            ce.info(f"{texte_pas(mv)} en {mv.duree_s:.1f} s.")
            if en_tours:
                r = ce.demander("Tours COMPTÉS sur le repère du coupleur (Entrée = pas compté)", "")
                try:
                    c = abs(float(r.replace(",", "."))) if r else None
                except ValueError:
                    c = None
                    ce.info("Nombre attendu : mouvement non compté.")
                if c is not None:
                    tours_comptes.append({"n": val, "v": v, "sps": sps, "comptes": c})
                    rapport.mesure(abs(c - abs(val)) < 0.05, f"{val:+g} tours à {v:g} mm/s : {c:g} tours comptés")
                    rapport.ecrire(f"MESURE : tours={val} vitesse={v} pas_s={sps:.0f} comptes={c}")
                r = ce.demander("Et la distance mesurée en mm (Entrée = pas mesurée)", "")
                try:
                    m = abs(float(r.replace(",", "."))) if r else None
                except ValueError:
                    m = None
                    ce.info("Nombre attendu : distance non comptée.")
                if m:
                    ce.info(f"Avance mesurée : {m / abs(val):.3f} mm par tour moteur (config.py : {pas_vis:g}).")
                    mesures.append({"d": d, "v": v, "pas": pas, "mesure": m, "relus": mv.pas_relus})
                    rapport.ecrire(f"MESURE : tours={val} vitesse={v} pas={pas} mesure_mm={m}")
                continue
            r = ce.demander("Distance RÉELLE mesurée en mm (Entrée = pas mesurée)", "")
            if not r:
                rapport.ecrire(f"MESURE : commande={d} vitesse={v} pas={pas} mesure=aucune")
                continue
            try:
                m = abs(float(r.replace(",", ".")))
            except ValueError:
                ce.info("Nombre attendu : mouvement non compté.")
                continue
            err = m - abs(d)
            mesures.append({"d": d, "v": v, "pas": pas, "mesure": m, "relus": mv.pas_relus})
            rapport.mesure(abs(err) <= 0.02 + 0.002 * abs(d),
                           f"{d:+g} mm à {v:g} mm/s : mesuré {m:.3f} mm, écart {err * 1000:+.0f} µm "
                           f"({err / abs(d) * 100:+.2f} %)")
            rapport.ecrire(f"MESURE : commande={d} vitesse={v} pas={pas} mesure={m} relus={mv.pas_relus}")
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
    if pas_vis is not None:
        bilan(rapport, mesures, pas_vis, tours_comptes)
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
