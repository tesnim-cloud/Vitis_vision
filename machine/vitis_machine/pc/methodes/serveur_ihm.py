# -*- coding: utf-8 -*-
"""
serveur_ihm.py — PONT entre la vision Python et l'interface graphique C# (VitisIHM, Avalonia).




Principe :
    • Python reste le « cerveau » : caméra, segmentation, nœud, oblong, périgée, coupe, zone 0,01 mm…
    • l'interface C# est le « visage » : elle affiche l'image, les mesures et les graphiques ;
    • les deux programmes parlent par une connexion TCP LOCALE (127.0.0.1, port IHM_PORT = 5055) :
          Python → C# : une TRAME par image analysée = mesures (texte JSON) + image dessinée (JPEG) ;
          C# → Python : les TOUCHES appuyées dans la fenêtre C# (s, u, i, o, j, k, g, f, a, +, -, q).

          



Format d'une trame Python → C# (tous les entiers en « big-endian » = octet de poids fort en premier) :
    4 octets   « VITS »                    marque de début (pour se resynchroniser si besoin)
    4 octets   longueur du JSON (n1)
    4 octets   longueur du JPEG (n2)
    n1 octets  JSON (UTF-8)                mesures + profil 0,01 mm + face coupée + état
    n2 octets  JPEG                        image caméra avec les dessins (0 si pas d'image)

    

Format C# → Python : une ligne de texte par touche :  « K 115\n »  (115 = code de la touche « s »).
                     et, pour la MACHINE, une ligne par bouton :  « B DEPART\n », « B JOG_TRANSLATION 1.5\n ».

MACHINE (nouveau, 14/12/2026) — seulement si le programme est lancé par main.py :
    • main.py met ici MACHINE = l'objet qui pilote la RPi (protocole v1, rpi_v1.py) et le cycle ;
    • les touches machine (d, x, h, m, n, z, e, w, b, t, y, l) et les lignes « B … » vont à la MACHINE,
      PAS à la boucle de la vision : la vision ne voit que ses touches habituelles ;
    • chaque trame envoyée au C# contient en plus « machine » (état RPi, étape du cycle, boutons actifs,
      dernière erreur) et des lignes d'état « MACHINE : … » (affichées sans rien changer au C#) ;
    • la MACHINE reçoit aussi chaque trame de la vision : c'est comme ça que le cycle sait que la mesure
      caméra 1 est stable, où est la ligne de coupe, et quand la caméra 2 a fini.
    Lancé directement par profil_coupe_0p01mm.py (sans main.py) : MACHINE = None, tout marche comme avant.



Rien ne ralentit la vision :
    • un fil (« thread ») attend que le C# se connecte ; s'il se déconnecte, on attend le suivant ;
    • un 2e fil envoie les trames. Si le C# est plus lent que la caméra, on n'envoie que la DERNIÈRE image
      (les anciennes sont jetées) : l'affichage est toujours à jour, sans retard qui s'accumule.
"""
import json
import math
import socket
import struct
import threading
import queue

import numpy as np
import cv2

MARQUE = b"VITS"                    # 4 octets de début de trame
QUALITE_JPEG = 85                   # qualité de l'image envoyée (85 = très bon, ≈ 200 ko pour 1920 × 1200)
LARGEUR_MAX = 1920                  # image réduite si elle est plus large (moins d'octets à envoyer)

MACHINE = None                      # objet Machine de main.py (None = vision seule, comme avant)
# ANALYSE de la caméra 1 (détection nœud / périgée / coupe + enregistrement auto) : True = comme avant.
# main.py (avec la RPi) la met à False au lancement et à True seulement après « VALIDER ANGLE » (Tesnim 16/12).
IMAGE_CAM1 = (0.0, None)            # (heure, image BRUTE caméra 1) : posée par la vision à chaque image, lue par
                                    # main.py pendant l'étape ANGLE (balayage du bourgeon, Tesnim 21/12)
