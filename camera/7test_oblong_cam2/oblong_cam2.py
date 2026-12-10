# -*- coding: utf-8 -*-
"""
oblong_cam2.py — TEST DE LA CAMÉRA 2 SEULE : mesure de la FACE COUPÉE (l'oblong) vue de FACE.

    python3 oblong_cam2.py              caméra Basler n° 0
    python3 oblong_cam2.py 1            caméra Basler n° 1
    python3 oblong_cam2.py 40123456     caméra Basler par N° DE SÉRIE
    python3 oblong_cam2.py photo.png    une photo (essai sans caméra)
    python3 oblong_cam2.py --dossier photos/      TOUTES les photos d'un dossier → CSV + dessins (sans fenêtre)

POURQUOI 2 MÉTHODES ?
    La coupe est EN BIAIS. Quand la caméra regarde la face bien en face, la TIGE qui reste derrière la face
    est vue AUSSI : une bande d'écorce qui part de l'oblong d'un côté (largeur = petit diamètre).
    → MÉTHODE 1 « SILHOUETTE » (tout ce qui n'est pas le fond) prend la face + la tige : grand D et surface FAUX
      dès que la tige se voit. Gardée pour comparer, et pour la calibration (disque étalon).
    → MÉTHODE 2 « BOIS + ELLIPSE » (conseillée) :
        1) segmentation OTSU CLASSIQUE du BOIS clair (flou 21×21 → seuil d'Otsu → nettoyage 7×7) ; on garde la plus
           grosse forme claire qui ne touche PAS le bord de l'image (le fond clair touche les bords, pas le bois) ;
           fond sombre : un 2e seuil d'Otsu sur la partie claire sépare le bois de l'écorce ;
           elle est remplie (la moelle sombre ne fait pas de trou) → c'est le GUIDE ;
        2) BORD SUB-PIXEL bois / écorce sur 720 rayons depuis le centre : moitié entre le niveau du bois (juste
           dedans) et celui de l'écorce (juste dehors) — comme la caméra 1 (« moitié entre fond et branche ») ;
        3) ELLIPSE ajustée sur ces points (moindres carrés, points aberrants enlevés : nœud, fente, éclat) :
           une coupe plane d'une tige ronde EST une ellipse → grand D et petit D du BOIS, même là où l'écorce du
           bord de la face se confond avec l'écorce de la tige ;
        4) ÉPAISSEUR D'ÉCORCE mesurée aux 2 bouts du PETIT axe (là, derrière l'écorce, il y a le fond, jamais la
           tige) : 2e bord écorce / fond, médiane des rayons à ± 15° du petit axe ;
        5) FACE ENTIÈRE (écorce comprise, comme la face prédite par la caméra 1) :
               P_ext = P_bois + 2 e          (en travers de la tige, l'écorce compte e de chaque côté)
               G_ext = G_bois × P_ext / P_bois  (le long du biais, tout est allongé de 1 / cos a)
               S_ext = π / 4 × G_ext × P_ext   ; angle de coupe a = arccos(P / G) (contrôle).

CATÉGORIE : la MÊME que la caméra 1 (vitis_ihm/methodes/profil_coupe_0p01mm.py → CATEGORIES) : forme de l'oblong
            = allongement d1 / d2, calculée sur l'OBLONG ORANGE (face entière, écorce comprise) ; sans unité.

AFFICHAGE (4 fenêtres) : 1 image + dessins (zoom sur la face) · 2 segmentation Otsu EXPLIQUÉE (masque en couleurs
                         + histogramme avec le seuil) · 3 écart bord ↔ ellipse sur les 360° · 4 résultats + catégorie.
DESSINS : orange = oblong de la FACE ENTIÈRE (écorce comprise → catégorie) · jaune = oblong du BOIS ·
          violet = grand diamètre du bois · cyan = petit diamètre du bois (valeurs écrites à côté, pour l'opérateur) ·
          vert = bord mesuré · rouge = centre.

ÉCRAN OPÉRATEUR (au démarrage) : plein écran sur l'ÉCRAN TACTILE (le 2e écran, trouvé avec xrandr) : image avec les
          2 oblongs + catégorie en gros + mesures ; boutons tactiles ENREGISTRER · VUE TECHNIQUE · QUITTER.
          VUE TECHNIQUE = les 4 fenêtres. Options : --fenetre (fenêtre normale), --ecran-principal (1er écran).
TOUCHES : m méthode 1 / 2 · c calibrer (DISQUE étalon vu de face) · r effacer la calibration · s enregistrer ·
          a moyenne sur 15 images (répétabilité) · + / - exposition · q quitter.
"""
import csv
import glob
import json
import math
import os
import re
import subprocess
import sys
import time

import cv2
import numpy as np

# =========================================================================================================
# RÉGLAGES
# =========================================================================================================
METHODE = 2                # 1 = silhouette (face + tige si elle se voit) ; 2 = bois + ellipse (conseillée)
EXPO_US = 7000.0           # exposition de départ (µs), touches + / -
FLOU = 10                  # flou 2×10+1 = 21×21 pour la segmentation (le GUIDE seulement)
MORPHO = 3                 # nettoyage 2×3+1 = 7×7
AIRE_MIN = 3000            # formes plus petites que 3000 px² ignorées (poussières)
CONTRASTE_MIN = 12         # un bord n'est accepté que si les 2 niveaux diffèrent d'au moins 12 (gris 0-255)
N_RAYONS = 720             # rayons depuis le centre de la face (1 tous les 0,5°)
ECORCE_MM = None           # None = épaisseur d'écorce MESURÉE ; un nombre (ex. 0.4) = valeur fixe (pied à coulisse)
ECORCE_MAX_PX = 80         # l'écorce n'est pas cherchée plus loin que 80 px après le bord du bois
ANGLE_ECORCE = 15.0        # rayons utilisés pour l'écorce : ± 15° autour des 2 bouts du petit axe
FLOU_MAX_PX = 8.0          # bord écorce / fond refusé s'il faut plus de 8 px pour passer de 20 % à 80 % (flou, ombre)
N_STAB = 30                # ANTI-VIBRATION : moyenne de 30 images tant que rien ne bouge (comme la caméra 1)
SEUIL_MVT, PART_MVT = 12.0, 0.002
N_MOYENNE = 15             # touche a : moyenne et écart-type sur 15 mesures
TUILE_W, TUILE_H = 800, 500
EPAIS = 2                  # épaisseur des traits (px, image pleine résolution)

# CATÉGORIE DE L'OBLONG (COPIE EXACTE de la caméra 1) : selon sa FORME = allongement d1 / d2 (grand D / petit D).
#   Sans unité → marche avec ou sans calibration. Seuils de départ : À AJUSTER après un lot de test.
#   (borne haute exclue, nom affiché)
CATEGORIES = [
    (1.20, "Rond"),            # 1 : d1/d2 < 1,20         → nœud presque rond
    (1.45, "Peu allongé"),     # 2 : 1,20 ≤ d1/d2 < 1,45
    (1.75, "Allongé"),         # 3 : 1,45 ≤ d1/d2 < 1,75
    (2.10, "Très allongé"),    # 4 : 1,75 ≤ d1/d2 < 2,10
    (float("inf"), "Hors norme"),  # 5 : d1/d2 ≥ 2,10    → à vérifier à la main
]
# couleur de chaque catégorie (BGR), comme l'IHM de la caméra 1 : 0 = aucune, 1 vert → 5 rouge
COULEURS_CAT = [(60, 49, 38), (50, 125, 46), (56, 159, 104), (39, 162, 201), (36, 123, 224), (40, 40, 198)]
FICHIER_CAL = "calibration_cam2.json"
DOSSIER_SESSIONS = "sessions"
VIRGULE = True             # CSV avec virgule décimale (Excel français)


