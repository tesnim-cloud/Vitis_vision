#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essai_01_frequence_impulsions.py : fréquence maximale des impulsions PUL sur la RPi 5.

Machine vision 1, Vitis Optima. Script autonome : aucune dépendance au code V3.
Procédure complète : rpi/essais/README.md.

Machine (14/12, config.py) : driver 1 = ROTATION (PUL GPIO 17), driver 2 = TRANSLATION
(PUL GPIO 27). Les deux DM860H : 6400 pas/tr, 4,86 A efficace. Le driver est déduit de
l'axe : on ne le demande plus.

    Partie A, SANS moteur (ENA = 1) : PUL du driver 2 (translation)
        python3 essai_01_frequence_impulsions.py a
    Partie B, AVEC moteur : translation (aller-retour borné, galets surveillés) ou rotation
        python3 essai_01_frequence_impulsions.py b --axe translation --methode tx_pulse
    Sur PC, sans matériel : ajouter --simulation (jamais demandé au menu : sur la RPi,
    une simulation donne des chiffres FAUX).

Translation (ajoutée le 14/12, demande de Julien : la rotation a un défaut mécanique) :
chaque palier est un ALLER puis un RETOUR du même nombre de pas, borné par la place
libre mesurée à la main jusqu'au galet le plus proche. Les galets d'origine et de fin
(0x26, lus dans vitis_rpi/config.py) sont surveillés pendant le mouvement : un galet
actionné arrête les impulsions aussitôt, sans retour automatique.

Méthodes d'émission comparées :
    thread_v3       thread Python + lgpio, comme la V3 (sleep puis impulsion
                    haute en attente active ; indus_V3/libs/moteur.py l. 238-269)
    boucle_active   thread Python + lgpio, attente active seulement (plafond de Python)
    tx_pulse        lgpio.tx_pulse : impulsions cadencées par le thread C de lgpio.
                    La doc lgpio dit « software timed » : ce n'est PAS du matériel.

Non testé ici : PWM matériel du RP1 (/sys/class/pwm). Les broches PUL de la V3
(GPIO 17 et 27) ne sont a priori pas des sorties PWM matérielles : à vérifier.

Sécurité :
  - refuse de démarrer si le service vitis-optima tourne (comme la V3) ;
  - au démarrage : relais à 0, ENA des 8 drivers à 1 (moteurs libres), PUL à 0 ;
  - translation : aller-retour borné par la place libre, galets surveillés ;
  - arrêt sûr unique dans le `finally` (PUL à 0, ENA = 1, relais à 0),
    aussi sur Ctrl+C, SIGTERM et fermeture de la fenêtre (SIGHUP).
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

# ═══════════════════════════════════════════════════════════════════════════
#  CONSTANTES : reprises de la V3, confirmées au banc le 14/12 (essais 0 et 2)
#  Toutes reprises de Vitis-Optima/indus_V3 (lecture seule), ligne citée.
# ═══════════════════════════════════════════════════════════════════════════

NOM_SERVICE = "vitis-optima.service"      # indus_V3/config.py l. 83
I2C_BUS_ID = 1                            # config.py l. 79 (/dev/i2c-1)

MCP_RELAIS_ADDR = 0x24                    # config.py l. 105 : port A = relais (EV)
MCP_DRIVERS_ADDR = 0x25                   # config.py l. 106 : A = DIR, B = ENA

GPIO_CHIP_CANDIDATS = (4, 0)              # config.py l. 129
GPIO_CHIP_LIBELLE = "rp1"                 # config.py l. 130

# Drivers du PCB utilisés en V3. DIR driver n → port A bit (8 − n) (inversé),
# ENA driver n → port B bit (n − 1) (config.py l. 241-243).
DRIVERS = {
    1: {"pul": 17, "bit_dir": 7, "bit_ena": 0},   # config.py l. 134, 245-246
    2: {"pul": 27, "bit_dir": 6, "bit_ena": 1},   # config.py l. 135, 247-248
}
# Quel driver porte quel axe : config.py (DRIVER_DE_L_AXE ; 14/12 : driver 1 = rotation,
# driver 2 = translation). Déduit de l'axe, jamais demandé.
MCP_ENTREES_ADDR = 0x26                   # config.py : galets sur le port B (relevé du 14/12)
_GPIOA = 0x12                             # registre de lecture des entrées (BANK = 0)
MARGE_GALET_MM = 2.0                      # choix de l'essai : garde retirée de la place libre
PERIODE_SURVEILLANCE_S = 0.002            # lecture des galets toutes les 2 ms (choix de l'essai)


def _config():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from vitis_rpi import config as cfg       # noqa: PLC0415
    return cfg


def nom_driver(numero: int) -> str:
    """« driver 2 (translation) »."""
    for axe in ("translation", "rotation"):
        if driver_config(axe) == str(numero):
            return f"driver {numero} ({axe})"
    return f"driver {numero} (inutilisé)"


def driver_config(axe: str) -> str:
    """Driver de l'axe lu dans vitis_rpi/config.py, sinon le relevé du 14/12."""
    try:
        cfg = _config()
        return str(cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION if axe == "translation" else cfg.AXE_ROTATION])
    except Exception:                          # noqa: BLE001 : essai autonome
        return "2" if axe == "translation" else "1"


def galets_config() -> dict | None:
    """Galets d'origine et de fin (config.py) : {nom: (mcp, port, bit, contact)}.
    None si config.py est illisible : la translation est alors refusée."""
    try:
        cfg = _config()
        return {nom: (e["mcp"], e["port"], e["bit"], e["contact"])
                for nom, e in cfg.CAPTEURS_TRANSLATION.items()
                if nom in (cfg.CAPTEUR_ORIGINE, cfg.CAPTEUR_FIN)}
    except Exception:                          # noqa: BLE001
        return None


ENA_MOTEUR_EXCITE = 0                     # config.py l. 253 (étage non inverseur)
ENA_MOTEUR_LIBRE = 1                      # config.py l. 254
ENA_TOUS_LIBRES = 0xFF                    # les 8 drivers libres (libs/materiel.py l. 47)

LARGEUR_IMPULSION_US = 50                 # config.py l. 284 (fiche DM860H : mini 2,5 µs)
LARGEUR_MIN_US = 2.5                      # config.py l. 284 (fiche, à vérifier)
ENA_AVANT_DIR_S = 0.010                   # config.py l. 281
DIR_AVANT_PAS_S = 0.005                   # config.py l. 282 (fiche : mini 5 µs)

