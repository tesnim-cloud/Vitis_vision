# -*- coding: utf-8 -*-
"""
serveur.py : transport TCP. Un objet JSON par ligne, HELLO, PING / PONG, chien de
garde, EVT, un seul client. Séparé du service d'ordres (executeur.py).

Écrit par la tâche N8 (11/12/2026, rattrapage par la session N6).
Référence : rpi/PROTOCOLE.md § 2, § 4. Logique : rpi/LOGIQUE.md § 2, § 6.

Fils :
  - « reseau-accueil » : accepte les connexions ; une 2e connexion pendant que
    la 1re vit reçoit un ERR puis est fermée (P § 2 : un seul client) ;
  - « reseau-lecture » : lit les lignes du client, répond HELLO / PONG, passe
    les ORDRE à executeur.soumettre() ;
  - « reseau-ecriture » : vide la file de sortie vers le client (les réponses
    et EVT de tous les fils passent par elle : un seul écrivain sur la socket) ;
  - « chien-de-garde » : sans message du PC depuis CHIEN_DE_GARDE_S après un
    HELLO → executeur.liaison_perdue() (E24) et fermeture de la connexion.

Rien de ce qui arrive du réseau n'est exécuté : seuls les types HELLO, PING et
ORDRE sont reconnus ; le contenu est vérifié par l'exécuteur.
"""

from __future__ import annotations

import json
import queue
import socket
import threading
import time
from datetime import datetime

from vitis_rpi import base as base_mod
from vitis_rpi import config as cfg
from vitis_rpi import journal

_log = journal.obtenir("serveur")

_FIN = object()


