# -*- coding: utf-8 -*-
"""
vitis_client.py : module client du PC vision pour parler à la RPi (protocole v1).

Écrit par la tâche N8 (11/12/2026, rattrapage par la session N6), pour Tesnim.
Référence : rpi/PROTOCOLE.md (§ 10 et § 12 surtout). Bibliothèque standard seule :
ce fichier peut être copié tel quel dans le programme du PC.

Utilisation (dans le fil du cycle, jamais dans celui de l'IHM ni de la caméra) :

    from vitis_client import ClientRPi, ErreurRPi

    rpi = ClientRPi("192.168.10.2")        # 127.0.0.1 avec le simulateur
    rpi.connecter()                        # HELLO, fil de lecture, PING automatique
    rpi.origine()                          # bloque jusqu'au DONE ; ErreurRPi sur ERR
    rpi.mandrin_serrer()
    rpi.translation_abs(120.0)             # renvoie le "resultat" du DONE
    try:
        rpi.rotation_rel(10.0)
    except ErreurRPi as e:
        print(e.code, e.texte)             # ex. E14 : en défaut
    evt = rpi.evenements.get(timeout=1)    # EVT CAPTEUR / DEFAUT / PUISSANCE / PROGRESSION
    rpi.fermer()

Ce que fait le module (P § 10) :
  - un fil de lecture range les réponses par id, met les EVT dans `evenements`
    (queue.Queue) et garde le dernier état reçu (`dernier_etat`) ;
  - un fil envoie PING toutes les PERIODE_PING_S quand rien d'autre n'est parti ;
  - chaque fonction d'ordre est bloquante : elle attend DONE (renvoie le
    résultat) ou ERR (lève ErreurRPi), au plus `duree_max_s` de l'ACK + une marge ;
  - `arret()` peut être appelé depuis n'importe quel fil, pendant un autre ordre ;
  - les id sont uniques et croissants dans la session ; la session est gardée
    à la reconnexion (`reconnecter()`), pour que la RPi ne refasse jamais un ordre.
"""

from __future__ import annotations

import json
import queue
import socket
import threading
import time
from datetime import datetime

VERSION_PROTOCOLE = 1
PORT_DEFAUT = 5005
PERIODE_PING_S = 1.0          # P § 4.5
DELAI_REPONSE_S = 5.0         # attente de l'ACK ou d'une réponse immédiate
MARGE_DUREE_S = 5.0           # ajoutée à duree_max_s de l'ACK

# Numéros des ordres (P § 5).
ETAT, ORIGINE, TRANSLATION_ABS, TRANSLATION_REL, ROTATION_REL = 0, 1, 2, 3, 4
MANDRIN_SERRER, MANDRIN_DESSERRER, COUPE, ARRET, ACQUITTER, ZERO_ROTATION = 5, 6, 7, 8, 9, 10


def _maintenant_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class ErreurRPi(Exception):
    """La RPi a répondu ERR. `code` (P § 8), `texte`, `reponse` complète (avec "etat")."""

    def __init__(self, reponse: dict) -> None:
        self.reponse = reponse
        self.code = reponse.get("code")
        self.texte = reponse.get("texte", "")
        self.etat = reponse.get("etat")
        super().__init__(f"{self.code} : {self.texte}")


class LiaisonPerdue(Exception):
    """Connexion fermée ou réponse pas arrivée à temps. L'ordre a peut-être été
    fait : se reconnecter (`reconnecter()`), lire l'état, puis décider (P § 10.6)."""


