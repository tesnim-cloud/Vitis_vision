# genere_synthese.py — fabrique les 5 vues de synthèse (verite.json = vraies dimensions en px). Lancer depuis ce dossier.
# Vues de synthèse RÉALISTES de la caméra 2 : face coupée en biais vue de face + la TIGE derrière (bande d'écorce).
import cv2, numpy as np, math, json
rng = np.random.default_rng(3)
H, W = 1200, 1920
def vue(nom, fond, D, angle_coupe, e, phi, cote=+1):
    G = D / math.cos(math.radians(angle_coupe))                    # grand axe de la face (px)
    img = np.full((H, W, 3), fond, np.float32)
    C = np.array([960.0, 600.0]); u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi))]); v = np.array([-u[1], u[0]])
    # TIGE derrière la face : bande de largeur D qui part du centre vers +u (côté « cote »)
    L = 2000; p0 = C; p1 = C + cote * L * u
    poly = np.array([p0 + v * D / 2, p1 + v * D / 2, p1 - v * D / 2, p0 - v * D / 2], np.float32)
    cv2.fillConvexPoly(img, np.round(poly * 16).astype(np.int32), (55, 80, 105), cv2.LINE_AA, 4)
    tex = rng.normal(0, 10, (H, W)).astype(np.float32); tex = cv2.GaussianBlur(tex, (0, 0), 2)
    m = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(m, np.round(poly).astype(np.int32), 255)
    img[m > 0] += tex[m > 0, None]                                 # texture de l'écorce de la tige
    ang = phi
    ax = lambda g, p: (int(round(g / 2 * 16)), int(round(p / 2 * 16)))
    ctr = (int(round(C[0] * 16)), int(round(C[1] * 16)))
    cv2.ellipse(img, ctr, ax(G, D), ang, 0, 360, (45, 65, 90), -1, cv2.LINE_AA, 4)                 # écorce coupée
    Gb, Db = G * (D - 2 * e) / D, D - 2 * e
    cv2.ellipse(img, ctr, ax(Gb, Db), ang, 0, 360, (165, 200, 222), -1, cv2.LINE_AA, 4)            # bois clair
    for k in (0.75, 0.5):
        cv2.ellipse(img, ctr, ax(Gb * k, Db * k), ang, 0, 360, (150, 185, 205), 2, cv2.LINE_AA, 4)  # cernes
    cv2.ellipse(img, ctr, ax(Gb * 0.18, Db * 0.18), ang, 0, 360, (80, 110, 135), -1, cv2.LINE_AA, 4)  # moelle
    img = cv2.GaussianBlur(img, (0, 0), 1.2) + rng.normal(0, 3, img.shape)
    cv2.imwrite(nom + ".png", np.clip(img, 0, 255).astype(np.uint8))
    return {"nom": nom, "G_ext": G, "P_ext": D, "G_bois": Gb, "P_bois": Db, "e": e, "S_ext": math.pi / 4 * G * D,
            "S_bois": math.pi / 4 * Gb * Db, "angle": angle_coupe}
V = [vue("v1_blanc", 235, 300, 30, 14, 15), vue("v2_blanc", 235, 260, 40, 10, -30, -1),
     vue("v3_gris", 140, 320, 25, 16, 80), vue("v4_noir", 20, 300, 30, 12, 10),
     vue("v5_blanc_rond", 235, 300, 8, 12, 45)]
json.dump(V, open("verite.json", "w"), indent=1)
