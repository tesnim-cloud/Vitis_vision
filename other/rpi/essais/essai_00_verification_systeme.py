# -*- coding: utf-8 -*-
"""
essai_00_verification_systeme.py : la RPi est-elle prête ? AUCUN mouvement, AUCUNE sortie écrite.

À lancer en premier, après chaque réinstallation. Lancement sans argument
(Geany : F5 ; terminal : python3 essais/essai_00_verification_systeme.py).
Lit seulement : système, bibliothèques, bus I2C (lecture des registres des MCP),
services, réseau, heure, config.py. N'écrit sur aucune sortie du PCB.

Vérifie (plan de nuit du 10/12, N9) : modèle de RPi, Python, lgpio / smbus2,
I2C actif et à 400 kHz, MCP 0x24 / 0x25 / 0x26 présents, service de la V3 absent,
aucun autre programme sur le PCB, adresse Ethernet 192.168.10.2 sans passerelle,
Internet, heure synchronisée, place disque, config.py.
"""

from __future__ import annotations

import getpass
import importlib
import os
import shutil
import socket
import subprocess
import sys

import commun_essais as ce

from vitis_rpi import config as cfg
from vitis_rpi import materiel as mat
from vitis_rpi.main import heure_synchronisee


def commande(args: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=5,
                           encoding="utf-8", errors="replace")
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return -1, str(e)


