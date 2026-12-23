# -*- coding: utf-8 -*-
"""
profil_coupe_0p01mm.py — DIAMÈTRE TOUS LES 0,01 mm DANS LA ZONE DE LA COUPE  (+ nœud, oblong, périgée, coupe)

VERSION « classification_diametre » (Vitis_vision/machine, 10/12/2026) = la version de Vitis_vision/vitis_ihm, PLUS :
    • CATÉGORIE DE DIAMÈTRE (classification.py) : caméra 1 = diamètre PRÉDIT là où la lame passe (zone_D_moyen) ;
    • CAMÉRA 2 (option --cam2), placée EN FACE de la FACE COUPÉE (l'oblong) : segmentation (Otsu classique) →
      CONTOUR EXTÉRIEUR → surface réelle, grand diamètre, petit diamètre de la face ;
    • COMPARAISON face PRÉDITE par la caméra 1 / face RÉELLE vue par la caméra 2 (surface, grand D, petit D,
      catégorie), branche par branche : CSV + carte sur l'IHM ;
    • touche v : calibration px → mm de la caméra 2 (calibration_cam2.json), avec un DISQUE étalon vu de face ;
    • caméras ouvertes par n° (0, 1) OU par n° de SÉRIE (sûr : l'ordre des caméras USB peut changer) ;
    • page OPÉRATEUR : caméra 1 ET caméra 2 EN DIRECT, côte à côte (la caméra 2 est lue à chaque image).
Tout le reste est IDENTIQUE à la version d'origine.


Une branche n'a pas le même diamètre partout. Ce qui compte pour la coupe, c'est le diamètre LÀ OÙ LA LAME PASSE.


Ce programme mesure donc le diamètre SEULEMENT dans le RECTANGLE DE LA COUPE (cadre bleu ciel) :

    • le rectangle va, le long de la branche, du bout HAUT de la ligne de coupe (T) à son bout BAS (B) ;

    • un diamètre TOUS LES PAS_MM = 0,01 mm le long de l'axe de la tige, dans ce rectangle seulement ;

    • chaque diamètre est mesuré sur une LIGNE PERPENDICULAIRE à la tige, tracée exactement à cette position
      (l'image est lue entre les pixels par interpolation bicubique, tous les 0,1 px le long de la ligne) ;
      
      bord = endroit où le gris traverse la moitié entre le FOND et la BRANCHE (sub-pixel) ;

    • avec ces diamètres, on calcule la VRAIE FACE COUPÉE (sans supposer une tige cylindrique) :

      largeur de la face en chaque point de la ligne de coupe = 2 √(R² − d²)  (R = rayon de la tige à cet endroit,

      d = distance du point à l'axe), puis surface = somme des largeurs × 0,01 mm ;

      elle est comparée à l'ellipse « tige cylindique » (D_P / cos a, π/4 × D_G × D_P) ;

    • touche s : profil_coupe_AAAAMMJJ_HHMMSS.csv (tous les points de 0,01 mm), coupe_face_….csv (largeur de la
      face tous les 0,01 mm) + une ligne de résumé dans mesures_profil_coupe.csv.







FENÊTRES : 1 caméra + RECTANGLE DE LA COUPE, 2 masque + face coupée (réelle et ellipse),
           3 GRAPHIQUES : diamètre tous les 0,01 mm dans la zone / largeur de la face, 4 informations.
IMPORTANT : 0,01 mm est PLUS PETIT qu'un pixel (≈ 0,02 à 0,05 mm). Les points ne sont donc PAS indépendants :
            plusieurs points tombent dans le même pixel, et l'image est interpolée entre les pixels. Le pas fin
            sert à suivre la forme sans « marches » et à intégrer la surface proprement ; la précision réelle
            d'UN diamètre reste celle des bords sub-pixel (quelques centièmes de pixel au mieux). Calibrer d'abord (c).
Segmentation : MÉTHODE DE SEGMENTATION N° 4 (une seule méthode dans ce fichier) : OTSU CLASSIQUE (GRIS)
    OTSU CLASSIQUE : niveaux de gris + flou 21×21 + seuil d'Otsu (un seul seuil) + nettoyage 7×7
DÉTECTION « INTELLIGENTE » DU NŒUD (version du 12/11) :
    • un APPENDICE épais (bourgeon, moignon de rameau) qui dépasse d'un côté de plus de 0,40 × diamètre est
      COUPÉ À SA RACINE : le bord de la tige est remplacé par un « pont » (trait orange) entre les 2 racines ;
      l'oblong, les limites et les diamètres sont donc mesurés sur la TIGE, pas sur l'appendice ;
    • le nœud est le plus grand RENFLEMENT par rapport à la TENDANCE de la tige (branche conique), cherché
      près de l'appendice s'il y en a un ; sans renflement net, il est placé sur la racine de l'appendice.
Schéma « la périgée » :
    • OBLONG (jaune), d1 (violet), d2 (bleu), centre (rouge) : exactement comme branche_noeud_oblong.py ;
    • SURFACE de l'oblong = L × H − (4 − π) × r²   (rectangle L × H moins les 4 coins enlevés par les arrondis) ;
    • d3 / d4 = diamètre EXTÉRIEUR de la branche (d'un bord du contour à l'autre) à ses 2 BOUTS :
        d3 au bout d'ENTRÉE (gauche), d4 à l'autre bout (droite) — flèches noires ;
    • LIGNE D'ANGLE (rouge) : part du SOMMET de l'oblong (haut de l'axe en travers, au-dessus du centre).
      L'ANGLE (45° au départ, touches j / k) est mesuré EN HAUT, entre l'axe en travers de l'oblong (la
      verticale du nœud) et la ligne rouge. La ligne descend vers l'entrée jusqu'au bord opposé de la branche ;
    • PÉRIGÉE (jaune) = la perpendiculaire à la branche au point de contact ; d5 (vert) = diamètre sur la périgée.
    Calcul (image redressée, s le long de la branche, t en travers vers le bas) :
        ligne rouge : t(s) = t_sommet + |s − s_centre| / tan(angle)
        contact : premier s, vers l'entrée, où t(s) atteint le bord bas lissé (interpolé → sub-pixel).
Tout ce que fait branche_noeud.py (étape 1, mêmes réglages), PLUS :
    • l'OBLONG (jaune) autour du nœud : forme « stade » = rectangle aux bouts arrondis dont
        - les côtés gauche / droit sont les 2 LIMITES parallèles du nœud (lignes rouges de l'étape 1),
        - les côtés haut / bas sont les tangentes au point le plus HAUT et le plus BAS du nœud,
        - le rayon des arrondis = ½ × le plus petit côté ;
    • les 2 DIAMÈTRES DE L'OBLONG (comme sur le schéma) : 2 segments perpendiculaires qui se croisent au
      CENTRE de l'oblong et vont d'un bord de l'oblong à l'autre :
        - d1 = GRAND diamètre (violet) = le plus long des 2 axes de l'oblong,
        - d2 = PETIT diamètre (bleu)   = le plus court, perpendiculaire à d1 ;
      l'un est le long de la branche (= longueur entre les 2 limites), l'autre en travers (= hauteur du nœud).
FENÊTRE en 4 parties :
    1 (haut gauche)  image caméra : contour (vert), oblong (jaune), 2 limites du nœud (rouge),
                     d1 (violet), d2 (bleu) et le POINT CENTRAL de l'oblong (rouge) où ils se croisent
    2 (haut droite)  masque noir et blanc (blanc = branche)
    3 (bas gauche)   graphique de la méthode d'Otsu : histogramme + seuils
    4 (bas droite)   informations de l'oblong et des diamètres (en mm si calibré)
Lancer (PC Linux, sans venv) :
    python3 profil_coupe_0p01mm.py              → caméra Basler n° 0
    python3 profil_coupe_0p01mm.py 1            → caméra n° 1
    python3 profil_coupe_0p01mm.py photo.png    → image enregistrée (sans caméra)
SESSION D'ENREGISTREMENT (un fichier EXCEL avec les PHOTOS + des CSV de secours) :
    • à chaque LANCEMENT du programme, une NOUVELLE session : dossier sessions/session_AAAAMMJJ_HHMMSS/ ;
    • chaque appui sur s = UNE LIGNE de plus dans le fichier Excel session_AAAAMMJJ_HHMMSS.xlsx :
        feuille « Mesures »        : les 3 PHOTOS (caméra, résultat, 4 fenêtres) en miniature dans la ligne
                                     + TOUTES les mesures (calibration, réglages, nœud, oblong d1–d5, périgée,
                                     coupe ellipse, zone 0,01 mm, face réelle, qualité)
                                     + liens cliquables vers les photos en pleine résolution (dossier images/) ;
        feuille « Profils_0p01mm » : tous les points tous les 0,01 mm (colonne n_mesure = n° de la ligne) ;
        feuille « Faces_coupe »    : largeur de la face coupée tous les 0,01 mm ;
    • les mêmes données sont aussi écrites dans mesures.csv, profils_0p01mm.csv, faces_coupe.csv (secours) ;
    • q = fin de la session. Relancer le programme = nouvelle session = nouveaux fichiers.
    • il faut openpyxl et Pillow :  pip3 install --break-system-packages openpyxl pillow
      (sans eux, le programme marche quand même et écrit seulement les CSV et les photos PNG).
    • si le fichier Excel est OUVERT pendant un s (Windows), il ne peut pas être réécrit : ferme-le, la ligne
      est gardée en mémoire et sera écrite au s suivant.
COUPE SIMULÉE À LA PÉRIGÉE (prédiction de la face coupée, AVANT de couper) :
    • plan de coupe passant par le CENTRE de la périgée, incliné de ANGLE_COUPE (30°) par rapport à une coupe
      droite (perpendiculaire à la branche) — touches u / i pour changer l'angle, o pour inverser le sens ;
    • une coupe en biais d'une tige ronde donne une ELLIPSE :
          petit diamètre  D_P = diamètre de la tige au milieu de la coupe          (inchangé)
          grand diamètre  D_G = D_P / cos(angle)                                   (allongé par le biais)
          surface         S   = π / 4 × D_G × D_P = π / 4 × D_P² / cos(angle)
      Le programme mesure D_G directement sur l'image (entre les 2 points où la ligne de coupe touche les bords),
      ce qui tient compte d'une tige conique ou courbée ; D_P vient du profil (tige supposée ronde).
    • si ECORCE_MM > 0 (épaisseur d'écorce, mesurée au pied à coulisse) : ellipse du CAMBIUM (anneau vert) aussi.
Touches :
    c  CALIBRER : poser un étalon (tige de diamètre connu, ex. pige Ø 10,00 mm) à la place de la branche,
       taper son diamètre dans le terminal → mesure sur 15 images → calibration.json enregistré.
       Refaire c avec un 2e étalon (ex. Ø 6,00 mm) = calibration plus juste (droite D_mm = a·D_px + b).
    r  effacer la calibration (retour en pixels)
    a  moyenne sur 15 images (valeur ± écart-type dans le terminal)
    s  enregistrer : UNE LIGNE (toutes les mesures) dans le CSV de la session en cours
    f  anti-vibration marche / arrêt (moyenne des images tant que la branche est immobile ; active au démarrage)
    j / k  angle de la ligne rouge − 1° / + 1° (départ 45°)
    u / i  angle de la COUPE simulée − 1° / + 1° (départ 30°)      o  inverser le sens de la coupe
    p  afficher / cacher les réglages utilisés (fenêtre 4)
    g  graphique : profil BRUT (moyenne de chaque pas) ↔ profil LISSÉ
    +/- exposition
    q  quitter
Si calibration.json existe à côté du script (touche c), les mesures sont en mm, sinon en pixels.
IMPORTANT : l'étalon doit être à la MÊME distance de la caméra que la branche (même support / mandrin).
"""
import os
os.environ.setdefault("QT_QPA_PLATFORMTHEME", "none")       # évite un plantage Qt/GNOME sur Ubuntu (avant import cv2)
import sys, json, math, time, csv, warnings
import numpy as np
import cv2
import io
import threading
try:                                                                  # Excel avec photos : openpyxl + Pillow
    import openpyxl
    from openpyxl.drawing.image import Image as ImageXL
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    OPENPYXL_OK = True
except ImportError:                                                   # pas installé → on écrit seulement les CSV
    OPENPYXL_OK = False

# ---------------------------------------------------------------------------------------------------------
# Constantes de DÉFINITION (identiques pour toutes les branches — ce ne sont pas des réglages)
# ---------------------------------------------------------------------------------------------------------
BORD_NOEUD_PCT = 30.0      # limites du nœud : base + 30 % × (pic − base)
COUPE_APP_PCT = 50.0       # appendices plus fins que 50 % du diamètre (vrille, pétiole) ignorés pour trouver la tige
MARGE_BOUTS = 0.8          # bouts de la branche ignorés : 0,8 × diamètre à chaque bout (coupes)
N_MOYENNE = 15             # images moyennées avec la touche « a »
ANGLE_DEPART = 45.0        # angle (°) en haut, entre l'axe en travers de l'oblong et la ligne rouge (touches j / k)
ENTREE = "droite"          # côté du POINT DE COUPE : "gauche" ou "droite" — V2 (Tesnim 23/12) : à DROITE du nœud (V1 : gauche)
APP_HAUT = 0.40            # APPENDICE (bourgeon, départ de rameau, moignon) : tout ce qui dépasse le bord de la tige
                           # de plus de 0,40 × diamètre d'UN côté. Il est coupé à sa racine (le nœud, lui, dépasse moins).
APP_PENTE = 0.30           # racine de l'appendice = là où le bord redevient presque parallèle à la tige (pente < 0,30 ≈ 17°)
N_STAB = 30                # STABILISATION : moyenne des images tant que la branche ne bouge pas (jusqu'à 30 images)
SEUIL_MVT = 12.0           # un pixel (image réduite 8×) a « bougé » si son gris change de plus de 12 niveaux…
PART_MVT = 0.002           # … et la branche a bougé si plus de 0,2 % des pixels ont bougé → la moyenne repart de zéro
ANGLE_COUPE = 30.0         # COUPE SIMULÉE : inclinaison (°) du plan de coupe par rapport à une coupe DROITE (touches u / i)
SENS_COUPE = -1            # +1 / −1 : de quel côté la coupe penche (touche o) — inversé (Tesnim 23/12, avant +1)
ECORCE_MM = 0.0            # épaisseur de l'écorce (mm, au pied à coulisse) ; 0 = on ne calcule pas l'ellipse du cambium
IHM_CSHARP = True          # True : envoie images + mesures à l'interface graphique C# (VitisIHM) par TCP local
IHM_PORT = 5055            # port TCP (le même que dans VitisIHM → Parametres)
FENETRE_OPENCV = True      # False (ou option --sans-fenetre) : pas de fenêtre OpenCV, tout s'affiche dans le C#
IHM_LANCER_AUTO = True     # True : la caméra lance AUSSI l'IHM C# (écran tactile) : un seul programme à démarrer
IHM_DOSSIER = "../VitisIHM"   # dossier du projet C# (VitisIHM.csproj), relatif à ce script
IHM_PLEIN_ECRAN = True     # True : IHM en plein écran sur l'écran tactile (option --fenetre : IHM en fenêtre normale)
IHM_ECRAN = None           # None = écran choisi tout seul ; 0, 1… = numéro d'écran imposé (option --ecran 1)
ANTI_VIBRATION_TOUJOURS = True   # True : anti-vibration TOUJOURS active (la touche f ne l'arrête plus)
OP_MARGE = 1.2             # page OPÉRATEUR : marge autour de la zone de coupe, en diamètres de tige
OP_LARGEUR_MAX = 1000      # page OPÉRATEUR : image recadrée réduite à 1000 px de large au plus (envoi rapide)

# CATÉGORIE DE L'OBLONG : selon sa FORME = allongement d1 / d2 (grand diamètre / petit diamètre).
#   Sans unité → marche avec ou sans calibration. Seuils de départ : À AJUSTER après un lot de test.
#   (borne haute exclue, nom affiché)
CATEGORIES = [
    (1.20, "Rond"),            # 1 : d1/d2 < 1,20         → nœud presque rond
    (1.45, "Peu allongé"),     # 2 : 1,20 ≤ d1/d2 < 1,45
    (1.75, "Allongé"),         # 3 : 1,45 ≤ d1/d2 < 1,75
    (2.10, "Très allongé"),    # 4 : 1,75 ≤ d1/d2 < 2,10
    (float("inf"), "Hors norme"),  # 5 : d1/d2 ≥ 2,10    → à vérifier à la main
]

# CAMÉRA 2 (après la coupe) : diamètre RÉEL au bout coupé → catégorie de diamètre, comparée à la caméra 1.
#   Les tranches de diamètre (catégories) sont dans classification.py (CATEGORIES_DIAMETRE).
CAM2 = None                # None = pas de caméra 2 par défaut ; option --cam2 1 (n° Basler), --cam2 40123456 (n° de
                           # série, conseillé) ou --cam2 image.png (essai sur une photo)
CAM2_RAYONS = 720          # bord sub-pixel de la face : 720 rayons depuis le centre (1 tous les 0,5°)
CAM2_OBJET = "bois"        # segmentation de la FACE COUPÉE (Tesnim 22/12 : "bois" = nouvelle méthode, par défaut) :
                           #   "bois"   = COULEUR du bois coupé (crème / jaune clair, comparé à la scène) + forme
                           #              d'ellipse + netteté du contour → marche sous différents éclairages, sans
                           #              prendre la table, l'ombre, le reflet ni l'écorce ;
                           # anciennes méthodes (Otsu classique) :
                           #   "auto"   = écart au FOND (fond lu sur les bords de l'image) : face claire OU sombre ;
                           #   "sombre" = 255 − gris (comme la caméra 1 : face plus sombre que le fond) ;
                           #   "clair"  = gris (face plus claire que le fond, ex. fond noir + éclairage de face)
CAM2_JAUNE_MAX = 25.0      # "bois" : jaune au-delà de 25 (Lab b*) = pas plus de bois (pull, carton jaune)
CAM2_ECART_ELLIPSE = 0.08  # "bois" : rayon à plus de 8 % de l'ellipse ajustée = reflet / ombre / écorce → remplacé
                           #   par l'ellipse (0 = jamais remplacé ; 0,15 = plus tolérant aux faces pas rondes)
CALIB_CAM2 = "calibration_cam2.json"   # calibration px → mm de la CAMÉRA 2 (touche v) : pas la même que la caméra 1

# ENREGISTREMENT AUTOMATIQUE : 1 ligne par BRANCHE, 1 fichier CSV par SESSION (= par lancement du programme)
DOSSIER_CSV = "csv"        # dossier des CSV (à côté de ce script) : csv/session_AAAA-MM-JJ_HH-MM-SS.csv
DOSSIER_IMAGE = "image"    # dossier des images : image/session_…_branche_001.jpg
N_VIDE_NOUVELLE = 5        # images SANS branche d'affilée → la branche suivante est une NOUVELLE branche
DOSSIER_SESSIONS = "sessions"   # sous-dossier (à côté du script) où chaque lancement crée sa session
VIRGULE_DECIMALE = True    # True : 12,345 (Excel en FRANÇAIS) ; False : 12.345 (Excel en anglais / Python)
ENREGISTRER_IMAGES = True  # True : photos dans le fichier Excel (miniatures) + PNG pleine résolution (dossier images/)
ENREGISTRER_POINTS = True  # True : points tous les 0,01 mm et largeur de la face (feuilles Excel + 2 CSV)
EXCEL = True               # True : fichier Excel .xlsx de la session (avec les photos) ; False : seulement les CSV
MINIATURE_H = 160          # hauteur des photos dans Excel (pixels) : plus grand = plus lisible mais fichier plus lourd
PAS_MM = 0.01              # PAS du profil (mm) : un diamètre tous les 0,01 mm, DANS LA ZONE DE LA COUPE seulement
PAS_SANS_CALIB = 0.5       # sans calibration : un diamètre tous les 0,5 px
PAS_ECHANT = 0.1           # le long de chaque ligne perpendiculaire, l'image est lue tous les 0,1 px (interpolation bicubique)
FEN_BORD = 0.08            # le bord est cherché à ± 0,08 × diamètre du bord lissé attendu
MARGE_ZONE = 0.05          # on mesure aussi 0,05 × diamètre de part et d'autre du rectangle (bords de la face coupée)
LISSE_PROFIL = False       # False : graphique des valeurs BRUTES ; True : moyenne glissante sur 1 pixel (touche g)
REGLAGE = {"angle": ANGLE_DEPART, "coupe": ANGLE_COUPE, "sens": SENS_COUPE, "lisse": LISSE_PROFIL,   # valeurs actuelles (changées par les touches)
           "lisse2": True,                  # caméra 2 : bord de la face TOUJOURS lissé (Tesnim 23/12 ; avant : touche %)
           "expo1_ms": None, "expo2_ms": None}   # expositions affichées dans l'IHM (MAINTENANCE), mises à jour par + - < >
LISSE2_RAYONS = 9          # lissage caméra 2 : moyenne glissante sur 9 rayons voisins (9 × 0,5° = 4,5°) — touche %
SAUVER_BRUTE_CAM1 = False  # True = en plus, image caméra 1 SANS dessin dans image_brute/ (pour régler la détection, 23/12)
MONTRER_D3_D4 = False      # d3 / d4 (diamètres aux 2 bouts) : plus dessinés ni affichés (Tesnim 23/12), toujours au CSV
BOUT_POS = 0.30            # d3 / d4 mesurés à 0,30 × diamètre du bout (on évite la face de coupe)…
BOUT_LARG = 0.20           # … sur une petite bande de 0,20 × diamètre (médiane des colonnes de la bande)

# ---------------------------------------------------------------------------------------------------------
# Réglages de SEGMENTATION : ceux de segmentation_branche.py qui donnent un bon résultat sur la vraie branche
# ---------------------------------------------------------------------------------------------------------
EXPO_US = 7000.0           # exposition (µs) — modifiable avec + / -
FLOU = 10                  # flou 2×10+1 = 21×21 (pour le MASQUE seulement)
MORPHO = 3                 # curseur « Morpho » = 3 → noyau 2×3+1 = 7×7
AIRE_MIN = 5000            # curseur « Aire min x100 » = 50 → 5000 px²
CAM1_ECART = "couleur"     # caméra 1 (Tesnim 23/12) : "couleur" = écart de COULEUR au fond (toutes couleurs de branche)
                           #   ; "gris" = ancienne méthode (branche plus sombre que le fond seulement)
CAM1_BANDE_FOND = 0.08     # "couleur" : 8 % de la hauteur en haut et en bas = échantillon du fond
CAM1_POIDS_TEINTE = 2.0    # "couleur" : poids de la teinte (a, b) par rapport à la clarté (L)
CAM1_GAIN_ECART = 2.0      # "couleur" : échelle de l'écart (pour rester entre 0 et 255)
NOM_METHODE = "Otsu classique (ecart de couleur au fond)" if CAM1_ECART == "couleur" else "Otsu classique (gris)"   # la seule méthode de segmentation de ce fichier (n° 4)
CONTRASTE_MIN = 15         # bord accepté si fond et branche diffèrent d'au moins 15 (1 = laisse passer des bords faux : bourgeon, vrille)