# =========================================================================================================
# 1. CALIBRATION px → mm (DISQUE étalon vu de face : bout d'une tige calibrée coupé droit, pièce de monnaie…)
# =========================================================================================================
class Calibration:
    """D_mm = a·D_px + b (diamètres) ; L_mm = a·L_px (longueurs) ; S_mm² = a²·S_px². Sans fichier : pixels."""
    def __init__(self, chemin):
        self.chemin, self.ok, self.a, self.b, self.etalons = chemin, False, 1.0, 0.0, []
        if os.path.exists(chemin):
            d = json.load(open(chemin, encoding="utf-8"))
            if "mm_par_px" in d:
                self.ok, self.a, self.b = True, float(d["mm_par_px"]), float(d.get("decalage_diametre_mm", 0.0))
                self.etalons = [(e["px"], e["mm"]) for e in d.get("etalons", [])]

    def ajouter(self, px, mm):
        """Ajoute un étalon ; 1 étalon → règle de trois ; ≥ 2 → droite (b corrige le petit biais du bord)."""
        self.etalons.append((px, mm))
        P = np.array([e[0] for e in self.etalons]); M = np.array([e[1] for e in self.etalons])
        if len(P) >= 2 and np.ptp(M) > 0:
            self.a, self.b = (float(x) for x in np.polyfit(P, M, 1))
        else:
            self.a, self.b = float(np.mean(M / P)), 0.0
        self.ok = True
        json.dump({"mm_par_px": self.a, "decalage_diametre_mm": self.b, "date": time.strftime("%Y-%m-%d %H:%M"),
                   "etalons": [{"px": float(p), "mm": float(m)} for p, m in self.etalons]},
                  open(self.chemin, "w", encoding="utf-8"), indent=2)

    def effacer(self):
        self.ok, self.a, self.b, self.etalons = False, 1.0, 0.0, []
        if os.path.exists(self.chemin):
            os.remove(self.chemin)

    def d(self, px):                       # diamètre
        return None if px is None else (self.a * px + self.b if self.ok else px)

    def l(self, px):                       # longueur (épaisseur d'écorce)
        return None if px is None else (self.a * px if self.ok else px)

    def s(self, px2):                      # surface
        return None if px2 is None else (self.a * self.a * px2 if self.ok else px2)

    @property
    def u(self):
        return "mm" if self.ok else "px"


def categorie(G, P):
    """
    CATÉGORIE de l'oblong (1 à 5), même calcul que categorie_oblong() de la caméra 1 :
    r = d1 / d2 = grand D / petit D (≥ 1). Renvoie {"num", "nom", "rapport"} ou None.
    """
    if G is None or P is None or not (math.isfinite(G) and math.isfinite(P)) or min(G, P) <= 0:
        return None
    r = max(G, P) / min(G, P)
    for num, (borne, nom) in enumerate(CATEGORIES, start=1):
        if r < borne:
            return {"num": num, "nom": nom, "rapport": round(r, 3)}
    return None


# =========================================================================================================
# 2. SOURCES : caméra Basler (n° ou n° de série) ou photo
# =========================================================================================================
class SourceBasler:
    def __init__(self, ident):
        from pypylon import pylon
        self.pylon = pylon
        infos = pylon.TlFactory.GetInstance().EnumerateDevices()
        if isinstance(ident, str):                                    # N° DE SÉRIE → position dans la liste
            k = [i for i, d in enumerate(infos) if d.GetSerialNumber() == ident]
            if not k:
                raise SystemExit(f"Caméra S/N {ident} absente. Trouvées : "
                                 f"{', '.join(d.GetSerialNumber() for d in infos) or 'aucune'}")
            ident = k[0]
        if ident >= len(infos):
            raise SystemExit(f"Caméra n° {ident} absente ({len(infos)} trouvée(s)). Câble ? pylon Viewer fermé ?")
        self.cam = pylon.InstantCamera(pylon.TlFactory.GetInstance().CreateDevice(infos[ident]))
        self.cam.Open()
        di = self.cam.GetDeviceInfo()
        print("Caméra :", di.GetModelName(), "S/N", di.GetSerialNumber())
        for nom, val in [("ExposureAuto", "Off"), ("GainAuto", "Off"), ("Gain", 0.0), ("ExposureTime", EXPO_US),
                         ("AcquisitionFrameRateEnable", True), ("AcquisitionFrameRate", 20.0)]:
            self._regler(nom, val)                                    # tout en manuel : mesures répétables
        self.conv = pylon.ImageFormatConverter()
        self.conv.OutputPixelFormat = pylon.PixelType_BGR8packed
        self.cam.StartGrabbing(pylon.GrabStrategy_LatestImageOnly)
        self.expo = EXPO_US

    def _regler(self, nom, val):
        try:
            getattr(self.cam, nom).Value = val
        except Exception:
            pass

    def lire(self):
        r = self.cam.RetrieveResult(100, self.pylon.TimeoutHandling_Return)
        img = None
        if r is not None and r.IsValid():
            if r.GrabSucceeded():
                img = self.conv.Convert(r).Array.copy()
            r.Release()
        return img

    def exposition(self, f):
        self.expo = float(np.clip(self.expo * f, 50, 200000))
        self._regler("ExposureTime", self.expo)

    def fermer(self):
        try:
            self.cam.StopGrabbing(); self.cam.Close()
        except Exception:
            pass


class SourceImage:
    def __init__(self, chemin):
        self.img = cv2.imread(chemin, cv2.IMREAD_COLOR)
        if self.img is None:
            raise SystemExit("Image illisible : " + chemin)
        self.expo = None

    def lire(self):
        return self.img.copy()

    def exposition(self, f):
        pass

    def fermer(self):
        pass


class Stabilisateur:
    """ANTI-VIBRATION (comme la caméra 1) : moyenne des images tant que rien ne bouge, figée après N_STAB images."""
    def __init__(self):
        self.acc, self.petit, self.n = None, None, 0

    def ajouter(self, img):
        p = cv2.cvtColor(cv2.resize(img, None, fx=0.125, fy=0.125, interpolation=cv2.INTER_AREA),
                         cv2.COLOR_BGR2GRAY).astype(np.float32)
        bouge = True
        if self.acc is not None and self.acc.shape == img.shape:
            gain = float(self.petit.mean()) / max(float(p.mean()), 1e-3)   # scintillement de la lumière corrigé
            bouge = float((np.abs(p * gain - self.petit) > SEUIL_MVT).mean()) > PART_MVT
        if bouge:
            self.acc, self.petit, self.n = img.astype(np.float32), p, 1
        elif self.n < N_STAB:
            self.n += 1
            a = 1.0 / self.n
            cv2.accumulateWeighted(img, self.acc, a)
            self.petit = (1 - a) * self.petit + a * p
        return cv2.convertScaleAbs(self.acc)


# =========================================================================================================
# 3. SEGMENTATION OTSU CLASSIQUE (le GUIDE)
# =========================================================================================================
def histo(e):
    """Histogramme (256 niveaux) de l'image FLOUTÉE 21×21 : c'est sur elle que le seuil d'Otsu est choisi."""
    k = 2 * FLOU + 1
    e8 = np.clip(cv2.GaussianBlur(e, (k, k), 0), 0, 255).astype(np.uint8)
    return np.bincount(e8[::2, ::2].ravel(), minlength=256)          # 1 pixel sur 4 suffit


def otsu(e):
    """flou 21×21 → seuil d'Otsu (1 seul seuil) → nettoyage 7×7. e : image où l'objet cherché est CLAIR."""
    k = 2 * FLOU + 1
    ef = cv2.GaussianBlur(e, (k, k), 0)
    e8 = np.clip(ef, 0, 255).astype(np.uint8)
    seuil, _ = cv2.threshold(e8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = (ef > seuil).astype(np.uint8) * 255
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * MORPHO + 1, 2 * MORPHO + 1))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, noyau)                    # poussières enlevées
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, noyau)                   # petits trous bouchés
    return m, float(seuil)


def otsu_au_dessus(e, seuil1):
    """2e seuil d'Otsu calculé SEULEMENT sur les pixels au-dessus du 1er (fond sombre : bois / écorce séparés)."""
    k = 2 * FLOU + 1
    ef = cv2.GaussianBlur(e, (k, k), 0)
    e8 = np.clip(ef, 0, 255).astype(np.uint8)
    haut = e8[e8 > seuil1]
    if haut.size < AIRE_MIN:
        return np.zeros_like(e8), seuil1
    seuil2, _ = cv2.threshold(haut.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = (ef > seuil2).astype(np.uint8) * 255
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * MORPHO + 1, 2 * MORPHO + 1))
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, noyau), cv2.MORPH_CLOSE, noyau)
    return m, float(seuil2)


def forme(m, sans_bord):
    """Plus grosse forme du masque (sans_bord = True : on ignore celles qui touchent le bord de l'image), REMPLIE."""
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    H, W = m.shape
    bons = []
    for c in cs:
        if cv2.contourArea(c) < AIRE_MIN:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if sans_bord and (x <= 1 or y <= 1 or x + w >= W - 1 or y + h >= H - 1):
            continue                                                  # le fond (ou la tige) touche le bord : pas le bois
        bons.append(c)
    if not bons:
        return None, None
    c = max(bons, key=cv2.contourArea)
    plein = np.zeros_like(m)
    cv2.drawContours(plein, [c], -1, 255, cv2.FILLED)                 # rempli : la moelle ne fait pas de trou
    return plein, c


