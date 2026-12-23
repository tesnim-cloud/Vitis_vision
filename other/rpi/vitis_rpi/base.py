# -*- coding: utf-8 -*-
"""
base.py : état persistant (position, destination) et base SQLite (ordres,
événements, mesures, sessions).

Écrit par la tâche N3 (10/12/2026). Logique : rpi/LOGIQUE.md § 4, § 5, § 6.
Hors git : rpi/donnees/ (rpi/.gitignore).

1. État persistant (`donnees/etat.json`, D 09/12) :
   - écrit AVANT chaque mouvement (position connue + destination, en_mouvement
     vrai), à la fin, à chaque défaut ; jamais pendant le mouvement ;
   - écriture atomique : fichier temporaire, fsync, os.replace, fsync du dossier ;
   - relu au démarrage comme une INDICATION seulement : `bilan_demarrage()`.
2. Base SQLite (`donnees/vitis_rpi.db`, P § 1 point 7 : « la RPi enregistre tout ») :
   - ordres : un enregistrement par (session, id) ; sert aussi à ne jamais
     refaire un ordre déjà reçu (P § 6.3) ;
   - événements et mesures : écrits par un fil dédié [H], pour que le fil des
     entrées ou le fil réseau n'attendent jamais la carte SD ;
   - base illisible au démarrage : mise de côté (renommée), base neuve [H].
"""

from __future__ import annotations

import json
import math
import os
import queue
import sqlite3
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from vitis_rpi import config as cfg
from vitis_rpi import journal

log = journal.obtenir("base")

VERSION_SCHEMA = 1


def maintenant_iso() -> str:
    """Heure locale avec fuseau, à la milliseconde (format du protocole)."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _json(valeur: Any) -> str | None:
    if valeur is None:
        return None
    return json.dumps(valeur, ensure_ascii=False, separators=(",", ":"))


def _depuis_json(texte: str | None) -> Any:
    return None if texte is None else json.loads(texte)


# ═══════════════════════════════════════════════════════════════════════════
#  1. ÉTAT PERSISTANT
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class EtatPersistant:
    """Contenu de etat.json (LOGIQUE.md § 4). Positions en mm, angle en degrés.

    `position_mm` / `destination_mm` valent None si inconnues (jamais d'origine).
    """
    position_mm: float | None = None
    destination_mm: float | None = None
    origine_faite: bool = False
    en_mouvement: bool = False
    angle_deg: float = 0.0
    heure: str = ""

    def vers_dict(self) -> dict:
        return asdict(self)


class ErreurEtat(Exception):
    """etat.json absent, illisible ou incohérent."""


def _nombre_ou_none(donnees: dict, cle: str) -> float | None:
    valeur = donnees.get(cle)
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur):
        raise ErreurEtat(f"{cle} n'est pas un nombre fini : {valeur!r}")
    return float(valeur)


def etat_depuis_dict(donnees: Any) -> EtatPersistant:
    """Contrôle strict : tout champ de mauvais type rend l'état illisible."""
    if not isinstance(donnees, dict):
        raise ErreurEtat("le contenu n'est pas un objet JSON")
    for cle in ("origine_faite", "en_mouvement"):
        if not isinstance(donnees.get(cle), bool):
            raise ErreurEtat(f"{cle} absent ou pas booléen")
    angle = _nombre_ou_none(donnees, "angle_deg")
    heure = donnees.get("heure", "")
    return EtatPersistant(
        position_mm=_nombre_ou_none(donnees, "position_mm"),
        destination_mm=_nombre_ou_none(donnees, "destination_mm"),
        origine_faite=donnees["origine_faite"],
        en_mouvement=donnees["en_mouvement"],
        angle_deg=0.0 if angle is None else angle,
        heure=heure if isinstance(heure, str) else "",
    )


def ecrire_etat(etat: EtatPersistant, chemin: Path | str | None = None) -> None:
    """Écriture atomique : temporaire dans le même dossier, fsync, os.replace.

    Une coupure de courant laisse soit l'ancien fichier, soit le nouveau, jamais
    un fichier à moitié écrit. Lève OSError si le disque refuse (l'appelant
    refuse alors le mouvement : on ne bouge pas sans avoir noté la destination).
    """
    chemin = Path(chemin) if chemin is not None else cfg.CHEMIN_ETAT
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if not etat.heure:
        etat.heure = maintenant_iso()
    texte = json.dumps(etat.vers_dict(), ensure_ascii=False, indent=1)
    temporaire = chemin.with_name(chemin.name + ".tmp")
    with open(temporaire, "w", encoding="utf-8") as f:
        f.write(texte)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporaire, chemin)
    _fsync_dossier(chemin.parent)


