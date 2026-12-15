# -*- coding: utf-8 -*-
"""
rpi_serveur_julien.py : programme de la RASPBERRY PI 5 (côté Julien), protocole RPi <-> PC vision v1.

Il répond EXACTEMENT à ce qu'envoie le PC vision de Tesnim (vision_machine_ihm/rpi_v1.py, appelé par main.py).
La partie RÉSEAU + RÈGLES DU PROTOCOLE est FAITE. La partie MATÉRIEL (moteurs, électrovannes, capteurs) est
VIDE : ce sont les fonctions de la classe Materiel marquées « A FAIRE (Julien) ».

    python3 rpi_serveur_julien.py              sur la RPi : écoute 192.168.10.2:5005, vrai matériel (Materiel)
    python3 rpi_serveur_julien.py --simule     sur le PC  : écoute 127.0.0.1:5005, faux matériel (essais sans machine)
    (côté PC, pour l'essai : python main.py 1 --cam2 0 --rpi 127.0.0.1)

==================================================================================================================
LIEN DIRECT AVEC LE PROGRAMME DU PC (main.py de Tesnim)  ->  ordre v1  ->  ici  ->  fonctions Materiel à écrire
==================================================================================================================
 Sur le PC (main.py / IHM)                 Ordre  Ici (Service)          Materiel appelé (Julien)
 ----------------------------------------  -----  ---------------------  -----------------------------------------
 connexion, toutes les 0,5 s par l'IHM       0    _etat()                lire_capteurs(), lire_puissance()
 bouton ORIGINE (h), début de cycle          1    _origine()             impulsions(TRANSLATION, …) + lire_capteurs()
 cycle : caméra 1, lame, caméra 2, retour    2    _translation_abs()     impulsions(TRANSLATION, …)
 boutons ±1 mm (w / b)                       3    _translation_rel()     impulsions(TRANSLATION, …)
 boutons ±10° (t / y)                        4    _rotation_rel()        impulsions(ROTATION, …)
 cycle : serrage ; bouton SERRER (m)         5    _mandrin(True)         electrovanne_mandrin(True)
 cycle : fin ; bouton DESSERRER (n)          6    _mandrin(False)        electrovanne_mandrin(False)
 cycle : coupe                               7    _coupe()               electrovanne_lame(True/False)
 bouton ARRÊT (x), à tout moment             8    arret immédiat         (les fils d'impulsions voient l'arrêt)
 bouton ACQUITTER (e)                        9    _acquitter()           lire_capteurs(), lire_puissance()
 cycle : début ; bouton ZÉRO (z)            10    _zero_rotation()       —
==================================================================================================================

Règles déjà codées (protocole v1) : HELLO obligatoire (E05), version (E06), un ordre à la fois (E04 sauf 0 et 8),
vérification AVANT ACK (E02, E03, E10, E11, E12, E13, E14), ARRÊT (E23), liaison perdue après 3 s sans message
(E24, mouvement arrêté, électrovannes inchangées), durée max (E25), ordre renvoyé pas refait (§ 6.3),
événements PROGRESSION / CAPTEUR / DEFAUT / PUISSANCE, translation qui arrive toujours dans le même sens (jeu de vis),
dernière position enregistrée (§ 6.6), journal de tous les ordres (§ 1.7).

Architecture (§ 12) : un processus, des fils, des files ; Transport -> Service d'ordres -> Materiel.
"""

import json                       # messages : un objet JSON par ligne
import os                         # fichiers d'état et de journal
import socket                     # serveur TCP
import sys                        # option --simule
import threading                  # fil réseau, fil d'exécution, fil des capteurs, chien de garde
import time                       # durées, horloge
from datetime import datetime     # heures ISO 8601

# =================================================================================================================
# RÉGLAGES (config) — [JULIEN] = à régler au banc par Julien
# =================================================================================================================
ECOUTE_IP = "192.168.10.2"        # adresse Ethernet de la RPi (on n'écoute PAS le Wi-Fi, § 2)
PORT = 5005                       # port du protocole v1
VERSION = 1                       # version du protocole
DELAI_LIAISON_S = 3.0             # E24 si plus rien du PC pendant 3 s (le PC envoie PING toutes les 1 s)
PERIODE_PROGRESSION_S = 0.5       # EVT PROGRESSION pendant un mouvement
PERIODE_CAPTEURS_S = 0.02         # lecture des capteurs (50 fois par seconde)
FICHIER_ETAT = "etat_rpi.json"    # dernière position connue (relue au démarrage, § 6.6)
FICHIER_JOURNAL = "journal_rpi.csv"   # tous les ordres reçus et leurs réponses (§ 1.7)

