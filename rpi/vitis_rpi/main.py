# -*- coding: utf-8 -*-
"""
main.py : programme principal de la RPi (lancé par systemd ou à la main).

Squelette écrit par la tâche N1 (10/12/2026). À écrire : tâche N9 (--simulation).
Pour l'instant : vérifie config.py et affiche ce qui reste à vérifier au banc.
Codes de sortie (comme la V3, memoire/10) : 2 = erreur de config.py.
"""

from __future__ import annotations

import sys

from vitis_rpi import config as cfg


def main() -> int:
    try:
        cfg.verifier_config()
    except ValueError as erreur:
        print(erreur, file=sys.stderr)
        return 2
    print("config.py : correct.")
    print("À vérifier au banc :")
    for ligne in cfg.resume_a_verifier():
        print(f"  - {ligne}")
    print("Programme pas encore écrit (tâches N2 à N9).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