def _ligne(message: dict) -> bytes:
    return (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def ecart_heure_s(heure_pc: str | None) -> float | None:
    """Heure du PC − heure de la RPi (s), ou None si l'heure du PC est illisible."""
    if not isinstance(heure_pc, str):
        return None
    try:
        pc = datetime.fromisoformat(heure_pc)
    except ValueError:
        return None
    if pc.tzinfo is None:
        pc = pc.astimezone()
    return round((pc - datetime.now().astimezone()).total_seconds(), 3)


class _Connexion:
    """Un client : socket, file de sortie, état du HELLO."""

    def __init__(self, sock: socket.socket, adresse) -> None:
        self.sock = sock
        self.adresse = adresse
        self.sortie: queue.Queue = queue.Queue()
        self.hello_fait = False
        self.debut = time.monotonic()
        self.session: str | None = None
        self.fermee = threading.Event()
        self.fils: list[threading.Thread] = []

    def envoyer(self, message: dict) -> None:
        if not self.fermee.is_set():
            self.sortie.put(message)

    def fermer(self) -> None:
        if self.fermee.is_set():
            return
        self.fermee.set()
        self.sortie.put(_FIN)
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class Serveur:
    """Serveur TCP du protocole (P § 2). Un client à la fois.

    Paramètres :
      executeur : executeur.Executeur (démarré à part) ;
      adresse   : adresse d'écoute (défaut : ADRESSE_ECOUTE, l'Ethernet seulement) ;
      port      : port (défaut PORT_ECOUTE ; 0 = port libre choisi par le système, tests).
    """

    def __init__(self, executeur, adresse: str | None = None, port: int | None = None) -> None:
        self.executeur = executeur
        self.adresse = cfg.ADRESSE_ECOUTE if adresse is None else adresse
        self.port = cfg.PORT_ECOUTE if port is None else port
        self._ecoute: socket.socket | None = None
        self._client: _Connexion | None = None
        self._verrou = threading.Lock()
        self._stop = threading.Event()
        self._fils: list[threading.Thread] = []
        self._dernier_message = time.monotonic()
        self._surveiller = False        # chien de garde armé (après HELLO, jusqu'à E24)
        executeur._envoyer = self.envoyer   # toutes les réponses et EVT passent par ici

    # ═══════════════════════════════════════════════════════════════════════
    #  Cycle de vie
    # ═══════════════════════════════════════════════════════════════════════

    def demarrer(self) -> None:
        ecoute = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        ecoute.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        ecoute.bind((self.adresse, self.port))
        ecoute.listen(2)
        ecoute.settimeout(0.2)
        self._ecoute = ecoute
        self.port = ecoute.getsockname()[1]
        _log.info("écoute sur %s:%d", self.adresse, self.port)
        for nom, cible in (("reseau-accueil", self._accueil), ("chien-de-garde", self._chien_de_garde)):
            fil = threading.Thread(target=cible, name=nom, daemon=True)
            fil.start()
            self._fils.append(fil)

    def arreter(self) -> None:
        self._stop.set()
        if self._ecoute is not None:
            try:
                self._ecoute.close()
            except OSError:
                pass
        with self._verrou:
            client = self._client
        if client is not None:
            client.fermer()
            for fil in client.fils:
                fil.join(2.0)
        for fil in self._fils:
            fil.join(2.0)

    @property
    def client_connecte(self) -> bool:
        with self._verrou:
            return self._client is not None and not self._client.fermee.is_set()

    def envoyer(self, message: dict) -> None:
        """Appelée par tous les fils. Sans client avec HELLO fait : message perdu
        (les réponses finales restent en base, renvoyées si l'id est renvoyé)."""
        with self._verrou:
            client = self._client
        if client is not None and client.hello_fait:
            client.envoyer(message)

    # ═══════════════════════════════════════════════════════════════════════
    #  Fils
    # ═══════════════════════════════════════════════════════════════════════

    def _accueil(self) -> None:
        while not self._stop.is_set():
            try:
                sock, adresse = self._ecoute.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            with self._verrou:
                occupe = self._client is not None and not self._client.fermee.is_set()
                if not occupe:
                    client = _Connexion(sock, adresse)
                    self._client = client
            if occupe:
                _log.warning("connexion de %s refusée : un client est déjà connecté", adresse)
                try:
                    sock.sendall(_ligne({"type": "ERR", "id": None, "ordre": None, "code": "E04",
                                         "texte": "un client est déjà connecté (un seul à la fois)"}))
                except OSError:
                    pass
                sock.close()
                continue
            _log.info("client connecté : %s", adresse)
            for nom, cible in (("reseau-lecture", self._lecture), ("reseau-ecriture", self._ecriture)):
                fil = threading.Thread(target=cible, args=(client,), name=nom, daemon=True)
                client.fils.append(fil)
                fil.start()

    def _ecriture(self, client: _Connexion) -> None:
        while True:
            message = client.sortie.get()
            if message is _FIN:
                return
            try:
                client.sock.sendall(_ligne(message))
            except (OSError, TypeError, ValueError) as erreur:
                _log.warning("envoi impossible vers %s : %s", client.adresse, erreur)
                client.fermer()
                return

    def _lecture(self, client: _Connexion) -> None:
        tampon = b""
        try:
            while not client.fermee.is_set():
                try:
                    morceau = client.sock.recv(4096)
                except OSError:
                    break
                if not morceau:
                    break
                tampon += morceau
                while b"\n" in tampon:
                    ligne, tampon = tampon.split(b"\n", 1)
                    if len(ligne) > cfg.TAILLE_MAX_LIGNE_OCTETS:
                        self._refus_direct(client, "E01", "ligne trop longue")
                        client.fermer()
                        return
                    if ligne.strip():
                        self._traiter_ligne(client, ligne)
                if len(tampon) > cfg.TAILLE_MAX_LIGNE_OCTETS:
                    self._refus_direct(client, "E01", "ligne trop longue (sans fin de ligne)")
                    client.fermer()
                    return
        finally:
            _log.info("client déconnecté : %s", client.adresse)
            client.fermer()

    def _chien_de_garde(self) -> None:
        while not self._stop.wait(0.1):
            with self._verrou:
                client = self._client
            if (client is not None and not client.hello_fait and not client.fermee.is_set()
                    and time.monotonic() - client.debut > cfg.DELAI_HELLO_S):
                # Une connexion muette ne doit pas garder la seule place (revue N10).
                _log.warning("connexion de %s fermée : pas de HELLO en %.0f s", client.adresse, cfg.DELAI_HELLO_S)
                client.fermer()
            if self._surveiller and time.monotonic() - self._dernier_message > cfg.CHIEN_DE_GARDE_S:
                self._surveiller = False
                _log.error("chien de garde : aucun message du PC depuis %.1f s", cfg.CHIEN_DE_GARDE_S)
                self.executeur.liaison_perdue(f"aucun message du PC depuis {cfg.CHIEN_DE_GARDE_S} s")
                with self._verrou:
                    client = self._client
                if client is not None:
                    client.fermer()

    # ═══════════════════════════════════════════════════════════════════════
    #  Messages
    # ═══════════════════════════════════════════════════════════════════════

    def _refus_direct(self, client: _Connexion, code: str, texte: str) -> None:
        """ERR hors exécuteur (avant HELLO, version, format)."""
        client.envoyer({"type": "ERR", "id": None, "ordre": None, "code": code, "texte": texte,
                        "etat": self.executeur.etat()})

    def _traiter_ligne(self, client: _Connexion, ligne: bytes) -> None:
        self._dernier_message = time.monotonic()
        try:
            message = json.loads(ligne.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as erreur:
            self._refus_direct(client, "E01", f"JSON invalide : {erreur}")
            return
        if not isinstance(message, dict):
            self._refus_direct(client, "E01", "objet JSON attendu")
            return
        genre = message.get("type")
        if genre == "PING":
            client.envoyer({"type": "PONG", "heure_rpi": base_mod.maintenant_iso()})
        elif genre == "HELLO":
            self._hello(client, message)
        elif not client.hello_fait:
            client.envoyer({"type": "ERR", "id": message.get("id"), "ordre": message.get("ordre"),
                            "code": "E05", "texte": "HELLO attendu d'abord", "etat": self.executeur.etat()})
        else:
            # ORDRE ou type inconnu : l'exécuteur vérifie et répond (E01 si le type n'est pas ORDRE).
            self.executeur.soumettre(message, client.session)

    def _hello(self, client: _Connexion, message: dict) -> None:
        version = message.get("version")
        if version != cfg.VERSION_PROTOCOLE:
            client.envoyer({"type": "ERR", "id": None, "ordre": None, "code": "E06",
                            "texte": f"version {version!r} : la RPi parle la version {cfg.VERSION_PROTOCOLE}",
                            "etat": self.executeur.etat()})
            # Laisser partir l'ERR avant de fermer.
            threading.Timer(0.2, client.fermer).start()
            return
        session = message.get("session")
        if not isinstance(session, str) or not session:
            self._refus_direct(client, "E03", "HELLO : session (texte non vide) attendue")
            return
        heure_pc = message.get("heure_pc")
        ecart = ecart_heure_s(heure_pc)
        if self.executeur.heure_source != "internet" and ecart is not None:
            # [D 10/12] heure du PC si pas d'Internet : l'écart est enregistré, l'horloge
            # système n'est pas changée par ce programme [H].
            self.executeur.heure_source = "pc"
        client.session = session
        self.executeur.nouvelle_session(session, heure_pc=heure_pc if isinstance(heure_pc, str) else None,
                                        ecart_s=ecart)
        _log.info("HELLO : session %r, écart d'heure PC − RPi %s s", session, ecart)
        client.envoyer({"type": "HELLO", "version": cfg.VERSION_PROTOCOLE,
                        "heure_rpi": base_mod.maintenant_iso(), "etat": self.executeur.etat()})
        client.hello_fait = True
        self._dernier_message = time.monotonic()
        self._surveiller = True