TRANSLATION, ROTATION = "translation", "rotation"   # noms des 2 axes

PAS_PAR_MM = 1066.67              # [JULIEN] pas moteur par mm (ex. 1600 pas/tour DM860H / vis 1,5 mm/tour)
PAS_PAR_DEG = 4.444               # [JULIEN] pas moteur par degré de rotation (ex. 1600 pas/tour / 360°)
SENS_POSITIF_TRANSLATION = 1      # [JULIEN] niveau DIR qui fait AUGMENTER la position (0 ou 1)
SENS_POSITIF_ROTATION = 1         # [JULIEN] niveau DIR qui fait AUGMENTER l'angle (0 ou 1)
COURSE_MAX_MM = 380.0             # [JULIEN] course autorisée (0 … COURSE_MAX_MM), mesurée au banc
JEU_MM = 0.5                      # [JULIEN] rattrapage du jeu : on dépasse puis on revient, toujours dans le même sens

DEFAUTS = {                       # valeurs par défaut renvoyées dans ACK quand le PC ne les donne pas (§ 4.2)
    1: {"vitesse_mm_s": 0.3},                                        # [JULIEN] origine lente
    2: {"vitesse_mm_s": 0.3, "stabilisation_s": 0.3},                # [JULIEN] après l'essai 1 (fréquence max)
    3: {"vitesse_mm_s": 0.3, "stabilisation_s": 0.3},
    4: {"vitesse_deg_s": 30.0, "stabilisation_s": 0.3},              # [JULIEN]
    5: {"duree_s": 0.5},                                             # [JULIEN] temps de serrage du mandrin
    6: {"duree_s": 0.5},
    7: {"attente_avant_s": 0.2, "duree_coupe_s": 0.5, "attente_apres_s": 0.3},   # [JULIEN] cycle de la lame
}
VITESSE_MAX_MM_S = 5.0            # [JULIEN] bornes des paramètres (E03 au-delà)
VITESSE_MAX_DEG_S = 180.0
ROTATION_MAX_DEG = 720.0          # un seul ordre 4 ne tourne pas plus que ça


def heure():
    """Heure locale avec fuseau, ex. 2026-12-14T09:30:12.123+01:00."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class ErreurOrdre(Exception):
    """Refus ou échec d'un ordre : devient une réponse ERR avec ce code."""

    def __init__(self, code, texte):
        super().__init__(texte)
        self.code, self.texte = code, texte


# =================================================================================================================
# COUCHE 1 : MATÉRIEL  — TOUT CE QUI EST « A FAIRE (Julien) »
# =================================================================================================================
class Materiel:
    """
    Accès au vrai matériel : 3 × MCP23017 (I2C), PUL/DIR des 2 DM860H, relais des électrovannes, entrées capteurs.
    Règle : ces fonctions NE décident RIEN (pas de vérification de course, pas de protocole) : le Service s'en charge.
    """

    def demarrer(self):
        """Ouvre l'I2C, configure les MCP23017 et les GPIO. Électrovannes au repos, impulsions arrêtées."""
        # A FAIRE (Julien) : smbus2 / lgpio, adresses I2C des 3 MCP, sens des broches, niveaux de sortie.
        raise NotImplementedError("Materiel.demarrer : à écrire (I2C, MCP23017, GPIO)")

    def impulsions(self, axe, n_pas, sens_positif, frequence_hz, stop, progression):
        """
        Envoie n_pas impulsions sur l'axe (TRANSLATION ou ROTATION), sens positif ou négatif, à frequence_hz.
        BLOQUANT jusqu'à la fin. Doit s'arrêter TOUT DE SUITE et renvoyer les pas déjà faits si :
            stop.is_set()                                   (ARRÊT, liaison perdue, défaut, durée dépassée) ;
            TRANSLATION vers le négatif et fdc_origine actionné, ou vers le positif et fdc_fin actionné.
        Pas de décision ici : le Service sait si c'est l'origine (normal) ou un défaut E20.
        Appeler progression(pas_faits) souvent (au moins toutes les 0,1 s) : le Service en tire la position.
        Renvoie le nombre de pas réellement faits.
        """
        # A FAIRE (Julien) : DIR = SENS_POSITIF_xxx si sens_positif sinon l'inverse ; train PUL à frequence_hz
        #                    (GPIO direct, pas par le MCP : trop lent) ; rampe d'accélération si besoin.
        raise NotImplementedError("Materiel.impulsions : à écrire (PUL/DIR des DM860H)")

    def lire_capteurs(self):
        """Renvoie {"fdc_origine": bool, "fdc_fin": bool, "intermediaire": bool} (True = galet actionné)."""
        # A FAIRE (Julien) : lire les entrées du MCP (bornier VIC / PRG), PNP 24 V via la carte CLEANPROTECH.
        raise NotImplementedError("Materiel.lire_capteurs : à écrire")

    def lire_puissance(self):
        """True = 48 V / 24 V présents (contact auxiliaire de l'AU fermé), False = coupé, None = pas câblé."""
        return None                                                     # A FAIRE (Julien) quand le contact est câblé

    def electrovanne_mandrin(self, serrer):
        """Commande l'électrovanne du mandrin : True = serré, False = desserré."""
        # A FAIRE (Julien) : relais EV mandrin (1 bobine : sans 24 V le mandrin se desserre).
        raise NotImplementedError("Materiel.electrovanne_mandrin : à écrire")

    def electrovanne_lame(self, basse):
        """Commande l'électrovanne de la lame : True = lame basse (coupe), False = lame haute."""
        # A FAIRE (Julien) : relais EV lame.
        raise NotImplementedError("Materiel.electrovanne_lame : à écrire")

    def tout_arreter(self):
        """Arrêt d'urgence logiciel : plus d'impulsions. Électrovannes INCHANGÉES (le mandrin reste serré)."""
        pass                                                            # A FAIRE (Julien) si besoin : couper PUL


