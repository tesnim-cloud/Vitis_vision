"""Contrôle par calcul des chevauchements sur un .xrs : numéros de fil et de brin, textes de câble, textes libres,
champs de symbole, renvois, fils. Usage : python xrs_chevauchements.py <fichier.xrs> [numéros de folio].
Largeurs de texte estimées avec la chasse Arial (xrs_gen.largeur). Le fichier n'est jamais modifié."""
import sys
import xrs_tool as T
from xrs_gen import RENVOI_L, RENVOI_W, largeur
SEP = "\u00b7"
P = sys.argv[1]
m = T.parse(P)
L = open(P, "rb").read().decode("utf-8-sig").replace("\r\n", "\n").split("\n")
num = {f["index"]: f["numero"] for f in m["folios"]}
box = {k: [] for k in num}
zone = {k: [] for k in num}     # v38 : ellipses / repères de câble, bords des cadres pointillés (pas de texte dessus)
W = largeur                     # chasse Arial (02/11), plus juste que 0,55 par caractère
# numéros de fil
# Vitis (30/11) : section absente tant que le schéma n'est pas numéroté (on saute sur le ¤#FIN¤ final)
i = L.index("\u00a4#Numero\u00a4") + 1 if "\u00a4#Numero\u00a4" in L else L.index("\u00a4#FIN\u00a4", len(L) - 3)
while not L[i].startswith("\u00a4#"):
    f = L[i].split(SEP)
    if len(f) > 7:
        x, y, t, k, s, a = int(f[0]), int(f[1]), f[2], int(f[3]), int(f[6]), int(f[7])
        box[k].append(("fil " + t, (x, y - W(t, s), x + s, y) if a == 90 else (x, y, x + W(t, s), y + s)))
    i += 1
# textes libres
for t in m["textes"]:
    if t.get("texte"):
        s = t.get("taille", 200) or 200
        box[t["folio"]].append(("txt " + t["texte"][:28], (t["x"], t["y"], t["x"] + W(t["texte"], s), t["y"] + s)))
