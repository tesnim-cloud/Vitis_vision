# -*- coding: utf-8 -*-
"""
securite.py : remet le PCB en état sûr, puis sort. Aucun mouvement.

Lancé par systemd après tout arrêt du service (ExecStopPost de vitis-rpi.service),
même après un crash ou un SIGKILL : les MCP23017 gardent sinon leur dernière
sortie (un relais de coupe resterait à 1). Utilisable à la main :
    cd /home/bebl/Desktop/Vitis_vision/rpi && python3 -m vitis_rpi.securite
Ouvrir le matériel configure les MCP : relais à 0, ENA = 1 (moteurs libres), PUL à 0
(materiel.py, Materiel.ouvrir). Ajouté après la revue N10 (14/12/2026).
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vitis_rpi.materiel import autre_programme_actif, creer_materiel   # noqa: E402


def main(simulation: bool = False) -> int:
    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            print(f"rien fait : {occupe}")
            return 3
    m = creer_materiel(simulation)
    try:
        m.ouvrir()
    except Exception as erreur:              # noqa: BLE001
        print(f"PCB inaccessible : {erreur}. Couper la puissance (AU).", file=sys.stderr)
        return 1
    ok = m.fermer()
    print("PCB en état sûr : relais à 0, moteurs libres." if ok else
          "État sûr NON confirmé : couper la puissance (AU).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main("--simulation" in sys.argv))
