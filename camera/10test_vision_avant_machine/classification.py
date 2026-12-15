# -*- coding: utf-8 -*-
"""
classification.py — CATÉGORIE DE FORME de chaque branche + COMPARAISON caméra 1 / caméra 2.

Idée :
    • CATÉGORIE = FORME de l'oblong = allongement r = d1 / d2 (grand diamètre / petit diamètre), LA MÊME pour les
      2 caméras (c'est la catégorie de la caméra 1 : 1 Rond … 5 Hors norme). Sans unité : marche avec OU sans
      calibration (en pixels comme en mm) ;
    • CAMÉRA 1 (avant la coupe) : son oblong (d1, d2) — ou la face coupée PRÉDITE, au choix (COMPARER_CAM1 dans
      vitis_vision.py) ;
    • CAMÉRA 2 (après la coupe), EN FACE de la face coupée : l'oblong ORANGE (face entière, écorce comprise) ;
      si l'écorce n'est pas mesurée, l'oblong JAUNE (bois) ;
    • on COMPARE : même catégorie ? écart du rapport d1/d2 ; écarts de surface (%), grand D et petit D (mm) si les
      2 caméras sont calibrées (en pixels, les 2 caméras n'ont pas la même échelle : pas d'écart en px).

Ce fichier ne lit PAS les caméras : il reçoit des NOMBRES. Il peut servir tel quel au programme du CYCLE
(PC maître, RPi esclave) : comparateur.nouvelle_cam1(...) à l'étape « analyse caméra 1 »,
comparateur.voir_cam2(...) à l'étape « analyse caméra 2 ».

Sorties :
    • csv/comparaison_<session>.csv : 1 ligne par branche ;
    • image/comparaison_<session>_branche_NNN_cam2.jpg : ce que la caméra 2 a mesuré ;
    • etat_ihm() : dictionnaire envoyé à l'IHM C# (carte « COMPARAISON »).
Une FACE = dictionnaire {"S": surface, "G": grand diamètre, "P": petit diamètre} (+ "calibre" : True si en mm).
"""
import base64
import math
import os
import time

import cv2

# ---------------------------------------------------------------------------------------------------------
# CATÉGORIES DE FORME (LA référence : vitis_vision.py et cam2_oblong.py les prennent ICI).
#   (borne haute EXCLUE du rapport d1/d2, nom affiché). Seuils de départ : À AJUSTER après un lot de test.
# ---------------------------------------------------------------------------------------------------------
CATEGORIES = [
    (1.20, "Rond"),            # 1 : d1/d2 < 1,20
    (1.45, "Peu allongé"),     # 2 : 1,20 ≤ d1/d2 < 1,45
    (1.75, "Allongé"),         # 3 : 1,45 ≤ d1/d2 < 1,75
    (2.10, "Très allongé"),    # 4 : 1,75 ≤ d1/d2 < 2,10
    (float("inf"), "Hors norme"),  # 5 : d1/d2 ≥ 2,10    → à vérifier à la main
]
LIMITE_RAPPORT = 0.03       # rapport à moins de 0,03 d'une borne → « près d'une limite » (catégorie fragile)
IMAGE_IHM_LARGEUR = 420     # image caméra 2 gardée pour la carte de comparaison : 420 px de large au plus


# =========================================================================================================
# 1. CATÉGORIE D'UNE FORME
# =========================================================================================================
def categorie_forme(G, P):
    """
    Grand D, petit D (même unité, px ou mm) → catégorie de forme.
    Renvoie {"num": 1..5, "code": "4", "nom": "Très allongé", "rapport": 2.04, "limite": False}, ou None.
    « limite » = True si le rapport est à moins de LIMITE_RAPPORT d'une borne : un petit écart de mesure
    suffit alors à changer de catégorie (utile pour lire une différence cam 1 / cam 2).
    """
    try:
        G, P = float(G), float(P)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(G) and math.isfinite(P)) or min(G, P) <= 0:
        return None
    r = max(G, P) / min(G, P)                                         # ≥ 1 : grand / petit
    bas = 1.0
    for num, (haut, nom) in enumerate(CATEGORIES, start=1):
        if r < haut:
            pres = min(abs(r - bas) if num > 1 else float("inf"),     # distance à la borne basse (pas pour la 1re)
                       abs(haut - r) if math.isfinite(haut) else float("inf"))
            return {"num": num, "code": str(num), "nom": nom, "rapport": round(r, 3),
                    "limite": bool(pres < LIMITE_RAPPORT)}
        bas = haut
    return None


