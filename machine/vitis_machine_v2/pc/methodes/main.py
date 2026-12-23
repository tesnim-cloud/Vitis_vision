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
    DÉPART : ORIGINE (chariot au chargement) → MANDRIN À LA MAIN : SERRER / DESSERRER, puis OK
    → ZÉRO ROTATION → TRANSLATION vers caméra 1 → bouton ANGLE → BALAYAGE DU BOURGEON : 36 photos caméra 1 × 10°
    (angle_bourgeon.py) → rotation : bourgeon face au vérin, angle remis à 0 → VALIDER → analyse caméra 1 (détection + enregistrement) → POINT ROUGE au milieu du cadre 100 × 100 mm
      (UNE translation, sans autre contrôle) → coupe = position + 120 mm + distance point rouge → périgée
    → si HORS COURSE : OUI = coupe au bout de la course / NON = retour origine + desserrage
    → TRANSLATION vers la lame → bouton COUPE → COUPE → on RESTE là : analyse caméra 2 → « Analyse terminée » → TERMINÉ
    → retour à l'origine → desserrage.
    """

import json                     # reglages_machine.json (distances mesurées avec les boutons REPÈRE)
import os                       # dossier du programme
import sys                      # options de lancement
import threading                # fil du cycle, fil de la liaison RPi, fils des commandes manuelles
import time                     # délais d'attente de la vision

import cv2                      # petite image de chaque photo du balayage du bourgeon

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)     # rpi_v1, serveur_ihm, profil_coupe_0p01mm, classification : tous dans methodes/

import rpi_v1                   # protocole RPi v1 (client)
from rpi_v1 import ClientRPi, ErreurRPi, ErreurLiaison
import serveur_ihm              # LE MÊME module que celui utilisé par la vision (un seul serveur IHM)
import angle_bourgeon as AB     # étape ANGLE : où est le bourgeon (mesure + meilleur angle), Tesnim 21/12

# =====================================================================================================
# RÉGLAGES MACHINE (repère de la RPi : mm, 0 = fin de course d'origine)       [BANC] = à mesurer au banc
# =====================================================================================================
POS_CHARGEMENT_MM = 1.0         # chargement = à l'origine (Tesnim 16/12 : DÉPART fait l'origine, branche posée là) ; 1,0 = limite basse RPi
POS_CAMERA1_MM = 1.0           # [BANC] zone caméra 1 (Tesnim 16/12 : 10 mm)
DECALAGE_CAM1_LAME_MM = 260.0   # centre de l'image caméra 1 → point de coupe de la lame (Tesnim 16/12 : 120 mm, valeur FIXE)
ZONE_COUPE_MIN_MM = 135.8       # information seulement : la règle E15 est désactivée dans la copie RPi (ZONE_COUPE_LIMITEE = False)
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
# DECALAGE_CAM1_LAME_MM n'est PAS relu du fichier : c'est la valeur fixe de 120 mm (Tesnim 16/12).
REGLAGES_MESURABLES = ("POS_CAMERA1_MM", "DECALAGE_LAME_CAM2_MM", "SENS_IMAGE_X")

# ALIGNEMENT DU NŒUD (Tesnim 16/12) : après VALIDER ANGLE, le POINT ROUGE (milieu du nœud) est amené au MILIEU
# du cadre de la caméra 1 par le moteur de translation, puis coupe = position + DECALAGE_CAM1_LAME_MM + (nœud → périgée).
CADRE_CAMERA1_MM = 150.0        # cadre de 150 × 150 mm (Tesnim 23/12) centré sur l'image caméra 1 : le point rouge doit y être
TOLERANCE_ALIGNEMENT_MM = 0.10  # écart sous cette valeur : pas de translation (sinon UNE translation, sans autre contrôle)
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

# ÉTAPE ANGLE (moteur 2) devant la caméra 1 : 1 tour de 10° en 10°, photo à chaque pas, bourgeon cherché (Tesnim 21/12)
ROTATION_PAS_DEG = 10.0         # pas du balayage du bourgeon (étape ANGLE)
ROTATION_NB_PAS = 36            # 36 photos × 10° = 1 tour complet (0, 10 … 350°) : le bourgeon peut être n'importe où
PHOTO_APRES_S = 0.15            # photo caméra 1 prise au moins 0,15 s après la fin de chaque pas (branche immobile)
ATTENTE_IMAGE_S = 3.0           # temps max pour recevoir cette photo de la vision
ROTATION_TOLERANCE_DEG = 0.1    # écart max angle demandé / angle renvoyé (arrondi des pas : ~0,0125° par ordre)


# Boutons de l'opérateur pendant le cycle (Tesnim 16/12) : actifs seulement quand le cycle les attend.
# Mandrin MANUEL (Tesnim 16/12) : l'opérateur serre / desserre lui-même autant qu'il veut, puis OK : le cycle continue.
BOUTONS_OPERATEUR_ATTENTE = {"manuel": ("SERRER_BRANCHE", "DESSERRER_BRANCHE", "OK_CYCLE"),
                             # branche devant la caméra 1 : l'opérateur lance l'essai de rotation (bouton ANGLE, Tesnim 21/12)
                             "angle_depart": ("ANGLE",),
                             # rotation : balayage du bourgeon (36 × 10°) + rotation face au vérin, puis l'opérateur VALIDE
                             # puis VALIDER (la suite) ou ANGLE encore (REFAIRE le balayage, Tesnim 23/12)
                             "angle": ("ANGLE_OK", "ANGLE"),
                             # balayage raté (pas d'image caméra 1…) : ANGLE pour le refaire (Tesnim 23/12)
                             "angle_erreur": ("ANGLE",),
                             # coupe calculée au-delà de la course : couper au bout de la course, ou non (retour origine)
                             "hors_course": ("COUPER_BOUT", "ANNULER_COUPE"),
                             # branche à la position de coupe : l'opérateur donne l'ordre de couper (bouton COUPE, 21/12)
                             "coupe": ("COUPE_OK",),
                             # après la coupe et l'analyse caméra 2 : TERMINÉ → retour à l'origine, puis desserrage
                             "fin": ("TERMINE",),
                             # après ARRÊT ou un problème (nœud pas trouvé, image floue, défaut RPi…) : l'opérateur
                             # corrige (branche, éclairage, exposition, SERRER / DESSERRER, ±mm, ±°), puis REPRENDRE =
                             # l'étape arrêtée est REFAITE ; ABANDONNER = retour à l'origine + desserrage (Tesnim 23/12)
                             "reprise": ("REPRENDRE", "ABANDONNER")}
BOUTONS_OPERATEUR = {b for t in BOUTONS_OPERATEUR_ATTENTE.values() for b in t}


def COTE_VOULU_TXT():
    """« en haut » / « en bas » : côté de l'image où le bourgeon doit dépasser (angle_bourgeon.COTE_VOULU)."""
    return "en haut" if AB.COTE_VOULU == "haut" else "en bas"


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
        self.branche = 0                                # n° de la branche EN COURS (+1 à chaque DÉPART, Tesnim 23/12)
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
            "enregistree": bool((d.get("registre") or {}).get("deja")),  # branche déjà enregistrée (ligne CSV faite)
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
        if self.attente_operateur == "reprise" and e.get("mode") == "PRET":   # cycle en pause : corriger à la main
            actifs += ["SERRER", "DESSERRER", "ZERO_ROTATION", "JOG_ROTATION"]
            if e.get("origine_faite"):
                actifs.append("JOG_TRANSLATION")
            return actifs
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
                "cycle_en_cours": self.cycle_en_cours(), "n_branches": self.n_branches, "branche": self.branche,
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
            d = pos - self._reperes["cam1"]                             # information : la valeur utilisée reste 120 mm fixe
            zone = ""
            self.texte = (f"Mesure CAMERA 1 -> LAME = {d:.2f} mm (information ; valeur utilisee : {DECALAGE_CAM1_LAME_MM} mm).{zone} "
                          "Ensuite : avancer jusqu'a la camera 2, puis REPERE CAMERA 2")
        else:
            d = pos - self._reperes["lame"]
            enregistrer_reglage("DECALAGE_LAME_CAM2_MM", d)
            self.texte = f"DECALAGE LAME -> CAMERA 2 = {d:.2f} mm (enregistre). Mesures finies."
        print(f"[machine] {self.texte}")
        return {"position_mm": pos}

    _serre_obligatoire = True                                          # début du cycle : SERRER avant OK (E13 sinon)

    @staticmethod
    def _analyse(active, enregistrer=False, cam2=False, figer=False):
        """Analyse caméra 1 (après VALIDER), enregistrement auto, et caméra 2 (seulement après la coupe).
        figer (Tesnim 23/12) : caméra 1 ARRÊTÉE après la détection, l'écran garde l'image + les mesures de la détection.
        cam2 ne dépend plus de la caméra 1 : la face coupée est analysée même caméra 1 arrêtée."""
        serveur_ihm.ANALYSE["active"] = bool(active)
        serveur_ihm.ANALYSE["enregistrer"] = bool(active and enregistrer)
        serveur_ihm.ANALYSE["cam2"] = bool(cam2)
        serveur_ihm.ANALYSE["figer"] = bool(figer and not active)
        print(f"[vision] analyse camera 1 : {'EN MARCHE' if active else 'FIGEE (resultat de la detection)' if figer else 'ARRETEE'}"
              f"{' + enregistrement' if active and enregistrer else ''}{' ; camera 2 EN MARCHE' if cam2 else ''}")

    def _image_cam1(self, apres, delai=ATTENTE_IMAGE_S):
        """Image BRUTE de la caméra 1 prise après « apres » (posée par la vision dans serveur_ihm.IMAGE_CAM1), ou None."""
        fin = time.time() + delai
        while time.time() < fin:
            if self._stop.is_set():
                raise CycleArrete()
            t_img, img = getattr(serveur_ihm, "IMAGE_CAM1", (0.0, None))       # (heure, image) de la dernière image
            if img is not None and t_img > apres:
                return img
            time.sleep(0.02)
        return None

    def _balayage_bourgeon(self):
        """
        ÉTAPE ANGLE (Tesnim 21/12, code du test 00rotation_test) : le MOTEUR de rotation fait un tour de 10° en 10°
        (chaque pas vérifié : +10° ± ROTATION_TOLERANCE_DEG), la caméra 1 prend UNE photo à chaque angle
        (0, 10 … 350°), angle_bourgeon.py trouve où le bourgeon dépasse le plus (COTE_VOULU), puis la branche est
        tournée (plus court chemin) jusqu'à la CIBLE = meilleur angle + OFFSET_VERIN_DEG (bourgeon face au vérin),
        et le compteur d'angle est remis à 0 (0° = bourgeon face au vérin). Résultats dans angle/<date>/.
        Bourgeon pas trouvé : retour à l'angle de départ. Renvoie le texte à montrer à l'opérateur.
        """
        r = self.rpi
        depart = float(r.etat.get("angle_deg") or 0.0)
        precedent = depart
        res = []                                                        # [(angle, petite image, mesure)]

        def verifie(attendu):                                           # contrôle RELATIF d'un mouvement de rotation
            def f(rep):
                nonlocal precedent
                a = rep.get("angle_deg")
                if a is None or abs((a - precedent) - attendu) > ROTATION_TOLERANCE_DEG:
                    raise ErreurValidation(f"rotation : angle {a} deg apres {attendu:+.2f} deg depuis {precedent} deg")
                precedent = a
                return rep
            return f

        def photo(angle):                                               # 1 photo caméra 1 + mesure du bourgeon
            img = self._image_cam1(time.time() + PHOTO_APRES_S)
            if img is None:
                raise ErreurValidation(f"camera 1 : pas d'image en {ATTENTE_IMAGE_S:.0f} s pendant le balayage (angle {angle:.0f} deg)")
            m = AB.mesurer_branche(img)
            petite = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)   # pour l'image du résultat
            res.append((angle, petite, m))
            self.texte = (f"Balayage du bourgeon : {angle:.0f} / {(ROTATION_NB_PAS - 1) * ROTATION_PAS_DEG:.0f} deg · "
                          f"depasse {COTE_VOULU_TXT()} {m.get('dep_haut_px' if AB.COTE_VOULU == 'haut' else 'dep_bas_px', 0):.1f} px")

        self._etape("angle", "Balayage du bourgeon (camera 1 + rotation)")
        photo(0.0)
        for k in range(1, ROTATION_NB_PAS):                             # 35 pas de 10° : photos à 10, 20 … 350°
            self._commande("rotation", f"Balayage {k}/{ROTATION_NB_PAS - 1} ({k * ROTATION_PAS_DEG:.0f} deg)",
                           lambda: r.rotation_rel(ROTATION_PAS_DEG, stabilisation_s=STABILISATION_S),
                           verifie(ROTATION_PAS_DEG), pause=False)
            photo(k * ROTATION_PAS_DEG)
        parcouru = precedent - depart                                   # ≈ 350°
        dossier = os.path.join(DOSSIER, AB.DOSSIER_SORTIE, time.strftime("%Y-%m-%d_%H-%M-%S"))
        try:
            meilleur, _, _ = AB.trouver_meilleur_angle(res)
        except RuntimeError as e:                                       # bourgeon pas vu : retour au départ
            meilleur, probleme = None, str(e)
        if meilleur is None:
            self._commande("rotation", f"Retour a l'angle de depart ({-parcouru:+.2f} deg)",
                           lambda: r.rotation_rel(-parcouru, stabilisation_s=STABILISATION_S),
                           verifie(-parcouru), pause=False)
            texte = f"BOURGEON NON TROUVE ({probleme}) : branche revenue a l'angle de depart"
        else:
            cible = (meilleur + AB.OFFSET_VERIN_DEG) % 360.0            # bourgeon face au vérin
            delta = round(((cible - parcouru + 180.0) % 360.0) - 180.0, 3)   # plus court chemin depuis la position actuelle
            self._commande("rotation", f"Bourgeon a {meilleur:.1f} deg -> rotation vers {cible:.1f} deg ({delta:+.2f} deg)",
                           lambda: r.rotation_rel(delta, stabilisation_s=STABILISATION_S),
                           verifie(delta), pause=False)
            texte = (f"Bourgeon trouve a {meilleur:.1f} deg (depasse {COTE_VOULU_TXT()}), branche tournee face au verin "
                     f"(offset {AB.OFFSET_VERIN_DEG:+.1f} deg)")
        self._commande("zero", "Angle a zero", r.zero_rotation,
                       lambda rep: self._verifier_egal(rep, "angle_deg", 0.0), pause=False)
        try:                                                            # un souci d'écriture n'arrête pas le cycle
            AB.sauvegarder(res, meilleur, None if meilleur is None else (meilleur + AB.OFFSET_VERIN_DEG) % 360.0, dossier)
            print(f"[cycle] balayage du bourgeon enregistre dans {dossier}")
        except Exception as e:
            print("[cycle] balayage non enregistre :", type(e).__name__, e)
        print(f"[cycle] {texte}")
        return texte

    def _valider_angle(self):
        """Bouton ANGLE → balayage du bourgeon (1 tour, photo tous les 10°) et rotation face au vérin, puis VALIDER
        → la suite (Tesnim 16/12 ; bouton ANGLE : 21/12 ; balayage avec la caméra : 21/12).
        REFAIRE (Tesnim 23/12) : après le balayage, ANGLE encore = nouveau balayage complet (autant de fois qu'il faut) ;
        balayage raté (pas d'image caméra 1, bourgeon mal vu) : le cycle ne s'arrête plus, ANGLE pour refaire."""
        self._attendre_bouton("angle_depart", f"Branche {self.branche} devant la camera 1 : ANGLE pour chercher le "
                                              f"bourgeon ({ROTATION_NB_PAS} photos x {ROTATION_PAS_DEG:.0f} deg)")
        essai = 0
        while True:
            essai += 1
            try:
                texte = self._balayage_bourgeon()
            except ErreurValidation as e:                               # souci caméra / mesure : on peut refaire
                if self._stop.is_set():
                    raise CycleArrete()
                print(f"[cycle] balayage {essai} rate : {e}")
                self._attendre_bouton("angle_erreur", f"Balayage rate ({e}). Verifier la branche / la camera 1, "
                                                      "puis ANGLE pour refaire")
                continue
            choix = self._attendre_bouton("angle", f"{texte} (essai {essai}). VALIDER pour continuer, "
                                                   "ou ANGLE pour refaire le balayage")
            if choix == "ANGLE_OK":
                break
            print(f"[cycle] angle refait a la demande de l'operateur (essai {essai + 1})")
        print("[cycle] angle valide par l'operateur")

    def _mesure_noeud(self, apres):
        """Attend une mesure caméra 1 STABLE avec le point rouge (milieu du nœud) et la périgée. Écarts en mm."""
        v = self._attendre_vision(lambda v: v["ok"] and v["stable"] and v["rouge_x"] is not None
                                  and v["perigee_x"] is not None and v["largeur"], ATTENTE_VISION_NOEUD_S, apres)
        if v is None:
            raise ErreurValidation(f"camera 1 : pas de noeud (point rouge) ni de point de coupe stables en {ATTENTE_VISION_NOEUD_S:.0f} s "
                                   "(branche dans le champ ? eclairage ? POS_CAMERA1_MM ?)")
        if not v["mm_par_px"]:
            raise ErreurValidation("camera 1 non calibree (touche c) : alignement en mm impossible")
        k, centre = v["mm_par_px"], v["largeur"] / 2.0
        rouge_mm = SENS_IMAGE_X * (v["rouge_x"] - centre) * k          # point rouge / milieu du cadre (repère machine)
        perigee_mm = SENS_IMAGE_X * (v["perigee_x"] - v["rouge_x"]) * k   # périgée / point rouge (repère machine)
        return v, rouge_mm, perigee_mm

    def _corriger(self, ecart):
        """UNE translation qui amène le point rouge au milieu du cadre (écart en mm, repère machine).
        Cible hors course (ex. 0,90 mm < 1,0 mm) : on va à la LIMITE (1,00 mm) au lieu de s'arrêter (Tesnim 16/12).
        Renvoie le RESTE : écart du point rouge au milieu APRÈS la translation (0 si la cible était dans la course)."""
        r = self.rpi
        depart = r.etat.get("position_mm")
        voulu = round(depart - ecart, 3)
        bas, haut = self._limites()
        cible = min(max(voulu, bas), haut)                              # bornée à la course de la RPi
        if cible != voulu:
            print(f"[cycle] alignement : {voulu:.2f} mm hors course -> {cible:.2f} mm (reste {cible - voulu:+.2f} mm, "
                  "compte dans le calcul de la coupe)")
        self._commande("alignement", f"Alignement : point rouge a {ecart:+.2f} mm du milieu",
                       lambda: r.translation_abs(cible, stabilisation_s=STABILISATION_S),
                       lambda res: self._verifier_position(res, cible), pause=False)
        return round(ecart + (cible - depart), 3)                      # point rouge / milieu après le mouvement

    def _limites(self):
        """Course utilisable de la translation : [1,0 ; course − 1,0] mm (limites de la RPi)."""
        course = self.rpi.etat.get("course_mm") or 268.6
        return 1.0, course - 1.0

    def _aligner_noeud(self):
        """Amène le POINT ROUGE au MILIEU du cadre 100 × 100 mm de la caméra 1 : UNE mesure, UNE translation, sans
        autre contrôle (Tesnim 16/12). La distance point rouge → périgée vient de cette même mesure (elle ne dépend
        pas de la translation). Déplacement vers la lame = 120 mm + distance point rouge → périgée."""
        r = self.rpi
        self._etape("noeud", "Recherche du milieu du noeud (point rouge), camera 1")
        v, ecart, perigee_mm = self._mesure_noeud(time.time())
        if abs(ecart) > CADRE_CAMERA1_MM / 2:
            raise ErreurValidation(f"point rouge a {ecart:+.1f} mm du milieu : hors du cadre {CADRE_CAMERA1_MM:.0f} x "
                                   f"{CADRE_CAMERA1_MM:.0f} mm (POS_CAMERA1_MM ?)")
        reste = ecart                                                   # écart point rouge / milieu sans translation
        if abs(ecart) > TOLERANCE_ALIGNEMENT_MM:                        # UNE translation, sans autre contrôle
            reste = self._corriger(ecart)
        pos = r.etat.get("position_mm")
        # Le milieu du cadre arrive au point de coupe de la lame après +120 mm. La périgée est à perigee_mm du point
        # rouge (négatif = côté mandrin, cas de Tesnim) : déplacement = 120 + |distance| = 120 − perigee_mm.
        # Un point à o mm du milieu (côté lame +) arrive sous la lame après 120 − o. Périgée : o = reste + perigee_mm.
        pos_coupe = round(pos + DECALAGE_CAM1_LAME_MM - reste - perigee_mm, 3)
        self.alignement = {"position_noeud_mm": pos, "ecart_corrige_mm": round(ecart, 3), "reste_mm": reste,
                           "noeud_perigee_mm": round(perigee_mm, 3), "position_coupe_mm": pos_coupe}
        self.detection = {"position_coupe_mm": pos_coupe, "ecart_mm": round(ecart, 3), "categorie": v["categorie"],
                          "grand_D": v["grand_D"], "petit_D": v["petit_D"], "surface": v["surface"]}
        self.texte = (f"Noeud a {pos:.2f} mm (ecart {ecart:+.2f} mm, reste {reste:+.2f} mm) ; noeud -> point de coupe "
                      f"{perigee_mm:+.2f} mm ; coupe a {pos:.2f} + {DECALAGE_CAM1_LAME_MM:.2f} - ({reste:+.2f}) "
                      f"- ({perigee_mm:+.2f}) = {pos_coupe:.2f} mm")
        print(f"[cycle] {self.texte}")
        self._pause()                                                   # pas à pas : regarder le calcul
        return pos_coupe

    def _fin_de_branche(self, texte):
        """Retour à l'origine (position de chargement), PUIS desserrage du mandrin (Tesnim 16/12)."""
        r = self.rpi
        # Tesnim 23/12 : les MESURES RESTENT à l'écran pendant le retour et le desserrage (caméras 1 et 2 figées,
        # plus aucun calcul) ; elles ne sont effacées qu'APRÈS le desserrage, pour la branche suivante.
        self._analyse(False, figer=True)
        self._commande("retour", texte, lambda: r.translation_abs(POS_CHARGEMENT_MM),
                       lambda res: self._verifier_position(res, POS_CHARGEMENT_MM), pause=False)
        self._commande("desserrage", "Desserrage du mandrin (branche a retirer)", r.mandrin_desserrer,
                       lambda res: self._verifier_egal(res, "mandrin", "desserre"), pause=False)
        # mandrin desserré = FIN de la branche (Tesnim 23/12) : la vision écrit le CSV de la session + les 2 images
        # (caméra 1, caméra 2), puis efface l'IHM pour la branche suivante.
        serveur_ihm.ANALYSE["fin"] = f"{self.branche}_{time.time():.0f}"
        self._analyse(False)                                            # plus rien de figé : écran vide
        self.detection, self.alignement = None, None                    # barre MACHINE : plus de « Détection : … »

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
        self.branche += 1                                                # NOUVELLE branche à chaque DÉPART (Tesnim 23/12),
                                                                         # même si la précédente a été arrêtée
        self.detection, self.alignement = None, None                     # rien de la branche d'avant
        serveur_ihm.ANALYSE["branche"] = f"{self.branche}_{debut:.0f}"   # n° neuf → la vision repart à zéro
        print(f"[cycle] ===== BRANCHE {self.branche} =====")
        if self.rpi is not None:
            self._analyse(False)                                        # analyse seulement après VALIDER ANGLE
        try:
            self._une_branche()
            self.n_branches += 1
            self._etape("fin", f"Branche {self.branche} terminee en {time.time() - debut:.0f} s")
        except CycleArrete:
            self.etape, self.texte = "arrete", f"Branche {self.branche} abandonnee"
        except Exception as e:                                          # bug du programme : on ne peut pas reprendre
            self.etape, self.texte = "erreur", "Erreur du programme PC"
            self._erreur("PC", type(e).__name__, str(e))
        finally:
            if self.rpi is not None:
                self._analyse(False)                                    # fin / abandon : l'analyse s'arrête aussi

    def _probleme(self, e):
        """Texte du problème qui a arrêté une étape (ARRÊT, défaut RPi, liaison, résultat refusé). None = bug."""
        if isinstance(e, CycleArrete) or (isinstance(e, ErreurRPi) and e.code == "E23"):
            return "ARRET demande"
        if isinstance(e, ErreurRPi):
            self._erreur("RPi", e.code, e.texte)
            return f"defaut RPi {e.code} : {e.texte}" + (" (ACQUITTER d'abord)" if self._etat_rpi().get("mode") == "DEFAUT" else "")
        if isinstance(e, ErreurLiaison):
            self._erreur("liaison", "LIAISON", str(e))
            return f"liaison RPi perdue ({e})"
        if isinstance(e, ErreurValidation):
            self._erreur("PC", "VALIDATION", str(e))
            return str(e)
        return None

    def _executer_etapes(self, etapes):
        """
        Exécute les ÉTAPES de la branche dans l'ordre (Tesnim 23/12). Si une étape est arrêtée (ARRÊT) ou échoue
        (nœud pas trouvé, image floue, défaut RPi, liaison…), le cycle NE s'arrête PAS : il attend l'opérateur.
          • pendant l'attente : SERRER / DESSERRER, ±mm, ±°, ZÉRO °, ACQUITTER, exposition / réglages vision ;
          • REPRENDRE  → la MÊME étape est refaite (pas de retour au début de la branche) ;
          • ABANDONNER → retour à l'origine + desserrage, la branche est finie ;
          • ARRÊT pendant l'attente → la branche est abandonnée sur place (rien ne bouge).
        Une étape renvoie "fin" pour terminer la branche avant la dernière étape (ex. coupe hors course annulée).
        """
        i = 0
        while i < len(etapes):
            nom, fonction = etapes[i]
            try:
                if fonction() == "fin":
                    return
                i += 1
                continue
            except Exception as e:                                      # ARRÊT, défaut, liaison, résultat refusé
                probleme = self._probleme(e)
                if probleme is None:
                    raise                                               # bug : _cycle l'affiche
            print(f"[cycle] etape '{nom}' interrompue : {probleme}")
            self._stop.clear()                                          # l'ARRÊT est pris : on peut repartir
            choix = self._attendre_bouton("reprise", f"Branche {self.branche}, etape '{nom}' arretee : {probleme}. "
                                                     "Corriger (branche, eclairage, exposition...), puis REPRENDRE "
                                                     "pour refaire cette etape, ou ABANDONNER")
            if choix == "ABANDONNER":
                print(f"[cycle] branche {self.branche} abandonnee a l'etape '{nom}'")
                self.erreur = None
                self._stop.clear()
                try:
                    self._fin_de_branche("Branche abandonnee : retour a l'origine")
                except Exception as e2:                                 # retour impossible : on le dit, rien d'autre
                    p2 = self._probleme(e2) or f"{type(e2).__name__} : {e2}"
                    print(f"[cycle] retour a l'origine impossible : {p2}")
                raise CycleArrete()
            print(f"[cycle] REPRENDRE : etape '{nom}' refaite")
            self.erreur = None                                          # on repart : le message d'erreur s'efface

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
        """La branche en ÉTAPES (Tesnim 23/12) : chacune peut être refaite seule après ARRÊT ou un problème."""
        r = self.rpi
        b = {}                                                          # ce que les étapes se passent

        def origine():
            # DÉPART : ORIGINE (le chariot va au galet d'origine = chargement). Le mandrin n'est PAS touché :
            # son sens dépend de l'état au lancement (Tesnim 16/12) → c'est l'opérateur qui serre / desserre.
            self._commande("origine", "Prise d'origine", r.origine, self._verifier_origine, pause=False)
            self._commande("chargement", "Position de chargement", lambda: r.translation_abs(POS_CHARGEMENT_MM),
                           lambda res: self._verifier_position(res, POS_CHARGEMENT_MM), pause=False)

        def pose():                                                     # mandrin à la main, puis OK
            self._mandrin_manuel(f"Branche {self.branche} : la poser, SERRER / DESSERRER a la main, puis OK quand "
                                 "elle est bien tenue")

        def camera1():                                                  # rotation à zéro, puis devant la caméra 1
            self._analyse(False)
            self._commande("zero", "Angle a zero", r.zero_rotation,
                           lambda res: self._verifier_egal(res, "angle_deg", 0.0))
            self._commande("camera1", "Translation vers la camera 1",
                           lambda: r.translation_abs(POS_CAMERA1_MM, stabilisation_s=STABILISATION_S),
                           lambda res: self._verifier_position(res, POS_CAMERA1_MM))

        def angle():                                                    # ANGLE → balayage → VALIDER (ou refaire)
            self._analyse(False)
            self._valider_angle()

        def noeud():
            # SEULEMENT après VALIDER : l'analyse caméra 1 démarre (détection + enregistrement de la branche).
            # Point rouge au milieu du cadre (translation), nœud → périgée, + décalage caméra → lame = position de coupe.
            # Nœud pas trouvé (branche mal placée, flou, éclairage) : REPRENDRE refait SEULEMENT cette étape ;
            # l'analyse reste allumée pendant l'attente → on voit en direct si la correction marche.
            if "cmp_avant" not in b:
                b["cmp_avant"] = (self._vue or {}).get("cmp_branche")
            self._analyse(True, enregistrer=True)
            pos_coupe = self._aligner_noeud()
            bas, haut = self._limites()
            if pos_coupe > haut or pos_coupe < bas:                     # hors course : l'opérateur décide (16/12)
                bout = haut if pos_coupe > haut else bas                # V2 (23/12) : coupe à DROITE du nœud → peut
                manque = round(abs(pos_coupe - bout), 3)                # aussi tomber AVANT le début de la course
                if self.alignement is not None:
                    self.alignement.update(position_coupe_calculee_mm=pos_coupe, ecart_bout_de_course_mm=manque)
                choix = self._attendre_bouton("hors_course",
                                              f"Coupe calculee a {pos_coupe:.2f} mm : HORS COURSE ({bas:.1f} a "
                                              f"{haut:.1f} mm). Couper au bout de la course ({bout:.1f} mm), soit a "
                                              f"{manque:.2f} mm du point de coupe ? OUI = COUPER ICI, NON = retour a l'origine")
                if choix == "ANNULER_COUPE":                            # NON : retour à l'origine, puis desserrage
                    print(f"[cycle] coupe annulee par l'operateur ({manque:.2f} mm hors course)")
                    self._fin_de_branche("Coupe annulee (hors course) : retour a l'origine")
                    return "fin"
                print(f"[cycle] coupe au bout de la course confirmee ({manque:.2f} mm du point de coupe)")
                pos_coupe = round(bout, 3)
                if self.detection is not None:
                    self.detection["position_coupe_mm"] = pos_coupe
            b["pos_coupe"] = pos_coupe
            # DÉTECTION FINIE (Tesnim 23/12) : on attend que la branche soit enregistrée (ligne CSV + attente de la
            # caméra 2), puis l'analyse caméra 1 S'ARRÊTE ; l'écran garde l'image et les mesures de la détection.
            if self._attendre_vision(lambda v: v["enregistree"], 3.0, 0.0) is None:
                print("[cycle] branche pas encore enregistree apres 3 s (on continue)")
            self._analyse(False, figer=True)

        def lame():
            p = b["pos_coupe"]
            self._commande("vers_lame", f"Translation vers la lame ({p:.2f} mm)",
                           lambda: r.translation_abs(p, stabilisation_s=STABILISATION_S),
                           lambda res: self._verifier_position(res, p))

        def coupe():
            p = b["pos_coupe"]
            self._attendre_bouton("coupe", f"Branche {self.branche} a la lame ({p:.2f} mm) : COUPE pour couper")
            self._commande("coupe", "Coupe", r.coupe, lambda res: self._verifier_egal(res, "lame", "haute"))

        def camera2():
            # on RESTE à la position de coupe ; la caméra 2 démarre son analyse (face coupée), seulement maintenant.
            self._etape("mesure2", "Analyse de la face coupee (camera 2)")
            self._analyse(False, cam2=True, figer=True)                 # caméra 2 seulement (caméra 1 reste figée)
            v2 = self._attendre_vision(lambda v: v["cmp_branche"] is not None and v["cmp_branche"] != b.get("cmp_avant"),
                                       ATTENTE_CAM2_S, time.time())
            if v2 is None:
                fin = "Analyse terminee : pas de resultat camera 2 (face non vue ?)"
                self._erreur("vision", "CAM2", "pas de resultat camera 2 (camera absente ou face non vue)")
            else:
                fin = f"Analyse terminee : cam 1 {v2['cat1']} / cam 2 {v2['cat2']} : {v2['cmp_verdict']}"
            print(f"[cycle] {fin}")
            self._attendre_bouton("fin", fin + ". TERMINE pour revenir a l'origine (le mandrin s'ouvre a l'arrivee)")

        def retour():
            self._fin_de_branche("Retour a l'origine")

        self._executer_etapes([("origine", origine), ("pose", pose), ("camera 1", camera1), ("angle", angle),
                               ("noeud", noeud), ("vers la lame", lame), ("coupe", coupe),
                               ("camera 2", camera2), ("retour", retour)])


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
    serveur_ihm.ANALYSE["active"] = sans_rpi                            # avec la machine : analyse seulement après VALIDER
    serveur_ihm.ANALYSE["cam2"] = sans_rpi                              # caméra 2 : seulement après la coupe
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
