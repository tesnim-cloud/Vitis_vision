# -*- coding: utf-8 -*-
"""
cam2_oblong.py — CAMÉRA 2 DE LA MACHINE : face coupée (l'oblong), MÉTHODE « CONTOURS DÉPLIÉS ».
Copie de Vitis_vision/camera/7test_oblong_cam2/oblong_cam2_contours.py (validée sur les vraies photos du 10/12),
PLUS, pour la machine (section 13, en bas) :
    • Camera2 : la caméra 2 lue et mesurée dans un FIL À PART (la caméra 1 ne ralentit pas : ≈ 0,3 s par mesure) ;
    • image_ihm() : l'image envoyée à l'IHM = « ce que voit la caméra » + « zoom » avec les 2 oblongs ;
    • face_mesuree() : surface, grand D, petit D et CATÉGORIE (oblong orange) pour la comparaison.
Utilisé par vitis_vision.py. Reste aussi un programme de TEST tout seul (sans la caméra 1, sans l'IHM C#) :

    python3 cam2_oblong.py 0                 caméra Basler n° 0 (ou 1, ou son N° DE SÉRIE)
    python3 cam2_oblong.py photo.png         une photo
    python3 cam2_oblong.py --dossier photos/ toutes les photos d'un dossier → CSV + images
    options : --fenetre (fenêtre normale) · --ecran-principal (plein écran sur l'écran principal)
              --ecran NOM  (plein écran sur cette sortie, ex. --ecran HDMI-1 ; la liste est affichée au démarrage)

DESSIN : 2 OBLONGS — jaune = ellipse du bois ; orange = la même agrandie de l'écorce (P + 2e, même rapport G/P).
Toutes les mesures sont prises sur ces 2 oblongs.

POURQUOI CHANGER ?
    Une vraie face n'est PAS une ellipse parfaite (bosse, côté aplati, fente). La 1re version forçait une ellipse :
    elle ne collait au bord que d'un côté. Ici on suit le VRAI contour, sans forme imposée.

LA MÉTHODE « CONTOURS DÉPLIÉS » :
    1) GUIDE (seulement pour savoir OÙ chercher) : Otsu classique du bois clair (flou 21×21, seuil d'Otsu, nettoyage
       7×7, forme claire qui ne touche pas le bord de l'image) → centre et taille approximative de la face ;
    2) IMAGE DÉPLIÉE autour du centre (coordonnées polaires) : chaque COLONNE est un rayon (720 rayons = 1 tous les
       0,5°), chaque LIGNE une distance au centre (tous les 0,25 px). Le bord de la face devient une ligne presque
       horizontale (voir la fenêtre 2) ;
    3) BORD DU BOIS (JAUNE) = le chemin qui fait le TOUR COMPLET, passe par le plus fort « clair → sombre » (bois →
       écorce) et ne saute jamais de plus de 0,75 px d'un rayon au suivant : PROGRAMMATION DYNAMIQUE (le meilleur
       chemin parmi tous, calculé exactement). Les taches du bois ne peuvent pas l'attirer : il doit rester continu ;
    4) BORD EXTÉRIEUR DE L'ÉCORCE (ORANGE) par la COULEUR : ΔE (Lab) à la couleur du fond ; pixels « colorés » /
       « fond » (Otsu sur ΔE) ; frontière qui laisse le moins de fond dedans et de couleur dehors, continue
       (programmation dynamique). Marche que l'écorce soit plus claire OU plus foncée que le fond ;
    5) Là où ce bord n'est pas VU (côté de la tige, fond du même gris que l'écorce, flou) : épaisseur d'écorce donnée
       par un MODÈLE LISSE ajusté sur les rayons où il est vu : e(θ) = c0 + c2·cos 2θ + s2·sin 2θ (l'écorce paraît
       plus épaisse le long du grand axe : biais de la coupe). VERT = le bord de l'écorce vraiment VU ;
    6) MESURES sur les vrais contours (pas sur une ellipse) : petit D = largeur minimale (pied à coulisse sur 360
       directions), grand D = longueur perpendiculaire, surface = aire dans le contour ;
       épaisseur d'écorce = écart jaune → orange aux 2 bouts du petit axe ; angle de coupe = arccos(P / G) (contrôle).
    MÉTHODE 1 « SILHOUETTE » (touche m) : gardée pour comparer et pour la calibration (disque étalon vu en entier).

CATÉGORIE : la MÊME que la caméra 1 (CATEGORIES : forme d1 / d2), sur le contour ORANGE (face entière) ;
            si l'écorce n'est pas vue (moins de 20 % du tour) : sur le contour JAUNE (bois).

AFFICHAGE : ÉCRAN OPÉRATEUR plein écran sur l'écran tactile (boutons ENREGISTRER · VUE TECHNIQUE · QUITTER) ;
            VUE TECHNIQUE (4 fenêtres) : 1 image + dessins · 2 IMAGE DÉPLIÉE avec les 2 chemins ·
            3 épaisseur d'écorce sur 360° (vue / modèle) · 4 résultats + catégorie.
DESSINS : jaune = contour du bois · orange = contour de la face entière (écorce comprise) · vert = bord de
          l'écorce vraiment vu · violet = grand D du bois · cyan = petit D du bois · rouge = centre.
TOUCHES : e écran opérateur / vue technique · m méthode 1 / 2 · c calibrer · r effacer · s enregistrer ·
          a moyenne 15 images · + / - exposition · q quitter.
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

# Ubuntu en Wayland : une fenêtre ne peut PAS choisir son écran → on lance la fenêtre en X11 (XWayland),
# qui, lui, accepte d'être déplacée sur l'écran tactile. (À mettre AVANT « import cv2 ».)
if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")                  # OpenCV compilé avec Qt
    os.environ.setdefault("GDK_BACKEND", "x11")                      # OpenCV compilé avec GTK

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
ECORCE_MAX_PX = 400        # l'écorce n'est pas cherchée plus loin que 400 px ni que 30 % du rayon de la face
ANGLE_ECORCE = 15.0        # rayons utilisés pour l'écorce : ± 15° autour des 2 bouts du petit axe
# RECHERCHE DE LA FACE, quelle que soit la DISTANCE et la POSITION (tout est relatif à la taille de la face)
RECH_LARGEUR = 640         # la face est cherchée sur une image réduite à 640 px de large (rapide)
TAILLE_MIN, TAILLE_MAX = 0.02, 0.95   # diamètre de la face : de 2 % à 95 % de la hauteur de l'image
PLACE_LOIN, PLACE_PRES = 0.15, 0.75   # aide au placement : < 15 % = TROP LOIN, > 75 % (ou touche le bord) = TROP PRÈS
PLACE_IDEAL = (0.30, 0.60)            # taille idéale de la face (fraction de la hauteur de l'image)
N_THETA = 720              # IMAGE DÉPLIÉE : 720 rayons (1 tous les 0,5°)…
PAS_R = 0.25               # … et 1 ligne tous les 0,25 px le long du rayon (plus si la face est très grande)
NR_MAX = 900               # au plus 900 lignes dans l'image dépliée (vitesse constante, même face très proche)
SAUT_MAX_PX = 0.75         # le contour ne bouge pas de plus de 0,75 px d'un rayon au suivant (0,5° plus loin)
VU_MIN = 0.35              # bord de l'écorce « vu » si sa netteté atteint 35 % de celle du bord du bois
VU_POURCENT_MIN = 20.0     # écorce mesurée seulement si son bord est vu sur au moins 20 % du tour
LISSAGE_DEG = 2.5          # contours lissés sur ± 2,5° (enlève le petit zigzag pixel)
BANDE_ECORCE = 0.30       # le bord extérieur de l'écorce est cherché jusqu'à 30 % du rayon au-delà du bois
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
try:                                       # dans la machine : LA référence est classification.py (mêmes seuils partout)
    from classification import CATEGORIES
except ImportError:                        # programme copié tout seul ailleurs : la liste ci-dessus
    pass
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


def trouver_face(g):
    """Cherche d'abord sur l'image réduite (rapide) ; si rien n'est trouvé, recommence en pleine résolution (petite face)."""
    c, infos = trouver_face_echelle(g, RECH_LARGEUR)
    if c is None and g.shape[1] > RECH_LARGEUR:
        c, infos2 = trouver_face_echelle(g, g.shape[1])
        infos2["candidats"] += infos["candidats"]
        return c, infos2
    return c, infos