PAS_PAR_TOUR_DEFAUT = 6400                # D 14/12 : les deux DM860H réglés à 6400 pas/tr (SW5-SW8)
# Moteurs (D 14/12) : StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, 5,0 A/phase ; DM860H à 4,86 A efficace.
VITESSE_DEMARRAGE_DEG_S = 1.0             # config.py l. 354 (« à ajuster » en V3)
DUREE_RAMPE_S = 2.0                       # config.py l. 355
PAS_VIS_MM = 1.5                          # vis de la translation (memoire/11 § 6, décision du 09/12)

# Registres MCP23017, BANK = 0 (libs/materiel.py l. 36-40)
_IODIRA, _IOCON, _GPPUA, _OLATA = 0x00, 0x0A, 0x0C, 0x14

# Fréquences de la partie A par défaut (points d'essai, pas des valeurs machine).
FREQUENCES_A_DEFAUT = "500,1000,1324,2000,5000,10000,20000,50000"
METHODES = ("thread_v3", "boucle_active", "tx_pulse")

DOSSIER_RESULTATS = Path(__file__).resolve().parent / "resultats"


# ═══════════════════════════════════════════════════════════════════════════
#  ARRÊT : SIGTERM / SIGHUP → même chemin que Ctrl+C
# ═══════════════════════════════════════════════════════════════════════════

class ArretDemande(KeyboardInterrupt):
    """Levée par SIGTERM ou SIGHUP : traitée comme Ctrl+C, donc par le `finally`."""


def _signal_arret(sig, _frame):
    raise ArretDemande(f"signal {sig}")


def installer_signaux() -> None:
    signal.signal(signal.SIGTERM, _signal_arret)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, _signal_arret)