ANALYSE = {"active": True, "enregistrer": True,   # enregistrer : image / ligne CSV auto (après VALIDER)
           "cam2": True,                          # cam2 : analyse de la face coupée (main.py : seulement après la coupe)
           "branche": None,                       # n° de la branche en cours (voir dessous)
           "figer": False,
           "fin": None}                           # « N_heure » : FIN de la branche N (mandrin desserré) → la vision écrit
                                                  # le CSV + les 2 images, puis efface tout (Tesnim 23/12)                        # True : analyse caméra 1 arrêtée APRÈS la détection, l'écran garde
                                                  # l'image et les mesures de la détection (Tesnim 23/12)                       # n° de la branche en cours (main.py, à chaque DÉPART) : un n° neuf =
                                                  # la vision enregistre une NOUVELLE branche (Tesnim 23/12)

# Touches MACHINE (clavier du C# en mode ADMIN, ou futurs boutons tactiles avec Tag="d", "x"…).
# Lettres libres : la vision utilise déjà q u i o j k g f p c v r a s + = -.
TOUCHES_MACHINE = {
    ord("d"): ("DEPART", None),             # départ cycle (une branche)
    ord("x"): ("ARRET", None),              # ARRÊT : ordre 8, toujours accepté
    ord("h"): ("ORIGINE", None),            # prise d'origine (home) puis position de chargement
    ord("m"): ("SERRER", None),             # mandrin serré
    ord("n"): ("DESSERRER", None),          # mandrin desserré
    ord("z"): ("ZERO_ROTATION", None),      # angle = 0
    ord("e"): ("ACQUITTER", None),          # effacer le défaut (ordre 9)
    ord("w"): ("JOG_TRANSLATION", +1.0),    # avancer de 1 mm
    ord("b"): ("JOG_TRANSLATION", -1.0),    # reculer de 1 mm
    ord("t"): ("JOG_ROTATION", +10.0),      # tourner de +10°
    ord("y"): ("JOG_ROTATION", -10.0),      # tourner de −10°
    ord("l"): ("PAS_A_PAS", None),          # pas à pas OUI / NON (SUIVANT : bouton de l'IHM)
}


def json_propre(v):
    """Convertit les valeurs numpy / NaN en valeurs que JSON comprend (NaN → null)."""
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, (list, tuple, np.ndarray)):
        return [json_propre(x) for x in v]
    if isinstance(v, dict):
        return {str(k): json_propre(x) for k, x in v.items()}
    return str(v)


def tableau(v, dec=5):
    """Tableau numpy → liste de nombres arrondis (NaN → null) : JSON plus petit."""
    a = np.asarray(v, float)
    return [None if not math.isfinite(x) else round(float(x), dec) for x in a]


