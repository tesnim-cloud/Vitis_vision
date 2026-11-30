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
- 30/11/2026 (nuit n° 2, tâche N6) : f10 (arrivée, -QF1, pôles -KM1, -QF2, -QF3) et f11 (-QF4 à -QF7, -XD1, -XD2,
  -H1, -H2) selon la « Spécification v1 » de memoire/04_REGLES_DESSIN.md. Symboles standard, champ 3 vide.
  Liaisons vers les folios pas encore dessinés : dictionnaires DEPART / ARRIVEE (renvoi posé quand les deux existent)
  et PE_DEST (peigne de terre du f10) ; centrage des folios 10 et plus à la toute fin.
"""
import os
import re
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
    ("10", "ARRIVEE ET PUISSANCE", "ARRIVEE 230 V, DIFFERENTIEL -QF1, CONTACTEUR -KM1, DISJONCTEURS 48 V ET 24 V"),
    ("11", "SERVICES 230 V", "DISJONCTEUR 5 V, PRISES RPI ET PC (OPTION), COMMANDE ET VOYANTS"),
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

# ======================================================================== outils des folios de schéma (10 et plus)
# Spécification v1 (memoire/04_REGLES_DESSIN.md, N5) : symboles standard, champ 3 (fabricant + référence) vide,
# champ 4 = seulement le sûr. Pas de numéros de fil en v1. Repère : préfixe = lettres du repère (QF1 -> QF).
DISJ_DIFF = "Disjoncteurs\\Disj Différentiel PN.xsy"     # 1 -> 2 : N (pôle sans déclencheur), 3 -> 4 : L (lu au .xsy)
DISJ = "Disjoncteurs\\Disjoncteur PN.xsy"                # idem
CONTACTEUR_2P = "Contacteurs\\Contacteur bipolaire.xsy"
VOYANT = "Signalisation et voyants\\Voyant.xsy"
PRISE = "Prises de courant\\Prise de courant MONO armoire.xsy"   # 1, 2 en haut ; 3 = PE en bas
BORNE = "Bornes - Standard\\Borne 4 mm.xsy"
BORNE_PE = "CUSTOM\\Borne_4mm_terre_vert-jaune.xsy"


def W(f, pts, t):
    return g.wire(F[f], pts, t)


def pose(xsy, rep, f, x, y, des="", carac="", loc="A1", **kw):
    """Appareil : fonction (champ 2) et caractéristiques sûres (champ 4) ; référence vide (matériel non reçu)."""
    kw.setdefault("prefix", re.match(r"[A-Z]+", rep).group(0))
    kw.setdefault("wrap", 22)
    return g.place(xsy, rep, F[f], x, y, champs={2: des, 3: "", 4: carac}, ref=("", "", ""), loc=loc, **kw)


def borne(rep, f, x, y, des="", pe=False, fpos=(100, -250)):
    """Borne 4 mm verticale (comme TTK) : broche 1 en (x, y), broche 2 en (x, y + 400) ; repère seul affiché."""
    return g.place(BORNE_PE if pe else BORNE, rep, F[f], x, y,
                   champs={2: des, 4: "borne de terre vert/jaune" if pe else ""}, ref=(), compact=True,
                   rep_size=150, fpos=fpos, loc="A1", prefix="X")


# Liaisons entre folios. Un folio pas encore dessiné ne peut pas recevoir de renvoi : le départ est noté ici et le
# renvoi est posé à la fin quand l'arrivée existe (clé commune, ex. « G1:L » ; N7-N9 remplissent ARRIVEE).
DEPART, ARRIVEE = {}, {}       # clé -> (folio, point, type de fil)
PE_DEST = []                   # (folio, point) : fil PE court d'un appareil, renvoyé vers le peigne de terre du f10


def depart(cle, f, pt, t):
    DEPART[cle] = (f, tuple(pt), t)


def arrivee(cle, f, pt, t):
    ARRIVEE[cle] = (f, tuple(pt), t)


# ======================================================================== 10 ARRIVEE ET PUISSANCE
f = "10"
XN10, XL10, XPE10 = 5200, 6000, 6800             # N à gauche, L, PE à droite (pas de croisement avec le peigne de terre)
g.cadre(F[f], 4000, 1400, 11200, 2400, width=20, dashed=True)
texte(f, 4200, 1500, "ARRIVEE RESEAU 230 V MONO + PE - 50 Hz", 250, 0, 1)
texte(f, 4200, 1950, "Rallonge, fiche 2P+T (sectionnement)", 200)
B10 = {"N": borne("X10.12", f, XN10, 4400, "Arrivée réseau : neutre"),
       "L": borne("X10.13", f, XL10, 4400, "Arrivée réseau : phase"),
       "PE": borne("X10.11", f, XPE10, 4400, "Arrivée réseau : terre", pe=True)}
for (t, b), x in zip(B10.items(), (XN10, XL10, XPE10)):
    W(f, [(x, 2400), b["1"]], t)
g.cable(F[f], 0, 0, 3200, "W1", "3G", "Rallonge", [XN10, XL10], ovale=True, blinde=False, vj=[XPE10], droite=True)
qf1 = pose(DISJ_DIFF, "QF1", f, XN10, 6000, "Disjoncteur différentiel de tête", "1P+N - 30 mA", fpos=(1400, 600))
W(f, [B10["N"]["2"], qf1["1"]], "N")
W(f, [B10["L"]["2"], qf1["3"]], "L")
# pôles de -KM1 (bobine et arrêt d'urgence : f12) ; N sur 1/L1 - 2/T1, L sur 3/L2 - 4/T2 (N à gauche partout) [H]
km1 = pose(CONTACTEUR_2P, "KM1", f, XN10, 10800, "Contacteur de puissance (AU)", "2P - bobine 230 V CA (f12)",
           fpos=(1400, 400))
W(f, [qf1["2"], km1["1/L1"]], "N")
W(f, [qf1["4"], km1["3/L2"]], "L")
# services 230 V (f11) : piqués entre -QF1 et -KM1, non coupés par l'arrêt d'urgence
SERV10 = {"L": W(f, [(XL10, 9200), (13200, 9200)], "L"), "N": W(f, [(XN10, 10000), (13200, 10000)], "N")}
texte(f, 11600, 8500, "Services 230 V", 220, 0, 1)
# sous -KM1 : -QF2 (48 V) dans l'axe, -QF3 (24 V) à côté
qf2 = pose(DISJ, "QF2", f, XN10, 14400, "Disjoncteur alimentation 48 V", "1P+N", fpos=(1400, 600))
qf3 = pose(DISJ, "QF3", f, 10400, 14400, "Disjoncteur alimentation 24 V", "1P+N", fpos=(1400, 600))
W(f, [km1["2/T1"], qf2["1"]], "N")
W(f, [km1["4/T2"], qf2["3"]], "L")
W(f, [(XL10, 13200), (qf3["3"].x, 13200), qf3["3"]], "L")
W(f, [(XN10, 13600), (qf3["1"].x, 13600), qf3["1"]], "N")
for q, cle in ((qf2, "G1"), (qf3, "G2")):       # vers -G1 (f20) et -G2 (f21) : renvois posés par N8 / N9
    depart(cle + ":N", f, W(f, [q["2"], (q["2"].x, 17600)], "N"), "N")
    depart(cle + ":L", f, W(f, [q["4"], (q["4"].x, 17600)], "L"), "L")

# ======================================================================== 11 SERVICES 230 V
f = "11"
XL11 = 3200
BUS11 = {"L": 2400, "N": 3200}
Q11 = {}
for rep, x, des in (("QF4", 4000, "Disjoncteur alimentation 5 V"), ("QF5", 9200, "Disjoncteur prise RPi (option)"),
                    ("QF6", 14400, "Disjoncteur prise PC vision (option)"),
                    ("QF7", 19600, "Disjoncteur commande et voyants")):
    q = Q11[rep] = pose(DISJ, rep, f, x, 4400, des, "1P+N", fpos=(1400, 600))
    W(f, [(q["1"].x, BUS11["N"]), q["1"]], "N")
    W(f, [(q["3"].x, BUS11["L"]), q["3"]], "L")
W(f, [(XL11, BUS11["L"]), (Q11["QF7"]["3"].x, BUS11["L"])], "L")
W(f, [(XL11, BUS11["N"]), (Q11["QF7"]["1"].x, BUS11["N"])], "N")
for t in ("L", "N"):
    g.renvoi(F["10"], SERV10[t], F[f], (XL11, BUS11[t]), t)
# -QF4 -> -G3 (f22)
depart("G3:N", f, W(f, [Q11["QF4"]["2"], (Q11["QF4"]["2"].x, 7600)], "N"), "N")
depart("G3:L", f, W(f, [Q11["QF4"]["4"], (Q11["QF4"]["4"].x, 7600)], "L"), "L")
# prises en option (choix au montage, 05 B9) : N sur 1, L sur 2 [H] ; PE en renvoi vers le f10
for rep, qrep, des in (("XD1", "QF5", "Prise RPi (option)"), ("XD2", "QF6", "Prise PC vision (option)")):
    q = Q11[qrep]
    xd = pose(PRISE, rep, f, q["2"].x, 8800, des, "2P+T", fpos=(1400, 400))
    W(f, [q["2"], xd["1"]], "N")
    W(f, [q["4"], xd["2"]], "L")
    PE_DEST.append((f, W(f, [xd["3"], (xd["3"].x, xd["3"].y + 800)], "PE")))
# -QF7 : voyants -H1 (intérieur) et -H2 (porte, une borne de chaque côté comme TTK) ; départ L / N vers le f12
q7 = Q11["QF7"]
XH1, XH2 = 21600, 25200
LV, NV = 7600, 12800                              # barres locales L (haut) et N (bas) des voyants
W(f, [q7["4"], (q7["4"].x, 14400)], "L")
W(f, [q7["2"], (q7["2"].x, 14400)], "N")
W(f, [(q7["4"].x, LV), (XH2, LV)], "L")
W(f, [(q7["2"].x, NV), (XH2, NV)], "N")
h1 = pose(VOYANT, "H1", f, XH1, 9200, "Voyant intérieur : tension armoire", "230 V CA", fpos=(600, 400))
W(f, [(XH1, LV), h1["X1"]], "L")
W(f, [h1["X2"], (XH1, NV)], "N")
b1121 = borne("X11.21", f, XH2, 8000, "Voyant porte -H2 : phase")
b1122 = borne("X11.22", f, XH2, 11600, "Voyant porte -H2 : neutre", fpos=(-700, -250))
h2 = pose(VOYANT, "H2", f, XH2, 9200, "Voyant porte : tension armoire", "230 V CA", fpos=(600, 400))
W(f, [(XH2, LV), b1121["1"]], "L")
W(f, [b1121["2"], h2["X1"]], "L")
W(f, [h2["X2"], b1122["1"]], "N")
W(f, [b1122["2"], (XH2, NV)], "N")
depart("f12:L", f, (q7["4"].x, 14400), "L")     # arrêt d'urgence -S1 et bobine -KM1 (f12, tâche N7)
depart("f12:N", f, (q7["2"].x, 14400), "N")

# ======================================================================== liaisons entre folios, terre, centrage
# (à garder en fin de script : les folios ajoutés plus haut remplissent ARRIVEE et PE_DEST)
for cle, (fa, pa, t) in DEPART.items():
    if cle in ARRIVEE:
        fb, pb, _ = ARRIVEE[cle]
        g.renvoi(F[fa], pa, F[fb], pb, t)
# terre : peigne à droite de l'arrivée (comme TTK f10) ; un départ PE par appareil, dans l'ordre des folios
f = "10"
PE_DEST.sort(key=lambda d: int(d[0]))
if PE_DEST:
    xs = [10400 + 800 * i for i in range(len(PE_DEST))]
    W(f, [B10["PE"]["2"], (xs[-1], B10["PE"]["2"].y)], "PE")
    for x, (fd, pt) in zip(xs, PE_DEST):
        g.renvoi(F[f], W(f, [(x, B10["PE"]["2"].y), (x, B10["PE"]["2"].y + 800)], "PE"), F[fd], pt, "PE")
    texte(f, xs[0], B10["PE"]["2"].y - 600, "Terre PE vers les appareils", 220, 0, 1)
# contenu centré ; folios à barres L / N en haut (f11) : centrage horizontal seul
for n, _, _ in FOLIOS:
    if int(n) >= 10:
        g.centrer(F[n], vertical=n not in ("11",))

# ======================================================================== écriture et contrôle
g.write(SORTIE)
pb = check(g, SORTIE)
print(f"{len(g.folios)} folios, {len(g.symbols)} symboles, {len(g.wires)} fils, {len(g.renvois)} renvois")
print(f"{len(pb)} problème(s) de contrôle")
for p in pb:
    print(" -", p)