def autre_programme_actif() -> str | None:
    """Comme indus_V3/libs/materiel.py l. 183-197."""
    if os.environ.get("INVOCATION_ID"):
        return None
    try:
        actif = subprocess.run(["systemctl", "is-active", "--quiet", NOM_SERVICE],
                               timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None
    if not actif:
        return None
    return (f"le service {NOM_SERVICE} pilote déjà la machine. L'arrêter d'abord : "
            f"sudo systemctl stop {NOM_SERVICE}")


# ═══════════════════════════════════════════════════════════════════════════
#  FAUX MATÉRIEL (--simulation) : PC Windows sans lgpio ni I2C
# ═══════════════════════════════════════════════════════════════════════════

class FauxSMBus:
    def __init__(self, _numero):
        self.registres = {}

    def write_byte_data(self, adresse, registre, valeur):
        self.registres[(adresse, registre)] = valeur

    def read_byte_data(self, adresse, registre):
        return self.registres.get((adresse, registre), 0)

    def close(self):
        pass


class FauxLgpio:
    """Imite les fonctions de lgpio utilisées ici. Les fronts descendants écrits
    sur une broche PUL sont renvoyés à la fonction de rappel de la broche de
    bouclage, horodatés en ns, comme le ferait un vrai fil de bouclage."""

    FALLING_EDGE = 2
    TX_PWM = 0

    def __init__(self):
        self._niveaux = {}
        self._rappel = None          # fonction(chip, gpio, niveau, tick)
        self._tx = {}                # broche → thread d'émission

    def gpiochip_open(self, numero):
        return numero

    def gpiochip_close(self, _puce):
        pass

    def gpio_get_chip_info(self, puce):
        return (0, 54, f"gpiochip{puce}", "pinctrl-rp1 (simulation)")

    def gpio_claim_output(self, _puce, broche, niveau=0):
        self._niveaux[broche] = niveau

    def gpio_claim_alert(self, _puce, broche, _fronts, _drapeaux=0, _notif=None):
        self._niveaux[broche] = 0

    def gpio_free(self, _puce, broche):
        self._niveaux.pop(broche, None)

    def gpio_write(self, _puce, broche, niveau):
        avant = self._niveaux.get(broche, 0)
        self._niveaux[broche] = niveau
        if avant == 1 and niveau == 0 and self._rappel is not None:
            self._rappel(0, broche, 0, time.perf_counter_ns())

    def callback(self, _puce, _broche, _front, fonction):
        self._rappel = fonction
        faux = self

        class _Rappel:
            def cancel(self):
                faux._rappel = None
        return _Rappel()

    def tx_pulse(self, puce, broche, on_us, off_us, _offset=0, cycles=0):
        if on_us == 0 and off_us == 0:
            return 1
        periode_s = (on_us + off_us) * 1e-6

        def emettre():
            # Horodatage idéal : la simulation ne dit rien du vrai lgpio.
            t0 = time.perf_counter_ns()
            for i in range(cycles):
                if self._rappel is not None:
                    self._rappel(puce, broche, 0, t0 + int((i * periode_s + on_us * 1e-6) * 1e9))
            fin = time.perf_counter() + cycles * periode_s
            while time.perf_counter() < fin:
                time.sleep(0.001)

        precedent = self._tx.get(broche)
        if precedent is not None:
            precedent.join()
        fil = threading.Thread(target=emettre, daemon=True)
        self._tx[broche] = fil
        fil.start()
        return 1

    def tx_busy(self, _puce, broche, _type):
        fil = self._tx.get(broche)
        return 1 if fil is not None and fil.is_alive() else 0

    def tx_room(self, puce, broche, type_):
        return 0 if self.tx_busy(puce, broche, type_) else 1


# ═══════════════════════════════════════════════════════════════════════════
#  MATÉRIEL : MCP 0x24 / 0x25 et puce GPIO
# ═══════════════════════════════════════════════════════════════════════════

class Materiel:
    def __init__(self, simulation: bool):
        self.simulation = simulation
        if simulation:
            self.lg = FauxLgpio()
            self._SMBus = FauxSMBus
        else:
            import lgpio                     # noqa: PLC0415 (RPi seulement)
            from smbus2 import SMBus         # noqa: PLC0415
            self.lg = lgpio
            self._SMBus = SMBus
        self.bus = None
        self.puce = None
        self.olat_dir = 0x00                 # image du port A du 0x25 (DIR)
        self.olat_ena = ENA_TOUS_LIBRES      # image du port B du 0x25 (ENA)
        self.broches_sortie: list[int] = []
        self.broche_bouclage: int | None = None

    # ── I2C ───────────────────────────────────────────────────────────────
    def _ecrire(self, adresse, registre, valeur):
        self.bus.write_byte_data(adresse, registre, valeur & 0xFF)

    def _configurer_mcp(self, adresse, olat, iodir):
        """Latch AVANT direction : aucune sortie transitoire (libs/materiel.py l. 107-117)."""
        self._ecrire(adresse, _IOCON, 0x00)
        for port in (0, 1):
            self._ecrire(adresse, _OLATA + port, olat[port])
            self._ecrire(adresse, _GPPUA + port, 0x00 if iodir[port] == 0x00 else 0xFF)
            self._ecrire(adresse, _IODIRA + port, iodir[port])

    def ouvrir(self, broches_pul: list[int], bouclage: int | None) -> None:
        self.bus = self._SMBus(I2C_BUS_ID)
        # 0x24 : relais (port A) à 0 = EV au repos ; port B en entrée (config.py l. 113).
        self._configurer_mcp(MCP_RELAIS_ADDR, (0x00, 0x00), (0x00, 0xFF))
        # 0x25 : DIR à 0, ENA des 8 drivers à 1 = moteurs libres (config.py l. 115, 255-257).
        self._configurer_mcp(MCP_DRIVERS_ADDR, (self.olat_dir, self.olat_ena), (0x00, 0x00))
        # 0x26 : 16 entrées avec pull-up (config.py MCP_IODIR / MCP_GPPU) : galets.
        self._configurer_mcp(MCP_ENTREES_ADDR, (0x00, 0x00), (0xFF, 0xFF))
        print("  · relais à 0, ENA des 8 drivers à 1 (moteurs libres), entrées des galets prêtes")
        self.puce = self._ouvrir_puce()
        for broche in broches_pul:
            self.lg.gpio_claim_output(self.puce, broche, 0)
            self.broches_sortie.append(broche)
        if bouclage is not None:
            # Doc lgpio : la broche doit être réservée pour les alertes avant callback().
            self.lg.gpio_claim_alert(self.puce, bouclage, self.lg.FALLING_EDGE)
            self.broche_bouclage = bouclage

    def _ouvrir_puce(self) -> int:
        """Comme libs/materiel.py l. 200-220 : seule la puce « rp1 » est retenue."""
        for numero in GPIO_CHIP_CANDIDATS:
            try:
                puce = self.lg.gpiochip_open(numero)
            except Exception:                              # noqa: BLE001
                continue
            try:
                infos = self.lg.gpio_get_chip_info(puce)
            except Exception:                              # noqa: BLE001
                infos = ()
            if any(GPIO_CHIP_LIBELLE in str(champ).lower() for champ in infos):
                print(f"  · GPIO : gpiochip{numero} retenu")
                return puce
            self.lg.gpiochip_close(puce)
        raise RuntimeError(f"aucune puce GPIO « {GPIO_CHIP_LIBELLE} » (ls /dev/gpiochip*)")

    def galets_actionnes(self, galets: dict) -> list[str]:
        """Noms des galets actionnés (pull-up : NO actionné = 0, NF actionné = 1)."""
        ports = {}
        res = []
        for nom, (adresse, port, bit, contact) in galets.items():
            cle = (adresse, port)
            if cle not in ports:
                ports[cle] = self.bus.read_byte_data(adresse, _GPIOA + (0 if port == "A" else 1))
            niveau = (ports[cle] >> bit) & 1
            if niveau == (0 if contact == "NO" else 1):
                res.append(nom)
        return res

    # ── DIR / ENA ─────────────────────────────────────────────────────────
    def ecrire_ena(self, bit: int, excite: bool) -> None:
        niveau = ENA_MOTEUR_EXCITE if excite else ENA_MOTEUR_LIBRE
        valeur = (self.olat_ena | (1 << bit)) if niveau else (self.olat_ena & ~(1 << bit))
        self._ecrire(MCP_DRIVERS_ADDR, _OLATA + 1, valeur)
        self.olat_ena = valeur & 0xFF

    def ecrire_dir(self, bit: int, niveau: int) -> None:
        valeur = (self.olat_dir | (1 << bit)) if niveau else (self.olat_dir & ~(1 << bit))
        self._ecrire(MCP_DRIVERS_ADDR, _OLATA, valeur)
        self.olat_dir = valeur & 0xFF

    # ── Arrêt sûr (chemin unique) ─────────────────────────────────────────
    def mettre_en_securite(self) -> bool:
        """PUL à 0, ENA des 8 drivers à 1, relais à 0. Chaque étape est tentée."""
        ok = True
        if self.puce is not None:
            for broche in self.broches_sortie:
                try:
                    self.lg.tx_pulse(self.puce, broche, 0, 0)   # arrête un tx_pulse en cours
                except Exception:                              # noqa: BLE001
                    pass
                try:
                    self.lg.gpio_write(self.puce, broche, 0)
                except Exception as erreur:                    # noqa: BLE001
                    print(f"  ATTENTION : GPIO {broche} non remis à 0 ({erreur})")
                    ok = False
        if self.bus is not None:
            try:
                self._ecrire(MCP_DRIVERS_ADDR, _OLATA + 1, ENA_TOUS_LIBRES)
                self.olat_ena = ENA_TOUS_LIBRES
            except OSError as erreur:
                print(f"  ATTENTION : ENA non remis à 1 ({erreur})")
                ok = False
            try:
                self._ecrire(MCP_RELAIS_ADDR, _OLATA, 0x00)
            except OSError as erreur:
                print(f"  ATTENTION : relais non remis à 0 ({erreur})")
                ok = False
        return ok

    def fermer(self) -> bool:
        ok = self.mettre_en_securite()
        if self.puce is not None:
            for broche in self.broches_sortie + ([self.broche_bouclage] if self.broche_bouclage else []):
                try:
                    self.lg.gpio_free(self.puce, broche)
                except Exception:                              # noqa: BLE001
                    pass
            try:
                self.lg.gpiochip_close(self.puce)
            except Exception:                                  # noqa: BLE001
                pass
            self.puce = None
        if self.bus is not None:
            self.bus.close()
            self.bus = None
        return ok


# ═══════════════════════════════════════════════════════════════════════════
#  BOUCLAGE : relecture de PUL sur une entrée libre (optionnel)
# ═══════════════════════════════════════════════════════════════════════════

class Bouclage:
    """Compte les fronts descendants relus (horodatage noyau en ns, doc lgpio).
    Les alertes passent par un thread de lgpio : à très haute fréquence, la file
    peut déborder. Un écart ici peut venir de la relecture, pas de l'émission :
    à interpréter avec prudence."""

    def __init__(self, materiel: Materiel):
        self.m = materiel
        self.ticks: list[int] = []
        self._rappel = None

    def armer(self) -> None:
        self.ticks = []
        if self.m.broche_bouclage is None:
            return
        self._rappel = self.m.lg.callback(self.m.puce, self.m.broche_bouclage,
                                          self.m.lg.FALLING_EDGE, self._front)

    def _front(self, _puce, _broche, niveau, tick):
        if niveau == 0:
            self.ticks.append(tick)

    def desarmer(self) -> None:
        time.sleep(0.05)                      # laisse arriver les dernières alertes
        if self._rappel is not None:
            self._rappel.cancel()
            self._rappel = None


# ═══════════════════════════════════════════════════════════════════════════
#  ÉMISSION DES IMPULSIONS
# ═══════════════════════════════════════════════════════════════════════════

def largeur_us(frequence: float, largeur_demandee_us: float) -> float:
    """État haut : la largeur demandée, plafonnée à la moitié de la période."""
    return min(largeur_demandee_us, 0.5e6 / frequence)


def emettre_thread(m: Materiel, broche: int, periodes_s: list[float], largeur_s: float,
                   avec_sleep: bool, arret: threading.Event) -> tuple[list[int], float]:
    """Émet une impulsion par période, dans un thread, comme la V3.
    Renvoie (horodatages ns des fronts descendants, retard max en s).
    avec_sleep = True : copie de indus_V3/libs/moteur.py l. 242-269."""
    fronts = [0] * len(periodes_s)
    resultat = {"n": 0, "retard": 0.0, "erreur": None}
    lg, puce = m.lg, m.puce

    def tache():
        t_prochain = time.perf_counter() + DIR_AVANT_PAS_S
        n = 0
        retard_max = 0.0
        try:
            while n < len(periodes_s) and not arret.is_set():
                if avec_sleep:
                    attente = t_prochain - time.perf_counter()
                    if attente > 0:
                        time.sleep(attente)
                else:
                    while time.perf_counter() < t_prochain:
                        pass
                retard = time.perf_counter() - t_prochain
                retard_max = max(retard_max, retard)
                lg.gpio_write(puce, broche, 1)
                fin = time.perf_counter() + largeur_s
                while time.perf_counter() < fin:
                    pass
                lg.gpio_write(puce, broche, 0)       # front descendant = le pas
                t_pas = time.perf_counter()
                fronts[n] = time.perf_counter_ns()
                n += 1
                if n < len(periodes_s):
                    t_prochain = t_pas + periodes_s[n]
        except Exception as erreur:                  # noqa: BLE001
            resultat["erreur"] = erreur
            try:
                lg.gpio_write(puce, broche, 0)
            except Exception:                        # noqa: BLE001
                pass
        resultat["n"], resultat["retard"] = n, retard_max

    fil = threading.Thread(target=tache, name="impulsions", daemon=True)
    fil.start()
    try:
        while fil.is_alive():
            fil.join(0.1)                            # Ctrl+C reste possible
    except BaseException:
        # Ctrl+C ou SIGTERM : le thread s'arrête AVANT la mise en sécurité,
        # sinon il pourrait écrire PUL après le `finally`.
        arret.set()
        fil.join(1.0)
        raise
    if resultat["erreur"] is not None:
        raise resultat["erreur"]
    return fronts[:resultat["n"]], resultat["retard"]


def emettre_tx_pulse(m: Materiel, broche: int, segments: list[tuple[float, int]],
                     largeur_demandee_us: float, arret: threading.Event) -> float:
    """Émet des segments (fréquence, nombre d'impulsions) par lgpio.tx_pulse, mis en
    file l'un après l'autre (tx_room). Renvoie la durée totale mesurée (s), de
    l'appel à la fin de tx_busy (précision : ~1 ms, scrutation)."""
    lg, puce = m.lg, m.puce
    type_tx = getattr(lg, "TX_PWM", 0)
    time.sleep(DIR_AVANT_PAS_S)
    t0 = time.perf_counter()
    for frequence, nombre in segments:
        if nombre <= 0:
            continue
        on = largeur_us(frequence, largeur_demandee_us)
        off = 1e6 / frequence - on
        # lgpio attend des µs entiers : arrondi, fréquence réelle notée dans le CSV.
        on_i, off_i = max(1, round(on)), max(1, round(off))
        while lg.tx_room(puce, broche, type_tx) <= 0:
            if arret.is_set():
                return time.perf_counter() - t0
            time.sleep(0.0005)
        lg.tx_pulse(puce, broche, on_i, off_i, 0, nombre)
    while lg.tx_busy(puce, broche, type_tx):
        if arret.is_set():
            break
        time.sleep(0.001)
    if arret.is_set():
        try:
            lg.tx_pulse(puce, broche, 0, 0)          # vide la file : arrêt réel du train
            lg.gpio_write(puce, broche, 0)
        except Exception:                            # noqa: BLE001
            pass
    return time.perf_counter() - t0


def frequence_tx_pulse(frequence: float, largeur_demandee_us: float) -> float:
    """Fréquence réellement programmée après arrondi à la µs."""
    on = largeur_us(frequence, largeur_demandee_us)
    on_i, off_i = max(1, round(on)), max(1, round(1e6 / frequence - on))
    return 1e6 / (on_i + off_i)


# ═══════════════════════════════════════════════════════════════════════════
#  STATISTIQUES
# ═══════════════════════════════════════════════════════════════════════════

def stats_fronts(fronts_ns: list[int], frequence: float) -> dict:
    """Fréquence obtenue et gigue à partir des horodatages des fronts descendants."""
    if len(fronts_ns) < 3:
        return {"f_obtenue": "", "gigue_ecart_type_us": "", "ecart_max_us": "",
                "periode_max_us": ""}
    periodes = [(b - a) / 1000 for a, b in zip(fronts_ns, fronts_ns[1:])]
    attendue = 1e6 / frequence
    f_obtenue = (len(fronts_ns) - 1) / ((fronts_ns[-1] - fronts_ns[0]) * 1e-9)
    return {
        "f_obtenue": round(f_obtenue, 1),
        "gigue_ecart_type_us": round(statistics.pstdev(periodes), 2),
        "ecart_max_us": round(max(abs(p - attendue) for p in periodes), 2),
        "periode_max_us": round(max(periodes), 2),
    }


# ═══════════════════════════════════════════════════════════════════════════
#  CSV
# ═══════════════════════════════════════════════════════════════════════════

class Resultats:
    def __init__(self, partie: str, colonnes: list[str], simulation: bool):
        DOSSIER_RESULTATS.mkdir(exist_ok=True)
        suffixe = "_simulation" if simulation else ""
        nom = f"essai_01_partie_{partie}_{time.strftime('%Y-%m-%d_%H%M%S')}{suffixe}.csv"
        self.chemin = DOSSIER_RESULTATS / nom
        self.colonnes = colonnes
        with open(self.chemin, "w", newline="", encoding="utf-8") as f:
            csv.writer(f, delimiter=";").writerow(colonnes)

    def ajouter(self, ligne: dict) -> None:
        # Écrit ligne par ligne : un arrêt brutal garde les mesures déjà faites.
        with open(self.chemin, "a", newline="", encoding="utf-8") as f:
            csv.writer(f, delimiter=";").writerow([ligne.get(c, "") for c in self.colonnes])


# ═══════════════════════════════════════════════════════════════════════════
#  PARTIE A : sans moteur
# ═══════════════════════════════════════════════════════════════════════════

COLONNES_A = ["methode", "f_demandee", "f_programmee", "largeur_us", "impulsions_demandees",
              "impulsions_emises", "impulsions_relues", "impulsions_manquees", "f_obtenue",
              "f_relue", "gigue_ecart_type_us", "ecart_max_us", "periode_max_us",
              "retard_max_us", "duree_mesuree_s", "duree_theorique_s", "mesure", "remarque"]


def partie_a(m: Materiel, args, arret: threading.Event) -> None:
    driver = DRIVERS[args.driver]
    broche = driver["pul"]
    frequences = [float(x) for x in args.frequences.split(",") if x.strip()]
    methodes = [x.strip() for x in args.methodes.split(",") if x.strip()]
    for methode in methodes:
        if methode not in METHODES:
            raise SystemExit(f"méthode inconnue : {methode} (choix : {', '.join(METHODES)})")
    res = Resultats("a", COLONNES_A, args.simulation)
    bouclage = Bouclage(m)
    print(f"\n  PUL du {nom_driver(args.driver)} = GPIO {broche} ; ENA de tous les drivers = 1 (libres)")
    print(f"  Bouclage : {'GPIO ' + str(m.broche_bouclage) if m.broche_bouclage is not None else 'aucun'}")
    print(f"  Résultats : {res.chemin}\n")
    print(f"  {'méthode':<14}{'demandée':>10}{'obtenue':>10}{'relue':>10}"
          f"{'gigue µs':>10}{'écart max':>11}{'manquées':>10}")

    for methode in methodes:
        for frequence in frequences:
            if arret.is_set():
                return
            nombre = max(10, int(frequence * args.duree))
            larg = largeur_us(frequence, args.largeur_us)
            ligne = {"methode": methode, "f_demandee": frequence, "largeur_us": round(larg, 2),
                     "impulsions_demandees": nombre,
                     "duree_theorique_s": round(nombre / frequence, 4)}
            if larg < LARGEUR_MIN_US:
                ligne["remarque"] = f"largeur < {LARGEUR_MIN_US} µs (fiche) : non émis"
                res.ajouter(ligne)
                print(f"  {methode:<14}{frequence:>10.0f}  ignorée : impulsion < {LARGEUR_MIN_US} µs")
                continue
            bouclage.armer()
            t0 = time.perf_counter()
            if methode in ("thread_v3", "boucle_active"):
                fronts, retard = emettre_thread(m, broche, [1.0 / frequence] * nombre, larg * 1e-6,
                                                avec_sleep=(methode == "thread_v3"), arret=arret)
                duree = time.perf_counter() - t0
                ligne.update(stats_fronts(fronts, frequence))
                ligne.update({"f_programmee": frequence, "impulsions_emises": len(fronts),
                              "retard_max_us": round(retard * 1e6, 1),
                              "mesure": "horodatage Python après chaque front"})
            else:
                f_prog = frequence_tx_pulse(frequence, args.largeur_us)
                duree = emettre_tx_pulse(m, broche, [(frequence, nombre)], args.largeur_us, arret)
                ligne.update({"f_programmee": round(f_prog, 1), "impulsions_emises": "",
                              "f_obtenue": round(nombre / duree, 1) if duree > 0 else "",
                              "mesure": "durée totale (tx_busy) ; fronts : bouclage seulement"})
            bouclage.desarmer()
            ligne["duree_mesuree_s"] = round(duree, 4)
            if m.broche_bouclage is not None:
                relus = len(bouclage.ticks)
                ligne["impulsions_relues"] = relus
                ligne["impulsions_manquees"] = nombre - relus
                s = stats_fronts(bouclage.ticks, frequence)
                ligne["f_relue"] = s["f_obtenue"]
                if methode == "tx_pulse":      # seule mesure fine possible pour tx_pulse
                    for cle in ("gigue_ecart_type_us", "ecart_max_us", "periode_max_us"):
                        ligne[cle] = s[cle]
                    ligne["mesure"] = "bouclage (horodatage noyau)"
            res.ajouter(ligne)
            print(f"  {methode:<14}{frequence:>10.0f}{str(ligne.get('f_obtenue', '')):>10}"
                  f"{str(ligne.get('f_relue', '')):>10}{str(ligne.get('gigue_ecart_type_us', '')):>10}"
                  f"{str(ligne.get('ecart_max_us', '')):>11}{str(ligne.get('impulsions_manquees', '')):>10}")
    print(f"\n  CSV : {res.chemin}")


# ═══════════════════════════════════════════════════════════════════════════
#  PARTIE B : avec moteur, translation (aller-retour borné) ou rotation
# ═══════════════════════════════════════════════════════════════════════════

def vitesse_rampe(t: float, v0: float, v1: float, duree: float) -> float:
    """Rampe en S (demi-cosinus), comme indus_V3/libs/moteur.py l. 45-52."""
    a = min(t / duree, 1.0) if duree > 0 else 1.0
    a = (1 - math.cos(math.pi * a)) / 2
    return v0 + (v1 - v0) * a


def periodes_rampe(v0: float, v1: float, duree: float) -> list[float]:
    """Rampe découpée dans le temps (moteur.py l. 55-68)."""
    periodes, t = [], 0.0
    while t < duree:
        p = 1.0 / vitesse_rampe(t, v0, v1, duree)
        periodes.append(p)
        t += p
    return periodes


def profil_tours_entiers(v0: float, v_cible: float, rampe_s: float, palier_s: float,
                         pas_par_tour: int, tours_min: int) -> tuple[list[float], int]:
    """Rampe, palier, rampe miroir ; total = nombre ENTIER de tours (≥ tours_min),
    pour que le repère revienne en place. Renvoie (périodes, nombre de tours)."""
    montee = periodes_rampe(v0, v_cible, rampe_s)
    descente = list(reversed(montee))
    palier = int(v_cible * palier_s)
    total = len(montee) + palier + len(descente)
    tours = max(tours_min, math.ceil(total / pas_par_tour))
    palier = tours * pas_par_tour - len(montee) - len(descente)
    return montee + [1.0 / v_cible] * palier + descente, tours


def segments_tx(periodes: list[float], ecart: float = 0.05) -> list[tuple[float, int]]:
    """Découpe le profil en marches (fréquence, nombre) pour tx_pulse : la rampe
    devient un escalier. Une marche s'arrête dès que la fréquence s'écarte de plus
    de `ecart` (5 %) de son début. Chaque marche prend la fréquence la plus BASSE
    de ses pas : jamais plus vite que le profil. Le total de pas est conservé."""
    segments: list[tuple[float, int]] = []
    debut, p_max, n = None, 0.0, 0
    for p in periodes:
        if debut is not None and abs(p - debut) > ecart * debut:
            segments.append((1.0 / p_max, n))
            debut, p_max, n = None, 0.0, 0
        if debut is None:
            debut = p
        p_max = max(p_max, p)
        n += 1
    if n:
        segments.append((1.0 / p_max, n))
    return segments


class Surveillance:
    """Thread qui lit les galets toutes les PERIODE_SURVEILLANCE_S pendant un mouvement
    de translation. Un galet actionné (ou l'arrêt général) lève `stop` : les impulsions
    s'arrêtent. Le thread d'impulsions n'utilise pas l'I2C : pas de conflit de bus."""

    def __init__(self, m: Materiel, galets: dict, arret_general: threading.Event):
        self.m, self.galets, self.arret_general = m, galets, arret_general
        self.stop = threading.Event()
        self.vus: list[str] = []
        self.erreur: Exception | None = None
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._boucle, name="galets", daemon=True)

    def _boucle(self):
        while not self._fin.is_set():
            if self.arret_general.is_set():
                self.stop.set()
                return
            try:
                vus = self.m.galets_actionnes(self.galets)
            except Exception as e:                   # noqa: BLE001 : I2C perdu = arrêt
                self.erreur = e
                self.stop.set()
                return
            if vus:
                self.vus = vus
                self.stop.set()
                return
            time.sleep(PERIODE_SURVEILLANCE_S)

    def __enter__(self):
        self._fil.start()
        return self

    def __exit__(self, *_):
        self._fin.set()
        self._fil.join(1.0)


