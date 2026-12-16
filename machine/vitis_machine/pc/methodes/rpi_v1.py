# -*- coding: utf-8 -*-
"""
rpi_v1.py : le SEUL module du PC qui parle à la Raspberry Pi (protocole RPi <-> PC vision v1).

Il applique le protocole RPi <-> PC vision v1 (Julien, 10/12/2026) :
  - HELLO à chaque connexion, avec la même "session" tant que le programme tourne ;
  - un fil de lecture qui reçoit tout (ACK, DONE, ERR, EVT, PONG) et range par id ;
  - un fil qui envoie PING toutes les secondes quand rien d'autre n'est envoyé ;
  - des fonctions BLOQUANTES : rpi.translation_abs(120.0) renvoie le résultat de DONE
    ou lève ErreurRPi sur ERR.

Plusieurs fils peuvent appeler le client en même temps : le fil du cycle attend son DONE
pendant que le fil de l'IHM envoie ARRET (ordre 8) ou ETAT (ordre 0). C'est permis par le § 6.1.
"""

import json                      # messages = un objet JSON par ligne
import queue                     # files entre le fil de lecture et les fils qui attendent
import socket                    # liaison TCP vers la RPi
import threading                 # fils de lecture et de PING
import time                      # horloge pour PING et délais
from datetime import datetime    # heures ISO 8601 pour HELLO

# Réglages du protocole v1 (§ 2 et § 4.5) : pas de fichier config séparé
RPI_IP = "192.168.10.2"          # adresse de la RPi sur le câble Ethernet direct (le PC = 192.168.10.1)
RPI_PORT = 5005                  # port TCP du serveur de la RPi
PROTOCOLE_VERSION = 1            # numéro de version envoyé dans HELLO
PING_PERIODE_S = 1.0             # PING si rien envoyé depuis 1 s (la RPi s'arrête après 3 s sans message : E24)
DELAI_ACK_S = 5.0                # temps max pour recevoir ACK ou ERR après un ordre
MARGE_DONE_S = 5.0               # marge ajoutée à duree_max_s (donné par ACK) avant d'abandonner l'attente de DONE
DELAI_CONNEXION_S = 3.0          # temps max pour ouvrir la liaison TCP
TAILLE_MAX_LIGNE = 64 * 1024     # 64 Kio par message au plus (§ 2)


# Numéros d'ordres du protocole v1 (§ 5) : on les nomme pour ne jamais écrire un chiffre nu
ETAT, ORIGINE, TRANSLATION_ABS, TRANSLATION_REL, ROTATION_REL = 0, 1, 2, 3, 4
MANDRIN_SERRER, MANDRIN_DESSERRER, COUPE, ARRET, ACQUITTER, ZERO_ROTATION = 5, 6, 7, 8, 9, 10

NOMS_ORDRES = {                  # pour les journaux et l'IHM
    0: "ETAT", 1: "ORIGINE", 2: "TRANSLATION_ABS", 3: "TRANSLATION_REL", 4: "ROTATION_REL",
    5: "MANDRIN_SERRER", 6: "MANDRIN_DESSERRER", 7: "COUPE", 8: "ARRET", 9: "ACQUITTER",
    10: "ZERO_ROTATION",
}


def maintenant_iso():
    """Heure locale avec fuseau, au format du protocole (ex. 2026-12-14T09:30:12.123+01:00)."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class ErreurRPi(Exception):
    """La RPi a répondu ERR : ordre refusé (avant ACK) ou échoué (après ACK)."""

    def __init__(self, code, texte, ordre=None, etat=None):
        super().__init__(f"{code} : {texte}")   # message lisible pour les journaux
        self.code = code                         # ex. "E11"
        self.texte = texte                       # texte de la RPi, affiché à l'opérateur
        self.ordre = ordre                       # numéro de l'ordre concerné
        self.etat = etat                         # état complet de la RPi au moment de l'erreur


class ErreurLiaison(Exception):
    """La liaison TCP est perdue ou une réponse n'arrive pas à temps."""