class MaterielSimule(Materiel):
    """Faux matériel pour essayer sans la machine (option --simule). Mouvements accélérés, capteurs simulés."""

    def __init__(self):
        self.pos_pas = {TRANSLATION: 150.0 * PAS_PAR_MM, ROTATION: 0.0}   # la branche ne démarre pas à l'origine
        self.ev = {"mandrin": False, "lame": False}

    def demarrer(self):
        print("[simule] matériel simulé")

    ACCELERE = 40                                                      # mouvements 40 fois plus rapides qu'en vrai

    def impulsions(self, axe, n_pas, sens_positif, frequence_hz, stop, progression):
        faits, pas_bloc = 0, max(1, int(frequence_hz * 0.02 * self.ACCELERE))
        while faits < n_pas:
            if stop.is_set():
                return faits
            k = min(pas_bloc, n_pas - faits)
            self.pos_pas[axe] += k if sens_positif else -k
            faits += k
            progression(faits)
            if axe == TRANSLATION and (self.lire_capteurs()["fdc_fin"] or
                                       (self.lire_capteurs()["fdc_origine"] and not sens_positif)):
                return faits                                            # le Service regarde le capteur
            time.sleep(0.02)
        return faits

    def lire_capteurs(self):
        mm = self.pos_pas[TRANSLATION] / PAS_PAR_MM
        return {"fdc_origine": mm <= 0.0, "fdc_fin": mm >= COURSE_MAX_MM + 2.0, "intermediaire": 180.0 <= mm <= 185.0}

    def electrovanne_mandrin(self, serrer):
        self.ev["mandrin"] = serrer

    def electrovanne_lame(self, basse):
        self.ev["lame"] = basse


