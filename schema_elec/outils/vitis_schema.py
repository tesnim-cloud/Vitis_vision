"""Schéma électrique de la machine vision 1 (Vitis Optima), généré pour WinRelais 2.6b Expert.

Usage : python vitis_schema.py [sortie.xrs]
Variables : VITIS_LIB (librairie WinRelais du PC), VITIS_DATE (JJ/MM/AAAA, cartouche), VITIS_IMAGES (dossier des images
écrit dans le .xrs ; défaut : chemin complet de schema_elec/schema/images).
Écrit le schéma puis affiche le contrôle (équipotentielles, géométrie, xrs_tool.verifier).

Méthode et règles : memoire/07_METHODE_TRAVAIL.md et memoire/04_REGLES_DESSIN.md (reprises de TTK).
Numéro de folio interne = numéro affiché (pas de table NUMFOL comme sur TTK) [H 30/11].

Historique
- 30/11/2026 (nuit, brouillon v0) : garde, sommaire, synoptique. Les autres folios attendent les références du matériel
  acheté (memoire/05_POINTS_OUVERTS.md, A1 à A8). Aucune référence inventée, aucune note sur les folios.
"""
import os
import sys

from xrs_gen import Gen, check

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "..", "schema", "generes", "brouillon", "VITIS_genere.xrs")
MODELE = os.path.join(ICI, "..", "schema", "modele", "SCHEMA_ELEC_VITIS.xrs")
IMG = os.environ.get("VITIS_IMAGES") or os.path.normpath(os.path.join(ICI, "..", "schema", "images"))

g = Gen(MODELE)

# ------------------------------------------------------------------ folios (plan [H] : memoire/04_REGLES_DESSIN.md)
FOLIOS = [
    ("01", "PAGE DE GARDE", "DOSSIER DE SCHEMAS ELECTRIQUES - MACHINE VISION 1"),
    ("02", "SOMMAIRE", "LISTE DES FOLIOS"),
    ("03", "SYNOPTIQUE", "ARCHITECTURE PAR LIEU : RESEAU, ARMOIRE +A1, HORS ARMOIRE, MACHINE +M, PUPITRE +P1"),
]
F = {n: g.folio(n, t, d) for n, t, d in FOLIOS}


def texte(f, x, y, txt, size=250, color=0, bold=0):
    g.texte(F[f], x, y, txt, size, color, bold)


