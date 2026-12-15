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
        self.commandes = queue.Queue()                                # paramètres reçus du C# (page MAINTENANCE)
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
        return self.client is not None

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
                    morceaux = ligne.decode("utf-8", "ignore").split(maxsplit=2)
                    if len(morceaux) == 2 and morceaux[0] == "K" and morceaux[1].isdigit():
                        self.touches.put(int(morceaux[1]))
                    elif len(morceaux) == 3 and morceaux[0] == "P":            # « P cle valeur » : régler un paramètre
                        self.commandes.put(("P", morceaux[1], morceaux[2].strip()))
                    elif len(morceaux) == 1 and morceaux[0] in ("S", "D"):     # « S » enregistrer, « D » valeurs d'origine
                        self.commandes.put((morceaux[0],))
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
    def commande(self):
        """Prochaine commande de paramètre reçue du C# (("P", cle, valeur), ("S",), ("D",)), ou None."""
        try:
            return self.commandes.get_nowait()
        except queue.Empty:
            return None

    def touche(self):
        """Prochaine touche reçue du C#, ou 255 s'il n'y en a pas (comme cv2.waitKey)."""
        try:
            return self.touches.get_nowait()
        except queue.Empty:
            return 255

    def publier(self, donnees, image_bgr=None):
        """Prépare une trame (JSON + JPEG). Ne fait RIEN si aucune interface n'est connectée (gain de temps)."""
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


def ecrans_xrandr():
    """Écrans branchés (xrandr), dans l'ordre : [{"nom", "principal", "x", "y", "w", "h"}] ; [] si xrandr absent."""
    import re, subprocess
    try:
        txt = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return []
    ecr = []
    for l in txt.splitlines():
        m = re.match(r"^(\S+) connected( primary)? (\d+)x(\d+)\+(\d+)\+(\d+)", l)
        if m:
            ecr.append({"nom": m.group(1), "principal": m.group(2) is not None, "w": int(m.group(3)),
                        "h": int(m.group(4)), "x": int(m.group(5)), "y": int(m.group(6))})
    return ecr


def choisir_ecran(ecran=None):
    """
    ÉCRAN DE L'IHM = l'ÉCRAN TACTILE de la machine. Ordre de choix :
      1) ecran donné (option --ecran) : numéro dans la liste affichée (0, 1…) OU nom de sortie (HDMI-1, DP-2…) ;
      2) variable d'environnement VITIS_ECRAN (numéro ou nom) ;
      3) sinon : l'écran qui n'est PAS le principal (le PC = principal, le tactile = l'autre) ; si aucun n'est
         marqué principal, celui qui n'est pas en haut à gauche (0, 0) ; avec un seul écran, celui-là.
    Renvoie le dictionnaire de l'écran (voir ecrans_xrandr) ou None.
    """
    import os
    ecr = ecrans_xrandr()
    for i, e in enumerate(ecr):                                       # la liste, pour choisir avec --ecran
        print(f"   écran {i} : {e['nom']:10s} {e['w']}×{e['h']} à ({e['x']}, {e['y']})" + ("  [principal]" if e["principal"] else ""))
    if not ecr:
        return None
    voulu = ecran if ecran is not None else os.environ.get("VITIS_ECRAN")
    if voulu is not None:
        v = str(voulu)
        if v.isdigit() and int(v) < len(ecr):
            return ecr[int(v)]
        for e in ecr:
            if e["nom"] == v:
                return e
        print(f"   écran « {v} » introuvable → choix automatique")
    if len(ecr) == 1:
        return ecr[0]
    autres = [e for e in ecr if not e["principal"]] if any(e["principal"] for e in ecr) else \
             [e for e in ecr if (e["x"], e["y"]) != (0, 0)]
    return (autres or ecr[1:])[0]


