#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
angle_bourgeon.py — ÉTAPE ANGLE du cycle (Tesnim 21/12/2026) : trouver où est le BOURGEON en tournant la branche,
puis la tourner pour que le bourgeon soit face au vérin.
Reprise du test camera/00rotation_test (balayage 360° à la main) : MÊME mesure, MÊME calcul du meilleur angle.
Différences avec le test : c'est le MOTEUR de rotation (RPi) qui tourne, pas la main, et les images viennent de la
caméra 1 déjà ouverte par la vision (main.py → Machine._balayage_bourgeon) : ce fichier ne fait que les CALCULS.

    1. MESURE sur une image (mesurer_branche) : combien le bourgeon dépasse du bord de la tige, en haut et en bas ;
    2. MEILLEUR ANGLE (trouver_meilleur_angle) : l'angle où le bourgeon dépasse le plus du COTE_VOULU (bourgeon
       de profil), affiné par une parabole entre 2 pas ;
    3. CIBLE = meilleur angle + OFFSET_VERIN_DEG (angle entre « bourgeon de profil » et « bourgeon face au vérin ») ;
    4. SAUVEGARDE (sauvegarder) : CSV du balayage + image du meilleur angle + courbe (si matplotlib est là).
"""
import csv                            # sauvegarde des résultats en CSV
import os                             # chemins / dossiers

import cv2                            # traitement d'image (OpenCV)
import numpy as np                    # calcul

# ---------------------------------------------------------------------------------------------
# PARAMÈTRES (les mêmes que dans le test 00rotation_test)
# ---------------------------------------------------------------------------------------------
OFFSET_VERIN_DEG = 0.0      # angle (°) entre "bourgeon vu de profil" et "bourgeon face au vérin" -> à mesurer sur la machine
COTE_VOULU = "haut"         # le bourgeon doit dépasser vers le "haut" ou le "bas" de l'image (lève l'ambiguïté θ / θ+180°)
BRANCHE_SOMBRE = True       # True = branche plus sombre que le fond (rétro-éclairage) ; False = branche claire sur fond noir
MARGE_BORDS = 0.05          # on ignore 5 % de la longueur de la branche à chaque bout (bords de l'image, coupe)
DEP_MIN_PX = 3.0            # bourgeon « trouvé » seulement s'il dépasse d'au moins 3 px au meilleur angle (sinon : bruit)
DOSSIER_SORTIE = "angle"    # sous-dossier (à côté de main.py) : angle/AAAA-MM-JJ_HH-MM-SS/ pour chaque branche


# =============================================================================================
# 1) MESURE sur une image : combien le bourgeon dépasse, et de quel côté
# =============================================================================================
def mesurer_branche(img):
    """
    Retourne dict : depassement_px (>=0), cote ('haut'/'bas'), diametre_tige_px, x_noeud (px, image redressée),
                    angle_axe_deg, ok (bool)
    Méthode simple et robuste (pas la précision sub-pixel de la vision) :
      Otsu -> plus grand blob = branche -> axe par ACP -> image redressée (branche horizontale)
      -> pour chaque colonne : bord haut, bord bas -> écarts au bord "normal" de la tige (médiane)
      -> le plus gros écart = bourgeon/vrille en profil.
    """
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img     # en niveaux de gris
    gris = cv2.GaussianBlur(gris, (5, 5), 0)                                   # enlève le bruit
    mode = cv2.THRESH_BINARY_INV if BRANCHE_SOMBRE else cv2.THRESH_BINARY      # branche = blanc dans le masque
    _, masque = cv2.threshold(gris, 0, 255, mode + cv2.THRESH_OTSU)            # seuil automatique Otsu
    masque = cv2.morphologyEx(masque, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))   # enlève les poussières

    n, lab, stats, _ = cv2.connectedComponentsWithStats(masque)                # blobs
    if n < 2:                                                                  # rien trouvé
        return {"ok": False}
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))                        # plus grand blob (0 = fond)
    masque = np.where(lab == k, 255, 0).astype(np.uint8)                       # garde seulement la branche

    ys, xs = np.nonzero(masque)                                                # pixels de la branche
    pts = np.column_stack([xs, ys]).astype(np.float64)                         # (x, y)
    centre = pts.mean(axis=0)                                                  # centre de gravité
    _, vecs = np.linalg.eigh(np.cov((pts - centre).T))                         # ACP : vecteurs propres
    axe = vecs[:, 1]                                                           # plus grande valeur propre = axe de la branche
    if axe[0] < 0:                                                             # le signe d'un vecteur propre est arbitraire :
        axe = -axe                                                             # on force l'axe vers la droite, sinon haut/bas s'inversent
    angle_axe = np.degrees(np.arctan2(axe[1], axe[0]))                         # angle de l'axe dans l'image

    H, W = masque.shape                                                        # taille image
    M = cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), angle_axe, 1.0)  # rotation -> branche horizontale
    diag = int(np.hypot(H, W))                                                 # grande toile pour ne rien couper
    M[0, 2] += diag / 2 - centre[0]; M[1, 2] += diag / 2 - centre[1]           # recentre dans la toile
    redresse = cv2.warpAffine(masque, M, (diag, diag), flags=cv2.INTER_NEAREST)  # masque redressé

    cols = np.nonzero(redresse.any(axis=0))[0]                                 # colonnes qui contiennent la branche
    if cols.size < 20:
        return {"ok": False}
    marge = int(MARGE_BORDS * cols.size)                                       # on évite les bouts
    cols = cols[marge: cols.size - marge]                                      # colonnes utiles
    sous = redresse[:, cols] > 0                                               # colonnes utiles, en booléens
    haut = np.argmax(sous, axis=0).astype(float)                               # 1er pixel blanc depuis le haut (toutes les colonnes d'un coup)
    bas = (diag - 1 - np.argmax(sous[::-1], axis=0)).astype(float)             # 1er depuis le bas

    haut_ref = np.median(haut); bas_ref = np.median(bas)                       # bords "normaux" de la tige
    d_haut = haut_ref - haut                                                   # >0 = ça dépasse vers le haut
    d_bas = bas - bas_ref                                                      # >0 = ça dépasse vers le bas
    d_haut = np.convolve(d_haut, np.ones(5) / 5, mode="same")                  # petit lissage
    d_bas = np.convolve(d_bas, np.ones(5) / 5, mode="same")

    ih, ib = int(np.argmax(d_haut)), int(np.argmax(d_bas))                     # pics haut et bas
    if d_haut[ih] >= d_bas[ib]:                                                # le plus gros dépassement gagne
        dep, cote, xn = d_haut[ih], "haut", cols[ih]
    else:
        dep, cote, xn = d_bas[ib], "bas", cols[ib]

    return {"ok": True,
            "depassement_px": float(max(dep, 0.0)),
            "dep_haut_px": float(max(d_haut[ih], 0.0)),                        # utile pour le choix du côté
            "dep_bas_px": float(max(d_bas[ib], 0.0)),
            "cote": cote,
            "diametre_tige_px": float(bas_ref - haut_ref),
            "x_noeud": int(xn),
            "angle_axe_deg": float(angle_axe)}


# =============================================================================================
# 2) MEILLEUR ANGLE
# =============================================================================================
def trouver_meilleur_angle(res):
    """
    res = [(angle, image, mesure), …] sur un tour complet (0, 10, … 350°).
    Angle où le bourgeon dépasse le plus du COTE_VOULU, affiné par parabole (sous le pas).
    Renvoie (meilleur, angles, scores). RuntimeError si moins de 3 images valides ou bourgeon trop petit.
    """
    angles = np.array([a for a, _, m in res if m["ok"]])                       # angles valides
    cle = "dep_haut_px" if COTE_VOULU == "haut" else "dep_bas_px"              # on note seulement le côté voulu
    scores = np.array([m[cle] for _, _, m in res if m["ok"]])
    if scores.size < 3:
        raise RuntimeError(f"pas assez d'images valides ({scores.size})")
    i = int(np.argmax(scores))                                                 # meilleur échantillon
    if scores[i] < DEP_MIN_PX:                                                 # rien ne dépasse vraiment
        raise RuntimeError(f"bourgeon pas vu (depassement max {scores[i]:.1f} px < {DEP_MIN_PX:.0f} px)")
    n = len(scores)
    y0, y1, y2 = scores[(i - 1) % n], scores[i], scores[(i + 1) % n]           # voisins (circulaire : 360° = 0°)
    pas = np.median(np.diff(np.sort(angles))) if n > 1 else 0.0                # pas moyen
    den = (y0 - 2 * y1 + y2)
    decal = 0.5 * (y0 - y2) / den if den != 0 else 0.0                         # sommet de la parabole (-0.5..0.5)
    decal = float(np.clip(decal, -0.5, 0.5))
    meilleur = (angles[i] + decal * pas) % 360.0                               # angle affiné
    return float(meilleur), angles, scores


# =============================================================================================
# 3) SAUVEGARDE
# =============================================================================================
def sauvegarder(res, meilleur, angle_cible, dossier):
    """CSV du balayage, image du meilleur angle (annotée) et courbe, dans « dossier »."""
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, "balayage.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["angle_deg", "ok", "dep_haut_px", "dep_bas_px", "cote", "diametre_tige_px"])
        for a, _, m in res:
            w.writerow([f"{a:.2f}", m["ok"], m.get("dep_haut_px", ""), m.get("dep_bas_px", ""),
                        m.get("cote", ""), m.get("diametre_tige_px", "")])
    if meilleur is not None:
        i = int(np.argmin([abs(((a - meilleur + 180) % 360) - 180) for a, _, _ in res]))  # photo la plus proche du meilleur
        vue = res[i][1].copy()
        cv2.putText(vue, f"meilleur {meilleur:.1f} deg -> cible verin {angle_cible:.1f} deg", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 0), 2)
        cv2.imwrite(os.path.join(dossier, "meilleur_angle.png"), vue)
    try:                                                                       # courbe si matplotlib est là
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        a = [r[0] for r in res if r[2]["ok"]]
        plt.figure(figsize=(8, 4))
        plt.plot(a, [r[2]["dep_haut_px"] for r in res if r[2]["ok"]], "o-", label="dépasse en haut")
        plt.plot(a, [r[2]["dep_bas_px"] for r in res if r[2]["ok"]], "s--", label="dépasse en bas")
        if meilleur is not None:
            plt.axvline(meilleur, color="g", label=f"meilleur {meilleur:.1f}°")
        plt.xlabel("angle (°)"); plt.ylabel("dépassement (px)"); plt.legend(); plt.grid(alpha=.3)
        plt.tight_layout(); plt.savefig(os.path.join(dossier, "courbe_360.png"), dpi=120); plt.close()
    except ImportError:
        pass