# ======================================================================== 01 page de garde
texte("01", 4000, 3600, "MACHINE VISION 1 - VITIS OPTIMA", 900, 0, 1)
texte("01", 4000, 5000, "DOSSIER DE SCHEMAS ELECTRIQUES", 600, 0, 1)
# client : à fournir par Julien (05, A5) ; pas de ligne tant qu'il n'est pas connu
g.tableau(F["01"], 4000, 7600, [6000, 10000], 500, [
    ["Caractéristiques d'alimentation", ""],
    ["Réseau", "230 V monophasé, phase + neutre + PE (rallonge -W1)"],
    ["Protection de tête", "-QF1 : disjoncteur différentiel 30 mA"],
], size=250)
# deux cadres de logo : Vitis Optima (logo à fournir par Julien, 05 A4) et BEBL (logo repris de TTK)
LOGOS = [(8400, None), (16400, ("logo_BEBL.jpg", 5806, 2615, 2221))]
for x_, logo in LOGOS:
    g.cadre(F["01"], x_, 12400, x_ + 6400, 16400, width=20)
    if logo:
        nom_, w_, h_, r_ = logo
        g.logos.append((F["01"], x_ + (6400 - w_) // 2, 12400 + (4000 - h_) // 2, w_, h_, os.path.join(IMG, nom_), r_))

# ======================================================================== 02 sommaire (généré depuis FOLIOS)
rows = [["N°", "Titre", "Description"]] + [[n, t, d] for n, t, d in FOLIOS]
g.tableau(F["02"], 1600, 1600, [1600, 9200, 16800], 600, rows, size=260)

# ======================================================================== 03 synoptique par lieu (comme TTK v37)
SY = F["03"]


def bloc(x1, y1, x2, lignes):
    """Cadre + titre en gras + lignes ; rend (x1, y1, x2, y2). Refuse un texte plus large que le cadre."""
    y2 = y1 + 360 * len(lignes) + 300
    g.cadre(SY, x1, y1, x2, y2, width=30)
    for i, t in enumerate(lignes):
        sz = 240 if i == 0 else 210
        if len(t) * sz * 0.55 > x2 - x1 - 400:
            raise SystemExit(f"f03 : texte trop long pour son cadre : {t}")
        texte("03", x1 + 200, y1 + 150 + 360 * i, t, sz, 0, 1 if i == 0 else 0)
    return (x1, y1, x2, y2)


def fleche(pts):
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        g.ligne(SY, xa, ya, xb, yb, width=30)
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    dx, dy = (xb > xa) - (xb < xa), (yb > ya) - (yb < ya)
    for k in (-1, 1):
        g.ligne(SY, xb - 250 * dx + 150 * k * dy, yb - 250 * dy + 150 * k * dx, xb, yb, width=30)


def lieu(x1, y1, x2, y2, titre):
    g.cadre(SY, x1, y1, x2, y2, width=30, dashed=True)
    texte("03", x1 + 200, y1 + 150, titre, 280, 0, 1)


def liaison(xa, xb, y, txt):
    fleche([(xa, y), (xb, y)])
    texte("03", xa + 150, y - 300, txt, 200)


# réseau (à gauche)
lieu(1600, 1600, 6800, 5600, "RESEAU")
bloc(1900, 2300, 6500, ["ARRIVEE", "230 V monophasé + PE", "rallonge coupée -W1"])
# armoire +A1 (au centre)
XA1, XA2 = 9600, 18800
lieu(XA1, 1600, XA2, 19200, "ARMOIRE +A1")
BLOCS_A1 = (["PROTECTION", "-QF1 différentiel 30 mA", "un disjoncteur par prise et par alimentation"],
            ["PRISES ET VOYANTS 230 V", "-XD1 prise RPi, -XD2 prise PC vision (option)", "-H1 voyant intérieur, -H2 voyant de porte"],
            ["ARRET D'URGENCE", "-S1 AU (NC) -> bobine du contacteur -KM1", "-KM1 coupe les alimentations 48 V et 24 V"],
            ["48 V", "-G1 alimentation 48 V", "-U1 / -U2 drivers JK-DM860H"],
            ["24 V", "-G2 alimentation 24 V (électrovannes)"],
            ["5 V", "ligne 5 V vers l'entrée 5 V du PCB de la RPi"])
YA = 2300
GAP = (19200 - 400 - YA - sum(360 * len(l_) + 300 for l_ in BLOCS_A1)) // (len(BLOCS_A1) - 1) // 10 * 10
BL = []
for lignes in BLOCS_A1:
    BL.append(bloc(XA1 + 300, YA, XA2 - 300, lignes))
    YA = BL[-1][3] + GAP
# hors armoire (à droite)
XM1, XM2 = 22000, 29200
lieu(XM1, 1600, XM2, 6400, "HORS ARMOIRE")
cde = bloc(XM1 + 300, 2300, XM2 - 300, ["COMMANDE", "-K1 Raspberry Pi 5 + PCB", "mini PC vision"])
lieu(XM1, 7600, XM2, 13600, "MACHINE +M")
mac = bloc(XM1 + 300, 8300, XM2 - 300, ["APPAREILS", "-M1 translation, -M2 mandrin", "-YV1 à -YV4 électrovannes", "caméra 1"])
lieu(XM1, 14800, XM2, 19200, "PUPITRE +P1")
pup = bloc(XM1 + 300, 15500, XM2 - 300, ["APPAREILS", "boutons", "voyants pilotés par la RPi"])
# liaisons (sens de l'énergie)
liaison(6800, XA1, 4400, "-W1 230 V")
liaison(XA2, XM1, 4400, "5 V / prises")
liaison(XA2, XM1, 10000, "48 V moteurs")
liaison(XA2, XM1, 11600, "24 V électrovannes")

# ======================================================================== écriture et contrôle
g.write(SORTIE)
pb = check(g, SORTIE)
print(f"{len(g.folios)} folios, {len(g.symbols)} symboles, {len(g.wires)} fils, {len(g.renvois)} renvois")
print(f"{len(pb)} problème(s) de contrôle")
for p in pb:
    print(" -", p)
