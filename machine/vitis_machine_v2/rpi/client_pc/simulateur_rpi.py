# -*- coding: utf-8 -*-
"""
simulateur_rpi.py : la RPi simulée sur le PC (réglages FICTIFS).

Depuis le 14/12/2026, le programme de la RPi est le fichier de Tesnim
(machine/vitis_machine/protocole/) sur le matériel de Julien : ce script lance simplement
`python -m vitis_rpi.main --simulation`. L'ancien simulateur (exécuteur + serveur
de la nuit N8) est dans rpi/old/.

Lancement depuis la racine du dépôt :
    python rpi/client_pc/simulateur_rpi.py [--port 5005] [--km1]
Arrêt : Ctrl+C, ou q + Entrée.

Les essais 3 et 4 importent appliquer_reglages_simulateur d'ici (réglages FICTIFS,
définis dans vitis_rpi/simulation.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vitis_rpi.simulation import REGLAGES_SIMULATEUR, appliquer_reglages_simulateur  # noqa: E402,F401


def main() -> int:
    from vitis_rpi import main as programme   # noqa: PLC0415
    return programme.main(["--simulation", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