class ClientRPi:
    """Client unique de la RPi (un seul client à la fois, P § 2)."""

    def __init__(self, hote: str = "192.168.10.2", port: int = PORT_DEFAUT,
                 session: str | None = None, delai_connexion_s: float = 5.0) -> None:
        self.hote = hote
        self.port = port
        self.session = session or _maintenant_iso()
        self.delai_connexion_s = delai_connexion_s
        self.evenements: queue.Queue = queue.Queue()
        self.dernier_etat: dict | None = None
        self._id_max = 0                           # dernier id utilisé dans la session
        self._verrou_ids = threading.Lock()
        self._sock: socket.socket | None = None
        self._verrou_envoi = threading.Lock()
        self._cond = threading.Condition()
        self._reponses: dict[int, dict] = {}       # id → dernier message (ACK puis DONE / ERR)
        self._sans_id: list[dict] = []             # ERR sans id (format, E05, E06)
        self._hello: dict | None = None
        self._connecte = False
        self._dernier_envoi = 0.0
        self._fils: list[threading.Thread] = []
        self._stop = threading.Event()

    # ═══════════════════════════════════════════════════════════════════════
    #  Connexion
    # ═══════════════════════════════════════════════════════════════════════

    @property
    def connecte(self) -> bool:
        return self._connecte

    def connecter(self) -> dict:
        """Ouvre la connexion, envoie HELLO, renvoie l'état de la RPi."""
        self._stop.clear()
        self._sock = socket.create_connection((self.hote, self.port), timeout=self.delai_connexion_s)
        self._sock.settimeout(None)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._connecte = True
        with self._cond:
            self._hello = None
            self._sans_id.clear()
        for nom, cible in (("rpi-lecture", self._lecture), ("rpi-ping", self._ping)):
            fil = threading.Thread(target=cible, name=nom, daemon=True)
            fil.start()
            self._fils.append(fil)
        self._envoyer({"type": "HELLO", "version": VERSION_PROTOCOLE, "session": self.session,
                       "heure_pc": _maintenant_iso()})
        with self._cond:
            fin = time.monotonic() + DELAI_REPONSE_S
            while self._hello is None and not self._sans_id and self._connecte:
                reste = fin - time.monotonic()
                if reste <= 0:
                    break
                self._cond.wait(reste)
            if self._hello is not None:
                self.dernier_etat = self._hello.get("etat")
                return self.dernier_etat
            erreur = self._sans_id[0] if self._sans_id else None
        self.fermer()
        if erreur is not None:
            raise ErreurRPi(erreur)
        raise LiaisonPerdue("pas de réponse au HELLO")

    def reconnecter(self) -> dict:
        """Après une coupure : même session (P § 10.6). Renvoie l'état."""
        self.fermer()
        return self.connecter()

    def fermer(self) -> None:
        self._stop.set()
        self._connecte = False
        if self._sock is not None:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
            self._sock = None
        for fil in self._fils:
            if fil is not threading.current_thread():
                fil.join(2.0)
        self._fils.clear()
        with self._cond:
            self._cond.notify_all()

    def __enter__(self) -> "ClientRPi":
        self.connecter()
        return self

    def __exit__(self, *_exc) -> None:
        self.fermer()

    # ═══════════════════════════════════════════════════════════════════════
    #  Ordres (bloquants)
    # ═══════════════════════════════════════════════════════════════════════

    def envoyer_ordre(self, ordre: int, params: dict | None = None, id_ordre: int | None = None) -> dict:
        """Envoie un ordre et attend sa réponse finale. Renvoie le DONE complet ;
        lève ErreurRPi (ERR) ou LiaisonPerdue. `id_ordre` : seulement pour
        renvoyer un ordre déjà envoyé après une reconnexion (P § 6.3)."""
        with self._verrou_ids:
            # Un id donné à la main fait aussi avancer le compteur : jamais deux ordres sous le même id.
            id_ordre = self._id_max + 1 if id_ordre is None else id_ordre
            self._id_max = max(self._id_max, id_ordre)
        message = {"type": "ORDRE", "id": id_ordre, "ordre": ordre,
                   "params": {k: v for k, v in (params or {}).items() if v is not None}}
        with self._cond:
            self._reponses.pop(id_ordre, None)
        self._envoyer(message)
        limite = time.monotonic() + DELAI_REPONSE_S
        with self._cond:
            while True:
                reponse = self._reponses.get(id_ordre)
                if reponse is not None and reponse["type"] in ("DONE", "ERR"):
                    del self._reponses[id_ordre]
                    break
                if reponse is not None and reponse["type"] == "ACK" and "_limite" not in reponse:
                    reponse["_limite"] = time.monotonic() + float(reponse.get("duree_max_s", 0)) + MARGE_DUREE_S
                    limite = reponse["_limite"]
                if not self._connecte:
                    raise LiaisonPerdue(f"connexion fermée pendant l'ordre {id_ordre}")
                reste = limite - time.monotonic()
                if reste <= 0:
                    raise LiaisonPerdue(f"pas de réponse à l'ordre {id_ordre} dans le délai")
                self._cond.wait(min(reste, 0.5))
        if "etat" in reponse:
            self.dernier_etat = reponse["etat"]
        if reponse["type"] == "ERR":
            raise ErreurRPi(reponse)
        return reponse

    def _resultat(self, ordre: int, **params) -> dict:
        return self.envoyer_ordre(ordre, params).get("resultat", {})

    def etat(self) -> dict:
        """Ordre 0 : état complet (P § 7)."""
        return self._resultat(ETAT)

    def origine(self, vitesse_mm_s: float | None = None) -> dict:
        """Ordre 1 : prise d'origine. Résultat : position_mm, course_mm."""
        return self._resultat(ORIGINE, vitesse_mm_s=vitesse_mm_s)

    def translation_abs(self, position_mm: float, vitesse_mm_s: float | None = None,
                        stabilisation_s: float | None = None) -> dict:
        """Ordre 2. Résultat : position_mm atteinte, pas."""
        return self._resultat(TRANSLATION_ABS, position_mm=position_mm, vitesse_mm_s=vitesse_mm_s,
                              stabilisation_s=stabilisation_s)

    def translation_rel(self, distance_mm: float, vitesse_mm_s: float | None = None,
                        stabilisation_s: float | None = None) -> dict:
        """Ordre 3 (distance signée)."""
        return self._resultat(TRANSLATION_REL, distance_mm=distance_mm, vitesse_mm_s=vitesse_mm_s,
                              stabilisation_s=stabilisation_s)

    def rotation_rel(self, angle_deg: float, vitesse_deg_s: float | None = None,
                     stabilisation_s: float | None = None) -> dict:
        """Ordre 4 (angle signé). Résultat : angle_deg cumulé."""
        return self._resultat(ROTATION_REL, angle_deg=angle_deg, vitesse_deg_s=vitesse_deg_s,
                              stabilisation_s=stabilisation_s)

    def mandrin_serrer(self, duree_s: float | None = None) -> dict:
        return self._resultat(MANDRIN_SERRER, duree_s=duree_s)

    def mandrin_desserrer(self, duree_s: float | None = None) -> dict:
        return self._resultat(MANDRIN_DESSERRER, duree_s=duree_s)

    def coupe(self, attente_avant_s: float | None = None, duree_coupe_s: float | None = None,
              attente_apres_s: float | None = None) -> dict:
        """Ordre 7 : demande le mandrin serré (sinon ErreurRPi E13)."""
        return self._resultat(COUPE, attente_avant_s=attente_avant_s, duree_coupe_s=duree_coupe_s,
                              attente_apres_s=attente_apres_s)

    def arret(self) -> dict:
        """Ordre 8 : appelable depuis n'importe quel fil. L'ordre en cours finit en E23."""
        return self._resultat(ARRET)

    def acquitter(self) -> dict:
        """Ordre 9 : ErreurRPi si une cause de défaut est toujours là."""
        return self._resultat(ACQUITTER)

    def zero_rotation(self) -> dict:
        return self._resultat(ZERO_ROTATION)

    # ═══════════════════════════════════════════════════════════════════════
    #  Fils
    # ═══════════════════════════════════════════════════════════════════════

    def _envoyer(self, message: dict) -> None:
        donnees = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
        with self._verrou_envoi:
            if self._sock is None or not self._connecte:
                raise LiaisonPerdue("pas connecté")
            try:
                self._sock.sendall(donnees)
            except OSError as erreur:
                self._perdre()
                raise LiaisonPerdue(f"envoi impossible : {erreur}") from None
            self._dernier_envoi = time.monotonic()

    def _perdre(self) -> None:
        self._connecte = False
        with self._cond:
            self._cond.notify_all()

    def _ping(self) -> None:
        while not self._stop.wait(0.1):
            if self._connecte and time.monotonic() - self._dernier_envoi >= PERIODE_PING_S:
                try:
                    self._envoyer({"type": "PING"})
                except LiaisonPerdue:
                    return

    def _lecture(self) -> None:
        tampon = b""
        sock = self._sock
        try:
            while not self._stop.is_set():
                try:
                    morceau = sock.recv(65536)
                except OSError:
                    break
                if not morceau:
                    break
                tampon += morceau
                while b"\n" in tampon:
                    ligne, tampon = tampon.split(b"\n", 1)
                    if ligne.strip():
                        self._traiter(json.loads(ligne.decode("utf-8")))
        finally:
            self._perdre()

    def _traiter(self, message: dict) -> None:
        genre = message.get("type")
        if genre == "EVT":
            if "etat" in message:
                self.dernier_etat = message["etat"]
            self.evenements.put(message)
            return
        if genre == "PONG":
            return
        with self._cond:
            if genre == "HELLO":
                self._hello = message
            elif genre in ("ACK", "DONE", "ERR") and message.get("id") is not None:
                self._reponses[message["id"]] = message
            elif genre == "ERR":
                self._sans_id.append(message)
            self._cond.notify_all()