def verifier(rapport: ce.Rapport) -> int:
    echecs = 0

    def note(ok, texte):
        nonlocal echecs
        rapport.mesure(ok, texte)
        if ok is False:
            echecs += 1

    ce.etape("Système")
    try:
        with open("/proc/device-tree/model", encoding="utf-8", errors="replace") as f:
            modele = f.read().strip("\x00 \n")
        note("Raspberry Pi 5" in modele, f"modèle : {modele}")
    except OSError:
        note(None, "modèle de carte illisible (pas une RPi ?)")
    note(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]} (3.11 ou plus attendu)")
    utilisateur = getpass.getuser()
    try:
        import grp                                    # noqa: PLC0415 (Linux seulement)
        groupes = {grp.getgrgid(g).gr_name for g in os.getgroups()}
        manque = [g for g in ("gpio", "i2c") if g not in groupes]
        note(not manque, f"utilisateur {utilisateur}, groupes gpio et i2c "
                         + ("présents" if not manque else f"MANQUANTS : {', '.join(manque)} "
                            f"(sudo usermod -aG gpio,i2c {utilisateur}, puis redémarrer)"))
    except (ImportError, KeyError):
        note(None, f"utilisateur : {utilisateur} (groupes gpio et i2c non lus)")
    for module in ("lgpio", "smbus2"):
        try:
            importlib.import_module(module)
            note(True, f"bibliothèque {module} présente")
        except ImportError:
            note(False, f"bibliothèque {module} absente : sudo apt install python3-{module}")

    ce.etape("Bus I2C et carte d'entrées-sorties (lecture seule)")
    peripherique = f"/dev/i2c-{cfg.I2C_BUS_ID}"
    if not os.path.exists(peripherique):
        note(False, f"{peripherique} absent : activer I2C (sudo raspi-config, Interface Options)")
    else:
        note(True, f"{peripherique} présent")
        message = mat.verifier_frequence_bus_i2c()
        note(message is None, message or f"bus à {cfg.I2C_FREQUENCE_ATTENDUE_HZ // 1000} kHz")
        try:
            from smbus2 import SMBus                  # noqa: PLC0415
            with SMBus(cfg.I2C_BUS_ID) as bus:
                for adresse in (cfg.MCP_RELAIS_ADDR, cfg.MCP_DRIVERS_ADDR, cfg.MCP_ENTREES_ADDR):
                    try:
                        bus.read_byte_data(adresse, 0x00)    # IODIRA : lecture seule
                        note(True, f"MCP23017 0x{adresse:02X} répond")
                    except OSError:
                        note(False, f"MCP23017 0x{adresse:02X} ne répond pas (alimentation, nappe ?)")
        except ImportError:
            note(None, "smbus2 absent : MCP non testés")
        except OSError as e:
            note(False, f"bus I2C inaccessible : {e} (groupe i2c ?)")
    ce.info("Rappel : tant que le programme n'a pas configuré les MCP, les drivers sont "
            "EXCITÉS (pull-down, memoire/10). Normal à ce stade.")

    ce.etape("Programmes et services")
    code, sortie = commande(["systemctl", "is-enabled", cfg.NOM_SERVICE_V3])
    installe = code == 0 or sortie in ("enabled", "disabled", "static")
    actif = mat.service_actif(cfg.NOM_SERVICE_V3)
    if actif:
        note(False, f"service de la V3 {cfg.NOM_SERVICE_V3} ACTIF : "
                    f"sudo systemctl disable --now {cfg.NOM_SERVICE_V3}")
    elif sortie == "enabled":
        note(False, f"service de la V3 activé au démarrage : sudo systemctl disable {cfg.NOM_SERVICE_V3}")
    else:
        note(True, f"service de la V3 {'installé mais arrêté et désactivé' if installe else 'absent'}")
    actif_rpi = mat.service_actif(cfg.NOM_SERVICE)
    note(None if actif_rpi else True,
         f"service {cfg.NOM_SERVICE} : {'actif (normal en production, à arrêter pour les essais)' if actif_rpi else 'arrêté'}")
    code, sortie = commande(["pgrep", "-af", "python"])
    autres = [l for l in sortie.splitlines()
              if l.strip() and "essai_00" not in l and "lancer.py" not in l] if code == 0 else []
    note(None if autres else True,
         "autres programmes Python : " + ("; ".join(autres)[:200] if autres else "aucun"))
    # Les essais de Tesnim (connection/test_msg/pi_server.py, test_send_file/slave.py)
    # écoutent aussi le port 5005 ; slave.py exécute le code reçu (memoire/05 C16).
    tesnim = [l for l in autres if "slave.py" in l or "pi_server.py" in l]
    if tesnim:
        note(False, "programme d'essai de Tesnim sur le port " f"{cfg.PORT_ECOUTE} : " + "; ".join(tesnim)[:150]
             + " : l'arrêter (le programme de la RPi ne pourra pas écouter)")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("0.0.0.0", cfg.PORT_ECOUTE))
        note(True, f"port {cfg.PORT_ECOUTE} libre")
    except OSError:
        note(False, f"port {cfg.PORT_ECOUTE} déjà pris (programme de la RPi lancé, ou essai de Tesnim) : "
                    f"sudo ss -ltnp | grep {cfg.PORT_ECOUTE}")

    ce.etape("Réseau et heure")
    code, sortie = commande(["ip", "-4", "-o", "addr", "show"])
    ok_ip = cfg.ADRESSE_ECOUTE in sortie
    note(ok_ip, f"adresse {cfg.ADRESSE_ECOUTE} {'présente' if ok_ip else 'ABSENTE : régler l Ethernet (rpi/README.md)'}")
    code, routes = commande(["ip", "route", "show", "default"])
    passerelles = [l for l in routes.splitlines() if "eth0" in l]
    note(not passerelles, "pas de passerelle sur eth0" if not passerelles else
         f"passerelle sur eth0 (la RPi peut perdre Internet) : {passerelles[0]}")
    code, _ = commande(["ping", "-c", "1", "-W", "1", "192.168.10.1"])
    note(True if code == 0 else None, "PC vision 192.168.10.1 " + ("joignable" if code == 0 else
                                                                  "ne répond pas (PC éteint ou câble ?)"))
    try:
        with socket.create_connection(("1.1.1.1", 53), timeout=2):
            note(True, "Internet joignable")
    except OSError:
        note(None, "Internet non joignable (Wi-Fi ?) : l'heure viendra du PC")
    synchro = heure_synchronisee()
    note(True if synchro else None, f"heure synchronisée par Internet : {synchro}")

    ce.etape("Stockage et réglages")
    libre = shutil.disk_usage(cfg.RACINE_RPI).free / 1e9
    note(libre > 1.0, f"place libre : {libre:.1f} Go")
    try:
        cfg.verifier_config()
        note(True, "config.py correct")
    except ValueError as e:
        note(False, f"config.py incorrect : {e}")
    for ligne in cfg.resume_a_verifier():
        rapport.ecrire(f"À VÉRIFIER : {ligne}")
    ce.info(f"{len(cfg.resume_a_verifier())} réglages restent « à vérifier » (voir le rapport).")
    return echecs


def main() -> int:
    ce.installer_signaux()
    ce.titre("ESSAI 0 : VÉRIFICATION DU SYSTÈME (aucun mouvement)")
    rapport = ce.Rapport("essai_00", simulation=False)
    try:
        echecs = verifier(rapport)
        ce.etape("Bilan")
        rapport.mesure(echecs == 0, f"{echecs} échec(s)" + ("" if echecs else " : la RPi est prête"))
    except (ce.Quitter, KeyboardInterrupt):
        ce.info("Arrêté.")
        echecs = -1
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return 0 if echecs == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