# =========================================================================================================
# 1. CALIBRATION (lit et écrit calibration.json ; touche c)
# =========================================================================================================
class Calibration:
    """D_mm = a·D_px + b pour les diamètres ; L_mm = a·L_px pour les longueurs. Sans fichier : pixels."""
    def __init__(self, chemin):
        self.ok, self.a, self.b, self.K, self.dist, self._maps = False, 1.0, 0.0, None, None, None
        if os.path.exists(chemin):
            d = json.load(open(chemin, encoding="utf-8"))
            if "mm_par_px" in d:
                self.ok, self.a, self.b = True, float(d["mm_par_px"]), float(d.get("decalage_diametre_mm", 0.0))
            if d.get("camera_matrix") is not None:
                self.K, self.dist = np.array(d["camera_matrix"], float), np.array(d["dist_coeffs"], float)

    def enregistrer(self, chemin, refs):
        """
        refs = liste de (diamètre mesuré en px, diamètre vrai en mm) des étalons.
        1 étalon  → D_mm = a·D_px           (a = mm par pixel)
        ≥ 2       → D_mm = a·D_px + b       (droite des moindres carrés : b corrige le petit biais du bord)
        Écrit calibration.json (même format que calibration_mm.py) et l'utilise tout de suite.
        """
        Dp = np.array([r[0] for r in refs]); Dm = np.array([r[1] for r in refs])
        if len(refs) >= 2 and np.ptp(Dm) > 0:
            a, b = np.polyfit(Dp, Dm, 1)                              # droite qui passe au plus près des étalons
        else:
            a, b = float(np.mean(Dm / Dp)), 0.0                       # simple règle de trois
        d = json.load(open(chemin, encoding="utf-8")) if os.path.exists(chemin) else {}
        d.update(mm_par_px=float(a), decalage_diametre_mm=float(b), date=time.strftime("%Y-%m-%d %H:%M"),
                 etalons=[{"px": float(p_), "mm": float(m_)} for p_, m_ in refs])
        json.dump(d, open(chemin, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        self.ok, self.a, self.b = True, float(a), float(b)
        return a, b

    def diam(self, px):
        return f"{self.a * px + self.b:.3f} mm" if self.ok else f"{px:.2f} px"

    def long(self, px):
        return f"{self.a * px:.3f} mm" if self.ok else f"{px:.2f} px"

    def vd(self, px):
        return self.a * px + self.b if self.ok else px

    def vl(self, px):
        return self.a * px if self.ok else px

    def axe(self, d):
        """Diamètre de l'oblong en mm : « diam » (bord à bord de la branche) → a·px + b ; « long » → a·px."""
        return self.vd(d["px"]) if d["type"] == "diam" else self.vl(d["px"])

    def corriger(self, img):
        """Corrige la distorsion de l'objectif si une calibration damier existe."""
        if self.K is None:
            return img
        h, w = img.shape[:2]
        if self._maps is None or self._maps[2] != (w, h):
            m1, m2 = cv2.initUndistortRectifyMap(self.K, self.dist, None, self.K, (w, h), cv2.CV_16SC2)
            self._maps = (m1, m2, (w, h))
        return cv2.remap(img, self._maps[0], self._maps[1], cv2.INTER_LINEAR)


# =========================================================================================================
# 2. SOURCES D'IMAGES : caméra Basler (réglages manuels + exposition automatique maison) ou fichier
# =========================================================================================================
class SourceBasler:
    def __init__(self, index):
        from pypylon import pylon
        self.pylon = pylon
        infos = pylon.TlFactory.GetInstance().EnumerateDevices()
        if isinstance(index, str):                                    # N° DE SÉRIE → position dans la liste
            k = [i for i, d in enumerate(infos) if d.GetSerialNumber() == index]
            if not k:
                raise SystemExit(f"Caméra S/N {index} absente ({len(infos)} trouvée(s) : "
                                 f"{', '.join(d.GetSerialNumber() for d in infos) or 'aucune'}).")
            index = k[0]
        if index >= len(infos):
            raise SystemExit(f"Caméra n° {index} absente ({len(infos)} trouvée(s)). Câble ? pylon Viewer fermé ?")
        self.cam = pylon.InstantCamera(pylon.TlFactory.GetInstance().CreateDevice(infos[index]))
        self.cam.Open()
        di = self.cam.GetDeviceInfo()
        print("Caméra :", di.GetModelName(), "S/N", di.GetSerialNumber())
        for nom, val in [("ExposureAuto", "Off"), ("GainAuto", "Off"), ("Gain", 0.0), ("ExposureTime", EXPO_US),
                         ("AcquisitionFrameRateEnable", True), ("AcquisitionFrameRate", 20.0)]:
            self._regler(nom, val)                                    # tout en manuel : mesures répétables
        self._regler("BalanceWhiteAuto", "Once")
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

    def exposition(self, facteur):
        self.expo = float(np.clip(self.expo * facteur, 50, 200000))   # comme dans segmentation_branche.py
        self._regler("ExposureTime", self.expo)

    def fermer(self):
        try:
            self.cam.StopGrabbing(); self.cam.Close()
        except Exception:
            pass


class Stabilisateur:
    """
    Supprime la « vibration » des mesures quand la branche est IMMOBILE.
    Cause : chaque image de la caméra a un bruit différent (et l'éclairage scintille un peu) → les bords, le seuil
    d'Otsu, les limites du nœud bougent de quelques dixièmes de pixel d'une image à l'autre.
    Solution : tant que rien ne bouge, on fait la MOYENNE des images (jusqu'à N_STAB). Le bruit est divisé par
    √N (÷ 5,5 pour 30 images) et TOUTES les mesures et tous les dessins viennent de cette image moyenne : ils
    restent cohérents entre eux. Après N_STAB images, l'image moyenne est FIGÉE : l'affichage ne bouge plus du tout.
    Dès que la branche bouge, la moyenne repart de la nouvelle image (pas de traînée).
    Détection du mouvement : image réduite 8× en gris, corrigée du scintillement global de la lumière, comparée
    à la moyenne ; mouvement si plus de PART_MVT des pixels changent de plus de SEUIL_MVT niveaux.
    """
    def __init__(self, n_max=N_STAB):
        self.n_max, self.acc, self.petit, self.n = n_max, None, None, 0

    def ajouter(self, img):
        p = cv2.cvtColor(cv2.resize(img, None, fx=0.125, fy=0.125, interpolation=cv2.INTER_AREA),
                         cv2.COLOR_BGR2GRAY).astype(np.float32)       # petite image grise : rapide et peu bruitée
        bouge = True
        if self.acc is not None and self.acc.shape == img.shape:
            gain = float(self.petit.mean()) / max(float(p.mean()), 1e-3)   # scintillement : luminosité globale ramenée
            bouge = float((np.abs(p * gain - self.petit) > SEUIL_MVT).mean()) > PART_MVT
        if bouge:                                                     # ça bouge → on repart de cette image
            self.acc, self.petit, self.n = img.astype(np.float32), p, 1
        elif self.n < self.n_max:                                     # immobile → moyenne cumulée des images
            self.n += 1
            a = 1.0 / self.n
            cv2.accumulateWeighted(img, self.acc, a)                  # acc = (1 − a) × acc + a × img
            self.petit = (1 - a) * self.petit + a * p
        # sinon : N_STAB images déjà moyennées → l'image est FIGÉE (plus aucune vibration) jusqu'au prochain mouvement
        return cv2.convertScaleAbs(self.acc)                          # arrondi + retour en 8 bits (rapide)


def ouvrir_source(arg):
    """« 0 », « 1 » → caméra n° ; 6 chiffres ou plus → n° de SÉRIE Basler ; sinon → chemin d'une image."""
    arg = str(arg)
    if arg.isdigit():
        return SourceBasler(arg if len(arg) >= 6 else int(arg))
    return SourceImage(arg)


class SourceImage:
    def __init__(self, chemin):
        self.img = cv2.imread(chemin, cv2.IMREAD_COLOR)
        if self.img is None:
            raise SystemExit("Image illisible : " + chemin)
        self.expo = None

    def lire(self):
        return self.img.copy()

    def exposition(self, facteur):
        pass

    def fermer(self):
        pass


# =========================================================================================================
# 3. SEGMENTATION (réglages fixes de segmentation_branche.py) — le masque sert de GUIDE, la mesure fine est en partie 6
# =========================================================================================================
def plus_grande_composante(m):
    """Garde la plus grosse tache blanche (sert aussi pour la tige, partie 6)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1:
        return m, 0
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    return np.where(lab == k, 255, 0).astype(np.uint8), int(st[k, cv2.CC_STAT_AREA])


def ecart_gris(img_bgr):
    """
    Carte « branche » pour la caméra 1 : 0 = fond, grand = branche.
      CAM1_ECART = "couleur" (Tesnim 23/12, défaut) : DIFFÉRENCE DE COULEUR avec le fond (Lab : clarté + teinte).
          La couleur du fond = médiane des bandes du HAUT et du BAS de l'image (la branche traverse de gauche à droite).
          Marche quelle que soit la couleur de la branche : grise, brune, claire, verdâtre… (pas seulement « sombre »).
      CAM1_ECART = "gris" : ancienne méthode, e = 255 − gris (seulement les branches plus sombres que le fond).
    """
    if CAM1_ECART != "couleur":
        return 255.0 - cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32), 0.0
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)     # L = clarté, a = vert/rouge, b = bleu/jaune
    h = img_bgr.shape[0]
    bande = max(4, int(h * CAM1_BANDE_FOND))                            # bandes du haut et du bas = fond
    fond = np.median(np.concatenate([lab[:bande:4, ::4].reshape(-1, 3), lab[-bande::4, ::4].reshape(-1, 3)]), axis=0)
    d = lab - fond
    d[..., 1:] *= CAM1_POIDS_TEINTE                                     # la teinte compte plus (branche claire sur fond blanc)
    e = np.sqrt((d * d).sum(axis=2))                                    # distance de couleur au fond
    return np.clip(e * CAM1_GAIN_ECART, 0, 255), 0.0


def segmenter(e, bruit_fond, P=None):
    """
    OTSU CLASSIQUE : flou 21×21 → seuil d'Otsu (UN seul seuil) → nettoyage 7×7 → plus grosse forme remplie.
    e = 255 − gris (branche sombre → valeur grande). Renvoie (masque rempli, contour) ou (None, None).
    """
    k = FLOU * 2 + 1
    ef = cv2.GaussianBlur(e, (k, k), 0)                               # lisse le bruit et la texture de l'écorce
    e8 = np.clip(ef, 0, 255).astype(np.uint8)
    haut, _ = cv2.threshold(e8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)   # Otsu : seuil trouvé tout seul
    if P is not None:                                                 # mémorisé pour la fenêtre 3 (histogramme)
        P["seuil_haut"], P["seuil_bas"] = float(haut), float(haut)
        P["histo"] = np.bincount(e8[::2, ::2].ravel(), minlength=256)  # histogramme (1 pixel sur 4 suffit)
    m = (ef > haut).astype(np.uint8) * 255                            # au-dessus du seuil = branche
    t = MORPHO * 2 + 1
    noyau = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (t, t))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, noyau)                    # supprime les poussières
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, noyau)                   # bouche les petits trous
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cs = [c for c in cs if cv2.contourArea(c) >= AIRE_MIN]
    if not cs:
        return None, None
    c = max(cs, key=cv2.contourArea)                                  # la plus grosse forme = la branche
    plein = np.zeros_like(m)
    cv2.drawContours(plein, [c], -1, 255, cv2.FILLED)                 # branche remplie, sans trous
    return plein, c


# =========================================================================================================
# 5. REDRESSEMENT : la branche devient horizontale (pleine résolution, interpolation bicubique)
# =========================================================================================================
def redresser(g, masque):
    ys, xs = np.nonzero(masque)
    if len(xs) < 100:
        return None
    sel = np.random.default_rng(0).choice(len(xs), min(len(xs), 60000), replace=False)
    pts = np.column_stack([xs[sel], ys[sel]]).astype(float)
    c = pts.mean(axis=0)
    vals, vecs = np.linalg.eigh(np.cov((pts - c).T))                  # ACP : direction principale = axe de la branche
    u = vecs[:, np.argmax(vals)]
    if u[0] < 0:
        u = -u                                                       # s croît de la gauche vers la droite
    v = np.array([-u[1], u[0]])
    P_all = np.column_stack([xs, ys]).astype(float) - c
    s, t = P_all @ u, P_all @ v
    marge = max(30, int(0.25 * (t.max() - t.min())) + 10)            # assez de fond autour pour mesurer les niveaux
    s0, s1, t0, t1 = s.min() - marge, s.max() + marge, t.min() - marge, t.max() + marge
    W, H = int(math.ceil(s1 - s0)) + 1, int(math.ceil(t1 - t0)) + 1
    M = np.array([[u[0], u[1], -(u @ c) - s0], [v[0], v[1], -(v @ c) - t0]])
    return {"g": cv2.warpAffine(g.astype(np.float32), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE),
            "m": cv2.warpAffine(masque, M, (W, H), flags=cv2.INTER_NEAREST, borderValue=0),
            "Minv": cv2.invertAffineTransform(M), "angle": math.degrees(math.atan2(u[1], u[0]))}


def vers_image(R, pts):
    p = np.asarray(pts, float).reshape(-1, 2)
    return np.hstack([p, np.ones((len(p), 1))]) @ R["Minv"].T


# =========================================================================================================
# 6. BORDS SUB-PIXEL ET PROFIL DE DIAMÈTRE
# =========================================================================================================
def tige(mask_r):
    """Tige sans vrille ni pétiole : ouverture avec un disque de COUPE_APP_PCT % du diamètre (calcul en réduit)."""
    larg = (mask_r > 0).sum(axis=0)
    D0 = float(np.median(larg[larg > 0]))
    k = max(3.0, D0 * COUPE_APP_PCT / 100)
    f = min(1.0, 31.0 / k)
    p = cv2.resize(mask_r, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else mask_r
    _, p = cv2.threshold(p, 127, 255, cv2.THRESH_BINARY)
    kk = max(3, int(k * f) | 1)
    t = cv2.morphologyEx(p, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kk, kk)))
    if f < 1:
        t = cv2.resize(t, (mask_r.shape[1], mask_r.shape[0]), interpolation=cv2.INTER_LINEAR)
        _, t = cv2.threshold(t, 127, 255, cv2.THRESH_BINARY)
        t = cv2.bitwise_and(t, mask_r)
    return plus_grande_composante(t)[0], D0


def guide_tige(t):
    """
    GUIDE = bord haut et bord bas APPROXIMATIFS de la tige, colonne par colonne (pixels entiers).
    1) Axe provisoire c0 : parabole robuste par les milieux des colonnes « propres » (une seule bande blanche,
       de largeur proche de la largeur médiane) → il passe DANS la tige même sous un nœud ou un appendice.
    2) Dans chaque colonne, on garde la bande blanche qui CONTIENT l'axe : si un appendice penché passe sous la
       tige avec du fond entre les deux, il n'est pas pris (on s'arrête au vrai bord de la tige).
    """
    col = t > 0
    H = col.shape[0]
    pres = np.nonzero(col.any(axis=0))[0]
    sub = col[:, pres]
    n = sub.sum(axis=0)
    prem, dern = sub.argmax(axis=0), H - 1 - sub[::-1].argmax(axis=0)
    x, mil = pres.astype(float), 0.5 * (prem + dern)
    med = float(np.median(n))
    propre = (n == dern - prem + 1) & (np.abs(n - med) < 0.2 * med)
    c0 = mil.copy()
    if propre.sum() >= 20:
        sel = propre.copy()
        for _ in range(3):                                            # parabole robuste (points aberrants rejetés)
            pp = np.polyfit(x[sel], mil[sel], 2); c0 = np.polyval(pp, x)
            res = mil - c0
            sel = propre & (np.abs(res) < max(3 * 1.4826 * np.median(np.abs(res[sel])), 1.0))
            if sel.sum() < 10:
                break
    r0 = np.clip(np.round(c0).astype(int), 0, H - 1)
    lignes = np.arange(H)[:, None]
    yt = np.where(~sub & (lignes <= r0), lignes, -1).max(axis=0) + 1  # dernier pixel noir AU-DESSUS de l'axe, + 1
    yb = np.where(~sub & (lignes >= r0), lignes, H).min(axis=0) - 1   # premier pixel noir EN DESSOUS de l'axe, − 1
    dans = sub[r0, np.arange(len(pres))]                              # l'axe est-il bien dans du blanc ?
    yt, yb = np.where(dans, yt, prem), np.where(dans, yb, dern)
    return pres, yt.astype(float), yb.astype(float), c0, med


def mediane_glissante(v, demi):
    """Médiane sur une fenêtre de ± demi points (bords prolongés) : la « ligne de base » d'un profil."""
    p = np.pad(v, demi, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(p, 2 * demi + 1), axis=1)


def couper_appendices(pres, yt, yb, c0, D0):
    """
    Coupe « intelligente » des APPENDICES ÉPAIS (bourgeon, moignon de rameau…) que l'ouverture n'enlève pas.
    Idée : un nœud est un renflement DOUX de la tige ; un appendice est une excroissance d'UN côté, haute
    (> APP_HAUT × diamètre) avec des parois raides. Pour chaque côté (haut, bas) :
      1) rayon r(s) = distance axe → bord ; ligne de base = médiane glissante sur 4 diamètres ;
      2) graines = colonnes où r dépasse la base de plus de APP_HAUT × D0 ;
      3) depuis chaque graine, on descend la paroi vers la gauche et vers la droite jusqu'à la RACINE :
         l'endroit où le bord redevient presque parallèle à la tige (pente < APP_PENTE) ;
      4) entre les 2 racines, le bord est remplacé par une DROITE (un « pont ») : c'est le bord de la tige
         tel qu'il serait sans l'appendice. Le renflement du nœud, de part et d'autre, est conservé.
    Renvoie les guides corrigés, les masques des colonnes « pont » et la liste des appendices trouvés.
    """
    n = len(pres)
    h = max(3, int(0.04 * D0))                                        # pas pour mesurer la pente
    marge = max(2, int(0.03 * D0))                                    # on recule un peu au-delà de la racine
    out, ponts, liste = {}, {}, []
    for nom, r in (("haut", c0 - yt), ("bas", yb - c0)):
        r = r.astype(float).copy()
        rs = lissage_gauss(r, max(1.0, 0.02 * D0))                    # léger lissage (écorce irrégulière)
        exc = rs - mediane_glissante(rs, int(2 * D0))                 # dépassement par rapport à la ligne de base
        graine = exc > APP_HAUT * D0
        pont = np.zeros(n, bool)
        i = 0
        while i < n:
            if not graine[i]:
                i += 1; continue
            i2 = i
            while i2 + 1 < n and graine[i2 + 1]:
                i2 += 1
            racines = []
            for depart, pas in ((i, -1), (i2, +1)):                   # descente de la paroi des 2 côtés
                j = depart
                while 0 < j < n - 1:
                    k = int(np.clip(j + pas * h, 0, n - 1))
                    pente = (rs[j] - rs[k]) / max(abs(k - j), 1)      # > 0 tant que le bord descend vers la tige
                    if exc[j] <= 0.04 * D0 or (pente < APP_PENTE and exc[j] < 0.75 * APP_HAUT * D0):
                        break
                    j += pas
                racines.append(int(np.clip(j + pas * marge, 0, n - 1)))
            j1, j2 = racines
            if j2 - j1 >= 2:
                r[j1:j2 + 1] = np.interp(np.arange(j1, j2 + 1), [j1, j2], [r[j1], r[j2]])   # le PONT (droite)
                pont[j1:j2 + 1] = True
                liste.append({"cote": nom, "s1": float(pres[j1]), "s2": float(pres[j2]),
                              "hauteur": float(exc[i:i2 + 1].max())})
            i = i2 + 1
        out[nom], ponts[nom] = r, pont
    return c0 - out["haut"], c0 + out["bas"], ponts["haut"], ponts["bas"], liste


def bords_subpixel(R, pres, yt, yb, contraste_min):
    """
    Pour chaque colonne : niveau local = moitié entre le gris du FOND et celui de la BRANCHE (médianes),
    bord = endroit où le gris traverse ce niveau, interpolé entre 2 pixels (≈ 0,05 px). Toutes les colonnes d'un coup.
    """
    g, H = R["g"], R["g"].shape[0]
    yt, yb = np.round(yt).astype(int), np.round(yb).astype(int)      # guides (voir guide_tige / couper_appendices)
    D0 = float(np.median(yb - yt + 1))
    w = int(max(3, round(0.06 * D0)))                                  # demi-fenêtre de recherche autour du guide
    e1, e2 = int(max(3, 0.05 * D0)), int(max(8, 0.15 * D0))            # bande de mesure des niveaux (hors du flou)
    lire = lambda rows: g[np.clip(rows, 0, H - 1), pres[:, None]]
    bande, fen = np.arange(e1, e2)[None, :], np.arange(-w, w + 1)[None, :]
    out = {}
    for nom, y_ref, sens in (("haut", yt, -1), ("bas", yb, +1)):
        I_f = np.median(lire(y_ref[:, None] + sens * bande), axis=1)   # fond (extérieur)
        I_b = np.median(lire(y_ref[:, None] - sens * bande), axis=1)   # branche (intérieur)
        niv = 0.5 * (I_f + I_b)
        y0 = np.round(y_ref + 0.5 * sens).astype(int)
        d = lire(y0[:, None] + fen) - niv[:, None]
        chg = (np.sign(d[:, :-1]) * np.sign(d[:, 1:]) <= 0) & (d[:, :-1] != d[:, 1:])
        cout = np.where(chg, np.abs(np.arange(2 * w)[None, :] + 0.5 - w), np.inf)   # traversée la plus proche du guide
        kb = np.argmin(cout, axis=1); ii = np.arange(len(kb))
        g0, g1 = d[ii, kb], d[ii, kb + 1]
        pos = y0 - w + kb + np.where(g0 != g1, g0 / np.where(g0 != g1, g0 - g1, 1), 0.0)
        ok = np.isfinite(cout[ii, kb]) & (np.abs(I_f - I_b) >= contraste_min) & (y_ref - e2 >= 0) & (y_ref + e2 < H)
        out[nom] = np.where(ok, pos, np.nan)
    return pres.astype(float), out["haut"], out["bas"]


def lissage_gauss(v, sigma):
    """Moyenne pondérée gaussienne qui ignore les trous (NaN)."""
    ok = np.isfinite(v)
    out = v.copy()
    if sigma >= 0.5 and ok.sum() >= 3:
        r = int(3 * sigma)
        ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
        num = np.convolve(np.where(ok, v, 0.0), ker, mode="same")
        den = np.convolve(ok.astype(float), ker, mode="same")
        out = np.where(den > 1e-6, num / np.maximum(den, 1e-9), np.nan)
    i, okk = np.arange(len(v)), np.isfinite(out)
    if okk.sum() >= 2 and not okk.all():
        out[~okk] = np.interp(i[~okk], i[okk], out[okk])
    return out