def trouver_face_echelle(g, largeur):
    """
    Trouve la FACE COUPÉE où qu'elle soit et quelle que soit sa taille (loin, près, dans un coin) :
      • image réduite à RECH_LARGEUR ; 3 flous (3, 7, 15 px) × 2 seuils d'Otsu (normal et 2e seuil « fond sombre ») ;
      • chaque TACHE CLAIRE (composantes connexes : même celles entourées de fond) est notée :
            ovale   = surface / surface de son ellipse ≈ 1, et pleine (surface / enveloppe convexe ≈ 1) ;
            anneau  = elle est plus claire que ce qui l'entoure (l'écorce sombre autour du bois) ;
            forme   = pas trop allongée (rapport des axes ≤ 3,5) ; taille entre TAILLE_MIN et TAILLE_MAX ;
            bord    = une tache qui touche le bord de l'image perd des points (fond, ou face coupée par le bord) ;
      • la meilleure note gagne.
    Renvoie (contour en pixels de l'image entière, infos) ou (None, infos).
    """
    H, W = g.shape
    f = min(1.0, largeur / W)
    gp = cv2.resize(g, (int(W * f), int(H * f)), interpolation=cv2.INTER_AREA) if f < 1 else g.copy()
    h, w = gp.shape
    meilleur, note_max, infos = None, 0.0, {"candidats": 0}
    for k in (3, 7, 15):
        b = cv2.GaussianBlur(gp, (k, k), 0)
        b8 = np.clip(b, 0, 255).astype(np.uint8)
        s1, _ = cv2.threshold(b8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        seuils = [s1]
        haut = b8[b8 > s1]
        if haut.size > 100:                                          # 2e seuil : sépare bois / écorce sur fond sombre
            seuils.append(cv2.threshold(haut.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
        for s_ in seuils:
            m = (b > s_).astype(np.uint8) * 255
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
            n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
            for i in range(1, n):
                aire = st[i, cv2.CC_STAT_AREA]
                if aire < (TAILLE_MIN * h) ** 2 * 0.5 or aire > 0.9 * h * w:
                    continue
                x0, y0, ww, hh = st[i, :4]
                comp = (lab[y0:y0 + hh, x0:x0 + ww] == i).astype(np.uint8) * 255
                cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                c = max(cs, key=cv2.contourArea) + np.array([x0, y0])
                if len(c) < 20:
                    continue
                A = cv2.contourArea(c)                                # aire avec les trous bouchés (moelle)
                (ex, ey), (ea, eb), _ = cv2.fitEllipse(c)
                if min(ea, eb) < 4 or max(ea, eb) / min(ea, eb) > 3.5:
                    continue
                diam = math.sqrt(4 * A / math.pi)
                if not (TAILLE_MIN * h <= diam <= TAILLE_MAX * h):
                    continue
                ovale = A / (math.pi / 4 * ea * eb)
                pleine = A / max(cv2.contourArea(cv2.convexHull(c)), 1)
                if ovale < 0.75 or pleine < 0.85:
                    continue
                plein = np.zeros((h, w), np.uint8); cv2.drawContours(plein, [c], -1, 255, cv2.FILLED)
                ep = max(2, int(0.12 * diam / 2))                     # anneau autour : 12 % du rayon
                autour = cv2.dilate(plein, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ep + 1, 2 * ep + 1))) & ~plein
                if autour.sum() == 0:
                    continue
                contraste = float(gp[plein > 0].mean() - gp[autour > 0].mean())   # bois plus clair que l'écorce autour
                if contraste < 8:
                    continue
                touche = x0 <= 1 or y0 <= 1 or x0 + ww >= w - 1 or y0 + hh >= h - 1
                note = (min(ovale, 1 / ovale) * pleine * min(1.0, contraste / 40.0)
                        * (0.5 if touche else 1.0) * (0.85 + 0.15 * min(1.0, diam / (0.3 * h))))
                infos["candidats"] += 1
                if note > note_max:
                    note_max, meilleur = note, (c, touche, diam)
    if meilleur is None:
        return None, infos
    c, touche, diam = meilleur
    infos.update(note=note_max, touche_bord=touche, taille=diam / h)  # taille = diamètre / hauteur de l'image
    return np.round(c.astype(np.float64) / f).astype(np.int32), infos


def placement(infos):
    """Aide au placement : texte + couleur (BGR) selon la taille de la face dans l'image."""
    t = infos.get("taille")
    if t is None:
        return "FACE NON TROUVEE : la mettre devant la camera, bois bien eclaire", (60, 60, 230)
    if infos.get("touche_bord") or t > PLACE_PRES:
        return "TROP PRES (la face touche le bord) : RECULER", (40, 120, 255)
    if t < PLACE_LOIN:
        return "TROP LOIN : RAPPROCHER", (40, 120, 255)
    if PLACE_IDEAL[0] <= t <= PLACE_IDEAL[1]:
        return "PLACEMENT OK", (80, 200, 80)
    return "PLACEMENT ACCEPTABLE", (60, 200, 220)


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


def ellipse_robuste(pts, tours=3):
    """
    OBLONG = ellipse ajustée sur les points d'un contour (cv2.fitEllipse, moindres carrés), 3 tours :
    à chaque tour on enlève les points trop loin de l'ellipse (> 3 × l'écart typique : éclat, bosse, ombre).
    Renvoie (centre, u = direction du grand axe, v = direction du petit axe, grand D, petit D) en px, ou None.
    """
    pts = np.asarray(pts, np.float64)
    garde = np.ones(len(pts), bool)
    ell = None
    for _ in range(tours):
        if garde.sum() < 12:                                          # pas assez de points pour une ellipse
            break
        (ex, ey), (w, h), ang = cv2.fitEllipse(pts[garde].astype(np.float32))
        a = math.radians(ang)
        d1 = np.array([math.cos(a), math.sin(a)]); d2 = np.array([-d1[1], d1[0]])   # axes de l'ellipse (w le long de d1)
        if w >= h:
            u, v, G, P = d1, d2, w, h
        else:
            u, v, G, P = d2, d1, h, w
        ctr = np.array([ex, ey])
        ell = (ctr, u, v, float(G), float(P))
        q = pts - ctr                                                 # écart de chaque point à l'ellipse (≈ px)
        ru = q @ u / (0.5 * G); rv = q @ v / (0.5 * P)
        rho = np.hypot(ru, rv)                                        # 1 = sur l'ellipse
        ecart = np.abs(rho - 1) * np.hypot(0.5 * G * ru, 0.5 * P * rv) / np.maximum(rho, 1e-9)
        mad = 1.4826 * float(np.median(ecart[garde]))
        garde = ecart < max(3 * mad, 0.5)
    return ell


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
# 7. MÉTHODE 2 : CONTOURS DÉPLIÉS (image polaire + programmation dynamique)
# =========================================================================================================
def ecart_couleur_fond(img, cx, cy, rayon):
    """
    ΔE (Lab, clarté comptée à moitié : moins sensible aux ombres) de chaque pixel à la COULEUR DU FOND.
    Couleur du fond = médiane des pixels d'un anneau de 1,6 à 2,4 × le rayon de la face (dans l'image).
    """
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 0] *= 100.0 / 255.0; lab[..., 1] -= 128.0; lab[..., 2] -= 128.0
    H, W = img.shape[:2]
    pas = max(1, int(rayon / 60))                                     # 1 pixel sur « pas » suffit pour la médiane
    yy, xx = np.mgrid[0:H:pas, 0:W:pas]
    rho = np.hypot(xx - cx, yy - cy)
    ann = (rho > 1.6 * rayon) & (rho < 2.4 * rayon)
    echant = lab[::pas, ::pas][ann] if ann.any() else lab[::pas, ::pas].reshape(-1, 3)
    fond = np.median(echant, axis=0)
    d = lab - fond
    d[..., 0] *= 0.5
    return np.sqrt((d * d).sum(-1)), fond