# =================================================================================================================
# COUCHE 2 : SERVICE D'ORDRES (règles du protocole, positions, défauts) — FAIT
# =================================================================================================================
class Service:
    def __init__(self, materiel, envoyer_evt):
        self.m = materiel                                   # Materiel ou MaterielSimule
        self.evt = envoyer_evt                              # envoyer_evt(code, detail) -> vers le PC
        self.verrou = threading.RLock()                     # protège l'état
        self.stop = threading.Event()                       # ARRÊT / liaison perdue : arrête le mouvement
        self.etat = {"mode": "DEMARRAGE", "puissance": None, "origine_faite": False, "position_mm": None,
                     "position_douteuse": True, "course_mm": None, "angle_deg": 0.0, "mandrin": "inconnu",
                     "lame": "haute", "capteurs": {}, "ordre_en_cours": None, "defauts": [],
                     "heure_rpi": heure(), "heure_source": "aucune"}
        self.reponses = {}                                  # (session, id) -> réponse finale (§ 6.3)
        self._relire_position()                             # § 6.6

    # ------------------------------------------------------------------ état
    def copie_etat(self):
        with self.verrou:
            self.etat["heure_rpi"] = heure()
            return json.loads(json.dumps(self.etat))

    def _relire_position(self):
        try:
            d = json.load(open(FICHIER_ETAT, encoding="utf-8"))
            self.etat["position_mm"] = d.get("position_mm")         # sert à choisir le sens de l'origine, pas plus
        except (OSError, ValueError):
            pass

    def _sauver_position(self):
        try:
            json.dump({"position_mm": self.etat["position_mm"], "angle_deg": self.etat["angle_deg"],
                       "heure": heure()}, open(FICHIER_ETAT, "w", encoding="utf-8"))
        except OSError:
            pass

    def defaut(self, code, texte):
        """Met la RPi en DEFAUT et prévient le PC (EVT DEFAUT)."""
        with self.verrou:
            if code not in self.etat["defauts"]:
                self.etat["defauts"].append(code)
            self.etat["mode"] = "DEFAUT"
        self.evt("DEFAUT", {"code": code, "texte": texte})

    def demarrer(self):
        self.m.demarrer()
        self.lire_entrees(premier=True)
        with self.verrou:
            self.etat["mode"] = "PRET"

    def lire_entrees(self, premier=False):
        """Appelé 50 fois par seconde : capteurs et puissance ; événements sur changement."""
        cap, pu = self.m.lire_capteurs(), self.m.lire_puissance()
        with self.verrou:
            ancien, ancienne_pu = self.etat["capteurs"], self.etat["puissance"]
            self.etat["capteurs"], self.etat["puissance"] = cap, pu
        if premier:
            return
        for nom, v in cap.items():
            if ancien.get(nom) != v:
                self.evt("CAPTEUR", {"capteur": nom, "actionne": v})
        if cap.get("fdc_origine") and cap.get("fdc_fin"):
            self.stop.set(); self.defaut("E22", "deux fins de course actionnés ensemble")
        if pu != ancienne_pu and pu is not None:
            self.evt("PUISSANCE", {"presente": pu})
            if pu is False:                                         # AU : moteurs sans couple, EV sans 24 V (§ 6.5)
                self.stop.set()
                with self.verrou:
                    self.etat.update(origine_faite=False, position_douteuse=True, mandrin="desserre", lame="haute")
                self.defaut("E12", "puissance coupée (arrêt d'urgence)")

    # ------------------------------------------------------------------ vérification AVANT ACK (§ 6.2)
    def verifier(self, n, p):
        """Renvoie les paramètres complets (avec défauts) ou lève ErreurOrdre. Ne fait rien bouger."""
        if n not in range(11):
            raise ErreurOrdre("E02", f"ordre {n} inconnu")
        connus = {0: set(), 1: {"vitesse_mm_s"}, 2: {"position_mm", "vitesse_mm_s", "stabilisation_s"},
                  3: {"distance_mm", "vitesse_mm_s", "stabilisation_s"}, 4: {"angle_deg", "vitesse_deg_s", "stabilisation_s"},
                  5: {"duree_s"}, 6: {"duree_s"}, 7: {"attente_avant_s", "duree_coupe_s", "attente_apres_s"},
                  8: set(), 9: set(), 10: set()}[n]
        for k, v in p.items():
            if k not in connus:
                raise ErreurOrdre("E03", f"paramètre {k} inconnu pour l'ordre {n}")
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise ErreurOrdre("E03", f"{k} doit être un nombre")
        q = dict(DEFAUTS.get(n, {}))
        q.update(p)
        e = self.etat
        if n in (0, 8):
            return q
        if e["mode"] == "DEFAUT" and n != 9:
            raise ErreurOrdre("E14", "défaut à acquitter : " + ", ".join(e["defauts"]))
        if n == 9:
            return q
        if e["puissance"] is False and n in (1, 2, 3, 4, 5, 7):
            raise ErreurOrdre("E12", "puissance absente (arrêt d'urgence)")
        # Vitesse contrôlée SEULEMENT si l'ordre en a une (ordres 1, 2, 3 : mm/s ; ordre 4 : °/s).
        # Avant (défaut signalé par Julien le 15/12/2026) : valeur 1 prise pour « absente » -> E03 à tort
        # sur les ordres 4, 5, 6, 7, 10 dès que le plafond réel passe sous 1 (machine : 0,31 mm/s).
        if "vitesse_mm_s" in q and not 0 < q["vitesse_mm_s"] <= VITESSE_MAX_MM_S:
            raise ErreurOrdre("E03", f"vitesse_mm_s hors bornes (0 à {VITESSE_MAX_MM_S})")
        if "vitesse_deg_s" in q and not 0 < q["vitesse_deg_s"] <= VITESSE_MAX_DEG_S:
            raise ErreurOrdre("E03", f"vitesse_deg_s hors bornes (0 à {VITESSE_MAX_DEG_S})")
        if n in (2, 3):
            if n == 2 and "position_mm" not in q:
                raise ErreurOrdre("E03", "position_mm manquant")
            if n == 3 and "distance_mm" not in q:
                raise ErreurOrdre("E03", "distance_mm manquant")
            if not e["origine_faite"]:
                raise ErreurOrdre("E10", "origine à faire (ordre 1)")
            cible = q["position_mm"] if n == 2 else e["position_mm"] + q["distance_mm"]
            course = e["course_mm"] or COURSE_MAX_MM
            if not 0.0 <= cible <= course:
                raise ErreurOrdre("E11", f"position {cible:.1f} mm hors course (0 à {course:.1f} mm)")
        if n == 4:
            if "angle_deg" not in q:
                raise ErreurOrdre("E03", "angle_deg manquant")
            if abs(q["angle_deg"]) > ROTATION_MAX_DEG:
                raise ErreurOrdre("E03", f"angle_deg hors bornes (±{ROTATION_MAX_DEG})")
        if n == 7 and e["mandrin"] != "serre":
            raise ErreurOrdre("E13", "coupe demandée mandrin desserré")
        return q

    def duree_max(self, n, q):
        """Durée max annoncée dans ACK (§ 4.3) : au-delà, E25."""
        e = self.etat
        if n in (2, 3):
            cible = q["position_mm"] if n == 2 else e["position_mm"] + q["distance_mm"]
            return abs(cible - e["position_mm"]) / q["vitesse_mm_s"] * 1.5 + 2 * JEU_MM / q["vitesse_mm_s"] + 10
        if n == 1:
            return (e["course_mm"] or COURSE_MAX_MM) * 1.2 / q["vitesse_mm_s"] + 10
        if n == 4:
            return abs(q["angle_deg"]) / q["vitesse_deg_s"] * 1.5 + 10
        return sum(v for k, v in q.items() if k.endswith("_s")) + 10

    # ------------------------------------------------------------------ exécution (fil d'exécution)
    def executer(self, n, q):
        """Fait l'ordre. Renvoie le dict « resultat » de DONE, ou lève ErreurOrdre (ERR après ACK)."""
        fonctions = {1: self._origine, 2: self._translation_abs, 3: self._translation_rel, 4: self._rotation_rel,
                     5: lambda q: self._mandrin(True, q), 6: lambda q: self._mandrin(False, q), 7: self._coupe,
                     9: self._acquitter, 10: self._zero_rotation}
        res = fonctions[n](q)
        if n in (2, 3, 4) and q.get("stabilisation_s"):
            self._attendre(q["stabilisation_s"])                    # branche IMMOBILE quand le PC reçoit DONE
        self._sauver_position()
        return res

    def _attendre(self, s):
        if self.stop.wait(s):
            raise ErreurOrdre("E23", "ordre interrompu par l'ordre 8")

    def _bouger(self, axe, delta, vitesse, origine=False):
        """Déplace un axe de delta (mm ou °) ; met à jour la position pendant le mouvement."""
        par = PAS_PAR_MM if axe == TRANSLATION else PAS_PAR_DEG
        cle = "position_mm" if axe == TRANSLATION else "angle_deg"
        n_pas = int(round(abs(delta) * par))
        if n_pas == 0:
            return
        depart, signe = self.etat[cle] or 0.0, 1 if delta > 0 else -1
        t_prog = [0.0]

        def progression(faits):
            with self.verrou:
                self.etat[cle] = depart + signe * faits / par
            if time.time() - t_prog[0] >= PERIODE_PROGRESSION_S:
                t_prog[0] = time.time()
                self.evt("PROGRESSION", {cle: round(self.etat[cle], 3)})

        faits = self.m.impulsions(axe, n_pas, delta > 0, vitesse * par, self.stop, progression)
        progression(faits)
        if self.stop.is_set():
            raise ErreurOrdre("E23", "ordre interrompu par l'ordre 8")
        self.lire_entrees()                                          # capteurs à jour avant de juger l'arrêt
        cap = self.etat["capteurs"]
        if axe == TRANSLATION and not origine and faits < n_pas and (cap.get("fdc_origine") or cap.get("fdc_fin")):
            self.defaut("E20", "fin de course atteint pendant un mouvement")
            raise ErreurOrdre("E20", "fin de course atteint pendant un mouvement")

    def _translation_abs(self, q):
        cible, v = q["position_mm"], q["vitesse_mm_s"]
        ecart = cible - self.etat["position_mm"]
        if ecart < 0:                                                # rattrapage du jeu : on arrive TOUJOURS en montant
            self._bouger(TRANSLATION, ecart - JEU_MM, v)             # dépasse un peu en dessous…
            self._bouger(TRANSLATION, JEU_MM, v)                     # … puis remonte sur la cible
        else:
            self._bouger(TRANSLATION, ecart, v)
        with self.verrou:
            self.etat["position_mm"] = round(cible, 4)               # position = cible (pas entiers ±1/PAS_PAR_MM)
        return {"position_mm": self.etat["position_mm"], "pas": int(round(cible * PAS_PAR_MM))}

    def _translation_rel(self, q):
        return self._translation_abs({**q, "position_mm": self.etat["position_mm"] + q["distance_mm"]})

    def _rotation_rel(self, q):
        cible = self.etat["angle_deg"] + q["angle_deg"]
        self._bouger(ROTATION, q["angle_deg"], q["vitesse_deg_s"])
        with self.verrou:
            self.etat["angle_deg"] = round(cible, 4)
        return {"angle_deg": self.etat["angle_deg"]}

    def _origine(self, q):
        """Recule jusqu'au fin de course d'origine (E21 s'il n'est pas vu sur la course maximale), puis 0 mm."""
        with self.verrou:
            self.etat["position_mm"] = self.etat["position_mm"] or 0.0
        if not self.etat["capteurs"].get("fdc_origine"):
            try:
                self._bouger(TRANSLATION, -(COURSE_MAX_MM * 1.1), q["vitesse_mm_s"], origine=True)
            except ErreurOrdre:
                raise
            self.lire_entrees()
            if not self.etat["capteurs"].get("fdc_origine"):
                self.defaut("E21", "fin de course d'origine non vu sur la course maximale")
                raise ErreurOrdre("E21", "fin de course d'origine non vu sur la course maximale")
        with self.verrou:
            self.etat.update(position_mm=0.0, origine_faite=True, position_douteuse=False, course_mm=COURSE_MAX_MM)
        self._translation_abs({"position_mm": 1.0, "vitesse_mm_s": q["vitesse_mm_s"]})   # quitte le capteur
        return {"position_mm": self.etat["position_mm"], "course_mm": self.etat["course_mm"]}

    def _mandrin(self, serrer, q):
        self.m.electrovanne_mandrin(serrer)
        self._attendre(q["duree_s"])                                 # temps de manœuvre du vérin
        with self.verrou:
            self.etat["mandrin"] = "serre" if serrer else "desserre"
        return {"mandrin": self.etat["mandrin"]}

    def _coupe(self, q):
        self._attendre(q["attente_avant_s"])
        with self.verrou:
            self.etat["lame"] = "basse"
        self.m.electrovanne_lame(True)                               # lame descend
        try:
            self.stop.wait(q["duree_coupe_s"])                       # même sur ARRÊT : on finit par remonter la lame
        finally:
            self.m.electrovanne_lame(False)                          # lame remonte
            with self.verrou:
                self.etat["lame"] = "haute"
        self._attendre(q["attente_apres_s"])
        return {"lame": "haute"}

    def _acquitter(self, q):
        self.lire_entrees()
        e = self.etat
        if e["puissance"] is False:
            raise ErreurOrdre("E12", "puissance toujours absente")
        if e["capteurs"].get("fdc_origine") and e["capteurs"].get("fdc_fin"):
            raise ErreurOrdre("E22", "capteurs toujours incohérents")
        with self.verrou:
            e.update(defauts=[], mode="PRET")
        return {"defauts": [], "origine_faite": e["origine_faite"]}

    def _zero_rotation(self, q):
        with self.verrou:
            self.etat["angle_deg"] = 0.0
        return {"angle_deg": 0.0}