def _fsync_dossier(dossier: Path) -> None:
    """Rend le renommage durable (Linux). Sans objet sous Windows (PC de test)."""
    if os.name != "posix":
        return
    descripteur = os.open(dossier, os.O_RDONLY)
    try:
        os.fsync(descripteur)
    finally:
        os.close(descripteur)


def lire_etat(chemin: Path | str | None = None) -> EtatPersistant:
    """Relit etat.json. Lève ErreurEtat si absent, illisible ou incohérent."""
    chemin = Path(chemin) if chemin is not None else cfg.CHEMIN_ETAT
    try:
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ErreurEtat(f"{chemin.name} absent") from None
    except (OSError, UnicodeDecodeError) as erreur:
        raise ErreurEtat(f"{chemin.name} illisible : {erreur}") from None
    try:
        donnees = json.loads(texte)
    except json.JSONDecodeError as erreur:
        raise ErreurEtat(f"{chemin.name} : JSON invalide ({erreur})") from None
    return etat_depuis_dict(donnees)


@dataclass
class BilanDemarrage:
    """Ce que le démarrage tire de etat.json (LOGIQUE.md § 4).

    - `fiable` : l'état a été écrit à l'arrêt (en_mouvement faux) avec une
      position connue ; la prise d'origine peut aller vite jusqu'à
      position − MARGE_ORIGINE_RAPIDE_MM.
    - `intervalle_mm` : (min, max) où le chariot devrait être, None si inconnu.
    - `origine_faite` : TOUJOURS faux (le chariot a pu être poussé à la main).
    - `angle_deg` : toujours 0 (la rotation n'a pas d'angle absolu, [H]).
    - `angle_precedent_deg` : angle relu, pour le journal seulement.
    """
    fiable: bool
    position_mm: float | None
    intervalle_mm: tuple[float, float] | None
    raison: str
    angle_precedent_deg: float | None = None
    origine_faite: bool = False
    angle_deg: float = 0.0


def bilan_demarrage(chemin: Path | str | None = None) -> BilanDemarrage:
    """Relit l'état et dit ce qu'on peut en croire. Ne lève jamais d'exception."""
    try:
        etat = lire_etat(chemin)
    except ErreurEtat as erreur:
        return BilanDemarrage(False, None, None, f"état inconnu : {erreur}")

    if etat.position_mm is None:
        return BilanDemarrage(False, None, None, "position jamais connue (origine jamais faite)",
                              etat.angle_deg)
    if not etat.origine_faite:
        # Position comptée sans origine valable : ne pas s'y fier.
        return BilanDemarrage(False, etat.position_mm, None,
                              "position enregistrée sans origine valable", etat.angle_deg)
    if not etat.en_mouvement:
        p = etat.position_mm
        return BilanDemarrage(True, p, (p, p), "arrêt propre enregistré", etat.angle_deg)
    if etat.destination_mm is None:
        return BilanDemarrage(False, etat.position_mm, None,
                              "coupure en mouvement, destination inconnue", etat.angle_deg)
    bas = min(etat.position_mm, etat.destination_mm)
    haut = max(etat.position_mm, etat.destination_mm)
    return BilanDemarrage(False, etat.position_mm, (bas, haut),
                          "coupure en mouvement : chariot entre la position et la destination",
                          etat.angle_deg)


# ═══════════════════════════════════════════════════════════════════════════
#  2. BASE SQLITE
# ═══════════════════════════════════════════════════════════════════════════

