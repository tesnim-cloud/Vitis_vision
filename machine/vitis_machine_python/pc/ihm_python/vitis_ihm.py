#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vitis_ihm.py — IHM TACTILE de la machine Vitis Optima, EN PYTHON SEUL (Tkinter), à la place de l'IHM C# (VitisIHM).
Tesnim, 22/12/2026. Copie « vitis_machine_python » : le dossier « vitis_machine » (C#) n'est PAS modifié.

Même rôle et même liaison que l'IHM C# :
    Python vision (profil_coupe_0p01mm.py + serveur_ihm.py, port 5055)  ──trames──▶  CETTE IHM
        trame = « VITS » + longueur JSON (4 octets) + longueur JPEG (4 octets) + JSON + JPEG (image caméra 1)
    CETTE IHM  ──lignes──▶  Python :  « K 115 » (touche s) · « B DEPART » / « B JOG_TRANSLATION 1.0 » (boutons machine)

Pages (dessin de Tesnim du 21/12) :
    ACCUEIL      : OPÉRATEUR · MAINTENANCE (identifiant + mot de passe, clavier à l'écran)
    OPÉRATEUR    : caméra 1 (avant coupe) │ caméra 2 (après coupe) ; sous chacune d · D · S + CATÉGORIE
    MAINTENANCE  : caméra 1 + FACE PRÉDITE + réglages │ machine manuelle + mesures │ caméra 2 + FACE RÉELLE + réglages
    BARRE DU BAS : état machine + DÉPART SERRER DESSERRER ANGLE COUPE … PAS À PAS SUIVANT · ORIGINE VALIDER VALIDER · ARRÊT

Rien à installer à part Tkinter (Ubuntu : sudo apt install python3-tk) ; OpenCV et numpy sont déjà là pour la vision.
Lancement : automatique par le programme vision (serveur_ihm.lancer_ihm), ou à la main :
    python3 vitis_ihm.py [--port 5055] [--hote 127.0.0.1] [--plein-ecran] [--ecran 1]
"""
import argparse                       # options de la ligne de commande
import base64                         # images opérateur / caméra 2 envoyées en texte dans le JSON
import hashlib                        # empreinte SHA-256 du mot de passe (pas de mot de passe en clair)
import json                           # trames de Python
import socket                         # liaison TCP avec la vision
import struct                         # longueurs 4 octets « big-endian » des trames
import subprocess                     # xrandr : liste des écrans (plein écran sur l'écran tactile)
import threading                      # fil réseau (la fenêtre ne se fige jamais)
import time                           # reconnexion, images/s, double appui QUITTER
import tkinter as tk                  # la fenêtre (Ubuntu : paquet python3-tk)

import cv2                            # décodage JPEG + redimensionnement des images
import numpy as np                    # tableaux (images, graphiques)

# =====================================================================================================
# RÉGLAGES
# =====================================================================================================
ADMIN_UTILISATEUR = "admin"           # identifiant MAINTENANCE (le même que dans l'IHM C#)
ADMIN_EMPREINTE = "ef797c8118f02dfb649607dd5d3f8c7623048c9c063d532cc95c5ed7a898a64f"   # SHA-256 de 12345678
# pour changer le mot de passe : python3 -c "import hashlib;print(hashlib.sha256(b'NOUVEAU').hexdigest())"
PERIODE_MS = 33                       # rafraîchissement de l'écran (≈ 30 fois / s ; on saute les vieilles trames)
PERIODE_GRAPHES_S = 0.3               # les graphiques sont redessinés au plus 3 fois / s (Tkinter est lent)

# couleurs (les mêmes que l'IHM C#, thème sombre)
FOND = "#0E1216"                      # fond de la fenêtre
CARTE = "#1B2128"                     # fond des cartes
BORD = "#2A323C"                      # bord des cartes
TEXTE = "#E6EBF0"                     # texte principal
DOUX = "#8C98A6"                      # texte secondaire
VIGNE = "#7CC36E"                     # vert « vigne » (surface, OK)
ALERTE = "#FF8A80"                    # rouge clair (messages d'erreur)
CYAN = "#38D1E0"                      # valeurs sous la souris, ellipse
BOUTON = "#2F4A5C"                    # bouton normal
BOUTON_VERT = "#2E7D32"               # DÉPART, ENREGISTRER
BOUTON_ROUGE = "#7A2E2E"              # ARRÊT, QUITTER, barre MAINTENANCE (dessin : en rouge)
BOUTON_ATTENDU = "#3E8E35"            # le bouton que le cycle attend (vert vif + bord blanc)
BOUTON_GRIS = "#3A424C"               # bouton pas possible maintenant (grisé)
COULEURS_DIAM = ["#26313C", "#8A5A12", "#2E7D32", "#1565C0", "#6A1B9A", "#8A5A12"]   # catégorie 0 … 5
POLICE = "DejaVu Sans"                # police lisible, accents OK, présente sur Ubuntu


def police(taille, gras=False):
    """Police Tkinter (taille en points)."""
    return (POLICE, taille, "bold" if gras else "normal")


# =====================================================================================================
# PETITS OUTILS : nombres à la française (virgule), lecture prudente du JSON
# =====================================================================================================
def nombre(d, nom):
    """Valeur numérique d[nom] (float) ou None (absent, null, pas un nombre)."""
    if not isinstance(d, dict):
        return None
    v = d.get(nom)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def texte(d, nom):
    """Texte d[nom] ou None."""
    v = d.get(nom) if isinstance(d, dict) else None
    return v if isinstance(v, str) else None


def vrai(d, nom):
    """True seulement si d[nom] vaut exactement true."""
    return isinstance(d, dict) and d.get(nom) is True


def objet(d, nom):
    """Sous-objet d[nom] (dict) ou None."""
    v = d.get(nom) if isinstance(d, dict) else None
    return v if isinstance(v, dict) else None


def fmt(v, dec=2):
    """12345.678 → « 12 345,68 » (virgule française) ; None / NaN → « — »."""
    if v is None or (isinstance(v, float) and v != v):
        return "—"
    s = f"{v:,.{dec}f}"                                           # 12,345.68 (format anglais)
    return s.replace(",", " ").replace(".", ",")                  # → 12 345,68


def signe(v, dec=2):
    """Nombre signé (+1,23 / −0,50) ou « — »."""
    return "—" if v is None else ("+" if v >= 0 else "−") + fmt(abs(v), dec)


def avec_u(v, dec, u):
    """Nombre + unité, ou « — »."""
    return "—" if v is None else f"{fmt(v, dec)} {u}"


def tableau(d, nom):
    """Liste JSON → tableau numpy (les null deviennent NaN)."""
    v = d.get(nom) if isinstance(d, dict) else None
    if not isinstance(v, list):
        return np.zeros(0)
    return np.array([x if isinstance(x, (int, float)) else np.nan for x in v], dtype=float)


def jpeg_vers_bgr(octets):
    """JPEG (octets) → image BGR numpy, ou None."""
    if not octets:
        return None
    return cv2.imdecode(np.frombuffer(octets, np.uint8), cv2.IMREAD_COLOR)


# =====================================================================================================
# LIAISON AVEC LA VISION (fil réseau séparé, reconnexion automatique toutes les secondes)
# =====================================================================================================
class ClientVision:
    """Reçoit les trames de serveur_ihm.py ; garde seulement la DERNIÈRE (pas de retard si l'écran est lent)."""

    def __init__(self, hote, port):
        self.hote, self.port = hote, port                         # adresse de Python (127.0.0.1 = ce PC)
        self.sock = None                                          # connexion en cours (None = pas connecté)
        self.verrou = threading.Lock()                            # protège sock et derniere
        self.derniere = None                                      # (dict JSON, octets JPEG) pas encore affichée
        self.connecte = False                                     # lu par l'IHM (pastille de connexion)
        self.actif = True                                         # False = fermeture
        threading.Thread(target=self._boucle, daemon=True, name="ClientVision").start()

    def _boucle(self):
        while self.actif:
            try:
                s = socket.create_connection((self.hote, self.port), timeout=2)   # erreur si Python n'écoute pas
                s.settimeout(None)                                # lecture bloquante ensuite
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                with self.verrou:
                    self.sock = s
                self.connecte = True
                self._lire(s)
            except (OSError, ValueError):
                pass                                              # Python absent ou connexion coupée : on réessaie
            self._fermer()
            self.connecte = False
            time.sleep(1.0)

    def _lire(self, s):
        f = s.makefile("rb")                                      # lecture « exactement n octets » simple
        while self.actif:
            entete = f.read(12)
            if len(entete) < 12:
                raise OSError("connexion fermée par Python")
            if entete[:4] != b"VITS":
                raise ValueError("trame invalide (marque VITS absente)")
            n1, n2 = struct.unpack(">II", entete[4:])            # longueurs JSON et JPEG
            if n1 > 50_000_000 or n2 > 50_000_000:
                raise ValueError("taille de trame absurde")
            js = f.read(n1)
            jp = f.read(n2) if n2 else b""
            if len(js) < n1 or len(jp) < n2:
                raise OSError("trame coupée")
            d = json.loads(js.decode("utf-8"))
            with self.verrou:
                self.derniere = (d, jp)                           # la précédente, pas affichée, est sautée

    def prendre(self):
        """La dernière trame reçue (et l'oublie), ou None."""
        with self.verrou:
            t, self.derniere = self.derniere, None
        return t

    def envoyer_ligne(self, ligne):
        """Une ligne vers Python (« B DEPART », « K 115 »). Sans effet si pas connecté."""
        with self.verrou:
            if self.sock is None:
                return
            try:
                self.sock.sendall((ligne + "\n").encode("utf-8"))
            except OSError:
                pass                                              # la boucle réseau verra la coupure

    def envoyer_touche(self, code):
        """Une touche vers Python (code ASCII, ex. 115 = « s »)."""
        self.envoyer_ligne(f"K {int(code)}")

    def _fermer(self):
        with self.verrou:
            if self.sock is not None:
                try:
                    self.sock.close()
                except OSError:
                    pass
            self.sock = None

    def fermer(self):
        self.actif = False
        self._fermer()


# =====================================================================================================
# WIDGETS
# =====================================================================================================
class VueImage(tk.Canvas):
    """Image caméra ajustée au cadre (proportions gardées), message tant qu'il n'y a pas d'image,
    ligne rouge optionnelle au centre de l'image (repère caméra 1)."""

    def __init__(self, parent, attente="", ligne_centre=False):
        super().__init__(parent, bg="#0B0E11", highlightthickness=0)
        self.attente = attente                                    # texte affiché sans image
        self.ligne_centre = ligne_centre                          # True : ligne rouge verticale au centre
        self.photo = None                                         # garder une référence (sinon Tk efface l'image)
        self.img = None                                           # dernière image BGR (redessinée si la taille change)
        self.bind("<Configure>", lambda e: self._dessiner())

    def montrer(self, img):
        """Nouvelle image BGR (ou None = garder l'ancienne)."""
        if img is not None:
            self.img = img
            self._dessiner()

    def message(self, txt):
        """Change le texte d'attente (affiché tant qu'aucune image n'est arrivée)."""
        self.attente = txt
        if self.img is None:
            self._dessiner()

    def oublier(self):
        """Plus d'image (ex. Python déconnecté) : on remontre le texte d'attente."""
        self.img = None
        self._dessiner()

    def _dessiner(self):
        w, h = max(self.winfo_width(), 2), max(self.winfo_height(), 2)
        self.delete("all")
        if self.img is None:
            self.create_text(w // 2, h // 2, text=self.attente, fill=DOUX, font=police(15), width=w - 20,
                             justify="center")
            return
        ih, iw = self.img.shape[:2]
        k = min(w / iw, h / ih)                                   # même facteur en x et y : pas de déformation
        nw, nh = max(1, int(iw * k)), max(1, int(ih * k))
        petite = cv2.resize(self.img, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(petite, cv2.COLOR_BGR2RGB)
        ppm = f"P6 {nw} {nh} 255 ".encode() + rgb.tobytes()      # format PPM : Tk le lit sans bibliothèque en plus
        self.photo = tk.PhotoImage(data=ppm, format="PPM")
        self.create_image(w // 2, h // 2, image=self.photo)
        if self.ligne_centre:                                     # centre de l'IMAGE = centre du cadre (centrée)
            self.create_line(w // 2, (h - nh) // 2, w // 2, (h + nh) // 2, fill="#FF3D00", width=2)


class Graphe(tk.Canvas):
    """Petit graphique dessiné à la main (lignes, points, ligne verticale, polygone), recadrage automatique,
    option « même échelle en x et y » (vraie forme de la face), valeur sous la souris."""

    def __init__(self, parent, survol=None):
        super().__init__(parent, bg="#151A20", highlightthickness=0, height=160)
        self.series = []                                          # éléments à dessiner (voir dessiner)
        self.xlabel = self.ylabel = ""
        self.egale = False                                        # True : 1 mm en x = 1 mm en y à l'écran
        self.survol = survol                                      # fonction(x) appelée quand la souris bouge
        self.cadre = None                                         # (x0, x1, y0, y1, gauche, haut, largeur, hauteur)
        self.bind("<Configure>", lambda e: self._dessiner())
        self.bind("<Motion>", self._souris)

    def dessiner(self, series, xlabel, ylabel, egale=False):
        """series : liste de dicts {type: ligne|points|vline|polygone, x, y, couleur, tirets, legende}."""
        self.series, self.xlabel, self.ylabel, self.egale = series, xlabel, ylabel, egale
        self._dessiner()

    def _limites(self, L, H):
        xs = [s["x"] for s in self.series if s["type"] != "vline" and len(s["x"])]
        ys = [s["y"] for s in self.series if s["type"] != "vline" and len(s["y"])]
        if not xs:
            return None
        x = np.concatenate(xs); y = np.concatenate(ys)
        x = x[np.isfinite(x)]; y = y[np.isfinite(y)]
        if x.size == 0 or y.size == 0:
            return None
        x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        if x1 - x0 < 1e-9: x0, x1 = x0 - 1, x1 + 1
        if y1 - y0 < 1e-9: y0, y1 = y0 - 1, y1 + 1
        mx, my = 0.03 * (x1 - x0), 0.10 * (y1 - y0)              # petite marge autour des données
        x0, x1, y0, y1 = x0 - mx, x1 + mx, y0 - my, y1 + my
        if self.egale:                                            # même nombre de mm par pixel en x et en y
            par_px = max((x1 - x0) / L, (y1 - y0) / H)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            x0, x1 = cx - par_px * L / 2, cx + par_px * L / 2
            y0, y1 = cy - par_px * H / 2, cy + par_px * H / 2
        return x0, x1, y0, y1

    def _dessiner(self):
        self.delete("all")
        W, H = max(self.winfo_width(), 50), max(self.winfo_height(), 50)
        g, d, h, b = 52, 10, 8, 30                                # marges : gauche, droite, haut, bas (graduations)
        L, Hh = W - g - d, H - h - b
        lim = self._limites(L, Hh)
        if lim is None:
            self.create_text(W // 2, H // 2, text="pas de données", fill=DOUX, font=police(10))
            self.cadre = None
            return
        x0, x1, y0, y1 = lim
        self.cadre = (x0, x1, y0, y1, g, h, L, Hh)
        X = lambda v: g + (v - x0) / (x1 - x0) * L               # données → pixels
        Y = lambda v: h + (y1 - v) / (y1 - y0) * Hh
        for i in range(5):                                        # quadrillage + graduations
            vx = x0 + (x1 - x0) * i / 4; vy = y0 + (y1 - y0) * i / 4
            self.create_line(X(vx), h, X(vx), h + Hh, fill="#2A323C")
            self.create_line(g, Y(vy), g + L, Y(vy), fill="#2A323C")
            self.create_text(X(vx), h + Hh + 10, text=fmt(vx, 2), fill=DOUX, font=police(8))
            self.create_text(g - 4, Y(vy), text=fmt(vy, 2), fill=DOUX, font=police(8), anchor="e")
        self.create_text(g + L // 2, H - 6, text=self.xlabel, fill=DOUX, font=police(8))
        ly = 12                                                    # légende, en haut à droite
        for s in self.series:
            c = s.get("couleur", TEXTE)
            tir = (4, 3) if s.get("tirets") else None
            x, y = s["x"], s["y"]
            if s["type"] == "polygone" and len(x) > 2:
                pts = [v for xi, yi in zip(x, y) if np.isfinite(xi) and np.isfinite(yi) for v in (X(xi), Y(yi))]
                if len(pts) >= 6:
                    self.create_polygon(pts, fill=s.get("remplissage", "#C8A27A"), outline=c)
            elif s["type"] == "ligne":
                bloc = []                                         # une ligne par morceau sans NaN
                for xi, yi in zip(x, y):
                    if np.isfinite(xi) and np.isfinite(yi):
                        bloc += [X(xi), Y(yi)]
                    else:
                        if len(bloc) >= 4: self.create_line(bloc, fill=c, width=s.get("epaisseur", 2), dash=tir)
                        bloc = []
                if len(bloc) >= 4: self.create_line(bloc, fill=c, width=s.get("epaisseur", 2), dash=tir)
            elif s["type"] == "points":
                for xi, yi in zip(x, y):
                    if np.isfinite(xi) and np.isfinite(yi):
                        self.create_oval(X(xi) - 2, Y(yi) - 2, X(xi) + 2, Y(yi) + 2, fill=c, outline=c)
            elif s["type"] == "vline" and len(x):
                self.create_line(X(x[0]), h, X(x[0]), h + Hh, fill=c, width=2, dash=tir)
            if s.get("legende"):
                self.create_text(g + L - 4, ly, text=s["legende"], fill=c, font=police(8), anchor="e")
                ly += 12

    def _souris(self, e):
        if self.cadre is None or self.survol is None:
            return
        x0, x1, _, _, g, _, L, _ = self.cadre
        self.survol(x0 + (e.x - g) / L * (x1 - x0))               # pixel → valeur x


def bouton(parent, txt, cmd, couleur=BOUTON, taille=14, hauteur=2, largeur=None):
    """Gros bouton tactile."""
    b = tk.Button(parent, text=txt, command=cmd, bg=couleur, fg="white", activebackground=couleur,
                  activeforeground="white", disabledforeground="#7D8792", font=police(taille, True),
                  relief="flat", bd=0, highlightthickness=3, highlightbackground=FOND, height=hauteur)
    if largeur:
        b.configure(width=largeur)
    b.couleur = couleur                                            # couleur « normale » (gardée pour les états)
    return b


def colorer(b, actif, attendu=False, rouge=False):
    """État d'un bouton de la barre : grisé (pas possible), normal, ou ATTENDU (vert vif, bord blanc)."""
    fond = BOUTON_ATTENDU if attendu else (BOUTON_ROUGE if rouge else b.couleur)
    b.configure(state="normal" if actif else "disabled", bg=fond if actif else BOUTON_GRIS,
                activebackground=fond, highlightbackground="white" if attendu else FOND)


def carte(parent, titre=None, **kw):
    """Cadre « carte » (fond un peu plus clair, bord fin) avec un titre en petites capitales."""
    c = tk.Frame(parent, bg=CARTE, highlightthickness=1, highlightbackground=BORD, **kw)
    if titre is not None:
        c.titre = tk.Label(c, text=titre, bg=CARTE, fg=DOUX, font=police(10, True), anchor="w")
        c.titre.pack(fill="x", padx=10, pady=(6, 2))
    return c


def label(parent, txt="", taille=12, gras=False, fg=TEXTE, bg=CARTE, **kw):
    return tk.Label(parent, text=txt, font=police(taille, gras), fg=fg, bg=bg, **kw)


# =====================================================================================================
# LA FENÊTRE
# =====================================================================================================
class IHM(tk.Tk):
    # ---------------------------------------------------------------- barre du bas (opérateur + maintenance)
    # (texte, colonne, ligne, nb de colonnes, couleur, choix du nom envoyé selon les boutons actifs)
    BOUTONS_CYCLE = [
        ("DÉPART",    0, 0, 1, BOUTON_VERT, lambda a: "DEPART" if "DEPART" in a else None),
        ("ORIGINE",   0, 1, 1, BOUTON,      lambda a: "ORIGINE" if "ORIGINE" in a else None),
        ("SERRER",    1, 0, 1, BOUTON,      lambda a: "SERRER_BRANCHE" if "SERRER_BRANCHE" in a
                                            else "SERRER" if "SERRER" in a else None),
        ("DESSERRER", 2, 0, 1, BOUTON,      lambda a: "DESSERRER_BRANCHE" if "DESSERRER_BRANCHE" in a
                                            else "DESSERRER" if "DESSERRER" in a else None),
        ("VALIDER ✔", 1, 1, 2, BOUTON,      lambda a: "OK_CYCLE" if "OK_CYCLE" in a else None),   # branche bien tenue
        ("ANGLE",     3, 0, 1, BOUTON,      lambda a: "ANGLE" if "ANGLE" in a else None),         # balayage du bourgeon
        ("VALIDER ✔", 3, 1, 1, BOUTON,      lambda a: "ANGLE_OK" if "ANGLE_OK" in a else None),   # angle vu : la suite
        ("COUPE",     4, 0, 1, BOUTON,      lambda a: "COUPE_OK" if "COUPE_OK" in a else None),   # ordre de couper
        ("PAS À PAS", 6, 0, 1, BOUTON,      lambda a: "PAS_A_PAS" if "PAS_A_PAS" in a else None),
        ("SUIVANT ▶", 7, 0, 1, BOUTON,      lambda a: "SUIVANT" if "SUIVANT" in a else None),
    ]
    BOUTONS_MOMENT = [("COUPER_BOUT", "OUI, COUPER ICI", BOUTON_VERT), ("ANNULER_COUPE", "NON, RETOUR ORIGINE", BOUTON),
                      ("TERMINE", "TERMINÉ ✔", BOUTON_VERT), ("ACQUITTER", "ACQUITTER", BOUTON)]
    BOUTONS_MANUELS = [("JOG_TRANSLATION", "− 10 mm", -10.0), ("JOG_TRANSLATION", "+ 10 mm", 10.0),
                       ("JOG_TRANSLATION", "− 1 mm", -1.0), ("JOG_TRANSLATION", "+ 1 mm", 1.0),
                       ("JOG_ROTATION", "− 10°", -10.0), ("JOG_ROTATION", "+ 10°", 10.0),
                       ("ZERO_ROTATION", "ZÉRO °", None), ("ACQUITTER", "ACQUITTER", None),
                       ("REPERE_CAM1", "REPÈRE CAM 1", None), ("REPERE_LAME", "REPÈRE LAME", None),
                       ("REPERE_CAM2", "REPÈRE CAM 2", None)]
    NOMS_CYCLE = {"DEPART", "ORIGINE", "SERRER", "DESSERRER", "SERRER_BRANCHE", "DESSERRER_BRANCHE", "OK_CYCLE",
                  "ANGLE", "ANGLE_OK", "COUPE_OK", "PAS_A_PAS", "SUIVANT", "COUPER_BOUT", "ANNULER_COUPE",
                  "TERMINE", "ACQUITTER"}
    ATTENDUS = {"SERRER_BRANCHE", "DESSERRER_BRANCHE", "OK_CYCLE", "ANGLE", "ANGLE_OK", "COUPE_OK", "SUIVANT"}

    def __init__(self, args):
        super().__init__()
        self.title("Vitis Optima")
        self.configure(bg=FOND)
        self.geometry("1600x950")
        self.client = ClientVision(args.hote, args.port)
        self.mode = "accueil"                                      # accueil | operateur | maintenance
        self.actifs = set()                                        # boutons possibles (dernière trame)
        self.u = "mm"                                              # unité de la caméra 1 (mm ou px)
        self.n_images, self.t_fps = 0, time.time()                 # images / seconde
        self.t_graphes = 0.0                                       # dernier dessin des graphiques
        self.quitter_arme = 0.0                                    # heure du 1er appui sur QUITTER
        self.saisie = {"util": "", "mdp": ""}                      # connexion MAINTENANCE
        self.champ = "util"                                        # champ où l'on tape
        self.profil = (np.zeros(0), np.zeros(0))                   # données du graphique profil (survol)
        self.face = (np.zeros(0), np.zeros(0))                     # données du graphique face (survol)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._barre_haut()
        self.pages = tk.Frame(self, bg=FOND)
        self.pages.grid(row=1, column=0, sticky="nsew")
        self.pages.rowconfigure(0, weight=1); self.pages.columnconfigure(0, weight=1)
        self.page_accueil = self._page_accueil()
        self.page_operateur = self._page_operateur()
        self.page_maintenance = self._page_maintenance()
        self._barre_machine()
        self._connexion()
        self.bind_all("<Key>", self._touche)
        self.protocol("WM_DELETE_WINDOW", self._fermer)
        self.aller("accueil")
        if args.plein_ecran:
            self.after(200, lambda: self._plein_ecran(args.ecran))
        self.after(PERIODE_MS, self._boucle)

    # ================================================================================== BARRE DU HAUT
    def _barre_haut(self):
        b = tk.Frame(self, bg=FOND, highlightthickness=1, highlightbackground=BORD)
        b.grid(row=0, column=0, sticky="ew")
        b.columnconfigure(1, weight=1)
        g = tk.Frame(b, bg=FOND); g.grid(row=0, column=0, sticky="w", padx=12, pady=8)
        self.btn_accueil = bouton(g, "← ACCUEIL", lambda: self.aller("accueil"), taille=13, hauteur=1)
        self.btn_accueil.pack(side="left", padx=(0, 12))
        tk.Label(g, text="● VITIS OPTIMA", fg=VIGNE, bg=FOND, font=police(15, True)).pack(side="left")
        self.titre = tk.Label(b, text="", fg=TEXTE, bg="#26313C", font=police(20, True), padx=40, pady=4)
        self.titre.grid(row=0, column=1)                           # titre de la page, au milieu (dessin)
        d = tk.Frame(b, bg=FOND); d.grid(row=0, column=2, sticky="e", padx=12, pady=8)
        self.txt_session = label(d, "", 10, fg=DOUX, bg=FOND); self.txt_session.pack(side="left", padx=6)
        self.txt_unite = label(d, "—", 10, bg="#26313C", padx=8, pady=3); self.txt_unite.pack(side="left", padx=4)
        self.txt_connexion = label(d, "● En attente de Python…", 10, bg="#3A2222", padx=8, pady=3)
        self.txt_connexion.pack(side="left", padx=4)
        self.txt_fps = label(d, "", 10, fg=DOUX, bg=FOND, width=8); self.txt_fps.pack(side="left")
        self.btn_quitter = bouton(d, "QUITTER", self._quitter, BOUTON_ROUGE, 13, 1, 14)
        self.btn_quitter.pack(side="left", padx=(10, 0))          # QUITTER : coin en haut à droite, partout

    # ================================================================================== PAGE ACCUEIL
    def _page_accueil(self):
        p = tk.Frame(self.pages, bg=FOND)
        p.grid(row=0, column=0, sticky="nsew")
        c = tk.Frame(p, bg=FOND); c.place(relx=0.5, rely=0.45, anchor="center")
        label(c, "Choisir un mode", 22, True, bg=FOND).pack(pady=(0, 30))
        r = tk.Frame(c, bg=FOND); r.pack()
        bouton(r, "OPÉRATEUR", lambda: self.aller("operateur"), BOUTON_VERT, 26, 4, 16).pack(side="left", padx=20)
        bouton(r, "MAINTENANCE", self._ouvrir_connexion, BOUTON, 26, 4, 16).pack(side="left", padx=20)
        return p

    # ================================================================================== PAGE OPÉRATEUR
    def _page_operateur(self):
        p = tk.Frame(self.pages, bg=FOND)
        p.grid(row=0, column=0, sticky="nsew", padx=14, pady=10)
        p.columnconfigure((0, 1), weight=1, uniform="col"); p.rowconfigure(0, weight=1)
        self.op_cam, self.op_case = {}, {}
        for i, (titre, attente) in enumerate([("CAMÉRA 1 · AVANT COUPE", "Placer une branche devant la caméra 1…"),
                                              ("CAMÉRA 2 · APRÈS COUPE", "En attente de la caméra 2…")]):
            c = carte(p, titre); c.grid(row=0, column=i, sticky="nsew", padx=(0, 8) if i == 0 else (8, 0))
            self.op_cam[i + 1] = VueImage(c, attente); self.op_cam[i + 1].pack(fill="both", expand=True, padx=8, pady=(0, 8))
            self.op_case[i + 1] = self._case_face(p, "FACE PRÉDITE (CAMÉRA 1)" if i == 0 else "FACE RÉELLE (CAMÉRA 2)", 20)
            self.op_case[i + 1]["cadre"].grid(row=1, column=i, sticky="ew", pady=(10, 0), padx=(0, 8) if i == 0 else (8, 0))
        bas = tk.Frame(p, bg=FOND); bas.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.cmp_info = label(bas, "", 13, True, bg=FOND, anchor="w", justify="left"); self.cmp_info.pack(fill="x")
        self.op_message = label(bas, "", 12, fg=ALERTE, bg=FOND, anchor="w"); self.op_message.pack(fill="x")
        self.op_registre = label(bas, "", 11, fg=DOUX, bg=FOND, anchor="w"); self.op_registre.pack(fill="x")
        return p

    def _case_face(self, parent, titre, taille):
        """Case « diamètre d / diamètre D / surface S │ CATÉGORIE » (sous chaque caméra)."""
        c = carte(parent)
        g = tk.Frame(c, bg=CARTE); g.pack(side="left", fill="both", expand=True, padx=12, pady=6)
        t = label(g, titre, 10, True, fg=DOUX, anchor="w"); t.pack(fill="x")
        d = label(g, "diamètre d : —", taille, True, anchor="w"); d.pack(fill="x")
        D = label(g, "diamètre D : —", taille, True, anchor="w"); D.pack(fill="x")
        S = label(g, "surface S : —", taille, True, anchor="w"); S.pack(fill="x")
        cat = tk.Frame(c, bg=COULEURS_DIAM[0], width=200); cat.pack(side="right", fill="y", padx=10, pady=8)
        label(cat, "CATÉGORIE", 10, True, fg="white", bg=COULEURS_DIAM[0]).pack(pady=(6, 0))
        code = label(cat, "—", taille * 2, True, fg="white", bg=COULEURS_DIAM[0], width=5); code.pack()
        nom = label(cat, "", 10, fg="white", bg=COULEURS_DIAM[0], wraplength=190); nom.pack(pady=(0, 6))
        return {"cadre": c, "titre": t, "d": d, "D": D, "S": S, "cat": cat, "code": code, "nom": nom}

    # ================================================================================== PAGE MAINTENANCE
    def _page_maintenance(self):
        p = tk.Frame(self.pages, bg=FOND)
        p.grid(row=0, column=0, sticky="nsew", padx=10, pady=8)
        p.columnconfigure(0, weight=1, uniform="cam"); p.columnconfigure(2, weight=1, uniform="cam")
        p.columnconfigure(1, minsize=380); p.rowconfigure(0, weight=1)

        # ---------- colonne gauche : CAMÉRA 1 + FACE PRÉDITE + réglages caméra 1
        g = tk.Frame(p, bg=FOND); g.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        g.rowconfigure(0, weight=1); g.columnconfigure(0, weight=1)
        c = carte(g, "CAMÉRA 1 · AVANT COUPE"); c.grid(row=0, column=0, sticky="nsew")
        self.mt_message = label(c, "", 10, fg=ALERTE, anchor="e"); self.mt_message.place(relx=1.0, x=-10, y=6, anchor="ne")
        self.mt_cam1 = VueImage(c, "Démarrage de la caméra…", ligne_centre=True)
        self.mt_cam1.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        f = carte(g); f.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        n = tk.Frame(f, bg=CARTE); n.pack(side="left", padx=10, pady=6)
        self.mt_titre_face = label(n, "FACE PRÉDITE", 10, True, fg=DOUX, anchor="w"); self.mt_titre_face.pack(fill="x")
        self.mt_S = label(n, "S —", 22, True, fg=VIGNE, anchor="w"); self.mt_S.pack(fill="x")
        self.mt_D = label(n, "D —", 15, True, anchor="w"); self.mt_D.pack(fill="x")
        self.mt_d = label(n, "d —", 15, True, anchor="w"); self.mt_d.pack(fill="x")
        self.mt_ecart = label(n, "", 9, fg=DOUX, anchor="w", wraplength=240, justify="left"); self.mt_ecart.pack(fill="x")
        self.mt_cat1 = self._petite_cat(f)
        gf = tk.Frame(f, bg=CARTE); gf.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        self.survol_face = label(gf, "", 9, fg=CYAN, anchor="w"); self.survol_face.pack(fill="x")
        self.graphe_face = Graphe(gf, self._survol_face); self.graphe_face.pack(fill="both", expand=True)
        self.boutons_vision(g, 2, [("u", "COUPE −"), ("i", "COUPE +"), ("o", "SENS COUPE"), ("g", "BRUIT / LISSÉ"),
                                   ("j", "PÉRIGÉE −"), ("k", "PÉRIGÉE +"), ("+", "EXPO CAM 1 +"), ("-", "EXPO CAM 1 −")], 4)
        self.reglage1 = label(g, "", 10, fg=DOUX, bg=FOND, anchor="w"); self.reglage1.grid(row=3, column=0, sticky="ew")

        # ---------- colonne du milieu : MACHINE (manuel) + VISION + profil 0,01 mm + toutes les mesures (défilantes)
        m = tk.Frame(p, bg=FOND); m.grid(row=0, column=1, sticky="nsew", padx=6)
        m.rowconfigure(0, weight=1); m.columnconfigure(0, weight=1)
        toile = tk.Canvas(m, bg=FOND, highlightthickness=0, width=360)
        defil = tk.Scrollbar(m, orient="vertical", command=toile.yview, width=26)   # large : écran tactile
        toile.configure(yscrollcommand=defil.set)
        toile.grid(row=0, column=0, sticky="nsew"); defil.grid(row=0, column=1, sticky="ns")
        dedans = tk.Frame(toile, bg=FOND)
        fen = toile.create_window(0, 0, window=dedans, anchor="nw")
        dedans.bind("<Configure>", lambda e: toile.configure(scrollregion=toile.bbox("all")))
        toile.bind("<Configure>", lambda e: toile.itemconfigure(fen, width=e.width))
        for w in (toile, dedans):                                  # molette (souris) : défilement
            w.bind("<Button-4>", lambda e: toile.yview_scroll(-3, "units"))
            w.bind("<Button-5>", lambda e: toile.yview_scroll(3, "units"))
        man = carte(dedans, "MACHINE · MOUVEMENTS MANUELS"); man.pack(fill="x", pady=(0, 8))
        grille = tk.Frame(man, bg=CARTE); grille.pack(fill="x", padx=6, pady=(0, 6))
        self.btn_manuels = []
        for k, (nom, txt, val) in enumerate(self.BOUTONS_MANUELS):
            b = bouton(grille, txt, lambda n=nom, v=val: self.bouton_machine(n, v), taille=12, hauteur=2)
            b.grid(row=k // 2, column=k % 2, sticky="ew", padx=3, pady=3)
            self.btn_manuels.append((nom, b))
        grille.columnconfigure((0, 1), weight=1)
        vis = carte(dedans, "VISION"); vis.pack(fill="x", pady=(0, 8))
        gv = tk.Frame(vis, bg=CARTE); gv.pack(fill="x", padx=6, pady=(0, 6)); gv.columnconfigure((0, 1), weight=1)
        bouton(gv, "ENREGISTRER", lambda: self.envoyer_code("s"), BOUTON_VERT, 12).grid(row=0, column=0, sticky="ew", padx=3)
        bouton(gv, "MOYENNE", lambda: self.envoyer_code("a"), BOUTON, 12).grid(row=0, column=1, sticky="ew", padx=3)
        pr = carte(dedans, "DIAMÈTRE / 0,01 MM"); pr.pack(fill="x", pady=(0, 8))
        self.survol_profil = label(pr, "", 9, fg=CYAN, anchor="w"); self.survol_profil.pack(fill="x", padx=10)
        self.graphe_profil = Graphe(pr, self._survol_profil); self.graphe_profil.configure(height=200)
        self.graphe_profil.pack(fill="x", padx=6, pady=(0, 6))
        self.cartes = []                                           # [(carte, [(fonction valeur, Label)])]
        for titre, lignes in self._def_cartes():
            c = carte(dedans, titre); c.pack(fill="x", pady=(0, 8))
            L = []
            for etiq, fn in lignes:
                r = tk.Frame(c, bg=CARTE); r.pack(fill="x", padx=10, pady=1)
                label(r, etiq, 10, fg=DOUX, anchor="w").pack(side="left")
                v = label(r, "—", 10, True, anchor="e"); v.pack(side="right")
                L.append((fn, v))
            self.cartes.append(L)

        # ---------- colonne droite : CAMÉRA 2 + FACE RÉELLE + réglages caméra 2
        d = tk.Frame(p, bg=FOND); d.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        d.rowconfigure(0, weight=1); d.columnconfigure(0, weight=1)
        c = carte(d, "CAMÉRA 2 · APRÈS COUPE"); c.grid(row=0, column=0, sticky="nsew")
        self.mt_cam2 = VueImage(c, "En attente de la caméra 2…"); self.mt_cam2.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        f = carte(d); f.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        n = tk.Frame(f, bg=CARTE); n.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        label(n, "FACE RÉELLE", 10, True, fg=DOUX, anchor="w").pack(fill="x")
        self.mt2_S = label(n, "S —", 22, True, fg=VIGNE, anchor="w"); self.mt2_S.pack(fill="x")
        self.mt2_D = label(n, "D —", 15, True, anchor="w"); self.mt2_D.pack(fill="x")
        self.mt2_d = label(n, "d —", 15, True, anchor="w"); self.mt2_d.pack(fill="x")
        self.mt2_msg = label(n, "", 9, fg=DOUX, anchor="w", wraplength=300, justify="left"); self.mt2_msg.pack(fill="x")
        self.mt_cat2 = self._petite_cat(f)
        self.boutons_vision(d, 2, [("%", "BRUIT / LISSÉ"), ("<", "EXPO CAM 2 −"), (">", "EXPO CAM 2 +")], 3)
        self.reglage2 = label(d, "", 10, fg=DOUX, bg=FOND, anchor="w"); self.reglage2.grid(row=3, column=0, sticky="ew")
        return p

    def _petite_cat(self, parent):
        """Petite case CATÉGORIE (page MAINTENANCE)."""
        cat = tk.Frame(parent, bg=COULEURS_DIAM[0]); cat.pack(side="right", fill="y", padx=8, pady=8)
        label(cat, "CATÉGORIE", 9, True, fg="white", bg=COULEURS_DIAM[0]).pack(pady=(4, 0), padx=10)
        code = label(cat, "—", 30, True, fg="white", bg=COULEURS_DIAM[0]); code.pack()
        nom = label(cat, "", 9, fg="white", bg=COULEURS_DIAM[0], wraplength=140); nom.pack(pady=(0, 4))
        return {"cat": cat, "code": code, "nom": nom}

    def boutons_vision(self, parent, ligne, defs, colonnes):
        """Rangée de boutons de réglage vision : chaque bouton envoie sa touche à Python (comme le clavier)."""
        r = tk.Frame(parent, bg=FOND); r.grid(row=ligne, column=0, sticky="ew", pady=(8, 0))
        for k, (touche, txt) in enumerate(defs):
            b = bouton(r, txt, lambda t=touche: self.envoyer_code(t), taille=11, hauteur=2)
            b.grid(row=k // colonnes, column=k % colonnes, sticky="ew", padx=3, pady=3)
        r.columnconfigure(tuple(range(colonnes)), weight=1)

    # ================================================================================== BARRE MACHINE (bas)
    def _barre_machine(self):
        b = tk.Frame(self, bg=FOND, highlightthickness=1, highlightbackground=BORD)
        b.grid(row=2, column=0, sticky="ew")
        b.columnconfigure(0, weight=1)
        self.pastille = tk.Frame(b, bg="#3A2222"); self.pastille.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        self.txt_etat = label(self.pastille, "MACHINE : en attente de Python…", 14, True, fg="white", bg="#3A2222",
                              anchor="w", justify="left"); self.txt_etat.pack(fill="x", padx=12, pady=(4, 0))
        self.txt_erreur = label(self.pastille, "", 12, fg=ALERTE, bg="#3A2222", anchor="w", justify="left")
        self.txt_erreur.pack(fill="x", padx=12, pady=(0, 4))
        self.grille = tk.Frame(b, bg=FOND); self.grille.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))
        for col, poids in enumerate([1, 1, 1, 1, 1, 2, 1, 1, 1]):
            self.grille.columnconfigure(col, weight=poids, uniform=None)
        self.btn_cycle = []                                        # (fonction cible, ligne, bouton)
        for txt, col, lig, span, coul, cible in self.BOUTONS_CYCLE:
            bt = bouton(self.grille, txt, lambda c=cible: self._appui_cycle(c), coul, 14, 2)
            bt.grid(row=lig, column=col, columnspan=span, sticky="ew", padx=3, pady=3)
            self.btn_cycle.append((cible, lig, bt))
            if txt == "PAS À PAS":
                self.btn_pas = bt
        self.moment = tk.Frame(self.grille, bg=FOND); self.moment.grid(row=0, column=5, rowspan=2)
        self.btn_moment = []
        for nom, txt, coul in self.BOUTONS_MOMENT:                 # visibles seulement quand le cycle les attend
            bt = bouton(self.moment, txt, lambda n=nom: self.bouton_machine(n), coul, 13, 2)
            self.btn_moment.append((nom, bt))
        self.btn_arret = bouton(self.grille, "ARRÊT", lambda: self.client.envoyer_ligne("B ARRET"), BOUTON_ROUGE, 20, 4)
        self.btn_arret.grid(row=0, column=8, rowspan=2, sticky="nsew", padx=(10, 3), pady=3)   # jamais grisé

    def _appui_cycle(self, cible):
        nom = cible(self.actifs)
        if nom:
            self.bouton_machine(nom)

    def bouton_machine(self, nom, valeur=None):
        """Un appui machine → « B NOM [valeur] ». Sécurité : seulement les boutons de la page affichée."""
        if nom != "ARRET":
            permis = self.NOMS_CYCLE if self.mode == "operateur" else \
                self.NOMS_CYCLE | {n for n, _, _ in self.BOUTONS_MANUELS} if self.mode == "maintenance" else set()
            if nom not in permis:
                return
        self.client.envoyer_ligne(f"B {nom}" if valeur is None else f"B {nom} {valeur}")

    def envoyer_code(self, touche):
        """Touche vision (bouton OU clavier) → Python. Réservé à la MAINTENANCE."""
        if self.mode != "maintenance":
            return
        self.client.envoyer_touche(ord(touche))

    # ================================================================================== CONNEXION MAINTENANCE
    def _connexion(self):
        o = tk.Frame(self, bg="#000000")                           # voile sombre par-dessus les pages
        self.voile = o
        b = carte(o, "CONNEXION MAINTENANCE"); b.place(relx=0.5, rely=0.5, anchor="center")
        b.titre.configure(font=police(14, True))
        self.champs = {}
        for nom, txt in (("util", "Identifiant"), ("mdp", "Mot de passe")):
            label(b, txt, 11, fg=DOUX, anchor="w").pack(fill="x", padx=20)
            c = tk.Label(b, text="", bg="#151A20", fg=TEXTE, font=police(18), anchor="w", width=28,
                         highlightthickness=2, highlightbackground=BORD, padx=10, pady=6)
            c.pack(padx=20, pady=(0, 8))
            c.bind("<Button-1>", lambda e, n=nom: self._choisir_champ(n))
            self.champs[nom] = c
        self.txt_erreur_cnx = label(b, "", 11, fg=ALERTE); self.txt_erreur_cnx.pack()
        clav = tk.Frame(b, bg=CARTE); clav.pack(padx=20, pady=8)
        for ligne in ("1234567890", "azertyuiop", "qsdfghjklm", "wxcvbn⌫"):
            r = tk.Frame(clav, bg=CARTE); r.pack(pady=3)
            for ch in ligne:
                bouton(r, ch.upper(), lambda c=ch: self._taper(c), BOUTON, 16, 1, 7 if ch == "⌫" else 3).pack(side="left", padx=3)
        r = tk.Frame(b, bg=CARTE); r.pack(pady=(4, 16))
        bouton(r, "ANNULER", self._fermer_connexion, BOUTON, 14, 2, 12).pack(side="left", padx=8)
        bouton(r, "VALIDER", self._valider, BOUTON_VERT, 14, 2, 12).pack(side="left", padx=8)

    def _ouvrir_connexion(self):
        self.saisie = {"util": "", "mdp": ""}; self.champ = "util"
        self.txt_erreur_cnx.configure(text="")
        self._maj_champs()
        self.voile.place(x=0, y=0, relwidth=1, relheight=1)
        self.voile.lift()

    def _fermer_connexion(self):
        self.voile.place_forget()

    def _choisir_champ(self, nom):
        self.champ = nom
        self._maj_champs()

    def _taper(self, c):
        s = self.saisie[self.champ]
        self.saisie[self.champ] = s[:-1] if c == "⌫" else (s + c)[:32]
        self.txt_erreur_cnx.configure(text="")
        self._maj_champs()

    def _maj_champs(self):
        self.champs["util"].configure(text=self.saisie["util"])
        self.champs["mdp"].configure(text="•" * len(self.saisie["mdp"]))
        for nom, c in self.champs.items():
            c.configure(highlightbackground=VIGNE if nom == self.champ else BORD)

    def _valider(self):
        empreinte = hashlib.sha256(self.saisie["mdp"].encode("utf-8")).hexdigest()
        if self.saisie["util"] == ADMIN_UTILISATEUR and empreinte == ADMIN_EMPREINTE:
            self._fermer_connexion()
            self.aller("maintenance")
        else:
            self.txt_erreur_cnx.configure(text="Identifiant ou mot de passe incorrect")
            self.saisie["mdp"] = ""; self.champ = "mdp"
            self._maj_champs()

    # ================================================================================== NAVIGATION / CLAVIER
    def aller(self, mode):
        """Affiche UNE page ; le retour à l'accueil déconnecte la maintenance."""
        self.mode = mode
        {"accueil": self.page_accueil, "operateur": self.page_operateur, "maintenance": self.page_maintenance}[mode].tkraise()
        self._fermer_connexion()
        if mode == "accueil":
            self.btn_accueil.pack_forget()
        elif not self.btn_accueil.winfo_ismapped():
            self.btn_accueil.pack(side="left", padx=(0, 12), before=self.btn_accueil.master.winfo_children()[1])
        self.titre.configure(text={"accueil": "", "operateur": "OPÉRATEUR", "maintenance": "MAINTENANCE"}[mode],
                             bg={"accueil": FOND, "operateur": "#1F3A24", "maintenance": "#5A2A2A"}[mode])
        for w in (self.txt_session, self.txt_unite, self.txt_fps):  # infos techniques : MAINTENANCE seulement
            if mode == "maintenance":
                w.pack(side="left", padx=4, before=self.txt_connexion if w is not self.txt_fps else self.btn_quitter)
            else:
                w.pack_forget()
        self.quitter_arme = 0.0
        self.btn_quitter.configure(text="QUITTER")
        self._maj_boutons()

    def _touche(self, e):
        if self.voile.winfo_ismapped():                            # connexion ouverte : on tape dedans
            if e.keysym == "Return": self._valider()
            elif e.keysym == "Escape": self._fermer_connexion()
            elif e.keysym == "BackSpace": self._taper("⌫")
            elif e.keysym == "Tab": self._choisir_champ("mdp" if self.champ == "util" else "util")
            elif e.char and (e.char.isalnum()): self._taper(e.char.lower())
            return "break"
        if self.mode != "maintenance":                             # hors MAINTENANCE : aucune touche à Python
            return
        c = e.char.lower() if e.char else ""
        if c.isalpha() and len(c) == 1 or c in "+-":
            self.envoyer_code(c)

    def _quitter(self):
        """1er appui : « APPUYER ENCORE » ; 2e appui en 3 s : ARRÊT machine, q à Python, fermeture."""
        if time.time() - self.quitter_arme > 3:
            self.quitter_arme = time.time()
            self.btn_quitter.configure(text="APPUYER ENCORE")
            self.after(3100, lambda: self.btn_quitter.configure(text="QUITTER")
                       if time.time() - self.quitter_arme >= 3 else None)
            return
        self.btn_quitter.configure(text="ARRÊT…")
        self.client.envoyer_ligne("B ARRET")                       # la machine s'arrête d'abord
        self.client.envoyer_touche(ord("q"))                       # Python s'arrête (comme la touche q)
        self.after(1000, self._fermer)

    def _fermer(self):
        self.client.fermer()
        self.destroy()

    def _plein_ecran(self, ecran):
        """Plein écran sur l'écran choisi (--ecran N), sinon sur le 1er écran qui n'est pas le principal (xrandr)."""
        try:
            sortie = subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True, timeout=3).stdout
            ecrans = []                                            # (x, y, largeur, hauteur, principal)
            for l in sortie.splitlines()[1:]:
                morceaux = l.split()
                geo = next(m for m in morceaux if "x" in m and "+" in m)          # ex. 1920/344x1080/194+1920+0
                tw, reste = geo.split("x", 1); th, x, y = reste.split("+")
                ecrans.append((int(x), int(y), int(tw.split("/")[0]), int(th.split("/")[0]), "*" in morceaux[1]))
            for i, e in enumerate(ecrans):
                print(f"Écran {i} : {e[2]}×{e[3]} en ({e[0]},{e[1]}){' principal' if e[4] else ''}")
            if ecrans:
                e = ecrans[ecran] if ecran is not None and 0 <= ecran < len(ecrans) else \
                    next((e for e in ecrans if not e[4]), ecrans[0]) if len(ecrans) > 1 else ecrans[0]
                self.geometry(f"{e[2]}x{e[3]}+{e[0]}+{e[1]}")      # fenêtre déplacée sur cet écran
                self.update_idletasks()
        except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
            pass                                                   # pas de xrandr : écran courant
        self.attributes("-fullscreen", True)

    # ================================================================================== BOUCLE D'AFFICHAGE
    def _boucle(self):
        try:
            self._maj_connexion()
            t = self.client.prendre()                              # dernière trame (les vieilles sont sautées)
            if t is not None:
                self._afficher(*t)
        except Exception as ex:                                    # une erreur d'affichage ne ferme jamais l'IHM
            self.mt_message.configure(text=f"Erreur d'affichage : {type(ex).__name__} {ex}")
        self.after(PERIODE_MS, self._boucle)

    def _maj_connexion(self):
        ok = self.client.connecte
        if getattr(self, "_ok", None) == ok:
            return
        self._ok = ok
        self.txt_connexion.configure(text="● Python connecté" if ok else "● En attente de Python…",
                                     bg="#1F3A24" if ok else "#3A2222")
        if not ok:
            self.txt_fps.configure(text="")
            for v in (self.op_cam[1], self.op_cam[2], self.mt_cam1, self.mt_cam2):
                v.oublier()

    def _afficher(self, r, jpeg):
        m = objet(r, "mesures") or {}
        self.u = texte(r, "unite") or "mm"
        ok = vrai(r, "ok")
        if self.mode == "maintenance":                             # images : seulement celles de la page affichée
            self.mt_cam1.montrer(jpeg_vers_bgr(jpeg))
        if self.mode == "operateur":
            b64 = texte(r, "operateur_jpeg")
            if b64:
                self.op_cam[1].montrer(jpeg_vers_bgr(base64.b64decode(b64)))
        self.mt_message.configure(text="" if ok else (texte(r, "message") or ""))
        self._maj_operateur(r, m, ok)
        self._maj_comparaison(r)
        self._maj_reglages(r)
        self._maj_machine(r)
        # barre du haut (MAINTENANCE)
        self.txt_unite.configure(text=f"mm · {fmt(nombre(m, 'mm_par_px'), 5)} mm/px" if m.get("calibre") is True
                                 else "PIXELS (pas calibré)", bg="#26313C" if m.get("calibre") is True else "#5A3A16")
        s = objet(r, "session")
        if s:
            n = int(nombre(s, "n") or 0)
            self.txt_session.configure(text=f"Session {texte(s, 'nom') or ''} · {n} mesure{'s' if n > 1 else ''}")
        if self.mode == "maintenance":
            self._maj_face_predite(m)
            for L in self.cartes:
                for fn, v in L:
                    v.configure(text=fn(m))
            if time.time() - self.t_graphes > PERIODE_GRAPHES_S:   # graphiques : 3 fois / s au plus
                self.t_graphes = time.time()
                self._maj_profil(r)
                self._maj_face(r)
        self.n_images += 1
        dt = time.time() - self.t_fps
        if dt >= 1:
            self.txt_fps.configure(text=f"{self.n_images / dt:.1f} im/s")
            self.n_images, self.t_fps = 0, time.time()

    # ---------------------------------------------------------------- OPÉRATEUR : messages
    def _maj_operateur(self, r, m, ok):
        self.op_message.configure(text=(texte(r, "message") or "") if not ok else
                                  "" if self.u == "mm" else "Caméra pas calibrée : valeurs en PIXELS (calibrer en MAINTENANCE)")
        g = objet(r, "registre")
        if g is not None:
            c = objet(r, "categorie")
            num = int(nombre(c, "num") or 0) if c else 0
            etat = ("en attente d'une branche" if num == 0 else "✔ branche enregistrée — retirer la branche"
                    if vrai(g, "deja") else "enregistrement…" if vrai(g, "stable") else f"stabilisation {texte(g, 'stab') or ''}")
            self.op_registre.configure(text=f"Branches enregistrées : {int(nombre(g, 'n') or 0)}   ·   {etat}")

    # ---------------------------------------------------------------- FACES + CATÉGORIES (port de Comparaison.cs)
    def _maj_comparaison(self, r):
        d2 = objet(r, "cam2_direct")
        self._maj_cam2(r, d2)
        c = objet(r, "comparaison")
        if c is None:
            return                                                 # trame sans comparaison : on garde l'affichage
        etat = texte(c, "etat") or "attente_cam1"
        cam2_presente, cal1, cal2 = vrai(c, "cam2_presente"), vrai(c, "calibre1"), vrai(c, "calibre2")
        u1, u2 = ("mm" if cal1 else "px"), ("mm" if cal2 else "px")
        dernier = objet(c, "dernier") or {}
        # caméra 1 : branche en cours, sinon dernière branche, sinon en direct
        att = objet(c, "attente")
        if etat == "attente_cam2" and att and objet(att, "cam1"):
            f1, t1 = objet(att, "cam1"), f"FACE PRÉDITE · BRANCHE {int(nombre(att, 'n') or 0)}"
        elif etat == "fait" and objet(dernier, "cam1"):
            f1, t1 = objet(dernier, "cam1"), f"FACE PRÉDITE · BRANCHE {int(nombre(dernier, 'n') or 0)}"
        else:
            f1, t1 = objet(c, "direct"), "FACE PRÉDITE (CAMÉRA 1)"
        self.op_case[1]["titre"].configure(text=t1)
        self._case(self.op_case[1], f1, texte(dernier, "unite1") or u1)
        self._categorie(self.mt_cat1, objet(c, "direct"))
        # caméra 2 : dernière comparaison, sinon en direct
        if etat == "fait" and objet(dernier, "cam2"):
            self._case(self.op_case[2], objet(dernier, "cam2"), texte(dernier, "unite2") or u2)
        elif vrai(d2, "ok"):
            self._case(self.op_case[2], d2, texte(d2, "unite") or u2)
        else:
            self._case(self.op_case[2], None, u2)
        # ligne de comparaison
        n, ident = int(nombre(c, "n") or 0), int(nombre(c, "identiques") or 0)
        conc = f"   ·   concordance {ident} / {n} ({100 * ident / n:.0f} %)" if n > 0 else ""
        if etat == "attente_cam2":
            info = ("Caméra 2 absente : lancer avec l'option --cam2" if not cam2_presente
                    else texte(c, "message_cam2") or "En attente de la face coupée (caméra 2)…")
        elif etat == "fait" and dernier:
            idt = dernier.get("identique")
            if not isinstance(idt, bool):
                info = "Pas de comparaison des catégories"
            elif idt:
                info = "✔ MÊME CATÉGORIE caméra 1 / caméra 2"
            else:
                e = int(nombre(dernier, "ecart_classes") or 0)
                info = f"✖ CATÉGORIE DIFFÉRENTE ({e:+d} classe{'s' if abs(e) > 1 else ''})"
            eS, eG, eP = nombre(dernier, "ecart_S_pct"), nombre(dernier, "ecart_G"), nombre(dernier, "ecart_P")
            if eS is not None or eG is not None or eP is not None:
                info += f"   ·   écart cam 2 − cam 1 : S {signe(eS, 1)} % · D {signe(eG, 3)} mm · d {signe(eP, 3)} mm"
            if vrai(dernier, "limite"):
                info += "   ·   d près d'une limite : catégorie fragile"
        else:
            info = "En attente d'une branche"
        if not cal1 or (cam2_presente and not cal2):
            info = (("Caméra 1 pas calibrée. " if not cal1 else "")
                    + ("Caméra 2 pas calibrée (touche v, disque étalon vu de face). " if cam2_presente and not cal2 else "")
                    + "Catégories impossibles (valeurs en pixels).")
        self.cmp_info.configure(text=info + conc)

    def _maj_cam2(self, r, d):
        """CAMÉRA 2 EN DIRECT : image (« cam2_jpeg ») + face réelle (« cam2_direct ») en MAINTENANCE."""
        if d is not None:
            att = "En attente de la caméra 2…" if vrai(d, "presente") else "Caméra 2 absente : lancer avec l'option --cam2"
            self.op_cam[2].message(att); self.mt_cam2.message(att)
            u = texte(d, "unite") or "mm"
            if vrai(d, "ok"):
                self.mt2_S.configure(text=f"S {avec_u(nombre(d, 'S'), 2, 'px²' if u == 'px' else 'mm²')}")
                self.mt2_D.configure(text=f"D {avec_u(nombre(d, 'G'), 3, u)}")
                self.mt2_d.configure(text=f"d {avec_u(nombre(d, 'P'), 3, u)}")
                self.mt2_msg.configure(text="")
            else:
                for w, t in ((self.mt2_S, "S —"), (self.mt2_D, "D —"), (self.mt2_d, "d —")):
                    w.configure(text=t)
                self.mt2_msg.configure(text=texte(d, "msg") or "analyse caméra 2 arrêtée (après la coupe seulement)")
            self._categorie(self.mt_cat2, d)
        b64 = texte(r, "cam2_jpeg")
        if b64 and self.mode in ("operateur", "maintenance"):
            img = jpeg_vers_bgr(base64.b64decode(b64))
            (self.op_cam[2] if self.mode == "operateur" else self.mt_cam2).montrer(img)

    def _case(self, case, face, u):
        """Remplit « diamètre d / diamètre D / surface S » + la catégorie avec une face {S, G, P, cat}."""
        case["d"].configure(text=f"diamètre d : {avec_u(nombre(face, 'P'), 3, u) if face else '—'}")
        case["D"].configure(text=f"diamètre D : {avec_u(nombre(face, 'G'), 3, u) if face else '—'}")
        case["S"].configure(text=f"surface S : {avec_u(nombre(face, 'S'), 2, 'px²' if u == 'px' else 'mm²') if face else '—'}")
        self._categorie(case, face)

    @staticmethod
    def _categorie(case, face):
        """Case CATÉGORIE : gros code (A, B, C…), nom de la tranche, couleur ; « — » s'il n'y en a pas."""
        cat = objet(face, "cat") if face else None
        num = min(max(int(nombre(cat, "num") or 0), 0), len(COULEURS_DIAM) - 1) if cat else 0
        coul = COULEURS_DIAM[num]
        for w in [case["cat"]] + list(case["cat"].winfo_children()):
            w.configure(bg=coul)
        case["code"].configure(text=(texte(cat, "code") or "—") if cat else "—")
        case["nom"].configure(text=((texte(cat, "nom") or "") + ("\nprès d'une limite" if vrai(cat, "limite") else ""))
                              if cat else "")

    # ---------------------------------------------------------------- MAINTENANCE : face prédite, réglages, cartes
    def _maj_face_predite(self, m):
        u2 = "mm²" if self.u == "mm" else "px²"
        self.mt_titre_face.configure(text=f"FACE PRÉDITE · COUPE {fmt(nombre(m, 'angle_coupe_deg'), 0)}°")
        self.mt_S.configure(text=f"S {fmt(nombre(m, 'face_surface'), 2)} {u2}")
        self.mt_D.configure(text=f"D {avec_u(nombre(m, 'face_grand_D'), 3, self.u)}")
        self.mt_d.configure(text=f"d {avec_u(nombre(m, 'face_petit_D'), 3, self.u)}")
        e = nombre(m, "face_ecart_surface_vs_ellipse_pct")
        self.mt_ecart.configure(text="" if e is None else
                                f"ellipse « cylindre » : {fmt(nombre(m, 'ellipse_surface'), 2)} {u2} · écart {signe(e, 2)} %")

    def _maj_reglages(self, r):
        g = objet(r, "reglage")
        if g is None:
            return
        N = lambda nom, dec: fmt(nombre(g, nom), dec)
        self.reglage1.configure(text=f"coupe {N('coupe', 0)}° · sens {N('sens', 0)} · périgée {N('angle', 0)}° · "
                                     f"{'LISSÉ' if vrai(g, 'lisse') else 'BRUT'} · expo {N('expo1_ms', 2)} ms")
        self.reglage2.configure(text=f"bord {'LISSÉ' if vrai(g, 'lisse2') else 'BRUT'} · expo {N('expo2_ms', 2)} ms")

    def _def_cartes(self):
        """Cartes de mesures (colonne du milieu) : (titre, [(étiquette, fonction(mesures) → texte)])."""
        U = lambda: self.u
        A = lambda m, n, d: avec_u(nombre(m, n), d, U())
        u2 = lambda m: "px²" if texte(m, "cam2_unite") == "px" else "mm²"
        return [
            ("CAMÉRA 2 · FACE COUPÉE RÉELLE", [
                ("surface", lambda m: avec_u(nombre(m, "cam2_surface"), 2, u2(m))),
                ("grand diamètre", lambda m: avec_u(nombre(m, "cam2_grand_D"), 3, texte(m, "cam2_unite") or "mm")),
                ("petit diamètre", lambda m: avec_u(nombre(m, "cam2_petit_D"), 3, texte(m, "cam2_unite") or "mm")),
                ("surface oblong", lambda m: avec_u(nombre(m, "cam2_surface_oblong"), 2, u2(m))),
                ("catégorie caméra 2", lambda m: texte(m, "cam2_categorie") or "—"),
                ("catégorie caméra 1 (prédite)", lambda m: texte(m, "cam1_categorie") or "—")]),
            ("COMPARAISON CAM 1 / CAM 2", [
                ("branche", lambda m: fmt(nombre(m, "cmp_branche"), 0)),
                ("verdict", lambda m: texte(m, "cmp_verdict") or "—"),
                ("écart de surface", lambda m: f"{signe(nombre(m, 'cmp_ecart_surface_pct'), 2)} %"),
                ("écart grand diamètre", lambda m: f"{signe(nombre(m, 'cmp_ecart_grand_D'), 3)} mm"),
                ("écart petit diamètre", lambda m: f"{signe(nombre(m, 'cmp_ecart_petit_D'), 3)} mm")]),
            ("ZONE DE COUPE · 0,01 MM", [
                ("points / longueur", lambda m: f"{fmt(nombre(m, 'zone_nb_points'), 0)} pts · {A(m, 'zone_longueur', 3)}"),
                ("diamètre minimum", lambda m: A(m, "zone_D_min", 4)),
                ("diamètre moyen", lambda m: A(m, "zone_D_moyen", 4)),
                ("diamètre maximum", lambda m: A(m, "zone_D_max", 4)),
                ("variation (max − min)", lambda m: A(m, "zone_variation", 4)),
                ("écart-type", lambda m: A(m, "zone_ecart_type", 4)),
                ("pente du diamètre", lambda m: f"{signe(nombre(m, 'zone_pente'), 4)} {U()}/{U()}"),
                ("points vraiment mesurés", lambda m: f"{fmt(nombre(m, 'zone_pct_points_mesures'), 0)} %")]),
            ("PÉRIGÉE & COUPE", [
                ("d5 (diamètre à la périgée)", lambda m: A(m, "d5_perigee", 3)),
                ("angle périgée (j / k)", lambda m: f"{fmt(nombre(m, 'angle_perigee_deg'), 0)}°"),
                ("angle de coupe (u / i)", lambda m: f"{fmt(nombre(m, 'angle_coupe_deg'), 0)}° · sens {fmt(nombre(m, 'sens_coupe'), 0)}"),
                ("périgée → centre oblong", lambda m: A(m, "perigee_vers_centre_oblong", 3)),
                ("périgée dans le nœud ?", lambda m: {True: "OUI (augmenter l'angle, k)", False: "non"}.get(m.get("perigee_dans_noeud"), "—")),
                ("ellipse grand × petit D", lambda m: f"{fmt(nombre(m, 'ellipse_grand_D'), 3)} × {fmt(nombre(m, 'ellipse_petit_D'), 3)}")]),
            ("OBLONG", [
                ("d1 (grand diamètre)", lambda m: A(m, "d1_grand_diametre", 3)),
                ("d2 (petit diamètre)", lambda m: A(m, "d2_petit_diametre", 3)),
                ("surface", lambda m: f"{fmt(nombre(m, 'oblong_surface'), 2)} {'mm²' if U() == 'mm' else 'px²'}"),
                ("d3 (bout d'entrée)", lambda m: A(m, "d3_exterieur_entree", 3)),
                ("d4 (autre bout)", lambda m: A(m, "d4_exterieur_autre_bout", 3))]),
            ("NŒUD", [
                ("renflement", lambda m: f"{fmt(nombre(m, 'renflement_pct'), 1)} %"),
                ("diamètre de la tige", lambda m: A(m, "diametre_tige", 3)),
                ("diamètre au pic", lambda m: A(m, "diametre_pic_noeud", 3)),
                ("longueur du nœud", lambda m: A(m, "longueur_noeud", 3)),
                ("trouvé par", lambda m: texte(m, "noeud_place_par") or "—")]),
            ("QUALITÉ", [
                ("bords valides", lambda m: f"{fmt(nombre(m, 'bords_valides_pct'), 0)} %"),
                ("bruit des bords", lambda m: f"{fmt(nombre(m, 'bruit_bord_px'), 3)} px"),
                ("anti-vibration", lambda m: texte(m, "anti_vibration") or "—"),
                ("appendices ignorés", lambda m: fmt(nombre(m, "appendices_ignores"), 0)),
                ("temps de calcul", lambda m: f"{fmt(nombre(m, 'temps_calcul_ms'), 0)} ms"),
                ("segmentation", lambda m: texte(m, "methode") or "—")]),
        ]

    # ---------------------------------------------------------------- graphiques
    def _maj_profil(self, r):
        pr = objet(r, "profil")
        if pr is None:
            self.profil = (np.zeros(0), np.zeros(0)); self.graphe_profil.dessiner([], "", ""); return
        x, y, etat = tableau(pr, "pos"), tableau(pr, "D"), tableau(pr, "etat")
        self.profil = (x, y)
        s = []
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() >= 3:                                          # tendance (moindres carrés), pointillés gris
            b, a = np.polyfit(x[ok], y[ok], 1)
            s.append({"type": "ligne", "x": np.array([x[ok][0], x[ok][-1]]), "y": a + b * np.array([x[ok][0], x[ok][-1]]),
                      "couleur": DOUX, "tirets": True, "epaisseur": 1, "legende": "tendance"})
        s.append({"type": "ligne", "x": x, "y": y, "couleur": VIGNE, "legende": "diamètre (0,01 mm)"})
        if len(etat) == len(x) and (etat != 0).any():               # points non mesurés (pont / interpolés)
            k = etat != 0
            s.append({"type": "points", "x": x[k], "y": y[k], "couleur": "#FFA94D", "legende": "pont / interpolé"})
        pg = nombre(pr, "pos_perigee")
        if pg is not None:
            s.append({"type": "vline", "x": np.array([pg]), "y": np.zeros(0), "couleur": "#F2C94C", "legende": "périgée"})
        self.graphe_profil.dessiner(s, f"position ({self.u})", f"diamètre ({self.u})")

    def _maj_face(self, r):
        fa = objet(r, "face")
        if fa is None:
            self.face = (np.zeros(0), np.zeros(0)); self.graphe_face.dessiner([], "", ""); return
        lam, larg, ell = tableau(fa, "lam"), tableau(fa, "larg"), tableau(fa, "ellipse")
        self.face = (lam, larg)
        s = [{"type": "polygone", "x": np.concatenate([lam, lam[::-1]]), "y": np.concatenate([larg / 2, -larg[::-1] / 2]),
              "couleur": "#8D5B3A", "remplissage": "#C8A27A", "legende": "face réelle"}]
        if len(ell) == len(lam):
            e = np.where(ell > 0, ell / 2, np.nan)                 # ellipse « cylindre », seulement là où elle existe
            s.append({"type": "ligne", "x": lam, "y": e, "couleur": CYAN, "tirets": True, "epaisseur": 1,
                      "legende": "ellipse « cylindre »"})
            s.append({"type": "ligne", "x": lam, "y": -e, "couleur": CYAN, "tirets": True, "epaisseur": 1})
        self.graphe_face.dessiner(s, f"position le long de la coupe ({self.u})", "", egale=True)

    def _survol_profil(self, x):
        xs, ys = self.profil
        if len(xs):
            k = int(np.nanargmin(np.abs(xs - x)))
            self.survol_profil.configure(text=f"x = {fmt(xs[k], 2)} {self.u} → D = {fmt(ys[k], 4)} {self.u}")

    def _survol_face(self, x):
        xs, ys = self.face
        if len(xs):
            k = int(np.nanargmin(np.abs(xs - x)))
            self.survol_face.configure(text=f"x = {fmt(xs[k], 2)} {self.u} → largeur = {fmt(ys[k], 3)} {self.u}")

    # ---------------------------------------------------------------- BARRE MACHINE (port de Machine.cs)
    def _maj_machine(self, r):
        m = objet(r, "machine")
        if m is None:
            self.txt_etat.configure(text="MACHINE : non utilisée (lancer avec lancer_vitis.sh / main.py)")
            self.txt_erreur.configure(text="")
            self.actifs = set(); self._maj_boutons(); return
        self.actifs = {x for x in (m.get("boutons_actifs") or []) if isinstance(x, str)}
        self._maj_boutons(vrai(m, "pas_a_pas"))
        if not vrai(m, "connecte"):
            etat, fond = "MACHINE : RPi NON CONNECTÉE (câble, adresse 192.168.10.2, service vitis-rpi ?)", "#3A2222"
        else:
            mode = texte(m, "mode") or "?"
            pu = m.get("puissance")
            puis = "AU : puissance OK" if pu is True else "AU : PUISSANCE COUPÉE" if pu is False else "AU non surveillé"
            orig = "" if m.get("origine_faite") is True else " · ORIGINE À FAIRE"
            etat = (f"{mode} · {texte(m, 'texte') or ''}\n"
                    f"position {fmt(nombre(m, 'position_mm'), 2)} mm · angle {fmt(nombre(m, 'angle_deg'), 2)}° · "
                    f"mandrin {texte(m, 'mandrin') or '?'} · lame {texte(m, 'lame') or '?'} · {puis}{orig} · "
                    f"{int(nombre(m, 'n_branches') or 0)} branche(s)")
            det = objet(m, "detection")
            if self.mode == "maintenance" and det:
                etat += (f"\nDétection : coupe à {fmt(nombre(det, 'position_coupe_mm'), 2)} mm · catégorie "
                         f"{texte(det, 'categorie') or '?'} · grand D {fmt(nombre(det, 'grand_D'), 3)} · petit D "
                         f"{fmt(nombre(det, 'petit_D'), 3)} mm · surface {fmt(nombre(det, 'surface'), 2)} mm²")
            fond = {"PRET": "#1F3A24", "OCCUPE": "#1E3550", "DEFAUT": "#5A2A2A"}.get(mode, "#26313C")
        err = []
        if isinstance(m.get("defauts"), list) and m["defauts"]:
            err.append("DÉFAUT " + ", ".join(map(str, m["defauts"])) + " → corriger puis ACQUITTER")
        e = objet(m, "erreur")
        if e:
            err.append(f"{texte(e, 'code') or ''} : {texte(e, 'texte') or ''}")
        self.txt_etat.configure(text=etat, bg=fond, wraplength=max(400, self.winfo_width() - 60))
        self.txt_erreur.configure(text="   ·   ".join(err), bg=fond)
        self.pastille.configure(bg=fond)

    def _maj_boutons(self, pas_a_pas=False):
        """Visible / grisé / ATTENDU pour chaque bouton, selon la page et les boutons actifs."""
        page_cycle = self.mode in ("operateur", "maintenance")
        maint = self.mode == "maintenance"
        for cible, lig, b in self.btn_cycle:
            nom = cible(self.actifs)
            # dessin : en MAINTENANCE une seule rangée (en rouge) ; ORIGINE / VALIDER seulement quand attendus
            visible = page_cycle and (not maint or lig == 0 or nom is not None)
            if visible and not b.winfo_ismapped():
                b.grid()
            elif not visible and b.winfo_ismapped():
                b.grid_remove()
            colorer(b, nom is not None, nom in self.ATTENDUS, rouge=maint)
        self.btn_pas.configure(text="PAS À PAS : OUI" if pas_a_pas else "PAS À PAS : NON")
        for nom, b in self.btn_moment:                             # boutons du moment
            voir = page_cycle and nom in self.actifs
            if voir and not b.winfo_ismapped():
                b.pack(side="left", padx=4)
            elif not voir and b.winfo_ismapped():
                b.pack_forget()
        for nom, b in self.btn_manuels:                            # MAINTENANCE : grisés si pas possibles
            colorer(b, nom in self.actifs)


# =====================================================================================================
def main():
    p = argparse.ArgumentParser(description="IHM tactile Vitis Optima (Python / Tkinter)")
    p.add_argument("--hote", default="127.0.0.1", help="adresse du programme vision (127.0.0.1 = ce PC)")
    p.add_argument("--port", type=int, default=5055, help="port TCP (IHM_PORT du programme vision)")
    p.add_argument("--plein-ecran", action="store_true", help="plein écran (écran tactile)")
    p.add_argument("--ecran", type=int, default=None, help="numéro de l'écran (0, 1…) ; défaut : le non principal")
    IHM(p.parse_args()).mainloop()


if __name__ == "__main__":
    main()
