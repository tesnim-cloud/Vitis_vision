# -*- coding: utf-8 -*-
"""
lancer.py : menu unique pour tout lancer depuis Geany (F5), sans argument.

Demande de Julien (14/12/2026) : tous les programmes de test lancés depuis Geany,
avec un affichage lisible en ligne de commande (copies d'écran par Raspberry Pi
Connect). Ce menu lance chaque programme dans la même fenêtre, puis revient au menu.
Les programmes restent lançables seuls (F5 sur le fichier, ou terminal).

Arrêt : q + Entrée. Un seul programme à la fois pilote le PCB.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RACINE_RPI = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE_RPI / "essais"))

import commun_essais as ce   # noqa: E402

PY = sys.executable or "python3"

# (clé, libellé, commande). Ordre = celui de essais/PROCEDURE_BANC.md.
CHOIX = [
    ("0", "Essai 0 : le système est-il prêt ? (aucun mouvement)",
     [PY, "essais/essai_00_verification_systeme.py"]),
    ("1", "Essai 1 : sens et vitesse d'un moteur (translation = driver 2, rotation = driver 1)",
     [PY, "essais/essai_01_sens_vitesse.py"]),
    ("2", "Essai 2 : déplacement en mm, distance + sens + vitesse, puis mesure (translation)",
     [PY, "essais/essai_02_precision_mm.py"]),
    ("3", "Essai 3 : origine et course (translation)",
     [PY, "essais/essai_03_origine_course.py"]),
    ("4", "Essai 4 : distances entre les galets (translation)",
     [PY, "essais/essai_04_distances_capteurs.py"]),
    ("5", "Essai 5 : validation de la translation (origine, course, galets, sans réglage)",
     [PY, "essais/essai_05_validation_translation.py"]),
    ("6", "Essai 6 : électrovannes à la main (mandrin, lame, relais un par un)",
     [PY, "essais/essai_06_electrovannes.py"]),
    ("v", "Vérifier config.py (liste de ce qui reste à relever)",
     [PY, "-m", "vitis_rpi.main", "--verifier"]),
    ("p", "Programme de la machine (écoute 192.168.10.2, pour le PC vision)",
     [PY, "-m", "vitis_rpi.main"]),
    ("s", "Programme sur faux matériel (simulation, écoute 127.0.0.1)",
     [PY, "-m", "vitis_rpi.main", "--simulation"]),
    ("m", "Maintenance : ordres à la main (le programme doit tourner AILLEURS)",
     [PY, "outils/maintenance.py"]),
]


def lancer(commande: list[str]) -> int:
    env = dict(os.environ, VITIS_LANCEUR="1", PYTHONUNBUFFERED="1")
    ce.info("Lancement : " + " ".join(Path(c).name if i == 0 else c for i, c in enumerate(commande)))
    sys.stdout.flush()
    try:
        return subprocess.call(commande, cwd=RACINE_RPI, env=env)
    except KeyboardInterrupt:
        return 130


def main() -> int:
    ce.installer_signaux()
    while True:
        ce.titre("VITIS RPi : MENU DES ESSAIS ET PROGRAMMES")
        ce.info("Ordre conseillé : 0, 1, 2, 3, 4 (essais/PROCEDURE_BANC.md).")
        ce.info("Main sur l'AU pendant tout mouvement. Rapports : essais/resultats/.")
        try:
            cle = ce.menu("Que lancer ?", [(c, libelle) for c, libelle, _ in CHOIX])
        except (ce.Quitter, KeyboardInterrupt):
            return 0
        libelle, commande = next((l, cmd) for c, l, cmd in CHOIX if c == cle)
        if cle == "m":
            ce.info("Maintenance : le programme (choix p) doit tourner dans une AUTRE fenêtre,")
            ce.info("ou le service vitis-rpi. Il n'accepte qu'un client : PC vision déconnecté.")
        code = lancer(commande)
        ce.etape(f"Fin : {libelle} (code {code})")
        try:
            input("\n  Entrée pour revenir au menu. ")
        except (EOFError, KeyboardInterrupt):
            return 0


if __name__ == "__main__":
    sys.exit(main())
