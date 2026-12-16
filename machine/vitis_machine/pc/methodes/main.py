# -*- coding: utf-8 -*-
"""
main.py : programme du MINI PC (maître de la production) = vision 2 caméras + IHM tactile + pilotage de la RPi.

    python3 main.py 42057811 --cam2 41968012              caméra coupe = 42057811, caméra oblong = 41968012
    python3 main.py 42057811 --cam2 41968012 --sans-rpi   vision seule (sans machine)
    python3 main.py 42057811 --cam2 41968012 --rpi 192.168.10.2
Les autres options (--ecran 1, --fenetre, --sans-ihm…) passent telles quelles à la vision.

ARCHITECTURE (requête → réponse, le PC est MAÎTRE, la RPi EXÉCUTE) :
    1. l'opérateur appuie sur un bouton de l'IHM (VitisIHM, écran tactile) ;
    2. serveur_ihm.py transmet l'appui à la Machine (ce fichier) ;
    3. la Machine envoie UN ordre à la RPi (rpi_v1.py, protocole v1 : ../../protocole/PROTOCOLE.md) ;
    4. la RPi exécute (moteur, vérin, lame) et répond ACK puis DONE (réussi) ou ERR (refusé / échoué) ;
    5. la Machine VÉRIFIE la réponse (code + valeurs : position atteinte, mandrin serré, lame haute…) ;
    6. seulement si tout est bon, l'étape suivante est autorisée ; sinon le cycle s'arrête avec le message ;
    7. l'IHM affiche l'étape, le résultat ou l'erreur (barre MACHINE en bas de l'écran).
    La DÉTECTION (caméras) tourne sur le PC : elle suit la même règle (résultat vérifié avant la suite).
    Délais : ACK en 5 s, DONE avant duree_max_s (donné par la RPi) + 5 s, vision stable en 20 s : jamais d'attente infinie.

PAS À PAS (bouton à côté de DÉPART, ou touche l) : le cycle s'arrête après CHAQUE étape confirmée et attend
le bouton SUIVANT. Pour les premiers essais sur la machine. ARRÊT marche toujours.

Cycle d'une branche (bouton DÉPART) :
    DÉPART : ORIGINE (chariot au chargement) → MANDRIN À LA MAIN : SERRER / DESSERRER autant que voulu, puis OK
    → ZÉRO ROTATION → TRANSLATION vers caméra 1 → ESSAI DE ROTATION AUTO 26 × 10° (sans vision, chaque pas vérifié)
    → RETOUR À 0° → ATTENTE : VALIDER → l'analyse caméra 1 démarre ICI (détection + enregistrement)
    → POINT ROUGE (milieu du nœud) amené au MILIEU du cadre 50 × 50 mm par la translation (corrections répétées)
    → [1re fois : nœud amené SOUS la lame, LAME ICI = distance caméra → lame mesurée et enregistrée]
    → position de coupe = position + DECALAGE_CAM1_LAME_MM − (nœud → périgée) → TRANSLATION vers la lame → COUPE → TRANSLATION vers caméra 2 → MESURE FACE COUPÉE (comparaison cam 1 / cam 2)
    → TRANSLATION vers le chargement → MANDRIN À LA MAIN (retirer la branche) puis OK = fin du cycle.
"""

import json                     # reglages_machine.json (distances mesurées avec les boutons REPÈRE)
import os                       # dossier du programme
import sys                      # options de lancement
import threading                # fil du cycle, fil de la liaison RPi, fils des commandes manuelles
import time                     # délais d'attente de la vision

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)     # rpi_v1, serveur_ihm, profil_coupe_0p01mm, classification : tous dans methodes/

import rpi_v1                   # protocole RPi v1 (client)
from rpi_v1 import ClientRPi, ErreurRPi, ErreurLiaison
import serveur_ihm              # LE MÊME module que celui utilisé par la vision (un seul serveur IHM)

# =====================================================================================================
# RÉGLAGES MACHINE (repère de la RPi : mm, 0 = fin de course d'origine)       [BANC] = à mesurer au banc
# =====================================================================================================
POS_CHARGEMENT_MM = 1.0         # chargement = à l'origine (Tesnim 16/12 : DÉPART fait l'origine, branche posée là) ; 1,0 = limite basse RPi
POS_CAMERA1_MM = 10.0           # [BANC] zone caméra 1 (Tesnim 16/12 : 10 mm)
DECALAGE_CAM1_LAME_MM = 60.0    # [BANC] déplacement qui amène le CENTRE de l'image caméra 1 sous la lame
ZONE_COUPE_MIN_MM = 135.8       # la RPi refuse la coupe avant le capteur intermédiaire (E15, config.py POSITION_INTERMEDIAIRE_MM)
DECALAGE_LAME_CAM2_MM = 40.0    # [BANC] déplacement qui amène la face coupée devant la caméra 2
# +1 : PROUVÉ sur la machine le 16/12 à 14:44 (corrections successives : 2,58 → 0,42 → 0,54 → … mm, l'écart diminue).
SENS_IMAGE_X = +1.0             # +1 si un point à DROITE dans l'image caméra 1 est vers les positions croissantes
STABILISATION_S = 0.3           # [BANC] attente RPi après l'arrêt moteur, avant DONE (image nette)
TOLERANCE_POSITION_MM = 0.05    # écart max accepté entre la position demandée et celle renvoyée par la RPi
ATTENTE_VISION_S = 20.0         # temps max pour une mesure STABLE caméra 1 (anti-vibration 30 images)
ATTENTE_CAM2_S = 20.0           # temps max pour la mesure caméra 2 (comparaison)
CAM2_OBLIGATOIRE = False        # True = pas de comparaison caméra 2 → cycle en erreur ; False = message seulement
# MESURE SUR LA MACHINE (Tesnim 16/12) : en MAINTENANCE, un repère crayon sur la branche, puis
#   REPÈRE CAMÉRA 1 (repère sur la ligne rouge du centre de l'image caméra 1) → REPÈRE LAME (repère sous la lame)
#   → REPÈRE CAMÉRA 2 (face coupée bien vue par la caméra 2). Les écarts de position sont écrits dans
#   reglages_machine.json (à côté de ce fichier) et REMPLACENT les valeurs ci-dessus au lancement.
FICHIER_REGLAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reglages_machine.json")
REGLAGES_MESURABLES = ("POS_CAMERA1_MM", "DECALAGE_CAM1_LAME_MM", "DECALAGE_LAME_CAM2_MM", "SENS_IMAGE_X")