class ClientRPi:
    """Client unique du protocole v1. Une instance pour tout le programme."""

    def __init__(self, ip=RPI_IP, port=RPI_PORT):
        self.ip = ip                                           # adresse de la RPi
        self.port = port                                       # port TCP
        self.session = maintenant_iso()                        # même texte tant que le programme tourne (§ 4.1)
        self._socket = None                                    # socket TCP ouvert
        self._fichier = None                                   # lecture ligne par ligne du socket
        self._verrou_envoi = threading.Lock()                  # un seul fil écrit à la fois sur le socket
        self._verrou_attente = threading.Lock()                # protège le dictionnaire des attentes
        self._attentes = {}                                    # id -> queue.Queue des réponses ACK/DONE/ERR
        self._file_hello = queue.Queue()                       # réponse au HELLO
        # id unique et croissant (§ 4.2). Départ sur l'heure, pas à 1 : si le PC redémarre pendant un long
        # ordre, l'ancien DONE ne peut pas être pris pour la réponse d'un nouvel ordre de même id
        # (relecture de Julien, écart n° 7).
        self._prochain_id = int(time.time() * 10) % 1_000_000_000
        self._dernier_envoi = 0.0                              # pour savoir quand envoyer PING
        self._arret_fils = threading.Event()                   # demande d'arrêt des fils
        self.connecte = False                                  # vrai entre HELLO réussi et coupure
        self.etat = {}                                         # dernier état connu de la RPi (§ 7)
        self.evenements = queue.Queue()                        # EVT reçus, pour qui veut les traiter à part
        self._abonnes = []                                     # fonctions appelées à chaque changement d'état

    # ------------------------------------------------------------------ connexion
    def connecter(self):
        """Ouvre le TCP, démarre les fils, fait HELLO. Lève ErreurLiaison ou ErreurRPi."""
        self.fermer()                                          # repart propre si une ancienne liaison traîne
        self._arret_fils.clear()                               # les fils peuvent tourner
        s = socket.create_connection((self.ip, self.port), timeout=DELAI_CONNEXION_S)
        s.settimeout(None)                                     # ensuite : lecture bloquante dans son fil
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # messages courts envoyés tout de suite
        self._socket = s                                       # garde le socket
        self._fichier = s.makefile("r", encoding="utf-8", newline="\n")  # lecture par lignes
        while not self._file_hello.empty():                    # vide une vieille réponse HELLO éventuelle
            self._file_hello.get_nowait()
        threading.Thread(target=self._boucle_lecture, name="rpi-lecture", daemon=True).start()
        threading.Thread(target=self._boucle_ping, name="rpi-ping", daemon=True).start()
        self._envoyer({"type": "HELLO", "version": PROTOCOLE_VERSION,
                       "session": self.session, "heure_pc": maintenant_iso()})
        try:
            rep = self._file_hello.get(timeout=DELAI_ACK_S)   # attend HELLO ou ERR de la RPi
        except queue.Empty:
            self.fermer()
            raise ErreurLiaison("pas de réponse au HELLO")
        if rep.get("type") == "ERR":                           # ex. E06 version différente
            self.fermer()
            raise ErreurRPi(rep.get("code"), rep.get("texte", ""), etat=rep.get("etat"))
        self.connecte = True                                   # liaison prête
        self._mettre_a_jour_etat(rep.get("etat"))              # état complet reçu avec HELLO
        return rep                                             # utile pour lire heure_rpi

    def fermer(self):
        """Ferme la liaison et réveille tous les fils qui attendent une réponse."""
        self._arret_fils.set()                                 # arrête PING et lecture
        self.connecte = False
        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)        # débloque le fil de lecture
            except OSError:
                pass
            self._socket.close()
        self._socket = None
        self._reveiller_attentes("liaison fermée")             # chaque ordre en attente reçoit une erreur

    def abonner(self, fonction):
        """fonction(etat, message) sera appelée à chaque nouvel état (DONE, ERR, EVT, HELLO)."""
        self._abonnes.append(fonction)

    # ------------------------------------------------------------------ envoi / réception
    def _envoyer(self, message):
        """Envoie un objet JSON terminé par \\n. Un seul fil à la fois."""
        ligne = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
        with self._verrou_envoi:
            if self._socket is None:
                raise ErreurLiaison("pas de liaison avec la RPi")
            try:
                self._socket.sendall(ligne)                    # envoie toute la ligne
            except OSError as e:
                raise ErreurLiaison(f"envoi impossible : {e}")
            self._dernier_envoi = time.monotonic()             # remet à zéro le compteur de PING

    def _boucle_ping(self):
        """Envoie PING si rien n'est parti depuis PING_PERIODE_S (sinon la RPi passe en E24 après 3 s)."""
        while not self._arret_fils.wait(0.1):                  # vérifie 10 fois par seconde
            if time.monotonic() - self._dernier_envoi >= PING_PERIODE_S:
                try:
                    self._envoyer({"type": "PING"})
                except ErreurLiaison:
                    return                                     # la lecture verra la coupure

    def _boucle_lecture(self):
        """Lit toutes les lignes de la RPi et les range. Tourne jusqu'à la coupure."""
        fichier = self._fichier                                # copie locale : fermer() peut remettre à None
        try:
            for ligne in fichier:                              # une ligne = un message
                if len(ligne) > TAILLE_MAX_LIGNE:
                    continue                                   # message trop long : ignoré
                try:
                    msg = json.loads(ligne)
                except json.JSONDecodeError:
                    continue                                   # ligne illisible : ignorée
                self._ranger(msg)
        except (OSError, ValueError):
            pass                                               # socket fermé pendant la lecture
        if not self._arret_fils.is_set():                      # coupure non demandée
            self.connecte = False
            self._reveiller_attentes("liaison perdue")
            self._prevenir({"type": "LIAISON", "connecte": False})

    def _ranger(self, msg):
        """Trie un message reçu selon son type."""
        t = msg.get("type")
        if "etat" in msg:
            self._mettre_a_jour_etat(msg["etat"])              # chaque message peut porter l'état complet
        if t == "HELLO" or (t == "ERR" and msg.get("id") is None and not self.connecte):
            self._file_hello.put(msg)                          # réponse à notre HELLO
        elif t in ("ACK", "DONE", "ERR"):
            with self._verrou_attente:
                file = self._attentes.get(msg.get("id"))
            if file is not None:
                file.put(msg)                                  # le fil qui a envoyé cet id le recevra
        elif t == "EVT":
            self._evt_vers_etat(msg)                           # PROGRESSION met à jour position / angle
            self.evenements.put(msg)
            self._prevenir(msg)
            if msg.get("code") == "DEFAUT" and (msg.get("detail") or {}).get("code") == "E24":
                self._refaire_hello("E24 : la RPi a perdu la liaison")
        if t == "ERR" and msg.get("code") == "E05" and self.connecte:
            self._refaire_hello("E05 : la RPi attend un nouveau HELLO")
        # PONG : rien à faire, sa simple arrivée prouve que la RPi vit

    def _refaire_hello(self, raison):
        """Après E24, la RPi garde la liaison ouverte mais répond E05 à tout tant qu'il n'y a pas de
        nouveau HELLO (relecture de Julien, écart n° 12). On ferme : surveiller_liaison() (main.py)
        reconnecte aussitôt avec la MÊME session. Le défaut E24 reste à ACQUITTER par l'opérateur."""
        if not self.connecte:
            return                                             # déjà en cours de reconnexion
        vieux = self._socket                                   # la liaison à fermer (pas une future)
        self._arret_fils.set()                                 # PING et lecture s'arrêtent sans bruit
        if vieux is not None:
            try:
                vieux.shutdown(socket.SHUT_RDWR)               # la lecture sort de sa boucle
            except OSError:
                pass
        self._reveiller_attentes(raison)                       # l'ordre en attente reçoit ErreurLiaison
        self.connecte = False                                  # EN DERNIER : surveiller_liaison peut reconnecter
        self._prevenir({"type": "LIAISON", "connecte": False, "texte": raison})

    def _evt_vers_etat(self, msg):
        """Un EVT PROGRESSION sans état complet met quand même à jour position et angle."""
        if msg.get("code") == "PROGRESSION" and "etat" not in msg:
            d = msg.get("detail", {})
            for cle in ("position_mm", "angle_deg"):
                if cle in d:
                    self.etat[cle] = d[cle]

    def _mettre_a_jour_etat(self, etat):
        if etat:
            self.etat = etat                                   # remplace l'état connu
            self._prevenir({"type": "ETAT"})

    def _prevenir(self, msg):
        for f in list(self._abonnes):
            try:
                f(self.etat, msg)
            except Exception:
                pass                                           # un abonné en panne ne doit pas tuer la lecture

    def _reveiller_attentes(self, raison):
        with self._verrou_attente:
            files = list(self._attentes.values())
        for f in files:
            f.put({"type": "_LIAISON", "texte": raison})       # faux message interne : réveille l'attente

    # ------------------------------------------------------------------ ordres
    def ordre(self, numero, params=None, renvoi_id=None):
        """
        Envoie un ordre et attend sa réponse finale. Renvoie le message DONE complet.
        renvoi_id : renvoyer un id déjà utilisé après une reconnexion (§ 6.3) : la RPi ne le refait pas.
        """
        if renvoi_id is None:
            with self._verrou_attente:
                id_ordre = self._prochain_id                   # id unique et croissant
                self._prochain_id += 1
        else:
            id_ordre = renvoi_id
        file = queue.Queue()
        with self._verrou_attente:
            self._attentes[id_ordre] = file                    # le fil de lecture saura où ranger
        try:
            self._envoyer({"type": "ORDRE", "id": id_ordre, "ordre": numero, "params": params or {}})
            rep = self._attendre(file, DELAI_ACK_S, id_ordre)       # ACK, ou ERR si refusé
            if rep["type"] == "ACK":
                limite = float(rep.get("duree_max_s", 60.0)) + MARGE_DONE_S
                rep = self._attendre(file, limite, id_ordre)              # DONE ou ERR
            if rep["type"] == "ERR":
                raise ErreurRPi(rep.get("code"), rep.get("texte", ""), numero, rep.get("etat"))
            if rep["type"] != "DONE":
                raise ErreurLiaison(f"réponse inattendue : {rep}")
            return rep
        finally:
            with self._verrou_attente:
                self._attentes.pop(id_ordre, None)             # plus personne n'attend cet id

    def _attendre(self, file, delai, id_ordre):
        try:
            rep = file.get(timeout=delai)
        except queue.Empty:
            raise ErreurLiaison(f"ordre {id_ordre} : pas de réponse en {delai:.0f} s")
        if rep["type"] == "_LIAISON":
            raise ErreurLiaison(f"ordre {id_ordre} : {rep['texte']}")
        return rep

    # ------------------------------------------------------------------ fonctions simples (§ 12)
    # Chaque fonction renvoie le dictionnaire "resultat" de DONE.
    # Un paramètre à None n'est pas envoyé : la RPi prend sa valeur par défaut (py de la RPi).
    def _o(self, numero, **params):
        params = {k: v for k, v in params.items() if v is not None}
        return self.ordre(numero, params).get("resultat", {})

    def lire_etat(self):
        return self._o(ETAT)

    def origine(self, vitesse_mm_s=None):
        return self._o(ORIGINE, vitesse_mm_s=vitesse_mm_s)

    def translation_abs(self, position_mm, vitesse_mm_s=None, stabilisation_s=None):
        return self._o(TRANSLATION_ABS, position_mm=float(position_mm),
                       vitesse_mm_s=vitesse_mm_s, stabilisation_s=stabilisation_s)

    def translation_rel(self, distance_mm, vitesse_mm_s=None, stabilisation_s=None):
        return self._o(TRANSLATION_REL, distance_mm=float(distance_mm),
                       vitesse_mm_s=vitesse_mm_s, stabilisation_s=stabilisation_s)

    def rotation_rel(self, angle_deg, vitesse_deg_s=None, stabilisation_s=None):
        return self._o(ROTATION_REL, angle_deg=float(angle_deg),
                       vitesse_deg_s=vitesse_deg_s, stabilisation_s=stabilisation_s)

    def mandrin_serrer(self, duree_s=None):
        return self._o(MANDRIN_SERRER, duree_s=duree_s)

    def mandrin_desserrer(self, duree_s=None):
        return self._o(MANDRIN_DESSERRER, duree_s=duree_s)

    def coupe(self, attente_avant_s=None, duree_coupe_s=None, attente_apres_s=None):
        return self._o(COUPE, attente_avant_s=attente_avant_s,
                       duree_coupe_s=duree_coupe_s, attente_apres_s=attente_apres_s)

    def arret(self):
        return self._o(ARRET)                                  # toujours accepté, même pendant un ordre

    def acquitter(self):
        return self._o(ACQUITTER)

    def zero_rotation(self):
        return self._o(ZERO_ROTATION)
