# -*- coding: utf-8 -*-
"""
simulateur_rpi.py : la RPi simulée sur le PC, pour essayer le client sans la machine.

Écrit par la tâche N8 (11/12/2026, rattrapage par la session N6).
Lance le vrai programme de la RPi (exécuteur + serveur, rpi/vitis_rpi/) sur un
faux matériel (simulation.py), à l'écoute sur 127.0.0.1:5005.

Lancement depuis la racine du dépôt (aucun argument obligatoire) :
    python rpi/client_pc/simulateur_rpi.py
Puis, dans un autre terminal : python rpi/client_pc/exemple_cycle.py
Arrêt : Ctrl+C, ou q + Entrée.

RÉGLAGES FICTIFS : pour que la simulation soit utilisable, ce script remplace en
mémoire quelques valeurs de config.py (course connue, vitesses rapides). Ce ne
sont PAS les valeurs de la machine : la vraie course et les vraies vitesses se
mesurent au banc (essais 1 et 3). Les durées et positions vues ici ne valent rien
pour la machine réelle ; seuls l'enchaînement des messages et les erreurs comptent.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vitis_rpi import base, journal                           # noqa: E402
from vitis_rpi import config as cfg                           # noqa: E402
from vitis_rpi.executeur import Executeur                     # noqa: E402
from vitis_rpi.serveur import Serveur                         # noqa: E402
from vitis_rpi.simulation import CablageSimule, MaterielSimule  # noqa: E402

# FICTIF (voir l'en-tête) : machine simulée de 300 mm, 100 pas/mm, vitesses rapides.
REGLAGES_SIMULATEUR = {
    "PAS_PAR_TOUR": {cfg.AXE_TRANSLATION: 150, cfg.AXE_ROTATION: 3600},   # 100 pas/mm, 10 pas/°
    "FREQUENCE_PAS_MAX_SPS": 4000,
    "COURSE_NOMINALE_MM": 300.0,
    "POSITION_INTERMEDIAIRE_MM": 150.0,
    "COURSE_MAX_RECHERCHE_MM": 400.0,
    "VITESSE_TRANSLATION_DEFAUT_MM_S": 30.0,
    "VITESSE_TRANSLATION_DEMARRAGE_MM_S": 2.0,
    "DUREE_RAMPE_TRANSLATION_S": 0.1,
    "VITESSE_ORIGINE_RAPIDE_MM_S": 30.0,
    "VITESSE_ORIGINE_LENTE_MM_S": 10.0,
    "VITESSE_ROTATION_DEFAUT_DEG_S": 180.0,
    "VITESSE_ROTATION_DEMARRAGE_DEG_S": 10.0,
    "DUREE_RAMPE_ROTATION_S": 0.2,
}


def appliquer_reglages_simulateur() -> None:
    for nom, valeur in REGLAGES_SIMULATEUR.items():
        setattr(cfg, nom, valeur)
    cfg.verifier_config()


def main() -> int:
    parser = argparse.ArgumentParser(description="RPi simulée (réglages FICTIFS)")
    parser.add_argument("--adresse", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=cfg.PORT_ECOUTE)
    parser.add_argument("--km1", action="store_true", help="simuler le contact de KM1 câblé")
    args = parser.parse_args()

    appliquer_reglages_simulateur()
    cfg.KM1_CONTACT_PRESENT = args.km1
    journal.configurer_journal(Path(tempfile.gettempdir()) / "vitis_rpi_simulateur.log")
    materiel = MaterielSimule(CablageSimule(course_mm=300.0, km1_present=args.km1))
    materiel.ouvrir()
    dossier = Path(tempfile.mkdtemp(prefix="vitis_rpi_sim_"))
    la_base = base.Base(dossier / "simulateur.db")
    la_base.ouvrir()
    executeur = Executeur(materiel, base=la_base,
                          enregistrer_etat=lambda e: base.ecrire_etat(e, dossier / "etat.json"))
    serveur = Serveur(executeur, adresse=args.adresse, port=args.port)
    fin = threading.Event()
    try:
        executeur.demarrer()
        serveur.demarrer()
        print("=" * 64)
        print(f" RPi SIMULÉE à l'écoute sur {args.adresse}:{serveur.port}  (réglages FICTIFS)")
        print(f" Données : {dossier}")
        print(" Arrêt : q + Entrée, ou Ctrl+C")
        print("=" * 64)
        threading.Thread(target=lambda: _attendre_q(fin), daemon=True).start()
        while not fin.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        serveur.arreter()
        executeur.arreter()
        materiel.fermer()
        la_base.fermer()
        journal.fermer_journal()
        print("Simulateur arrêté.")
    return 0


def _attendre_q(fin: threading.Event) -> None:
    for ligne in sys.stdin:
        if ligne.strip().lower() == "q":
            break
    fin.set()


if __name__ == "__main__":
    sys.exit(main())