class ServeurIHM:
    """Serveur TCP : accepte UNE interface C# à la fois, lui envoie les trames, reçoit ses touches."""

    def __init__(self, port=5055, hote="127.0.0.1"):
        self.port, self.hote = port, hote
        self.client = None                                            # connexion avec le C# (None = pas connecté)
        self.verrou = threading.Lock()
        self.derniere = None                                          # dernière trame prête à partir
        self.nouvelle = threading.Event()                             # « une nouvelle trame attend »
        self.touches = queue.Queue()                                  # touches reçues du C#
        self.actif = True
        self.n_envoyees = 0
        self.ecoute = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.ecoute.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # port réutilisable tout de suite
        self.ecoute.bind((hote, port))
        self.ecoute.listen(1)
        self.ecoute.settimeout(0.5)                                   # pour pouvoir s'arrêter proprement
        threading.Thread(target=self._accepter, daemon=True).start()
        threading.Thread(target=self._envoyer, daemon=True).start()
        print(f"Interface C# : en attente sur {hote}:{port} (lance VitisIHM)")

    @property
    def connecte(self):
        """True si quelqu'un a besoin des trames : l'IHM C#, ou la MACHINE (le cycle lit les mesures)."""
        return self.client is not None or MACHINE is not None

    # ------------------------------------------------------------------ fils d'arrière-plan
    def _accepter(self):
        """Attend qu'une interface C# se connecte (une seule à la fois)."""
        while self.actif:
            try:
                c, adr = self.ecoute.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # pas d'attente pour regrouper les paquets
            with self.verrou:
                if self.client is not None:                           # une seule interface : l'ancienne est fermée
                    try:
                        self.client.close()
                    except OSError:
                        pass
                self.client = c
            print(f"Interface C# CONNECTÉE ({adr[0]}:{adr[1]})")
            threading.Thread(target=self._lire, args=(c,), daemon=True).start()

    def _lire(self, c):
        """Lit les touches envoyées par le C# (« K 115 »)."""
        tampon = b""
        try:
            while self.actif:
                bloc = c.recv(1024)
                if not bloc:
                    break                                             # le C# a fermé la connexion
                tampon += bloc
                while b"\n" in tampon:
                    ligne, tampon = tampon.split(b"\n", 1)
                    morceaux = ligne.decode("utf-8", "ignore").split()
                    if len(morceaux) == 2 and morceaux[0] == "K" and morceaux[1].isdigit():
                        code = int(morceaux[1])
                        if MACHINE is not None and code in TOUCHES_MACHINE:     # touche machine → MACHINE
                            nom, valeur = TOUCHES_MACHINE[code]
                            MACHINE.bouton(nom, valeur)
                        else:
                            self.touches.put(code)                            # touche vision → boucle vision
                    elif len(morceaux) >= 2 and morceaux[0] == "B" and MACHINE is not None:   # « B NOM [valeur] »
                        try:
                            valeur = float(morceaux[2].replace(",", ".")) if len(morceaux) > 2 else None
                        except ValueError:
                            valeur = None
                        MACHINE.bouton(morceaux[1].upper(), valeur)
        except OSError:
            pass
        self._perdu(c)

    def _perdu(self, c):
        with self.verrou:
            if self.client is c:
                self.client = None
                print("Interface C# déconnectée (en attente d'une nouvelle connexion)")
        try:
            c.close()
        except OSError:
            pass

    def _envoyer(self):
        """Envoie la DERNIÈRE trame dès qu'elle est prête (les plus anciennes sont sautées)."""
        while self.actif:
            if not self.nouvelle.wait(0.5):
                continue
            self.nouvelle.clear()
            with self.verrou:
                trame, c = self.derniere, self.client
            if trame is None or c is None:
                continue
            try:
                c.sendall(trame)
                self.n_envoyees += 1
            except OSError:
                self._perdu(c)

    # ------------------------------------------------------------------ appelé par la boucle principale
    def touche(self):
        """Prochaine touche reçue du C#, ou 255 s'il n'y en a pas (comme cv2.waitKey)."""
        try:
            return self.touches.get_nowait()
        except queue.Empty:
            return 255

    def publier(self, donnees, image_bgr=None):
        """Prépare une trame (JSON + JPEG). La MACHINE la lit d'abord ; sans IHM connectée, pas d'envoi."""
        if MACHINE is not None:
            try:
                MACHINE.vue_vision(donnees, image_bgr)                    # le cycle lit les mesures de la vision
                donnees["machine"] = MACHINE.etat_ihm()                   # bloc « machine » pour le C#
                donnees["etat"] = list(donnees.get("etat") or []) + MACHINE.lignes_etat()   # lignes affichées
            except Exception as e:                                        # un souci machine ne coupe pas la vision
                print("[machine] trame :", type(e).__name__, e)
        if self.client is None:
            return
        js = json.dumps(json_propre(donnees), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        jp = b""
        if image_bgr is not None:
            im = image_bgr
            if im.shape[1] > LARGEUR_MAX:
                f = LARGEUR_MAX / im.shape[1]
                im = cv2.resize(im, (LARGEUR_MAX, int(im.shape[0] * f)), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, QUALITE_JPEG])
            jp = buf.tobytes() if ok else b""
        trame = MARQUE + struct.pack(">II", len(js), len(jp)) + js + jp
        with self.verrou:
            self.derniere = trame
        self.nouvelle.set()

    def fermer(self):
        self.actif = False
        with self.verrou:
            c, self.client = self.client, None
        for s in (c, self.ecoute):
            try:
                if s is not None:
                    s.close()
            except OSError:
                pass