def hampel(v, fen, k=3.0, mini=1.0):
    """Rejette (NaN) les points trop loin de la médiane de leurs voisins : bord pris sur une vrille, poussière…"""
    h = fen // 2
    if len(v) < 2 * h + 1:
        return v.copy()
    W = np.lib.stride_tricks.sliding_window_view(np.concatenate([np.full(h, np.nan), v, np.full(h, np.nan)]), 2 * h + 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(W, axis=1)
        mad = 1.4826 * np.nanmedian(np.abs(W - med[:, None]), axis=1)
    return np.where(np.abs(v - med) > np.maximum(k * np.nan_to_num(mad), mini), np.nan, v)


def profil(R, P):
    """Bords sub-pixel → rayons haut/bas autour d'une ligne centrale robuste → diamètre (symétrie si un côté est caché)."""
    t, _ = tige(R["m"])                                               # vrilles et pétioles fins enlevés
    pres, yt, yb, c0, D0 = guide_tige(t)                              # bande blanche qui contient l'axe
    if len(pres) < 30:
        return None
    yt, yb, pont_h, pont_b, appendices = couper_appendices(pres, yt, yb, c0, D0)   # appendices épais coupés à la racine
    s, haut, bas = bords_subpixel(R, pres, yt, yb, P["contraste_min"])
    idx = np.arange(len(s))
    for v, pont in ((haut, pont_h), (bas, pont_b)):                   # sur un pont il n'y a pas de vrai bord à mesurer :
        if pont.any():                                                # droite entre les bords sub-pixel des 2 racines
            ok = np.isfinite(v) & ~pont
            v[pont] = np.interp(idx[pont], idx[ok], v[ok]) if ok.sum() >= 2 else np.nan
    P["appendices"] = len(appendices)
    ok2 = np.isfinite(haut) & np.isfinite(bas)
    if ok2.sum() < max(30, 0.25 * len(s)):                            # image bougée/floue : trop peu de bords nets
        return None
    centre = 0.5 * (haut + bas)
    sel = ok2 & ~pont_h & ~pont_b                                     # l'axe est ajusté sans les colonnes « pont »
    cl = np.where(ok2, centre, np.nanmean(centre))
    for _ in range(3):                                                # ligne centrale = parabole robuste
        if sel.sum() < 10:
            break
        pp = np.polyfit(s[sel], centre[sel], 2); cl = np.polyval(pp, s)
        res = centre - cl
        sel = ok2 & (np.abs(res) < max(3 * 1.4826 * np.median(np.abs(res[sel])), 0.5))
    fen = max(5, int(0.15 * D0))
    rh, rb = hampel(cl - haut, fen), hampel(bas - cl, fen)           # rayons haut et bas, nettoyés
    m_ = max(2, int(0.04 * D0))                                       # les points collés à un bord rejeté (racine d'une
    for r_ in (rh, rb):                                               # vrille, d'un bourgeon) sont douteux : rejetés aussi
        mauvais = np.convolve((~np.isfinite(r_)).astype(float), np.ones(2 * m_ + 1), mode="same") > 0
        r_[mauvais] = np.nan
    # Sous un appendice, le pont (droite entre les racines) peut « raboter » le renflement du nœud : si l'autre
    # côté de la tige (non caché) est plus bombé, on prend son rayon (symétrie de la tige autour de son axe).
    rb = np.where(pont_b & ~pont_h & np.isfinite(rh), np.fmax(rb, rh), rb)
    rh = np.where(pont_h & ~pont_b & np.isfinite(rb), np.fmax(rh, rb), rh)
    okh, okb = np.isfinite(rh), np.isfinite(rb)
    D = np.where(okh & okb, rh + rb, np.where(okh, 2 * rh, np.where(okb, 2 * rb, np.nan)))  # 1 côté caché → symétrie
    # --- lissage choisi AUTOMATIQUEMENT selon le bruit des bords
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        bruit = 1.4826 * np.nanmedian(np.abs(np.diff(D))) / math.sqrt(2)     # bruit colonne à colonne (px)
    bruit = float(bruit) if np.isfinite(bruit) else 0.5
    sig = float(np.clip(0.03 * D0 * max(1.0, bruit / 0.3), 0.02 * D0, 0.08 * D0))
    P["lissage_px"], P["bruit_bord_px"] = sig, bruit
    rh_f, rb_f = np.where(okh, rh, rb), np.where(okb, rb, rh)
    return {"s": s, "haut": haut, "bas": bas, "D": D, "D_lisse": lissage_gauss(D, sig),
            "haut_lisse": cl - lissage_gauss(rh_f, sig), "bas_lisse": cl + lissage_gauss(rb_f, sig),
            "centre": np.where(ok2, centre, cl), "D0": D0, "valides": 100 * np.isfinite(D).mean(),
            "pont_h": pont_h, "pont_b": pont_b, "appendices": appendices}


# =========================================================================================================
# 7. NŒUD : pic sub-pixel, diamètre de base sans le nœud, limites interpolées, test « vrai nœud »
# =========================================================================================================
def _traverse(sv, L, i, niveau, pas):
    while 0 <= i + pas < len(L) and L[i + pas] > niveau:
        i += pas
    if not 0 <= i + pas < len(L):
        return float(sv[i])
    a, b = L[i], L[i + pas]
    return float(sv[i] + ((a - niveau) / (a - b) if a != b else 0.0) * (sv[i + pas] - sv[i]))


def tendance(sv, L, garde):
    """Droite robuste par le profil (points « garde ») en ignorant ce qui dépasse AU-DESSUS (les renflements)."""
    sel = garde.copy()
    p = np.array([0.0, float(np.median(L[garde]))])
    for _ in range(5):
        if sel.sum() < 10:
            break
        p = np.polyfit(sv[sel], L[sel], 1)
        res = L - np.polyval(p, sv)
        sig = 1.4826 * np.median(np.abs(res[sel] - np.median(res[sel]))) + 1e-6
        nouveau = garde & (res < 1.0 * sig)                           # on garde ce qui n'est pas nettement au-dessus
        if nouveau.sum() < 0.3 * garde.sum():
            break
        sel = nouveau
    return np.polyval(p, sv)


def noeud(B, P):
    """
    NŒUD = le plus grand RENFLEMENT de la tige par rapport à sa TENDANCE (une branche est souvent conique :
    chercher simplement le diamètre maximal trouverait le gros bout, pas le nœud).
      • tendance = droite robuste par le profil de diamètre (renflements ignorés) ;
      • excès = profil − tendance ; pic = maximum de l'excès (affiné par parabole) ;
      • si un APPENDICE a été trouvé, il pousse sur le nœud : on cherche le pic près de sa racine (± 1,5 D) ;
      • limites = là où l'excès retombe à BORD_NOEUD_PCT % de sa valeur au pic ;
      • si la tige n'a PAS de renflement mesurable mais qu'il y a un appendice : le nœud est placé sur la
        racine de l'appendice (limites = racine ± 0,1 D).
    """
    sv, L, D0 = B["s"], B["D_lisse"], B["D0"]
    zone = (sv >= sv[0] + MARGE_BOUTS * D0) & (sv <= sv[-1] - MARGE_BOUTS * D0)
    if zone.sum() < 10:
        return None
    App = B.get("appendices", [])
    cherche = zone.copy()
    if App:                                                           # a priori : le nœud est près d'un appendice
        pres_app = np.zeros(len(sv), bool)
        for a in App:
            pres_app |= (sv >= a["s1"] - 1.5 * D0) & (sv <= a["s2"] + 1.5 * D0)
        if (zone & pres_app).sum() >= 10:
            cherche = zone & pres_app
    T = tendance(sv, L, zone)
    s_g = s_d = s_pic = float(sv[np.nonzero(cherche)[0][0]]); D_pic = ex_pic = 0.0; i = 0
    for _ in range(3):                                                # tendance recalculée sans la zone du nœud
        ex = L - T
        ic = np.nonzero(cherche)[0]
        i = ic[int(np.argmax(ex[ic]))]
        if 0 < i < len(L) - 1:                                        # sommet de la parabole par 3 points
            y0, y1, y2 = ex[i - 1], ex[i], ex[i + 1]
            den = y0 - 2 * y1 + y2
            dx = float(np.clip(0.5 * (y0 - y2) / den, -1, 1)) if den != 0 else 0.0
            s_pic, ex_pic = sv[i] + dx * (sv[i + 1] - sv[i]), y1 - 0.25 * (y0 - y2) * dx
        else:
            s_pic, ex_pic = sv[i], ex[i]
        niv_ex = BORD_NOEUD_PCT / 100 * ex_pic
        s_g, s_d = _traverse(sv, ex, i, niv_ex, -1), _traverse(sv, ex, i, niv_ex, +1)
        hors = zone & ~((sv > s_g - 0.3 * D0) & (sv < s_d + 0.3 * D0))
        if hors.sum() > 10:
            T = tendance(sv, L, hors)
    ex = L - T
    base = float(np.interp(s_pic, sv, T))                             # diamètre de la tige (tendance) sous le pic
    ex_pic = float(np.interp(s_pic, sv, ex)) if not (0 < i < len(L) - 1) else float(ex_pic)
    D_pic = base + ex_pic
    hors = zone & ~((sv > s_g - 0.3 * D0) & (sv < s_d + 0.3 * D0))
    var_tige = float(1.4826 * np.median(np.abs(ex[hors] - np.median(ex[hors])))) if hors.sum() > 10 else 0.0
    seuil = max(0.03 * base, 6 * var_tige)                            # le renflement doit dépasser le bruit de la tige
    P["seuil_noeud_px"] = seuil
    ok, par = ex_pic >= seuil, "renflement"
    if not ok and App:                                                # pas de renflement net → nœud = racine de l'appendice
        a = max(App, key=lambda q: q["hauteur"])
        s_g, s_d = a["s1"] - 0.1 * D0, a["s2"] + 0.1 * D0
        s_pic = 0.5 * (s_g + s_d)
        base = float(np.interp(s_pic, sv, T)); D_pic = float(np.interp(s_pic, sv, L)); ok, par = True, "appendice"
    return {"ok": bool(ok), "par": par, "s_pic": float(s_pic), "D_pic": float(D_pic), "base": base,
            "renfl": 100 * (D_pic / base - 1), "niveau": base + BORD_NOEUD_PCT / 100 * (D_pic - base),
            "s_g": float(s_g), "s_d": float(s_d), "longueur": float(s_d - s_g),
            "s_debut": float(sv[0]), "a": float(sv[np.nonzero(zone)[0][0]]), "b": float(sv[np.nonzero(zone)[0][-1]])}


# =========================================================================================================
# 7b. OBLONG autour du nœud + GRAND et PETIT diamètre (ÉTAPE 2)
#     Tout est calculé dans l'image REDRESSÉE (s = le long de la branche, t = en travers, t augmente vers le bas) :
#     les côtés gauche/droit de l'oblong sont donc EXACTEMENT perpendiculaires à la branche.
# =========================================================================================================
def axe_branche(B, N):
    """
    Une vraie branche est souvent COUDÉE au nœud : l'axe calculé sur toute la branche (ACP, partie 5) est alors
    penché par rapport à la tige de chaque côté du nœud. On calcule donc l'AXE LOCAL :
      • ligne centrale = milieu des bords haut et bas, SANS la zone du nœud (une bosse d'un seul côté décalerait
        le milieu), lissée sur ½ diamètre ; dans le nœud elle est remplacée par une droite entre les 2 côtés ;
      • ligne et pente obtenues par une droite des moindres carrés glissante (± 1 diamètre) ;
      • inclinaison locale θ(s) = pente de cette ligne → cos θ sert à corriger les diamètres : une coupe verticale
        d'une tige penchée de θ mesure D / cos θ au lieu de D.
    """
    sv, D0 = B["s"], B["D0"]
    cen = 0.5 * (B["haut_lisse"] + B["bas_lisse"])
    cen = np.where((sv > N["s_g"] - 0.1 * D0) & (sv < N["s_d"] + 0.1 * D0), np.nan, cen)   # on enlève le nœud
    # droite des moindres carrés GLISSANTE sur ± 1 diamètre (sommes calculées par convolution : rapide).
    # Contrairement à un lissage, une régression n'est pas biaisée aux bouts de la branche.
    ok = np.isfinite(cen).astype(float); c0 = np.nan_to_num(cen)
    ker = np.ones(2 * max(3, int(D0)) + 1)
    conv = lambda x: np.convolve(x, ker, mode="same")
    S0, S1, S2 = conv(ok), conv(sv * ok), conv(sv * sv * ok)
    C1, SC = conv(c0 * ok), conv(sv * c0 * ok)
    det = S0 * S2 - S1 ** 2
    valide = (S0 >= 5) & (np.abs(det) > 1e-9)
    pente = np.where(valide, (S0 * SC - S1 * C1) / np.where(valide, det, 1), np.nan)
    cs = np.where(valide, (C1 - pente * S1) / np.where(valide, S0, 1) + pente * sv, np.nan)
    i = np.arange(len(sv)); k = np.isfinite(cs)
    if k.sum() >= 2:                                                  # trous (au milieu du nœud) bouchés en ligne droite
        cs = np.interp(i, i[k], cs[k]); pente = np.interp(i, i[k], pente[k])
    else:
        cs, pente = 0.5 * (B["haut_lisse"] + B["bas_lisse"]), np.zeros_like(sv)
    B["cen_axe"], B["pente"], B["cos"] = cs, pente, 1.0 / np.sqrt(1.0 + pente ** 2)


def repere_local(B, N):
    """
    Repère du NŒUD : axe u = droite entre C_g et C_d, les centres de la branche sur les 2 limites
    (comme l'étape 3 « point milieu »), v = perpendiculaire (vers le bas). Origine o = C_g.
    Un point (s, t) de l'image redressée a pour coordonnées locales a = (P − o)·u (le long), b = (P − o)·v (en travers).
    """
    sv, cs = B["s"], B["cen_axe"]
    Cg = np.array([N["s_g"], np.interp(N["s_g"], sv, cs)])
    Cd = np.array([N["s_d"], np.interp(N["s_d"], sv, cs)])
    u = (Cd - Cg) / max(np.linalg.norm(Cd - Cg), 1e-9)
    v = np.array([-u[1], u[0]])                                       # u penche peu → v pointe vers le bas (t croissant)
    return Cg, u, v


def oblong(B, N):
    """
    OBLONG dans le repère LOCAL du nœud (et plus dans le repère de toute la branche) :
      côtés gauche / droit = droites PERPENDICULAIRES à l'axe local passant par C_g et C_d (les 2 limites) ;
      côtés haut / bas = tangentes au point le plus haut / le plus bas des BORDS du nœud entre ces 2 droites.
    Ainsi, même si la branche est coudée, l'oblong colle au nœud (il ne déborde plus sous la branche).
    """
    sv = B["s"]
    o, u, v = repere_local(B, N)
    a_g, a_d = 0.0, float((np.array([N["s_d"], np.interp(N["s_d"], sv, B["cen_axe"])]) - o) @ u)
    pts_h = np.column_stack([sv, B["haut_lisse"]]) - o                # bord haut (lissé) dans le repère local
    pts_b = np.column_stack([sv, B["bas_lisse"]]) - o                 # bord bas
    ah, bh, ab, bb = pts_h @ u, pts_h @ v, pts_b @ u, pts_b @ v
    mh, mb = (ah >= a_g) & (ah <= a_d), (ab >= a_g) & (ab <= a_d)     # points ENTRE les 2 limites
    if mh.sum() < 3 or mb.sum() < 3:
        return None
    b_h, b_b = float(np.nanmin(bh[mh])), float(np.nanmax(bb[mb]))     # point le plus HAUT / le plus BAS du nœud
    L, H = a_d - a_g, b_b - b_h
    X = lambda a, b: tuple(o + a * u + b * v)                         # repère local → image redressée (s, t)
    a_c, b_c = 0.5 * (a_g + a_d), 0.5 * (b_h + b_b)
    return {"s_g": N["s_g"], "s_d": N["s_d"], "L": L, "H": H, "rayon": 0.5 * min(L, H),
            "o": o, "u": u, "v": v, "a_g": a_g, "a_d": a_d, "b_h": b_h, "b_b": b_b, "X": X,
            "centre": X(a_c, b_c), "sommet": X(a_c, b_h),            # sommet = haut de l'axe en travers
            "D_pic": N["D_pic"]}


def diametres_oblong(O):
    """
    Les 2 diamètres de l'oblong (schéma d1 / d2), dans l'image redressée (s le long de la branche, t en travers) :
      (calculés dans le REPÈRE LOCAL du nœud : a le long de l'axe local, b en travers)
      axe « long de la branche » : de (a_g, b_c) à (a_d, b_c)     → longueur L (entre les 2 limites)
      axe « travers »             : de (a_c, b_h) à (a_c, b_b)     → longueur H (du haut au bas du nœud)
    Ils se croisent au CENTRE (s_c, t_c) de l'oblong. Leurs 4 bouts sont SUR le contour de l'oblong
    (sur les côtés droits ou au sommet des arrondis). d1 = le plus long, d2 = le plus court.
    "type" sert à la conversion en mm : "long" (entre 2 limites) ou "diam" (entre 2 bords de la branche).
    """
    X, a_c, b_c = O["X"], 0.5 * (O["a_g"] + O["a_d"]), 0.5 * (O["b_h"] + O["b_b"])
    axe_s = {"px": O["L"], "p1": X(O["a_g"], b_c), "p2": X(O["a_d"], b_c), "type": "long", "sens": "le long de la branche"}
    axe_t = {"px": O["H"], "p1": X(a_c, O["b_h"]), "p2": X(a_c, O["b_b"]), "type": "diam", "sens": "en travers de la branche"}
    d1, d2 = (axe_s, axe_t) if O["L"] >= O["H"] else (axe_t, axe_s)
    return d1, d2


def surface_oblong(O, calib):
    """
    Surface d'un stade (oblong) de longueur L, hauteur H et rayon r = ½ min(L, H) :
        S = L × H − (4 − π) × r²     (chaque coin arrondi enlève r² − π r² / 4 au rectangle)
    En mm² si calibré (L en mm par a·px, H en mm par a·px + b), sinon en px².
    """
    L, H = calib.vl(O["L"]), calib.vd(O["H"])
    r = 0.5 * min(L, H)
    return L * H - (4 - math.pi) * r * r


def diametres_bouts(B):
    """
    d3 / d4 = diamètre EXTÉRIEUR de la branche à ses 2 bouts : distance entre le bord haut et le bord bas
    SUB-PIXEL MESURÉS (le contour extérieur réel, sans reconstruction par symétrie), dans une bande de
    BOUT_LARG × D0 placée à BOUT_POS × D0 du bout. Valeur = médiane des colonnes de la bande.
    d3 = bout d'ENTRÉE, d4 = l'autre bout.
    """
    sv, D0 = B["s"], B["D0"]
    ext = B["bas"] - B["haut"]                                         # bord à bord, colonne par colonne (NaN si un bord manque)
    bouts = {"gauche": sv[0] + BOUT_POS * D0, "droite": sv[-1] - BOUT_POS * D0}
    out = {}
    for nom, cote in (("d3", ENTREE), ("d4", "droite" if ENTREE == "gauche" else "gauche")):
        s_m = bouts[cote]
        m = (np.abs(sv - s_m) <= 0.5 * BOUT_LARG * D0) & np.isfinite(ext)
        if m.sum() < 3:
            out[nom] = None
            continue
        D = float(np.median(ext[m] * B["cos"][m]))                    # × cos θ : diamètre PERPENDICULAIRE à la tige
        th = float(np.median(B["haut"][m]))
        pen = float(np.interp(s_m, sv, B["pente"]))  # pente de la tige à cet endroit
        n = np.array([-pen, 1.0]) / math.hypot(pen, 1.0)              # direction perpendiculaire à la tige
        ctr = np.array([s_m, 0.5 * (th + float(np.median(B["bas"][m])))])   # milieu entre les 2 bords
        out[nom] = {"px": D, "s": float(s_m), "p1": tuple(ctr - 0.5 * D * n), "p2": tuple(ctr + 0.5 * D * n), "cote": cote}
    return out["d3"], out["d4"]


def perigee(B, O, angle_deg, entree=ENTREE):
    """
    Ligne rouge partant du SOMMET de l'oblong P0 (haut de l'axe en travers), faisant l'angle « angle_deg » avec
    l'axe EN TRAVERS de l'oblong (repère local du nœud), et descendant vers l'entrée :
        direction = cos(angle) × v + sin(angle) × (± u)      (v = en travers vers le bas, u = le long du nœud)
    Point de contact P1 = 1er point où la ligne atteint le BORD BAS lissé de la branche (interpolé, sub-pixel).
    Périgée = perpendiculaire à la TIGE en P1 (inclinaison locale de la tige) ; d5 = diamètre de la tige en P1.
    """
    sv, D0 = B["s"], B["D0"]
    sens = -1.0 if entree == "gauche" else 1.0
    a = math.radians(angle_deg)
    P0 = np.array(O["sommet"])
    dr = math.cos(a) * O["v"] + math.sin(a) * sens * O["u"]           # direction de la ligne rouge
    lam = np.arange(0.0, 6.0 * (sv[-1] - sv[0]), 0.5)                 # on avance de 0,5 px à la fois
    pts = P0 + lam[:, None] * dr
    dedans = (pts[:, 0] >= sv[0]) & (pts[:, 0] <= sv[-1])
    pts, lam = pts[dedans], lam[dedans]
    if len(pts) < 2:
        return None
    g = np.interp(pts[:, 0], sv, B["bas_lisse"]) - pts[:, 1]          # > 0 : la ligne est encore au-dessus du bord bas
    k = np.nonzero(g <= 0)[0]
    if len(k) == 0 or k[0] == 0:
        return None
    k = k[0]
    f = g[k - 1] / (g[k - 1] - g[k]) if g[k - 1] != g[k] else 0.0
    P1 = pts[k - 1] + f * (pts[k] - pts[k - 1])                       # point de contact, sub-pixel
    s_p = float(P1[0])
    pen = float(np.interp(s_p, sv, B["pente"]))   # inclinaison de la tige à cet endroit
    n = np.array([-pen, 1.0]) / math.hypot(pen, 1.0)                 # perpendiculaire à la tige (vers le bas)
    d5 = float(np.interp(s_p, sv, B["D_lisse"]) * np.interp(s_p, sv, B["cos"]))   # diamètre ⟂ à la tige
    haut = P1 - d5 * n                                                # l'autre bout de la périgée (bord haut)
    reste = (s_p - sv[0]) if entree == "gauche" else (sv[-1] - s_p)
    a_p = float((P1 - O["o"]) @ O["u"])                               # position de la périgée le long du nœud
    return {"angle": angle_deg, "P0": tuple(P0), "P1": tuple(P1), "s_p": s_p, "haut": tuple(haut), "bas": tuple(P1),
            "n": n, "d5": d5, "dist_centre": abs(0.5 * (O["a_g"] + O["a_d"]) - a_p), "dist_entree": float(reste),
            "dans_noeud": bool(O["a_g"] < a_p < O["a_d"]), "fiable": bool(reste > 0.3 * D0)}


def coupe_simulee(B, Pg, angle_deg, sens):
    """
    Coupe en biais simulée à la PÉRIGÉE (dans l'image redressée, s le long de la branche, t en travers).
      C  = milieu de la périgée (centre de la tige à cet endroit) ;
      n  = perpendiculaire à la tige (direction de la périgée), τ = direction de la tige ;
      w  = direction de la ligne de coupe = cos(a)·n + sens·sin(a)·τ    (a = 0° → coupe droite = la périgée)
    On cherche où la ligne C + λ·w touche le bord HAUT (λ < 0) et le bord BAS (λ > 0) de la tige :
      D_G = distance entre ces 2 points = GRAND diamètre de la face coupée (mesuré, tient compte d'une tige conique) ;
      D_P = diamètre ⟂ à la tige au milieu de la coupe = PETIT diamètre (tige supposée ronde) ;
      D_G_theo = D_P / cos(a) : valeur théorique (tige cylindrique), affichée pour contrôle.
    """
    sv = B["s"]
    a = math.radians(angle_deg)
    n = np.asarray(Pg["n"], float)
    tau = np.array([n[1], -n[0]])                                     # direction de la tige (n tourné de 90°)
    w = math.cos(a) * n + sens * math.sin(a) * tau                    # direction de la ligne de coupe
    C = 0.5 * (np.asarray(Pg["haut"]) + np.asarray(Pg["bas"]))
    lam = np.arange(0.0, 3.0 * Pg["d5"] / max(math.cos(a), 0.2), 0.25)
    bouts = {}
    for nom, signe, bord in (("haut", -1, "haut_lisse"), ("bas", 1, "bas_lisse")):
        pts = C + (signe * lam)[:, None] * w
        ok = (pts[:, 0] >= sv[0]) & (pts[:, 0] <= sv[-1])
        if ok.sum() < 2:
            return None
        pts, l_ = pts[ok], lam[ok]
        g = signe * (np.interp(pts[:, 0], sv, B[bord]) - pts[:, 1])   # > 0 tant qu'on est encore dans la tige
        k = np.nonzero(g <= 0)[0]
        if len(k) == 0 or k[0] == 0:
            return None
        k = k[0]; f = g[k - 1] / (g[k - 1] - g[k]) if g[k - 1] != g[k] else 0.0
        bouts[nom] = signe * (l_[k - 1] + f * (l_[k] - l_[k - 1]))   # position du bord sur la ligne (sub-pixel)
    T, Bb = C + bouts["haut"] * w, C + bouts["bas"] * w
    M = 0.5 * (T + Bb)
    D_P = float(np.interp(M[0], sv, B["D_lisse"]) * np.interp(M[0], sv, B["cos"]))   # diamètre ⟂ à la tige
    return {"angle": angle_deg, "sens": sens, "T": tuple(T), "B": tuple(Bb), "M": tuple(M),
            "D_G": float(bouts["bas"] - bouts["haut"]), "D_P": D_P,
            "D_G_theo": D_P / max(math.cos(a), 1e-6),
            "longueur_axe": float(abs((Bb - T) @ tau))}               # étendue de la coupe le long de la branche


def face_coupee(C, calib):
    """Valeurs de la face coupée (ellipse) en mm (ou px) : grand / petit diamètre, surface, et cambium si ECORCE_MM."""
    DG, DP = calib.vd(C["D_G"]), calib.vd(C["D_P"])
    r = {"D_G": DG, "D_P": DP, "S": math.pi / 4 * DG * DP, "rapport": DG / max(DP, 1e-9)}
    if ECORCE_MM > 0 and calib.ok:                                    # cambium = ellipse intérieure (écorce enlevée)
        ca = math.cos(math.radians(C["angle"]))
        cg, cp = DG - 2 * ECORCE_MM / ca, DP - 2 * ECORCE_MM          # l'écorce est aussi « allongée » par le biais
        if cg > 0 and cp > 0:
            r.update(C_G=cg, C_P=cp, C_S=math.pi / 4 * cg * cp)
    return r


def mesure_fine(R, B, s_list, contraste_min):
    """
    DIAMÈTRE MESURÉ À DES POSITIONS QUELCONQUES s (pas forcément entières, ex. tous les 0,01 mm).
    Pour chaque position s :
      1) point de l'axe A = (s, cen_axe(s)) et direction perpendiculaire à la tige n = (−pente, 1) / √(1 + pente²) ;
      2) on lit le gris de l'image redressée LE LONG DE n, tous les PAS_ECHANT px (cv2.remap, bicubique) :
         gris(u) = image(A + u·n)  (u < 0 : vers le bord haut, u > 0 : vers le bord bas) ;
      3) pour chaque bord : gris du FOND = médiane de la bande 0,05…0,15 × D à l'extérieur du bord attendu,
         gris de la BRANCHE = médiane de la même bande à l'intérieur ; niveau = moitié des deux ;
      4) bord = traversée de ce niveau la plus proche du bord attendu (± FEN_BORD × D), interpolée entre 2 échantillons ;
      5) D = u_bas − u_haut : il est DÉJÀ perpendiculaire à la tige (pas de correction cos θ à faire).
    Sur un « pont » (appendice coupé), il n'y a pas de vrai bord de tige : on garde le bord lissé (reconstruit).
    Une valeur absurde (à plus de 0,2 × D du profil lissé) est rejetée puis bouchée par interpolation.
    """
    g, sv, D0 = R["g"], B["s"], B["D0"]
    s_list = np.asarray(s_list, float)
    c = np.interp(s_list, sv, B["cen_axe"])                          # t de l'axe de la tige à chaque position
    pen = np.interp(s_list, sv, B["pente"])                          # inclinaison locale de la tige
    nn = np.hypot(pen, 1.0)
    nx, ny = -pen / nn, 1.0 / nn                                      # perpendiculaire à la tige (vers le bas)
    ut0 = (np.interp(s_list, sv, B["haut_lisse"]) - c) * ny          # bord haut ATTENDU sur la ligne (u < 0)
    ub0 = (np.interp(s_list, sv, B["bas_lisse"]) - c) * ny           # bord bas ATTENDU (u > 0)
    u = np.arange(ut0.min() - 0.25 * D0, ub0.max() + 0.25 * D0, PAS_ECHANT)   # échantillons le long de la ligne
    mapx = (s_list[:, None] + u[None, :] * nx[:, None]).astype(np.float32)    # une LIGNE de l'image par position
    mapy = (c[:, None] + u[None, :] * ny[:, None]).astype(np.float32)
    prof = cv2.remap(g, mapx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)   # gris(u) pour chaque position
    e1, e2, w = 0.05 * D0, 0.15 * D0, max(3 * PAS_ECHANT, FEN_BORD * D0)
    bords, contraste = {}, {}
    for nom, u0, sens in (("haut", ut0, -1), ("bas", ub0, +1)):
        U = u[None, :] - u0[:, None]                                  # position par rapport au bord attendu
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            I_f = np.nanmedian(np.where((sens * U >= e1) & (sens * U <= e2), prof, np.nan), axis=1)    # FOND
            I_b = np.nanmedian(np.where((-sens * U >= e1) & (-sens * U <= e2), prof, np.nan), axis=1)  # BRANCHE
        d = prof - (0.5 * (I_f + I_b))[:, None]                       # > 0 d'un côté du niveau, < 0 de l'autre
        chg = (np.sign(d[:, :-1]) * np.sign(d[:, 1:]) <= 0) & (d[:, :-1] != d[:, 1:])   # traversée du niveau
        um = 0.5 * (U[:, :-1] + U[:, 1:])
        cout = np.where(chg & (np.abs(um) <= w), np.abs(um), np.inf)  # la traversée la plus PROCHE du bord attendu
        k = np.argmin(cout, axis=1); ii = np.arange(len(k))
        g0, g1 = d[ii, k], d[ii, k + 1]
        pos = u[k] + PAS_ECHANT * np.where(g0 != g1, g0 / np.where(g0 != g1, g0 - g1, 1), 0.0)   # sub-échantillon
        ok = np.isfinite(cout[ii, k]) & (np.abs(I_f - I_b) >= contraste_min)
        bords[nom], contraste[nom] = np.where(ok, pos, np.nan), np.abs(I_f - I_b)
    pont_h = np.interp(s_list, sv, B["pont_h"].astype(float)) > 0.5  # sous un appendice : bord reconstruit
    pont_b = np.interp(s_list, sv, B["pont_b"].astype(float)) > 0.5
    uh = np.where(pont_h, ut0, bords["haut"]); ub = np.where(pont_b, ub0, bords["bas"])
    Dl = np.interp(s_list, sv, B["D_lisse"] * B["cos"])               # diamètre ⟂ lissé (contrôle)
    D = ub - uh
    mesure = np.isfinite(D) & (np.abs(D - Dl) < 0.2 * D0)              # valeur crédible
    i_ = np.arange(len(D))
    if mesure.sum() >= 2:                                             # trous bouchés par interpolation
        uh = np.where(mesure, uh, np.interp(i_, i_[mesure], uh[mesure]))
        ub = np.where(mesure, ub, np.interp(i_, i_[mesure], ub[mesure]))
    else:
        uh, ub = np.where(mesure, uh, ut0), np.where(mesure, ub, ub0)
    D = ub - uh
    etat = np.where(pont_h | pont_b, 2, np.where(mesure, 0, 3))      # 0 mesuré, 2 pont, 3 interpolé
    return {"s": s_list, "c": c, "nx": nx, "ny": ny, "uh": uh, "ub": ub, "D": D, "Dl": Dl, "etat": etat,
            "centre": c + 0.5 * (uh + ub) * ny, "s_centre": s_list + 0.5 * (uh + ub) * nx,   # milieu des 2 bords
            "haut_xy": np.column_stack([s_list + uh * nx, c + uh * ny]),   # bord haut (s, t)
            "bas_xy": np.column_stack([s_list + ub * nx, c + ub * ny])}    # bord bas (s, t)


def longueur_axe(B):
    """ℓ(s) = longueur LE LONG DE L'AXE de la tige depuis le début de la branche : ∫ √(1 + pente²) ds."""
    sv, r = B["s"], np.sqrt(1.0 + B["pente"] ** 2)
    return np.concatenate([[0.0], np.cumsum(0.5 * (r[1:] + r[:-1]) * np.diff(sv))])


def profil_coupe(R, B, Cp, Pg, calib, contraste_min):
    """
    PROFIL DANS LE RECTANGLE DE LA COUPE.
      • rectangle = de s_a à s_b, les positions (le long de la branche) des 2 bouts T et B de la ligne de coupe ;
      • positions tous les PAS_MM le long de l'AXE : ℓ = ℓ_a, ℓ_a + pas, …, ℓ_b  (pas = 0,01 mm / (mm par px)) ;
        + une petite marge MARGE_ZONE × D de chaque côté (utile pour les bords de la face coupée) ;
      • à chaque position : mesure_fine → diamètre ⟂, bords haut et bas, centre.
    """
    if Cp is None:
        return None
    sv, D0 = B["s"], B["D0"]
    ell = longueur_axe(B)
    s_a, s_b = sorted((float(Cp["T"][0]), float(Cp["B"][0])))
    l_a, l_b = float(np.interp(s_a, sv, ell)), float(np.interp(s_b, sv, ell))
    pas_px = PAS_MM / calib.a if calib.ok else PAS_SANS_CALIB         # 0,01 mm en pixels
    m = MARGE_ZONE * D0
    k = np.arange(-math.ceil(m / pas_px), math.floor((l_b - l_a + m) / pas_px) + 1)
    lg = l_a + k * pas_px                                             # ℓ = ℓ_a tombe EXACTEMENT sur un point
    lg = lg[(lg >= ell[0]) & (lg <= ell[-1])]
    if len(lg) < 2:
        return None
    s_list = np.interp(lg, ell, sv)                                   # ℓ → s (position dans l'image redressée)
    Z = mesure_fine(R, B, s_list, contraste_min)
    l_pg = float(np.interp(Pg["s_p"], sv, ell)) if Pg else l_a
    Z.update(l=lg - l_a,                                              # position DANS la zone (0 = début du rectangle)
             l_pg=lg - l_pg,                                          # position par rapport à la périgée
             dans=(lg >= l_a - 1e-6) & (lg <= l_b + 1e-6),            # dans le rectangle (sinon : marge)
             longueur=l_b - l_a, s_a=s_a, s_b=s_b, pas_px=pas_px, pas_mm=PAS_MM if calib.ok else None)
    return Z


def face_reelle(Z, Cp, calib):
    """
    VRAIE FACE COUPÉE, calculée avec les diamètres mesurés tous les 0,01 mm (pas d'hypothèse « cylindre »).
    La lame est un plan qui contient la ligne de coupe (direction w, dans l'image) et la direction de visée z
    (perpendiculaire à l'image). En un point p = M + λ·w de la ligne :
        d  = distance de p à l'axe de la tige (mesurée sur la perpendiculaire n) ;
        R  = rayon de la tige à cet endroit (mesuré) ;
        largeur(λ) = 2 √(R² − d²)  : la corde du cercle de la tige, dans la direction z (profondeur) ;
    D_G (grand diamètre) = étendue de λ où la largeur > 0 ; D_P (petit) = largeur maximale ;
    Surface S = ∫ largeur(λ) dλ  (somme des largeurs × pas de 0,01 mm).
    Pour une tige parfaitement cylindrique, on retrouve exactement l'ellipse : D_G = D/cos a, D_P = D, S = π/4 D_G D_P.
    """
    if Z is None or Cp is None:
        return None
    T, Bc = np.asarray(Cp["T"], float), np.asarray(Cp["B"], float)
    M = 0.5 * (T + Bc)
    Lc = float(np.linalg.norm(Bc - T))
    w = (Bc - T) / max(Lc, 1e-9)                                      # direction de la ligne de coupe
    pas = Z["pas_px"]
    lam = np.arange(-0.5 * Lc - 0.1 * Lc - 2 * pas, 0.5 * Lc + 0.1 * Lc + 2 * pas, pas)   # λ tous les 0,01 mm
    p = M[None, :] + lam[:, None] * w[None, :]
    S_ = Z["s"]
    s_f = p[:, 0].copy()
    off = 0.5 * (Z["uh"] + Z["ub"])                                   # décalage du vrai centre sur chaque ligne de mesure
    for _ in range(4):                                                # on cherche la ligne de mesure (position s_f) qui
        nx_, ny_ = np.interp(s_f, S_, Z["nx"]), np.interp(s_f, S_, Z["ny"])   # passe par p : p = (s_f, c(s_f)) + u·n
        c_ = np.interp(s_f, S_, Z["c"])
        u_p = (p[:, 0] - s_f) * nx_ + (p[:, 1] - c_) * ny_            # position de p sur cette ligne
        s_f = p[:, 0] - u_p * nx_                                     # → s_f = p_s − u·n_x  (3-4 tours suffisent)
    d = u_p - np.interp(s_f, S_, off)                                 # distance de p au CENTRE de la tige
    Rr = 0.5 * np.interp(s_f, S_, Z["D"])                             # rayon de la tige au pied
    f = Rr ** 2 - d ** 2
    larg = 2.0 * np.sqrt(np.maximum(f, 0.0))                          # largeur de la face (px)
    dedans = f > 0
    if dedans.sum() < 3:
        return None
    i1, i2 = int(np.argmax(dedans)), int(len(f) - 1 - np.argmax(dedans[::-1]))
    l1 = lam[i1] - pas * f[i1] / (f[i1] - f[i1 - 1]) if i1 > 0 else lam[i1]     # bords exacts (f = 0) interpolés
    l2 = lam[i2] + pas * f[i2] / (f[i2] - f[i2 + 1]) if i2 + 1 < len(f) else lam[i2]
    D_mil = float(np.interp(0.0, lam, 2 * Rr))
    k = calib.vd(D_mil) / max(D_mil, 1e-9)                            # px → mm (même échelle que les diamètres)
    S = float(integrale(larg, lam)) * k * k
    xc = float(integrale(larg * lam, lam) / max(integrale(larg, lam), 1e-9))       # centre de gravité de la face
    F_ell = face_coupee(Cp, calib)                                    # modèle « ellipse » (tige cylindrique)
    a = math.radians(Cp["angle"])
    D_P_ell = F_ell["D_P"]
    larg_ell = D_P_ell * np.sqrt(np.maximum(1 - (2 * lam * k / max(D_P_ell / max(math.cos(a), 1e-6), 1e-9)) ** 2, 0))
    return {"lam_mm": lam * k, "larg_mm": larg * k, "larg_ell_mm": larg_ell, "D_G": (l2 - l1) * k,
            "D_P": float(larg.max()) * k, "S": S, "S_ell": F_ell["S"], "D_G_ell": F_ell["D_G"], "D_P_ell": D_P_ell,
            "ecart_S_pct": 100 * (S - F_ell["S"]) / max(F_ell["S"], 1e-9), "decalage": xc * k,
            "l1": l1 * k, "l2": l2 * k, "angle": Cp["angle"]}


def integrale(y, x):
    """Intégrale par la méthode des trapèzes : somme de ½ (y_i + y_i+1) × (x_i+1 − x_i)."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))


def lisse_1px(v, pas_px):
    """Moyenne glissante sur la largeur d'UN pixel (≈ 1 / pas points) : ce que l'image « voit » vraiment."""
    n = max(1, int(round(1.0 / max(pas_px, 1e-9))))
    if n < 2 or len(v) < n:
        return v.copy()
    ker = np.ones(n) / n
    vp = np.concatenate([np.full(n // 2, v[0]), v, np.full(n - 1 - n // 2, v[-1])])
    return np.convolve(vp, ker, mode="valid")


def stats_zone(Z, calib):
    """Statistiques du diamètre DANS LE RECTANGLE : min, max, moyenne, écart-type, variation, pente, 2 bouts."""
    if Z is None:
        return None
    m = Z["dans"]
    if m.sum() < 1:
        return None
    pos, D = calib.vl(Z["l"][m]), calib.vd(Z["D"][m])
    pente = float(np.polyfit(pos, D, 1)[0]) if m.sum() >= 3 and pos[-1] > pos[0] else 0.0
    return {"n": int(m.sum()), "longueur": float(calib.vl(Z["longueur"])), "min": float(D.min()), "max": float(D.max()),
            "moy": float(D.mean()), "sd": float(D.std()), "var": float(D.max() - D.min()), "pente": pente,
            "D_debut": float(D[0]), "D_fin": float(D[-1]), "pos_min": float(pos[np.argmin(D)]), "pos_max": float(pos[np.argmax(D)]),
            "pct_mesure": float(100 * (Z["etat"][m] == 0).mean()),
            "px": float(Z["longueur"])}                               # longueur de la zone en pixels


def contour_oblong(O, n=24):
    """Points (s, t) du contour de l'oblong : 4 quarts de cercle reliés → les 4 côtés droits viennent tout seuls."""
    s0, s1, t0, t1, r = O["a_g"], O["a_d"], O["b_h"], O["b_b"], O["rayon"]    # dans le repère LOCAL du nœud
    coins = [((s1 - r, t0 + r), -90, 0),                              # coin haut-droit
             ((s1 - r, t1 - r), 0, 90),                               # coin bas-droit
             ((s0 + r, t1 - r), 90, 180),                             # coin bas-gauche
             ((s0 + r, t0 + r), 180, 270)]                            # coin haut-gauche
    pts = []
    for (cs, ct), a0, a1 in coins:
        for a in np.linspace(math.radians(a0), math.radians(a1), n):
            pts.append(O["X"](cs + r * math.cos(a), ct + r * math.sin(a)))  # point du quart de cercle → (s, t)
    return np.array(pts)


def analyser(img, calib):
    """Toute la chaîne pour une image. Renvoie un dictionnaire de résultats."""
    t0 = time.perf_counter()
    img = calib.corriger(img)                                         # distorsion (si calibration damier)
    P = {"contraste_min": CONTRASTE_MIN}                              # + lissage et seuil nœud ajoutés par profil()/noeud()
    res = {"img": img, "P": P, "ok": False, "msg": ""}
    e, bruit_fond = ecart_gris(img)                                    # 0 = fond, grand = branche
    P["bruit_fond"] = bruit_fond
    masque, contour = segmenter(e, bruit_fond, P)                     # masque = branche entière
    res.update(masque=masque, contour=contour)
    if masque is None:
        res["msg"] = "Aucune branche trouvee"; return res
    g = e                                                             # bords sub-pixel mesurés sur l'écart NON flouté
    R = redresser(g, masque)
    B = profil(R, P) if R is not None else None
    if B is None:
        res["msg"] = "Branche floue / qui bouge / contraste trop faible"; return res
    N = noeud(B, P)
    res.update(R=R, B=B, N=N, ms=(time.perf_counter() - t0) * 1000)
    if N is None:
        res["msg"] = "Branche trop courte"
    elif not N["ok"]:
        res["msg"] = f"Pas de noeud net (renflement {N['renfl']:.1f} % = dans le bruit)"
    res["ok"] = N is not None and N["ok"]
    axe_branche(B, N if res["ok"] else {"s_g": -1e18, "s_d": -1e18})  # axe local + inclinaison (même sans nœud)
    res["O"] = oblong(B, N) if res["ok"] else None                    # oblong seulement si un vrai nœud est trouvé
    if res["O"] is not None:
        res["O"]["d1"], res["O"]["d2"] = diametres_oblong(res["O"])      # les 2 diamètres de l'oblong (d1 ≥ d2)
        res["O"]["d3"], res["O"]["d4"] = diametres_bouts(B)                # diamètres extérieurs aux 2 bouts
        res["O"]["perigee"] = perigee(B, res["O"], REGLAGE["angle"])       # ligne d'angle → périgée, d5
        Pg = res["O"]["perigee"]
        res["O"]["coupe"] = coupe_simulee(B, Pg, REGLAGE["coupe"], REGLAGE["sens"]) if Pg else None   # coupe simulée
        Cp = res["O"]["coupe"]
        res["Z"] = profil_coupe(R, B, Cp, Pg, calib, P["contraste_min"])   # DIAMÈTRE TOUS LES 0,01 mm DANS LA ZONE
        res["Fr"] = face_reelle(res["Z"], Cp, calib)                     # VRAIE face coupée (avec ces diamètres)
    return res


# =========================================================================================================
# 8. AFFICHAGE
# =========================================================================================================
def ligne(img, pts, couleur, ep, ferme=False):
    p = np.round(np.asarray(pts) * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(img, [p], ferme, couleur, ep, cv2.LINE_AA, shift=4)      # précision 1/16 px


def fleche(img, p1, p2, couleur, ep):
    """Double flèche de p1 à p2 (pointes aux 2 bouts), précision 1/16 px."""
    p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
    L = float(np.hypot(*(p2 - p1)))
    if L < 1:
        return
    ligne(img, [p1, p2], couleur, ep)
    u = (p2 - p1) / L; n = np.array([-u[1], u[0]]); t = min(0.25 * L, 9 * ep)
    for bout, sg in ((p1, 1), (p2, -1)):
        ligne(img, [bout + sg * t * u + 0.5 * t * n, bout, bout + sg * t * u - 0.5 * t * n], couleur, ep)


def etiquette(img, texte, pos, couleur, taille):
    """Texte avec un contour blanc (lisible sur la branche)."""
    (lw, lh), _ = cv2.getTextSize(texte, cv2.FONT_HERSHEY_SIMPLEX, taille, max(1, int(2 * taille)))
    x = int(np.clip(pos[0], 5, img.shape[1] - lw - 5))                # l'étiquette reste DANS l'image
    y = int(np.clip(pos[1], lh + 5, img.shape[0] - 5))
    cv2.putText(img, texte, (x, y), cv2.FONT_HERSHEY_SIMPLEX, taille, (255, 255, 255), max(2, int(5 * taille)), cv2.LINE_AA)
    cv2.putText(img, texte, (x, y), cv2.FONT_HERSHEY_SIMPLEX, taille, couleur, max(1, int(2 * taille)), cv2.LINE_AA)


def bandeau(img, lignes):
    for i, l in enumerate(lignes):
        y = 36 + 34 * i
        cv2.putText(img, l, (14, y), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(img, l, (14, y), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2, cv2.LINE_AA)


TUILE_W, TUILE_H = 800, 500         # taille de chacune des 4 fenêtres à l'écran (px)


def titre(tuile, texte):
    """Bandeau gris foncé avec un titre en haut d'une tuile."""
    cv2.rectangle(tuile, (0, 0), (tuile.shape[1], 30), (50, 50, 50), -1)
    cv2.putText(tuile, texte, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return tuile


def vue_camera(res):
    """FENÊTRE 1 : image caméra + contour, oblong, 2 limites, diamètre central et son point central. Sans texte."""
    out = res["img"].copy()
    ep = max(2, int(round(out.shape[1] / TUILE_W * 2)))              # traits assez épais pour rester visibles une fois réduits
    if res.get("contour") is not None:
        cv2.drawContours(out, [res["contour"]], -1, (0, 255, 0), max(1, ep // 2), cv2.LINE_AA)   # contour (vert)
    R, B, O = res.get("R"), res.get("B"), res.get("O")
    if O is None:
        return out
    for cle, pont in (("haut_lisse", B["pont_h"]), ("bas_lisse", B["pont_b"])):          # PONTS : bord de la tige sous un
        k = np.nonzero(pont)[0]                                                          # appendice ignoré (orange)
        for grp in np.split(k, np.nonzero(np.diff(k) > 1)[0] + 1):
            if len(grp) >= 2:
                ligne(out, vers_image(R, np.column_stack([B["s"][grp], B[cle][grp]])), (0, 140, 255), ep)
    ligne(out, vers_image(R, contour_oblong(O)), (0, 215, 255), ep, ferme=True)          # OBLONG (jaune)
    for a_l in (O["a_g"], O["a_d"]):                                                     # 2 LIMITES (rouge), ⟂ à l'axe local
        ligne(out, vers_image(R, [O["X"](a_l, O["b_h"] - 0.2 * B["D0"]), O["X"](a_l, O["b_b"] + 0.2 * B["D0"])]),
              (0, 0, 255), ep)
    for d, coul in ((O["d1"], (255, 0, 255)), (O["d2"], (255, 120, 0))):                 # d1 (violet) et d2 (bleu)
        ligne(out, vers_image(R, [d["p1"], d["p2"]]), coul, ep)
        for p in vers_image(R, [d["p1"], d["p2"]]):                                      # petites flèches = bouts du diamètre
            cv2.circle(out, tuple(int(v) for v in np.round(p * 16)), int(2.5 * ep * 16), coul, -1, cv2.LINE_AA, shift=4)
    D0, VI, tx = B["D0"], (lambda pts: vers_image(R, pts)), 0.45 * ep
    for nom in (("d3", "d4") if MONTRER_D3_D4 else ()):                                 # d3 / d4 : flèches noires aux bouts
        d = O.get(nom)
        if d is not None:
            p1, p2 = VI([d["p1"], d["p2"]])
            fleche(out, p1, p2, (0, 0, 0), ep)
            etiquette(out, nom, VI([(d["s"], d["p2"][1] + 0.28 * D0)])[0] - [12 * ep, 0], (0, 0, 0), tx)
    Pg = O.get("perigee")
    if Pg is not None:
        sens = -1 if ENTREE == "gauche" else 1
        ligne(out, VI([Pg["P0"], Pg["P1"]]), (0, 0, 255), ep)                            # LIGNE D'ANGLE (rouge)
        r_arc = 0.45 * D0                                                                # ARC en haut : axe en travers ↔ ligne rouge
        arc = [tuple(np.array(Pg["P0"]) + r_arc * (math.cos(a) * O["v"] + math.sin(a) * sens * O["u"]))
               for a in np.radians(np.linspace(0, Pg["angle"], 24))]
        ligne(out, VI(arc), (0, 0, 255), max(1, ep // 2))
        etiquette(out, f"{Pg['angle']:.0f} deg", VI([(Pg["P0"][0] - sens * 0.12 * D0, Pg["P0"][1] - 0.12 * D0)])[0]
                  - [30 * ep if sens < 0 else 0, 0], (0, 0, 255), 0.8 * tx)
        n, H_, B_ = Pg["n"], np.array(Pg["haut"]), np.array(Pg["bas"])
        ligne(out, VI([H_ - 0.35 * D0 * n, B_ + 0.35 * D0 * n]), (0, 200, 240), ep + 1)  # PÉRIGÉE (jaune), ⟂ à la tige
        etiquette(out, "point de coupe", VI([H_ - 0.45 * D0 * n])[0] - [28 * ep, 0], (0, 170, 230), tx)
        dec = sens * 0.12 * D0 * np.array([n[1], -n[0]])                                 # d5 juste à côté (côté entrée)
        p1, p2 = VI([H_ + dec, B_ + dec])
        fleche(out, p1, p2, (40, 170, 40), ep)
        etiquette(out, "d5", VI([0.5 * (H_ + B_) + 3.5 * dec])[0] - [10 * ep, 0], (40, 170, 40), tx)
        cv2.circle(out, tuple(int(v) for v in np.round(VI([Pg["P1"]])[0] * 16)), int(2.5 * ep * 16), (0, 0, 255), -1,
                   cv2.LINE_AA, shift=4)                                                 # point de contact
        res["perigee_xy"] = VI([Pg["haut"], Pg["bas"]])
        Cp = O.get("coupe")
        if Cp is not None:                                                               # COUPE SIMULÉE (blanc, bord noir)
            T_, B_c = VI([Cp["T"], Cp["B"]])
            cv2.line(out, tuple(int(v) for v in np.round(T_)), tuple(int(v) for v in np.round(B_c)), (0, 0, 0), ep + 3, cv2.LINE_AA)
            ligne(out, [T_, B_c], (255, 255, 255), ep)
            etiquette(out, f"coupe {Cp['angle']:.0f} deg", T_ - [40 * ep, 4 * ep], (60, 60, 60), 0.7 * tx)
        Z = res.get("Z")
        if Z is not None:                                                                # RECTANGLE DE LA COUPE (cyan)
            m = Z["dans"]
            hz, bz = Z["haut_xy"][m], Z["bas_xy"][m]                                     # bords MESURÉS tous les 0,01 mm
            cadre = np.vstack([hz, bz[::-1]])                                            # haut → bas : rectangle fermé
            ligne(out, VI(cadre), (255, 255, 0), max(1, ep // 2) + 1, ferme=True)
            for p_ in (hz[0], bz[0], hz[-1], bz[-1]):
                cv2.circle(out, tuple(int(v) for v in np.round(VI([p_])[0] * 16)), int(1.8 * ep * 16), (255, 255, 0), -1,
                           cv2.LINE_AA, shift=4)
            etiquette(out, "zone 0,01 mm", VI([(0.5 * (Z["s_a"] + Z["s_b"]), float(bz[len(bz) // 2][1]) + 0.25 * D0)])[0]
                      - [45 * ep, 0], (160, 120, 0), 0.7 * tx)
    c = vers_image(R, [O["centre"]])[0]                                                  # POINT CENTRAL = croisement d1 × d2
    res["point_centre"] = c
    cc = tuple(int(v) for v in np.round(c * 16))                                         # coordonnées × 16 (précision 1/16 px)
    cv2.circle(out, cc, int(5 * ep * 16), (0, 0, 0), -1, cv2.LINE_AA, shift=4)            # bord noir
    cv2.circle(out, cc, int(4 * ep * 16), (0, 0, 255), -1, cv2.LINE_AA, shift=4)          # point rouge
    return out


def vue_operateur(res):
    """
    PAGE OPÉRATEUR : image caméra SANS les autres dessins, avec seulement la LIGNE DE COUPE (blanc, bord noir)
    et la ZONE DE COUPE (cadre cyan), recadrée autour de la coupe. Même méthode que le reste (Otsu classique) :
    on réutilise les résultats de analyser(). Renvoie None si la coupe n'est pas trouvée.
    """
    R, B, O, Z = res.get("R"), res.get("B"), res.get("O"), res.get("Z")
    Cp = (O or {}).get("coupe")
    if R is None or B is None or Cp is None or Z is None:
        return None                                                    # pas de coupe → rien à montrer
    out = res["img"].copy()                                            # image caméra brute (sans dessins)
    ep = max(2, int(round(out.shape[1] / TUILE_W * 2)))                # même épaisseur de trait que vue_camera
    m = Z["dans"]
    hz, bz = Z["haut_xy"][m], Z["bas_xy"][m]                           # bords mesurés tous les 0,01 mm
    cadre = vers_image(R, np.vstack([hz, bz[::-1]]))                   # rectangle de la zone, en pixels image
    ligne(out, cadre, (255, 255, 0), max(1, ep // 2) + 1, ferme=True)  # ZONE DE COUPE (cyan)
    T_, B_c = vers_image(R, [Cp["T"], Cp["B"]])                        # 2 bouts de la ligne de coupe
    cv2.line(out, tuple(int(v) for v in np.round(T_)), tuple(int(v) for v in np.round(B_c)), (0, 0, 0), ep + 3, cv2.LINE_AA)
    ligne(out, [T_, B_c], (255, 255, 255), ep)                         # LIGNE DE COUPE (blanc, bord noir)
    pts = np.vstack([cadre, [T_, B_c]])                                # tout ce qu'il faut voir
    marge = OP_MARGE * float(B["D0"])                                  # marge = 1,2 diamètre de tige
    x0, y0 = np.floor(pts.min(axis=0) - marge).astype(int)
    x1, y1 = np.ceil(pts.max(axis=0) + marge).astype(int)
    hh, ww = out.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ww, x1), min(hh, y1)  # on reste dans l'image
    if x1 - x0 < 20 or y1 - y0 < 20:
        return None
    crop = out[y0:y1, x0:x1]
    if crop.shape[1] > OP_LARGEUR_MAX:                                 # réduite si trop large (moins d'octets)
        f = OP_LARGEUR_MAX / crop.shape[1]
        crop = cv2.resize(crop, (OP_LARGEUR_MAX, int(crop.shape[0] * f)), interpolation=cv2.INTER_AREA)
    return crop


def categorie_oblong(res):
    """
    CATÉGORIE de l'oblong (1 à 5) selon sa forme : allongement r = d1 / d2 (voir CATEGORIES en haut).
    Renvoie {"num": 1..5, "nom": "...", "rapport": r}, ou None si pas d'oblong (pas de branche / nœud non trouvé).
    """
    O = (res or {}).get("O")
    if not O or not O.get("d1") or not O.get("d2"):
        return None
    d1, d2 = float(O["d1"]["px"]), float(O["d2"]["px"])               # en pixels : le rapport n'a pas d'unité
    if not (np.isfinite(d1) and np.isfinite(d2)) or d2 <= 0:
        return None
    r = max(d1, d2) / min(d1, d2)                                      # ≥ 1 (grand / petit)
    for num, (borne, nom) in enumerate(CATEGORIES, start=1):
        if r < borne:
            return {"num": num, "nom": nom, "rapport": round(r, 3)}
    return None


def score_bois(img):
    """
    CAMÉRA 2, méthode "bois" (Tesnim 22/12) : CARTE « c'est du bois coupé » (float, 0 = non), pixel par pixel.
    Le bois coupé est CLAIR et un peu JAUNE ; la table, le fond, l'écorce, la peau et les tracés verts ne le sont pas.
    Tout est RELATIF à la scène (médianes de l'image) → la même méthode marche si l'éclairage change.
    """
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    L, a, b = lab[..., 0], lab[..., 1] - 128.0, lab[..., 2] - 128.0  # L = clarté, a = vert→rouge, b = bleu→jaune
    jaune = np.clip(b - np.median(b), 0, CAM2_JAUNE_MAX)             # plus jaune que la scène (plafonné)
    teinte = np.clip(np.abs(a - np.median(a)) - 8, 0, None)          # trop rouge (peau) ou trop vert : pas du bois
    Lm, L99 = float(np.median(L)), float(np.percentile(L, 99.5))
    clair = np.clip((L - Lm) / max(L99 - Lm, 1.0), 0, 1)              # plus clair que la scène (bois blanc)
    Ln = np.clip(L / max(L99, 1.0), 0, 1)                             # clarté relative : l'écorce sombre → ~0
    return np.clip(jaune + 8.0 * clair - 2.0 * teinte, 0, None) * Ln ** 3


def _face_bois(img, k=4):
    """
    Méthode "bois" : trouve la FACE COUPÉE dans la carte score_bois, en 1/4 de taille (rapide).
    On essaie 7 seuils ; chaque forme reçoit une note = NETTETÉ de son contour (la face a un bord net partout :
    bois clair / écorce sombre) × ressemblance à une ellipse (remplissage, convexité) ; formes très allongées
    ou collées au bord de l'image pénalisées. Renvoie (masque plein taille, contour plein taille) ou (None, None).
    """
    H, W = img.shape[:2]
    sp = cv2.resize(score_bois(img), (W // k, H // k), interpolation=cv2.INTER_AREA)
    u8 = np.clip(sp / max(float(np.percentile(sp, 99.7)), 1e-6) * 255, 0, 255).astype(np.uint8)
    gris = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (W // k, H // k), interpolation=cv2.INTER_AREA)
    gris = cv2.GaussianBlur(gris.astype(np.float32), (0, 0), 1.0)
    gm = np.hypot(cv2.Sobel(gris, cv2.CV_32F, 1, 0), cv2.Sobel(gris, cv2.CV_32F, 0, 1))   # force des bords
    gm = cv2.dilate(gm, np.ones((3, 3), np.uint8))                    # tolère 1 px d'écart contour / bord
    e5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    e3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    a_min = AIRE_MIN / (k * k)                                        # même aire mini que l'ancienne méthode
    meilleur, note_max = None, 0.0
    for t in (40, 60, 85, 110, 140, 170, 200):                        # plusieurs seuils : pas de seuil unique à régler
        m = cv2.morphologyEx((u8 >= t).astype(np.uint8) * 255, cv2.MORPH_CLOSE, e5)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, e3)
        for c in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
            A = cv2.contourArea(c)
            if A < a_min or len(c) < 8:
                continue
            (_, _), (w, h), _ = cv2.fitEllipse(c)
            Ae = math.pi * w * h / 4.0
            rempl = A / Ae if Ae > 0 else 0.0                         # 1 = remplit exactement son ellipse
            sol = A / max(cv2.contourArea(cv2.convexHull(c)), 1.0)    # 1 = convexe (pas de fuite)
            allong = max(w, h) / max(min(w, h), 1.0)
            x, y, ww, hh = cv2.boundingRect(c)
            au_bord = x <= 1 or y <= 1 or x + ww >= m.shape[1] - 1 or y + hh >= m.shape[0] - 1
            pts = c.reshape(-1, 2)
            nette = float(np.median(gm[pts[:, 1], pts[:, 0]]))       # netteté médiane le long du contour
            note = (nette * min(rempl, 1.0 / max(rempl, 1e-6)) ** 2 * sol ** 3
                    * (1.0 if allong < 3 else 0.2) * (0.15 if au_bord else 1.0))
            if note > note_max:
                meilleur, note_max = c, note
    if meilleur is None:
        return None, None
    c = (meilleur * k + k // 2).astype(np.int32)                      # retour en pixels pleine taille
    masque = np.zeros((H, W), np.uint8)
    cv2.drawContours(masque, [c], -1, 255, -1)
    return masque, c


def segmenter_face(img, P=None):
    """
    CAMÉRA 2 : SEGMENTATION de la face coupée.
      "bois" (défaut) : couleur du bois coupé + forme d'ellipse (_face_bois) ;
      autres : même OTSU CLASSIQUE que la caméra 1 (flou 21×21 → seuil d'Otsu → nettoyage 7×7 → plus grosse forme
               REMPLIE), sur une image choisie par CAM2_OBJET (voir en haut).
    Renvoie (masque rempli, contour extérieur) ou (None, None).
    """
    if CAM2_OBJET == "bois":
        return _face_bois(img)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    if CAM2_OBJET == "sombre":
        e = 255.0 - g                                                 # face plus sombre que le fond
    elif CAM2_OBJET == "clair":
        e = g                                                         # face plus claire que le fond
    else:                                                             # "auto" : écart au fond, dans les 2 sens
        b = 8                                                         # bande de 8 px sur les 4 bords = le FOND
        fond = float(np.median(np.concatenate([g[:b].ravel(), g[-b:].ravel(), g[:, :b].ravel(), g[:, -b:].ravel()])))
        e = np.abs(g - fond)                                          # 0 = fond, grand = face (claire ou sombre)
    return segmenter(e, 0.0, P)


def _rayon_ellipse(e, cx, cy, th):
    """Distance, depuis (cx, cy) et dans chaque direction th, jusqu'à l'ellipse e = ((ex, ey), (w, h), angle°)."""
    (ex, ey), (w, h), ang = e
    t = math.radians(ang)
    C, S = math.cos(t), math.sin(t)
    ue, ve = np.cos(th) * C + np.sin(th) * S, -np.cos(th) * S + np.sin(th) * C   # direction dans le repère ellipse
    u0, v0 = (cx - ex) * C + (cy - ey) * S, -(cx - ex) * S + (cy - ey) * C          # départ dans le repère ellipse
    A = (ue / (w / 2)) ** 2 + (ve / (h / 2)) ** 2
    B = 2 * (u0 * ue / (w / 2) ** 2 + v0 * ve / (h / 2) ** 2)
    Cc = (u0 / (w / 2)) ** 2 + (v0 / (h / 2)) ** 2 - 1
    return (-B + np.sqrt(np.maximum(B * B - 4 * A * Cc, 0))) / (2 * A)   # racine positive


def _ellipse_robuste(x, y, tours=4):
    """Ellipse ajustée aux points (x, y) en ignorant les points aberrants (reflet, ombre, bout d'écorce)."""
    ok = np.ones(len(x), bool)
    e = None
    for _ in range(tours):
        if ok.sum() < 6:
            break
        e = cv2.fitEllipse(np.column_stack([x[ok], y[ok]]).astype(np.float32))
        (cx, cy), (w, h), ang = e
        t = math.radians(ang)
        u = (x - cx) * math.cos(t) + (y - cy) * math.sin(t)
        v = -(x - cx) * math.sin(t) + (y - cy) * math.cos(t)
        res = np.abs(np.sqrt((u / (w / 2)) ** 2 + (v / (h / 2)) ** 2) - 1)   # 0 = sur l'ellipse
        ok = res < max(3 * float(np.median(res[ok])), 0.04)           # garde les points proches
    return e


def _bord_bois(img, c, n):
    """
    Méthode "bois" : BORD SUB-PIXEL de la face sur la carte score_bois (bois = haut, dehors = bas).
    Sur n rayons depuis le centre, de 0,6 à 1,7 × le rayon du contour guide (tous les ~0,25 % du rayon) :
        bord = plus forte DESCENTE bois → dehors ; position = point à 50 % entre bois et dehors (interpolé) ;
    puis ellipse robuste : un rayon raté ou à plus de CAM2_ECART_ELLIPSE de l'ellipse (reflet sur la table,
    ombre, écorce) prend la valeur de l'ellipse. 2 passes (la 2e repart du centre et du bord de la 1re).
    """
    g = cv2.GaussianBlur(score_bois(img), (0, 0), 1.2)                # carte bois, bruit enlevé
    mo = cv2.moments(c)
    if mo["m00"] <= 0:
        return None
    cx, cy = mo["m10"] / mo["m00"], mo["m01"] / mo["m00"]
    pts = c.reshape(-1, 2).astype(np.float64)
    ang = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)
    o = np.argsort(ang)
    th = np.linspace(-math.pi, math.pi, n, endpoint=False)
    r_g = np.interp(th, ang[o], np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)[o], period=2 * math.pi)   # rayon guide
    f = np.linspace(0.6, 1.7, 441)                                    # positions relatives le long du rayon
    for _ in range(2):
        R = r_g[:, None] * f[None, :]
        X = (cx + R * np.cos(th)[:, None]).astype(np.float32)
        Y = (cy + R * np.sin(th)[:, None]).astype(np.float32)
        P = cv2.remap(g, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        haut = np.percentile(P[:, :80], 60, axis=1)                   # niveau BOIS (début du rayon)
        bas = np.percentile(P[:, -80:], 20, axis=1)                   # niveau DEHORS (fin du rayon)
        seuil_c = 0.25 * float(np.median(haut))                      # contraste mini bois / dehors
        dP = np.diff(P, axis=1)
        r_b = np.full(n, np.nan)
        for i in range(n):
            if haut[i] - bas[i] < seuil_c:
                continue                                              # pas de contraste : rayon raté
            mi = 0.5 * (haut[i] + bas[i])                             # niveau 50 %
            p = P[i]
            j = int(np.argmin(dP[i, 40:-40])) + 40                    # plus forte descente = le bord
            jj = j
            while jj > 0 and p[jj] < mi:                              # recule jusqu'au dernier point ≥ 50 %
                jj -= 1
            while jj < len(p) - 2 and p[jj + 1] >= mi:
                jj += 1
            if abs(jj - j) > 40:
                jj = j                                                # 50 % trop loin de la descente : on garde la descente
            t = min(max((p[jj] - mi) / max(p[jj] - p[jj + 1], 1e-9), 0.0), 1.0)   # sub-pixel entre jj et jj + 1
            r_b[i] = R[i, jj] + t * (R[i, 1] - R[i, 0])
        ok = np.isfinite(r_b)
        if ok.sum() < 0.5 * n:
            return None                                               # plus de la moitié ratée : pas fiable
        xs, ys = cx + r_b * np.cos(th), cy + r_b * np.sin(th)
        e = _ellipse_robuste(xs[ok], ys[ok])
        if e is None:
            return None
        r_e = _rayon_ellipse(e, cx, cy, th)
        mauvais = ~ok
        if CAM2_ECART_ELLIPSE > 0:
            mauvais |= np.abs(r_b - r_e) > CAM2_ECART_ELLIPSE * r_e  # reflet / ombre / écorce
        r_b = np.where(mauvais, r_e, r_b)
        xs, ys = cx + r_b * np.cos(th), cy + r_b * np.sin(th)
        cx, cy = e[0]                                                 # 2e passe : depuis le centre de l'ellipse
        ang = np.arctan2(ys - cy, xs - cx)
        o = np.argsort(ang)
        r_g = np.interp(th, ang[o], np.hypot(xs - cx, ys - cy)[o], period=2 * math.pi)
    return cx, cy, th, r_g


def bord_face_subpixel(img, c, n=CAM2_RAYONS):
    """
    BORD SUB-PIXEL de la face (comme la caméra 1 : « bord = moitié entre le FOND et la BRANCHE ») :
    le contour Otsu (fait sur une image floutée 21×21, donc un peu décalé) sert seulement de GUIDE.
    Sur n rayons partant du centre de la face, on lit l'image NON floutée (interpolation bilinéaire, tous les
    0,1 px) de part et d'autre du bord guide :
        fond  = médiane juste à l'extérieur (de +6 à +20 px) ;
        objet = ÉCORCE : médiane de 2 à 6 px à l'intérieur du 1er vrai changement (en venant de l'extérieur) —
                pas le bois clair plus loin, qui fausserait la moitié ;
        bord  = point, en venant de l'extérieur, où l'écart au fond atteint 50 % de (écorce − fond),
                position interpolée entre 2 échantillons (sub-pixel).
    Renvoie les points du bord (n × 2, pixels image, float) ou None.
    """
    if CAM2_OBJET == "bois":                                          # nouvelle méthode (Tesnim 22/12)
        res = _bord_bois(img, c, n)
        if res is None:
            return None
        cx, cy, th, r_b = res
        return _lisser_cam2(cx, cy, th, r_b)
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 0.8)   # bruit seulement
    mo = cv2.moments(c)
    if mo["m00"] <= 0:
        return None
    cx, cy = mo["m10"] / mo["m00"], mo["m01"] / mo["m00"]             # centre de gravité de la face
    pts = c.reshape(-1, 2).astype(np.float64)
    ang_c = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)                # angle de chaque point du contour guide
    r_c = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    o = np.argsort(ang_c)
    th = np.linspace(-math.pi, math.pi, n, endpoint=False)
    r_g = np.interp(th, ang_c[o], r_c[o], period=2 * math.pi)        # rayon du bord GUIDE dans chaque direction
    d = np.arange(-20.0, 20.0001, 0.1)                                # positions autour du bord guide (px)
    R = r_g[:, None] + d[None, :]
    X = (cx + R * np.cos(th)[:, None]).astype(np.float32)
    Y = (cy + R * np.sin(th)[:, None]).astype(np.float32)
    prof = cv2.remap(g, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)   # profils (n × len(d))
    fond = np.median(prof[:, d >= 6], axis=1)                         # niveau du fond, rayon par rayon
    ecart_f = np.abs(prof - fond[:, None])                            # écart au fond
    r_b = np.full(n, np.nan)
    for i in range(n):
        e = ecart_f[i]
        M = float(e[d <= 0].max())                                    # plus grand écart à l'intérieur
        if M < CONTRASTE_MIN:
            continue                                                  # pas assez de contraste : rayon ignoré
        j0 = np.nonzero(e[::-1] >= 0.25 * M)[0]                       # 1er vrai changement en venant de l'EXTÉRIEUR
        if len(j0) == 0:
            continue
        j0 = len(e) - 1 - j0[0]
        objet = float(np.median(prof[i, max(0, j0 - 60):max(1, j0 - 20)]))   # ÉCORCE : 2 à 6 px à l'intérieur du bord
        h = abs(objet - fond[i])
        if h < CONTRASTE_MIN:
            continue
        en = np.abs(prof[i] - fond[i]) / h                            # 0 = fond, 1 = écorce
        j = np.nonzero(en[: j0 + 21][::-1] >= 0.5)[0]                 # dernier point ≥ 50 % près du bord (vers l'extérieur)
        if len(j) == 0:
            continue
        j = j0 + 20 - j[0]
        if j + 1 >= len(en):
            continue
        t = (en[j] - 0.5) / max(en[j] - en[j + 1], 1e-9)              # interpolation entre j et j + 1 (sub-pixel)
        r_b[i] = R[i, j] + t * 0.1
    ok = np.isfinite(r_b)
    if ok.sum() < 0.8 * n:
        return None                                                   # trop de rayons ratés : bord pas fiable
    r_b = np.where(ok, r_b, np.interp(th, th[ok], r_b[ok], period=2 * math.pi))   # trous bouchés
    return _lisser_cam2(cx, cy, th, r_b)


def _lisser_cam2(cx, cy, th, r_b):
    """Bord en points (n × 2) ; lissé si demandé (touche %)."""
    if REGLAGE.get("lisse2"):                                         # BRUIT / LISSÉ caméra 2 (touche %, Tesnim 21/12)
        k = max(1, int(LISSE2_RAYONS)) | 1                            # nombre impair de rayons
        r_b = np.convolve(np.concatenate([r_b[-(k // 2):], r_b, r_b[:k // 2]]),   # bouclé : le bord est fermé
                          np.ones(k) / k, mode="valid")               # moyenne glissante → même nombre de rayons
    return np.column_stack([cx + r_b * np.cos(th), cy + r_b * np.sin(th)])


def mesure_cam2(img, calib2):
    """
    CAMÉRA 2, en face de la FACE COUPÉE (l'oblong) : CONTOUR EXTÉRIEUR → mesures de la face RÉELLE.
      • surface   = aire à l'intérieur du contour extérieur (px² → mm² : × a²) ;
      • petit D = largeur MINIMALE de la face (pied à coulisse sur 360 directions, tous les 0,5°) ;
        grand D  = longueur de la face perpendiculairement au petit D (les 2 axes de l'oblong) ;
      • surface oblong = L × H − (4 − π) × r²  (r = H / 2 : bouts arrondis), même formule que surface_oblong() ;
      • D équivalent = diamètre du disque de même surface (sert à la calibration avec un disque étalon).
    Le bord mesuré est SUB-PIXEL (bord_face_subpixel) ; le contour Otsu ne sert que de guide.
    Renvoie {"ok", "msg", "S", "G", "P", "S_oblong", "D_eq_px", "img", "contour", dessins…} (mm si calibrée, sinon px).
    """
    img = calib2.corriger(img)                                        # distorsion (si calibration damier)
    out = {"ok": False, "msg": "", "img": img, "contour": None}
    P_ = {}
    masque, c = segmenter_face(img, P_)
    out["contour"] = c
    if masque is None:
        out["msg"] = "Camera 2 : aucune face coupee"
        return out
    bord = bord_face_subpixel(img, c)                                 # BORD SUB-PIXEL (le contour Otsu = guide)
    if bord is None:
        out["msg"] = "Camera 2 : bord de la face pas assez net"
        return out
    out["bord"] = bord
    x_, y_ = bord[:, 0], bord[:, 1]
    S_px = 0.5 * abs(float(np.dot(x_, np.roll(y_, -1)) - np.dot(y_, np.roll(x_, -1))))   # surface (formule du lacet)
    # PIED À COULISSE sur 360 directions (tous les 0,5°) : largeur de la face entre 2 mâchoires parallèles
    a_ = np.radians(np.arange(0.0, 180.0, 0.5))
    proj = bord @ np.vstack([np.cos(a_), np.sin(a_)])                 # position de chaque point du bord, par direction
    larg = proj.max(axis=0) - proj.min(axis=0)                        # largeur dans chaque direction (px)
    iP = int(np.argmin(larg))                                         # petit diamètre = largeur MINIMALE
    P_px = float(larg[iP])
    v = np.array([math.cos(a_[iP]), math.sin(a_[iP])])                # direction du petit diamètre
    u = np.array([-v[1], v[0]])                                       # grand axe = perpendiculaire
    pu = bord @ u
    G_px = float(pu.max() - pu.min())                                 # grand diamètre = longueur selon cet axe
    pv = bord @ v
    ctr = 0.5 * (pu.max() + pu.min()) * u + 0.5 * (pv.max() + pv.min()) * v    # centre de l'oblong
    if P_px < 5:
        out["msg"] = "Camera 2 : face trop petite"
        return out
    k = calib2.vl(1.0)                                                # mm par pixel (1 si pas calibrée)
    G, Pm = float(calib2.vd(G_px)), float(calib2.vd(P_px))           # diamètres : a·px + b (comme la caméra 1)
    r = 0.5 * Pm
    out.update(ok=True, S=S_px * k * k, G=G, P=Pm, S_oblong=G * Pm - (4 - math.pi) * r * r,
               D_eq_px=2.0 * math.sqrt(S_px / math.pi), G_px=G_px, P_px=P_px, centre=tuple(ctr),
               g1=tuple(ctr - 0.5 * G_px * u), g2=tuple(ctr + 0.5 * G_px * u),          # grand diamètre (violet)
               p1=tuple(ctr - 0.5 * P_px * v), p2=tuple(ctr + 0.5 * P_px * v),          # petit diamètre (bleu)
               oblong=contour_stade(ctr, u, v, G_px, P_px),
               # détails pour la MAINTENANCE (Tesnim 22/12) : angles des 2 axes (° image, 0 = horizontal, sens
               # horaire car y vers le bas) et largeur de la face dans chaque direction (pied à coulisse, tous les 0,5°)
               angle_G=float(math.degrees(math.atan2(u[1], u[0])) % 180.0),
               angle_P=float(math.degrees(a_[iP]) % 180.0),
               larg_angles=np.degrees(a_), larg=np.asarray(calib2.vd(larg), float))
    return out


def contour_stade(ctr, u, v, L, H, n=24):
    """Contour de l'OBLONG (rectangle L × H aux 2 bouts arrondis de rayon H / 2), en pixels image."""
    r, a = 0.5 * H, max(0.5 * L - 0.5 * H, 0.0)                       # rayon des bouts, demi-longueur de la partie droite
    pts = []
    for sgn in (1, -1):                                               # bout droit puis bout gauche (demi-cercles)
        for t in np.linspace(-math.pi / 2, math.pi / 2, n):
            pts.append(ctr + sgn * (a + r * math.cos(t)) * u + sgn * r * math.sin(t) * v)
    return np.array(pts)


def vue_cam2(m):
    """
    Image caméra 2 : CONTOUR EXTÉRIEUR de la segmentation (vert), OBLONG (jaune), grand diamètre (violet),
    petit diamètre (bleu), centre (rouge) — mêmes couleurs que la caméra 1. Sans texte.
    """
    out = m["img"].copy()
    ep = max(2, int(round(out.shape[1] / TUILE_W * 2)))
    if m.get("bord") is not None:
        ligne(out, m["bord"], (0, 255, 0), ep, ferme=True)                       # contour extérieur sub-pixel (vert)
    elif m.get("contour") is not None:
        cv2.drawContours(out, [m["contour"]], -1, (0, 255, 0), ep, cv2.LINE_AA)   # contour de la segmentation (vert)
    if m.get("ok"):
        ligne(out, m["oblong"], (0, 215, 255), max(1, ep // 2), ferme=True)       # oblong (jaune)
        ligne(out, [m["g1"], m["g2"]], (255, 0, 255), ep)                         # grand diamètre (violet)
        ligne(out, [m["p1"], m["p2"]], (255, 120, 0), ep)                         # petit diamètre (bleu)
        cx, cy = (int(round(x)) for x in m["centre"])
        cv2.circle(out, (cx, cy), ep + 2, (0, 0, 255), -1, cv2.LINE_AA)          # centre (rouge)
    return out


def tableau_court(v, dec):
    """Tableau numpy → liste de nombres arrondis (NaN → None), pour le JSON envoyé à l'IHM."""
    return [None if not math.isfinite(float(x)) else round(float(x), dec) for x in np.asarray(v, float)]


def reduire(img, largeur=OP_LARGEUR_MAX):
    """Image réduite à « largeur » pixels au plus (moins d'octets à envoyer à l'IHM)."""
    if img is None or img.shape[1] <= largeur:
        return img
    f = largeur / img.shape[1]
    return cv2.resize(img, (largeur, int(img.shape[0] * f)), interpolation=cv2.INTER_AREA)


class Registre:
    """
    ENREGISTREMENT AUTOMATIQUE des branches (sans touche) :
      • 1 fichier CSV par SESSION : csv/session_AAAA-MM-JJ_HH-MM-SS.csv (nouveau fichier à chaque lancement) ;
      • 1 LIGNE par BRANCHE, écrite dès que la branche est STABLE (anti-vibration terminée = image figée) ;
      • l'image (dessins de la coupe) va dans image/ ; la colonne « image » du CSV donne son chemin ;
      • colonnes : date_heure ; mesures ; categorie ; image.
    Une branche n'est enregistrée qu'UNE fois : il faut qu'elle sorte du champ (N_VIDE_NOUVELLE images sans
    branche) pour que la suivante soit comptée comme une nouvelle branche.
    """
    # (nom de colonne dans le CSV, nom dans donnees_mesure) : les « autres données »
    COLONNES = [("unite", "unite"), ("diametre_tige", "diametre_tige"), ("renflement_pct", "renflement_pct"),
                ("d1_grand_diametre", "d1_grand_diametre"), ("d2_petit_diametre", "d2_petit_diametre"),
                ("oblong_surface", "oblong_surface"), ("face_grand_D", "face_grand_D"),
                ("face_petit_D", "face_petit_D"), ("face_surface", "face_surface"),
                ("angle_perigee_deg", "angle_perigee_deg"), ("angle_coupe_deg", "angle_coupe_deg"),
                ("zone_D_moyen", "zone_D_moyen"), ("bords_valides_pct", "bords_valides_pct")]

    def __init__(self, dossier_script):
        self.debut = time.strftime("%Y-%m-%d_%H-%M-%S")               # nom de la session = heure de lancement
        self.d_csv = os.path.join(dossier_script, DOSSIER_CSV)
        self.d_img = os.path.join(dossier_script, DOSSIER_IMAGE)
        self.fichier = os.path.join(self.d_csv, f"session_{self.debut}.csv")
        self.n = 0                                                    # branches enregistrées dans cette session
        self.arme = True                                              # True = prêt à enregistrer la prochaine branche
        self.vide = 0                                                 # images sans branche d'affilée
        self.en_cours = None                                          # branche vue par la caméra 1, pas encore écrite

    def voir(self, res, stable, calib, src, stab_txt, dessin):
        """Appelé à CHAQUE image. Enregistre la branche si elle est nouvelle et stable. Renvoie True si enregistrée."""
        cat = categorie_oblong(res)
        if cat is None:                                               # pas de branche (ou nœud non trouvé)
            self.vide += 1
            if self.vide >= N_VIDE_NOUVELLE:
                self.arme = True                                      # la branche est partie → prêt pour la suivante
            return False
        self.vide = 0
        if not (self.arme and stable and res.get("ok")):
            return False                                              # déjà enregistrée, ou pas encore stable
        self.ecrire(res, cat, calib, src, stab_txt, dessin)
        self.arme = False                                             # cette branche est faite
        return True

    def ecrire(self, res, cat, calib, src, stab_txt, dessin):
        """Tesnim 23/12 : rien n'est écrit ici. La branche (mesures + image caméra 1 dessinée, prise quand l'anti-vibration
        a 30 images stables) est GARDÉE ; ecrire_branche() écrit tout (CSV + 2 images) à la FIN de la branche."""
        self.n += 1
        self.en_cours = {"res_d": dict(donnees_mesure(res, calib, self.n, src, stab_txt)), "cat": cat,
                         "dessin": dessin.copy(), "heure": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "brute": res.get("img").copy() if (SAUVER_BRUTE_CAM1 and res.get("img") is not None) else None}
        print(f"Branche vue par la caméra 1 (image stable gardée) : catégorie {cat['num']} ({cat['nom']}, "
              f"d1/d2 = {cat['rapport']:.2f}) → écrite à la fin de la branche")

    def ecrire_ancien(self, res, cat, calib, src, stab_txt, dessin):
        """Ancienne écriture immédiate (1 ligne dès la branche stable) — plus utilisée."""
        os.makedirs(self.d_csv, exist_ok=True)
        os.makedirs(self.d_img, exist_ok=True)
        self.n += 1
        nom_img = f"session_{self.debut}_branche_{self.n:03d}.jpg"
        cv2.imwrite(os.path.join(self.d_img, nom_img), dessin, [cv2.IMWRITE_JPEG_QUALITY, 92])   # image (≈ 300 ko)
        d = dict(donnees_mesure(res, calib, self.n, src, stab_txt))   # toutes les mesures, par nom
        ligne_csv = [time.strftime("%Y-%m-%d %H:%M:%S"), str(self.n)]  # date_heure ; branche
        ligne_csv += [valeur_csv(d.get(cle)) for _, cle in self.COLONNES]
        ligne_csv += [valeur_csv(cat["rapport"]), f"{cat['num']} - {cat['nom']}",   # rapport d1/d2 ; categorie
                      f"{DOSSIER_IMAGE}/{nom_img}"]                   # image (chemin relatif au script)
        nouveau = not os.path.exists(self.fichier)
        with open(self.fichier, "a", encoding="utf-8-sig" if nouveau else "utf-8", newline="") as f:
            if nouveau:                                               # 1re branche : on écrit les titres
                f.write(";".join(["date_heure", "branche"] + [c for c, _ in self.COLONNES]
                                 + ["rapport_d1_d2", "categorie", "image"]) + "\n")
            f.write(";".join(ligne_csv) + "\n")                       # écrit tout de suite : rien n'est perdu
        print(f"Branche {self.n} enregistrée : catégorie {cat['num']} ({cat['nom']}, d1/d2 = {cat['rapport']:.2f})"
              f" → {self.fichier}")


def ecrire_branche(registre, comparateur, numero, calib1_ok):
    """
    FIN DE LA BRANCHE (Tesnim 23/12) : appelé quand main.py a desserré le mandrin.
      • csv/session_<date>_<heure>.csv : UNE ligne par branche, toutes les informations (caméra 1 + caméra 2 + écarts) ;
      • image/ : 2 images seulement —
          …_branche_NNN_cam1.jpg : caméra 1 au moment où l'anti-vibration (30 images) est stable, avec tous les dessins
                                   de la MAINTENANCE (oblong, périgée, coupe, d1 / d2…) ;
          …_branche_NNN_cam2.jpg : caméra 2 stable, avec les 2 diamètres (grand D violet, petit D bleu) écrits dessus.
    Puis tout est effacé (IHM vide pour la branche suivante). Renvoie le chemin du CSV (ou None si rien à écrire).
    """
    b1, d2 = registre.en_cours, comparateur.dernier
    if b1 is None and comparateur.image_cam2 is None:
        return None
    os.makedirs(registre.d_csv, exist_ok=True)
    os.makedirs(registre.d_img, exist_ok=True)
    base = f"session_{registre.debut}_branche_{int(numero):03d}"
    img1 = img2 = ""
    if b1 is not None:
        img1 = f"{DOSSIER_IMAGE}/{base}_cam1.jpg"
        cv2.imwrite(os.path.join(registre.d_img, f"{base}_cam1.jpg"), b1["dessin"], [cv2.IMWRITE_JPEG_QUALITY, 92])
    if comparateur.image_cam2 is not None:
        i2 = comparateur.image_cam2.copy()
        m2 = comparateur.mesure_cam2 or {}
        u2 = "mm" if m2.get("calibre") else "px"
        h = max(30, i2.shape[0] // 22)                                # texte lisible quelle que soit la taille
        for k, (txt, coul) in enumerate(((f"grand D = {m2.get('G') or 0:.3f} {u2}", (255, 0, 255)),
                                         (f"petit D = {m2.get('P') or 0:.3f} {u2}", (255, 120, 0)))):
            org = (h // 2, int(h * (1.3 + 1.2 * k)))
            cv2.putText(i2, txt, org, cv2.FONT_HERSHEY_SIMPLEX, h / 30, (0, 0, 0), max(2, h // 6), cv2.LINE_AA)
            cv2.putText(i2, txt, org, cv2.FONT_HERSHEY_SIMPLEX, h / 30, coul, max(1, h // 12), cv2.LINE_AA)
        img2 = f"{DOSSIER_IMAGE}/{base}_cam2.jpg"
        cv2.imwrite(os.path.join(registre.d_img, f"{base}_cam2.jpg"), i2, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if b1 is not None and b1.get("brute") is not None:              # diagnostic (SAUVER_BRUTE_CAM1) : image SANS dessin
        d_b = os.path.join(os.path.dirname(registre.d_img), "image_brute")
        os.makedirs(d_b, exist_ok=True)
        cv2.imwrite(os.path.join(d_b, f"{base}_cam1_brute.png"), b1["brute"])
    d1 = (b1 or {}).get("res_d") or {}
    cat1 = (b1 or {}).get("cat")
    f1, f2 = (d2 or {}).get("cam1") or {}, (d2 or {}).get("cam2") or {}
    txt = lambda c: f"{c['code']} ({c['nom']})" if c else ""
    titres = (["date_heure", "session", "branche", "heure_camera1"] + [c for c, _ in Registre.COLONNES]
              + ["rapport_d1_d2", "categorie_oblong_cam1", "categorie_diametre_cam1",
                 "surface_cam2", "grand_D_cam2", "petit_D_cam2", "categorie_cam2", "unite_cam2",
                 "ecart_surface_pct", "ecart_grand_D_mm", "ecart_petit_D_mm", "meme_categorie", "ecart_classes",
                 "pres_d_une_limite", "image_cam1", "image_cam2"])
    ligne = ([time.strftime("%Y-%m-%d %H:%M:%S"), registre.debut, str(numero), (b1 or {}).get("heure", "")]
             + [valeur_csv(d1.get(cle)) for _, cle in Registre.COLONNES]
             + [valeur_csv(cat1["rapport"]) if cat1 else "", f"{cat1['num']} - {cat1['nom']}" if cat1 else "",
                txt(f1.get("cat")),
                valeur_csv(f2.get("S")), valeur_csv(f2.get("G")), valeur_csv(f2.get("P")), txt(f2.get("cat")),
                (d2 or {}).get("unite2", ""),
                valeur_csv((d2 or {}).get("ecart_S_pct")), valeur_csv((d2 or {}).get("ecart_G")),
                valeur_csv((d2 or {}).get("ecart_P")),
                "" if (d2 or {}).get("identique") is None else ("oui" if d2["identique"] else "non"),
                "" if (d2 or {}).get("ecart_classes") is None else str(d2["ecart_classes"]),
                "oui" if (d2 or {}).get("limite") else "non", img1, img2])
    nouveau = not os.path.exists(registre.fichier)
    with open(registre.fichier, "a", encoding="utf-8-sig" if nouveau else "utf-8", newline="") as f:
        if nouveau:
            f.write(";".join(titres) + "\n")
        f.write(";".join(ligne) + "\n")                              # écrit tout de suite : rien n'est perdu
    print(f"Branche {numero} ENREGISTRÉE : {registre.fichier}  +  {img1 or '(pas d image cam 1)'}  "
          f"{img2 or '(pas d image cam 2)'}")
    registre.en_cours = None
    comparateur.effacer()
    return registre.fichier


def encart_coupe(res, calib, w=330, h=240):
    """Petit dessin de la face coupée : VRAIE face (beige, à partir des diamètres tous les 0,01 mm) + ellipse (pointillés)."""
    g = np.full((h, w, 3), 255, np.uint8)
    O = res.get("O") or {}
    Cp, Fr = O.get("coupe"), res.get("Fr")
    cv2.rectangle(g, (0, 0), (w - 1, h - 1), (120, 120, 120), 1)
    if Cp is None or Fr is None:
        cv2.putText(g, "Coupe : pas de point de coupe", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 200), 1, cv2.LINE_AA)
        return g
    u = "mm" if calib.ok else "px"
    cx, cy = w // 2, 112
    ech = 150.0 / max(Fr["D_G"], Fr["D_G_ell"], 1e-9)                  # échelle : grand diamètre = 150 px à l'écran
    lam, la = Fr["lam_mm"], Fr["larg_mm"]
    k = la > 0
    haut = np.column_stack([cx + lam[k] * ech, cy - 0.5 * la[k] * ech])
    bas = np.column_stack([cx + lam[k] * ech, cy + 0.5 * la[k] * ech])
    poly = np.round(np.vstack([haut, bas[::-1]]) * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.fillPoly(g, [poly], (150, 200, 235), cv2.LINE_AA, shift=4)                     # VRAIE face (beige)
    cv2.polylines(g, [poly], True, (40, 40, 160), 2, cv2.LINE_AA, shift=4)
    ax_g, ax_p = int(Fr["D_G_ell"] * ech / 2), int(Fr["D_P_ell"] * ech / 2)
    for a0 in range(0, 360, 20):                                                       # ELLIPSE (modèle cylindre) en pointillés
        cv2.ellipse(g, (cx, cy), (ax_g, ax_p), 0, a0, a0 + 10, (0, 0, 0), 1, cv2.LINE_AA)
    T = [f"FACE COUPEE ({Cp['angle']:.0f} deg) - reelle / ellipse",
         f"grand D = {Fr['D_G']:.3f} / {Fr['D_G_ell']:.3f} {u}",
         f"petit D = {Fr['D_P']:.3f} / {Fr['D_P_ell']:.3f} {u}",
         f"S = {Fr['S']:.3f} / {Fr['S_ell']:.3f} {u}2 ({Fr['ecart_S_pct']:+.2f} %)"]
    for i_, t in enumerate(T):
        cv2.putText(g, t, (8, 18 if i_ == 0 else 186 + 16 * (i_ - 1)), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (0, 0, 0), 2 if i_ == 0 else 1, cv2.LINE_AA)
    return g


def vue_masque(res, shape):
    """FENÊTRE 2 : masque noir et blanc (blanc = branche)."""
    m = res.get("masque")
    if m is None:
        m = np.zeros(shape[:2], np.uint8)                             # pas de branche → tout noir
    return cv2.cvtColor(m, cv2.COLOR_GRAY2BGR)


def graduations(vmin, vmax, n=6):
    """Graduations « rondes » (1, 2, 5 × 10ⁿ) entre vmin et vmax."""
    brut = (vmax - vmin) / max(n, 1)
    p10 = 10 ** math.floor(math.log10(max(brut, 1e-9)))
    pas = min((c * p10 for c in (1, 2, 5, 10) if c * p10 >= brut), default=10 * p10)
    return np.arange(math.ceil(vmin / pas) * pas, vmax + 1e-9, pas)


def cadre(g, x0, x1, y0, y1, xmin, xmax, ymin, ymax, nx=6, ny=4):
    """Cadre d'un graphique avec grille et graduations. Renvoie les fonctions X(valeur) et Y(valeur) → pixel."""
    X = lambda v: x0 + (v - xmin) * (x1 - x0) / max(xmax - xmin, 1e-12)
    Y = lambda v: y1 - (v - ymin) * (y1 - y0) / max(ymax - ymin, 1e-12)
    for v in graduations(xmin, xmax, nx):
        cv2.line(g, (int(X(v)), y0), (int(X(v)), y1), (235, 235, 235), 1)
        cv2.putText(g, f"{v:g}", (int(X(v)) - 14, y1 + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 0, 0), 1, cv2.LINE_AA)
    for v in graduations(ymin, ymax, ny):
        cv2.line(g, (x0, int(Y(v))), (x1, int(Y(v))), (235, 235, 235), 1)
        cv2.putText(g, f"{v:.3g}", (4, int(Y(v)) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.rectangle(g, (x0, y0), (x1, y1), (0, 0, 0), 1)
    return X, Y


def bornes(*vals):
    """min et max (avec 8 % de marge) de plusieurs tableaux, en ignorant les NaN."""
    v = np.concatenate([np.ravel(x)[np.isfinite(np.ravel(x))] for x in vals])
    a, b = float(v.min()), float(v.max())
    m = 0.08 * max(b - a, 1e-3)
    return a - m, b + m


def graphique_profil(res, calib, w=TUILE_W, h=TUILE_H):
    """
    FENÊTRE 3, en 2 graphiques :
      (haut) DIAMÈTRE tous les 0,01 mm DANS LE RECTANGLE DE LA COUPE, en fonction de la position dans la zone
             (0 = début du rectangle). Points gris : mesurés ; orange : pont ; bleu : interpolés.
             Pointillés = droite de tendance (pente) ; jaune = périgée.
      (bas)  LARGEUR DE LA FACE COUPÉE le long de la ligne de coupe : réelle (marron) et ellipse (pointillés).
    """
    g = np.full((h, w, 3), 255, np.uint8)
    Z, Fr = res.get("Z"), res.get("Fr")
    if Z is None:
        cv2.putText(g, "Pas de zone de coupe (pas de noeud / point de coupe)", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 0, 200), 2, cv2.LINE_AA)
        return g
    u = "mm" if calib.ok else "px"
    m = Z["dans"]
    pos = calib.vl(Z["l"][m])
    D = calib.vd(lisse_1px(Z["D"], Z["pas_px"])[m] if REGLAGE.get("lisse") else Z["D"][m])
    et = Z["etat"][m]
    # ---------- (haut) diamètre dans la zone
    x0, x1, y0, y1 = 62, w - 18, 62, int(0.52 * h)
    pmax = max(float(pos[-1]), 1e-3)
    dmin, dmax = bornes(D)
    X, Y = cadre(g, x0, x1, y0, y1, 0.0, pmax, dmin, dmax)
    St = stats_zone(Z, calib)
    if St is not None and len(pos) >= 3:                              # tendance (pointillés)
        o_ = St["moy"] - St["pente"] * pos.mean()
        for a_ in np.linspace(0, pmax, 41)[:-1]:
            b_ = a_ + 0.5 * pmax / 40
            cv2.line(g, (int(X(a_)), int(Y(o_ + St["pente"] * a_))), (int(X(b_)), int(Y(o_ + St["pente"] * b_))),
                     (90, 90, 90), 1, cv2.LINE_AA)
    ligne(g, np.column_stack([[X(v) for v in pos], [Y(v) for v in D]]), (0, 0, 0), 1)
    coul = {0: (130, 130, 130), 2: (0, 140, 255), 3: (230, 180, 120)}
    pas_aff = max(1, len(pos) // 600)
    for i_ in range(0, len(pos), pas_aff):
        cv2.circle(g, (int(X(pos[i_])), int(Y(D[i_]))), 1, coul[int(et[i_])], -1, cv2.LINE_AA)
    p_pg = calib.vl(-(Z["l_pg"][m][0] - Z["l"][m][0]))                # position de la périgée dans la zone
    if 0 <= p_pg <= pmax:
        cv2.line(g, (int(X(p_pg)), y0), (int(X(p_pg)), y1), (0, 200, 240), 2)
        cv2.putText(g, "point de coupe", (int(X(p_pg)) + 4, y0 + 13), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 150, 200), 1, cv2.LINE_AA)
    pas_txt = f"{Z['pas_mm']:g} mm" if Z["pas_mm"] else f"{PAS_SANS_CALIB:g} px (pas calibre)"
    cv2.putText(g, f"Diametre ({u}) tous les {pas_txt} dans la ZONE DE COUPE - {'LISSE 1 px' if REGLAGE.get('lisse') else 'BRUT'} (g)",
                (x0, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(g, f"position dans le rectangle ({u})", (x0, y1 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (60, 60, 60), 1, cv2.LINE_AA)
    # ---------- (bas) largeur de la face coupée
    if Fr is None:
        return g
    x0, x1, y0, y1 = 62, w - 18, int(0.52 * h) + 62, h - 34
    lam, la, le = Fr["lam_mm"], Fr["larg_mm"], Fr["larg_ell_mm"]
    lmin, lmax = float(lam[0]), float(lam[-1])
    X, Y = cadre(g, x0, x1, y0, y1, lmin, lmax, 0.0, 1.1 * max(la.max(), le.max(), 1e-6))
    pts = np.column_stack([[X(v) for v in lam], [Y(v) for v in la]])
    ligne(g, pts, (40, 70, 140), 2)                                   # face réelle
    for i_ in range(0, len(lam) - 1, 6):                              # ellipse en pointillés
        cv2.line(g, (int(X(lam[i_])), int(Y(le[i_]))), (int(X(lam[min(i_ + 3, len(lam) - 1)])), int(Y(le[min(i_ + 3, len(lam) - 1)]))),
                 (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(g, f"Largeur de la face coupee ({u}) tous les {pas_txt} : marron = reelle, pointilles = ellipse",
                (x0, y0 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(g, f"position le long de la ligne de coupe ({u}, 0 = milieu)", (x0, h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                (60, 60, 60), 1, cv2.LINE_AA)
    return g


def graphique_otsu(res, w=TUILE_W, h=TUILE_H):
    """
    FENÊTRE 3 : histogramme de l'« écart de couleur au fond » (0 = fond, grand = branche), hauteur en échelle log.
    Otsu choisit le seuil (rouge) qui sépare le mieux les 2 bosses : fond (à gauche) et branche (à droite).
    Le seuil bas (orange) récupère les parties pâles de la branche (bleu clair).
    """
    g = np.full((h, w, 3), 255, np.uint8)
    P = res.get("P", {})
    hist = P.get("histo")
    if hist is None:
        return g
    x0, x1, y0, y1 = 60, w - 20, 80, h - 60                          # zone du tracé
    hl = np.log10(hist.astype(float) + 1)                             # log : le fond a beaucoup plus de pixels que la branche
    hmax = max(hl.max(), 1e-6)
    X = lambda v: int(x0 + v * (x1 - x0) / 256)                       # valeur 0…255 → position x
    haut, bas = P.get("seuil_haut", 128), P.get("seuil_bas", 0)
    for v in range(256):                                              # une barre par valeur
        coul = (170, 170, 170) if v <= bas else ((230, 180, 120) if v <= haut else (40, 80, 140))
        y = int(y1 - hl[v] / hmax * (y1 - y0))
        cv2.rectangle(g, (X(v), y), (max(X(v), X(v + 1) - 1), y1), coul, -1)
    cv2.line(g, (x0, y1), (x1, y1), (0, 0, 0), 1)                     # axe horizontal
    for v in (0, 50, 100, 150, 200, 255):                             # graduations
        cv2.putText(g, str(v), (X(v) - 10, y1 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.line(g, (X(haut), y0 - 10), (X(haut), y1), (0, 0, 255), 2)    # seuil d'Otsu (rouge)
    cv2.putText(g, f"Otsu = {haut:.0f}", (X(haut) + 6, y0 + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 255), 2, cv2.LINE_AA)
    pct = 100 * hist[int(bas) + 1:].sum() / max(hist.sum(), 1)
    cv2.putText(g, "gris = fond    marron = branche", (x0, 55),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 60, 60), 1, cv2.LINE_AA)
    axe = "255 - gris"
    cv2.putText(g, f"{axe}   |   branche = {pct:.1f} % de l'image", (x0, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    return g


def panneau_infos(res, calib, etat, w=TUILE_W, h=TUILE_H):
    """FENÊTRE 4 : informations de l'oblong et des diamètres du nœud (en mm si calibré, sinon en px)."""
    g = np.full((h, w, 3), 255, np.uint8)
    L = []                                                            # lignes : (texte, couleur, épaisseur) ou (nom, valeur, couleur, épaisseur)
    O, B, P = res.get("O"), res.get("B"), res.get("P", {})
    u = "mm" if calib.ok else "px"
    Z, Fr = res.get("Z"), res.get("Fr")
    St = stats_zone(Z, calib)
    u2 = "mm2" if calib.ok else "px2"
    if St is not None:
        pas_txt = f"{PAS_MM:g} mm" if calib.ok else f"{PAS_SANS_CALIB:g} px"
        L += [(f"ZONE DE COUPE : {St['n']} points tous les {pas_txt} sur {St['longueur']:.3f} {u}", (160, 110, 0), 2),
              ("Diametre : min / moy / max", f"{St['min']:.4f} / {St['moy']:.4f} / {St['max']:.4f} {u}", (0, 0, 0), 1),
              ("Variation (max - min) / ecart-type", f"{St['var']:.4f} / {St['sd']:.4f} {u}", (0, 0, 0), 1),
              (f"Pente du diametre ({u} par {u})", f"{St['pente']:+.4f}", (150, 0, 150), 1),
              ("Diametre debut / fin du rectangle", f"{St['D_debut']:.4f} / {St['D_fin']:.4f} {u}", (0, 0, 0), 1),
              ("Points mesures (pas interpoles)", f"{St['pct_mesure']:.0f} %", (0, 0, 0), 1)]
        if calib.ok and calib.a > PAS_MM:
            L.append((f"NB : 1 px = {calib.a:.4f} mm -> ~{calib.a / PAS_MM:.0f} points par pixel (image interpolee)", (0, 0, 220), 1))
    if Fr is not None:
        L += [(f"FACE REELLE {Fr['angle']:.0f} deg : grand x petit D", f"{Fr['D_G']:.4f} x {Fr['D_P']:.4f} {u}", (40, 70, 140), 1),
              ("Surface reelle / ellipse (ecart)", f"{Fr['S']:.4f} / {Fr['S_ell']:.4f} {u2} ({Fr['ecart_S_pct']:+.2f} %)",
               (40, 70, 140), 1)]
    if O is not None:
        d1, d2 = O["d1"], O["d2"]
        Pg = O.get("perigee")
        if Pg is not None:
            L += [(f"PERIGEE ({Pg['angle']:.0f} deg, j/k) : d5", f"{calib.vd(Pg['d5']):9.3f} {u}", (40, 150, 40), 1)]
            if Pg["dans_noeud"]:
                L.append(("ATTENTION : point de coupe DANS le noeud -> augmenter l'angle (k)", (0, 0, 220), 1))
            if not Pg["fiable"]:
                L.append(("ATTENTION : point de coupe au bout / bord de l'image -> d5 douteux", (0, 0, 220), 1))
        else:
            L.append((f"PERIGEE : la ligne a {REGLAGE['angle']:.0f} deg ne touche pas le bord -> diminuer l'angle (j)",
                      (0, 0, 220), 1))
        L += [("OBLONG : d1 x d2 / surface", f"{calib.axe(d1):.3f} x {calib.axe(d2):.3f} {u} / {surface_oblong(O, calib):.2f} {u2}",
               (0, 140, 200), 1)]
        L.append((f"Angle de coupe {REGLAGE['coupe']:.0f} deg (u/i), sens {REGLAGE['sens']:+d} (o)", (90, 40, 40), 1))
    else:
        L.append((res.get("msg") or "Pas de noeud", (0, 0, 200), 1))
    if B is not None:
        L.append((f"Qualite : bords valides {B['valides']:.0f} %, bruit {P.get('bruit_bord_px', 0):.2f} px, {res.get('ms', 0):.0f} ms",
                  (90, 90, 90), 1))
    if B is not None and P.get("appendices"):
        L.append((f"Appendice(s) ignore(s) : {P['appendices']}  (trait orange = bord de la tige)", (0, 110, 230), 1))
    if res.get("N") and res["N"].get("par") == "appendice":
        L.append(("Noeud place sur la racine de l'appendice (pas de renflement net)", (0, 110, 230), 1))
    L.append((f"Segmentation : {NOM_METHODE}", (120, 60, 0), 1))
    L.append(("Mesures en mm (calibre)" if calib.ok else "En PIXELS : pas calibre -> touche c avec un etalon",
              (0, 130, 0) if calib.ok else (0, 0, 220), 2))
    for t in etat:                                                    # moyenne / calibration en cours, réglages
        L.append((t, (200, 80, 0), 1))
    y = 52
    for ligne_ in L:
        if y > h - 30:                                                # plus de place : le reste n'est pas écrit
            break
        if len(ligne_) == 4:                                          # (nom, valeur, couleur, épaisseur) → 2 colonnes alignées
            t, val, coul, ep = ligne_
            cv2.putText(g, val, (395, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55 if ep < 2 else 0.6, coul, ep, cv2.LINE_AA)
        else:                                                         # (texte, couleur, épaisseur) → une seule colonne
            t, coul, ep = ligne_
        cv2.putText(g, t, (14 if not t.startswith("diametre limite") else 34, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55 if ep < 2 else 0.6, coul, ep, cv2.LINE_AA)
        y += 21 if ep < 2 else 25
    cv2.putText(g, "g lisse/brut  f anti-vib.  j/k  u/i/o coupe  c calibrer  r  a  s  p  +/-  q", (14, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (90, 90, 90), 1, cv2.LINE_AA)
    return g


def mosaique(res, calib, etat):
    """Assemble les 4 fenêtres en une seule image (2 × 2), séparées par un trait sombre."""
    W, H = TUILE_W, TUILE_H
    t1 = titre(cv2.resize(vue_camera(res), (W, H), interpolation=cv2.INTER_AREA), "1 - Camera : point de coupe, coupe et RECTANGLE de la zone (cyan)")
    t2 = titre(cv2.resize(vue_masque(res, res["img"].shape), (W, H), interpolation=cv2.INTER_AREA),
               "2 - Masque + face coupee (reelle / ellipse)")
    enc = encart_coupe(res, calib)                                    # encart en bas à droite de la fenêtre 2
    t2[H - enc.shape[0] - 6:H - 6, W - enc.shape[1] - 6:W - 6] = enc
    t3 = titre(graphique_profil(res, calib, W, H), "3 - Diametre tous les 0,01 mm dans la zone + face coupee")
    t4 = titre(panneau_infos(res, calib, etat, W, H), "4 - Informations : zone de coupe, face, point de coupe, oblong")
    sep_v = np.full((H, 4, 3), 30, np.uint8)
    sep_h = np.full((4, 2 * W + 4, 3), 30, np.uint8)
    return np.vstack([np.hstack([t1, sep_v, t2]), sep_h, np.hstack([t3, sep_v, t4])])



# =========================================================================================================
# 8c. SESSION D'ENREGISTREMENT : 1 lancement = 1 session = 1 dossier ; 1 appui sur s = 1 ligne
# =========================================================================================================
def valeur_csv(v):
    """Une valeur → texte pour le CSV : vide si absente, nombre avec virgule (Excel français), oui / non."""
    if v is None:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return "oui" if v else "non"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return ""                                                 # NaN / infini → case vide
        txt = f"{float(v):.5f}"                                       # 5 décimales (0,00001 mm)
        return txt.replace(".", ",") if VIRGULE_DECIMALE else txt
    return str(v)


def donnees_mesure(res, calib, n, src, stab_txt):
    """
    TOUTES les mesures d'une image, dans un ordre FIXE (mêmes colonnes à chaque ligne, même si une mesure manque :
    la case reste vide). Renvoie une liste de (nom de colonne, valeur).
    """
    res = res or {}
    u = "mm" if calib.ok else "px"
    N, O, B, P = res.get("N"), res.get("O"), res.get("B"), res.get("P", {})
    R, Z, Fr = res.get("R"), res.get("Z"), res.get("Fr")
    O = O or {}
    Pg, Cp = O.get("perigee"), O.get("coupe")
    vd = lambda px: None if px is None else calib.vd(px)              # px → mm (diamètre)
    vl = lambda px: None if px is None else calib.vl(px)              # px → mm (longueur)
    xy = lambda pt: tuple(vers_image(R, [pt])[0]) if (R is not None and pt is not None) else (None, None)   # → pixels caméra
    d = []                                                            # (colonne, valeur)
    # --- identité de la mesure et réglages
    d += [("n_mesure", n), ("date", time.strftime("%Y-%m-%d")), ("heure", time.strftime("%H:%M:%S")), ("unite", u),
          ("calibre", calib.ok), ("mm_par_px", calib.a if calib.ok else None), ("decalage_diametre_mm", calib.b if calib.ok else None),
          ("methode", NOM_METHODE), ("anti_vibration", stab_txt), ("exposition_us", getattr(src, "expo", None)),
          ("angle_perigee_deg", REGLAGE["angle"]), ("angle_coupe_deg", REGLAGE["coupe"]), ("sens_coupe", REGLAGE["sens"]),
          ("entree_branche", ENTREE), ("message", res.get("msg") or ("ok" if res.get("ok") else "pas de mesure"))]
    # --- nœud
    ok_n = N is not None and N.get("ok")
    d += [("noeud_trouve", bool(ok_n)), ("noeud_place_par", N.get("par") if N else None),
          ("renflement_pct", N["renfl"] if N else None), ("diametre_tige", vd(N["base"]) if N else None),
          ("diametre_pic_noeud", vd(N["D_pic"]) if N else None), ("longueur_noeud", vl(N["longueur"]) if ok_n else None),
          ("centre_noeud_depuis_bout_gauche", vl(N["s_pic"] - N["s_debut"]) if N else None)]
    # --- oblong
    d1, d2 = O.get("d1"), O.get("d2")
    cx, cy = xy(O.get("centre"))
    d += [("d1_grand_diametre", calib.axe(d1) if d1 else None), ("d1_direction", d1["sens"] if d1 else None),
          ("d2_petit_diametre", calib.axe(d2) if d2 else None), ("d2_direction", d2["sens"] if d2 else None),
          ("oblong_longueur", vl(O.get("L"))), ("oblong_hauteur", vd(O.get("H"))), ("oblong_rayon_arrondis", vl(O.get("rayon"))),
          ("oblong_surface", surface_oblong(O, calib) if O else None), ("centre_oblong_x_px", cx), ("centre_oblong_y_px", cy)]
    d3, d4 = O.get("d3"), O.get("d4")
    d += [("d3_exterieur_entree", vd(d3["px"]) if d3 else None), ("d4_exterieur_autre_bout", vd(d4["px"]) if d4 else None)]
    # --- périgée
    (hx, hy), (bx, by) = xy(Pg["haut"] if Pg else None), xy(Pg["bas"] if Pg else None)
    d += [("d5_perigee", vd(Pg["d5"]) if Pg else None), ("perigee_vers_centre_oblong", vl(Pg["dist_centre"]) if Pg else None),
          ("perigee_vers_bout_entree", vl(Pg["dist_entree"]) if Pg else None),
          ("perigee_dans_noeud", Pg["dans_noeud"] if Pg else None), ("perigee_fiable", Pg["fiable"] if Pg else None),
          ("perigee_haut_x_px", hx), ("perigee_haut_y_px", hy), ("perigee_bas_x_px", bx), ("perigee_bas_y_px", by)]
    # --- coupe simulée : modèle ellipse (tige cylindrique)
    F = face_coupee(Cp, calib) if Cp else {}
    (tx, ty), (bx2, by2) = xy(Cp["T"] if Cp else None), xy(Cp["B"] if Cp else None)
    d += [("coupe_T_x_px", tx), ("coupe_T_y_px", ty), ("coupe_B_x_px", bx2), ("coupe_B_y_px", by2),
          ("ellipse_grand_D", F.get("D_G")), ("ellipse_petit_D", F.get("D_P")), ("ellipse_surface", F.get("S")),
          ("ellipse_grand_D_theorique", vd(Cp["D_G_theo"]) if Cp else None),
          ("cambium_grand_D", F.get("C_G")), ("cambium_petit_D", F.get("C_P")), ("cambium_surface", F.get("C_S"))]
    # --- zone de la coupe (diamètre tous les 0,01 mm)
    St = stats_zone(Z, calib) or {}
    d += [("zone_pas", (Z["pas_mm"] or PAS_SANS_CALIB) if Z else None), ("zone_nb_points", St.get("n")),
          ("zone_longueur", St.get("longueur")), ("zone_D_min", St.get("min")), ("zone_position_D_min", St.get("pos_min")),
          ("zone_D_moyen", St.get("moy")), ("zone_D_max", St.get("max")), ("zone_position_D_max", St.get("pos_max")),
          ("zone_variation", St.get("var")), ("zone_ecart_type", St.get("sd")), ("zone_pente", St.get("pente")),
          ("zone_D_debut", St.get("D_debut")), ("zone_D_fin", St.get("D_fin")), ("zone_pct_points_mesures", St.get("pct_mesure"))]
    # --- vraie face coupée (calculée avec les diamètres tous les 0,01 mm)
    Fr = Fr or {}
    d += [("face_grand_D", Fr.get("D_G")), ("face_petit_D", Fr.get("D_P")), ("face_surface", Fr.get("S")),
          ("face_ecart_surface_vs_ellipse_pct", Fr.get("ecart_S_pct")), ("face_decalage_centre", Fr.get("decalage"))]
    # --- qualité
    d += [("bords_valides_pct", B["valides"] if B is not None else None), ("bruit_bord_px", P.get("bruit_bord_px")),
          ("lissage_px", P.get("lissage_px")), ("appendices_ignores", P.get("appendices")),
          ("temps_calcul_ms", res.get("ms"))]
    return d


def valeur_excel(v):
    """Une valeur → cellule Excel : vrai NOMBRE (pas du texte), case vide si absente, oui / non."""
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return "oui" if v else "non"
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return round(float(v), 5) if np.isfinite(v) else None        # NaN → case vide
    return str(v)


NOMS_PHOTOS = (("image", "photo camera"), ("resultat", "resultat (dessins)"), ("4fenetres", "4 fenetres"))


class Session:
    """
    UNE session = UN lancement du programme. Les fichiers sont créés au 1er appui sur s (pas de fichier vide),
    puis chaque appui ajoute UNE ligne.
      • CSV : chaque ligne est écrite et le fichier refermé tout de suite (rien n'est perdu si le programme plante) ;
      • Excel : le classeur reste en MÉMOIRE pendant toute la session et il est ré-enregistré à chaque s
        (openpyxl ne sait pas « ajouter » à un fichier qui contient des photos : on le réécrit en entier).
    """
    def __init__(self, dossier_script):
        self.debut = time.strftime("%Y%m%d_%H%M%S")                   # nom de la session = date et heure du lancement
        self.dossier = os.path.join(dossier_script, DOSSIER_SESSIONS, f"session_{self.debut}")
        self.d_images = os.path.join(self.dossier, "images")          # photos en pleine résolution
        self.f_mesures = os.path.join(self.dossier, "mesures.csv")
        self.f_profils = os.path.join(self.dossier, "profils_0p01mm.csv")
        self.f_faces = os.path.join(self.dossier, "faces_coupe.csv")
        self.f_xlsx = os.path.join(self.dossier, f"session_{self.debut}.xlsx")
        self.n = 0                                                    # nombre de lignes déjà enregistrées
        self.wb = None                                                # classeur Excel (créé au 1er s)
        self.photos = []                                              # (octets JPEG, cellule) de toutes les miniatures
        self._verrou, self._fil, self._file = threading.Lock(), None, []   # écriture Excel en arrière-plan
        self.excel = EXCEL and OPENPYXL_OK
        if EXCEL and not OPENPYXL_OK:
            print("ATTENTION : openpyxl / Pillow absents → pas de fichier Excel, seulement les CSV.\n"
                  "            Installer : pip3 install --break-system-packages openpyxl pillow")

    # ---------------------------------------------------------------- CSV
    def _ecrire(self, fichier, entete, lignes):
        """Ajoute des lignes à un CSV (l'en-tête seulement si le fichier est nouveau). « ; » = séparateur d'Excel français."""
        neuf = not os.path.exists(fichier)
        with open(fichier, "a", newline="", encoding="utf-8-sig") as fh:   # utf-8-sig : Excel lit bien les accents
            w = csv.writer(fh, delimiter=";")
            if neuf:
                w.writerow(entete)
            for l in lignes:
                w.writerow([valeur_csv(v) for v in l])

    # ---------------------------------------------------------------- EXCEL
    def _feuille(self, nom, entete, largeurs=None):
        """Crée une feuille avec un en-tête en gras sur fond vert, figé en haut (il reste visible quand on descend)."""
        ws = self.wb.create_sheet(nom)
        ws.append(entete)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2E7D32")
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.row_dimensions[1].height = 45
        for k_, l_ in enumerate(entete, start=1):                     # largeur des colonnes
            ws.column_dimensions[get_column_letter(k_)].width = (largeurs or {}).get(k_, max(11, min(24, len(l_) * 0.9)))
        ws.freeze_panes = "A2" if nom != "Mesures" else "E2"           # Mesures : on fige aussi les photos et le n°
        return ws

    def _miniature(self, img_bgr):
        """Photo réduite à MINIATURE_H pixels de haut, en JPEG (fichier Excel léger) → objet image d'openpyxl."""
        h, w = img_bgr.shape[:2]
        f = MINIATURE_H / h
        petit = cv2.resize(img_bgr, (max(1, int(w * f)), MINIATURE_H), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", petit, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return buf.tobytes(), petit.shape[1]

    def _excel(self, d, profils, entete_p, faces, entete_f, images, liens):
        """
        Le .xlsx est écrit EN ARRIÈRE-PLAN (un « fil » séparé) : quand la session grossit, l'écriture prend
        quelques secondes et la caméra ne doit JAMAIS se figer. Ici on ne fait que poser la mesure dans une
        FILE D'ATTENTE (instantané) ; c'est le fil qui l'ajoute au classeur et écrit le fichier.
        """
        with self._verrou:                                            # verrou très court (juste la file d'attente)
            self._file.append((d, profils, entete_p, faces, entete_f, images, liens))
            if self._fil is None:                                     # pas d'écriture en cours → on en lance une
                self._fil = threading.Thread(target=self._ecrire_fond, daemon=False)
                self._fil.start()

    def _ecrire_fond(self):
        """Fil d'arrière-plan : vide la file d'attente dans le classeur, écrit le .xlsx, recommence s'il reste des mesures."""
        while True:
            with self._verrou:
                lot, self._file = self._file, []                      # on prend TOUTES les mesures en attente
                if not lot:
                    self._fil = None                                  # plus rien à faire : le fil s'arrête
                    return
            try:
                t0 = time.perf_counter()
                for m in lot:
                    self._ajouter(*m)
                self._sauver()
                print(f"    Excel à jour : {os.path.basename(self.f_xlsx)} ({self.ws_m.max_row - 1} mesure(s), "
                      f"{time.perf_counter() - t0:.1f} s)")
            except PermissionError:                                   # fichier ouvert dans Excel (Windows)
                print("!! Fichier Excel OUVERT : impossible de l'écrire. Ferme-le : tout est gardé en mémoire "
                      "et sera écrit au prochain s ou à q (et c'est déjà dans les CSV).")
            except Exception as e:
                print("!! Excel non écrit :", type(e).__name__, e)

    def _ajouter(self, d, profils, entete_p, faces, entete_f, images, liens):
        """Ajoute la mesure n dans le classeur en mémoire (ligne + photos + points)."""
        if self.wb is None:                                           # 1er s : création du classeur et des 3 feuilles
            self.wb = openpyxl.Workbook()
            self.wb.remove(self.wb.active)
            ent = [nom for _, nom in NOMS_PHOTOS] + [c for c, _ in d] + [f"lien {nom}" for _, nom in NOMS_PHOTOS]
            self.ws_m = self._feuille("Mesures", ent)
            self.ws_p = self._feuille("Profils_0p01mm", entete_p) if entete_p else None
            self.ws_f = self._feuille("Faces_coupe", entete_f) if entete_f else None
        ws = self.ws_m
        ligne = [None] * len(NOMS_PHOTOS) + [valeur_excel(v) for _, v in d] + [None] * len(NOMS_PHOTOS)
        ws.append(ligne)
        r = ws.max_row                                                # n° de la ligne Excel qui vient d'être écrite
        if images:                                                    # les 3 PHOTOS dans les 3 premières colonnes
            ws.row_dimensions[r].height = MINIATURE_H * 0.75 + 4      # hauteur de ligne en points (1 px = 0,75 pt)
            for k_, (cle, _) in enumerate(NOMS_PHOTOS, start=1):
                if images.get(cle) is None:
                    continue
                octets, larg = self._miniature(images[cle])
                col = get_column_letter(k_)
                ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, larg / 7.0 + 1)   # ≈ 7 px par unité
                self.photos.append((octets, f"{col}{r}"))             # photo + cellule où l'ancrer (gardées en mémoire)
        for k_, (cle, _) in enumerate(NOMS_PHOTOS):                   # liens vers les photos pleine résolution
            if liens.get(cle):
                c = ws.cell(row=r, column=len(NOMS_PHOTOS) + len(d) + 1 + k_, value=f"ouvrir {cle}")
                c.hyperlink = liens[cle]                              # chemin RELATIF : marche si on déplace le dossier
                c.font = Font(color="0563C1", underline="single")
        for c in ws[r]:
            c.alignment = Alignment(vertical="center")                # texte centré en hauteur, à côté des photos
        if self.ws_p is not None:
            for l in profils:
                self.ws_p.append([valeur_excel(v) for v in l])
        if self.ws_f is not None:
            for l in faces:
                self.ws_f.append([valeur_excel(v) for v in l])

    def _sauver(self):
        """
        Écrit le classeur. openpyxl « consomme » les photos quand il enregistre : on les remet donc toutes
        (à partir des octets JPEG gardés en mémoire) avant CHAQUE enregistrement.
        On écrit d'abord un fichier temporaire, puis on le renomme : le .xlsx n'est jamais à moitié écrit.
        """
        self.ws_m._images = []
        for octets, cellule in self.photos:
            self.ws_m.add_image(ImageXL(io.BytesIO(octets)), cellule)
        tmp = self.f_xlsx + ".tmp"
        self.wb.save(tmp)
        os.replace(tmp, self.f_xlsx)                                  # remplace l'ancien fichier d'un coup

    # ---------------------------------------------------------------- touche s
    def enregistrer(self, res, calib, src, stab_txt, images=None):
        """Touche s : une ligne (+ photos) dans l'Excel, et les mêmes données dans les CSV."""
        os.makedirs(self.dossier, exist_ok=True)
        self.n += 1
        d = donnees_mesure(res, calib, self.n, src, stab_txt)
        res = res or {}
        Z, Fr, R = res.get("Z"), res.get("Fr"), res.get("R")
        u = "mm" if calib.ok else "px"
        # --- 1) photos pleine résolution (PNG) dans images/
        liens = {}
        if ENREGISTRER_IMAGES and images:
            os.makedirs(self.d_images, exist_ok=True)
            for cle, im in images.items():
                if im is not None:
                    nom = f"mesure_{self.n:03d}_{cle}.png"
                    cv2.imwrite(os.path.join(self.d_images, nom), im)
                    liens[cle] = f"images/{nom}"
        # --- 2) points tous les 0,01 mm et largeur de la face
        profils, faces = [], []
        entete_p = ["n_mesure", f"position_zone_{u}", f"position_vs_perigee_{u}", f"diametre_{u}", "dans_rectangle", "etat",
                    "bord_haut_x_px", "bord_haut_y_px", "bord_bas_x_px", "bord_bas_y_px", "centre_x_px", "centre_y_px"]
        entete_f = ["n_mesure", f"position_ligne_coupe_{u}", f"largeur_face_reelle_{u}", f"largeur_ellipse_{u}"]
        if ENREGISTRER_POINTS and Z is not None and R is not None:
            xh, xb = vers_image(R, Z["haut_xy"]), vers_image(R, Z["bas_xy"])
            xc = vers_image(R, np.column_stack([Z["s_centre"], Z["centre"]]))
            noms_e = {0: "mesure", 2: "pont", 3: "interpole"}
            profils = [[self.n, calib.vl(Z["l"][i]), calib.vl(Z["l_pg"][i]), calib.vd(Z["D"][i]),
                        "oui" if Z["dans"][i] else "marge", noms_e[int(Z["etat"][i])],
                        xh[i, 0], xh[i, 1], xb[i, 0], xb[i, 1], xc[i, 0], xc[i, 1]] for i in range(len(Z["s"]))]
            if Fr:
                faces = [[self.n, a, b, c] for a, b, c in zip(Fr["lam_mm"], Fr["larg_mm"], Fr["larg_ell_mm"])]
        # --- 3) CSV (secours)
        self._ecrire(self.f_mesures, [c for c, _ in d] + [f"photo_{c}" for c, _ in NOMS_PHOTOS],
                     [[v for _, v in d] + [liens.get(c) for c, _ in NOMS_PHOTOS]])
        if ENREGISTRER_POINTS:
            if profils:
                self._ecrire(self.f_profils, entete_p, profils)
            if faces:
                self._ecrire(self.f_faces, entete_f, faces)
        # --- 4) EXCEL avec les photos
        txt = ""
        if self.excel:
            self._excel(d, profils, entete_p if ENREGISTRER_POINTS else None, faces,
                        entete_f if ENREGISTRER_POINTS else None, images if ENREGISTRER_IMAGES else None, liens)
            txt = "  → Excel en cours d'écriture (arrière-plan)"
        print(f"[s] Mesure n° {self.n} enregistrée" + (f" ({len(profils)} points de 0,01 mm)" if profils else "") + txt)

    def fermer(self):
        """Touche q : fin de la session (dernier essai d'écriture de l'Excel si un s avait échoué)."""
        fil = self._fil
        if fil is not None:
            print("Écriture du fichier Excel… (attendre)")
            fil.join()                                                # on attend la fin de l'écriture en cours
        if self.wb is not None:
            try:
                self._sauver()                                        # dernière écriture (si un essai avait échoué)
            except PermissionError:
                print("!! Excel ouvert : la dernière version n'a pas pu être écrite (les CSV sont complets).")
        if self.n:
            print(f"Session terminée : {self.n} mesure(s) dans {self.dossier}")
        else:
            print("Session terminée : aucune mesure enregistrée (aucun fichier créé).")


# =========================================================================================================
# 9. PROGRAMME PRINCIPAL
# =========================================================================================================
def main():
    av = sys.argv[1:]                                                 # options ; la valeur après --ecran n'est pas la caméra
    arg = next((a for i, a in enumerate(av) if not a.startswith("--")
                and (i == 0 or av[i - 1] not in ("--ecran", "--cam2"))), "0")
    dossier = os.path.dirname(os.path.abspath(__file__))
    # IHM C# lancée TOUT DE SUITE (Tesnim 23/12 : la fenêtre en ≈ 2 s, pas après l'ouverture des caméras).
    # Elle affiche « Python déconnecté » puis se connecte seule (nouvel essai chaque seconde) dès que le serveur écoute.
    proc_ihm = None
    if IHM_CSHARP and IHM_LANCER_AUTO and "--sans-ihm" not in sys.argv:
        try:
            from serveur_ihm import lancer_ihm
            ecran = IHM_ECRAN                                         # option --ecran N : numéro d'écran imposé
            if "--ecran" in sys.argv[:-1]:
                ecran = int(sys.argv[sys.argv.index("--ecran") + 1])
            proc_ihm = lancer_ihm(os.path.join(dossier, IHM_DOSSIER), IHM_PORT,
                                  plein_ecran=IHM_PLEIN_ECRAN and "--fenetre" not in sys.argv, ecran=ecran)
        except (ImportError, OSError) as e:
            print("Interface C# non disponible :", e)
    calib = Calibration(os.path.join(dossier, "calibration.json"))
    print("Calibration :", f"OK ({calib.a:.5f} mm/px)" if calib.ok else "absente → mesures en pixels")
    src = ouvrir_source(arg)                                          # caméra 1 : n°, n° de série ou image
    from classification import Comparateur, categorie_diametre        # catégories de diamètre + comparaison cam 1 / 2
    cam2_arg = sys.argv[sys.argv.index("--cam2") + 1] if "--cam2" in sys.argv[:-1] else CAM2
    src2 = None                                                       # caméra 2 (après la coupe), si elle est là
    if cam2_arg is not None:
        try:
            src2 = ouvrir_source(cam2_arg)
        except SystemExit as e_:                                      # caméra 2 absente : on continue avec la caméra 1
            print("!! Caméra 2 non ouverte :", e_)
    REGLAGE["expo1_ms"] = None if getattr(src, "expo", None) is None else src.expo / 1000      # affichées dans l'IHM
    REGLAGE["expo2_ms"] = None if getattr(src2, "expo", None) is None else src2.expo / 1000
    fichier_cal2 = os.path.join(dossier, CALIB_CAM2)
    calib2 = Calibration(fichier_cal2)                                # calibration PROPRE à la caméra 2
    stab2, mes2 = Stabilisateur(), None                               # anti-vibration + dernière mesure de la caméra 2
    etalons2, cal_cible = [], 1                                       # calibration : étalons cam 2 ; caméra calibrée (1 / 2)
    print("Caméra 2 :", "absente (option --cam2 1 ou --cam2 N°SERIE)" if src2 is None else
          f"OK, face coupée (segmentation « {CAM2_OBJET} ») ; calibration " + (f"{calib2.a:.5f} mm/px" if calib2.ok else
                                                                   "ABSENTE (touche v) → pas de catégorie cam 2"))
    fen = "Zone de coupe tous les 0,01 mm  -  q quitter"
    ihm_auto = IHM_CSHARP and IHM_LANCER_AUTO and "--sans-ihm" not in sys.argv   # l'IHM C# démarre avec la caméra
    fenetre = (FENETRE_OPENCV and "--sans-fenetre" not in sys.argv     # fenêtre OpenCV ou seulement l'interface C#
               and (not ihm_auto or "--avec-fenetre" in sys.argv))     # IHM auto → pas de fenêtre OpenCV en plus
    if fenetre:
        cv2.namedWindow(fen, cv2.WINDOW_NORMAL)
    montrer_P, moy, erreurs, dernier_moy = False, None, set(), []
    stab, stab_actif = Stabilisateur(), True                          # anti-vibration (touche f pour l'activer / l'arrêter)
    fichier_cal = os.path.join(dossier, "calibration.json")
    etalons, cal_px, ref_mm = [], None, None                          # calibration : étalons mesurés / mesure en cours
    print(f"Segmentation : {NOM_METHODE}")
    print(f"Point de coupe : angle {REGLAGE['angle']:.0f}° en haut (j / k), entrée de la branche à {ENTREE}")
    print("Touches : c calibrer · r effacer calibration · a moyenne · s enregistrer · p réglages · "
          "+/- exposition · q quitter")
    session = Session(dossier)                                        # NOUVELLE session à chaque lancement
    print(f"Session : {session.dossier}  (créée au 1er appui sur s)")
    registre = Registre(dossier)                                      # enregistrement AUTO : 1 ligne par branche
    branche_vue = None                                                # n° de branche donné par main.py (DÉPART), Tesnim 23/12
    dernier_bon = None                                                # dernière analyse caméra 1 OK + stable (image figée)
    fin_vue = None                                                    # dernier signal « fin de branche » traité
    dernier_mes2 = None                                               # dernière mesure caméra 2 OK + stable (figer)
    print(f"Enregistrement : {registre.fichier}  (créé à la fin de la 1re branche)")
    comparateur = Comparateur(dossier, registre.debut, valeur_csv, DOSSIER_CSV, DOSSIER_IMAGE)   # cam 1 ↔ cam 2
    print("Fin de chaque branche (mandrin desserré) : 1 ligne dans ce CSV + 2 images (cam 1, cam 2) dans image/")
    ihm = None                                                        # serveur TCP (proc_ihm : lancé au début de main)
    if IHM_CSHARP:                                                    # PONT vers l'interface C# (serveur_ihm.py)
        try:
            from serveur_ihm import ServeurIHM, trame_vision, jpeg_base64
            ihm = ServeurIHM(IHM_PORT)
            # (l'IHM C# est déjà lancée tout au début de main() : voir proc_ihm plus haut — Tesnim 23/12)
        except (ImportError, OSError) as e:
            print("Interface C# non disponible :", e)

    def lire_touche():
        """Touche de la fenêtre OpenCV, sinon touche envoyée par l'interface C# (255 = aucune)."""
        k_ = cv2.waitKey(1) & 0xFF if fenetre else 255
        if not fenetre:
            time.sleep(0.002)                                         # sans fenêtre : petite pause (pas de boucle à 100 %)
        if k_ == 255 and ihm is not None:
            k_ = ihm.touche()
        return k_
    try:
        while True:
            img = src.lire()
            if img is None:
                if lire_touche() == ord('q'):
                    break
                continue
            try:                                                      # image BRUTE caméra 1 pour la machine : étape ANGLE
                import serveur_ihm as _si_img                         # (balayage du bourgeon, main.py, Tesnim 21/12)
                _si_img.IMAGE_CAM1 = (time.time(), img)
            except ImportError:
                pass
            if stab_actif:
                img = stab.ajouter(img)                               # image moyenne tant que la branche est immobile
            try:                                                  # une image ratée (branche qui bouge vite, flou…)
                                                                  # ne doit JAMAIS arrêter le programme
                analyse_on = enreg_on = cam2_on = True                # main.py coupe l'analyse hors cycle (Tesnim 16/12)
                figer = False
                try:
                    import serveur_ihm as _si
                    analyse_on = bool(_si.ANALYSE.get("active", True))
                    enreg_on = analyse_on and bool(_si.ANALYSE.get("enregistrer", True))   # pas d'image avant ANGLE OK
                    cam2_on = bool(_si.ANALYSE.get("cam2", True))      # caméra 2 : seulement APRÈS la coupe
                    fin = _si.ANALYSE.get("fin")                       # FIN DE BRANCHE (mandrin desserré), 23/12
                    if fin is not None and fin != fin_vue:
                        fin_vue = fin
                        try:
                            ecrire_branche(registre, comparateur, fin.split("_")[0], calib.ok)
                        except Exception as e_:                        # un souci d'écriture ne bloque pas la vision
                            print("!! branche non enregistrée :", type(e_).__name__, e_)
                        dernier_bon = dernier_mes2 = None              # IHM : plus rien de la branche finie
                        registre.en_cours = None
                    nb = _si.ANALYSE.get("branche")                    # NOUVELLE BRANCHE posée (DÉPART) : main.py
                    if nb is not None and nb != branche_vue:           # change ce n° → la vision le sait, même si
                        branche_vue = nb                               # l'analyse était coupée pendant le changement
                        registre.arme, registre.vide = True, 0         # → la prochaine branche stable = NOUVELLE ligne
                        dernier_bon = dernier_mes2 = None              # rien de la branche d'avant à l'écran
                        registre.en_cours = None                       # (branche d'avant non finie : pas écrite)
                        comparateur.effacer()
                    figer = bool(_si.ANALYSE.get("figer", False))      # analyse arrêtée APRÈS la détection (23/12)
                except ImportError:
                    pass
                if analyse_on:
                    res = analyser(img, calib)
                elif figer and dernier_bon is not None:               # APRÈS la détection (Tesnim 23/12) : plus de calcul,
                    res = dernier_bon                                 # l'écran garde l'image + les mesures de la détection
                else:                                                 # image brute : ni détection, ni dessin, ni enregistrement
                    res = {"img": calib.corriger(img), "P": {"contraste_min": CONTRASTE_MIN}, "ok": False,
                           "msg": "Analyse arretee (hors cycle, ou avant VALIDER)", "masque": None, "contour": None}
                mes2, img2 = None, None                                   # CAMÉRA 2 : lue et mesurée à CHAQUE image
                if src2 is not None:                                      # (affichée en direct à côté de la caméra 1)
                    img2 = src2.lire()
                    if img2 is not None:
                        img2 = stab2.ajouter(img2)                        # même anti-vibration que la caméra 1
                        if cam2_on or cal_px is not None:                 # analyse cam 2 après la coupe (ou calibration v)
                            mes2 = mesure_cam2(img2, calib2)
                            if mes2 and mes2.get("ok") and stab2.n >= N_STAB:
                                dernier_mes2 = mes2                       # dernière face coupée stable (pour figer)
                        elif figer and dernier_mes2 is not None:          # retour / desserrage (23/12) : la face
                            mes2 = dernier_mes2                           # mesurée reste affichée, sans recalcul
                if cal_px is not None:                                    # CALIBRATION en cours (touche c ou v)
                    if cal_cible == 1 and res.get("B") is not None:       # caméra 1 : tige étalon vue de côté
                        D = res["B"]["D"]                                 # diamètre brut sub-pixel, en PIXELS
                        n = len(D); Dc = D[int(0.2 * n):int(0.8 * n)]     # on garde le milieu de l'étalon (pas les bouts)
                        if np.isfinite(Dc).sum() > 20:
                            cal_px.append(float(np.nanmedian(Dc)))        # 1 valeur par image
                    elif cal_cible == 2 and mes2 is not None and mes2.get("ok"):   # caméra 2 : DISQUE étalon vu de face
                        cal_px.append(float(mes2["D_eq_px"]))             # diamètre du disque de même surface (px)
                if cal_px is not None and len(cal_px) >= N_MOYENNE:
                    px, sd = float(np.mean(cal_px)), float(np.std(cal_px, ddof=1))
                    cal_obj, cal_fic, cal_et = ((calib, fichier_cal, etalons) if cal_cible == 1
                                                else (calib2, fichier_cal2, etalons2))
                    cal_et.append((px, ref_mm))
                    a_, b_ = cal_obj.enregistrer(cal_fic, cal_et)
                    print(f"Étalon Ø {ref_mm:.3f} mm = {px:.3f} px (± {sd:.3f} px sur {len(cal_px)} images)")
                    print(f"→ {os.path.basename(cal_fic)} enregistré : D_mm = {a_:.6f} × D_px + {b_:+.4f}   "
                          f"({len(cal_et)} étalon(s) ; 1 mm = {1 / a_:.2f} px)")
                    if len(cal_et) >= 2:
                        for p_, m_ in cal_et:
                            print(f"   contrôle : étalon {m_:.3f} mm → mesuré {a_ * p_ + b_:.4f} mm (écart {a_ * p_ + b_ - m_:+.4f})")
                    cal_px = None
                if moy is not None and res["ok"] and res["O"] is not None:   # moyenne en cours (touche a)
                    O = res["O"]
                    nan, Pg = float("nan"), O["perigee"]
                    moy.append((calib.axe(O["d1"]), calib.axe(O["d2"]), surface_oblong(O, calib),
                                calib.vd(O["d3"]["px"]) if O["d3"] else nan, calib.vd(O["d4"]["px"]) if O["d4"] else nan,
                                calib.vd(Pg["d5"]) if Pg else nan, calib.vl(Pg["dist_centre"]) if Pg else nan,
                                *((lambda F: (F["D_G"], F["D_P"], F["S"]))(res["Fr"]) if res.get("Fr")
                                  else (nan, nan, nan)),
                                *((lambda S_: (S_["moy"], S_["var"]))(stats_zone(res.get("Z"), calib)) if res.get("Z") is not None
                                  else (nan, nan))))
                    if len(moy) >= N_MOYENNE:
                        a = np.array(moy)
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore", RuntimeWarning)
                            sd = np.nanstd(a, axis=0, ddof=1); mo = np.nanmean(a, axis=0)
                        u = "mm" if calib.ok else "px"
                        print(f"\n=== MOYENNE sur {len(a)} images ({u}) : valeur ± écart-type (répétabilité) ===")
                        dernier_moy = [f"MOYENNE {len(a)} images ({u}) : valeur +/- ecart-type"]
                        for nom, m_, s_ in zip(("d1", "d2", "surface oblong", "d3", "d4", "d5 (perigee)", "perigee->centre",
                                                "face grand D", "face petit D", "face surface", "zone D moyen",
                                                "zone variation"), mo, sd):
                            print(f"  {nom:20s} = {m_:10.4f} ± {s_:.4f}")
                            if nom in ("face surface", "zone D moyen", "zone variation"):
                                dernier_moy.append(f"  {nom} = {m_:.3f} +/- {s_:.3f}")
                        moy = None
                etat = list(dernier_moy)                                  # texte en plus pour la fenêtre 4
                if moy is not None:
                    etat = [f"Moyenne en cours : {len(moy)}/{N_MOYENNE} - ne bouge pas la branche"]
                if cal_px is not None:
                    etat.append(f"CALIBRATION camera {cal_cible} etalon {ref_mm:.3f} mm : {len(cal_px)}/{N_MOYENNE} - ne bouge pas")
                etat.append(f"Session {session.debut} : {session.n} mesure(s) enregistree(s) (s = +1 ligne)")
                etat.append(f"Anti-vibration : {stab.n}/{N_STAB} images" + (" - STABLE (fige)" if stab.n >= N_STAB else " - en cours...") + ("" if ANTI_VIBRATION_TOUJOURS else "  (f = arreter)") if stab_actif
                            else "Anti-vibration ARRETEE (f = activer)")
                if montrer_P:
                    P = res["P"]
                    etat.append(f"[reglages] flou {2 * FLOU + 1}, morpho {2 * MORPHO + 1}, contraste min {CONTRASTE_MIN}, "
                                f"bord noeud {BORD_NOEUD_PCT:.0f} %, lissage {P.get('lissage_px', 0):.1f} px")
                dessin = vue_camera(res)                                  # image pleine résolution (pour s)
                stable = stab_actif and stab.n >= N_STAB                  # image figée = branche immobile
                if analyse_on and stable and res.get("ok"):              # garde la dernière bonne analyse (pour figer)
                    dernier_bon = res
                Fr1 = res.get("Fr") or {}                                 # FACE COUPÉE PRÉDITE par la caméra 1
                face1 = {"S": Fr1.get("S"), "G": Fr1.get("D_G"), "P": Fr1.get("D_P")}   # surface, grand D, petit D
                cat_d = categorie_diametre(face1["P"]) if calib.ok else None    # catégorie (petit D) en direct
                if enreg_on and registre.voir(res, stable, calib, src, f"{stab.n}/{N_STAB}", dessin):   # 1 ligne par branche (auto)
                    comparateur.nouvelle_cam1(registre.n, face1, calib.ok)     # → attend la caméra 2
                if mes2 is not None and cal_px is None and cam2_on:       # caméra 2 → fin de la branche ?
                    comparateur.voir_cam2(mes2, stab2.n >= N_STAB, calib2.ok, lambda: vue_cam2(mes2))
                cat = categorie_oblong(res)                               # catégorie affichée en direct
                etat.append(f"Categorie : {cat['num']} - {cat['nom']} (d1/d2 = {cat['rapport']:.2f})" if cat
                            else "Categorie : -")
                etat.append(f"Enregistrement auto : {registre.n} branche(s)" + ("" if registre.arme else " - branche deja enregistree"))
                etat.append(f"Face predite cam 1 : petit D {cat_d['D']:.3f} mm -> categorie {cat_d['code']}" if cat_d
                            else "Face predite cam 1 : - (calibration ou coupe manquante)")
                dc = comparateur.dernier
                if comparateur.attend_cam2:
                    etat.append(f"Camera 2 : attend la branche {comparateur.attente['n']}"
                                + ("" if src2 is not None else " (PAS DE CAMERA 2 : option --cam2)"))
                elif dc:
                    c1, c2 = (dc["cam1"] or {}).get("cat"), (dc["cam2"] or {}).get("cat")
                    etat.append(f"Branche {dc['n']} : cam 1 {c1['code'] if c1 else '-'} / cam 2 {c2['code'] if c2 else '-'}"
                                + ("" if dc["identique"] is None else (" = MEME categorie" if dc["identique"] else " = DIFFERENTE"))
                                + f"   ({comparateur.n_identiques}/{comparateur.n} identiques)")
                ecran = mosaique(res, calib, etat)                        # les 4 fenêtres
                if fenetre:
                    cv2.imshow(fen, ecran)
                if ihm is not None and ihm.connecte:                      # → interface C# : mesures + image dessinée
                    stab_txt = f"{stab.n}/{N_STAB}" if stab_actif else "arretee"
                    trame = trame_vision(res, calib, donnees_mesure(res, calib, session.n, src, stab_txt),
                                         etat, session, REGLAGE, time.time())
                    op = vue_operateur(res)                               # page OPÉRATEUR : caméra recadrée sur la coupe
                    if op is None:                                        # pas de coupe trouvée : image caméra 1 entière
                        op = reduire(res["img"])                          # (on voit toujours ce que voit la caméra 1)
                    trame["operateur_jpeg"] = jpeg_base64(op)             # image dans le JSON (texte base64)
                    if mes2 is not None:                                  # CAMÉRA 2 EN DIRECT : image + mesure dessinée
                        trame["cam2_jpeg"] = jpeg_base64(reduire(vue_cam2(mes2)))
                    elif img2 is not None:                                # analyse cam 2 arrêtée : image BRUTE quand même
                        trame["cam2_jpeg"] = jpeg_base64(reduire(img2))   # (MAINTENANCE : régler EXPO CAM 2, Tesnim 21/12)
                    ok2 = bool(mes2 and mes2.get("ok"))
                    trame["cam2_direct"] = {                              # face RÉELLE vue par la caméra 2, en direct
                        "presente": src2 is not None, "ok": ok2, "unite": "mm" if calib2.ok else "px",
                        "S": mes2["S"] if ok2 else None, "G": mes2["G"] if ok2 else None,
                        "P": mes2["P"] if ok2 else None, "S_oblong": mes2["S_oblong"] if ok2 else None,
                        "cat": categorie_diametre(mes2["P"]) if (ok2 and calib2.ok) else None,
                        "msg": (mes2 or {}).get("msg", "")}
                    if ok2:                                               # DÉTAILS de l'oblong caméra 2 (MAINTENANCE, 22/12)
                        h2, w2 = mes2["img"].shape[:2]
                        cx2, cy2 = mes2["centre"]
                        k2 = calib2.vl(1.0)                               # mm par pixel (1 si pas calibrée)
                        trame["cam2_direct"].update(
                            G_px=round(mes2["G_px"], 2), P_px=round(mes2["P_px"], 2),
                            rapport=round(mes2["G"] / mes2["P"], 3) if mes2["P"] else None,     # grand / petit
                            D_eq=round(calib2.vd(mes2["D_eq_px"]), 4),                          # disque de même surface
                            centre_px=[round(cx2, 1), round(cy2, 1)],                           # centre de l'oblong (pixels)
                            decalage=[round((cx2 - w2 / 2) * k2, 3), round((cy2 - h2 / 2) * k2, 3)],   # / centre image
                            angle_G=round(mes2["angle_G"], 2), angle_P=round(mes2["angle_P"], 2),
                            larg_angle=tableau_court(mes2["larg_angles"][::4], 1),             # tous les 2°
                            larg=tableau_court(mes2["larg"][::4], 4))
                    me = trame["mesures"]                                 # page RÉSULTATS : carte CAMÉRA 2
                    cd2 = trame["cam2_direct"]
                    me.update(cam2_surface=cd2["S"], cam2_grand_D=cd2["G"], cam2_petit_D=cd2["P"],
                              cam2_surface_oblong=cd2["S_oblong"], cam2_unite=cd2["unite"],
                              cam2_categorie=(f"{cd2['cat']['code']} ({cd2['cat']['nom']})" if cd2["cat"] else None),
                              cam1_categorie=(f"{cat_d['code']} ({cat_d['nom']})" if cat_d else None))
                    dc = comparateur.dernier                              # dernière comparaison (page RÉSULTATS)
                    if dc:
                        me.update(cmp_branche=dc["n"], cmp_ecart_surface_pct=dc["ecart_S_pct"],
                                  cmp_ecart_grand_D=dc["ecart_G"], cmp_ecart_petit_D=dc["ecart_P"],
                                  cmp_verdict=("-" if dc["identique"] is None else
                                               ("MEME categorie" if dc["identique"] else
                                                f"DIFFERENTE ({dc['ecart_classes']:+d} classe)")))
                    trame["categorie"] = cat                              # {num, nom, rapport} ou None
                    trame["comparaison"] = comparateur.etat_ihm(            # carte COMPARAISON cam 1 / cam 2
                        face1, src2 is not None, calib.ok, calib2.ok, (mes2 or {}).get("msg", ""))
                    pc_, pg_ = res.get("point_centre"), res.get("perigee_xy")  # POINT ROUGE (milieu du nœud) et PÉRIGÉE
                    trame["mesures"]["point_rouge_x_px"] = float(pc_[0]) if pc_ is not None else None
                    trame["mesures"]["perigee_x_px"] = (float(0.5 * (pg_[0][0] + pg_[1][0])) if pg_ is not None else None)
                    trame["mesures"]["image_largeur_px"] = int(dessin.shape[1])
                    trame["registre"] = {"n": registre.n, "deja": not registre.arme,
                                         "stable": bool(stable), "stab": f"{stab.n}/{N_STAB}"}
                    ihm.publier(trame, dessin)
            except Exception as e:
                nom = f"{type(e).__name__}: {e}"
                if nom not in erreurs:                            # chaque erreur n'est écrite qu'une fois
                    erreurs.add(nom); print("[image ignorée]", nom)
                aff = cv2.resize(img, (2 * TUILE_W + 4, 2 * TUILE_H + 4))
                bandeau(aff, ["Image ignoree (branche qui bouge / floue)"])
                if fenetre:
                    cv2.imshow(fen, aff)
                if ihm is not None and ihm.connecte:
                    ihm.publier({"type": "vision", "ok": False, "message": "Image ignoree (branche qui bouge / floue)",
                                 "mesures": {}, "etat": [], "session": {"nom": session.debut, "n": session.n},
                                 "reglage": dict(REGLAGE), "unite": "mm" if calib.ok else "px", "t": time.time()}, img)
                res, dessin, ecran = None, img, aff
            k = lire_touche()
            if k == ord('q'):
                break
            elif k in (ord('u'), ord('i')):                           # angle de la COUPE simulée
                REGLAGE["coupe"] = float(np.clip(REGLAGE["coupe"] + (1 if k == ord('i') else -1), 0, 75))
                print(f"Angle de coupe : {REGLAGE['coupe']:.0f}°")
            elif k == ord('o'):                                       # sens de la coupe
                REGLAGE["sens"] = -REGLAGE["sens"]; print("Sens de la coupe inversé")
            elif k in (ord('j'), ord('k')):                           # angle de la ligne rouge
                REGLAGE["angle"] = float(np.clip(REGLAGE["angle"] + (1 if k == ord('k') else -1), 1, 89))
                print(f"Angle : {REGLAGE['angle']:.0f}°")
            elif k == ord('g'):                                       # graphique brut / lissé
                REGLAGE["lisse"] = not REGLAGE["lisse"]
            elif k == ord('f'):                                       # anti-vibration marche / arrêt
                if ANTI_VIBRATION_TOUJOURS:
                    print("Anti-vibration : toujours active (ANTI_VIBRATION_TOUJOURS = True)")
                else:
                    stab_actif = not stab_actif; stab = Stabilisateur()
                    print("Anti-vibration :", "activée" if stab_actif else "arrêtée")
            elif k == ord('p'):
                montrer_P = not montrer_P
            elif k in (ord('c'), ord('v')):                           # CALIBRATION : c = caméra 1, v = caméra 2
                if k == ord('v') and src2 is None:
                    print("Pas de caméra 2 (option --cam2) : calibration caméra 2 impossible.")
                    continue
                cal_cible = 1 if k == ord('c') else 2
                print(f"--- CALIBRATION CAMÉRA {cal_cible} ---")
                try:
                    ref_mm = float(input(("Place l'étalon (tige calibrée) à la place de la branche.\n" if cal_cible == 1 else
                                          "Place un DISQUE étalon (bout de tige calibrée coupé droit) EN FACE de la "
                                          "caméra 2, à la place de la face coupée.\n")
                                         + "Diamètre de l'étalon en mm (ex. 10.00) : ").replace(",", "."))
                    cal_px = []; print(f"Mesure de l'étalon sur {N_MOYENNE} images…")
                except ValueError:
                    print("Nombre invalide, calibration annulée.")
            elif k == ord('r'):                                       # repartir de zéro
                etalons, cal_px = [], None
                calib.ok, calib.a, calib.b = False, 1.0, 0.0
                if os.path.exists(fichier_cal):
                    d = json.load(open(fichier_cal, encoding="utf-8"))
                    for cle in ("mm_par_px", "decalage_diametre_mm", "etalons"):
                        d.pop(cle, None)
                    json.dump(d, open(fichier_cal, "w", encoding="utf-8"), indent=2)
                print("Calibration effacée → mesures en pixels.")
            elif k in (ord('+'), ord('='), ord('-')):                 # EXPO CAMÉRA 1 + / −
                if getattr(src, "expo", None) is None:                # photo (essai) : pas d'exposition
                    print("Caméra 1 : pas une caméra Basler, exposition impossible")
                else:
                    src.exposition(1 / 1.5 if k == ord('-') else 1.5)
                    REGLAGE["expo1_ms"] = src.expo / 1000
                    print(f"Exposition caméra 1 {src.expo / 1000:.2f} ms")
            elif k in (ord('<'), ord('>')):                           # EXPO CAMÉRA 2 − / + (Tesnim 21/12)
                if src2 is None or getattr(src2, "expo", None) is None:
                    print("Pas de caméra 2 Basler : exposition caméra 2 impossible")
                else:
                    src2.exposition(1.5 if k == ord('>') else 1 / 1.5)
                    REGLAGE["expo2_ms"] = src2.expo / 1000
                    print(f"Exposition caméra 2 {src2.expo / 1000:.2f} ms")
            elif k == ord('%'):                                       # bord caméra 2 : toujours lissé (Tesnim 23/12)
                print("Caméra 2 : bord toujours LISSÉ (touche % désactivée)")
            elif k == ord('a'):
                moy = []; print(f"Moyenne sur {N_MOYENNE} images…")
            elif k == ord('s'):                                       # UNE LIGNE de plus dans le CSV de la session
                stab_txt = f"{stab.n}/{N_STAB}" if stab_actif else "arretee"
                try:                                                  # un problème d'écriture ne doit pas arrêter la caméra
                    session.enregistrer(res, calib, src, stab_txt,
                                        images={"image": img, "resultat": dessin, "4fenetres": ecran})
                except Exception as e:
                    print("!! Enregistrement raté :", type(e).__name__, e)
    finally:
        session.fermer()                                              # q : fin de la session (nouveau CSV au prochain lancement)
        if ihm is not None:
            ihm.fermer()
        if proc_ihm is not None:                                      # ferme l'IHM C# lancée au démarrage
            from serveur_ihm import arreter_ihm
            arreter_ihm(proc_ihm)
        src.fermer()
        if src2 is not None:
            src2.fermer()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