def raffine_couleur(P, path, pas, d):
    """
    Sur chaque rayon, position SOUS-PIXEL de la frontière : passage à 50 % entre le ΔE de la face (juste dedans,
    de 1 à d px) et celui du fond (juste dehors, de 1 à d px), cherché à ± d px autour du chemin trouvé.
    """
    nr, nt = P.shape
    k = max(1, int(round(d / pas))); k1 = max(1, int(round(1.0 / pas)))
    r = path.astype(np.float64) * pas
    for j in range(nt):
        i = int(path[j])
        if i - k < 0 or i + k >= nr:
            continue
        col = P[:, j]
        dedans = float(np.median(col[i - k:i - k1 + 1])); dehors = float(np.median(col[i + k1:i + k + 1]))
        if dedans - dehors < 1e-3:
            continue
        mi = 0.5 * (dedans + dehors)
        seg = col[i - k:i + k + 1] - mi
        z = np.nonzero((seg[:-1] > 0) & (seg[1:] <= 0))[0]           # passages « face → fond »
        if len(z):
            q = z[np.argmin(np.abs(z - k))]                           # le plus proche du chemin
            t = seg[q] / (seg[q] - seg[q + 1])
            r[j] = (i - k + q + t) * pas
    return r


def lisse_median_tour(r, n):
    """Médiane glissante CIRCULAIRE sur n rayons (enlève les dents de scie), puis moyenne sur n // 2."""
    k = n // 2
    ext = np.r_[r[-k:], r, r[:k]]
    med = np.array([np.median(ext[i:i + n]) for i in range(len(r))])
    return lisse_tour(med, max(1, n // 2) | 1)


def chemin_dp(cout, saut):
    """
    Chemin de coût MINIMAL dans le tableau cout (lignes = distance au centre, colonnes = rayons) : 1 point par
    colonne, au plus « saut » lignes d'écart entre 2 colonnes voisines, petite pénalité de pente.
    FERMÉ (il fait le tour) : on calcule sur 3 tours de suite et on garde celui du milieu.
    """
    nr, nt = cout.shape
    C = np.tile(cout, (1, 3))
    acc = C[:, 0].copy()
    arg = np.zeros(C.shape, np.int32)
    idx = np.arange(nr)
    for j in range(1, C.shape[1]):
        best = np.full(nr, np.inf); bi = np.zeros(nr, np.int32)
        for dlt in range(-saut, saut + 1):
            src = np.clip(idx + dlt, 0, nr - 1)
            val = acc[src] + 0.02 * abs(dlt)                          # petite pénalité de pente : chemin lisse
            m = val < best
            best[m] = val[m]; bi[m] = src[m]
        acc = best + C[:, j]
        arg[:, j] = bi
    path = np.zeros(C.shape[1], np.int32)
    path[-1] = int(np.argmin(acc))
    for j in range(C.shape[1] - 1, 0, -1):                             # on remonte le meilleur chemin
        path[j - 1] = arg[path[j], j]
    return path[nt:2 * nt]


def sous_pixel(D, path, signe):
    """Position SOUS-PIXEL du bord : sommet de la parabole passant par 3 valeurs de la dérivée."""
    nr = D.shape[0]
    j = np.arange(D.shape[1]); i = np.clip(path, 1, nr - 2)
    a, b, c = signe * D[i - 1, j], signe * D[i, j], signe * D[i + 1, j]
    den = a - 2 * b + c
    dlt = np.where(np.abs(den) > 1e-9, 0.5 * (a - c) / np.where(np.abs(den) > 1e-9, den, 1), 0.0)
    return i + np.clip(dlt, -0.5, 0.5)


def lisse_tour(r, n):
    """Moyenne glissante CIRCULAIRE sur n rayons (le contour fait le tour : le début rejoint la fin)."""
    if n <= 1:
        return r
    k = n // 2
    return np.convolve(np.r_[r[-k:], r, r[:k]], np.ones(2 * k + 1) / (2 * k + 1), "valid")


def methode2(img, cal):
    g = gris(img)
    # --- 1. GUIDE : la face, où qu'elle soit et quelle que soit sa taille (trouver_face)
    c, infos = trouver_face(g)
    res = {"methode": 2, "ok": False, "msg": "", "masque": None, "contour": c, "plein": None,
           "seuils": [], "histo": None, "infos": infos, "placement": placement(infos)}
    if c is None:
        res["msg"] = "face non trouvee (%d tache(s) claire(s) testee(s))" % infos["candidats"]; return res
    mo = cv2.moments(c)
    cx, cy = mo["m10"] / mo["m00"], mo["m01"] / mo["m00"]             # centre de la face (guide)
    pts = c.reshape(-1, 2).astype(float)
    ang = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx); rc = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    th = np.linspace(-math.pi, math.pi, N_THETA, endpoint=False)
    o_ = np.argsort(ang)
    rg = lisse_tour(np.interp(th, ang[o_], rc[o_], period=2 * math.pi), 31)   # rayon du guide, lissé
    # --- 2. IMAGE DÉPLIÉE (r × θ) et dérivée le long du rayon
    pas_r = max(PAS_R, float(rg.max()) * 1.6 / NR_MAX)                # grande face : pas plus grand (vitesse constante)
    r = np.arange(0.0, float(rg.max()) * 1.6, pas_r)
    X = (cx + np.outer(r, np.cos(th))).astype(np.float32)
    Y = (cy + np.outer(r, np.sin(th))).astype(np.float32)
    Pol = cv2.remap(cv2.GaussianBlur(g, (0, 0), 1.0), X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    D = np.gradient(cv2.GaussianBlur(Pol, (0, 0), sigmaX=2, sigmaY=1), axis=0) / pas_r   # > 0 : plus clair en s'éloignant
    R2 = r[:, None]
    saut_px = max(SAUT_MAX_PX, 0.005 * float(np.median(rg)))          # saut permis proportionnel à la taille de la face
    saut = max(1, int(round(saut_px / pas_r)))
    dedans = (X >= 0) & (X <= g.shape[1] - 1) & (Y >= 0) & (Y <= g.shape[0] - 1)   # points DANS l'image
    # --- 3. BORD DU BOIS : le plus fort « clair → sombre » (dérivée la plus NÉGATIVE), autour du guide
    bande = (R2 > 0.7 * rg[None, :]) & (R2 < 1.3 * rg[None, :])
    pb = chemin_dp(np.where(bande, D, 1e6), saut)
    rb = lisse_tour(sous_pixel(D, pb, -1) * pas_r, max(1, int(round(LISSAGE_DEG / 0.5))))
    nette_bois = np.abs(D[pb, np.arange(N_THETA)])                    # netteté du bord du bois, rayon par rayon
    # --- 4. BORD EXTÉRIEUR DE L'ÉCORCE par la COULEUR (l'écorce peut être plus claire OU plus foncée que le fond) :
    #   ΔE = écart de couleur (Lab) de chaque pixel à la couleur du FOND (médiane d'un anneau 1,6 à 2,4 × rayon) ;
    #   pixels « colorés » (face, écorce) / « fond » séparés par un seuil d'Otsu sur ΔE ;
    #   sur chaque rayon, la frontière est mise là où elle laisse le MOINS d'erreurs : le moins de fond DEDANS et le
    #   moins de couleur DEHORS ; programmation dynamique = frontière continue (un creux entre 2 bosses d'écorce
    #   ne l'arrête plus).
    dE, coul_fond = ecart_couleur_fond(img, cx, cy, float(np.median(rb)))
    PolC = cv2.remap(cv2.GaussianBlur(dE, (0, 0), 1.5), X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    rm = float(np.median(rb))
    bande2 = (R2 > rb[None, :] + max(1.0, 0.01 * rm)) & (R2 < rb[None, :] + BANDE_ECORCE * rb[None, :]) & dedans
    if bande2.sum() < 100:
        res["msg"] = "face trop petite ou coupee par le bord de l'image"; return res
    seuil_c = float(cv2.threshold(np.clip(PolC[bande2], 0, 255).astype(np.uint8).reshape(-1, 1), 0, 255,
                                  cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    colore, fond_px = (PolC > seuil_c) & bande2, (PolC <= seuil_c) & bande2
    erreurs = (np.cumsum(fond_px, axis=0) - fond_px) + np.cumsum(colore[::-1], axis=0)[::-1]   # fond dedans + couleur dehors
    pe = chemin_dp(np.where(bande2, erreurs.astype(np.float32) * pas_r, 1e6), saut)
    re_ = raffine_couleur(PolC, pe, pas_r, max(2.0, 0.02 * rm))      # position SOUS-PIXEL : 50 % face / fond
    jj = np.arange(N_THETA)
    kk = lambda dd: np.clip(np.round((re_ + dd) / pas_r).astype(int), 0, len(r) - 1)
    marche = PolC[kk(-max(3.0, 0.02 * rm)), jj] - PolC[kk(max(3.0, 0.02 * rm)), jj]   # saut de couleur à travers le bord
    hors = ~dedans[kk(0), jj]                                         # bord trouvé HORS de l'image (face coupée)
    vu = (marche > 0.5 * seuil_c) & ~hors                             # bord de l'écorce vraiment VU sur ce rayon
    gap = re_ - rb                                                    # épaisseur d'écorce le long du rayon (px)
    # --- 5. MODÈLE LISSE de l'épaisseur là où le bord n'est pas vu
    A = np.column_stack([np.ones_like(th), np.cos(2 * th), np.sin(2 * th)])
    garde = vu.copy()
    modele, re2 = None, None
    if 100 * vu.mean() >= VU_POURCENT_MIN:
        for _ in range(3):                                            # 3 tours : rayons aberrants enlevés
            cf, *_ = np.linalg.lstsq(A[garde], gap[garde], rcond=None)
            resid = gap - A @ cf
            mad = 1.4826 * float(np.median(np.abs(resid[garde])))
            garde = vu & (np.abs(resid) < max(3 * mad, 0.5))
        modele = A @ cf
        re2 = lisse_median_tour(np.where(garde, re_, rb + modele), 15)   # vu + modèle, sans dents de scie (± 3,5°)
    bois = np.column_stack([cx + rb * np.cos(th), cy + rb * np.sin(th)])
    face = None if re2 is None else np.column_stack([cx + re2 * np.cos(th), cy + re2 * np.sin(th)])
    # --- 6. OBLONGS : une ellipse sur le bord du bois (jaune), une sur le bord de l'écorce (orange) ;
    #        toutes les mesures sont prises SUR CES OBLONGS (ce qui est dessiné = ce qui est mesuré)
    ell_b = ellipse_robuste(bois)
    if ell_b is None:
        res["msg"] = "bord du bois introuvable"; return res
    ctr, u, v, Gb, Pb = ell_b
    G_b, P_b, S_b = cal.d(Gb), cal.d(Pb), cal.s(math.pi / 4 * Gb * Pb)
    ell_f = None
    if face is not None:
        # OBLONG ORANGE = l'oblong du bois agrandi de l'épaisseur d'écorce (bois et écorce = 2 cylindres de même axe,
        # coupés par le même plan → 2 ellipses de même centre, même direction, même rapport G/P) :
        #   P_ext = P_bois + 2e   (e mesurée aux 2 bouts du PETIT axe : là, derrière l'écorce, il y a le fond)
        #   G_ext = G_bois × P_ext / P_bois
        # → l'oblong orange ne part plus dans la tige ni dans l'ombre de la table.
        phi_v = math.atan2(v[1], v[0])                                # direction du petit axe
        dphi = np.minimum(np.abs((th - phi_v + math.pi) % (2 * math.pi) - math.pi),
                          np.abs((th - phi_v) % (2 * math.pi) - math.pi))
        prs = dphi < math.radians(ANGLE_ECORCE)                       # rayons aux 2 bouts du petit axe
        ep_ray = np.where(garde, gap, modele)[prs]                    # épaisseur vue (ou modèle) le long des rayons
        cos_v = np.abs(np.cos(th[prs] - phi_v))                       # rayon ≠ normale : on ramène sur le petit axe
        e_px = float(np.median(ep_ray * cos_v))
        Px = Pb + 2 * e_px; Gx = Gb * Px / Pb
        ell_f = (ctr, u, v, Gx, Px)
        G_x, P_x, S_x = cal.d(Gx), cal.d(Px), cal.s(math.pi / 4 * Gx * Px)
        cat = categorie(Gx, Px)
        angle = math.degrees(math.acos(min(Px / Gx, 1.0)))
    else:
        G_x = P_x = S_x = e_px = None
        cat = categorie(Gb, Pb)
        angle = math.degrees(math.acos(min(Pb / Gb, 1.0)))
    e_mm = ECORCE_MM if ECORCE_MM is not None else cal.l(e_px)
    if ECORCE_MM is not None and face is None:                        # épaisseur fixe : face = bois + 2 e
        P_x = P_b + 2 * e_mm; G_x = G_b * P_x / P_b; S_x = math.pi / 4 * G_x * P_x
    res.update(ok=True, bord=bois, face=face, ell_bois=ell_b, ell_face=ell_f,
               oblong_bois=contour_ellipse(ctr, u, v, Gb, Pb, 360),
               oblong_face=None if ell_f is None else contour_ellipse(*ell_f, 360), vu=garde, vu_brut=vu, th=th, gap=gap, modele=modele, centre=ctr,
               G_px=Gb, P_px=Pb, u=u, v=v, G_bois=G_b, P_bois=P_b, S_bois=S_b, G=G_x, P=P_x, S=S_x,
               e=e_mm, e_px=e_px, e_mesuree=face is not None, vu_pct=100 * garde.mean(), angle=angle, cat=cat,
               polaire=Pol, r_pol=r, pas_r=pas_r, rb=rb, re=re_, re2=re2, cx=cx, cy=cy)
    if face is None and ECORCE_MM is None:
        res["msg_ecorce"] = ("ECORCE NON MESUREE : bord vu sur moins de %.0f %% du tour (fond = gris de l'ecorce, "
                             "flou ou ombre)" % VU_POURCENT_MIN)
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


def traits(t, vers, res, ep=None, vert=True):
    """
    Dessins sur la case DÉJÀ ZOOMÉE (épaisseur fixe à l'écran) : jaune = contour du bois ; orange = contour de la face
    entière ; vert = bord de l'écorce vraiment VU ; violet = grand D du bois ; cyan = petit D du bois ; rouge = centre.
    """
    ep = EPAIS if ep is None else ep
    if not res.get("ok"):
        if res.get("contour") is not None:
            ligne(t, vers(res["contour"].reshape(-1, 2)), (0, 0, 255), ep, ferme=True)
        return
    if res["methode"] == 2:
        if res.get("oblong_face") is not None:
            if vert:                                                                  # points du bord VU (vert, vue technique)
                for q in vers(res["face"][res["vu"]][::3]):
                    cv2.circle(t, (int(round(q[0])), int(round(q[1]))), 1, (0, 255, 0), -1, cv2.LINE_AA)
            ligne(t, vers(res["oblong_face"]), (0, 140, 255), ep, ferme=True)         # OBLONG EXTÉRIEUR (orange)
        ligne(t, vers(res["oblong_bois"]), (0, 215, 255), ep, ferme=True)             # OBLONG INTÉRIEUR, bois (jaune)
    else:
        ligne(t, vers(res["bord"]), (0, 255, 0), ep, ferme=True)                      # méthode 1 : silhouette (vert)
    G, P, u, v, ctr = res["G_px"], res["P_px"], res["u"], res["v"], res["centre"]
    ligne(t, vers(np.array([ctr - 0.5 * G * u, ctr + 0.5 * G * u])), (255, 0, 255), ep)   # grand diamètre (violet)
    ligne(t, vers(np.array([ctr - 0.5 * P * v, ctr + 0.5 * P * v])), (255, 255, 0), ep)   # petit diamètre (cyan)
    c = vers(np.array([ctr]))[0]
    cv2.circle(t, (int(round(c[0])), int(round(c[1]))), ep + 2, (0, 0, 255), -1, cv2.LINE_AA)   # centre (rouge)


def tuile_otsu(res, box, w=TUILE_W, h=TUILE_H):
    """
    Fenêtre 2 : l'IMAGE DÉPLIÉE autour du centre (méthode 2) — chaque colonne = un rayon (0° à 360°, de gauche à
    droite), chaque ligne = une distance au centre (centre en HAUT). Le bord de la face y est presque horizontal.
    Jaune = chemin du bord du bois ; orange = chemin du bord de l'écorce ; vert = là où ce bord est vraiment vu.
    Méthode 1 : le masque (blanc = objet).
    """
    t = np.full((h, w, 3), 235, np.uint8)
    if res.get("methode") != 2 or not res.get("ok"):
        m = res.get("masque")
        if m is not None:
            t[26:] = tuile(m[box[1]:box[3], box[0]:box[2]] if box else m, w, h - 26)
        return t
    Pol, r = res["polaire"], res["r_pol"]
    rmax = float(np.max(res["re2"] if res.get("re2") is not None else res["rb"])) * 1.25
    pr = res.get("pas_r", PAS_R)
    nr = int(min(len(r), rmax / pr))
    img = cv2.cvtColor(np.clip(Pol[:nr], 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    hh = h - 26 - 92                                                  # hauteur de l'image (place pour la légende)
    img = cv2.resize(img, (w, hh), interpolation=cv2.INTER_AREA)
    fy = hh / (nr * pr); fx = w / N_THETA
    X = (np.arange(N_THETA) * fx).astype(np.int32)
    def courbe(rr, coul, masque=None):
        Y = np.clip(rr * fy, 0, hh - 1).astype(np.int32)
        for i in range(N_THETA):
            if masque is None or masque[i]:
                cv2.circle(img, (int(X[i]), int(Y[i])), 1, coul, -1)
    courbe(res["rb"], (0, 215, 255))
    if res.get("re2") is not None:
        courbe(res["re2"], (0, 140, 255))
        courbe(res["re2"], (0, 255, 0), res["vu"])
    t[26:26 + hh] = img
    y = 26 + hh + 18
    for coul, txt in (((60, 60, 60), "IMAGE DEPLIEE : colonne = un rayon (0 -> 360 deg), ligne = distance au centre (centre en haut)"),
                      ((0, 170, 220), "JAUNE : chemin du bord du bois (le plus fort clair -> sombre, sans saut, tour complet)"),
                      ((0, 120, 230), "ORANGE : chemin du bord exterieur de l'ecorce (modele lisse ou il n'est pas vu)"),
                      ((40, 160, 40), "VERT : bord de l'ecorce vraiment VU (%.0f %% du tour)" % res.get("vu_pct", 0))):
        cv2.putText(t, txt, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, coul, 1, cv2.LINE_AA)
        y += 19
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
    # contour noir = le MÊME texte (même épaisseur, donc mêmes espacements) décalé de 2 px autour ;
    # (un texte plus épais est aussi plus LARGE avec OpenCV → les 2 ne se superposaient pas)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        cv2.putText(img, txt, (org[0] + dx, org[1] + dy), cv2.FONT_HERSHEY_SIMPLEX, taille, (0, 0, 0), ep, cv2.LINE_AA)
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
    """Fenêtre 3 (méthode 2) : ÉPAISSEUR D'ÉCORCE le long de chaque rayon (px) sur 360° : vert = vue, orange = modèle."""
    t = np.full((h, w, 3), 245, np.uint8)
    if not res.get("ok") or res.get("methode") != 2:
        return t
    gap, vu, mod = res["gap"], res["vu"], res.get("modele")
    top = float(np.percentile(gap, 98)) * 1.2 + 1
    X = lambda i: int(50 + (w - 70) * i / N_THETA); Y = lambda vv: int(h - 40 - (h - 80) * min(max(vv, 0), top) / top)
    cv2.line(t, (50, Y(0)), (w - 20, Y(0)), (150, 150, 150), 1)
    for k in (0.5, 1.0):
        cv2.putText(t, f"{k * top:.0f} px", (4, Y(k * top) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90, 90, 90), 1, cv2.LINE_AA)
    for i in range(N_THETA):
        cv2.circle(t, (X(i), Y(gap[i])), 1, (0, 170, 0) if vu[i] else (190, 190, 190), -1)
    if mod is not None:
        cv2.polylines(t, [np.array([[X(i), Y(mod[i])] for i in range(N_THETA)], np.int32)], False, (0, 140, 255), 2, cv2.LINE_AA)
    cv2.putText(t, "vert = epaisseur vue   gris = non vue   orange = modele lisse", (60, 46), cv2.FONT_HERSHEY_SIMPLEX,
                0.45, (60, 60, 60), 1, cv2.LINE_AA)
    cv2.putText(t, "angle autour du centre (0-360 deg)", (w // 2 - 130, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (90, 90, 90), 1, cv2.LINE_AA)
    return t


def panneau(res, cal, etat, w=TUILE_W, h=TUILE_H):
    """Fenêtre 4 : résultats en texte."""
    t = np.full((h, w, 3), 25, np.uint8)
    u = cal.u; u2 = "mm2" if cal.ok else "px2"
    f = lambda x, n=3: "-" if x is None else f"{x:.{n}f}"
    L = [f"METHODE {res['methode']} : " + ("SILHOUETTE (face + tige si visible)" if res["methode"] == 1
                                           else "CONTOURS DEPLIES"),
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
              f"Ecorce        : {f(res['e'])} {u}" + ("  (vue %.0f %% du tour + modele)" % res["vu_pct"] if res["e_mesuree"]
                                                       else ("  (fixe ECORCE_MM)" if ECORCE_MM is not None else "  (NON mesuree)")),
              "BOIS seul (sans ecorce) :",
              f"  Surface     : {f(res['S_bois'], 2)} {u2}",
              f"  Grand D     : {f(res['G_bois'])} {u}", f"  Petit D     : {f(res['P_bois'])} {u}",
              f"Angle de coupe (arccos P/G) : {res['angle']:.1f} deg",
              f"Bord de l'ecorce vu sur {res['vu_pct']:.0f} % du tour"]
    if res.get("msg_ecorce"):
        L += ["ECORCE NON MESUREE (bord vu < %.0f %% du tour) :" % VU_POURCENT_MIN, "  pas de contour orange, categorie sur le bois"]
    if res.get("placement"):
        L += ["PLACEMENT : " + res["placement"][0]]
    L += ["", "jaune = bois  orange = face entiere (categorie)  vert = ecorce vue",
          "violet = grand D bois  cyan = petit D bois  rouge = centre"] + etat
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
    titre(t2, "2  IMAGE DEPLIEE autour du centre + chemins" if res["methode"] == 2 else "2  SEGMENTATION OTSU (ecart au fond)")
    titre(t3, "3  EPAISSEUR D'ECORCE sur 360 deg (px)" if res["methode"] == 2 else "3  -"); titre(t4, "4  RESULTATS")
    return np.vstack([np.hstack([t1, t2]), np.hstack([t3, t4])]), d


# =========================================================================================================
# 8b. ÉCRAN OPÉRATEUR (écran tactile) : image + 2 oblongs + catégorie en gros + mesures + boutons
# =========================================================================================================
BARRE_H = 110                                                         # hauteur de la barre de boutons (px)
BOUTONS = [("ENREGISTRER", ord('s'), (46, 125, 50)), ("VUE TECHNIQUE", ord('e'), (90, 70, 50)),
           ("QUITTER", ord('q'), (40, 40, 198))]


def liste_ecrans():
    """Écrans branchés, lus avec xrandr : [(nom, principal?, x, y, largeur, hauteur)]."""
    try:
        txt = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return []
    ecr = []
    for l in txt.splitlines():
        m = re.match(r"^(\S+) connected( primary)? (\d+)x(\d+)\+(\d+)\+(\d+)", l)
        if m:
            ecr.append((m.group(1), m.group(2) is not None, int(m.group(5)), int(m.group(6)),
                        int(m.group(3)), int(m.group(4))))
    return ecr


def ecran_tactile(principal=False, nom=None):
    """
    Écran où ouvrir l'affichage. Ordre de choix :
      1) --ecran NOM (ou variable VITIS_ECRAN=NOM) : cette sortie xrandr ;
      2) --ecran-principal : l'écran principal ;
      3) sinon l'écran TACTILE = celui qui n'est PAS le principal ; si aucun n'est marqué principal,
         celui qui n'est pas en haut à gauche (0, 0) — l'écran du bureau y est presque toujours.
    Renvoie (nom, x, y, largeur, hauteur) ou None (xrandr absent).
    """
    ecr = liste_ecrans()
    for e in ecr:                                                     # la liste, pour choisir avec --ecran
        print(f"   écran {e[0]:10s} {e[4]}x{e[5]} à ({e[2]}, {e[3]})" + ("  [principal]" if e[1] else ""))
    if not ecr:
        return None
    nom = nom or os.environ.get("VITIS_ECRAN")
    if nom:
        for e in ecr:
            if e[0] == nom:
                return (e[0],) + e[2:]
        print(f"   écran « {nom} » introuvable → choix automatique")
    if principal:
        choix = [e for e in ecr if e[1]] or [e for e in ecr if (e[2], e[3]) == (0, 0)] or ecr
    elif len(ecr) == 1:
        choix = ecr
    elif any(e[1] for e in ecr):
        choix = [e for e in ecr if not e[1]]
    else:
        choix = [e for e in ecr if (e[2], e[3]) != (0, 0)] or ecr[1:]
    return (choix[0][0],) + choix[0][2:]


def toucher_sur_ecran(sortie):
    """
    Le DOIGT doit agir sur l'écran tactile, pas sur tout le bureau : xinput map-to-output <appareil tactile> <sortie>.
    (Marche en X11 ; en Wayland, régler une fois dans Paramètres → Écrans.)
    """
    try:
        txt = subprocess.run(["xinput", "list", "--name-only"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return
    for n in txt.splitlines():
        if re.search(r"touch|ilitek|eGalax|goodix|golday|wacom|multi-?touch", n, re.I) and "pen" not in n.lower():
            r = subprocess.run(["xinput", "map-to-output", n.strip(), sortie], capture_output=True, text=True)
            print(f"   tactile « {n.strip()} » → {sortie}" + ("" if r.returncode == 0 else " (échec : " + r.stderr.strip() + ")"))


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


def panneau_cameras(img, res, cal, wi, hz, k=1.0):
    """
    Les 2 VUES de la caméra 2, l'une sous l'autre, dans une image wi × hz :
      EN HAUT « CE QUE VOIT LA CAMÉRA » (image entière, oblongs fins, cadre blanc = zone zoomée) + jauge de placement ;
      EN BAS  « ZOOM » sur la face (oblong orange = face entière, jaune = bois, G violet et P cyan avec leurs valeurs).
    Sert à l'écran opérateur de ce programme ET à l'IHM de la machine (image_ihm).
    """
    t = np.full((hz, wi, 3), 20, np.uint8)
    hb = int(30 * k)                                                  # hauteur des bandeaux de titre
    hj = max(52, int(56 * k)) if "infos" in res else 0                # hauteur de la jauge de placement
    h1 = int(hz * 0.40)                                               # image ENTIÈRE : 40 % de la hauteur
    h2 = hz - h1 - hj - 2 * hb - 6                                    # ZOOM : le reste
    d, box = dessin(img, res)
    # --- 1. CE QUE VOIT LA CAMÉRA : l'image entière, réduite
    y = 0
    cv2.rectangle(t, (0, y), (wi, y + hb), (40, 40, 40), -1)
    cv2.putText(t, "CE QUE VOIT LA CAMERA (image entiere)", (10, y + int(hb * 0.72)), cv2.FONT_HERSHEY_SIMPLEX,
                0.62 * k, (255, 255, 255), 1, cv2.LINE_AA)
    y += hb
    e1, vers1 = zoom_tuile(d, None, wi, h1)
    if res.get("ok"):
        traits(e1, vers1, res, ep=1, vert=False)                      # oblongs en fin (l'image est petite)
    if box:                                                           # cadre blanc = la partie montrée dans le ZOOM
        a_, b_ = vers1(np.array([[box[0], box[1]], [box[2], box[3]]]))
        cv2.rectangle(e1, tuple(int(round(q)) for q in a_), tuple(int(round(q)) for q in b_), (255, 255, 255), 1, cv2.LINE_AA)
        texte_lisible(e1, "zoom", (int(a_[0]) + 4, max(int(a_[1]) - 6, 14)), 0.5 * k, (255, 255, 255), 1)
    t[y:y + h1] = e1
    y += h1
    if hj:                                                            # AIDE AU PLACEMENT (taille de la face)
        pl_txt, pl_coul = res["placement"]
        jauge(t, res["infos"], 20, y + 3, wi - 40, hj - 6, pl_txt, pl_coul, k)
        y += hj
    # --- 2. ZOOM sur la face
    y += 6
    cv2.rectangle(t, (0, y), (wi, y + hb), (40, 40, 40), -1)
    fz = None
    if box:                                                           # grossissement affiché à l'opérateur
        fz = min(wi / max(1, box[2] - box[0]), h2 / max(1, box[3] - box[1])) / min(wi / img.shape[1], h1 / img.shape[0])
    cv2.putText(t, "ZOOM sur la face" + (f"  (x{fz:.1f} par rapport a l'image entiere)".replace(".", ",") if fz else ""),
                (10, y + int(hb * 0.72)), cv2.FONT_HERSHEY_SIMPLEX, 0.62 * k, (255, 255, 255), 1, cv2.LINE_AA)
    y += hb
    z, vers = zoom_tuile(d, box, wi, h2)
    traits(z, vers, res, vert=False)                                  # oblongs tracés APRÈS le zoom (traits fins)
    etiquettes(z, vers, res, cal, taille=0.85 * k)
    t[y:y + h2] = z
    return t


def ecran_operateur(img, res, cal, etat, W, H):
    """
    ÉCRAN OPÉRATEUR : à gauche les 2 vues (panneau_cameras : image entière + zoom) ; à droite la CATÉGORIE en gros
    (oblong orange) et les mesures ; en bas les boutons. Texte sans accents (OpenCV).
    """
    t = np.full((H, W, 3), 20, np.uint8)
    hz = H - BARRE_H
    wi = int(W * 0.60)                                                # 60 % de la largeur pour les images
    k = max(0.7, min(1.4, W / 1920 * 1.1))                            # taille du texte selon l'écran
    t[:hz, :wi] = panneau_cameras(img, res, cal, wi, hz, k)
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


def jauge(t, infos, x, y, w, h, txt, coul, k=1.0):
    """
    AIDE AU PLACEMENT : barre de taille de la face (0 → 100 % de la hauteur de l'image) avec la zone IDÉALE en vert,
    le curseur = taille actuelle, et le conseil (TROP LOIN / TROP PRÈS / OK).
    """
    cv2.rectangle(t, (x, y), (x + w, y + h), (30, 30, 30), -1)
    bx, by, bw, bh = x + 10, y + h - 16, w - 20, 8
    cv2.rectangle(t, (bx, by), (bx + bw, by + bh), (90, 90, 90), -1)
    X = lambda v: int(bx + bw * min(max(v, 0.0), 1.0))
    cv2.rectangle(t, (X(PLACE_IDEAL[0]), by), (X(PLACE_IDEAL[1]), by + bh), (80, 200, 80), -1)
    tl = infos.get("taille")
    if tl is not None:
        cv2.rectangle(t, (X(tl) - 3, by - 6), (X(tl) + 3, by + bh + 6), (255, 255, 255), -1)
        txt = f"{txt}   (face = {100 * tl:.0f} % de l'image, ideal {100 * PLACE_IDEAL[0]:.0f}-{100 * PLACE_IDEAL[1]:.0f} %)"
    cv2.putText(t, txt, (x + 10, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * k, coul, 2, cv2.LINE_AA)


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
            "surface_bois", "grand_D_bois", "petit_D_bois", "angle_coupe_deg", "bord_ecorce_vu_pct", "ecorce_px",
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
           g("e_mesuree"), g("S_bois"), g("G_bois"), g("P_bois"), g("angle"), g("vu_pct"), g("e_px"),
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
    fen = "Camera 2 - face coupee (contours deplies)  -  q quitter"
    cv2.namedWindow(fen, cv2.WINDOW_NORMAL)
    nom_ecr = sys.argv[sys.argv.index("--ecran") + 1] if "--ecran" in sys.argv[:-1] else None
    geo = ecran_tactile(principal="--ecran-principal" in sys.argv, nom=nom_ecr)   # (nom, x, y, largeur, hauteur)
    W, H = (geo[3], geo[4]) if geo else (1920, 1080)

    def placer():
        """Fenêtre sur l'écran choisi, en plein écran. Il faut la DÉPLACER AVANT le plein écran (sinon elle reste
        en plein écran sur l'écran où elle est née = le bureau)."""
        cv2.setWindowProperty(fen, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL)
        if geo:
            cv2.moveWindow(fen, geo[1] + 40, geo[2] + 40)            # un peu à l'intérieur de l'écran tactile
        cv2.waitKey(80)                                               # laisse le gestionnaire de fenêtres la déplacer
        cv2.setWindowProperty(fen, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        cv2.waitKey(30)

    if "--fenetre" in sys.argv:                                       # mode développement : fenêtre normale
        W, H = 1600, 900
        cv2.resizeWindow(fen, W, H)
    else:
        cv2.imshow(fen, np.zeros((H, W, 3), np.uint8))               # la fenêtre doit EXISTER avant d'être déplacée
        cv2.waitKey(50)
        placer()
        if geo:
            toucher_sur_ecran(geo[0])
    print("Affichage :", f"{geo[0]} {W}×{H} à ({geo[1]}, {geo[2]})" if geo else "écran inconnu (xrandr absent) → 1920×1080")
    n_aff = 0                                                         # nombre d'images affichées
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
            n_aff += 1
            if n_aff in (5, 30) and "--fenetre" not in sys.argv:      # re-placer : certains bureaux ignorent le 1er
                placer()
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


# =========================================================================================================
# 13. POUR LA MACHINE (vitis_vision.py) : caméra 2 dans un fil à part, image pour l'IHM, face pour la comparaison
# =========================================================================================================
def image_ihm(img, res, cal, w=900, h=840):
    """Image envoyée à l'IHM C# (carte CAMÉRA 2) : les 2 vues (image entière + zoom), w × h pixels."""
    return panneau_cameras(img, res, cal, w, h, k=max(0.75, min(1.3, w / 900 * 1.0)))


def face_mesuree(res, cal):
    """
    Face RÉELLE pour la comparaison avec la caméra 1 : {"S", "G", "P", "rapport", "cat", "source", "e"}.
      source = "orange" (face entière, écorce comprise : ce que la catégorie utilise) ou "jaune" (bois seul,
      si l'écorce n'est pas mesurée). Valeurs en mm si la caméra 2 est calibrée, sinon en pixels.
    None si pas de mesure.
    """
    if not res or not res.get("ok"):
        return None
    if res.get("G") is not None and res.get("P") is not None:
        S, G, P, src = res["S"], res["G"], res["P"], "orange"
    else:
        S, G, P, src = res.get("S_bois"), res.get("G_bois"), res.get("P_bois"), "jaune"
    if G is None or P is None or P <= 0:
        return None
    cat = res.get("cat")
    ell = res.get("ell_face") if src == "orange" else res.get("ell_bois")   # oblong en PIXELS (catégorie)
    return {"Gpx": ell[3] if ell else None, "Ppx": ell[4] if ell else None, "S": S, "G": G, "P": P, "rapport": (cat or {}).get("rapport", max(G, P) / min(G, P)),
            "cat": cat, "source": src, "e": res.get("e"), "G_bois": res.get("G_bois"), "P_bois": res.get("P_bois"),
            "angle": res.get("angle"), "unite": cal.u}


class Camera2:
    """
    CAMÉRA 2 DANS UN FIL À PART : lit la caméra, anti-vibration (Stabilisateur), mesure (methode2), dessine l'image
    de l'IHM, et garde la DERNIÈRE mesure. Le programme principal (caméra 1) lit dernier() quand il veut :
    il n'attend jamais la caméra 2 (≈ 0,3 s par mesure).
        cam2 = Camera2(source, chemin_calibration) ; ... ; m = cam2.dernier() ; ... ; cam2.fermer()
    m = {"id", "img", "res", "stable", "stab", "image_ihm", "face", "t"} (id : +1 à chaque nouvelle mesure).
    CALIBRATION (DISQUE étalon vu de face, comme la touche c du programme de test) : calibrer(diametre_mm) puis
    l'avancement dans etat_calibration() ; le fichier calibration_cam2.json est écrit au bout de N_MOYENNE images.
    """
    def __init__(self, source, chemin_cal, largeur_ihm=900, hauteur_ihm=840):
        import threading
        self.src, self.cal = source, Calibration(chemin_cal)
        self.w_ihm, self.h_ihm = largeur_ihm, hauteur_ihm
        self.stab = Stabilisateur()
        self.verrou = threading.Lock()
        self._dernier, self._id = None, 0
        self._cal_px, self._cal_mm, self.cal_msg = None, None, ""
        self._expo = None                                             # facteur d'exposition demandé (appliqué dans le fil)
        self._expo_us = None                                          # exposition demandée en µs (page MAINTENANCE)
        self.actif = True
        self.fil = threading.Thread(target=self._boucle, name="camera2", daemon=True)
        self.fil.start()

    def _boucle(self):
        erreurs = set()
        while self.actif:
            try:
                if self._expo is not None and hasattr(self.src, "exposition"):
                    self.src.exposition(self._expo); self._expo = None
                if self._expo_us is not None and hasattr(self.src, "exposition"):
                    self.src.expo = float(self._expo_us); self.src.exposition(1.0); self._expo_us = None
                brut = self.src.lire()
                if brut is None:
                    time.sleep(0.01)
                    continue
                img = self.stab.ajouter(brut)                          # anti-vibration (comme la caméra 1)
                try:
                    res = methode2(img, self.cal)
                except Exception as e:                                # une image ratée n'arrête jamais la caméra
                    res = {"methode": 2, "ok": False, "msg": f"{type(e).__name__}: {e}"}
                self._calibration(img)
                vue = image_ihm(img, res, self.cal, self.w_ihm, self.h_ihm)
                with self.verrou:
                    self._id += 1
                    self._dernier = {"id": self._id, "img": img, "res": res, "stable": self.stab.n >= N_STAB,
                                     "stab": f"{self.stab.n}/{N_STAB}", "image_ihm": vue,
                                     "face": face_mesuree(res, self.cal), "t": time.time()}
                if isinstance(self.src, SourceImage):
                    time.sleep(0.05)                                  # photo fixe : pas besoin de tourner à fond
            except Exception as e:
                nom = f"{type(e).__name__}: {e}"
                if nom not in erreurs:
                    erreurs.add(nom); print("[caméra 2]", nom)
                time.sleep(0.1)

    def _calibration(self, img):
        """Calibration en cours : diamètre équivalent du DISQUE (méthode 1 : disque vu en entier) sur N_MOYENNE images."""
        if self._cal_px is None:
            return
        r1 = methode1(img, self.cal)
        if r1.get("ok"):
            self._cal_px.append(r1["D_eq_px"])
        self.cal_msg = f"CALIBRATION camera 2 : disque {self._cal_mm:.3f} mm, {len(self._cal_px)}/{N_MOYENNE} - ne bouge pas"
        if len(self._cal_px) >= N_MOYENNE:
            px, sd = float(np.mean(self._cal_px)), float(np.std(self._cal_px, ddof=1))
            self.cal.ajouter(px, self._cal_mm)
            print(f"Caméra 2 : disque Ø {self._cal_mm:.3f} mm = {px:.3f} px (± {sd:.3f}) → {self.cal.a:.6f} mm/px, "
                  f"b = {self.cal.b:+.4f} mm ({len(self.cal.etalons)} étalon(s))")
            self.cal_msg, self._cal_px = "", None

    def calibrer(self, diametre_mm):
        """Démarre la calibration avec un DISQUE étalon de diamètre connu, posé à la place de la face coupée."""
        self._cal_mm, self._cal_px = float(diametre_mm), []

    def effacer_calibration(self):
        self.cal.effacer()

    def exposition(self, f):
        self._expo = f

    def regler_expo(self, us):
        """Exposition de la caméra 2 en µs (appliquée dans le fil, à l'image suivante)."""
        self._expo_us = float(us)
        if getattr(self.src, "expo", None) is not None or not hasattr(self.src, "cam"):
            self.src.expo = float(us)                                 # (photo : retenue pour l'affichage)

    @property
    def expo(self):
        return self._expo_us if self._expo_us is not None else (getattr(self.src, "expo", None) or EXPO_US)

    def dernier(self):
        with self.verrou:
            return self._dernier

    def fermer(self):
        self.actif = False
        self.fil.join(timeout=2)
        if hasattr(self.src, "fermer"):
            self.src.fermer()


if __name__ == "__main__":
    main()
