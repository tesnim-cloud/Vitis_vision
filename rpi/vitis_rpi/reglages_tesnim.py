# -*- coding: utf-8 -*-
"""
reglages_tesnim.py : charge le fichier de Tesnim et lui impose les réglages de config.py.

Décision de Julien (14/12/2026) : le fichier de Tesnim est pris tel quel ; ses
valeurs par défaut sont à vérifier ; les réglages de la machine viennent de
config.py (une seule source). Son fichier n'est jamais modifié : les valeurs sont
remplacées en mémoire, au lancement, avant de créer son Serveur.

Contrat : les noms de la table REGLAGES et les 7 fonctions de sa classe Materiel.
Si une nouvelle version de son fichier change un de ces noms, le programme refuse
de démarrer (ErreurContrat) au lieu de tourner avec une valeur oubliée.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
from pathlib import Path

from vitis_rpi import config as cfg
from vitis_rpi.materiel_tesnim import FONCTIONS_DU_CONTRAT

FICHIER_TESNIM = cfg.RACINE_RPI / "tesnim" / "rpi_serveur_julien.py"
NOM_MODULE = "rpi_serveur_julien"


class ErreurContrat(Exception):
    """Le fichier de Tesnim ne correspond plus à ce que la RPi lui fournit."""


def charger(chemin: Path | None = None):
    """Importe le fichier de Tesnim (copie de rpi/tesnim/). Ne lance rien."""
    chemin = chemin or FICHIER_TESNIM
    if not chemin.is_file():
        raise ErreurContrat(f"fichier de Tesnim absent : {chemin}")
    spec = importlib.util.spec_from_file_location(NOM_MODULE, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def empreinte(chemin: Path | None = None) -> str:
    """SHA-256 (12 premiers caractères) : dit au journal quelle version tourne."""
    chemin = chemin or FICHIER_TESNIM
    return hashlib.sha256(chemin.read_bytes()).hexdigest()[:12]


def course_mm() -> float:
    """Course donnée à Tesnim (son COURSE_MAX_MM : bornes des ordres 2 / 3, recherche
    d'origine sur 1,1 fois cette valeur). Course non mesurée : course de recherche
    (config.py, « doit dépasser la course réelle ») ; seuls les galets protègent."""
    return float(cfg.COURSE_NOMINALE_MM if cfg.COURSE_NOMINALE_MM is not None
                 else cfg.COURSE_MAX_RECHERCHE_MM)


def reglages(chemin_etat: Path, chemin_journal_ordres: Path) -> dict:
    """{nom dans le fichier de Tesnim : valeur venue de config.py}."""
    t, r = cfg.AXE_TRANSLATION, cfg.AXE_ROTATION
    v_tr, stab = cfg.VITESSE_TRANSLATION_DEFAUT_MM_S, cfg.STABILISATION_DEFAUT_S
    return {
        "TRANSLATION": t,
        "ROTATION": r,
        "PAS_PAR_MM": cfg.pas_par_mm(),
        "PAS_PAR_DEG": cfg.pas_par_degre(),
        "SENS_POSITIF_TRANSLATION": cfg.DIR_SENS_POSITIF[t],
        "SENS_POSITIF_ROTATION": cfg.DIR_SENS_POSITIF[r],
        "COURSE_MAX_MM": course_mm(),
        "JEU_MM": cfg.DEPASSEMENT_APPROCHE_MM,
        "VITESSE_MAX_MM_S": cfg.vitesse_max_mm_s(),
        "VITESSE_MAX_DEG_S": cfg.vitesse_max_deg_s(),
        "ROTATION_MAX_DEG": cfg.ANGLE_MAX_PAR_ORDRE_DEG,
        "DELAI_LIAISON_S": cfg.CHIEN_DE_GARDE_S,
        "PERIODE_PROGRESSION_S": cfg.PERIODE_PROGRESSION_S,
        "FICHIER_ETAT": str(chemin_etat),
        "FICHIER_JOURNAL": str(chemin_journal_ordres),
        "DEFAUTS": {
            1: {"vitesse_mm_s": cfg.VITESSE_ORIGINE_RAPIDE_MM_S},
            2: {"vitesse_mm_s": v_tr, "stabilisation_s": stab},
            3: {"vitesse_mm_s": v_tr, "stabilisation_s": stab},
            4: {"vitesse_deg_s": cfg.VITESSE_ROTATION_DEFAUT_DEG_S, "stabilisation_s": stab},
            5: {"duree_s": cfg.TEMPS_MANOEUVRE_MANDRIN_S},
            6: {"duree_s": cfg.TEMPS_MANOEUVRE_MANDRIN_S},
            7: {"attente_avant_s": cfg.TEMPS_AVANT_COUPE_S, "duree_coupe_s": cfg.TEMPS_COUPE_S,
                "attente_apres_s": cfg.TEMPS_APRES_COUPE_S},
        },
    }


def verifier_contrat(module) -> None:
    """Lève ErreurContrat si le fichier ne correspond plus (noms, fonctions, version)."""
    manquants = [nom for nom in ("Serveur", "Service", "Materiel", "VERSION") if not hasattr(module, nom)]
    if manquants:
        raise ErreurContrat("fichier de Tesnim : absent(s) : " + ", ".join(manquants))
    if module.VERSION != cfg.VERSION_PROTOCOLE:
        raise ErreurContrat(f"fichier de Tesnim en protocole v{module.VERSION}, "
                            f"config.py en v{cfg.VERSION_PROTOCOLE}")
    for nom in FONCTIONS_DU_CONTRAT:
        if not callable(getattr(module.Materiel, nom, None)):
            raise ErreurContrat(f"fichier de Tesnim : Materiel.{nom} absente")
    fonctions = {nom for nom, _ in inspect.getmembers(module.Materiel, inspect.isfunction)
                 if not nom.startswith("_")}
    nouvelles = fonctions - set(FONCTIONS_DU_CONTRAT)
    if nouvelles:
        raise ErreurContrat("fichier de Tesnim : Materiel demande des fonctions nouvelles : "
                            + ", ".join(sorted(nouvelles)))
    if cfg.SENS_APPROCHE != +1:
        raise ErreurContrat("config.py : SENS_APPROCHE ≠ +1, or le fichier de Tesnim "
                            "arrive toujours sur la cible en montant")


def appliquer(module, chemin_etat: Path, chemin_journal_ordres: Path) -> dict:
    """Vérifie le contrat puis remplace les valeurs. Renvoie les anciennes valeurs
    (celles de Tesnim) pour le journal."""
    verifier_contrat(module)
    valeurs = reglages(chemin_etat, chemin_journal_ordres)
    absents = [nom for nom in valeurs if not hasattr(module, nom)]
    if absents:
        raise ErreurContrat("fichier de Tesnim : réglage(s) absent(s) : " + ", ".join(absents))
    ordres_inconnus = set(module.DEFAUTS) - set(valeurs["DEFAUTS"])
    if ordres_inconnus:
        raise ErreurContrat(f"fichier de Tesnim : DEFAUTS pour des ordres non réglés : {sorted(ordres_inconnus)}")
    for n, params in module.DEFAUTS.items():
        inconnus = set(params) - set(valeurs["DEFAUTS"][n])
        if inconnus:
            raise ErreurContrat(f"fichier de Tesnim : DEFAUTS[{n}] : paramètre(s) non réglé(s) : {sorted(inconnus)}")
    anciens = {nom: getattr(module, nom) for nom in valeurs}
    for nom, valeur in valeurs.items():
        setattr(module, nom, valeur)
    return anciens
