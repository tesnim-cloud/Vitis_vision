# -*- coding: utf-8 -*-
"""
main.py : programme COMPLET de la machine Vitis Optima côté PC = vision (2 caméras + IHM tactile) + RPi.

Rangé dans Vitis_vision/machine/vision_machine_ihm/. La vision est LUE (jamais modifiée) dans
Vitis_vision/machine/classification_diametre/methodes/ (DOSSIER_VISION ci-dessous).

    python main.py 1 --cam2 0              caméras comme lancer_vitis.sh (coupe = 1, oblong = 0) + vraie RPi
    python main.py 1 --cam2 0 --sans-rpi   vision seule (exactement comme avant)
    python main.py 1 --cam2 0 --rpi 192.168.10.2
Toutes les autres options (--ecran 1, --fenetre, --sans-ihm, --avec-fenetre…) passent telles quelles à la vision.

Qui fait quoi (rien n'est changé dans classification_diametre : ni la vision, ni le C#) :
    profil_coupe_0p01mm.py + classification.py : 2 caméras, mesures, catégories, comparaison, CSV (INCHANGÉS) ;
    serveur_ihm.py : (CE dossier) pont avec l'IHM C# (port 5055) + boutons machine + bloc « machine » ;
                     il est trouvé AVANT celui de methodes/ : la vision l'utilise sans rien changer chez elle ;
    rpi_v1.py      : la SEULE liaison vers la RPi (protocole v1 de Julien : HELLO, PING, ordres 0 à 10) ;
    main.py        : ce fichier : la MACHINE (cycle d'une branche, boutons, règles) puis lance la vision.

Cycle d'une branche (bouton DÉPART), ordres du protocole v1 :
    [1 ORIGINE si pas faite] → 5 SERRER → 10 ZÉRO → 2 sous la caméra 1 → (vision stable : ligne de coupe)
    → 2 la ligne de coupe sous la lame → 7 COUPE → 2 face coupée devant la caméra 2 → (vision : comparaison)
    → 2 retour au chargement → 6 DESSERRER.
Les capteurs de position (fins de course) ne sont PAS utilisés ici : la RPi les gère elle-même.
"""

import os                       # dossier du programme
import sys                      # options de lancement, chemin des modules
import threading                # fil du cycle, fil de la liaison RPi, fils des commandes manuelles
import time                     # délais d'attente de la vision

DOSSIER = os.path.dirname(os.path.abspath(__file__))            # vision_machine_ihm/
DOSSIER_VISION = os.path.normpath(os.path.join(DOSSIER, "..", "classification_diametre", "methodes"))   # vision (lue)
sys.path.insert(0, DOSSIER)          # 1er : rpi_v1 et NOTRE serveur_ihm (avec la machine)
sys.path.insert(1, DOSSIER_VISION)   # 2e : profil_coupe_0p01mm, classification (inchangés)

import rpi_v1                   # protocole RPi v1
from rpi_v1 import ClientRPi, ErreurRPi, ErreurLiaison
import serveur_ihm              # LE MÊME module que celui importé par la vision (un seul serveur IHM)

# =====================================================================================================
# RÉGLAGES MACHINE (repère de la RPi : mm, 0 = fin de course d'origine)      [BANC] = à mesurer au banc
# =====================================================================================================
POS_CHARGEMENT_MM = 10.0        # [BANC] position où l'opérateur pose et retire la branche
POS_CAMERA1_MM = 120.0          # [BANC] position où la zone du nœud est dans le champ de la caméra 1
DECALAGE_CAM1_LAME_MM = 60.0    # [BANC] déplacement qui amène le CENTRE de l'image caméra 1 sous la lame
DECALAGE_LAME_CAM2_MM = 40.0    # [BANC] déplacement qui amène la face coupée devant la caméra 2
SENS_IMAGE_X = +1.0             # [BANC] +1 si un point à DROITE dans l'image caméra 1 est vers les positions
                                #        croissantes de la RPi ; −1 sinon