def profil_borne(v0: float, v_cible: float, rampe_s: float, palier_s: float,
                 pas_max: int) -> list[float] | None:
    """Rampe, palier, rampe miroir, au plus `pas_max` pas (place libre). Le palier est
    raccourci si besoin. None si les deux rampes seules dépassent pas_max."""
    montee = periodes_rampe(v0, v_cible, rampe_s)
    descente = list(reversed(montee))
    reste = pas_max - len(montee) - len(descente)
    if reste < 0:
        return None
    palier = min(int(v_cible * palier_s), reste)
    return montee + [1.0 / v_cible] * palier + descente


COLONNES_B = ["heure", "axe", "methode", "driver", "pas_par_tour", "f_cible", "tours_par_s",
              "deg_par_s", "mm_s_si_vis_1_5", "rampe_s", "palier_s", "tours_demandes",
              "pas_demandes", "pas_emis", "duree_s", "retard_max_us", "repere_en_place",
              "bruit_ou_decrochage", "galet_vu", "remarque"]


def demander(texte: str) -> str:
    return input(f"\n  {texte} ").strip().lower()


def partie_b(m: Materiel, args, arret: threading.Event) -> None:
    driver = DRIVERS[args.driver]
    pas_tour = args.pas_par_tour
    v0 = VITESSE_DEMARRAGE_DEG_S * pas_tour / 360.0
    translation = args.axe == "translation"
    print(f"\n  PARTIE B : AVEC MOTEUR, {args.axe.upper()}.")
    print(f"  {nom_driver(args.driver).capitalize()} : PUL GPIO {driver['pul']}, DIR 0x25 GPA{driver['bit_dir']},"
          f" ENA 0x25 GPB{driver['bit_ena']} ; {pas_tour} pas/tr ; méthode {args.methode}.")
    galets, pas_max = None, None
    if translation:
        galets = galets_config()
        if not galets:
            print("  Abandon : galets illisibles dans vitis_rpi/config.py.")
            return
        print("  Chaque palier = ALLER puis RETOUR du même nombre de pas : le chariot revient au départ.")
        print("  Galets surveillés : " + ", ".join(f"{n} 0x{a:02X} GP{p}{b} {c}" for n, (a, p, b, c) in galets.items())
              + ". Un galet actionné arrête tout, sans retour.")
        print("  Pas de butée mécanique après les galets : main sur l'AU pendant les mouvements.")
        deja = m.galets_actionnes(galets)
        if deja:
            print(f"  Abandon : galet déjà actionné ({', '.join(deja)}). Ramener le chariot au milieu.")
            return
        try:
            libre = float(demander("Place libre du chariot jusqu'au galet le PLUS PROCHE (mm, mesurée) :")
                          .replace(",", "."))
        except ValueError:
            print("  Abandon : nombre attendu.")
            return
        course_mm = libre - MARGE_GALET_MM
        if course_mm < PAS_VIS_MM:
            print(f"  Abandon : il faut au moins {PAS_VIS_MM + MARGE_GALET_MM:g} mm "
                  f"(1 tour de vis + garde de {MARGE_GALET_MM:g} mm).")
            return
        pas_max = int(course_mm / PAS_VIS_MM * pas_tour)
        print(f"  Aller-retour au plus {course_mm:.1f} mm ({pas_max} pas), garde de {MARGE_GALET_MM:g} mm.")
        mot = "TRANSLATION"
        question = "Chariot au milieu, main sur l'AU ? Taper TRANSLATION pour continuer :"
    else:
        mot = "ROTATION"
        question = "Mains hors du mandrin, mandrin vide ? Taper ROTATION pour continuer :"
    if demander(question) != mot.lower():
        print("  Abandon : aucune impulsion émise.")
        return
    if translation:
        print("  Faire un repère fin sur le chariot et un repère fixe en face (ou un comparateur).")
    else:
        print("  Faire un repère visible sur le mandrin et un repère fixe en face.")
    res = Resultats("b", COLONNES_B, args.simulation)
    print(f"  Résultats : {res.chemin}")

    m.ecrire_ena(driver["bit_ena"], excite=True)
    time.sleep(ENA_AVANT_DIR_S)
    m.ecrire_dir(driver["bit_dir"], args.dir)
    print(f"  Moteur excité (ENA = {ENA_MOTEUR_EXCITE}), DIR = {args.dir}. Il le reste entre les "
          "paliers : une remise sous tension décale le rotor (CHANGEMENTS_V3.md l. 74).")

    while not arret.is_set():
        reponse = demander(f"Fréquence du palier en pas/s (q = fin ; départ de rampe {v0:.1f} pas/s) :")
        if reponse in ("q", ""):
            break
        try:
            f_cible = float(reponse.replace(",", "."))
        except ValueError:
            print("  Nombre attendu.")
            continue
        if f_cible <= v0:
            print(f"  Doit être > {v0:.1f} pas/s (départ de la rampe).")
            continue
        larg = largeur_us(f_cible, args.largeur_us)
        if larg < LARGEUR_MIN_US:
            print(f"  Refusé : impulsion de {larg:.2f} µs < {LARGEUR_MIN_US} µs (fiche).")
            continue
        if translation:
            periodes = profil_borne(v0, f_cible, args.rampe_s, args.palier_s, pas_max)
            if periodes is None:
                print(f"  Refusé : les rampes de {args.rampe_s:g} s dépassent la place libre. "
                      "Fréquence plus basse, ou --rampe-s plus court.")
                continue
            tours = round(len(periodes) / pas_tour, 2)
            duree_th = 2 * sum(periodes)
            print(f"  {f_cible:.0f} pas/s = {f_cible / pas_tour * PAS_VIS_MM:.3f} mm/s ; aller puis retour de"
                  f" {len(periodes) / pas_tour * PAS_VIS_MM:.2f} mm ({len(periodes)} pas), ≈ {duree_th:.1f} s."
                  " Ctrl+C = arrêt immédiat.")
        else:
            periodes, tours = profil_tours_entiers(v0, f_cible, args.rampe_s, args.palier_s,
                                                   pas_tour, args.tours)
            duree_th = sum(periodes)
            print(f"  {f_cible:.0f} pas/s = {f_cible / pas_tour:.3f} tr/s = {f_cible * 360 / pas_tour:.1f} °/s ;"
                  f" {tours} tours ({len(periodes)} pas), ≈ {duree_th:.1f} s. Ctrl+C = arrêt immédiat.")
        if demander("Lancer ? [o/n]") != "o":
            continue

        def emettre(stop: threading.Event):
            if args.methode == "tx_pulse":
                emettre_tx_pulse(m, driver["pul"], segments_tx(periodes), args.largeur_us, stop)
                return "", 0.0     # inconnu sans bouclage : tx_pulse ne compte rien
            fronts, r = emettre_thread(m, driver["pul"], periodes, larg * 1e-6,
                                       avec_sleep=(args.methode == "thread_v3"), arret=stop)
            return len(fronts), r

        t0 = time.perf_counter()
        galet_vu = ""
        if translation:
            pas_emis, retard_s = [], 0.0
            for sens in (args.dir, 1 - args.dir):           # aller, puis retour
                m.ecrire_dir(driver["bit_dir"], sens)
                time.sleep(DIR_AVANT_PAS_S)
                with Surveillance(m, galets, arret) as surv:
                    n, r = emettre(surv.stop)
                pas_emis.append(n)
                retard_s = max(retard_s, r)
                if surv.vus or surv.erreur:
                    galet_vu = ", ".join(surv.vus) or f"lecture I2C perdue ({surv.erreur})"
                    break
                if arret.is_set():
                    break
                time.sleep(0.3)
            m.ecrire_dir(driver["bit_dir"], args.dir)
            pas_emis = "/".join(str(p) for p in pas_emis)
            retard = round(retard_s * 1e6, 1) if args.methode != "tx_pulse" else ""
        else:
            n, r = emettre(arret)
            pas_emis, retard = n, (round(r * 1e6, 1) if args.methode != "tx_pulse" else "")
        duree = time.perf_counter() - t0
        if galet_vu:
            print(f"\n  ARRÊT : galet actionné ({galet_vu}). Impulsions coupées, pas de retour automatique.")
            print("  Le chariot était trop près, ou la place libre est mal mesurée. Fin de la partie B :")
            print("  ramener le chariot au milieu (moteurs libérés à la sortie) et relancer.")
        texte_repere = ("Le chariot est-il revenu exactement à son repère ? [o/n/?]" if translation
                        else "Le repère est-il revenu exactement en place ? [o/n/?]")
        repere = "galet" if galet_vu else demander(texte_repere)
        bruit = demander("Bruit anormal, vibration ou décrochage entendu ? [o/n]")
        remarque = input("  Remarque (Entrée = aucune) : ").strip()
        res.ajouter({
            "heure": time.strftime("%H:%M:%S"), "axe": args.axe, "methode": args.methode,
            "driver": args.driver, "galet_vu": galet_vu,
            "pas_par_tour": pas_tour, "f_cible": f_cible,
            "tours_par_s": round(f_cible / pas_tour, 4),
            "deg_par_s": round(f_cible * 360 / pas_tour, 2),
            "mm_s_si_vis_1_5": round(f_cible / pas_tour * PAS_VIS_MM, 3),
            "rampe_s": args.rampe_s, "palier_s": args.palier_s, "tours_demandes": tours,
            "pas_demandes": len(periodes), "pas_emis": pas_emis, "duree_s": round(duree, 3),
            "retard_max_us": retard, "repere_en_place": repere, "bruit_ou_decrochage": bruit,
            "remarque": remarque})
        if galet_vu:
            break
        if repere != "o":
            print("  Pas perdus probables : garder ce palier comme limite haute.")
    print(f"\n  CSV : {res.chemin}")