# ALIGNEMENT DU NŒUD (Tesnim 16/12) : après VALIDER ANGLE, le POINT ROUGE (milieu du nœud) est amené au MILIEU
# du cadre de la caméra 1 par le moteur de translation, puis coupe = position + DECALAGE_CAM1_LAME_MM + (nœud → périgée).
CADRE_CAMERA1_MM = 50.0         # cadre de 50 × 50 mm centré sur l'image caméra 1 : le point rouge doit y être
TOLERANCE_ALIGNEMENT_MM = 0.10  # écart sous cette valeur : pas de correction (sinon UNE correction, puis la suite)
ATTENTE_VISION_NOEUD_S = 20.0   # temps max pour voir le nœud (mesure STABLE) après chaque mouvement


MESURES_FAITES = {}             # distances vraiment mesurées sur la machine (reglages_machine.json)
# Bornes de vraisemblance des mesures (une mesure hors bornes = erreur de manipulation, elle est refusée / ignorée).
BORNES_REGLAGES = {"DECALAGE_CAM1_LAME_MM": (50.0, 300.0), "DECALAGE_LAME_CAM2_MM": (1.0, 200.0),
                   "POS_CAMERA1_MM": (1.0, 267.0), "SENS_IMAGE_X": (-1.0, 1.0)}


def _plausible(nom, valeur):
    bas, haut = BORNES_REGLAGES.get(nom, (float("-inf"), float("inf")))
    if nom == "SENS_IMAGE_X":
        return valeur in (-1.0, 1.0)
    return bas <= valeur <= haut