# LIEN TACTILE → ÉCRAN qui MARCHE sur le mini PC (trouvé et validé le 09/12/2026) : le tactile SiS (USB 0457:0819)
# va sur l'écran Golday (GNOME : vendeur 'CEX', produit 'CX156', série '0x00000001', branché en HDMI-2).
# Le programme ne DEVINE plus rien : il remet seulement CE réglage (au cas où il aurait été changé).
# Autre écran tactile un jour : changer ces 2 lignes (valeurs : voir LISEZMOI.md, « Tactile décalé »).
TACTILE_USB = "0457:0819"                          # vid:pid du tactile (lsusb), en minuscules
TACTILE_ECRAN = ("CEX", "CX156", "0x00000001")     # vendeur, produit, série du moniteur Golday (gdbus … GetCurrentState)


def tactile_sur_ecran(cible=None):
    """
    LE DOIGT AU BON ENDROIT : remet le lien GNOME « tactile SiS → écran Golday » (TACTILE_USB → TACTILE_ECRAN).
    Rien n'est changé si le lien est déjà bon. VITIS_TACTILE_AUTO=0 : le programme ne touche à rien.
    NB : GNOME applique un NOUVEAU lien seulement quand le tactile est rebranché (débrancher / rebrancher l'USB).
    """
    import os, subprocess
    if os.environ.get("VITIS_TACTILE_AUTO", "1") == "0":
        return
    chemin = f"org.gnome.desktop.peripherals.touchscreen:/org/gnome/desktop/peripherals/touchscreens/{TACTILE_USB}/"
    voulu = "[" + ", ".join(f"'{v}'" for v in TACTILE_ECRAN) + "]"
    try:
        actuel = subprocess.run(["gsettings", "get", chemin, "output"], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return                                                        # pas de GNOME : rien à faire
    if actuel == voulu:
        print(f"   tactile {TACTILE_USB} → écran {TACTILE_ECRAN[1]} : OK")
        return
    r = subprocess.run(["gsettings", "set", chemin, "output", voulu], capture_output=True, text=True)
    print(f"   tactile {TACTILE_USB} → écran {TACTILE_ECRAN[1]} : lien REMIS (était {actuel or 'vide'})"
          + (" → DÉBRANCHER / REBRANCHER l'USB du tactile une fois" if r.returncode == 0 else f"  ÉCHEC : {r.stderr.strip()}"))


def lancer_ihm(dossier_csharp, port=5055, plein_ecran=True, ecran=None):
    """
    Lance l'interface C# (VitisIHM) TOUTE SEULE, en même temps que la caméra : plus besoin d'un 2e terminal.
        dossier_csharp : dossier du projet C# (celui qui contient VitisIHM.csproj)
        plein_ecran    : True = l'IHM s'ouvre en plein écran (écran tactile de la machine)
        ecran          : numéro (0, 1… de la liste affichée) ou nom (HDMI-1) ; None = l'écran TACTILE (pas le principal)
    Renvoie le processus (pour le fermer à la fin), ou None si le lancement est impossible.
    """
    import os, shutil, subprocess                                     # import local : rien à installer en plus
    dossier = os.path.abspath(dossier_csharp)
    options = ["--port", str(port)]                                   # même port que le serveur Python
    if plein_ecran:
        options.append("--plein-ecran")                               # IHM en plein écran
        print("Écrans :")
        cible = choisir_ecran(ecran)                                  # l'écran TACTILE (ou celui imposé)
        if cible is not None:
            print(f"   → IHM sur {cible['nom']} ({cible['w']}×{cible['h']})")
            tactile_sur_ecran(cible)                                  # le toucher limité à CET écran (plus de décalage)
            options += ["--ecran-xy", f"{cible['x'] + cible['w'] // 2},{cible['y'] + cible['h'] // 2}"]   # son centre
    exe = os.path.join(dossier, "bin", "Release", "net10.0", "VitisIHM")   # programme déjà compilé (rapide : ≈ 1 s)
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")   # dotnet installé par apt ou dans ~/.dotnet
    if os.path.isfile(exe) and os.access(exe, os.X_OK):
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
    if Fr is not None:
        d["face"] = {"lam": tableau(Fr["lam_mm"][::2], 4), "larg": tableau(Fr["larg_mm"][::2], 5),   # 1 point sur 2 :
                     "ellipse": tableau(Fr["larg_ell_mm"][::2], 5)}                                 # largement assez pour tracer
    return d