# ═══════════════════════════════════════════════════════════════════════════
#  PROGRAMME PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════

def lire_arguments(argv=None):
    p = argparse.ArgumentParser(description="Essai 1 : fréquence maximale des impulsions PUL (RPi 5).")
    p.add_argument("--simulation", action="store_true", help="faux matériel (PC, sans lgpio ni I2C)")
    sous = p.add_subparsers(dest="partie", required=True)

    a = sous.add_parser("a", help="sans moteur (ENA = 1)")
    a.add_argument("--simulation", action="store_true", default=argparse.SUPPRESS)
    a.add_argument("--driver", type=int, choices=sorted(DRIVERS), default=None,
                   help="broche PUL utilisée (défaut : driver de la translation, config.py)")
    a.add_argument("--frequences", default=FREQUENCES_A_DEFAUT, help="liste en pas/s, séparée par des virgules")
    a.add_argument("--methodes", default=",".join(METHODES), help=f"parmi {', '.join(METHODES)}")
    a.add_argument("--duree", type=float, default=2.0, help="durée visée par mesure, s (défaut 2)")
    a.add_argument("--largeur-us", type=float, default=LARGEUR_IMPULSION_US,
                   help="état haut de PUL, µs (défaut 50 comme la V3 ; plafonné à 50 %% de la période)")
    a.add_argument("--bouclage", type=int, default=None,
                   help="GPIO BCM d'entrée relié par un fil à la broche PUL (optionnel)")

    b = sous.add_parser("b", help="avec moteur : translation (aller-retour borné) ou rotation")
    b.add_argument("--simulation", action="store_true", default=argparse.SUPPRESS)
    b.add_argument("--axe", choices=("translation", "rotation"), default="translation",
                   help="moteur essayé (défaut translation, 14/12)")
    b.add_argument("--driver", type=int, choices=sorted(DRIVERS), default=None,
                   help="défaut : driver de l'axe dans config.py (1 = rotation, 2 = translation)")
    b.add_argument("--pas-par-tour", type=int, default=PAS_PAR_TOUR_DEFAUT,
                   help="réglage des DIP SW5-SW8 (défaut 6400, réglage du 14/12)")
    b.add_argument("--methode", choices=METHODES, default="tx_pulse",
                   help="défaut tx_pulse (14/12) : thread_v3 saccade au-dessus de ~4000 pas/s")
    b.add_argument("--tours", type=int, default=5, help="rotation : tours entiers minimum par palier")
    b.add_argument("--rampe-s", type=float, default=DUREE_RAMPE_S, help="durée de chaque rampe, s")
    b.add_argument("--palier-s", type=float, default=3.0, help="durée visée du palier, s")
    b.add_argument("--dir", type=int, choices=(0, 1), default=0, help="niveau de DIR")
    b.add_argument("--largeur-us", type=float, default=LARGEUR_IMPULSION_US)
    args = p.parse_args(argv)
    if args.driver is None:
        args.driver = int(driver_config(getattr(args, "axe", "translation")))
    return args


