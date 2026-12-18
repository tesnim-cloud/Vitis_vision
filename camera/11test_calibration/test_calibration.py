#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_calibration.py — TEST DE CALIBRATION des 2 caméras de Vitis Optima (Tesnim, 18/12/2026).

Même mesure que la machine (aucune formule recopiée) : on IMPORTE la vision de
machine/vitis_machine/pc/methodes/profil_coupe_0p01mm.py :
  • caméra 1 (côté) : analyser() → profil des diamètres de la tige, en PIXELS, médiane du milieu (20 % → 80 %) ;
  • caméra 2 (face) : mesure_cam2() → D_eq_px = diamètre du disque de même surface que la face.

3 phases, chacune avec un verdict :
  A. CALIBRATION   : 2 étalons (ou plus) de diamètres connus → droite D_mm = a·D_px + b, écart de chaque étalon ;
  B. VALIDATION    : 1 objet (ou plus) PAS utilisé en A → mesuré en mm avec a, b → écart au pied à coulisse ;
  C. RÉPÉTABILITÉ  : le même étalon retiré puis remis N fois → écart-type des mesures.
Résultats : resultats/<date>_camX.csv (chaque image) + .json (a, b, écarts, verdict).
--installer : si TOUT est OK, écrit calibration.json (cam 1) ou calibration_cam2.json (cam 2) de la machine
             (même format que la touche c / v ; l'ancien fichier est gardé en .bak).

Lancer SUR LE MINI PC, programme de la machine FERMÉ (une caméra ne s'ouvre que dans un programme à la fois) :
  python3 test_calibration.py --camera 1
  python3 test_calibration.py --camera 2 --installer
  python3 test_calibration.py --camera 1 --source image.png      (essai sans caméra, sur une photo)
"""
from __future__ import annotations

import argparse                                   # options --camera / --source / --installer
import csv                                        # une ligne par image mesurée
import json                                       # résultats + calibration de la machine
import os                                         # chemins
import shutil                                     # copie .bak de l'ancienne calibration
import sys                                        # chemin d'import de la vision
import time                                       # date des fichiers
import numpy as np                                # moyennes, écarts-types, droite des moindres carrés
import cv2                                        # fenêtre de contrôle en direct

# ------------------------------------------------------------------ où est la vision de la machine
ICI = os.path.dirname(os.path.abspath(__file__))                              # .../Vitis_vision/camera/11test_calibration
METHODES = os.path.normpath(os.path.join(ICI, "..", "..", "machine", "vitis_machine", "pc", "methodes"))
sys.path.insert(0, METHODES)                                                  # pour « import profil_coupe_0p01mm »
import profil_coupe_0p01mm as V                                               # LA vision de la machine (rien de recopié)

# ------------------------------------------------------------------ réglages du test (modifiables)
CAMERAS = {1: "42057811", 2: "41968012"}  # n° de série : caméra 1 = coupe (côté), caméra 2 = face coupée (pc/lancer_vitis.sh)
FICHIER_MACHINE = {1: "calibration.json", 2: V.CALIB_CAM2}                     # fichiers que la machine lit
N_IMAGES = 30                    # images mesurées par étalon (moyenne + écart-type)
TOL_ETALON_MM = 0.02             # A : écart max d'un étalon à la droite (ajustement)
TOL_VALIDATION_MM = 0.03         # B : écart max d'un objet de contrôle au pied à coulisse
TOL_REPETABILITE_MM = 0.02       # C : écart-type max quand on retire / remet l'étalon
N_REPETITIONS = 5                # C : nombre de « retirer / remettre »
FENETRE = "Test calibration  -  q pour annuler"


# =========================================================================================================
# MESURE D'UNE IMAGE (même code que la machine)
# =========================================================================================================
CALIB_PX = V.Calibration(os.path.join(ICI, "_pas_de_fichier_.json"))         # calibration VIDE → tout en pixels


def mesurer_px(camera: int, img):
    """Diamètre de l'étalon en PIXELS sur une image, ou (None, raison). Même calcul que la touche c / v."""
    if camera == 1:                                                           # tige vue de CÔTÉ
        res = V.analyser(img, CALIB_PX)
        B = res.get("B")
        if B is None:
            return None, res.get("msg") or "tige non trouvee"
        D = np.asarray(B["D"], float)                                         # profil des diamètres, px sub-pixel
        n = len(D)
        Dc = D[int(0.2 * n):int(0.8 * n)]                                     # milieu de la tige (pas les bouts)
        if np.isfinite(Dc).sum() <= 20:
            return None, "profil trop court (tige trop petite dans l'image ?)"
        return float(np.nanmedian(Dc)), ""
    m = V.mesure_cam2(img, CALIB_PX)                                          # DISQUE vu de FACE
    if not m.get("ok"):
        return None, m.get("msg") or "disque non trouve"
    return float(m["D_eq_px"]), ""


# =========================================================================================================
# ACQUISITION
# =========================================================================================================
def afficher(img, lignes):
    """Fenêtre de contrôle : image réduite + texte. q = annuler."""
    vue = V.reduire(img.copy(), 1280)                                         # même réduction que la machine
    for i, t in enumerate(lignes):
        cv2.putText(vue, t, (12, 32 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(vue, t, (12, 32 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
    cv2.imshow(FENETRE, vue)
    if (cv2.waitKey(1) & 0xFF) == ord("q"):
        raise KeyboardInterrupt


def regarder(src, camera, texte):
    """Image en direct jusqu'à ENTRÉE dans la fenêtre (pour placer l'objet). Affiche la mesure px en direct."""
    print(f"  -> {texte}  (ENTREE dans la fenetre quand c'est en place, q = annuler)")
    while True:
        img = src.lire()
        if img is None:
            continue
        px, raison = mesurer_px(camera, img)
        afficher(img, [texte, f"mesure : {px:.2f} px" if px else f"pas de mesure : {raison}",
                       "ENTREE = mesurer   q = annuler"])
        k = cv2.waitKey(30) & 0xFF
        if k in (13, 10):                                                     # ENTRÉE
            return
        if k == ord("q"):
            raise KeyboardInterrupt


def mesurer_objet(src, camera, nom, journal):
    """N_IMAGES mesures de l'objet immobile → (moyenne px, écart-type px, nb). Chaque image va dans le journal."""
    valeurs, echecs = [], 0
    while len(valeurs) < N_IMAGES:
        img = src.lire()
        if img is None:
            continue
        px, raison = mesurer_px(camera, img)
        journal.append({"objet": nom, "image": len(valeurs) + 1, "px": px, "raison": raison})
        if px is None:
            echecs += 1
            if echecs > 3 * N_IMAGES:                                         # l'objet n'est jamais vu
                raise RuntimeError(f"{nom} : aucune mesure ({raison})")
        else:
            valeurs.append(px)
        afficher(img, [f"MESURE {nom} : {len(valeurs)}/{N_IMAGES}  - NE PAS TOUCHER",
                       f"derniere : {px:.3f} px" if px else f"pas de mesure : {raison}"])
    v = np.array(valeurs)
    return float(v.mean()), float(v.std(ddof=1)), len(v)


def lire_nombres(question):
    """Liste de diamètres tapés au clavier : « 6.00 10.00 » ou « 6,00 ; 10,00 »."""
    while True:
        t = input(question).replace(",", ".").replace(";", " ").split()
        try:
            return [float(x) for x in t]
        except ValueError:
            print("  nombres invalides, recommence (ex. 6.00 10.00)")


# =========================================================================================================
# TEST
# =========================================================================================================
def main():
    ap = argparse.ArgumentParser(description="Test de calibration des caméras Vitis Optima")
    ap.add_argument("--camera", type=int, choices=(1, 2), required=True, help="1 = coupe (cote), 2 = face coupee")
    ap.add_argument("--source", default=None, help="n de serie, index ou image (defaut : la camera de la machine)")
    ap.add_argument("--installer", action="store_true", help="si tout est OK : ecrit la calibration de la machine")
    a = ap.parse_args()
    cam = a.camera
    objet = "TIGE etalon vue de COTE, a la place de la branche" if cam == 1 else \
            "DISQUE etalon vu de FACE (bout de tige coupe droit), a la place de la face coupee"
    print(f"=== TEST DE CALIBRATION CAMERA {cam} : {objet} ===")
    src = V.ouvrir_source(a.source or CAMERAS[cam])                           # Basler par n° de série, ou une image
    cv2.namedWindow(FENETRE, cv2.WINDOW_NORMAL)
    journal, rapport = [], {"camera": cam, "date": time.strftime("%Y-%m-%d %H:%M"), "n_images": N_IMAGES}
    try:
        # ---------------- A. CALIBRATION : ≥ 2 étalons → D_mm = a·D_px + b
        refs_mm = lire_nombres("A. Diametres des ETALONS de calibration, mesures au pied a coulisse (ex. 6.00 10.00) : ")
        etalons = []
        for d in refs_mm:
            regarder(src, cam, f"A. Placer l'etalon {d:.3f} mm")
            px, sd, n = mesurer_objet(src, cam, f"etalon {d:.3f}", journal)
            etalons.append((px, d))
            print(f"     etalon {d:.3f} mm = {px:.3f} px  (+- {sd:.3f} px sur {n} images)")
        Dp, Dm = np.array([e[0] for e in etalons]), np.array([e[1] for e in etalons])
        if len(etalons) >= 2 and np.ptp(Dm) > 0:
            pente, b = np.polyfit(Dp, Dm, 1)                                  # même droite que Calibration.enregistrer
        else:
            pente, b = float(np.mean(Dm / Dp)), 0.0                           # 1 seul étalon : règle de trois
        ecarts_A = [float(pente * p + b - m) for p, m in etalons]
        ok_A = len(etalons) >= 2 and max(abs(e) for e in ecarts_A) <= TOL_ETALON_MM
        print(f"  -> D_mm = {pente:.6f} x D_px {b:+.4f}   (1 mm = {1 / pente:.2f} px)")
        for (p, m), e in zip(etalons, ecarts_A):
            print(f"     etalon {m:.3f} mm -> {pente * p + b:.4f} mm (ecart {e:+.4f})")
        print(f"  A. CALIBRATION : {'OK' if ok_A else 'PAS OK'} (tolerance {TOL_ETALON_MM} mm"
              f"{', il faut au moins 2 etalons' if len(etalons) < 2 else ''})")
        rapport["A_calibration"] = {"mm_par_px": float(pente), "decalage_diametre_mm": float(b), "ok": ok_A,
                                    "etalons": [{"px": p, "mm": m, "ecart_mm": e} for (p, m), e in zip(etalons, ecarts_A)]}

        # ---------------- B. VALIDATION : objets NON utilisés en A
        val_mm = lire_nombres("B. Diametres des objets de CONTROLE (pas ceux de A, ex. 8.00) : ")
        res_B = []
        for d in val_mm:
            regarder(src, cam, f"B. Placer l'objet de controle {d:.3f} mm")
            px, sd, n = mesurer_objet(src, cam, f"controle {d:.3f}", journal)
            mm = pente * px + b
            res_B.append({"vrai_mm": d, "mesure_mm": float(mm), "ecart_mm": float(mm - d), "sd_mm": float(pente * sd)})
            print(f"     controle {d:.3f} mm -> mesure {mm:.4f} mm (ecart {mm - d:+.4f}, +- {pente * sd:.4f})")
        ok_B = bool(res_B) and all(abs(r["ecart_mm"]) <= TOL_VALIDATION_MM for r in res_B)
        print(f"  B. VALIDATION : {'OK' if ok_B else 'PAS OK'} (tolerance {TOL_VALIDATION_MM} mm)")
        rapport["B_validation"] = {"ok": ok_B, "objets": res_B}

        # ---------------- C. RÉPÉTABILITÉ : retirer / remettre le même étalon
        d = refs_mm[-1]
        mesures_C = []
        for i in range(1, N_REPETITIONS + 1):
            regarder(src, cam, f"C. {i}/{N_REPETITIONS} : RETIRER puis REMETTRE l'etalon {d:.3f} mm")
            px, sd, n = mesurer_objet(src, cam, f"repetition {i}", journal)
            mesures_C.append(float(pente * px + b))
            print(f"     remise {i} : {mesures_C[-1]:.4f} mm")
        sd_C = float(np.std(mesures_C, ddof=1))
        ok_C = sd_C <= TOL_REPETABILITE_MM
        print(f"  C. REPETABILITE : ecart-type {sd_C:.4f} mm -> {'OK' if ok_C else 'PAS OK'} (tolerance {TOL_REPETABILITE_MM} mm)")
        rapport["C_repetabilite"] = {"etalon_mm": d, "mesures_mm": mesures_C, "ecart_type_mm": sd_C, "ok": ok_C}
    except KeyboardInterrupt:
        print("\nTest annule.")
        rapport["annule"] = True
    finally:
        try:
            src.fermer()
        except Exception:
            pass
        cv2.destroyAllWindows()

    # ---------------- résultats
    os.makedirs(os.path.join(ICI, "resultats"), exist_ok=True)
    base = os.path.join(ICI, "resultats", f"{time.strftime('%Y-%m-%d_%H-%M')}_camera{cam}")
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["objet", "image", "px", "raison"], delimiter=";")
        w.writeheader()
        w.writerows(journal)
    tout_ok = all(rapport.get(k, {}).get("ok") for k in ("A_calibration", "B_validation", "C_repetabilite"))
    rapport["verdict"] = "OK" if tout_ok else "PAS OK"
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(rapport, f, indent=2, ensure_ascii=False)
    print(f"\n=== VERDICT CAMERA {cam} : {rapport['verdict']} ===   resultats : {base}.json / .csv")

    # ---------------- installation dans la machine (seulement si tout est OK)
    if a.installer:
        if not tout_ok:
            print("--installer : RIEN installe (verdict PAS OK).")
            return 1
        cible = os.path.join(METHODES, FICHIER_MACHINE[cam])
        if os.path.exists(cible):
            shutil.copy2(cible, cible + ".bak")                               # l'ancienne est gardée
        d_ = json.load(open(cible, encoding="utf-8")) if os.path.exists(cible) else {}
        A = rapport["A_calibration"]
        d_.update(mm_par_px=A["mm_par_px"], decalage_diametre_mm=A["decalage_diametre_mm"],
                  date=rapport["date"], etalons=[{"px": e["px"], "mm": e["mm"]} for e in A["etalons"]],
                  test_calibration=os.path.basename(base) + ".json")
        json.dump(d_, open(cible, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"--installer : {cible} ecrit (ancien : .bak). Relancer la machine pour l'utiliser.")
    return 0 if tout_ok else 1


if __name__ == "__main__":
    sys.exit(main())
