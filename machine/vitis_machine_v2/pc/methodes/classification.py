# -*- coding: utf-8 -*-
"""
classification.py — CATÉGORIE DE DIAMÈTRE de chaque branche + COMPARAISON caméra 1 / caméra 2.

Idée :
    • CAMÉRA 1 (avant la coupe) PRÉDIT la FACE COUPÉE : surface, grand diamètre, petit diamètre
      (face_surface, face_grand_D, face_petit_D : calculés avec les diamètres tous les 0,01 mm) ;
    • CAMÉRA 2 (après la coupe), EN FACE de la face coupée (l'oblong), la MESURE : contour extérieur de la
      segmentation → surface, grand diamètre, petit diamètre RÉELS ;
    • CATÉGORIE = tranche du PETIT DIAMÈTRE de la face (= diamètre de la tige à la coupe), pour les 2 caméras ;
    • on COMPARE : même catégorie ? écarts de surface (%), de grand D et de petit D (mm).

Il faut les 2 caméras CALIBRÉES (mm) : en pixels, les 2 caméras n'ont pas la même échelle.

Ce fichier ne lit PAS les caméras : il reçoit des NOMBRES depuis profil_coupe_0p01mm.py. Il peut donc servir
tel quel plus tard au programme du CYCLE (PC maître, RPi esclave) :
    comparateur.nouvelle_cam1(...)  à l'étape « analyse caméra 1 »,
    comparateur.voir_cam2(...)      à l'étape « analyse caméra 2 ».

Sorties :
    • csv/comparaison_<session>.csv : 1 ligne par branche (face cam 1, face cam 2, écarts, même catégorie) ;
    • image/comparaison_<session>_branche_NNN_cam2.jpg : ce que la caméra 2 a mesuré ;
    • etat_ihm() : dictionnaire envoyé à l'IHM C# (carte « COMPARAISON »).
Une FACE = dictionnaire {"S": surface, "G": grand diamètre, "P": petit diamètre} (mm² / mm, ou px sans calibration).
"""
import base64
import math
import os
import time

import cv2

# ---------------------------------------------------------------------------------------------------------
# RÉGLAGES — À AJUSTER après un lot de test (valeurs de départ, pas des valeurs validées)
# ---------------------------------------------------------------------------------------------------------
# Tranches de diamètre : (borne HAUTE exclue en mm, code court, nom affiché). Liste dans l'ordre croissant.
# Départ : greffons de 6 à 9 mm → 3 classes de 1 mm + « trop fin » / « trop gros ».
CATEGORIES_DIAMETRE = [
    (6.0, "<6", "Trop fin (< 6 mm)"),       # 1 : D < 6,0 mm
    (7.0, "A", "6 à 7 mm"),                 # 2 : 6,0 ≤ D < 7,0
    (8.0, "B", "7 à 8 mm"),                 # 3 : 7,0 ≤ D < 8,0
    (9.0, "C", "8 à 9 mm"),                 # 4 : 8,0 ≤ D < 9,0
    (float("inf"), ">9", "Trop gros (≥ 9 mm)"),   # 5 : D ≥ 9,0 mm
]
LIMITE_MM = 0.05            # diamètre à moins de 0,05 mm d'une borne → « près d'une limite » (catégorie fragile)
IMAGE_IHM_LARGEUR = 420     # image caméra 2 envoyée à l'IHM : 420 px de large au plus (envoi rapide)


# =========================================================================================================
# 1. CATÉGORIE D'UN DIAMÈTRE
# =========================================================================================================
def categorie_diametre(D_mm):
    """
    Diamètre (mm) → catégorie. Renvoie {"num": 1..5, "code": "B", "nom": "7 à 8 mm", "D": 7.84,
    "bas": 7.0, "haut": 8.0, "limite": False}, ou None si le diamètre est absent / pas un nombre.
    « limite » = True si le diamètre est à moins de LIMITE_MM d'une borne : un petit écart de mesure
    suffit alors à changer de catégorie (utile pour lire une différence cam 1 / cam 2).
    """
    if D_mm is None:
        return None
    D = float(D_mm)
    if not math.isfinite(D) or D <= 0:
        return None
    bas = 0.0                                                         # borne basse de la tranche en cours
    for num, (haut, code, nom) in enumerate(CATEGORIES_DIAMETRE, start=1):
        if D < haut:
            pres = min(abs(D - bas) if num > 1 else float("inf"),      # distance à la borne basse (pas pour la 1re)
                       abs(haut - D) if math.isfinite(haut) else float("inf"))   # distance à la borne haute
            return {"num": num, "code": code, "nom": nom, "D": round(D, 4),
                    "bas": bas if num > 1 else None, "haut": haut if math.isfinite(haut) else None,
                    "limite": bool(pres < LIMITE_MM)}
        bas = haut
    return None