def arguments_au_menu() -> list[str]:
    """Lancement sans argument (Geany) : mêmes choix posés au clavier (q = quitter)."""
    def question(texte: str, defaut: str) -> str:
        r = input(f"\n  {texte} [{defaut}] (q = quitter) : ").strip()
        if r.lower() == "q":
            raise SystemExit(0)
        return r or defaut
    print("=" * 64)
    print("  ESSAI 1 : FRÉQUENCE DES IMPULSIONS PUL")
    print(f"  Translation = driver {driver_config('translation')}, rotation = driver {driver_config('rotation')}"
          f" ; {PAS_PAR_TOUR_DEFAUT} pas/tr, 4,86 A efficace.")
    print("=" * 64)
    print(f"   a. Partie A : sans moteur, ce que la RPi sait émettre (PUL du driver {driver_config('translation')})")
    print("   t. Partie B : moteur de TRANSLATION, aller-retour borné, galets surveillés")
    print("   r. Partie B : moteur de ROTATION")
    partie = ""
    while partie not in ("a", "t", "r"):
        partie = question("Choix", "t").lower()
    if partie == "a":
        return ["a"]
    print("\n  Méthodes : tx_pulse = lgpio cadence en C (régulier) ; thread_v3 = fil Python")
    print("  comme la V3 (saccade au-dessus de ~4000 pas/s) ; boucle_active = Python sans sleep.")
    methode = ""
    while methode not in METHODES:
        methode = question("Méthode", "tx_pulse").lower()
    return ["b", "--axe", "translation" if partie == "t" else "rotation", "--methode", methode]


