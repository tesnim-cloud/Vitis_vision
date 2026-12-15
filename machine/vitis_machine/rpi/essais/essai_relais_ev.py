#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_relais_ev.py : trouver QUEL relais commande le MANDRIN et la LAME (copie vitis_machine, Tesnim 15/12).

Pourquoi : au cycle, le mandrin n'a pas bougé. config.py dit mandrin = relais A3, coupe = A2
(essai_02 du 14/12). Cet essai allume les relais A2..A7 UN PAR UN, 2 s chacun, et demande ce qui a bougé.

À lancer DEPUIS LE MINI PC, service arrêté (sinon « GPIO busy ») :
  ssh -t bebl@192.168.10.2 "sudo systemctl stop vitis-rpi.service; cd ~/Desktop/Vitis_vision/machine/vitis_machine/rpi && python3 essais/essai_relais_ev.py"
DANGER : un relais peut descendre la LAME. Mains hors de la machine, air comprimé ouvert.
"""
from __future__ import annotations

import sys                                                     # chemins + sortie
import time                                                    # attente 2 s
from pathlib import Path                                       # dossier de la copie

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # pour importer vitis_rpi
from vitis_rpi import config as cfg                            # EV_BIT, RELAIS_CABLES (Julien)
from vitis_rpi.materiel import Materiel                        # le vrai PCB (Julien), sans rien changer

DUREE_S = 2.0                                                  # temps où le relais reste allumé

def main() -> int:
    attendu = {b: n for n, b in cfg.EV_BIT.items()}            # {3: "mandrin", 2: "coupe"} d'après config.py
    print("config.py :", ", ".join(f"{n} = A{b}" for n, b in cfg.EV_BIT.items()))
    print("Air comprimé OUVERT ? Mains HORS de la machine (la lame peut descendre).")
    if input("Taper oui pour commencer : ").strip().lower() != "oui":   # garde-fou
        return 1
    pcb = Materiel()                                           # matériel réel
    pcb.ouvrir()                                               # MCP configurés, tout à 0 = état sûr
    bilan = {}                                                 # relais -> ce qu'elle a vu
    try:
        for bit in cfg.RELAIS_CABLES:                          # A2..A7 (seuls câblés)
            nom = attendu.get(bit, "rien d'attendu")           # ce que config.py croit
            r = input(f"\nRelais A{bit} (config : {nom}). Entrée = allumer {DUREE_S:.0f} s, s = sauter, f = fin : ").strip().lower()
            if r == "f":
                break
            if r == "s": 
                continue
            pcb.ecrire_relais(bit, 1)                          # relais ON (bobine EV alimentée)
            print(f"  A{bit} ALLUMÉ… (LED du relais allumée ? clic ?)")
            time.sleep(DUREE_S)                                # on regarde la machine
            pcb.ecrire_relais(bit, 0)                          # relais OFF = état sûr
            print(f"  A{bit} éteint.")
            bilan[bit] = input("  Qu'est-ce qui a bougé ? (mandrin / lame / clic seul / rien) : ").strip()
    finally:
        pcb.mettre_en_securite()                               # tous relais à 0, drivers libres
        pcb.fermer()                                           # libère l'I2C et les GPIO
    print("\n===== BILAN (à copier pour Claude) =====")
    for bit, vu in bilan.items():                              # une ligne par relais testé
        print(f"A{bit} : config = {attendu.get(bit, '-'):8s} | vu = {vu}")
    print("Relancer le service : sudo systemctl start vitis-rpi.service")
    return 0

if __name__ == "__main__":
    sys.exit(main())
