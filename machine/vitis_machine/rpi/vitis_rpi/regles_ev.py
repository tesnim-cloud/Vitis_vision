# -*- coding: utf-8 -*-
"""
regles_ev.py : règles des électrovannes selon l'état de la RPi (Julien, 15/12/2026).

Ordres concernés (PROTOCOLE.md § 4) : 5 MANDRIN_SERRER, 6 MANDRIN_DESSERRER, 7 COUPE.
Le fichier de Tesnim refuse déjà : coupe mandrin desserré (E13), tout ordre pendant un autre.
Ajouté ici (vérifié avant l'ACK, par ServiceVitis.verifier de reglages_tesnim.py) :
  - COUPE seulement si le chariot est entre le capteur intermédiaire et le galet de COUPE,
    ou sur le galet de COUPE (D Julien 15/12). Sinon E15 HORS_ZONE_COUPE.
Fonctions pures (état et capteurs en entrée) : testables sans matériel.
"""

from __future__ import annotations

from vitis_rpi import config as cfg

CODE_HORS_ZONE_COUPE = "E15"
# Nom du galet de coupe dans l'état du fichier de Tesnim (protocole v1) : "fdc_fin".
CLE_ETAT_COUPE = "fdc_fin"


def refus_coupe(etat: dict, capteurs: dict) -> str | None:
    """Raison du refus de l'ordre 7, ou None si la coupe est permise.

    etat : état du serveur (origine_faite, position_douteuse, position_mm).
    capteurs : lecture directe des galets, clés du protocole (CLE_ETAT_COUPE…)."""
    if capteurs.get(CLE_ETAT_COUPE):
        return None                                   # sur le galet de coupe : permis
    if not etat.get("origine_faite") or etat.get("position_douteuse") or etat.get("position_mm") is None:
        return "position du chariot inconnue (origine à faire) et galet de coupe non actionné"
    if not getattr(cfg, "ZONE_COUPE_LIMITEE", True):   # copie vitis_machine : coupe permise partout dans la course
        return None
    if cfg.POSITION_INTERMEDIAIRE_MM is None:
        return ("position du capteur intermédiaire inconnue (POSITION_INTERMEDIAIRE_MM, essai 5) "
                "et galet de coupe non actionné")
    position = etat["position_mm"]
    if position < cfg.POSITION_INTERMEDIAIRE_MM:
        return (f"chariot à {position:.1f} mm, avant le capteur intermédiaire "
                f"({cfg.POSITION_INTERMEDIAIRE_MM} mm) : coupe seulement entre l'intermédiaire et la coupe")
    return None