def gris(img):
    return cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 0.8)   # bruit seulement


def fond_bords(g, b=8):
    """Niveau du FOND = médiane d'une bande de 8 px sur les 4 bords de l'image."""
    return float(np.median(np.concatenate([g[:b].ravel(), g[-b:].ravel(), g[:, :b].ravel(), g[:, -b:].ravel()])))


# =========================================================================================================
# 4. RAYONS DEPUIS LE CENTRE : profils de gris lus sur l'image NON floutée (bilinéaire, tous les 0,1 px)
# =========================================================================================================
def rayons(g, c, d_min, d_max, n=N_RAYONS):
    """Profils autour du contour GUIDE c : position d (px) de d_min à d_max par rapport au bord guide."""
    mo = cv2.moments(c)
    cx, cy = mo["m10"] / mo["m00"], mo["m01"] / mo["m00"]             # centre de gravité
    pts = c.reshape(-1, 2).astype(np.float64)
    ang = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)
    rc = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    o = np.argsort(ang)
    th = np.linspace(-math.pi, math.pi, n, endpoint=False)
    rg = np.interp(th, ang[o], rc[o], period=2 * math.pi)            # rayon du bord guide, direction par direction
    d = np.arange(d_min, d_max + 1e-6, 0.1)
    R = np.maximum(rg[:, None] + d[None, :], 0.0)
    X = (cx + R * np.cos(th)[:, None]).astype(np.float32)
    Y = (cy + R * np.sin(th)[:, None]).astype(np.float32)
    prof = cv2.remap(g, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cx, cy, th, d, R, prof


def passage(p, R, i0, sens, niv_a, niv_b, frac=0.5):
    """
    1er passage à 50 % entre niv_a (où l'on part) et niv_b, en partant de l'indice i0 dans le sens +1 / −1.
    Renvoie le rayon sub-pixel (interpolation entre 2 échantillons) ou NaN.
    """
    h = niv_b - niv_a
    if abs(h) < CONTRASTE_MIN:
        return float("nan")
    t = (p - niv_a) / h                                               # 0 = niveau de départ, 1 = niveau d'arrivée
    idx = range(i0, len(p) - 1) if sens > 0 else range(i0, 0, -1)
    for j in idx:
        k = j + sens
        if (t[j] - frac) * (t[k] - frac) <= 0 and t[j] != t[k]:      # on traverse « frac » (50 %) entre j et k
            f = (frac - t[j]) / (t[k] - t[j])
            return float(R[j] + f * (R[k] - R[j]))
    return float("nan")


def boucher(th, r):
    """Rayons ratés (NaN) remplacés par l'interpolation des voisins (tour complet)."""
    ok = np.isfinite(r)
    if ok.sum() < 0.6 * len(r):
        return None
    return np.where(ok, r, np.interp(th, th[ok], r[ok], period=2 * math.pi)), ok


# =========================================================================================================
# 5. ELLIPSE ROBUSTE et PIED À COULISSE
# =========================================================================================================
def ecart_ellipse(pts, E):
    """Écart (px, signé) de chaque point à l'ellipse E = ((cx, cy), (A, B), angle) — approximation radiale."""
    (cx, cy), (A, B), ang = E
    t = math.radians(ang)
    x, y = pts[:, 0] - cx, pts[:, 1] - cy
    xr, yr = x * math.cos(t) + y * math.sin(t), -x * math.sin(t) + y * math.cos(t)
    rho = np.hypot(xr / (A / 2), yr / (B / 2))                         # 1 = sur l'ellipse
    return (rho - 1.0) * np.hypot(xr, yr) / np.maximum(rho, 1e-9)


def ellipse_robuste(pts):
    """Ellipse des moindres carrés ; 3 tours en enlevant les points trop loin (> 3 écarts-types robustes)."""
    garde = np.ones(len(pts), bool)
    E = None
    for _ in range(3):
        if garde.sum() < 20:
            break
        E = cv2.fitEllipse(pts[garde].astype(np.float32))
        r = ecart_ellipse(pts, E)
        mad = 1.4826 * float(np.median(np.abs(r[garde])))
        garde = np.abs(r) < max(3.0 * mad, 0.5)
    return E, garde


def axes(E):
    """Ellipse → (grand D, petit D, direction du grand axe u, du petit axe v, centre), en px."""
    (cx, cy), (A, B), ang = E
    t = math.radians(ang)
    a1 = np.array([math.cos(t), math.sin(t)]); a2 = np.array([-a1[1], a1[0]])   # axe « A » puis axe « B »
    return (A, B, a1, a2, np.array([cx, cy])) if A >= B else (B, A, a2, a1, np.array([cx, cy]))


def pied_a_coulisse(pts):
    """Petit D = largeur MINIMALE (360 directions, tous les 0,5°) ; grand D = longueur perpendiculaire."""
    a = np.radians(np.arange(0.0, 180.0, 0.5))
    proj = pts @ np.vstack([np.cos(a), np.sin(a)])
    larg = proj.max(axis=0) - proj.min(axis=0)
    i = int(np.argmin(larg))
    v = np.array([math.cos(a[i]), math.sin(a[i])]); u = np.array([-v[1], v[0]])
    pu, pv = pts @ u, pts @ v
    ctr = 0.5 * (pu.max() + pu.min()) * u + 0.5 * (pv.max() + pv.min()) * v
    return float(pu.max() - pu.min()), float(larg[i]), u, v, ctr


def lacet(pts):
    """Surface d'un polygone (formule du lacet), px²."""
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


# =========================================================================================================
# 6. MÉTHODE 1 : SILHOUETTE (face + tige si elle se voit)
# =========================================================================================================
def methode1(img, cal):
    g = gris(img)
    fond = fond_bords(g)
    e = np.abs(g - fond)
    m, seuil = otsu(e)                                                # écart au fond : objet clair OU sombre
    plein, c = forme(m, sans_bord=False)
    res = {"methode": 1, "ok": False, "msg": "", "masque": m, "contour": c, "plein": plein,
           "seuils": [seuil], "histo": histo(e), "fond": fond}
    if c is None:
        res["msg"] = "aucun objet"; return res
    cx, cy, th, d, R, prof = rayons(g, c, -20, 20)
    r = np.full(len(th), np.nan)
    for i in range(len(th)):                                          # bord = 50 % entre le FOND et l'objet juste dedans
        p = prof[i]
        f = float(np.median(p[d >= 6]))
        dedans = p[(d >= -8) & (d <= -2)]
        o = float(dedans[np.argmax(np.abs(dedans - f))])
        r[i] = passage(p, R[i], len(p) - 1, -1, f, o)
    b = boucher(th, r)
    if b is None:
        res["msg"] = "bord pas assez net"; return res
    r, ok = b
    bord = np.column_stack([cx + r * np.cos(th), cy + r * np.sin(th)])
    G, P, u, v, ctr = pied_a_coulisse(bord)
    S = lacet(bord)
    res.update(ok=True, bord=bord, th=th, ecart=r - np.median(r), G_px=G, P_px=P, u=u, v=v, centre=ctr,
               S_px=S, D_eq_px=2 * math.sqrt(S / math.pi),
               G=cal.d(G), P=cal.d(P), S=cal.s(S), rayons_ok=100 * ok.mean(),
               cat=categorie(G, P))                                   # CATÉGORIE (forme d1/d2, comme la cam 1)
    return res


# =========================================================================================================
# 7. MÉTHODE 2 : BOIS + ELLIPSE + ÉCORCE (conseillée)
# =========================================================================================================
def methode2(img, cal):
    g = gris(img)
    m, seuil = otsu(g)                                                # le BOIS coupé = le plus CLAIR de la branche
    seuils = [seuil]
    plein, c = forme(m, sans_bord=True)                               # pas le fond (il touche les bords de l'image)
    if c is None:                                                     # FOND SOMBRE : le 1er Otsu sépare le fond du reste
        m, seuil2 = otsu_au_dessus(g, seuil)                          # → 2e Otsu sur la partie claire : bois / écorce
        seuils.append(seuil2)
        plein, c = forme(m, sans_bord=True)
    res = {"methode": 2, "ok": False, "msg": "", "masque": m, "contour": c, "plein": plein,
           "seuils": seuils, "histo": histo(g)}
    if c is None:
        res["msg"] = "pas de bois clair au milieu (fond trop proche du bois ? éclairage ?)"; return res
    cx, cy, th, d, R, prof = rayons(g, c, -25, ECORCE_MAX_PX + 30)
    n = len(th)
    r, jm, Lm, nb = (np.full(n, np.nan), np.zeros(n, int), np.full(n, np.nan), np.full(n, np.nan))
    fen = np.nonzero((d >= -8) & (d <= 12))[0]                        # zone de l'anneau d'écorce, autour du bord guide
    for i in range(n):                                                # BORD BOIS / ÉCORCE (sub-pixel), ANCRÉ SUR L'ANNEAU
        p = prof[i]
        bois = float(np.median(p[(d >= -14) & (d <= -6)]))            # niveau du bois juste dedans
        j = fen[int(np.argmin(p[fen]))]                               # le point le plus SOMBRE = l'anneau d'écorce
        if bois - p[j] < CONTRASTE_MIN:
            continue                                                  # pas d'anneau visible sur ce rayon
        r[i] = passage(p, R[i], j, -1, float(p[j]), bois)             # de l'anneau VERS le centre : 1er passage à 50 %
        jm[i], Lm[i], nb[i] = j, p[j], bois                           # (les taches du bois, plus loin, ne gênent plus)
    b = boucher(th, r)
    if b is None:
        res["msg"] = "bord du bois pas assez net"; return res
    r, ok = b
    bord = np.column_stack([cx + r * np.cos(th), cy + r * np.sin(th)])
    E, garde = ellipse_robuste(bord)
    Gb, Pb, u, v, ctr = axes(E)
    ec = ecart_ellipse(bord, E)
    # --- ÉCORCE, aux 2 bouts du PETIT axe (derrière l'écorce : le fond, jamais la tige).
    # Le flou élargit un anneau fin mais garde sa SURFACE sombre : épaisseur = surface sombre / profondeur.
    #   ∫ profil (du bois au fond) = bois × (r_bois − s) + écorce × e + fond × (t − r_bois − e)
    #   → e = (∫ profil − bois × (r_bois − s) − fond × (t − r_bois)) / (écorce − fond)
    # niveau VRAI de l'écorce = les 5 % de rayons les plus sombres (là où l'anneau est assez large pour l'atteindre).
    L_ec = float(np.nanpercentile(Lm[ok & np.isfinite(Lm)], 5)) if np.isfinite(Lm).any() else float("nan")
    phi_v = math.atan2(v[1], v[0])
    ep, pts_e = [], []
    for i in range(n):
        dphi = min(abs((th[i] - phi_v + math.pi) % (2 * math.pi) - math.pi),
                   abs((th[i] - phi_v) % (2 * math.pi) - math.pi))    # écart angulaire au petit axe (2 bouts)
        if dphi > math.radians(ANGLE_ECORCE) or not np.isfinite(Lm[i]):
            continue
        p, Ri = prof[i], R[i]
        k = lambda x: int(np.searchsorted(Ri, r[i] + x))
        if k(ECORCE_MAX_PX + 25) >= len(p):
            continue
        fond = float(np.median(p[k(ECORCE_MAX_PX):k(ECORCE_MAX_PX + 25)]))   # niveau du fond (au-delà de l'écorce)
        if abs(fond - Lm[i]) < CONTRASTE_MIN:
            continue                                                  # fond ≈ écorce : le bord de l'écorce ne se voit pas
        a20 = passage(p, Ri, jm[i], +1, float(Lm[i]), fond, 0.2)      # NETTETÉ du bord écorce / fond :
        a80 = passage(p, Ri, jm[i], +1, float(Lm[i]), fond, 0.8)      # de 20 % à 80 % en moins de FLOU_MAX_PX
        if not (np.isfinite(a20) and np.isfinite(a80)) or a80 - a20 > FLOU_MAX_PX:
            continue                                                  # bord flou ou ombre : pas fiable
        if fond < Lm[i] - CONTRASTE_MIN:                              # FOND PLUS SOMBRE que l'écorce (fond noir) :
            n_ec = float(np.median(p[k(2):k(5)]))                     # palier de l'écorce, puis passage à 50 % vers le fond
            ro = passage(p, Ri, k(2), +1, n_ec, fond)
            e_i = ro - r[i] if np.isfinite(ro) else float("nan")
        else:                                                         # fond plus clair : SURFACE sombre de l'anneau
            if not np.isfinite(L_ec) or abs(fond - L_ec) < CONTRASTE_MIN:
                continue                                              # écorce et fond pareils : rien à mesurer
            s_, t_ = r[i] - 10, r[i] + ECORCE_MAX_PX                  # du bois (10 px dedans) au fond
            mk = (Ri >= s_) & (Ri <= t_)
            I = float(np.sum(p[mk]) * 0.1)                            # intégrale du profil (pas de 0,1 px)
            e_i = (I - nb[i] * (r[i] - s_) - fond * (t_ - r[i])) / (L_ec - fond)
        if 0.3 < e_i < ECORCE_MAX_PX:
            ep.append(e_i); pts_e.append((cx + (r[i] + e_i) * math.cos(th[i]), cy + (r[i] + e_i) * math.sin(th[i])))
    e_px = float(np.median(ep)) if len(ep) >= 5 else None             # épaisseur d'écorce mesurée (px)
    e_mm = ECORCE_MM if ECORCE_MM is not None else cal.l(e_px)       # valeur fixe, sinon mesurée
    # --- face entière (écorce comprise)
    G_b, P_b = cal.d(Gb), cal.d(Pb)
    if e_mm is not None and P_b:
        P_x = P_b + 2 * e_mm
        G_x = G_b * P_x / P_b                                         # le biais allonge aussi l'écorce : × 1 / cos a
        S_x = math.pi / 4 * G_x * P_x
    else:
        P_x = G_x = S_x = None
    cosa = min(Pb / Gb, 1.0)
    res.update(ok=True, bord=bord, garde=garde, th=th, ecart=ec, ellipse=E, G_px=Gb, P_px=Pb, u=u, v=v, centre=ctr,
               G_bois=G_b, P_bois=P_b, S_bois=cal.s(lacet(bord)), S_ell_bois=cal.s(math.pi / 4 * Gb * Pb),
               e=e_mm, e_mesuree=e_px is not None, n_ecorce=len(ep), pts_ecorce=np.array(pts_e) if pts_e else None,
               G=G_x, P=P_x, S=S_x, angle=math.degrees(math.acos(cosa)),
               rayons_ok=100 * ok.mean(), ellipse_ok=100 * garde.mean(),
               ecart_rms=float(np.sqrt(np.mean(ec[garde] ** 2))),
               cat=categorie(G_x, P_x) if P_x is not None else categorie(Gb, Pb))   # CATÉGORIE (forme d1/d2, comme la cam 1)
    if e_px is not None:
        res["e_px"] = e_px
    elif ECORCE_MM is None:
        res["msg_ecorce"] = ("ECORCE NON MESUREE : bord de l'ecorce invisible (fond = meme gris que l'ecorce, flou "
                             "ou ombre) -> fond clair uni derriere, mise au point, ou ECORCE_MM")
    return res


def mesurer(img, cal, methode):
    return methode1(img, cal) if methode == 1 else methode2(img, cal)


# =========================================================================================================
# 8. AFFICHAGE : 4 fenêtres
# =========================================================================================================
def ligne(img, pts, coul, ep, ferme=False):
    p = np.round(np.asarray(pts) * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(img, [p], ferme, coul, ep, cv2.LINE_AA, shift=4)


def contour_ellipse(ctr, u, v, G, P, n=180):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return ctr + np.outer(0.5 * G * np.cos(t), u) + np.outer(0.5 * P * np.sin(t), v)


def dessin(img, res):
    """
    Renvoie l'image (SANS dessin) et la zone du zoom sur la face. Les traits sont tracés APRÈS le zoom (traits()) :
    ils gardent EPAIS pixels à l'écran, quel que soit le grossissement.
    """
    if not res.get("ok"):
        return img, None
    P = res["P_px"]
    x0, y0 = np.floor(res["bord"].min(axis=0) - 0.6 * P).astype(int)  # zoom sur la face
    x1, y1 = np.ceil(res["bord"].max(axis=0) + 0.6 * P).astype(int)
    H, W = img.shape[:2]
    return img, (max(0, x0), max(0, y0), min(W, x1), min(H, y1))


def traits(t, vers, res, ep=None):
    """
    Dessins sur la case DÉJÀ ZOOMÉE (épaisseur fixe à l'écran) :
    orange = oblong de la face entière (écorce comprise) ; jaune = oblong du bois ; violet = grand diamètre du bois ;
    cyan = petit diamètre du bois ; vert = bord mesuré ; rouge = centre. Sans mesure : contour Otsu en rouge.
    """
    ep = EPAIS if ep is None else ep
    if not res.get("ok"):
        if res.get("contour") is not None:
            ligne(t, vers(res["contour"].reshape(-1, 2)), (0, 0, 255), ep, ferme=True)
        return
    G, P, u, v, ctr = res["G_px"], res["P_px"], res["u"], res["v"], res["centre"]
    ligne(t, vers(res["bord"]), (0, 255, 0), max(1, ep - 1), ferme=True)              # bord mesuré (vert, plus fin)
    if res["methode"] == 2:
        ligne(t, vers(contour_ellipse(ctr, u, v, G, P)), (0, 215, 255), ep, ferme=True)   # oblong du bois (jaune)
        e = res.get("e_px") or 0.0                                                    # écorce (px)
        if e > 0:
            Px = P + 2 * e; Gx = G * Px / P                                           # face entière (écorce comprise)
            ligne(t, vers(contour_ellipse(ctr, u, v, Gx, Px)), (0, 140, 255), ep, ferme=True)   # oblong ORANGE
    ligne(t, vers(np.array([ctr - 0.5 * G * u, ctr + 0.5 * G * u])), (255, 0, 255), ep)   # grand diamètre (violet)
    ligne(t, vers(np.array([ctr - 0.5 * P * v, ctr + 0.5 * P * v])), (255, 255, 0), ep)   # petit diamètre (cyan)
    c = vers(np.array([ctr]))[0]
    cv2.circle(t, (int(round(c[0])), int(round(c[1]))), ep + 2, (0, 0, 255), -1, cv2.LINE_AA)   # centre (rouge)


def tuile_otsu(res, box, w=TUILE_W, h=TUILE_H):
    """
    Fenêtre 2 EXPLIQUÉE :
      en haut  : le masque en couleurs, même zoom que la fenêtre 1 :
                 NOIR = plus sombre que le seuil (écorce, tige, ombre) ;
                 GRIS = plus clair que le seuil mais REJETÉ (touche le bord de l'image = fond, ou trop petit) ;
                 VERT = la forme GARDÉE (le bois, remplie : la moelle ne compte pas) ;
      en bas   : l'histogramme des gris (image floutée 21×21) avec le(s) seuil(s) d'Otsu.
    """
    t = np.full((h, w, 3), 235, np.uint8)
    m = res.get("masque")
    if m is None:
        return t
    col = np.zeros(m.shape + (3,), np.uint8)
    col[m > 0] = (190, 190, 190)                                      # clair mais rejeté (gris)
    if res.get("plein") is not None:
        col[res["plein"] > 0] = (80, 200, 80)                         # forme gardée (vert)
        if res.get("contour") is not None:
            cv2.drawContours(col, [res["contour"]], -1, (0, 110, 0), 2, cv2.LINE_AA)
    if box:
        col = col[box[1]:box[3], box[0]:box[2]]
    H_img = 262
    t[26:26 + H_img] = tuile(col, w, H_img)
    y = 26 + H_img + 18
    lignes = [((40, 40, 40), "NOIR : plus sombre que le seuil (ecorce, tige, ombre)"),
              ((150, 150, 150), "GRIS : plus clair que le seuil, mais REJETE (touche le bord = fond, ou trop petit)"),
              ((60, 170, 60), "VERT : forme GARDEE = " + ("le BOIS (remplie : la moelle ne compte pas)" if res["methode"] == 2
                                                         else "l'objet entier (face + tige si visible)"))]
    for c, txt in lignes:
        cv2.rectangle(t, (12, y - 11), (26, y + 2), c, -1)
        cv2.putText(t, txt, (34, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1, cv2.LINE_AA)
        y += 19
    # --- histogramme
    hg = res.get("histo")
    if hg is None:
        return t
    x0, x1, yb, yh = 40, w - 20, h - 26, y + 4                        # cadre du graphique
    hv = np.log1p(hg.astype(float))                                   # échelle LOG : on voit aussi les petits pics
    hv = hv / max(hv.max(), 1e-9)
    X = lambda g: int(x0 + (x1 - x0) * g / 255.0)
    for g_ in range(256):
        cv2.line(t, (X(g_), yb), (X(g_), int(yb - (yb - yh) * hv[g_])), (150, 120, 90), 2)
    cv2.line(t, (x0, yb), (x1, yb), (60, 60, 60), 1)
    for i, sv in enumerate(res.get("seuils", [])):
        c = (0, 0, 220) if i == 0 else (0, 140, 255)
        cv2.line(t, (X(sv), yh - 2), (X(sv), yb), c, 2)
        cv2.putText(t, f"seuil {i + 1} = {sv:.0f}", (min(X(sv) + 4, x1 - 95), yh + 12 + 14 * i),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)
    nom = "ecart au fond (0 = fond)" if res["methode"] == 1 else "gris (0 = noir, 255 = blanc)"
    cv2.putText(t, "sombre", (x0, yb + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (60, 60, 60), 1, cv2.LINE_AA)
    cv2.putText(t, "clair", (x1 - 36, yb + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (60, 60, 60), 1, cv2.LINE_AA)
    cv2.putText(t, f"histogramme log, {nom} - a droite du seuil = blanc dans le masque", (x0 + 60, yb + 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (60, 60, 60), 1, cv2.LINE_AA)
    return t


def zoom_tuile(d, box, w, h):
    """Zoom de l'image dessinée dans une case w × h. Renvoie (case, fonction pixels image → pixels case)."""
    x0, y0 = (box[0], box[1]) if box else (0, 0)
    crop = d[box[1]:box[3], box[0]:box[2]] if box else d
    f = min(w / crop.shape[1], h / crop.shape[0])
    r = cv2.resize(crop, (max(1, int(crop.shape[1] * f)), max(1, int(crop.shape[0] * f))), interpolation=cv2.INTER_AREA)
    t = np.zeros((h, w, 3), np.uint8)
    oy, ox = (h - r.shape[0]) // 2, (w - r.shape[1]) // 2
    t[oy:oy + r.shape[0], ox:ox + r.shape[1]] = r
    return t, (lambda pts: (np.asarray(pts, float) - [x0, y0]) * f + [ox, oy])   # pixels image → pixels case


def texte_lisible(img, txt, org, taille, coul, ep=1):
    """Texte avec un contour noir : lisible sur le bois clair comme sur le fond."""
    cv2.putText(img, txt, org, cv2.FONT_HERSHEY_SIMPLEX, taille, (0, 0, 0), ep + 3, cv2.LINE_AA)
    cv2.putText(img, txt, org, cv2.FONT_HERSHEY_SIMPLEX, taille, coul, ep, cv2.LINE_AA)


def etiquettes(t, vers, res, cal, taille=0.55):
    """Valeurs du grand D (violet) et du petit D (cyan) du BOIS, écrites au bout de leur trait (pour l'opérateur)."""
    if not res.get("ok") or res.get("methode") != 2:
        return
    u = cal.u
    ctr, G, P = res["centre"], res["G_px"], res["P_px"]
    for vec, L, val, nom, coul in ((res["u"], G, res["G_bois"], "G", (255, 0, 255)),
                                   (res["v"], P, res["P_bois"], "P", (255, 255, 0))):
        a, b = (tuple(int(round(x)) for x in vers(np.array([q]))[0]) for q in (ctr + 0.5 * L * vec, ctr - 0.5 * L * vec))
        bout = a if (a[0] > b[0] or (a[0] == b[0] and a[1] > b[1])) else b   # le bout de droite (ou du bas)
        txt = f"{nom} {val:.3f} {u}".replace(".", ",")
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, taille, 2)
        x = min(max(bout[0] + 8, 4), t.shape[1] - tw - 4)
        y = min(max(bout[1] + (th // 2 if nom == "G" else th + 6), th + 4), t.shape[0] - 4)
        texte_lisible(t, txt, (x, y), taille, coul, 2 if taille >= 0.8 else 1)


def tuile(img, w=TUILE_W, h=TUILE_H):
    """Image réduite dans une tuile w × h (bandes noires si besoin)."""
    t = np.zeros((h, w, 3), np.uint8)
    if img is None or img.size == 0:
        return t
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    f = min(w / img.shape[1], h / img.shape[0])
    r = cv2.resize(img, (max(1, int(img.shape[1] * f)), max(1, int(img.shape[0] * f))), interpolation=cv2.INTER_AREA)
    y, x = (h - r.shape[0]) // 2, (w - r.shape[1]) // 2
    t[y:y + r.shape[0], x:x + r.shape[1]] = r
    return t


def titre(t, txt):
    cv2.rectangle(t, (0, 0), (t.shape[1], 26), (30, 30, 30), -1)
    cv2.putText(t, txt, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)


def graphe_ecart(res, w=TUILE_W, h=TUILE_H):
    """Fenêtre 3 : écart du bord mesuré à l'ellipse (méthode 2) ou au rayon médian (méthode 1), sur 360°."""
    t = np.full((h, w, 3), 245, np.uint8)
    if not res.get("ok"):
        return t
    e = np.asarray(res["ecart"], float)
    th = np.degrees(res["th"]) + 180
    lim = max(2.0, float(np.percentile(np.abs(e), 98)) * 1.2)
    X = lambda a: int(50 + (w - 70) * a / 360); Y = lambda v: int(h / 2 - (h / 2 - 40) * v / lim)
    cv2.line(t, (50, Y(0)), (w - 20, Y(0)), (150, 150, 150), 1)
    for k in (-1, 1):
        cv2.putText(t, f"{k * lim:+.1f} px", (2, Y(k * lim) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90, 90, 90), 1, cv2.LINE_AA)
    pts = np.array([[X(a), Y(v)] for a, v in zip(th, np.clip(e, -lim, lim))], np.int32)
    cv2.polylines(t, [pts], False, (200, 80, 0), 1, cv2.LINE_AA)
    if res["methode"] == 2:
        for a, v, gk in zip(th, np.clip(e, -lim, lim), res["garde"]):
            if not gk:
                cv2.circle(t, (X(a), Y(v)), 2, (0, 0, 255), -1)
    cv2.putText(t, "angle autour du centre (0-360 deg)", (w // 2 - 130, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (90, 90, 90), 1, cv2.LINE_AA)
    return t


def panneau(res, cal, etat, w=TUILE_W, h=TUILE_H):
    """Fenêtre 4 : résultats en texte."""
    t = np.full((h, w, 3), 25, np.uint8)
    u = cal.u; u2 = "mm2" if cal.ok else "px2"
    f = lambda x, n=3: "-" if x is None else f"{x:.{n}f}"
    L = [f"METHODE {res['methode']} : " + ("SILHOUETTE (face + tige si visible)" if res["methode"] == 1
                                           else "BOIS + ELLIPSE + ECORCE"),
         f"Calibration : {cal.a:.5f} mm/px" if cal.ok else "PAS CALIBREE (touche c) -> pixels", ""]
    if not res.get("ok"):
        L.append("PAS DE MESURE : " + res.get("msg", ""))
    elif res["methode"] == 1:
        L += [f"Surface       : {f(res['S'], 2)} {u2}", f"Grand D       : {f(res['G'])} {u}",
              f"Petit D       : {f(res['P'])} {u}", f"D equivalent  : {f(cal.d(res['D_eq_px']))} {u}  (calibration)",
              f"Rayons OK     : {res['rayons_ok']:.0f} %", "",
              "ATTENTION : si la tige se voit derriere la face,", "grand D et surface sont FAUX -> methode 2 (m)."]
    else:
        L += ["FACE ENTIERE (ecorce comprise) :",
              f"  Surface     : {f(res['S'], 2)} {u2}", f"  Grand D     : {f(res['G'])} {u}",
              f"  Petit D     : {f(res['P'])} {u}",
              f"Ecorce        : {f(res['e'])} {u}" + ("  (mesuree, %d rayons)" % res["n_ecorce"] if res["e_mesuree"]
                                                       else ("  (fixe ECORCE_MM)" if ECORCE_MM is not None else "  (NON mesuree)")),
              "BOIS seul (sans ecorce) :",
              f"  Surface     : {f(res['S_bois'], 2)} {u2}   ellipse {f(res['S_ell_bois'], 2)}",
              f"  Grand D     : {f(res['G_bois'])} {u}", f"  Petit D     : {f(res['P_bois'])} {u}",
              f"Angle de coupe (arccos P/G) : {res['angle']:.1f} deg",
              f"Ellipse : {res['ellipse_ok']:.0f} % des points, ecart rms {res['ecart_rms']:.2f} px",
              f"Rayons OK     : {res['rayons_ok']:.0f} %"]
    if res.get("msg_ecorce"):
        L += ["ECORCE NON MESUREE (fond = ecorce, flou ou ombre) :", "  pas d'oblong orange, categorie sur le bois"]
    L += ["", "orange = face entiere (categorie)  jaune = bois",
          "violet = grand D bois  cyan = petit D bois  vert = bord  rouge = centre"] + etat
    for i, s in enumerate(L):
        cv2.putText(t, s, (12, 50 + 21 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (235, 235, 235), 1, cv2.LINE_AA)
    # --- CATÉGORIE de l'oblong (forme d1/d2, comme la caméra 1), en haut à droite, en couleur
    cat = res.get("cat") if res.get("ok") else None
    x0, y0, x1, y1 = w - 230, 34, w - 12, 150
    cv2.rectangle(t, (x0, y0), (x1, y1), COULEURS_CAT[cat["num"]] if cat else COULEURS_CAT[0], -1)
    cv2.putText(t, "CATEGORIE (oblong orange)", (x0 + 10, y0 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    sans_acc = lambda x: x.replace("é", "e").replace("è", "e")       # OpenCV n'écrit pas les accents
    if cat:
        cv2.putText(t, str(cat["num"]), (x0 + 10, y0 + 75), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (255, 255, 255), 3, cv2.LINE_AA)
        cv2.putText(t, sans_acc(cat["nom"]), (x0 + 55, y0 + 62), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(t, f"forme d1/d2 = {cat['rapport']:.2f}", (x0 + 10, y0 + 102), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
    else:
        cv2.putText(t, "-", (x0 + 10, y0 + 75), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (255, 255, 255), 3, cv2.LINE_AA)
        cv2.putText(t, "pas de mesure", (x0 + 10, y0 + 102), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return t


def mosaique(img, res, cal, etat):
    d, box = dessin(img, res)
    t1, vers = zoom_tuile(d, box, TUILE_W, TUILE_H)
    traits(t1, vers, res)                                             # dessins tracés APRÈS le zoom (traits fins)
    etiquettes(t1, vers, res, cal)                                    # valeurs G / P du bois (oblong jaune)
    t2, t3, t4 = tuile_otsu(res, box), graphe_ecart(res), panneau(res, cal, etat)
    titre(t1, "1  CAMERA 2 : face coupee (zoom)")
    titre(t2, "2  SEGMENTATION OTSU (" + ("ecart au fond" if res["methode"] == 1 else "bois clair")
          + (", 2 seuils : fond sombre" if len(res.get("seuils", [])) > 1 else "") + ")")
    titre(t3, "3  ECART BORD / " + ("ELLIPSE" if res["methode"] == 2 else "RAYON MEDIAN") + " (px)"); titre(t4, "4  RESULTATS")
    return np.vstack([np.hstack([t1, t2]), np.hstack([t3, t4])]), d


# =========================================================================================================
# 8b. ÉCRAN OPÉRATEUR (écran tactile) : image + 2 oblongs + catégorie en gros + mesures + boutons
# =========================================================================================================
BARRE_H = 110                                                         # hauteur de la barre de boutons (px)
BOUTONS = [("ENREGISTRER", ord('s'), (46, 125, 50)), ("VUE TECHNIQUE", ord('e'), (90, 70, 50)),
           ("QUITTER", ord('q'), (40, 40, 198))]


def ecran_tactile(principal=False):
    """
    Position et taille de l'ÉCRAN TACTILE, lues avec xrandr : le 2e écran (pas le principal) s'il y en a 2,
    sinon le seul écran. Renvoie (x, y, largeur, hauteur) ou None (xrandr absent : fenêtre au hasard).
    """
    try:
        txt = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return None
    ecr = []
    for l in txt.splitlines():
        m = re.match(r"^(\S+) connected( primary)? (\d+)x(\d+)\+(\d+)\+(\d+)", l)
        if m:
            ecr.append((m.group(2) is not None, int(m.group(5)), int(m.group(6)), int(m.group(3)), int(m.group(4))))
    if not ecr:
        return None
    choix = [e for e in ecr if e[0] == principal] or ecr
    return choix[0][1:]


def zones_boutons(W, H):
    """Rectangles (x0, y0, x1, y1) des boutons, en bas de l'écran."""
    n, m = len(BOUTONS), 16
    lb = (W - (n + 1) * m) // n
    return [(m + i * (lb + m), H - BARRE_H + m // 2, m + i * (lb + m) + lb, H - m // 2) for i in range(n)]


def barre_boutons(t, vue_tech):
    W, H = t.shape[1], t.shape[0]
    cv2.rectangle(t, (0, H - BARRE_H), (W, H), (24, 24, 24), -1)
    for (txt, _, coul), (x0, y0, x1, y1) in zip(BOUTONS, zones_boutons(W, H)):
        if txt == "VUE TECHNIQUE" and vue_tech:
            txt = "VUE OPERATEUR"
        cv2.rectangle(t, (x0, y0), (x1, y1), coul, -1)
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 1.1, 2)
        cv2.putText(t, txt, ((x0 + x1 - tw) // 2, (y0 + y1 + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.1,
                    (255, 255, 255), 2, cv2.LINE_AA)


def ecran_operateur(img, res, cal, etat, W, H):
    """
    ÉCRAN OPÉRATEUR : à gauche l'image (oblong orange = face entière, jaune = bois, G violet et P cyan avec leurs
    valeurs) ; à droite la CATÉGORIE en gros (oblong orange) et les mesures. Texte sans accents (OpenCV).
    """
    t = np.full((H, W, 3), 20, np.uint8)
    hz = H - BARRE_H
    wi = int(W * 0.60)                                                # 60 % de la largeur pour l'image
    d, box = dessin(img, res)
    z, vers = zoom_tuile(d, box, wi, hz)
    traits(z, vers, res)                                              # dessins tracés APRÈS le zoom (traits fins)
    k = max(0.7, min(1.4, W / 1920 * 1.1))                            # taille du texte selon l'écran
    etiquettes(z, vers, res, cal, taille=k)
    t[:hz, :wi] = z
    x = wi + 30
    ok = res.get("ok")
    cat = res.get("cat") if ok else None
    # --- CATÉGORIE (oblong orange)
    cv2.rectangle(t, (x, 30), (W - 30, int(hz * 0.36)), COULEURS_CAT[cat["num"]] if cat else COULEURS_CAT[0], -1)
    cv2.putText(t, "CATEGORIE (oblong " + ("jaune" if res.get("msg_ecorce") else "orange") + ")", (x + 20, 30 + int(42 * k)), cv2.FONT_HERSHEY_SIMPLEX, 0.9 * k,
                (255, 255, 255), 2, cv2.LINE_AA)
    sans_acc = lambda s_: s_.replace("é", "e").replace("è", "e")
    if cat:
        cv2.putText(t, str(cat["num"]), (x + 20, int(hz * 0.36) - int(30 * k)), cv2.FONT_HERSHEY_SIMPLEX, 4.2 * k,
                    (255, 255, 255), int(8 * k), cv2.LINE_AA)
        cv2.putText(t, sans_acc(cat["nom"]), (x + int(150 * k), int(hz * 0.36) - int(80 * k)), cv2.FONT_HERSHEY_SIMPLEX,
                    1.3 * k, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(t, f"d1/d2 = {cat['rapport']:.2f}".replace(".", ","), (x + int(150 * k), int(hz * 0.36) - int(35 * k)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9 * k, (255, 255, 255), 2, cv2.LINE_AA)
    else:
        cv2.putText(t, "-", (x + 20, int(hz * 0.36) - int(30 * k)), cv2.FONT_HERSHEY_SIMPLEX, 4.2 * k,
                    (255, 255, 255), int(8 * k), cv2.LINE_AA)
    # --- MESURES
    u = cal.u; u2 = "mm2" if cal.ok else "px2"
    f = lambda v, n=3: "-" if v is None else f"{v:.{n}f}".replace(".", ",")
    y = int(hz * 0.36) + int(60 * k)
    if not ok:
        L = [("PAS DE MESURE", (80, 80, 255), 1.1), (res.get("msg", "")[:40], (200, 200, 200), 0.7)]
    elif res["methode"] == 2:
        L = [("FACE ENTIERE (orange)", (0, 140, 255), 0.95),
             (f"  surface   {f(res.get('S'), 2)} {u2}", (235, 235, 235), 1.0),
             (f"  grand D   {f(res.get('G'))} {u}", (235, 235, 235), 1.0),
             (f"  petit D   {f(res.get('P'))} {u}", (235, 235, 235), 1.0),
             ("BOIS (jaune)", (0, 215, 255), 0.95),
             (f"  grand D   {f(res.get('G_bois'))} {u}", (255, 0, 255), 1.0),
             (f"  petit D   {f(res.get('P_bois'))} {u}", (255, 255, 0), 1.0),
             (f"ecorce {f(res.get('e'))} {u}   angle {res['angle']:.1f} deg".replace(".", ","), (180, 180, 180), 0.75)]
    else:
        L = [("METHODE 1 : SILHOUETTE", (0, 140, 255), 0.95),
             (f"  surface   {f(res.get('S'), 2)} {u2}", (235, 235, 235), 1.0),
             (f"  grand D   {f(res.get('G'))} {u}", (255, 0, 255), 1.0),
             (f"  petit D   {f(res.get('P'))} {u}", (255, 255, 0), 1.0)]
    if ok and res.get("msg_ecorce"):
        L += [("ECORCE NON MESUREE : pas d'oblong orange", (80, 180, 255), 0.75),
              ("(fond = gris de l'ecorce, flou ou ombre)", (80, 180, 255), 0.65),
              ("-> categorie calculee sur le bois (jaune)", (80, 180, 255), 0.65)]
    if not cal.ok:
        L.append(("PAS CALIBREE : valeurs en pixels (touche c)", (80, 180, 255), 0.7))
    L += [(e_, (150, 150, 150), 0.65) for e_ in etat]
    for txt, coul, tl in L:
        cv2.putText(t, txt, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tl * k, coul, 2 if tl >= 0.9 else 1, cv2.LINE_AA)
        y += int(46 * k * max(tl, 0.75))
    barre_boutons(t, False)
    return t


def ecran_technique(mos, W, H):
    """VUE TECHNIQUE : les 4 fenêtres, réduites à la taille de l'écran (au-dessus de la barre de boutons)."""
    t = np.full((H, W, 3), 20, np.uint8)
    t[:H - BARRE_H] = tuile(mos, W, H - BARRE_H)
    barre_boutons(t, True)
    return t


# =========================================================================================================
# 9. ENREGISTREMENT : 1 ligne CSV par mesure (+ photo brute + dessin)
# =========================================================================================================
COLONNES = ["date_heure", "source", "methode", "unite", "surface", "grand_D", "petit_D", "ecorce", "ecorce_mesuree",
            "surface_bois", "grand_D_bois", "petit_D_bois", "angle_coupe_deg", "ellipse_pct_points", "ecart_rms_px",
            "rayons_ok_pct", "rapport_d1_d2", "categorie", "image"]


def val(x):
    if x is None:
        return ""
    if isinstance(x, (bool, np.bool_)):
        return "oui" if x else "non"
    if isinstance(x, (float, np.floating)):
        s = f"{float(x):.5f}"
        return s.replace(".", ",") if VIRGULE else s
    return str(x)


def ligne_csv(fichier, res, cal, source, image_rel):
    nouveau = not os.path.exists(fichier)
    g = lambda k: res.get(k) if res.get("ok") else None
    row = [time.strftime("%Y-%m-%d %H:%M:%S"), source, res["methode"], cal.u, g("S"), g("G"), g("P"), g("e"),
           g("e_mesuree"), g("S_bois"), g("G_bois"), g("P_bois"), g("angle"), g("ellipse_ok"), g("ecart_rms"),
           g("rayons_ok"), (res["cat"]["rapport"] if res.get("ok") and res.get("cat") else None),
           (f"{res['cat']['num']} - {res['cat']['nom']}" if res.get("ok") and res.get("cat") else ""),
           image_rel]
    with open(fichier, "a", encoding="utf-8-sig" if nouveau else "utf-8", newline="") as f:
        if nouveau:
            f.write(";".join(COLONNES) + "\n")
        f.write(";".join(val(x) for x in row) + "\n")


# =========================================================================================================
# 10. MODE DOSSIER : toutes les photos → CSV + dessins
# =========================================================================================================
def mode_dossier(dossier, cal):
    photos = sorted(p for p in glob.glob(os.path.join(dossier, "*")) if p.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")))
    sortie = os.path.join(dossier, "resultats_oblong_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(sortie, exist_ok=True)
    fic = os.path.join(sortie, "mesures.csv")
    for p in photos:
        img = cv2.imread(p)
        if img is None:
            continue
        for meth in (1, 2):
            t0 = time.perf_counter()
            res = mesurer(img, cal, meth)
            ms = (time.perf_counter() - t0) * 1000
            mos, _ = mosaique(img, res, cal, [os.path.basename(p)])
            nom = f"{os.path.splitext(os.path.basename(p))[0]}_m{meth}.jpg"
            cv2.imwrite(os.path.join(sortie, nom), mos, [cv2.IMWRITE_JPEG_QUALITY, 90])
            ligne_csv(fic, res, cal, os.path.basename(p), nom)
            s = (f"S {res['S']:.2f}  G {res['G']:.3f}  P {res['P']:.3f} {cal.u}"
                 + (f"  catégorie {res['cat']['num']} ({res['cat']['nom']})" if res.get("cat") else "") if res.get("ok") and res.get("S")
                 else res.get("msg") or "face entière non calculée")
            print(f"{os.path.basename(p):30s} méthode {meth} : {s}   ({ms:.0f} ms)")
    print("→", sortie)


# =========================================================================================================
# 11. PROGRAMME PRINCIPAL (caméra ou photo)
# =========================================================================================================
def main():
    dossier_script = os.path.dirname(os.path.abspath(__file__))
    cal = Calibration(os.path.join(dossier_script, FICHIER_CAL))
    print("Calibration :", f"{cal.a:.5f} mm/px" if cal.ok else "absente → pixels (touche c)")
    if "--dossier" in sys.argv[:-1]:
        mode_dossier(sys.argv[sys.argv.index("--dossier") + 1], cal)
        return
    arg = next((a for a in sys.argv[1:] if not a.startswith("--")), "0")
    src = (SourceBasler(arg if len(arg) >= 6 else int(arg)) if arg.isdigit() else SourceImage(arg))
    methode, stab = METHODE, Stabilisateur()
    session = os.path.join(dossier_script, DOSSIER_SESSIONS, time.strftime("session_%Y%m%d_%H%M%S"))
    cal_px, ref_mm, moy, dern_moy = None, None, None, []
    fen = "Camera 2 - face coupee (oblong)  -  q quitter"
    cv2.namedWindow(fen, cv2.WINDOW_NORMAL)
    geo = ecran_tactile(principal="--ecran-principal" in sys.argv)   # (x, y, largeur, hauteur) de l'écran tactile
    W, H = (geo[2], geo[3]) if geo else (1920, 1080)
    if "--fenetre" in sys.argv:                                       # mode développement : fenêtre normale
        W, H = 1600, 900
        cv2.resizeWindow(fen, W, H)
    else:
        if geo:
            cv2.moveWindow(fen, geo[0], geo[1])                       # sur l'écran tactile…
        cv2.setWindowProperty(fen, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)   # …en plein écran
    print("Écran :", f"{W}×{H} à ({geo[0]}, {geo[1]})" if geo else "inconnu (xrandr absent) → 1920×1080")
    vue_tech = False                                                  # False = ÉCRAN OPÉRATEUR, True = 4 fenêtres
    clic = []                                                         # touches « tapées » sur l'écran tactile

    def souris(ev, x, y, flags, param):
        """Doigt (ou souris) sur un bouton → même effet que la touche du clavier."""
        if ev == cv2.EVENT_LBUTTONDOWN:
            for (_, code, _), (x0, y0, x1, y1) in zip(BOUTONS, zones_boutons(W, H)):
                if x0 <= x <= x1 and y0 <= y <= y1:
                    clic.append(code)
    cv2.setMouseCallback(fen, souris)
    print("Touches : m méthode · c calibrer · r effacer calibration · s enregistrer · a moyenne · +/- expo · "
          "e vue technique / opérateur · q quitter")
    try:
        while True:
            brut = src.lire()
            if brut is None:
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue
            img = stab.ajouter(brut)                                  # anti-vibration toujours active
            try:
                res = mesurer(img, cal, methode)
            except Exception as e:                                    # une image ratée n'arrête jamais le programme
                res = {"methode": methode, "ok": False, "msg": f"{type(e).__name__}: {e}", "masque": None}
            # --- calibration en cours (toujours avec le DISQUE vu en entier = méthode 1, diamètre équivalent)
            if cal_px is not None:
                r1 = res if methode == 1 else methode1(img, cal)
                if r1.get("ok"):
                    cal_px.append(r1["D_eq_px"])
                if len(cal_px) >= N_MOYENNE:
                    px, sd = float(np.mean(cal_px)), float(np.std(cal_px, ddof=1))
                    cal.ajouter(px, ref_mm)
                    print(f"Étalon Ø {ref_mm:.3f} mm = {px:.3f} px (± {sd:.3f}) → {cal.a:.6f} mm/px, b = {cal.b:+.4f} mm"
                          f" ({len(cal.etalons)} étalon(s))")
                    cal_px = None
            # --- moyenne (répétabilité)
            if moy is not None and res.get("ok") and res.get("S") is not None:
                moy.append((res["S"], res["G"], res["P"]) + ((res["e"] or float("nan"),) if methode == 2 else (float("nan"),)))
                if len(moy) >= N_MOYENNE:
                    a = np.array(moy, float)
                    mo, sd = np.nanmean(a, axis=0), np.nanstd(a, axis=0, ddof=1)
                    dern_moy = [f"MOYENNE {len(a)} images ({cal.u}) : valeur +/- ecart-type"] + \
                               [f"  {n:8s} {m:9.4f} +/- {s:.4f}" for n, m, s in zip(("surface", "grand D", "petit D", "ecorce"), mo, sd)]
                    print("\n".join(dern_moy))
                    moy = None
            etat = [f"Anti-vibration : {stab.n}/{N_STAB}" + (" (fige)" if stab.n >= N_STAB else "")]
            if cal_px is not None:
                etat.append(f"CALIBRATION disque {ref_mm:.3f} mm : {len(cal_px)}/{N_MOYENNE} - ne bouge pas")
            if moy is not None:
                etat.append(f"Moyenne : {len(moy)}/{N_MOYENNE}")
            etat += dern_moy
            mos, d = mosaique(img, res, cal, etat)
            vue = ecran_technique(mos, W, H) if vue_tech else ecran_operateur(img, res, cal, etat, W, H)
            cv2.imshow(fen, vue)
            k = cv2.waitKey(1) & 0xFF
            if k == 255 and clic:
                k = clic.pop(0)                                       # bouton touché sur l'écran
            if k == ord('q'):
                break
            elif k == ord('e'):
                vue_tech = not vue_tech                               # écran opérateur ↔ 4 fenêtres
            elif k == ord('m'):
                methode = 2 if methode == 1 else 1
                print("Méthode", methode)
            elif k == ord('c'):
                try:
                    ref_mm = float(input("Place un DISQUE étalon EN FACE de la caméra, à la place de la face coupée\n"
                                         "(bout d'une tige calibrée coupé droit, pièce…). Diamètre en mm : ").replace(",", "."))
                    cal_px = []
                except ValueError:
                    print("Nombre invalide.")
            elif k == ord('r'):
                cal.effacer(); print("Calibration effacée → pixels.")
            elif k == ord('a'):
                moy = []; print(f"Moyenne sur {N_MOYENNE} images…")
            elif k in (ord('+'), ord('=')):
                src.exposition(1.5)
            elif k == ord('-'):
                src.exposition(1 / 1.5)
            elif k == ord('s'):                                       # photo brute + dessin + 1 ligne CSV
                os.makedirs(session, exist_ok=True)
                n = len(glob.glob(os.path.join(session, "*_brute.png"))) + 1
                cv2.imwrite(os.path.join(session, f"mesure_{n:03d}_brute.png"), img)   # pour la refaire en mode dossier
                cv2.imwrite(os.path.join(session, f"mesure_{n:03d}_4fenetres.jpg"), mos, [cv2.IMWRITE_JPEG_QUALITY, 90])
                cv2.imwrite(os.path.join(session, f"mesure_{n:03d}_operateur.jpg"),
                            ecran_operateur(img, res, cal, [], W, H), [cv2.IMWRITE_JPEG_QUALITY, 90])
                ligne_csv(os.path.join(session, "mesures.csv"), res, cal, f"mesure_{n:03d}", f"mesure_{n:03d}_brute.png")
                print(f"Enregistré : {session} (mesure {n})")
    finally:
        src.fermer()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