STABILISATION_S = 0.3           # [BANC] attente RPi après l'arrêt moteur, avant DONE
ATTENTE_VISION_S = 20.0         # temps max pour une mesure STABLE caméra 1 (anti-vibration 30 images)
ATTENTE_CAM2_S = 20.0           # temps max pour la comparaison caméra 2 (sinon : branche finie sans cam 2)
JOG_MAX_MM = 50.0               # [à confirmer avec Julien] déplacement manuel max en translation
JOG_MAX_DEG = 90.0              # [à confirmer avec Julien] déplacement manuel max en rotation


class CycleArrete(Exception):
    """ARRÊT appuyé pendant le cycle."""


class Machine:
    """Le cycle et les boutons machine. Appelé par serveur_ihm.py (boutons, trames) ; parle à la RPi par rpi_v1."""

    def __init__(self, rpi):
        self.rpi = rpi                                  # ClientRPi, ou None (--sans-rpi)
        self.etape, self.texte = "attente", "Prêt"      # écran Production : étape du cycle
        self.erreur = None                              # dernière erreur {source, code, texte} (écran Défauts)
        self.n_branches = 0                             # branches coupées dans cette session
        self._fil = None                                # fil du cycle
        self._stop = threading.Event()                  # ARRÊT demandé
        self._manuel = threading.Lock()                 # une seule commande manuelle à la fois
        self._vue = {}                                  # dernière vue de la vision (mesures, stable, t…)
        self._vue_maj = threading.Condition()           # réveille le cycle à chaque nouvelle trame

    # ------------------------------------------------------------------ vision → machine
    def vue_vision(self, d, image):
        """Appelé par serveur_ihm.publier() à CHAQUE image analysée (fil de la vision : doit être rapide)."""
        me = d.get("mesures") or {}
        vue = {
            "t": time.time(),                                           # heure de réception
            "ok": bool(d.get("ok")),                                    # branche trouvée et analysée
            "stable": bool((d.get("registre") or {}).get("stable")),    # anti-vibration terminée (image figée)
            "mm_par_px": me.get("mm_par_px"),                           # calibration caméra 1
            "coupe_x": None,                                            # x (px) du milieu de la ligne de coupe
            "largeur": image.shape[1] if image is not None else None,   # largeur de l'image caméra 1 (px)
            "cmp_branche": me.get("cmp_branche"),                       # dernière branche comparée cam 1 / cam 2
            "cmp_verdict": me.get("cmp_verdict"),
            "cat1": me.get("cam1_categorie"), "cat2": me.get("cam2_categorie"),
        }
        tx, bx = me.get("coupe_T_x_px"), me.get("coupe_B_x_px")         # 2 bouts de la ligne de coupe (px)
        if tx is not None and bx is not None:
            vue["coupe_x"] = 0.5 * (tx + bx)
        with self._vue_maj:
            self._vue = vue
            self._vue_maj.notify_all()

    def _attendre_vision(self, condition, delai, apres):
        """Attend une trame reçue après l'instant « apres » qui vérifie condition(vue). Lève si ARRÊT ou délai."""
        fin = time.time() + delai
        with self._vue_maj:
            while True:
                if self._stop.is_set():
                    raise CycleArrete()
                v = self._vue
                if v and v["t"] > apres and condition(v):
                    return dict(v)
                reste = fin - time.time()
                if reste <= 0:
                    return None
                self._vue_maj.wait(min(reste, 0.2))

    # ------------------------------------------------------------------ état pour l'IHM
    def _etat_rpi(self):
        return self.rpi.etat if self.rpi is not None else {}

    def connecte(self):
        return self.rpi is not None and self.rpi.connecte

    def cycle_en_cours(self):
        return self._fil is not None and self._fil.is_alive()

    def boutons_actifs(self):
        """Règles de l'IHM : boutons utilisables maintenant (les autres sont refusés)."""
        if not self.connecte():
            return []                                                   # RPi absente : rien
        e = self._etat_rpi()
        actifs = ["ARRET"]                                              # ARRÊT : toujours
        if e.get("mode") == "DEFAUT":
            return actifs + ["ACQUITTER"]
        if self.cycle_en_cours() or e.get("mode") != "PRET":
            return actifs                                               # cycle ou ordre en cours : ARRÊT seul
        actifs += ["DEPART", "ORIGINE", "SERRER", "DESSERRER", "ZERO_ROTATION", "JOG_ROTATION"]
        if e.get("origine_faite"):
            actifs.append("JOG_TRANSLATION")
        return actifs

    def etat_ihm(self):
        """Bloc « machine » ajouté à chaque trame envoyée au C#."""
        e = self._etat_rpi()
        return {"connecte": self.connecte(), "mode": e.get("mode"), "puissance": e.get("puissance"),
                "origine_faite": e.get("origine_faite"), "position_mm": e.get("position_mm"),
                "angle_deg": e.get("angle_deg"), "mandrin": e.get("mandrin"), "lame": e.get("lame"),
                "defauts": e.get("defauts"), "etape": self.etape, "texte": self.texte,
                "cycle_en_cours": self.cycle_en_cours(), "n_branches": self.n_branches,
                "boutons_actifs": self.boutons_actifs(), "erreur": self.erreur}

    def lignes_etat(self):
        """Lignes de texte ajoutées à « etat » : visibles dans l'IHM actuelle sans toucher au C#."""
        if self.rpi is None:
            return ["MACHINE : sans RPi (--sans-rpi)"]
        if not self.rpi.connecte:
            return [f"MACHINE : RPi NON CONNECTEE ({self.rpi.ip}:{self.rpi.port})"]
        e = self._etat_rpi()
        pu = {True: "presente", False: "COUPEE", None: "AU non surveille"}.get(e.get("puissance"), "?")
        L = [f"MACHINE : {e.get('mode')} - {self.texte} - puissance {pu}",
             f"MACHINE : pos {e.get('position_mm')} mm, angle {e.get('angle_deg')} deg, mandrin {e.get('mandrin')}, "
             f"lame {e.get('lame')}, origine {'faite' if e.get('origine_faite') else 'A FAIRE'}, "
             f"{self.n_branches} branche(s)"]
        if e.get("defauts"):
            L.append(f"MACHINE : DEFAUT {', '.join(e['defauts'])} (e = acquitter)")
        if self.erreur:
            L.append(f"MACHINE : erreur {self.erreur['code']} - {self.erreur['texte']}")
        return L

    def _erreur(self, source, code, texte):
        self.erreur = {"source": source, "code": code, "texte": texte}
        print(f"[machine] ERREUR {source} {code} : {texte}")

    # ------------------------------------------------------------------ boutons (appelés par serveur_ihm)
    def bouton(self, nom, valeur=None):
        """Un appui venu de l'IHM. Ne bloque jamais le fil de lecture de l'IHM."""
        print(f"[machine] bouton {nom}" + ("" if valeur is None else f" {valeur}"))
        if nom == "ARRET":                                              # priorité absolue (§ 6.1 : toujours accepté)
            self._stop.set()
            if self.connecte():
                threading.Thread(target=self._executer, args=(self.rpi.arret,), daemon=True).start()
            return
        if nom not in self.boutons_actifs():
            self._erreur("IHM", "BOUTON", f"{nom} impossible maintenant")
            return
        self.erreur = None                                              # nouvel appui accepté : on efface l'ancienne erreur
        if nom == "DEPART":
            self._stop.clear()
            self._fil = threading.Thread(target=self._cycle, name="cycle", daemon=True)
            self._fil.start()
            return
        r = self.rpi
        actions = {
            "ORIGINE": lambda: (r.origine(), r.translation_abs(POS_CHARGEMENT_MM)),   # origine puis chargement
            "SERRER": r.mandrin_serrer,
            "DESSERRER": r.mandrin_desserrer,
            "ZERO_ROTATION": r.zero_rotation,
            "ACQUITTER": r.acquitter,
            "JOG_TRANSLATION": lambda: r.translation_rel(_borner(valeur, JOG_MAX_MM)),
            "JOG_ROTATION": lambda: r.rotation_rel(_borner(valeur, JOG_MAX_DEG)),
        }
        if nom in actions:
            threading.Thread(target=self._manuel_unique, args=(actions[nom],), daemon=True).start()

    def _manuel_unique(self, action):
        if not self._manuel.acquire(blocking=False):
            self._erreur("IHM", "OCCUPE", "commande en cours, patientez")
            return
        try:
            self._executer(action)
        finally:
            self._manuel.release()

    def _executer(self, action):
        try:
            action()
        except ErreurRPi as e:
            self._erreur("RPi", e.code, e.texte)
        except ErreurLiaison as e:
            self._erreur("liaison", "LIAISON", str(e))

    # ------------------------------------------------------------------ cycle d'une branche
    def _etape(self, nom, texte):
        if self._stop.is_set():
            raise CycleArrete()
        self.etape, self.texte = nom, texte
        print(f"[cycle] {texte}")

    def _cycle(self):
        debut = time.time()
        try:
            self._une_branche()
            self.n_branches += 1
            self._etape("fin", f"Branche {self.n_branches} terminee en {time.time() - debut:.0f} s")
        except CycleArrete:
            self.etape, self.texte = "arrete", "Cycle arrete (ARRET)"
        except ErreurRPi as e:
            if e.code == "E23":                                         # ordre interrompu par ARRÊT
                self.etape, self.texte = "arrete", "Cycle arrete (ARRET)"
            else:
                self.etape, self.texte = "erreur", f"Cycle interrompu ({e.code})"
                self._erreur("RPi", e.code, e.texte)
        except ErreurLiaison as e:
            self.etape, self.texte = "erreur", "Liaison RPi perdue"
            self._erreur("liaison", "LIAISON", str(e))
        except Exception as e:
            self.etape, self.texte = "erreur", "Erreur du programme PC"
            self._erreur("PC", type(e).__name__, str(e))

    def _une_branche(self):
        r = self.rpi
        if not r.etat.get("origine_faite"):                             # 0. origine obligatoire (§ 6.6)
            self._etape("origine", "Prise d'origine")
            r.origine()
        self._etape("serrage", "Serrage du mandrin")                    # 1. branche posée par l'opérateur
        r.mandrin_serrer()
        r.zero_rotation()

        # 2. Sous la caméra 1, puis attendre une mesure STABLE avec la ligne de coupe
        self._etape("camera1", "Placement sous la camera 1")
        pos = r.translation_abs(POS_CAMERA1_MM, stabilisation_s=STABILISATION_S)["position_mm"]
        t_done = time.time()
        cmp_avant = (self._vue or {}).get("cmp_branche")                # pour reconnaître la NOUVELLE comparaison
        self._etape("mesure1", "Mesure camera 1 (anti-vibration)")
        v = self._attendre_vision(lambda v: v["ok"] and v["stable"] and v["coupe_x"] is not None
                                  and v["largeur"], ATTENTE_VISION_S, t_done)
        if v is None:
            raise RuntimeError("camera 1 : pas de mesure stable avec ligne de coupe (branche, eclairage ?)")
        if not v["mm_par_px"]:
            raise RuntimeError("camera 1 non calibree (touche c) : position de coupe impossible en mm")

        # 3. Ligne de coupe sous la lame : écart (mm) de la ligne par rapport au centre de l'image
        ecart_mm = SENS_IMAGE_X * (v["coupe_x"] - v["largeur"] / 2.0) * v["mm_par_px"]
        pos_coupe = pos + DECALAGE_CAM1_LAME_MM + ecart_mm              # [BANC] signes à vérifier
        self._etape("vers_lame", f"Vers la lame ({pos_coupe:.2f} mm, ecart {ecart_mm:+.2f} mm)")
        r.translation_abs(pos_coupe, stabilisation_s=STABILISATION_S)

        self._etape("coupe", "Coupe")                                   # 4. coupe (RPi : E13 si mandrin ouvert)
        r.coupe()

        # 5. Face coupée devant la caméra 2 : la vision compare cam 1 / cam 2 toute seule (classification.py)
        self._etape("camera2", "Mesure de la face coupee (camera 2)")
        r.translation_abs(pos_coupe + DECALAGE_LAME_CAM2_MM, stabilisation_s=STABILISATION_S)
        v2 = self._attendre_vision(lambda v: v["cmp_branche"] is not None and v["cmp_branche"] != cmp_avant,
                                   ATTENTE_CAM2_S, t_done)
        if v2 is None:
            self._erreur("vision", "CAM2", "pas de comparaison camera 2 (camera absente ou face non vue)")
        else:
            self.texte = f"cam 1 {v2['cat1']} / cam 2 {v2['cat2']} : {v2['cmp_verdict']}"
            print(f"[cycle] {self.texte}")

        self._etape("retour", "Retour au chargement")                   # 6. libération
        r.translation_abs(POS_CHARGEMENT_MM)
        r.mandrin_desserrer()