def jpeg_base64(image_bgr, qualite=QUALITE_JPEG):
    """Image → JPEG → texte base64 (pour la glisser dans le JSON : page OPÉRATEUR de l'IHM)."""
    import base64
    ok, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, qualite])
    return base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""


def lancer_ihm(dossier_csharp, port=5055, plein_ecran=True, ecran=None):
    """
    Lance l'interface C# (VitisIHM) TOUTE SEULE, en même temps que la caméra : plus besoin d'un 2e terminal.
        dossier_csharp : dossier du projet C# (celui qui contient VitisIHM.csproj)
        plein_ecran    : True = l'IHM s'ouvre en plein écran (écran tactile de la machine)
        ecran          : numéro de l'écran (0, 1…) ; None = choix automatique (l'écran secondaire s'il y en a 2)
    Renvoie le processus (pour le fermer à la fin), ou None si le lancement est impossible.
    """
    import os, shutil, subprocess                                     # import local : rien à installer en plus
    dossier = os.path.abspath(dossier_csharp)
    options = ["--port", str(port)]                                   # même port que le serveur Python
    if plein_ecran:
        options.append("--plein-ecran")                               # IHM en plein écran
    if ecran is not None:
        options += ["--ecran", str(ecran)]                            # écran imposé
    exe = os.path.join(dossier, "bin", "Release", "net10.0", "VitisIHM")   # programme déjà compilé (rapide : ≈ 1 s)
    if os.name == "nt":
        exe += ".exe"                                                 # Windows : VitisIHM.exe
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")   # dotnet installé par apt ou dans ~/.dotnet
    # RECOMPILATION AUTOMATIQUE (Tesnim 21/12) : si un fichier de l'IHM (.cs, .axaml, .csproj) est plus récent que le
    # programme compilé (après un git pull), on recompile AVANT de lancer : sinon c'est l'ANCIENNE IHM qui s'ouvre.
    sources = [os.path.join(dossier, f) for f in os.listdir(dossier) if f.endswith((".cs", ".axaml", ".csproj"))]
    t_exe = os.path.getmtime(exe) if os.path.isfile(exe) else 0.0
    if os.path.isfile(dotnet) and sources and max(os.path.getmtime(f) for f in sources) > t_exe:
        print("IHM modifiée depuis la dernière compilation → dotnet build -c Release (≈ 30 s)…")
        r = subprocess.run([dotnet, "build", "-c", "Release", dossier])
        if r.returncode != 0:
            print("!! COMPILATION DE L'IHM RATÉE (erreurs ci-dessus) : c'est l'ancienne IHM qui va s'ouvrir")
    if os.path.isfile(exe) and (os.name == "nt" or os.access(exe, os.X_OK)):
        cmd = [exe] + options                                         # cas normal : on lance le programme compilé
    elif os.path.isfile(dotnet):
        print("IHM pas encore compilée → « dotnet run » (lent la 1re fois). Conseil : dotnet build -c Release")
        cmd = [dotnet, "run", "-c", "Release", "--project", dossier, "--"] + options
    else:
        print("!! dotnet introuvable : l'IHM C# n'est pas lancée (voir LISEZMOI.txt)")
        return None
    try:
        p = subprocess.Popen(cmd, cwd=dossier)                        # lancé à côté de Python, sans le bloquer
        print("Interface C# lancée :", " ".join(cmd))
        return p
    except OSError as e:
        print("!! Lancement de l'IHM impossible :", e)
        return None


