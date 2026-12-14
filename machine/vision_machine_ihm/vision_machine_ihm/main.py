# -*- coding: utf-8 -*-
"""
main.py : point d'entrée du programme PC vision (un seul processus).

    python main.py                       vraie RPi (192.168.10.2:5005), vraie vision
    python main.py --simulateur          RPi simulée en local + vision simulée (aucun matériel)
    python main.py --vision-simulee      vraie RPi, fausses mesures (essais de mouvements)

Ce que le programme démarre :
  1. le client RPi (seule connexion vers la RPi) et sa surveillance de liaison ;
  2. le serveur IHM (l'IHM C# s'y connecte sur 127.0.0.1:5010) ;
  3. le cycle, prêt à partir quand l'opérateur appuie sur Départ.
"""

import argparse                    # options de lancement
import os                          # dossiers du journal
import threading                   # surveillance de la liaison
import time                        # attentes entre tentatives de connexion
from datetime import datetime      # horodatage du journal

import config
from client_rpi import ClientRPi, ErreurLiaison, ErreurRPi
from cycle import Cycle
from serveur_ihm import ServeurIHM
from vision import VisionReelle, VisionSimulee

_verrou_journal = threading.Lock()


def journal(texte):
    """Écrit une ligne horodatée à l'écran et dans journal/AAAA-MM-JJ.txt."""
    ligne = f"{datetime.now():%H:%M:%S} {texte}"
    with _verrou_journal:
        print(ligne, flush=True)
        os.makedirs(config.DOSSIER_JOURNAL, exist_ok=True)
        with open(os.path.join(config.DOSSIER_JOURNAL, f"{datetime.now():%Y-%m-%d}.txt"), "a",
                  encoding="utf-8") as f:
            f.write(ligne + "\n")


def surveiller_liaison(rpi, serveur):
    """Reconnecte la RPi dès que la liaison tombe (même session : un id renvoyé n'est pas refait, § 6.3)."""
    while True:
        if not rpi.connecte:
            try:
                rpi.connecter()                                     # HELLO + état
                journal(f"RPi connectée ({rpi.ip}:{rpi.port}), mode {rpi.etat.get('mode')}")
            except (OSError, ErreurLiaison, ErreurRPi) as e:
                serveur.publier("ETAT_RPI", {"etat": rpi.etat, "connecte": False})
                journal(f"RPi injoignable : {e}")
                time.sleep(2.0)                                     # nouvelle tentative dans 2 s
                continue
        time.sleep(0.5)


def main():
    p = argparse.ArgumentParser(description="Programme PC vision Vitis Optima")
    p.add_argument("--simulateur", action="store_true", help="RPi simulée en local et vision simulée")
    p.add_argument("--vision-simulee", action="store_true", help="vision simulée, vraie RPi")
    a = p.parse_args()

    os.chdir(os.path.dirname(os.path.abspath(__file__)))           # dossiers journal/ et images/ à côté du programme

    if a.simulateur:
        import simulateur_rpi                                       # démarre une fausse RPi dans ce processus
        simulateur_rpi.demarrer_en_fond(config.SIMU_IP, config.SIMU_PORT)
        rpi = ClientRPi(config.SIMU_IP, config.SIMU_PORT)
    else:
        rpi = ClientRPi(config.RPI_IP, config.RPI_PORT)

    vision = VisionSimulee() if (a.simulateur or a.vision_simulee) else VisionReelle()

    serveur = ServeurIHM(rpi, journal)                              # passerelle IHM
    cycle = Cycle(rpi, vision, serveur.publier)                     # le cycle publie vers l'IHM
    serveur.cycle = cycle
    serveur.demarrer()

    threading.Thread(target=surveiller_liaison, args=(rpi, serveur), name="liaison", daemon=True).start()
    journal("Programme PC vision démarré (Ctrl+C pour quitter)")
    try:
        while True:
            time.sleep(1.0)                                         # tout se passe dans les fils
    except KeyboardInterrupt:
        journal("Arrêt du programme")
        rpi.fermer()                                                # la RPi verra la fin des PING (E24 au bout de 3 s)


if __name__ == "__main__":
    main()