# Statuts d'un ordre dans la base.
STATUT_RECU = "recu"            # reçu, en cours de vérification (pas encore d'ACK)
STATUT_EN_COURS = "en_cours"    # ACK envoyé
STATUT_DONE = "DONE"
STATUT_ERR = "ERR"
STATUT_INTERROMPU = "interrompu"  # programme arrêté pendant l'ordre (vu au démarrage suivant)
STATUTS_FINAUX = (STATUT_DONE, STATUT_ERR, STATUT_INTERROMPU)

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    cle     TEXT PRIMARY KEY,
    valeur  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    num           INTEGER PRIMARY KEY AUTOINCREMENT,
    session       TEXT NOT NULL,
    heure_rpi     TEXT NOT NULL,
    heure_pc      TEXT,
    ecart_s       REAL,            -- heure PC − heure RPi au HELLO
    details       TEXT
);
CREATE TABLE IF NOT EXISTS ordres (
    num             INTEGER PRIMARY KEY AUTOINCREMENT,
    session         TEXT NOT NULL,
    id_ordre        INTEGER NOT NULL,
    ordre           INTEGER,
    parametres      TEXT,          -- JSON reçu
    statut          TEXT NOT NULL,
    recu            TEXT NOT NULL,
    acquitte        TEXT,
    fin             TEXT,
    ack             TEXT,          -- JSON de l'ACK envoyé
    reponse         TEXT,          -- JSON de la réponse finale (DONE / ERR)
    code_erreur     TEXT,
    position_debut  REAL,
    position_fin    REAL,
    angle_debut     REAL,
    angle_fin       REAL,
    capteurs_debut  TEXT,          -- JSON
    capteurs_fin    TEXT,          -- JSON
    pas             INTEGER,
    UNIQUE (session, id_ordre)
);
CREATE TABLE IF NOT EXISTS evenements (
    num      INTEGER PRIMARY KEY AUTOINCREMENT,
    heure    TEXT NOT NULL,
    type     TEXT NOT NULL,
    code     TEXT,
    session  TEXT,
    details  TEXT
);
CREATE TABLE IF NOT EXISTS mesures (
    num      INTEGER PRIMARY KEY AUTOINCREMENT,
    heure    TEXT NOT NULL,
    nom      TEXT NOT NULL,
    valeur   REAL,
    unite    TEXT,
    details  TEXT
);
CREATE INDEX IF NOT EXISTS ordres_recu ON ordres (recu);
CREATE INDEX IF NOT EXISTS evenements_heure ON evenements (heure);
"""


class ErreurBase(Exception):
    """Erreur d'écriture ou de lecture de la base."""


class IdDejaRecu(ErreurBase):
    """(session, id) déjà enregistré : l'ordre ne doit pas être refait (P § 6.3)."""

    def __init__(self, enregistrement: dict):
        super().__init__(f"id {enregistrement['id_ordre']} déjà reçu dans la session "
                         f"{enregistrement['session']!r} (statut {enregistrement['statut']})")
        self.enregistrement = enregistrement


_FIN_FIL = object()