# champs visibles
i = 0
while i < len(L):
    if L[i].startswith("\u00a4#Symbole" + SEP):
        k = int(L[i + 3].split(SEP)[8])
        rep = L[i + 4].split(SEP)[0]
        for j in range(i + 4, i + 12):
            f = L[j].split(SEP)
            if f[3] == "1" and f[0]:
                s = int(f[6] or 300)
                x = int(f[1]) - {"6": W(f[0], s) // 2, "2": W(f[0], s)}.get(f[4], 0)   # v42 : accroché à droite (2)
                box[k].append((f"{rep}:{f[0][:24]}", (x, int(f[2]), x + W(f[0], s), int(f[2]) + s)))
        i += 12
    elif L[i].startswith("\u00a4#DefCable"):
        k = int(L[i + 2].split(SEP)[0])
        rep = L[i + 6].split(SEP)[0]
        # v38 : dessins du câble faits par WinRelais (relevés sur les captures de Julien du 23/11, grille = 400)
        g2 = L[i + 2].split(SEP)
        cx1, cy, cx2 = int(g2[1]), int(g2[2]), int(g2[3])
        if L[i + 4].split(SEP)[2] in ("2", "3", "4", "5"):        # blindé : ellipse autour du trait
            zone[k].append((f"ellipse {rep}", (cx1 - 250, cy - 350, cx2 + 250, cy + 350), rep))
        f6 = L[i + 6].split(SEP)
        if f6[3] == "1":                                          # cadre arrondi du repère (même pour court=True)
            s6, rx, ry = int(f6[6] or 300), int(f6[1]), int(f6[2])
            w6 = W(f6[0], s6)
            if f6[4] == "6":
                rx -= w6 // 2
            zone[k].append((f"repere {rep}", (rx - 150, ry - 100, rx + w6 + 150, ry + s6 + 100), rep))
        for j in (6, 7, 8):
            f = L[i + j].split(SEP)
            if f[0] and f[3] == "1":
                s = int(f[6] or 200)
                box[k].append((f"cable {rep}:{f[0][:24]}", (int(f[1]), int(f[2]), int(f[1]) + W(f[0], s), int(f[2]) + s)))
        j = i + 9
        while not L[j].startswith("\u00a4#BrinCable"):
            j += 1
        j += 4
        while L[j].count(SEP) == 4 and not L[j].startswith("\u00a4"):
            f = L[j].split(SEP)
            box[k].append((f"brin {rep}.{f[2]}", (int(f[0]), int(f[1]) - 300, int(f[0]) + 170, int(f[1]))))
            j += 1
        i = j
    else:
        i += 1
# v42 (Julien 26/11 : numéros dans un symbole, sur les points rouges ou les noms des broches) : corps des symboles,
# textes dessinés dans le symbole (BK, GN...), noms des broches affichés, points de connexion des broches.
# Ces zones sont contrôlées contre les numéros de fil, les textes libres et entre noms de broches.
corps = {k: [] for k in num}
i = 0
while i < len(L):
    if L[i].startswith("¤#Symbole" + SEP):
        info = L[i + 3].split(SEP)
        k, noms_ = int(info[8]), info[5] == "1"
        rep = L[i + 4].split(SEP)[0]
        j, sec, xs, ys = i + 1, None, [], []
        while L[j] != "¤#FIN¤":
            if L[j].startswith("¤#"):
                sec = L[j]
            else:
                f = L[j].split(SEP)
                if sec == "¤#Contour¤" and len(f) > 4:
                    xs += [int(f[0]), int(f[2])]
                    ys += [int(f[1]), int(f[3])]
                elif sec == "¤#Arc¤" and len(f) > 3 and f[2]:
                    xs += [int(f[0]) - int(f[2]), int(f[0]) + int(f[2])]
                    ys += [int(f[1]) - int(f[2]), int(f[1]) + int(f[2])]
                elif sec == "¤#MDessin¤" and len(f) > 5 and f[5]:
                    s = int(f[4] or 150)
                    box[k].append((f"dessin {rep}:{f[5][:20]}", (int(f[1]), int(f[2]), int(f[1]) + W(f[5], s), int(f[2]) + s)))
                elif sec == "¤#Broche¤" and len(f) > 13:
                    px, py = int(f[1]), int(f[2])
                    corps[k].append((f"point {rep}:{f[0]}", (px - 60, py - 60, px + 60, py + 60)))
                    if noms_ and f[0]:
                        s = int(f[13] or 200)
                        box[k].append((f"broche {rep}:{f[0]}", (int(f[5]), int(f[6]), int(f[5]) + W(f[0], s), int(f[6]) + s)))
            j += 1
        if xs:
            corps[k].append((f"corps {rep}", (min(xs) + 30, min(ys) + 30, max(xs) - 30, max(ys) - 30)))
        i = j
    i += 1
# cadres pointillés (v38) : les 4 bords
if "¤#DSansTexte¤" in L:
    i = L.index("¤#DSansTexte¤") + 1
    while i < len(L) and not L[i].startswith("¤"):
        f = L[i].split(SEP)
        if len(f) > 9 and f[4] == "0" and f[9] == "2":
            x1, y1, x2, y2, k = int(f[0]), int(f[1]), int(f[2]), int(f[3]), int(f[5])
            x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
            for n_, b_ in (("haut", (x1, y1 - 40, x2, y1 + 40)), ("bas", (x1, y2 - 40, x2, y2 + 40)),
                           ("gauche", (x1 - 40, y1, x1 + 40, y2)), ("droite", (x2 - 40, y1, x2 + 40, y2))):
                zone[k].append((f"cadre {n_} {x1},{y1}", b_, None))
        i += 1
# renvois
def dirs(k, x, y):
    for w in m["fils"]:
        if w["folio"] == k:
            if (w["x1"], w["y1"]) == (x, y): return (w["x2"] - x, w["y2"] - y)
            if (w["x2"], w["y2"]) == (x, y): return (w["x1"] - x, w["y1"] - y)
    return (0, 1)
for r in m["renvois"]:
    for k, x, y, t in ((r["folioA"], r["xA"], r["yA"], r["texteA"]), (r["folioB"], r["xB"], r["yB"], r["texteB"])):
        d = dirs(k, x, y)
        if d[0] > 0: b = (x - RENVOI_L, y - RENVOI_W, x, y + RENVOI_W)
        elif d[0] < 0: b = (x, y - RENVOI_W, x + RENVOI_L, y + RENVOI_W)
        elif d[1] > 0: b = (x - RENVOI_W, y - RENVOI_L, x + RENVOI_W, y)
        else: b = (x - RENVOI_W, y, x + RENVOI_W, y + RENVOI_L)
        box[k].append((f"renvoi {t}@{x},{y}", b))
ov = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
# --marge=N (v38) : écart minimal voulu entre un texte et une ellipse, un repère ou un bord de cadre
MARGE = next((int(a.split("=")[1]) for a in sys.argv[2:] if a.startswith("--marge=")), 0)
only = [a for a in sys.argv[2:] if a != "-v" and not a.startswith("--marge")]
tot = 0
for k, lst in box.items():
    if only and num[k] not in only:
        continue
    if not "10" <= num[k] <= "69":
        continue
    out = []
    for a in range(len(lst)):
        for b in range(a + 1, len(lst)):
            if ov(lst[a][1], lst[b][1]):
                out.append(f"  {lst[a][0]} x {lst[b][0]}" + (f" {lst[a][1]} {lst[b][1]}" if "-v" in sys.argv else ""))
    # textes traversés par un fil
    for n, b in lst:
        if n.startswith(("renvoi",)):
            continue
        for w in m["fils"]:
            if w["folio"] != k:
                continue
            seg = (min(w["x1"], w["x2"]) - 1, min(w["y1"], w["y2"]) - 1, max(w["x1"], w["x2"]) + 1, max(w["y1"], w["y2"]) + 1)
            if ov(b, seg):
                if n.startswith("fil ") and (w["x1"] == b[0] or w["y1"] == b[1]):
                    continue
                if n.startswith("brin"):
                    continue
                out.append(f"  {n} traversé par fil {(w['x1'], w['y1'])}-{(w['x2'], w['y2'])}")
                break
    # v38 : numéros, textes, champs, brins et textes des autres câbles sur une ellipse, un repère ou un bord de cadre
    for zn, zb, zrep in zone[k]:
        zb = (zb[0] - MARGE, zb[1] - MARGE, zb[2] + MARGE, zb[3] + MARGE)
        for n, b in lst:
            if zrep and (n.startswith(f"cable {zrep}:") or n.startswith(f"brin {zrep}.")):
                continue
            if zrep and zn.startswith("ellipse") and n.startswith("brin"):
                continue
            if ov(zb, b):
                out.append(f"  {n} x {zn}" + (f" {b} {zb}" if "-v" in sys.argv else ""))
    # v42 : numéros de fil et textes libres sur le corps d'un symbole ou sur un point de connexion
    for zn, zb in corps.get(k, []):
        for n, b in lst:
            if n.startswith(("fil ", "txt ")) and ov(zb, b):
                out.append(f"  {n} x {zn}" + (f" {b} {zb}" if "-v" in sys.argv else ""))
    # renvois / fils des autres : renvoi traversé
    if out:
        print(f"--- f{num[k]} : {len(out)}")
        print("\n".join(out))
        tot += len(out)
print("total", tot)