def face_cat(face, calibre):
    """Face {"S", "G", "P"} → la même face + sa catégorie de forme + "calibre" ; None si pas de mesure."""
    if not face or face.get("G") is None or face.get("P") is None:
        return None
    f = {k: (None if face.get(k) is None else float(face[k])) for k in ("S", "G", "P")}
    # catégorie sur les PIXELS si on les a (Gpx, Ppx) : exactement le rapport affiché par chaque caméra
    # (en mm, le petit décalage b de la calibration change un peu le rapport)
    f["cat"] = categorie_forme(face.get("Gpx") or f["G"], face.get("Ppx") or f["P"])
    f["rapport"] = f["cat"]["rapport"] if f["cat"] else None
    f["calibre"] = bool(calibre)
    for k in ("source", "e"):                                          # infos en plus (caméra 2), si présentes
        if face.get(k) is not None:
            f[k] = face[k]
    return f


# =========================================================================================================
# 2. COMPARAISON CAMÉRA 1 / CAMÉRA 2, branche par branche
# =========================================================================================================
class Comparateur:
    """
    Suit chaque branche de la caméra 1 à la caméra 2.
      1) nouvelle_cam1() : la caméra 1 vient d'enregistrer une branche → sa face est gardée « en attente » ;
      2) voir_cam2()     : appelé à chaque NOUVELLE mesure de la caméra 2. La 1re mesure STABLE prise APRÈS un
                           mouvement (la face coupée arrive devant la caméra 2) termine la branche : comparaison,
                           1 ligne dans le CSV, résultat pour l'IHM.
    « Après un mouvement » évite de comparer avec une face déjà immobile devant la caméra 2 avant le cycle.
    Si une nouvelle branche arrive à la caméra 1 avant la fin de la précédente, la précédente est écrite
    « sans mesure caméra 2 » (rien n'est perdu, rien n'est mélangé).
    """
    TITRES = ["date_heure", "branche", "source_cam1",
              "surface_cam1", "grand_D_cam1", "petit_D_cam1", "unite_cam1", "rapport_cam1", "categorie_cam1",
              "surface_cam2", "grand_D_cam2", "petit_D_cam2", "unite_cam2", "rapport_cam2", "categorie_cam2",
              "oblong_cam2", "meme_categorie", "ecart_classes", "ecart_rapport",
              "ecart_surface_pct", "ecart_grand_D_mm", "ecart_petit_D_mm", "pres_d_une_limite", "image_cam2"]

    def __init__(self, dossier_script, debut, valeur_csv, dossier_csv="csv", dossier_image="image", source_cam1="oblong"):
        self.debut = debut                                            # nom de la session (même que Registre)
        self.d_csv = os.path.join(dossier_script, dossier_csv)
        self.d_img = os.path.join(dossier_script, dossier_image)
        self.dossier_image = dossier_image
        self.fichier = os.path.join(self.d_csv, f"comparaison_{debut}.csv")
        self.valeur_csv = valeur_csv                                  # même format que les autres CSV (virgule…)
        self.source_cam1 = source_cam1                                # "oblong" (nœud) ou "face" (face prédite)
        self.attente = None                                           # branche vue par la cam 1, pas encore par la cam 2
        self.dernier = None                                           # dernière comparaison terminée (affichée)
        self.n, self.n_identiques = 0, 0                              # branches comparées / dont la catégorie est égale
        self.id = 0                                                   # +1 à chaque nouveau résultat (l'IHM recharge l'image)
        self.image_b64 = ""                                           # dernière image caméra 2 (JPEG base64)

    @property
    def attend_cam2(self):
        """True si une branche attend sa mesure caméra 2."""
        return self.attente is not None

    # ------------------------------------------------------------------ caméra 1
    def nouvelle_cam1(self, n, face1, calibre):
        """La caméra 1 a enregistré la branche n. face1 = {"S", "G", "P"} (mm si calibre, sinon px)."""
        if self.attente is not None:                                  # la précédente n'a jamais vu la caméra 2
            self._ecrire(self.attente, None, "")
        self.attente = {"n": int(n), "face": face_cat(face1, calibre), "calibre": bool(calibre),
                        "vu_mouvement": False, "t": time.time()}

    # ------------------------------------------------------------------ caméra 2
    def voir_cam2(self, face2, stable, calibre2, image_dessin=None):
        """
        Une NOUVELLE mesure de la caméra 2. face2 = {"S", "G", "P", …} (cam2_oblong.face_mesuree) ou None,
        stable = anti-vibration terminée (image figée), image_dessin = image (ou fonction qui la dessine) à garder.
        Renvoie True si la branche en attente est terminée.
        """
        a = self.attente
        if a is None:
            return False
        if not (face2 and stable):
            a["vu_mouvement"] = True                                  # vide, flou ou en mouvement : la face arrive
            return False
        if not a["vu_mouvement"]:
            return False                                              # image immobile depuis avant : pas cette branche
        f2 = face_cat(face2, calibre2)
        nom_img = ""
        if callable(image_dessin):                                    # dessin fait SEULEMENT maintenant (gain de temps)
            image_dessin = image_dessin()
        if image_dessin is not None:                                  # image de ce que la cam 2 a mesuré
            os.makedirs(self.d_img, exist_ok=True)
            nom_img = f"comparaison_{self.debut}_branche_{a['n']:03d}_cam2.jpg"
            cv2.imwrite(os.path.join(self.d_img, nom_img), image_dessin, [cv2.IMWRITE_JPEG_QUALITY, 90])
            self.image_b64 = self._b64(image_dessin)
        self._ecrire(a, f2, f"{self.dossier_image}/{nom_img}" if nom_img else "")
        self.attente = None
        return True

    # ------------------------------------------------------------------ résultat
    def _ecrire(self, a, f2, chemin_img):
        """Compare, garde le résultat pour l'IHM, écrit 1 ligne dans le CSV (tout de suite : rien n'est perdu)."""
        f1 = a["face"]
        c1, c2 = (f1 or {}).get("cat"), (f2 or {}).get("cat")
        ident = (c1["num"] == c2["num"]) if (c1 and c2) else None
        ecart_cl = (c2["num"] - c1["num"]) if (c1 and c2) else None
        e_r = (c2["rapport"] - c1["rapport"]) if (c1 and c2) else None
        mm = bool(f1 and f2 and a["calibre"] and f2.get("calibre"))  # écarts en mm seulement si les 2 sont calibrées
        dif = lambda k: (f2[k] - f1[k]) if (mm and f1.get(k) is not None and f2.get(k) is not None) else None
        e_S = (100.0 * (f2["S"] - f1["S"]) / f1["S"]) if (mm and f1.get("S") and f2.get("S") is not None) else None
        limite = bool((c1 and c1["limite"]) or (c2 and c2["limite"]))
        if ident is not None:
            self.n += 1
            self.n_identiques += int(ident)
        self.id += 1
        self.dernier = {"n": a["n"], "cam1": f1, "cam2": f2, "identique": ident, "ecart_rapport": e_r,
                        "ecart_S_pct": e_S, "ecart_G": dif("G"), "ecart_P": dif("P"), "ecart_classes": ecart_cl,
                        "limite": limite, "cam2_vue": f2 is not None, "source_cam1": self.source_cam1,
                        "unite1": "mm" if a["calibre"] else "px",
                        "unite2": "mm" if (f2 and f2.get("calibre")) else "px"}
        os.makedirs(self.d_csv, exist_ok=True)
        nouveau = not os.path.exists(self.fichier)
        txt = lambda c: f"{c['code']} ({c['nom']})" if c else ""
        v = lambda f, k: self.valeur_csv(f.get(k)) if f else ""
        u = lambda f: ("mm" if f.get("calibre") else "px") if f else ""
        ligne = [time.strftime("%Y-%m-%d %H:%M:%S"), str(a["n"]), self.source_cam1,
                 v(f1, "S"), v(f1, "G"), v(f1, "P"), u(f1), self.valeur_csv(c1["rapport"]) if c1 else "", txt(c1),
                 v(f2, "S"), v(f2, "G"), v(f2, "P"), u(f2), self.valeur_csv(c2["rapport"]) if c2 else "", txt(c2),
                 (f2 or {}).get("source", ""),
                 "" if ident is None else ("oui" if ident else "non"),
                 "" if ecart_cl is None else str(ecart_cl), self.valeur_csv(e_r),
                 self.valeur_csv(e_S), self.valeur_csv(dif("G")), self.valeur_csv(dif("P")),
                 "oui" if limite else "non", chemin_img]
        with open(self.fichier, "a", encoding="utf-8-sig" if nouveau else "utf-8", newline="") as f:
            if nouveau:
                f.write(";".join(self.TITRES) + "\n")
            f.write(";".join(ligne) + "\n")
        if f2 is None:
            print(f"Branche {a['n']} : pas de mesure caméra 2 (branche suivante arrivée avant)")
        else:
            verdict = "?" if ident is None else ("MÊME catégorie" if ident else "catégorie DIFFÉRENTE")
            print(f"Branche {a['n']} : cam 1 {txt(c1) or '-'}  /  cam 2 {txt(c2) or '-'}  →  {verdict}"
                  + (f"   (d1/d2 {e_r:+.3f})" if e_r is not None else "")
                  + (f"   (surface {e_S:+.1f} %, grand D {dif('G'):+.3f} mm, petit D {dif('P'):+.3f} mm)"
                     if e_S is not None else ""))

    @staticmethod
    def _b64(img):
        """Image → petite image JPEG en texte base64 (pour la glisser dans le JSON de l'IHM)."""
        if img.shape[1] > IMAGE_IHM_LARGEUR:
            f = IMAGE_IHM_LARGEUR / img.shape[1]
            img = cv2.resize(img, (IMAGE_IHM_LARGEUR, int(img.shape[0] * f)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""

    def etat_ihm(self, face1_direct=None, cam2_presente=True, calibre1=True, calibre2=True, msg2=""):
        """
        Dictionnaire pour l'IHM (clé « comparaison » de la trame) :
            etat      : "attente_cam1" (rien à comparer), "attente_cam2" (branche vue par la cam 1), "fait" ;
            direct    : face de la caméra 1 EN DIRECT {"S", "G", "P", "cat"} ;
            attente   : la branche qui attend la caméra 2 (n, face 1) ;
            dernier   : dernière comparaison terminée ; n / identiques : compteur de concordance ;
            id + image_cam2 : l'IHM ne recharge l'image que si id change.
        """
        a = self.attente
        etat = "attente_cam2" if a else ("fait" if self.dernier else "attente_cam1")
        return {"etat": etat, "direct": face_cat(face1_direct, calibre1), "source_cam1": self.source_cam1,
                "attente": {"n": a["n"], "cam1": a["face"]} if a else None,
                "dernier": self.dernier, "n": self.n, "identiques": self.n_identiques,
                "cam2_presente": bool(cam2_presente), "calibre1": bool(calibre1), "calibre2": bool(calibre2),
                "message_cam2": msg2, "id": self.id, "image_cam2": self.image_b64}