class Base:
    """Base SQLite partagée entre fils.

    - Une seule connexion, protégée par un verrou.
    - Ordres et sessions : écriture synchrone (exécuteur, jamais pendant un mouvement).
    - Événements et mesures : mis en file, écrits par le fil « base » ; un échec
      d'écriture est journalisé et compté, jamais remonté à l'appelant.
    """

    def __init__(self, chemin: Path | str | None = None):
        self.chemin = Path(chemin) if chemin is not None else cfg.CHEMIN_BASE
        self._verrou = threading.RLock()
        self._connexion: sqlite3.Connection | None = None
        self._file: queue.Queue = queue.Queue()
        self._fil: threading.Thread | None = None
        self.echecs_ecriture = 0
        self.base_mise_de_cote: Path | None = None

    # ── ouverture, fermeture ────────────────────────────────────────────────
    def ouvrir(self) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._connexion = self._connecter()
        except sqlite3.DatabaseError as erreur:
            # Base corrompue : on la garde de côté pour analyse, on repart à neuf [H].
            self.base_mise_de_cote = self.chemin.with_name(
                f"{self.chemin.stem}.illisible_{datetime.now():%Y-%m-%d_%H%M%S}{self.chemin.suffix}")
            log.error("base illisible (%s) : renommée en %s, base neuve", erreur,
                      self.base_mise_de_cote.name)
            os.replace(self.chemin, self.base_mise_de_cote)
            for suffixe in ("-wal", "-shm", "-journal"):
                annexe = self.chemin.with_name(self.chemin.name + suffixe)
                if annexe.exists():
                    os.replace(annexe, self.base_mise_de_cote.with_name(
                        self.base_mise_de_cote.name + suffixe))
            self._connexion = self._connecter()
        self._fil = threading.Thread(target=self._boucle_ecriture, name="base", daemon=True)
        self._fil.start()

    def _connecter(self) -> sqlite3.Connection:
        connexion = sqlite3.connect(self.chemin, check_same_thread=False, timeout=5.0,
                                    isolation_level=None)   # autocommit, transactions explicites
        try:
            connexion.row_factory = sqlite3.Row
            connexion.execute("PRAGMA journal_mode=WAL")
            connexion.execute("PRAGMA synchronous=NORMAL")
            connexion.execute("PRAGMA quick_check").fetchone()
            connexion.executescript(SCHEMA)
            ligne = connexion.execute("SELECT valeur FROM meta WHERE cle='version_schema'").fetchone()
            if ligne is None:
                connexion.execute("INSERT INTO meta (cle, valeur) VALUES ('version_schema', ?)",
                                  (str(VERSION_SCHEMA),))
            elif int(ligne["valeur"]) != VERSION_SCHEMA:
                raise sqlite3.DatabaseError(f"version de schéma {ligne['valeur']} ≠ {VERSION_SCHEMA}")
        except Exception:
            connexion.close()
            raise
        return connexion

    def fermer(self) -> None:
        """Écrit les événements en attente puis ferme. Sans effet si déjà fermée."""
        if self._fil is not None:
            self._file.put(_FIN_FIL)
            self._fil.join(timeout=5.0)
            self._fil = None
        with self._verrou:
            if self._connexion is not None:
                self._connexion.close()
                self._connexion = None

    def __enter__(self) -> "Base":
        self.ouvrir()
        return self

    def __exit__(self, *_exc) -> None:
        self.fermer()

    def _cnx(self) -> sqlite3.Connection:
        if self._connexion is None:
            raise ErreurBase("base fermée")
        return self._connexion

    def _executer(self, requete: str, valeurs: tuple = ()) -> sqlite3.Cursor:
        with self._verrou:
            try:
                return self._cnx().execute(requete, valeurs)
            except sqlite3.Error as erreur:
                raise ErreurBase(str(erreur)) from erreur

    # ── sessions ─────────────────────────────────────────────────────────────
    def enregistrer_session(self, session: str, heure_pc: str | None = None,
                            ecart_s: float | None = None, details: dict | None = None) -> None:
        """Un HELLO reçu (P § 4.1). `ecart_s` = heure du PC − heure de la RPi."""
        self._executer(
            "INSERT INTO sessions (session, heure_rpi, heure_pc, ecart_s, details) VALUES (?,?,?,?,?)",
            (session, maintenant_iso(), heure_pc, ecart_s, _json(details)))

    # ── ordres ───────────────────────────────────────────────────────────────
    def nouvel_ordre(self, session: str, id_ordre: int, ordre: int | None, parametres: Any,
                     position_mm: float | None = None, angle_deg: float | None = None,
                     capteurs: dict | None = None) -> int:
        """Enregistre un ordre reçu, AVANT les vérifications et l'ACK.

        Lève IdDejaRecu si (session, id) existe : l'exécuteur renvoie alors la
        réponse enregistrée (`enregistrement["reponse"]`) ou l'ACK si l'ordre est
        encore en cours, sans le refaire (P § 6.3). Renvoie le numéro de ligne.
        """
        with self._verrou:
            try:
                curseur = self._cnx().execute(
                    "INSERT INTO ordres (session, id_ordre, ordre, parametres, statut, recu,"
                    " position_debut, angle_debut, capteurs_debut) VALUES (?,?,?,?,?,?,?,?,?)",
                    (session, id_ordre, ordre, _json(parametres), STATUT_RECU, maintenant_iso(),
                     position_mm, angle_deg, _json(capteurs)))
            except sqlite3.IntegrityError:
                existant = self.retrouver_ordre(session, id_ordre)
                if existant is None:      # ne devrait pas arriver
                    raise
                raise IdDejaRecu(existant) from None
            except sqlite3.Error as erreur:
                raise ErreurBase(str(erreur)) from erreur
            return curseur.lastrowid

    def ordre_accepte(self, session: str, id_ordre: int, ack: dict) -> None:
        """ACK envoyé : l'ordre passe « en cours »."""
        self._maj_ordre(session, id_ordre,
                        "statut=?, acquitte=?, ack=?",
                        (STATUT_EN_COURS, maintenant_iso(), _json(ack)))

    def ordre_termine(self, session: str, id_ordre: int, reponse: dict,
                      position_mm: float | None = None, angle_deg: float | None = None,
                      capteurs: dict | None = None, pas: int | None = None) -> None:
        """Réponse finale envoyée (DONE ou ERR, avec ou sans ACK avant).

        Le statut et le code d'erreur sont pris dans `reponse` (P § 6) :
        `reponse["type"]` = "DONE" ou "ERR", `reponse["code"]` pour ERR.
        """
        statut = reponse.get("type")
        if statut not in (STATUT_DONE, STATUT_ERR):
            raise ErreurBase(f"réponse finale de type inattendu : {statut!r}")
        code = reponse.get("code") if statut == STATUT_ERR else None
        self._maj_ordre(session, id_ordre,
                        "statut=?, fin=?, reponse=?, code_erreur=?, position_fin=?, angle_fin=?,"
                        " capteurs_fin=?, pas=?",
                        (statut, maintenant_iso(), _json(reponse), code, position_mm, angle_deg,
                         _json(capteurs), pas))

    def _maj_ordre(self, session: str, id_ordre: int, champs: str, valeurs: tuple) -> None:
        curseur = self._executer(f"UPDATE ordres SET {champs} WHERE session=? AND id_ordre=?",
                                 valeurs + (session, id_ordre))
        if curseur.rowcount != 1:
            raise ErreurBase(f"ordre (session {session!r}, id {id_ordre}) absent de la base")

    def retrouver_ordre(self, session: str, id_ordre: int) -> dict | None:
        ligne = self._executer("SELECT * FROM ordres WHERE session=? AND id_ordre=?",
                               (session, id_ordre)).fetchone()
        return None if ligne is None else self._ordre_en_dict(ligne)

    def derniers_ordres(self, nombre: int = 20) -> list[dict]:
        """Les `nombre` derniers ordres, du plus récent au plus ancien (maintenance)."""
        lignes = self._executer("SELECT * FROM ordres ORDER BY num DESC LIMIT ?",
                                (nombre,)).fetchall()
        return [self._ordre_en_dict(ligne) for ligne in lignes]

    def marquer_interrompus(self) -> int:
        """Au démarrage : les ordres restés « reçu » ou « en cours » (programme arrêté,
        coupure) passent « interrompu ». Renvoie leur nombre."""
        curseur = self._executer(
            "UPDATE ordres SET statut=?, fin=? WHERE statut IN (?, ?)",
            (STATUT_INTERROMPU, maintenant_iso(), STATUT_RECU, STATUT_EN_COURS))
        return curseur.rowcount

    @staticmethod
    def _ordre_en_dict(ligne: sqlite3.Row) -> dict:
        resultat = dict(ligne)
        for cle in ("parametres", "ack", "reponse", "capteurs_debut", "capteurs_fin"):
            resultat[cle] = _depuis_json(resultat[cle])
        return resultat

    # ── événements et mesures (asynchrones) ─────────────────────────────────
    def ajouter_evenement(self, type_evenement: str, details: dict | None = None,
                          code: str | None = None, session: str | None = None) -> None:
        """Ne bloque jamais : mis en file, écrit par le fil « base »."""
        self._file.put(("evenement", (maintenant_iso(), type_evenement, code, session,
                                      _json(details))))

    def ajouter_mesure(self, nom: str, valeur: float | None, unite: str | None = None,
                       details: dict | None = None) -> None:
        """Ne bloque jamais (ex. distance d'arrêt, durée d'un ordre, fréquence)."""
        self._file.put(("mesure", (maintenant_iso(), nom, valeur, unite, _json(details))))

    def vider(self, delai_s: float = 5.0) -> bool:
        """Attend que la file soit écrite. Renvoie False si le délai est dépassé."""
        if self._fil is None:
            return self._file.empty()
        fait = threading.Event()
        self._file.put(("signal", fait))
        return fait.wait(delai_s)

    def evenements(self, nombre: int = 50, type_evenement: str | None = None) -> list[dict]:
        if type_evenement is None:
            lignes = self._executer("SELECT * FROM evenements ORDER BY num DESC LIMIT ?",
                                    (nombre,)).fetchall()
        else:
            lignes = self._executer("SELECT * FROM evenements WHERE type=? ORDER BY num DESC LIMIT ?",
                                    (type_evenement, nombre)).fetchall()
        return [{**dict(l), "details": _depuis_json(l["details"])} for l in lignes]

    def mesures(self, nom: str | None = None, nombre: int = 50) -> list[dict]:
        if nom is None:
            lignes = self._executer("SELECT * FROM mesures ORDER BY num DESC LIMIT ?",
                                    (nombre,)).fetchall()
        else:
            lignes = self._executer("SELECT * FROM mesures WHERE nom=? ORDER BY num DESC LIMIT ?",
                                    (nom, nombre)).fetchall()
        return [{**dict(l), "details": _depuis_json(l["details"])} for l in lignes]

    def _boucle_ecriture(self) -> None:
        while True:
            element = self._file.get()
            if element is _FIN_FIL:
                return
            genre, valeurs = element
            if genre == "signal":
                valeurs.set()
                continue
            try:
                if genre == "evenement":
                    self._executer("INSERT INTO evenements (heure, type, code, session, details)"
                                   " VALUES (?,?,?,?,?)", valeurs)
                else:
                    self._executer("INSERT INTO mesures (heure, nom, valeur, unite, details)"
                                   " VALUES (?,?,?,?,?)", valeurs)
            except Exception as erreur:          # le fil d'écriture ne doit jamais mourir
                self.echecs_ecriture += 1
                log.error("écriture %s impossible : %s", genre, erreur)