# =================================================================================================================
# COUCHE 3 : TRANSPORT (TCP, JSON, HELLO, PING, ordres un par un) — FAIT
# =================================================================================================================
class Serveur:
    def __init__(self, materiel, ip, port):
        self.ip, self.port = ip, port
        self.client = None                                   # socket du PC (un seul à la fois, § 2)
        self.verrou_envoi = threading.Lock()
        self.session = None                                  # texte « session » du PC (§ 4.1)
        self.hello = False
        self.dernier_msg = time.time()                       # pour E24
        self.service = Service(materiel, self.envoyer_evt)
        self.fil_ordre = None                                # fil de l'ordre en cours

    # ------------------------------------------------------------------ envoi
    def envoyer(self, msg):
        ligne = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        with self.verrou_envoi:
            if self.client is None:
                return
            try:
                self.client.sendall(ligne)
            except OSError:
                pass

    def envoyer_evt(self, code, detail):
        self.envoyer({"type": "EVT", "code": code, "heure": heure(), "detail": detail,
                      "etat": self.service.copie_etat()})

    def journal(self, sens, msg):
        try:
            with open(FICHIER_JOURNAL, "a", encoding="utf-8") as f:
                f.write(f"{heure()};{sens};{json.dumps(msg, ensure_ascii=False)}\n")
        except OSError:
            pass

    def repondre(self, msg):
        if msg["type"] in ("DONE", "ERR") and msg.get("id") is not None:
            self.service.reponses[(self.session, msg["id"])] = msg    # pour un ordre renvoyé (§ 6.3)
        self.journal("RPi->PC", msg)
        self.envoyer(msg)

    def err(self, i, n, code, texte):
        self.repondre({"type": "ERR", "id": i, "ordre": n, "code": code, "texte": texte,
                       "etat": self.service.copie_etat()})

    # ------------------------------------------------------------------ fils
    def demarrer(self):
        self.service.demarrer()
        threading.Thread(target=self._boucle_capteurs, daemon=True).start()
        threading.Thread(target=self._chien_de_garde, daemon=True).start()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.ip, self.port))
        srv.listen(1)
        print(f"RPi : protocole v{VERSION} sur {self.ip}:{self.port}")
        while True:
            c, adr = srv.accept()
            if self.client is not None:                              # 2e client refusé tant que le 1er vit (§ 2)
                c.close(); continue
            c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.client, self.hello = c, False
            print(f"PC connecté : {adr[0]}")
            threading.Thread(target=self._lire, args=(c,), daemon=True).start()

    def _boucle_capteurs(self):
        while True:
            try:
                self.service.lire_entrees()
            except Exception as e:
                self.service.stop.set(); self.service.defaut("E30", f"matériel : {e}")
                time.sleep(1.0)
            time.sleep(PERIODE_CAPTEURS_S)

    def _chien_de_garde(self):
        """E24 : plus rien du PC depuis 3 s -> arrêt du mouvement, électrovannes inchangées (§ 4.5)."""
        while True:
            time.sleep(0.2)
            if self.hello and time.time() - self.dernier_msg > DELAI_LIAISON_S:
                self.hello = False
                self.service.stop.set()
                self.service.m.tout_arreter()
                self.service.defaut("E24", f"plus de message du PC depuis {DELAI_LIAISON_S:.0f} s")
                print("Liaison perdue (E24)")

    def _lire(self, c):
        try:
            for ligne in c.makefile("r", encoding="utf-8", newline="\n"):
                self.dernier_msg = time.time()
                if len(ligne) > 64 * 1024:
                    self.err(None, None, "E01", "ligne trop longue"); continue
                try:
                    msg = json.loads(ligne)
                except json.JSONDecodeError:
                    self.err(None, None, "E01", "JSON invalide"); continue
                self._traiter(msg)
        except OSError:
            pass
        with self.verrou_envoi:
            if self.client is c:
                self.client = None
        self.hello = False
        print("PC déconnecté")

    # ------------------------------------------------------------------ messages du PC
    def _traiter(self, msg):
        t = msg.get("type")
        if t == "PING":
            self.envoyer({"type": "PONG", "heure_rpi": heure()}); return
        if t == "HELLO":
            if msg.get("version") != VERSION:
                self.err(None, None, "E06", f"version {msg.get('version')} reçue, la RPi parle la version {VERSION}")
                self.client.close(); return
            self.session, self.hello = msg.get("session"), True
            with self.service.verrou:
                if self.service.etat["heure_source"] == "aucune":
                    self.service.etat["heure_source"] = "pc"        # A FAIRE (Julien) : régler l'horloge si pas d'Internet
            self.journal("PC->RPi", msg)
            self.envoyer({"type": "HELLO", "version": VERSION, "heure_rpi": heure(), "etat": self.service.copie_etat()})
            return
        if t != "ORDRE":
            return
        self.journal("PC->RPi", msg)
        i, n, p = msg.get("id"), msg.get("ordre"), msg.get("params") or {}
        if not self.hello:
            return self.err(i, n, "E05", "HELLO d'abord")
        deja = self.service.reponses.get((self.session, i))
        if deja is not None:                                         # ordre renvoyé : réponse enregistrée (§ 6.3)
            return self.envoyer(deja)
        if self.fil_ordre is not None and self.fil_ordre.is_alive() and n not in (0, 8):
            return self.err(i, n, "E04", "un ordre est en cours")
        if n == 8:                                                   # ARRÊT : toujours accepté
            self.service.stop.set()
            self.service.m.tout_arreter()
            self.envoyer({"type": "ACK", "id": i, "ordre": 8, "params": {}, "duree_max_s": 1.0})
            return self.repondre({"type": "DONE", "id": i, "ordre": 8, "debut": heure(), "fin": heure(),
                                  "duree_s": 0.0, "resultat": {}, "etat": self.service.copie_etat()})
        if n == 0:
            self.envoyer({"type": "ACK", "id": i, "ordre": 0, "params": {}, "duree_max_s": 1.0})
            e = self.service.copie_etat()
            return self.repondre({"type": "DONE", "id": i, "ordre": 0, "debut": heure(), "fin": heure(),
                                  "duree_s": 0.0, "resultat": e, "etat": e})
        try:
            q = self.service.verifier(n, p)                          # AVANT ACK : un refus ne bouge rien
        except ErreurOrdre as e:
            return self.err(i, n, e.code, e.texte)
        duree = round(self.service.duree_max(n, q), 1)
        self.service.stop.clear()
        with self.service.verrou:
            self.service.etat["ordre_en_cours"] = {"id": i, "ordre": n, "debut": heure()}
            if self.service.etat["mode"] == "PRET":
                self.service.etat["mode"] = "OCCUPE"
        self.envoyer({"type": "ACK", "id": i, "ordre": n, "params": q, "duree_max_s": duree})
        self.fil_ordre = threading.Thread(target=self._executer, args=(i, n, q, duree), daemon=True)
        self.fil_ordre.start()

    def _executer(self, i, n, q, duree):
        debut, t0 = heure(), time.time()
        minuteur = threading.Timer(duree, lambda: (self.service.stop.set(),
                                                   self.service.defaut("E25", "ordre plus long que duree_max_s")))
        minuteur.start()                                             # E25 si l'ordre dépasse sa durée max
        try:
            res = self.service.executer(n, q)
            rep = {"type": "DONE", "id": i, "ordre": n, "debut": debut, "fin": heure(),
                   "duree_s": round(time.time() - t0, 2), "resultat": res}
        except ErreurOrdre as e:
            rep = {"type": "ERR", "id": i, "ordre": n, "code": e.code, "texte": e.texte}
        except NotImplementedError as e:                             # fonction Materiel pas encore écrite
            self.service.defaut("E30", str(e))
            rep = {"type": "ERR", "id": i, "ordre": n, "code": "E30", "texte": str(e)}
        except Exception as e:                                       # bug : jamais de plantage silencieux
            self.service.defaut("E31", f"{type(e).__name__} : {e}")
            rep = {"type": "ERR", "id": i, "ordre": n, "code": "E31", "texte": f"{type(e).__name__} : {e}"}
        finally:
            minuteur.cancel()
        with self.service.verrou:
            self.service.etat["ordre_en_cours"] = None
            if self.service.etat["mode"] == "OCCUPE":
                self.service.etat["mode"] = "PRET"
        rep["etat"] = self.service.copie_etat()
        self.repondre(rep)


if __name__ == "__main__":
    simule = "--simule" in sys.argv
    try:
        Serveur(MaterielSimule() if simule else Materiel(),
                "127.0.0.1" if simule else ECOUTE_IP, PORT).demarrer()
    except NotImplementedError as e:                                 # vrai matériel pas encore écrit
        sys.exit(f"\n!! {e}\n   -> écrire les fonctions « A FAIRE (Julien) » de la classe Materiel,\n"
                 f"   ou lancer en simulation : python3 rpi_serveur_julien.py --simule")