def charger_reglages():
    """Remplace les valeurs [BANC] par celles mesurées (reglages_machine.json), si le fichier existe."""
    try:
        with open(FICHIER_REGLAGES, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    lus = {k: float(d[k]) for k in REGLAGES_MESURABLES if isinstance(d.get(k), (int, float))}
    for k in [k for k, v in lus.items() if not _plausible(k, v)]:     # ex. 0,0 mm (REPÈRE au même endroit) : ignoré
        print(f"[machine] reglage {k} = {lus.pop(k)} IGNORE (hors bornes {BORNES_REGLAGES.get(k)}) : a remesurer")
    MESURES_FAITES.update(lus)
    globals().update(lus)                                               # POS_CAMERA1_MM, DECALAGE_… du module
    if lus:
        print(f"[machine] reglages mesures ({FICHIER_REGLAGES}) : {lus}")
    return lus


def enregistrer_reglage(nom, valeur):
    """Écrit UNE valeur mesurée dans reglages_machine.json et l'applique tout de suite (refusée si absurde)."""
    if not _plausible(nom, float(valeur)):
        raise ErreurValidation(f"{nom} = {float(valeur):.2f} refuse (hors bornes {BORNES_REGLAGES.get(nom)}) : "
                               "repere mal place ? rien n'est enregistre")
    try:
        with open(FICHIER_REGLAGES, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d[nom] = round(float(valeur), 3)
    d["date_" + nom] = time.strftime("%Y-%m-%d %H:%M")
    with open(FICHIER_REGLAGES, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    globals()[nom] = d[nom]
    MESURES_FAITES[nom] = d[nom]
    print(f"[machine] {nom} = {d[nom]} mm (enregistre dans reglages_machine.json)")


def oublier_reglage(nom):
    """Retire une mesure devenue fausse de reglages_machine.json (elle sera redemandée)."""
    try:
        with open(FICHIER_REGLAGES, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.pop(nom, None)
    d.pop("date_" + nom, None)
    with open(FICHIER_REGLAGES, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    MESURES_FAITES.pop(nom, None)
    print(f"[machine] {nom} oublie (a remesurer)")


JOG_MAX_MM = 50.0               # [à confirmer avec Julien] déplacement manuel max en translation
JOG_MAX_DEG = 90.0              # [à confirmer avec Julien] déplacement manuel max en rotation

# ESSAI DE ROTATION (moteur 2) devant la caméra 1 : 26 × 10° = 260°, chaque pas vérifié, puis retour à 0° (Tesnim 16/12)
ROTATION_PAS_DEG = 10.0         # pas de l'essai de rotation
ROTATION_NB_PAS = 26            # 26 × 10° = 260°
ROTATION_TOLERANCE_DEG = 0.1    # écart max angle demandé / angle renvoyé (arrondi des pas : ~0,0125° par ordre)


# Boutons de l'opérateur pendant le cycle (Tesnim 16/12) : actifs seulement quand le cycle les attend.
# Mandrin MANUEL (Tesnim 16/12) : l'opérateur serre / desserre lui-même autant qu'il veut, puis OK : le cycle continue.
BOUTONS_OPERATEUR_ATTENTE = {"manuel": ("SERRER_BRANCHE", "DESSERRER_BRANCHE", "OK_CYCLE"),
                             # rotation (Tesnim 16/12) : essai AUTO 26 × 10°, retour à 0°, puis l'opérateur VALIDE
                             "angle": ("ANGLE_OK",),
                             # 1re fois seulement : amener le nœud SOUS la lame, puis LAME ICI (distance caméra → lame)
                             "lame": ("LAME_M10", "LAME_M1", "LAME_P1", "LAME_P10", "LAME_ICI")}
PAS_LAME_BOUTONS = {"LAME_M10": -10.0, "LAME_M1": -1.0, "LAME_P1": +1.0, "LAME_P10": +10.0}
BOUTONS_OPERATEUR = {b for t in BOUTONS_OPERATEUR_ATTENTE.values() for b in t}


class CycleArrete(Exception):
    """ARRÊT appuyé pendant le cycle."""


class ErreurValidation(Exception):
    """La RPi (ou la vision) a répondu, mais le résultat n'est pas celui attendu : on n'avance pas."""


class Machine:
    """Le séquenceur de production (maître). Appelé par serveur_ihm.py ; parle à la RPi par rpi_v1.py."""

    def __init__(self, rpi):
        self.rpi = rpi                                  # ClientRPi, ou None (--sans-rpi)
        self.etape, self.texte = "attente", "Prêt"      # étape affichée dans la barre MACHINE
        self.erreur = None                              # dernière erreur {source, code, texte}
        self.detection = None                           # dernier résultat de détection (caméra 1)
        self._reperes = {}                              # mesure des distances : positions notées par REPÈRE CAM1 / LAME / CAM2
        self.n_branches = 0                             # branches coupées dans cette session
        self._fil = None                                # fil du cycle
        self._stop = threading.Event()                  # ARRÊT demandé
        self.pas_a_pas = False                          # True = pause après chaque étape (bouton PAS À PAS)
        self._suivant = threading.Event()               # levé par le bouton SUIVANT
        self.attente_suivant = False                    # True pendant une pause du pas à pas
        self.attente_operateur = None                   # None, "manuel" (SERRER / DESSERRER / OK) ou "angle" (±° / VALIDER ANGLE)
        self.alignement = None                          # dernier alignement du nœud (écarts, position de coupe)
        self._choix = None                              # bouton appuyé pendant une attente opérateur
        self._choix_evt = threading.Event()             # levé par ce bouton (ou ARRÊT)
        self._manuel = threading.Lock()                 # une seule commande manuelle à la fois
        self._vue = {}                                  # dernière vue de la vision
        self._vue_maj = threading.Condition()           # réveille le cycle à chaque nouvelle trame

    # ------------------------------------------------------------------ vision → machine
    def vue_vision(self, d, image):
        """Appelé par serveur_ihm.publier() à CHAQUE image analysée (fil de la vision : doit être rapide)."""
        me = d.get("mesures") or {}
        cat = d.get("categorie") or {}
        vue = {
            "t": time.time(),                                           # heure de réception
            "ok": bool(d.get("ok")),                                    # branche trouvée et analysée
            "stable": bool((d.get("registre") or {}).get("stable")),    # anti-vibration terminée (image figée)
            "mm_par_px": me.get("mm_par_px"),                           # calibration caméra 1
            "coupe_x": None,                                            # x (px) du milieu de la ligne de coupe
            "largeur": image.shape[1] if image is not None else None,   # largeur de l'image caméra 1 (px)
            "categorie": cat.get("nom") or me.get("cam1_categorie"),    # catégorie prédite (caméra 1)
            "grand_D": me.get("face_grand_D"), "petit_D": me.get("face_petit_D"),   # face coupée prédite
            "surface": me.get("face_surface"),
            "cmp_branche": me.get("cmp_branche"), "cmp_verdict": me.get("cmp_verdict"),   # comparaison cam 1 / 2
            "cat1": me.get("cam1_categorie"), "cat2": me.get("cam2_categorie"),
            "rouge_x": me.get("point_rouge_x_px"),                     # milieu du nœud (point rouge), px image
            "perigee_x": me.get("perigee_x_px"),                        # milieu de la périgée, px image
        }
        tx, bx = me.get("coupe_T_x_px"), me.get("coupe_B_x_px")         # 2 bouts de la ligne de coupe (px)
        if tx is not None and bx is not None:
            vue["coupe_x"] = 0.5 * (tx + bx)
        with self._vue_maj:
            self._vue = vue
            self._vue_maj.notify_all()

    def _attendre_vision(self, condition, delai, apres):
        """Attend une trame reçue après « apres » qui vérifie condition(vue). None si délai dépassé."""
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
        """Boutons utilisables maintenant (les autres sont grisés dans l'IHM et refusés ici)."""
        if not self.connecte():
            return []
        e = self._etat_rpi()
        actifs = ["ARRET", "PAS_A_PAS"]                                 # ARRÊT et PAS À PAS : toujours
        if self.attente_suivant:
            actifs.append("SUIVANT")                                    # pause du pas à pas : on peut continuer
        actifs += list(BOUTONS_OPERATEUR_ATTENTE.get(self.attente_operateur, ()))   # SERRER BRANCHE / BRANCHE OK / OUVRIR
        if e.get("mode") == "DEFAUT":
            return actifs + ["ACQUITTER"]
        if self.cycle_en_cours() or e.get("mode") != "PRET":
            return actifs
        actifs += ["DEPART", "ORIGINE", "SERRER", "DESSERRER", "ZERO_ROTATION", "JOG_ROTATION"]
        if e.get("origine_faite"):
            actifs.append("JOG_TRANSLATION")
            actifs += ["REPERE_CAM1"] + (["REPERE_LAME"] if self._reperes.get("cam1") is not None else []) \
                      + (["REPERE_CAM2"] if self._reperes.get("lame") is not None else [])
        return actifs

    def etat_ihm(self):
        """Bloc « machine » ajouté à chaque trame envoyée au C# (barre MACHINE)."""
        e = self._etat_rpi()
        return {"connecte": self.connecte(), "mode": e.get("mode"), "puissance": e.get("puissance"),
                "origine_faite": e.get("origine_faite"), "position_mm": e.get("position_mm"),
                "angle_deg": e.get("angle_deg"), "mandrin": e.get("mandrin"), "lame": e.get("lame"),
                "defauts": e.get("defauts"), "etape": self.etape, "texte": self.texte,
                "cycle_en_cours": self.cycle_en_cours(), "n_branches": self.n_branches,
                "boutons_actifs": self.boutons_actifs(), "erreur": self.erreur, "detection": self.detection,
                "pas_a_pas": self.pas_a_pas, "attente_suivant": self.attente_suivant,
                "attente_operateur": self.attente_operateur}

    def lignes_etat(self):
        """Lignes ajoutées à « etat » (visibles aussi dans l'IHM d'origine)."""
        if self.rpi is None:
            return ["MACHINE : sans RPi (--sans-rpi)"]
        if not self.rpi.connecte:
            return [f"MACHINE : RPi NON CONNECTEE ({self.rpi.ip}:{self.rpi.port})"]
        e = self._etat_rpi()
        L = [f"MACHINE : {e.get('mode')} - {self.texte}"]
        if self.detection:
            L.append("MACHINE : detection " + self._texte_detection(self.detection))
        if self.erreur:
            L.append(f"MACHINE : erreur {self.erreur['code']} - {self.erreur['texte']}")
        return L

    def _erreur(self, source, code, texte):
        self.erreur = {"source": source, "code": code, "texte": texte}
        print(f"[machine] ERREUR {source} {code} : {texte}")

    @staticmethod
    def _texte_detection(d):
        f = lambda v, n=2: "?" if v is None else f"{v:.{n}f}"
        return (f"coupe a {f(d['position_coupe_mm'])} mm, categorie {d.get('categorie') or '?'}, "
                f"grand D {f(d.get('grand_D'))} / petit D {f(d.get('petit_D'))} mm, surface {f(d.get('surface'))} mm2")

    # ------------------------------------------------------------------ boutons (appelés par serveur_ihm)
    def bouton(self, nom, valeur=None):
        """Un appui venu de l'IHM. Ne bloque jamais le fil de lecture de l'IHM."""
        print(f"[machine] bouton {nom}" + ("" if valeur is None else f" {valeur}"))
        if nom == "PAS_A_PAS":                                          # bascule OUI / NON, à tout moment
            self.pas_a_pas = not self.pas_a_pas
            if not self.pas_a_pas and self.attente_operateur is None:
                self._suivant.set()                                     # on quitte le pas à pas : la pause en cours continue
            print(f"[machine] pas a pas : {'OUI' if self.pas_a_pas else 'NON'}")
            return
        if nom == "SUIVANT":
            if self.attente_suivant:
                self._suivant.set()                                     # l'étape suivante est autorisée
            return
        if nom == "ARRET":                                              # priorité absolue (protocole § 6.1)
            self._stop.set()
            self._suivant.set()                                         # réveille une pause du pas à pas
            self._choix_evt.set()                                       # réveille une attente opérateur
            if self.connecte():
                threading.Thread(target=self._executer, args=(self.rpi.arret,), daemon=True).start()
            return
        if nom in BOUTONS_OPERATEUR:                                    # réponse à une attente du cycle
            if nom in BOUTONS_OPERATEUR_ATTENTE.get(self.attente_operateur, ()):
                self._choix = nom
                self._choix_evt.set()
            else:
                self._erreur("IHM", "BOUTON", f"{nom} impossible maintenant")
            return
        if nom not in self.boutons_actifs():
            self._erreur("IHM", "BOUTON", f"{nom} impossible maintenant")
            return
        self.erreur = None
        if nom == "DEPART":
            self._stop.clear()
            self._fil = threading.Thread(target=self._cycle, name="cycle", daemon=True)
            self._fil.start()
            return
        r = self.rpi
        actions = {                                                     # commande manuelle + vérification
            "ORIGINE": lambda: (self._verifier_origine(r.origine()),
                                self._verifier_position(r.translation_abs(POS_CHARGEMENT_MM), POS_CHARGEMENT_MM)),
            "SERRER": lambda: self._verifier_egal(r.mandrin_serrer(), "mandrin", "serre"),
            "DESSERRER": lambda: self._verifier_egal(r.mandrin_desserrer(), "mandrin", "desserre"),
            "ZERO_ROTATION": lambda: self._verifier_egal(r.zero_rotation(), "angle_deg", 0.0),
            "ACQUITTER": r.acquitter,
            "JOG_TRANSLATION": lambda: r.translation_rel(_borner(valeur, JOG_MAX_MM)),
            "REPERE_CAM1": lambda: self._repere("cam1"),
            "REPERE_LAME": lambda: self._repere("lame"),
            "REPERE_CAM2": lambda: self._repere("cam2"),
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
        except ErreurValidation as e:
            self._erreur("PC", "VALIDATION", str(e))

    # ------------------------------------------------------------------ VÉRIFICATION des réponses de la RPi
    @staticmethod
    def _verifier_position(res, cible):
        pos = res.get("position_mm")
        if pos is None or abs(pos - cible) > TOLERANCE_POSITION_MM:
            raise ErreurValidation(f"position renvoyée {pos} mm au lieu de {cible:.3f} mm")
        return res

    @staticmethod
    def _verifier_egal(res, cle, attendu):
        if res.get(cle) != attendu:
            raise ErreurValidation(f"{cle} = {res.get(cle)!r} au lieu de {attendu!r}")
        return res

    def _verifier_origine(self, res):
        if res.get("position_mm") is None or not self.rpi.etat.get("origine_faite"):
            raise ErreurValidation("origine non confirmée par la RPi")
        return res

    def _commande(self, nom, texte, action, verification, pause=True):
        """
        UNE étape du cycle = UNE requête à la RPi + SA réponse vérifiée.
        action()       : appel bloquant de rpi_v1 (ACK puis DONE ; ErreurRPi sur ERR ; ErreurLiaison sur délai)
        verification() : contrôle du résultat de DONE ; lève ErreurValidation si ce n'est pas le résultat attendu.
        Rien d'autre n'est envoyé tant que cette étape n'est pas confirmée.
        """
        self._etape(nom, f"{texte} : attente de la RPi")
        res = action()
        verification(res)
        self.texte = f"{texte} : OK"
        print(f"[cycle] {self.texte}  {res}")
        if pause:
            self._pause()                                               # pas à pas : attendre SUIVANT
        return res

    def _pause(self):
        """Pas à pas : après une étape confirmée, attendre le bouton SUIVANT (ou ARRÊT). Sans pas à pas : rien."""
        if not self.pas_a_pas:
            return
        self._suivant.clear()
        self.attente_suivant = True
        texte_ok = self.texte
        self.texte = f"{texte_ok} - PAS A PAS : appuyez sur SUIVANT"
        print(f"[cycle] pause : {self.texte}")
        try:
            while not self._suivant.wait(0.2):                          # attend SUIVANT, sans limite (opérateur)
                pass
        finally:
            self.attente_suivant = False
        if self._stop.is_set():
            raise CycleArrete()
        self.texte = texte_ok

    def _attendre_bouton(self, attente, texte):
        """Attente OBLIGATOIRE d'un bouton de l'opérateur (avec ou sans pas à pas). Renvoie le nom du bouton.
        attente = "manuel" → SERRER_BRANCHE, DESSERRER_BRANCHE ou OK_CYCLE. ARRÊT → CycleArrete."""
        self._choix = None
        self._choix_evt.clear()
        self.attente_operateur = attente                                # ces boutons deviennent actifs
        self.texte = texte
        print(f"[cycle] attente operateur ({attente}) : {texte}")
        try:
            while not self._choix_evt.wait(0.2):                        # sans limite : c'est l'opérateur
                pass
        finally:
            self.attente_operateur = None
        if self._stop.is_set():
            raise CycleArrete()
        print(f"[cycle] operateur : {self._choix}")
        return self._choix

    def _repere(self, ou):
        """Bouton REPÈRE : note la position actuelle du chariot. CAM1 → LAME → CAM2 donne les 2 distances."""
        pos = self.rpi.etat.get("position_mm")
        if pos is None or not self.rpi.etat.get("origine_faite"):
            raise ErreurValidation("origine a faire avant les reperes")
        self._reperes[ou] = pos
        if ou == "cam1":
            self._reperes.pop("lame", None)
            self.texte = (f"REPERE CAMERA 1 note a {pos:.2f} mm. Avancer (+10 / +1 mm) jusqu'a ce que le repere "
                          "soit SOUS la lame, puis REPERE LAME")
        elif ou == "lame":
            d = pos - self._reperes["cam1"]
            enregistrer_reglage("DECALAGE_CAM1_LAME_MM", d)
            zone = "" if pos >= ZONE_COUPE_MIN_MM else f" ATTENTION : lame a {pos:.1f} mm < zone de coupe RPi {ZONE_COUPE_MIN_MM} mm"
            self.texte = (f"DECALAGE CAMERA 1 -> LAME = {d:.2f} mm (enregistre).{zone} "
                          "Ensuite : avancer jusqu'a la camera 2, puis REPERE CAMERA 2")
        else:
            d = pos - self._reperes["lame"]
            enregistrer_reglage("DECALAGE_LAME_CAM2_MM", d)
            self.texte = f"DECALAGE LAME -> CAMERA 2 = {d:.2f} mm (enregistre). Mesures finies."
        print(f"[machine] {self.texte}")
        return {"position_mm": pos}

    _serre_obligatoire = True                                          # début du cycle : SERRER avant OK (E13 sinon)

    @staticmethod
    def _analyse(active, enregistrer=False):
        """Analyse caméra 1 : seulement à la caméra 1 (rotation), enregistrement auto seulement après ANGLE OK."""
        serveur_ihm.ANALYSE["active"] = bool(active)
        serveur_ihm.ANALYSE["enregistrer"] = bool(active and enregistrer)
        print(f"[vision] analyse camera 1 : {'EN MARCHE' if active else 'ARRETEE'}"
              f"{' + enregistrement' if active and enregistrer else ''}")

    def _rotation_test(self):
        """ESSAI DE ROTATION AUTOMATIQUE (moteur 2), SANS vision : 26 × 10° (= 260°), chaque pas vérifié
        (l'angle renvoyé par la RPi doit avoir avancé de 10° ± ROTATION_TOLERANCE_DEG), puis RETOUR À 0° en un seul
        mouvement (même nombre de pas en sens inverse) et remise à zéro du compteur d'angle."""
        r = self.rpi
        depart = float(r.etat.get("angle_deg") or 0.0)
        precedent = depart

        def pas_verifie(res):                                           # contrôle RELATIF : pas de cumul d'arrondi
            nonlocal precedent
            a = res.get("angle_deg")
            if a is None or abs((a - precedent) - ROTATION_PAS_DEG) > ROTATION_TOLERANCE_DEG:
                raise ErreurValidation(f"rotation : angle {a} deg apres un pas de {ROTATION_PAS_DEG} deg depuis {precedent} deg")
            precedent = a
            return res

        for k in range(1, ROTATION_NB_PAS + 1):
            self._commande("rotation", f"Essai de rotation {k}/{ROTATION_NB_PAS} "
                                       f"({k * ROTATION_PAS_DEG:.0f} / {ROTATION_NB_PAS * ROTATION_PAS_DEG:.0f} deg)",
                           lambda: r.rotation_rel(ROTATION_PAS_DEG, stabilisation_s=STABILISATION_S), pas_verifie,
                           pause=False)
        retour = -(precedent - depart)                                  # exactement le chemin parcouru, en sens inverse
        self._commande("rotation", f"Retour a l'angle 0 ({retour:+.2f} deg)",
                       lambda: r.rotation_rel(retour, stabilisation_s=STABILISATION_S),
                       lambda res: self._verifier_angle(res, depart), pause=False)
        self._commande("zero", "Angle a zero", r.zero_rotation,
                       lambda res: self._verifier_egal(res, "angle_deg", 0.0), pause=False)

    def _valider_angle(self):
        """Essai de rotation automatique (26 × 10°, retour à 0°), puis UN bouton : VALIDER → la suite (Tesnim 16/12)."""
        self._rotation_test()
        self._attendre_bouton("angle", f"Essai de rotation fini ({ROTATION_NB_PAS} x {ROTATION_PAS_DEG:.0f} deg), "
                                       "branche revenue a 0 deg. VALIDER pour continuer")
        print("[cycle] rotation validee par l'operateur")

    def _mesurer_lame(self, pos_noeud):
        """1re fois (DECALAGE_CAM1_LAME_MM jamais mesuré) : le nœud est au milieu de la caméra 1 ; l'opérateur l'amène
        SOUS la lame (+/-10, +/-1 mm) puis LAME ICI → distance caméra → lame enregistrée (reglages_machine.json)."""
        r = self.rpi
        while True:
            choix = self._attendre_bouton("lame", "Distance camera -> lame pas encore mesuree (1 seule fois) : amener le "
                                                  "MILIEU DU NOEUD juste SOUS la lame (+10 / +1 / -1 / -10 mm), puis LAME ICI")
            if choix == "LAME_ICI":
                d = round(r.etat.get("position_mm") - pos_noeud, 3)
                if d <= 0:
                    self._erreur("PC", "LAME", f"distance {d:.2f} mm : la lame doit etre plus loin que la camera 1")
                    continue
                enregistrer_reglage("DECALAGE_CAM1_LAME_MM", d)
                self.texte = f"Distance camera 1 -> lame = {d:.2f} mm (mesuree et enregistree)"
                print(f"[cycle] {self.texte}")
                return d
            pas = PAS_LAME_BOUTONS[choix]
            self._commande("vers_lame", f"Translation {pas:+.0f} mm", lambda: r.translation_rel(pas), lambda res: res,
                           pause=False)

    def _mesure_noeud(self, apres):
        """Attend une mesure caméra 1 STABLE avec le point rouge (milieu du nœud) et la périgée. Écarts en mm."""
        v = self._attendre_vision(lambda v: v["ok"] and v["stable"] and v["rouge_x"] is not None
                                  and v["perigee_x"] is not None and v["largeur"], ATTENTE_VISION_NOEUD_S, apres)
        if v is None:
            raise ErreurValidation(f"camera 1 : pas de noeud (point rouge) ni de perigee stables en {ATTENTE_VISION_NOEUD_S:.0f} s "
                                   "(branche dans le champ ? eclairage ? POS_CAMERA1_MM ?)")
        if not v["mm_par_px"]:
            raise ErreurValidation("camera 1 non calibree (touche c) : alignement en mm impossible")
        k, centre = v["mm_par_px"], v["largeur"] / 2.0
        rouge_mm = SENS_IMAGE_X * (v["rouge_x"] - centre) * k          # point rouge / milieu du cadre (repère machine)
        perigee_mm = SENS_IMAGE_X * (v["perigee_x"] - v["rouge_x"]) * k   # périgée / point rouge (repère machine)
        return v, rouge_mm, perigee_mm

    def _corriger(self, ecart):
        """Une translation qui amène le point rouge au milieu du cadre (écart en mm, repère machine)."""
        r = self.rpi
        depart = r.etat.get("position_mm")
        cible = round(depart - ecart, 3)
        bas, haut = self._limites()
        if not bas <= cible <= haut:
            raise ErreurValidation(f"alignement : il faudrait aller a {cible:.2f} mm, hors course ({bas:.1f} a {haut:.1f} mm) : "
                                   f"POS_CAMERA1_MM ({POS_CAMERA1_MM} mm) ou position de la branche dans le mandrin")
        self._commande("alignement", f"Alignement : point rouge a {ecart:+.2f} mm du milieu",
                       lambda: r.translation_abs(cible, stabilisation_s=STABILISATION_S),
                       lambda res: self._verifier_position(res, cible), pause=False)

    def _limites(self):
        """Course utilisable de la translation : [1,0 ; course − 1,0] mm (limites de la RPi)."""
        course = self.rpi.etat.get("course_mm") or 268.6
        return 1.0, course - 1.0

    def _aligner_noeud(self):
        """Amène le POINT ROUGE au MILIEU du cadre 50 × 50 mm de la caméra 1 : UNE mesure, UNE correction de
        translation, puis on passe à la suite (Tesnim 16/12). L'écart nœud → périgée vient de cette même mesure
        (il ne dépend pas de la translation)."""
        r = self.rpi
        self._etape("noeud", "Recherche du milieu du noeud (point rouge), camera 1")
        v, ecart, perigee_mm = self._mesure_noeud(time.time())
        if abs(ecart) > CADRE_CAMERA1_MM / 2:
            raise ErreurValidation(f"point rouge a {ecart:+.1f} mm du milieu : hors du cadre {CADRE_CAMERA1_MM:.0f} x "
                                   f"{CADRE_CAMERA1_MM:.0f} mm (POS_CAMERA1_MM ?)")
        if abs(ecart) > TOLERANCE_ALIGNEMENT_MM:                        # UNE correction
            self._corriger(ecart)
            # CONTRÔLE (une image, aucun mouvement) : si le point rouge s'est ÉLOIGNÉ, le sens de l'image est faux.
            avant = ecart
            v, ecart, perigee_mm = self._mesure_noeud(time.time())
            if abs(ecart) > abs(avant) + 0.5:
                global SENS_IMAGE_X
                SENS_IMAGE_X = -SENS_IMAGE_X
                enregistrer_reglage("SENS_IMAGE_X", SENS_IMAGE_X)
                if "DECALAGE_CAM1_LAME_MM" in MESURES_FAITES:          # mesurée avec un nœud mal centré : fausse
                    oublier_reglage("DECALAGE_CAM1_LAME_MM")
                self._erreur("PC", "SENS_IMAGE", f"sens de l'image faux : corrige ({SENS_IMAGE_X:+.0f}, enregistre), "
                                                 "distance camera -> lame a remesurer (LAME ICI)")
                v, ecart, perigee_mm = self._mesure_noeud(time.time())   # même image, bon sens
                self._corriger(ecart)                                   # la correction dans le bon sens
                v, ecart, perigee_mm = self._mesure_noeud(time.time())
        pos = r.etat.get("position_mm")
        if "DECALAGE_CAM1_LAME_MM" not in MESURES_FAITES:              # jamais mesurée : on la mesure maintenant (1 fois)
            self._mesurer_lame(pos)
        # Le milieu du cadre arrive sous la lame après +DECALAGE_CAM1_LAME_MM. La périgée est à perigee_mm du point
        # rouge (+ = du côté de la lame) : il lui faut perigee_mm de MOINS pour arriver sous la lame.
        pos_coupe = round(pos + DECALAGE_CAM1_LAME_MM - perigee_mm, 3)
        self.alignement = {"position_noeud_mm": pos, "ecart_corrige_mm": round(ecart, 3),
                           "noeud_perigee_mm": round(perigee_mm, 3), "position_coupe_mm": pos_coupe}
        self.detection = {"position_coupe_mm": pos_coupe, "ecart_mm": round(ecart, 3), "categorie": v["categorie"],
                          "grand_D": v["grand_D"], "petit_D": v["petit_D"], "surface": v["surface"]}
        self.texte = (f"Noeud aligne a {pos:.2f} mm (ecart {ecart:+.2f} mm) ; noeud -> perigee {perigee_mm:+.2f} mm ; "
                      f"coupe a {pos:.2f} + {DECALAGE_CAM1_LAME_MM:.2f} - ({perigee_mm:+.2f}) = {pos_coupe:.2f} mm")
        print(f"[cycle] {self.texte}")
        self._pause()                                                   # pas à pas : regarder le calcul
        return pos_coupe

    def _mandrin_manuel(self, texte):
        """Attente OBLIGATOIRE (avec ou sans pas à pas) : boutons SERRER / DESSERRER (autant de fois que voulu),
        puis OK. Chaque appui = UN ordre à la RPi (5 ou 6), attendu jusqu'au DONE. Pas de contrôle « serre » / « desserre »
        attendu : c'est l'opérateur qui voit le mandrin (sens inversé selon le lancement, Tesnim 16/12)."""
        r = self.rpi
        while True:
            choix = self._attendre_bouton("manuel", texte)
            if choix == "OK_CYCLE":
                m = r.etat.get("mandrin")
                if self._serre_obligatoire and m != "serre":
                    # La RPi refuse la COUPE si, pour ELLE, le mandrin n'est pas serré (E13) : on ne part pas pour rien.
                    texte = (f"OK refuse : pour la RPi le mandrin est '{m}'. Appuyer sur SERRER (meme s'il est deja "
                             "ferme), verifier la branche, puis OK")
                    self._erreur("PC", "MANDRIN", texte)
                    continue
                print(f"[cycle] OK operateur, mandrin (selon la RPi) : {m}")
                return
            ordre = r.mandrin_serrer if choix == "SERRER_BRANCHE" else r.mandrin_desserrer
            self._commande("mandrin", "Mandrin : " + ("SERRER" if choix == "SERRER_BRANCHE" else "DESSERRER"),
                           ordre, lambda res: res, pause=False)

    # ------------------------------------------------------------------ cycle d'une branche
    def _etape(self, nom, texte):
        if self._stop.is_set():
            raise CycleArrete()
        self.etape, self.texte = nom, texte
        print(f"[cycle] {texte}")

    def _cycle(self):
        debut = time.time()
        if self.rpi is not None:
            self._analyse(False)                                        # analyse seulement après VALIDER ANGLE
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
                self.etape, self.texte = "erreur", f"Cycle arrete a l'etape {self.etape} ({e.code})"
                self._erreur("RPi", e.code, e.texte)
        except ErreurLiaison as e:
            self.etape, self.texte = "erreur", f"Liaison RPi perdue a l'etape {self.etape}"
            self._erreur("liaison", "LIAISON", str(e))
        except ErreurValidation as e:
            self.etape, self.texte = "erreur", f"Resultat refuse a l'etape {self.etape}"
            self._erreur("PC", "VALIDATION", str(e))
        except Exception as e:
            self.etape, self.texte = "erreur", "Erreur du programme PC"
            self._erreur("PC", type(e).__name__, str(e))
        finally:
            if self.rpi is not None:
                self._analyse(False)                                    # ARRÊT / erreur : l'analyse s'arrête aussi

    @staticmethod
    def _verifier_angle(res, attendu):
        a = res.get("angle_deg")
        if a is None or abs(a - attendu) > ROTATION_TOLERANCE_DEG:
            raise ErreurValidation(f"angle renvoyé {a} ° au lieu de {attendu:.2f} °")
        return res

    def _detection_position_coupe(self, pos_cam1, apres):
        """DÉTECTION (vision PC) : position de coupe en mm + catégorie, diamètres, surface. Vérifiée avant la suite."""
        self._etape("detection", "Detection de la position de coupe (camera 1)")
        v = self._attendre_vision(lambda v: v["ok"] and v["stable"] and v["coupe_x"] is not None
                                  and v["largeur"], ATTENTE_VISION_S, apres)
        if v is None:
            raise ErreurValidation("camera 1 : pas de mesure stable avec ligne de coupe en "
                                   f"{ATTENTE_VISION_S:.0f} s (branche, eclairage, POS_CAMERA1_MM ?)")
        if not v["mm_par_px"]:
            raise ErreurValidation("camera 1 non calibree (touche c) : position de coupe impossible en mm")
        ecart_mm = SENS_IMAGE_X * (v["coupe_x"] - v["largeur"] / 2.0) * v["mm_par_px"]
        d = {"position_coupe_mm": round(pos_cam1 + DECALAGE_CAM1_LAME_MM + ecart_mm, 3),   # [BANC] signes à vérifier
             "ecart_mm": round(ecart_mm, 3), "categorie": v["categorie"],
             "grand_D": v["grand_D"], "petit_D": v["petit_D"], "surface": v["surface"]}
        course = self.rpi.etat.get("course_mm")
        if course is not None and not 0.0 <= d["position_coupe_mm"] <= course:
            raise ErreurValidation(f"position de coupe {d['position_coupe_mm']} mm hors course (0 a {course} mm)")
        self.detection = d
        self.texte = "Detection OK : " + self._texte_detection(d)
        print(f"[cycle] {self.texte}")
        self._pause()                                                   # pas à pas : regarder la détection
        return d

    def _une_branche(self):
        r = self.rpi
        # 1. DÉPART : ORIGINE (le chariot va au galet d'origine = chargement). Le mandrin n'est PAS touché :
        #    son sens dépend de l'état au lancement (Tesnim 16/12) → c'est l'opérateur qui serre / desserre.
        self._commande("origine", "Prise d'origine", r.origine, self._verifier_origine, pause=False)
        self._commande("chargement", "Position de chargement", lambda: r.translation_abs(POS_CHARGEMENT_MM),
                       lambda res: self._verifier_position(res, POS_CHARGEMENT_MM), pause=False)
        # 2. mandrin à la main (SERRER / DESSERRER), puis OK → la suite.
        self._mandrin_manuel("Poser la branche : SERRER / DESSERRER a la main, puis OK quand la branche est bien tenue")
        # 3. la suite : rotation à zéro, caméra 1, analyse en rotation, détection, coupe, caméra 2, retour.
        self._commande("zero", "Angle a zero", r.zero_rotation,
                       lambda res: self._verifier_egal(res, "angle_deg", 0.0))
        res = self._commande("camera1", "Translation vers la camera 1",
                             lambda: r.translation_abs(POS_CAMERA1_MM, stabilisation_s=STABILISATION_S),
                             lambda res: self._verifier_position(res, POS_CAMERA1_MM))
        # 4. essai de rotation AUTO 26 × 10° (sans vision) → retour à 0° → bouton VALIDER.
        self._valider_angle()
        # 5. SEULEMENT après VALIDER : l'analyse caméra 1 démarre (détection + enregistrement de la branche).
        cmp_avant = (self._vue or {}).get("cmp_branche")
        self._analyse(True, enregistrer=True)
        t_done = time.time()
        # 5. point rouge au milieu du cadre (translation), nœud → périgée, + décalage caméra → lame = position de coupe.
        pos_coupe = self._aligner_noeud()
        bas, haut = self._limites()
        if pos_coupe > haut:                                            # hors course (Tesnim 16/12) : coupe au BOUT de la course
            manque = round(pos_coupe - haut, 3)
            print(f"[cycle] coupe calculee a {pos_coupe:.2f} mm, hors course : coupe au bout de la course {haut:.2f} mm "
                  f"(soit {manque:.2f} mm du cote du noeud par rapport a la perigee)")
            self._erreur("PC", "BOUT_DE_COURSE", f"coupe calculee {pos_coupe:.2f} mm > course : coupe faite a {haut:.2f} mm, "
                                                 f"{manque:.2f} mm avant la perigee (cote noeud)")
            if self.alignement is not None:
                self.alignement.update(position_coupe_calculee_mm=pos_coupe, ecart_bout_de_course_mm=manque)
            pos_coupe = round(haut, 3)
            if self.detection is not None:
                self.detection["position_coupe_mm"] = pos_coupe
        if pos_coupe < ZONE_COUPE_MIN_MM:                               # la RPi refuserait la coupe (E15) : on le dit tout de suite
            raise ErreurValidation(f"coupe calculee a {pos_coupe:.2f} mm, avant la zone de coupe de la RPi "
                                   f"({ZONE_COUPE_MIN_MM} mm, capteur intermediaire) : distance camera -> lame "
                                   f"{DECALAGE_CAM1_LAME_MM} mm, a refaire (MAINTENANCE : REPERE CAM 1 puis REPERE LAME)")
        self._commande("vers_lame", f"Translation vers la lame ({pos_coupe:.2f} mm)",
                       lambda: r.translation_abs(pos_coupe, stabilisation_s=STABILISATION_S),
                       lambda res: self._verifier_position(res, pos_coupe))
        self._commande("coupe", "Coupe", r.coupe, lambda res: self._verifier_egal(res, "lame", "haute"))
        pos_cam2 = min(pos_coupe + DECALAGE_LAME_CAM2_MM, haut)        # jamais au-delà de la course (E11)
        self._commande("camera2", "Translation vers la camera 2",
                       lambda: r.translation_abs(pos_cam2, stabilisation_s=STABILISATION_S),
                       lambda res: self._verifier_position(res, pos_cam2))
        self._etape("mesure2", "Mesure de la face coupee (camera 2)")
        v2 = self._attendre_vision(lambda v: v["cmp_branche"] is not None and v["cmp_branche"] != cmp_avant,
                                   ATTENTE_CAM2_S, t_done)
        if v2 is None:
            if CAM2_OBLIGATOIRE:
                raise ErreurValidation("camera 2 : pas de comparaison (camera absente ou face non vue)")
            self._erreur("vision", "CAM2", "pas de comparaison camera 2 (camera absente ou face non vue)")
        else:
            self.texte = f"Comparaison : cam 1 {v2['cat1']} / cam 2 {v2['cat2']} : {v2['cmp_verdict']}"
            print(f"[cycle] {self.texte}")
        self._pause()                                                   # pas à pas : regarder la comparaison
        self._commande("retour", "Retour au chargement", lambda: r.translation_abs(POS_CHARGEMENT_MM),
                       lambda res: self._verifier_position(res, POS_CHARGEMENT_MM))
        self._analyse(False)                                            # branche finie : plus d'analyse ni d'enregistrement
        self._serre_obligatoire = False                                 # fin du cycle : retirer la branche, OK libre
        try:
            self._mandrin_manuel("Retirer la branche : SERRER / DESSERRER a la main, puis OK pour finir le cycle")
        finally:
            self._serre_obligatoire = True


def _borner(valeur, maxi):
    v = float(valeur or 0.0)
    return max(-maxi, min(maxi, v))                                     # jamais plus que le pas manuel autorisé


def surveiller_liaison(rpi):
    """Connecte la RPi et la reconnecte toute seule si la liaison tombe (même session, protocole § 6.3)."""
    deja_dit = False
    while True:
        if not rpi.connecte:
            try:
                rpi.connecter()
                print(f"[rpi] CONNECTEE {rpi.ip}:{rpi.port}, mode {rpi.etat.get('mode')}, "
                      f"origine {'faite' if rpi.etat.get('origine_faite') else 'a faire'}")
                deja_dit = False
            except (OSError, ErreurLiaison, ErreurRPi) as e:
                if not deja_dit:
                    print(f"[rpi] injoignable ({rpi.ip}:{rpi.port}) : {e} - nouvel essai toutes les 2 s")
                    deja_dit = True
                time.sleep(2.0)
                continue
        time.sleep(0.5)


def main():
    charger_reglages()                                                  # distances mesurées (boutons REPÈRE)
    argv = sys.argv[1:]
    sans_rpi = "--sans-rpi" in argv                                     # nos options, retirées avant la vision
    ip = rpi_v1.RPI_IP
    if "--rpi" in argv[:-1]:
        ip = argv[argv.index("--rpi") + 1]
        del argv[argv.index("--rpi"):argv.index("--rpi") + 2]
    argv = [a for a in argv if a != "--sans-rpi"]

    rpi = None if sans_rpi else ClientRPi(ip, rpi_v1.RPI_PORT)
    serveur_ihm.ANALYSE["active"] = sans_rpi                            # avec la machine : analyse seulement après VALIDER ANGLE
    serveur_ihm.MACHINE = Machine(rpi)                                  # le serveur IHM connaît la machine
    if rpi is not None:
        threading.Thread(target=surveiller_liaison, args=(rpi,), name="rpi-liaison", daemon=True).start()
    print("Touches machine (clavier du C# en ADMIN) : d depart, x ARRET, h origine, m serrer, n desserrer, "
          "z zero rotation, e acquitter, w/b +-1 mm, t/y +-10 deg, l pas a pas (bouton SUIVANT dans l'IHM)")

    os.chdir(DOSSIER)                                                   # csv/, sessions/, calibration.json ici
    sys.argv = [os.path.join(DOSSIER, "profil_coupe_0p01mm.py")] + argv  # la vision lit ses options ici
    import profil_coupe_0p01mm                                          # vision (copie de classification_diametre)
    try:
        profil_coupe_0p01mm.main()                                      # boucle caméra jusqu'à q
    finally:
        if rpi is not None:
            rpi.fermer()                                                # plus de PING : la RPi s'arrête (E24)


if __name__ == "__main__":
    main()