def _borner(valeur, maxi):
    v = float(valeur or 0.0)
    return max(-maxi, min(maxi, v))                                     # jamais plus que le pas manuel autorisé


def surveiller_liaison(rpi):
    """Connecte la RPi, et la reconnecte toute seule si la liaison tombe (même session, § 6.3)."""
    deja_dit = False
    while True:
        if not rpi.connecte:
            try:
                rpi.connecter()
                print(f"[rpi] CONNECTEE {rpi.ip}:{rpi.port}, mode {rpi.etat.get('mode')}, "
                      f"origine {'faite' if rpi.etat.get('origine_faite') else 'a faire'}")
                deja_dit = False
            except (OSError, ErreurLiaison, ErreurRPi) as e:
                if not deja_dit:                                        # message écrit une fois, pas toutes les 2 s
                    print(f"[rpi] injoignable ({rpi.ip}:{rpi.port}) : {e} - nouvel essai toutes les 2 s")
                    deja_dit = True
                time.sleep(2.0)
                continue
        time.sleep(0.5)


def main():
    argv = sys.argv[1:]
    sans_rpi = "--sans-rpi" in argv                                     # nos options, retirées avant la vision
    ip = rpi_v1.RPI_IP
    if "--rpi" in argv[:-1]:
        ip = argv[argv.index("--rpi") + 1]
        del argv[argv.index("--rpi"):argv.index("--rpi") + 2]
    argv = [a for a in argv if a != "--sans-rpi"]

    rpi = None if sans_rpi else ClientRPi(ip, rpi_v1.RPI_PORT)
    serveur_ihm.MACHINE = Machine(rpi)                                  # le serveur IHM connaît la machine
    if rpi is not None:
        threading.Thread(target=surveiller_liaison, args=(rpi,), name="rpi-liaison", daemon=True).start()
    print("Touches machine (clavier du C# en ADMIN) : d depart, x ARRET, h origine, m serrer, n desserrer, "
          "z zero rotation, e acquitter, w/b +-1 mm, t/y +-10 deg")

    if not os.path.isfile(os.path.join(DOSSIER_VISION, "profil_coupe_0p01mm.py")):
        sys.exit(f"Vision introuvable : {DOSSIER_VISION}\\profil_coupe_0p01mm.py")
    os.chdir(DOSSIER_VISION)                                            # comme lancer_vitis.sh : dans methodes/
    sys.argv = [os.path.join(DOSSIER_VISION, "profil_coupe_0p01mm.py")] + argv   # la vision lit ses options ici
    import profil_coupe_0p01mm                                          # vision INCHANGÉE
    try:
        profil_coupe_0p01mm.main()                                      # boucle caméra jusqu'à q
    finally:
        if rpi is not None:
            rpi.fermer()                                                # plus de PING : la RPi s'arrête en E24


if __name__ == "__main__":
    main()