def arreter_ihm(p):
    """Ferme l'interface C# lancée par lancer_ihm() (à la fin du programme Python)."""
    if p is None or p.poll() is not None:                             # pas lancée, ou déjà fermée par l'opérateur
        return
    p.terminate()                                                     # demande polie de fermeture
    try:
        p.wait(timeout=3)
    except Exception:
        p.kill()                                                      # si elle ne répond pas : fermeture forcée


def trame_vision(res, calib, mesures, etat, session, reglage, t_image):
    """
    Construit le dictionnaire envoyé au C# pour UNE image :
        mesures  : toutes les mesures (mêmes noms de colonnes que le fichier Excel) ;
        profil   : diamètre tous les 0,01 mm dans la zone de coupe (positions, diamètres, état) ;
        face     : largeur de la face coupée réelle et de l'ellipse le long de la ligne de coupe ;
        branche  : diamètre le long de TOUTE la branche + nœud, centre de l'oblong, périgée, coupe (MAINTENANCE cam 1) ;
        etat     : lignes d'état (anti-vibration, moyenne, calibration…), session, réglages.
    """
    res = res or {}
    u = "mm" if calib.ok else "px"
    d = {"type": "vision", "t": t_image, "unite": u, "ok": bool(res.get("ok")), "message": res.get("msg") or "",
         "mesures": {k: v for k, v in mesures}, "etat": list(etat),
         "session": {"nom": session.debut, "n": session.n}, "reglage": dict(reglage)}
    Z, Fr = res.get("Z"), res.get("Fr")
    if Z is not None:
        m = Z["dans"]
        l_pg0 = Z["l_pg"][m][0] - Z["l"][m][0]                     # position de la périgée dans la zone = −l_pg au début
        pos_pg = calib.vl(-l_pg0)
        d["profil"] = {"pos": tableau(calib.vl(Z["l"][m]), 4), "D": tableau(calib.vd(Z["D"][m]), 5),
                       "etat": [int(e) for e in Z["etat"][m]], "pos_perigee": pos_pg,
                       "pas": Z["pas_mm"]}
    B, N, O = res.get("B"), res.get("N"), res.get("O")
    if B is not None and len(B["s"]) > 2:                            # DIAMÈTRE LE LONG DE TOUTE LA BRANCHE (Tesnim 22/12)
        s0 = float(B["s"][0])                                          # 0 = bout gauche de la branche dans l'image
        pas = max(1, len(B["s"]) // 400)                               # 400 points au plus : assez pour tracer
        pos = lambda s_: None if s_ is None else round(float(calib.vl(float(s_) - s0)), 4)   # s (px) → position (mm)
        O = O or {}
        Pg, Cp = O.get("perigee"), O.get("coupe")
        d["branche"] = {"s": tableau(calib.vl(B["s"][::pas] - s0), 4),            # position le long de la branche
                        "D": tableau(calib.vd(B["D_lisse"][::pas]), 5),           # diamètre (lissé)
                        "noeud_g": pos(N["s_g"]) if N and N.get("ok") else None,  # limites du nœud = de l'oblong
                        "noeud_d": pos(N["s_d"]) if N and N.get("ok") else None,
                        "pic": pos(N["s_pic"]) if N else None,                   # sommet du renflement
                        "centre": pos(O["centre"][0]) if O.get("centre") is not None else None,   # centre de l'oblong
                        "perigee": pos(Pg["s_p"]) if Pg else None,               # périgée
                        "coupe": pos(Cp["M"][0]) if Cp else None,                # milieu de la coupe simulée
                        "D_tige": round(float(calib.vd(N["base"])), 5) if N and N.get("base") is not None else None}
    if Fr is not None:
        d["face"] = {"lam": tableau(Fr["lam_mm"][::2], 4), "larg": tableau(Fr["larg_mm"][::2], 5),   # 1 point sur 2 :
                     "ellipse": tableau(Fr["larg_ell_mm"][::2], 5)}                                 # largement assez pour tracer
    return d