# =========================================================================================================
# 2. COMPARAISON CAMÉRA 1 / CAMÉRA 2, branche par branche
# =========================================================================================================
def face_cat(face, calibre):
    """Face {"S", "G", "P"} → la même face + sa catégorie (tranche du PETIT diamètre), None si pas de mesure."""
    if not face or face.get("P") is None:
        return None
    f = {k: (None if face.get(k) is None else float(face[k])) for k in ("S", "G", "P")}
    f["cat"] = categorie_diametre(f["P"]) if calibre else None
    return f


ECRIRE_CSV_COMPARAISON = False   # True = ancien fichier comparaison_<session>.csv en plus (Tesnim 23/12 : un seul CSV)


class Comparateur:
    """
    Suit chaque branche de la caméra 1 à la caméra 2.
      1) nouvelle_cam1() : la caméra 1 vient d'enregistrer une branche → sa face PRÉDITE est gardée « en attente » ;
      2) voir_cam2()     : appelé à chaque image de la caméra 2. La 1re mesure STABLE prise APRÈS un mouvement
                           (la face coupée arrive devant la caméra 2) termine la branche : comparaison,
                           1 ligne dans le CSV, résultat pour l'IHM.
    « Après un mouvement » évite de comparer avec une face déjà immobile devant la caméra 2 avant le cycle.
    Si une nouvelle branche arrive à la caméra 1 avant la fin de la précédente, la précédente est écrite
    « sans mesure caméra 2 » (rien n'est perdu, rien n'est mélangé).
    """
    TITRES = ["date_heure", "branche",
              "surface_cam1_mm2", "grand_D_cam1_mm", "petit_D_cam1_mm", "categorie_cam1",
              "surface_cam2_mm2", "grand_D_cam2_mm", "petit_D_cam2_mm", "categorie_cam2",
              "ecart_surface_pct", "ecart_grand_D_mm", "ecart_petit_D_mm",
              "meme_categorie", "ecart_classes", "pres_d_une_limite", "image_cam2"]

    def __init__(self, dossier_script, debut, valeur_csv, dossier_csv="csv", dossier_image="image"):
        self.debut = debut                                            # nom de la session (même que Registre)
        self.d_csv = os.path.join(dossier_script, dossier_csv)
        self.d_img = os.path.join(dossier_script, dossier_image)
        self.dossier_image = dossier_image
        self.fichier = os.path.join(self.d_csv, f"comparaison_{debut}.csv")
        self.valeur_csv = valeur_csv                                  # même format que les autres CSV (virgule…)
        self.attente = None                                           # branche vue par la cam 1, pas encore par la cam 2
        self.dernier = None                                           # dernière comparaison terminée (affichée)
        self.n, self.n_identiques = 0, 0                              # branches comparées / dont la catégorie est égale
        self.id = 0                                                   # +1 à chaque nouveau résultat (l'IHM recharge l'image)
        self.image_b64 = ""                                           # dernière image caméra 2 (JPEG base64)
        self.image_cam2 = None                                        # image caméra 2 dessinée (stable), pour la fin
        self.mesure_cam2 = None                                       # face réelle mesurée (S, G, P, cat)

    def effacer(self):
        """Fin de branche (Tesnim 23/12) : plus rien de la branche précédente dans l'IHM."""
        self.attente, self.dernier = None, None
        self.image_b64, self.image_cam2, self.mesure_cam2 = "", None, None
        self.id += 1                                                  # l'IHM efface l'image caméra 2

    @property
    def attend_cam2(self):
        """True si une branche attend sa mesure caméra 2."""
        return self.attente is not None

    # ------------------------------------------------------------------ caméra 1
    def nouvelle_cam1(self, n, face1, calibre):
        """La caméra 1 a enregistré la branche n. face1 = face PRÉDITE {"S", "G", "P"} (mm si calibre)."""
        if self.attente is not None:                                  # la précédente n'a jamais vu la caméra 2
            self._ecrire(self.attente, None, "")
        self.attente = {"n": int(n), "face": face_cat(face1, calibre), "calibre": bool(calibre),
                        "vu_mouvement": False, "t": time.time()}

    # ------------------------------------------------------------------ caméra 2
    def voir_cam2(self, mesure2, stable, calibre2, image_dessin=None):
        """
        Une image de la caméra 2. mesure2 = résultat de mesure_cam2() ({"ok", "S", "G", "P", …}),
        stable = anti-vibration terminée (image figée), image_dessin = image (ou fonction qui la dessine) à garder.
        Renvoie True si la branche en attente est terminée.
        """
        a = self.attente
        if a is None:
            return False
        ok = bool(mesure2 and mesure2.get("ok"))
        if not (ok and stable):
            a["vu_mouvement"] = True                                  # vide, flou ou en mouvement : la face arrive
            return False
        if not a["vu_mouvement"]:
            return False                                              # image immobile depuis avant : pas cette branche
        face2 = face_cat(mesure2, calibre2)
        face2["calibre"] = bool(calibre2)
        if callable(image_dessin):                                    # dessin fait SEULEMENT maintenant (gain de temps)
            image_dessin = image_dessin()
        if image_dessin is not None:                                  # image de ce que la cam 2 a mesuré (stable)
            self.image_cam2 = image_dessin                            # écrite À LA FIN de la branche (Tesnim 23/12)
            self.mesure_cam2 = dict(face2)
            self.image_b64 = self._b64(image_dessin)
        self._ecrire(a, face2, "")
        self.attente = None
        return True

    # ------------------------------------------------------------------ résultat
    def _ecrire(self, a, f2, chemin_img):
        """Compare, garde le résultat pour l'IHM, écrit 1 ligne dans le CSV (tout de suite : rien n'est perdu)."""
        f1 = a["face"]
        c1, c2 = (f1 or {}).get("cat"), (f2 or {}).get("cat")
        ident = (c1["num"] == c2["num"]) if (c1 and c2) else None
        ecart_cl = (c2["num"] - c1["num"]) if (c1 and c2) else None
        mm = bool(f1 and f2 and a["calibre"] and f2.get("calibre"))  # écarts en mm seulement si les 2 sont calibrées
        dif = lambda k: (f2[k] - f1[k]) if (mm and f1.get(k) is not None and f2.get(k) is not None) else None
        e_S = (100.0 * (f2["S"] - f1["S"]) / f1["S"]) if (mm and f1.get("S") and f2.get("S") is not None) else None
        limite = bool((c1 and c1["limite"]) or (c2 and c2["limite"]))
        if ident is not None:
            self.n += 1
            self.n_identiques += int(ident)
        self.id += 1
        self.dernier = {"n": a["n"], "cam1": f1, "cam2": f2, "identique": ident, "ecart_S_pct": e_S,
                        "ecart_G": dif("G"), "ecart_P": dif("P"), "ecart_classes": ecart_cl, "limite": limite,
                        "cam2_vue": f2 is not None, "unite1": "mm" if a["calibre"] else "px",
                        "unite2": "mm" if (f2 and f2.get("calibre")) else "px"}
        txt = lambda c: f"{c['code']} ({c['nom']})" if c else ""
        if not ECRIRE_CSV_COMPARAISON:                                # Tesnim 23/12 : UN seul CSV, écrit à la fin de la
            return                                                    # branche (profil_coupe_0p01mm.py, ecrire_branche)
        os.makedirs(self.d_csv, exist_ok=True)
        nouveau = not os.path.exists(self.fichier)
        v = lambda f, k, cal: self.valeur_csv(f.get(k)) if (f and cal) else ""   # en mm seulement (sinon vide)
        ligne = [time.strftime("%Y-%m-%d %H:%M:%S"), str(a["n"]),
                 v(f1, "S", a["calibre"]), v(f1, "G", a["calibre"]), v(f1, "P", a["calibre"]), txt(c1),
                 v(f2, "S", f2 and f2.get("calibre")), v(f2, "G", f2 and f2.get("calibre")),
                 v(f2, "P", f2 and f2.get("calibre")), txt(c2),
                 self.valeur_csv(e_S), self.valeur_csv(dif("G")), self.valeur_csv(dif("P")),
                 "" if ident is None else ("oui" if ident else "non"),
                 "" if ecart_cl is None else str(ecart_cl), "oui" if limite else "non", chemin_img]
        with open(self.fichier, "a", encoding="utf-8-sig" if nouveau else "utf-8", newline="") as f:
            if nouveau:
                f.write(";".join(self.TITRES) + "\n")
            f.write(";".join(ligne) + "\n")
        if f2 is None:
            print(f"Branche {a['n']} : pas de mesure caméra 2 (branche suivante arrivée avant)")
        else:
            verdict = "?" if ident is None else ("MÊME catégorie" if ident else "catégorie DIFFÉRENTE")
            print(f"Branche {a['n']} : cam 1 {txt(c1) or '-'}  /  cam 2 {txt(c2) or '-'}  →  {verdict}"
                  + (f"   (surface {e_S:+.1f} %, grand D {dif('G'):+.3f} mm, petit D {dif('P'):+.3f} mm)" if e_S is not None else ""))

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
            direct    : face prédite par la caméra 1 EN DIRECT {"S", "G", "P", "cat"} ;
            attente   : la branche qui attend la caméra 2 (n, face 1) ;
            dernier   : dernière comparaison terminée ; n / identiques : compteur de concordance ;
            id + image_cam2 : l'IHM ne recharge l'image que si id change.
        """
        a = self.attente
        etat = "attente_cam2" if a else ("fait" if self.dernier else "attente_cam1")
        return {"etat": etat, "direct": face_cat(face1_direct, calibre1),
                "attente": {"n": a["n"], "cam1": a["face"]} if a else None,
                "dernier": self.dernier, "n": self.n, "identiques": self.n_identiques,
                "cam2_presente": bool(cam2_presente), "calibre1": bool(calibre1), "calibre2": bool(calibre2),
                "message_cam2": msg2, "id": self.id, "image_cam2": self.image_b64}
