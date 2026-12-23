# -*- coding: utf-8 -*-
"""
journal.py : journaux tournants du programme de la RPi (rpi/logs/).

Écrit par la tâche N3 (10/12/2026). Logique : rpi/LOGIQUE.md § 2, § 8.

Principe :
- un seul journal racine, « vitis_rpi » ; chaque module prend un enfant :
  `log = journal.obtenir("axes")` → « vitis_rpi.axes » ;
- fichier tournant : taille et nombre d'archives dans config.py (comme la V3,
  V3 l. 513-514) ;
- [H] les fils pressés (impulsions, entrées à 1 kHz) ne doivent jamais attendre
  la carte SD (V3 l. 516-518 : une écriture peut bloquer). Les messages passent
  donc par une file (`QueueHandler`) ; un fil dédié (`QueueListener`) les écrit
  dans le fichier et sur la console ;
- `fermer_journal()` vide la file avant la sortie (appelé dans le `finally` de
  main.py).

Aucune dépendance hors bibliothèque standard.
"""

from __future__ import annotations

import logging
import logging.handlers
import queue
import sys
import threading
from pathlib import Path

from vitis_rpi import config as cfg

NOM_RACINE = "vitis_rpi"

# Format : heure à la milliseconde, niveau, fil, module, message.
FORMAT = "%(asctime)s.%(msecs)03d %(levelname)-7s [%(threadName)s] %(name)s : %(message)s"
FORMAT_HEURE = "%Y-%m-%d %H:%M:%S"

_verrou = threading.Lock()
_ecouteur: logging.handlers.QueueListener | None = None
_gestionnaire_file: logging.handlers.QueueHandler | None = None
_gestionnaires_sortie: list[logging.Handler] = []


def obtenir(nom: str | None = None) -> logging.Logger:
    """Journal d'un module : `obtenir("axes")` → « vitis_rpi.axes ».

    Utilisable avant `configurer_journal()` : les messages sont alors perdus
    (aucun gestionnaire), sans erreur.
    """
    if not nom:
        return logging.getLogger(NOM_RACINE)
    return logging.getLogger(f"{NOM_RACINE}.{nom}")


def configurer_journal(chemin: Path | str | None = None,
                       console: bool = True,
                       niveau: int = logging.INFO,
                       taille_max_octets: int | None = None,
                       nb_archives: int | None = None) -> logging.Logger:
    """Met en place le journal tournant (et la console) et renvoie le journal racine.

    Peut être rappelé : l'ancienne configuration est fermée proprement d'abord.
    `chemin=None` : `config.CHEMIN_JOURNAL`. Le dossier est créé s'il manque.
    """
    global _ecouteur, _gestionnaire_file, _gestionnaires_sortie
    with _verrou:
        _fermer_sans_verrou()

        chemin = Path(chemin) if chemin is not None else cfg.CHEMIN_JOURNAL
        chemin.parent.mkdir(parents=True, exist_ok=True)
        taille = cfg.JOURNAL_TAILLE_MAX_OCTETS if taille_max_octets is None else taille_max_octets
        archives = cfg.JOURNAL_NB_ARCHIVES if nb_archives is None else nb_archives

        mise_en_forme = logging.Formatter(FORMAT, datefmt=FORMAT_HEURE)
        fichier = logging.handlers.RotatingFileHandler(
            chemin, maxBytes=taille, backupCount=archives, encoding="utf-8")
        fichier.setFormatter(mise_en_forme)
        sorties: list[logging.Handler] = [fichier]
        if console:
            ecran = logging.StreamHandler(sys.stdout)
            ecran.setFormatter(mise_en_forme)
            sorties.append(ecran)

        file_messages: queue.SimpleQueue = queue.SimpleQueue()
        _gestionnaire_file = logging.handlers.QueueHandler(file_messages)
        _ecouteur = logging.handlers.QueueListener(
            file_messages, *sorties, respect_handler_level=True)
        _gestionnaires_sortie = sorties

        racine = obtenir()
        racine.setLevel(niveau)
        racine.propagate = False          # pas de double affichage par le journal racine de Python
        racine.addHandler(_gestionnaire_file)
        _ecouteur.start()
        return racine


def vider_journal() -> None:
    """Écrit tout ce qui attend dans la file (utile avant de relire le fichier)."""
    with _verrou:
        if _ecouteur is not None:
            # QueueListener n'a pas de « flush » : on l'arrête et on le relance.
            _ecouteur.stop()
            for gestionnaire in _gestionnaires_sortie:
                gestionnaire.flush()
            _ecouteur.start()


def fermer_journal() -> None:
    """Vide la file, ferme le fichier. Sans effet si rien n'est configuré."""
    with _verrou:
        _fermer_sans_verrou()


def _fermer_sans_verrou() -> None:
    global _ecouteur, _gestionnaire_file, _gestionnaires_sortie
    racine = obtenir()
    if _gestionnaire_file is not None:
        racine.removeHandler(_gestionnaire_file)
    if _ecouteur is not None:
        _ecouteur.stop()                  # écrit les messages restants
    for gestionnaire in _gestionnaires_sortie:
        try:
            gestionnaire.flush()
            gestionnaire.close()
        except Exception:                 # un journal ne doit jamais empêcher l'arrêt
            pass
    _ecouteur = None
    _gestionnaire_file = None
    _gestionnaires_sortie = []


def journaliser_demarrage(version: str, simulation: bool) -> None:
    """Écrit l'en-tête du démarrage : version, mode, liste « à vérifier au banc »,
    risque de l'AU non vu si le contact de KM1 n'est pas câblé (LOGIQUE.md § 7.1)."""
    log = obtenir()
    log.info("──────── démarrage vitis_rpi %s (%s) ────────",
             version, "SIMULATION" if simulation else "matériel réel")
    lignes = cfg.resume_a_verifier()
    if lignes:
        log.warning("%d réglage(s) à vérifier au banc :", len(lignes))
        for ligne in lignes:
            log.warning("  à vérifier : %s", ligne)
    if not cfg.KM1_CONTACT_PRESENT:
        log.warning("RISQUE : contact de KM1 absent, la RPi ne voit pas l'AU. "
                    "Après tout AU, le PC doit refaire l'origine (ordre 1). (memoire/05 D1)")