def main(argv=None) -> int:
    if argv is None and len(sys.argv) == 1:
        argv = arguments_au_menu()
    args = lire_arguments(argv)
    simulation = getattr(args, "simulation", False)
    args.simulation = simulation
    print("=" * 64)
    print(f"  ESSAI 1 : FRÉQUENCE DES IMPULSIONS PUL, partie {args.partie.upper()}"
          f"{'  (SIMULATION)' if simulation else ''}")
    print("=" * 64)
    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            print(f"\n  NON LANCÉ : {occupe}\n")
            return 3
    installer_signaux()
    arret = threading.Event()
    m = Materiel(simulation)
    ok = True
    try:
        if args.partie == "a":
            broches = [DRIVERS[args.driver]["pul"]]
            bouclage = args.bouclage
        else:
            broches = [DRIVERS[args.driver]["pul"]]
            bouclage = None
        autres = [d["pul"] for n, d in DRIVERS.items() if d["pul"] not in broches]
        if bouclage is not None and bouclage in broches + autres:
            raise SystemExit("--bouclage doit être une entrée LIBRE, pas une broche PUL")
        # Les PUL des autres drivers sont aussi tenues à 0 (état connu).
        m.ouvrir(broches + autres, bouclage)
        if args.partie == "a":
            partie_a(m, args, arret)
        else:
            partie_b(m, args, arret)
    except KeyboardInterrupt as e:
        arret.set()
        print(f"\n  ARRÊT DEMANDÉ ({e.__class__.__name__}) : mise en sécurité.")
    except (OSError, RuntimeError) as erreur:
        arret.set()
        print(f"\n  ERREUR : {erreur}")
        ok = False
    finally:
        arret.set()
        # Chemin d'arrêt unique : PUL à 0, ENA des 8 drivers à 1, relais à 0.
        if m.fermer():
            print("  État sûr : PUL à 0, ENA = 1 (moteurs libres), relais à 0.")
        else:
            print("  ATTENTION : état sûr non confirmé. Couper la puissance.")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
