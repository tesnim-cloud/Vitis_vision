#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
banc_moteurs.py : accès direct aux deux moteurs pour les essais 1 et 2 (pas un essai).

Machine vision 1 (14/12, config.py) : driver 2 = TRANSLATION (PUL GPIO 27), driver 1 =
ROTATION (PUL GPIO 17). Les deux DM860T (StepperOnline) : 6400 pas/tr, 4,86 A efficace. Vis 1,5 mm (avance à étalonner).

Émission des pas : lgpio.tx_pulse (cadencé en C par lgpio). Essai 1 partie A du 14/12 :
le fil Python de la V3 n'atteint pas 1324 pas/s et saccade ; tx_pulse donne la fréquence
demandée à 0,3 % près jusqu'à 50 000 pas/s (régularité pas mesurée).

Sécurités :
  - refuse de démarrer si le service vitis-optima (V3) tourne ;
  - au démarrage : relais à 0, ENA des 8 drivers à 1 (moteurs libres), PUL à 0 ;
  - translation : galets d'origine et de fin lus toutes les 2 ms pendant le mouvement,
    galet actionné = impulsions coupées aussitôt ;
  - arrêt sûr unique (PUL à 0, ENA = 1, relais à 0), aussi sur Ctrl+C, SIGTERM, SIGHUP.
Ancien essai 1 (fréquence des impulsions) : historique git, commit 6819c12.
"""

from __future__ import annotations

import math
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

# ═══════════════════════════════════════════════════════════════════════════
#  CONSTANTES : reprises de la V3, confirmées au banc le 14/12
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

LARGEUR_IMPULSION_US = 50                 # config.py l. 284 (notice DM860T : mini 2,5 µs)
LARGEUR_MIN_US = 2.5                      # config.py l. 284 (fiche, à vérifier)
ENA_AVANT_DIR_S = 0.200                   # notice DM860T § 10 : ENA avant DIR, mini 200 ms
DIR_AVANT_PAS_S = 0.005                   # config.py l. 282 (fiche : mini 5 µs)

PAS_PAR_TOUR_DEFAUT = 6400                # D 14/12 : les deux DM860T réglés à 6400 pas/tr (SW5-SW8)
# Moteurs (D 14/12) : StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, 5,0 A/phase ; DM860T à 4,86 A efficace.
VITESSE_DEMARRAGE_DEG_S = 1.0             # config.py l. 354 (« à ajuster » en V3)
DUREE_RAMPE_S = 2.0                       # config.py l. 355
PAS_VIS_MM = 1.5                          # vis de la translation (memoire/11 § 6, décision du 09/12)

# Registres MCP23017, BANK = 0 (libs/materiel.py l. 36-40)
_IODIRA, _IOCON, _GPPUA, _OLATA = 0x00, 0x0A, 0x0C, 0x14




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
#  PROFILS DE VITESSE ET SURVEILLANCE DES GALETS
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


def profil_pas(v0: float, v_cible: float, rampe_s: float, pas: int) -> list[float]:
    """Rampe en S, palier, rampe miroir : EXACTEMENT `pas` périodes. Si le déplacement
    est trop court pour deux rampes entières, les rampes sont coupées au milieu."""
    montee = periodes_rampe(v0, v_cible, rampe_s) if v_cible > v0 else []
    n = min(len(montee), pas // 2)
    montee = montee[:n]
    return montee + [1.0 / v_cible] * (pas - 2 * n) + list(reversed(montee))


# ═══════════════════════════════════════════════════════════════════════════
#  BANC : ce qu'utilisent les essais 1 et 2
# ═══════════════════════════════════════════════════════════════════════════

# Comptage des pas réellement sortis (optionnel) : un fil entre PUL de la translation
# (GPIO 27, broche 13) et une entrée LIBRE, avec 1 kΩ en série. Mettre ici le numéro
# BCM de l'entrée (par exemple 22, broche 15 : libre sur le PCB, à vérifier). None = pas
# de fil : seuls les pas ENVOYÉS sont connus.
GPIO_BOUCLAGE: int | None = None
RAMPE_S = 0.5                             # translation : choix des essais (config : 0,5 s aussi)
# Rotation : DUREE_RAMPE_ROTATION_S de config.py (2 s, comme la V3). Le 15/12, 0,5 s faisait
# saccader le mandrin dès 20 tr/min, à l'accélération.


class Mouvement:
    def __init__(self, pas_demandes: int, pas_relus: int | None, galet: str, duree_s: float,
                 interrompu: bool):
        self.pas_demandes = pas_demandes
        self.pas_relus = pas_relus        # None : pas de fil de bouclage
        self.galet = galet                # "" ou nom du galet qui a arrêté le mouvement
        self.duree_s = duree_s
        self.interrompu = interrompu      # True : pas envoyés inconnus (arrêt en route)


class Banc:
    """Les deux moteurs en direct, driver déduit de la fonction (config.py)."""

    def __init__(self, simulation: bool = False):
        self.simulation = simulation
        self.m = Materiel(simulation)
        self.arret = threading.Event()
        self.galets = galets_config()
        cfg = _config()
        self.cfg = cfg
        self.T, self.R = cfg.AXE_TRANSLATION, cfg.AXE_ROTATION
        self.bouclage: Bouclage | None = None
        self.mm_par_tour: float | None = None   # avance mesurée (étalonnage, essai 1) ; None = config

    # ── ouverture / fermeture
    def ouvrir(self) -> None:
        if not self.simulation:
            occupe = autre_programme_actif()
            if not occupe:
                try:
                    from vitis_rpi.materiel import autre_programme_actif as autre_rpi  # noqa: PLC0415
                    occupe = autre_rpi()
                except Exception:                      # noqa: BLE001
                    occupe = None
            if occupe:
                raise RuntimeError(f"non lancé : {occupe}")
        if self.galets is None:
            raise RuntimeError("galets illisibles dans vitis_rpi/config.py")
        self.m.ouvrir([d["pul"] for d in DRIVERS.values()], GPIO_BOUCLAGE)
        if GPIO_BOUCLAGE is not None:
            self.bouclage = Bouclage(self.m)

    def fermer(self) -> bool:
        self.arret.set()
        return self.m.fermer()

    # ── axes
    def numero_driver(self, axe: str) -> int:
        return int(self.cfg.DRIVER_DE_L_AXE[axe])

    def pas_par_tour(self, axe: str) -> int:
        return int(self.cfg.PAS_PAR_TOUR[axe])

    def pas_par_mm(self) -> float:
        return self.pas_par_tour(self.T) / (self.mm_par_tour or self.cfg.PAS_VIS_MM)

    def rampe_s(self, axe: str) -> float:
        if axe == self.R:
            return float(getattr(self.cfg, "DUREE_RAMPE_ROTATION_S", RAMPE_S))
        return RAMPE_S

    def exciter(self, axe: str) -> None:
        self.m.ecrire_ena(DRIVERS[self.numero_driver(axe)]["bit_ena"], excite=True)
        time.sleep(ENA_AVANT_DIR_S)

    def galets_actionnes(self) -> list[str]:
        return self.m.galets_actionnes(self.galets)

    # ── mouvement
    def deplacer(self, axe: str, niveau_dir: int, pas: int, v_sps: float,
                 rampe_s: float | None = None, galets: bool = True) -> Mouvement:
        """`pas` impulsions sur le driver de l'axe, DIR = niveau_dir, rampe en S.
        Translation : galets surveillés, arrêt immédiat si l'un est actionné.
        galets=False : galets NON lus (essai 2, à la demande de Julien) ; main sur l'AU."""
        d = DRIVERS[self.numero_driver(axe)]
        if rampe_s is None:
            rampe_s = self.rampe_s(axe)
        v0 = min(VITESSE_DEMARRAGE_DEG_S * self.pas_par_tour(axe) / 360.0, v_sps)
        periodes = profil_pas(v0, v_sps, rampe_s, pas)
        self.m.ecrire_dir(d["bit_dir"], niveau_dir)
        time.sleep(DIR_AVANT_PAS_S)
        compter = self.bouclage is not None and axe == self.T
        if compter:
            self.bouclage.armer()
        t0 = time.perf_counter()
        galet = ""
        if axe == self.T and galets:
            if self.galets_actionnes():
                raise RuntimeError("galet déjà actionné : ramener le chariot au milieu")
            with Surveillance(self.m, self.galets, self.arret) as surv:
                emettre_tx_pulse(self.m, d["pul"], segments_tx(periodes), LARGEUR_IMPULSION_US, surv.stop)
            if surv.vus:
                galet = ", ".join(surv.vus)
            elif surv.erreur:
                galet = f"lecture I2C perdue ({surv.erreur})"
            interrompu = surv.stop.is_set()
        else:
            emettre_tx_pulse(self.m, d["pul"], segments_tx(periodes), LARGEUR_IMPULSION_US, self.arret)
            interrompu = self.arret.is_set()
        duree = time.perf_counter() - t0
        relus = None
        if compter:
            self.bouclage.desarmer()
            relus = len(self.bouclage.ticks)
        if self.arret.is_set():
            raise KeyboardInterrupt("arrêt demandé")
        return Mouvement(pas, relus, galet, duree, interrompu)

    def deplacer_mm(self, niveau_dir: int, mm: float, v_mm_s: float) -> Mouvement:
        ppm = self.pas_par_mm()
        return self.deplacer(self.T, niveau_dir, max(1, round(mm * ppm)), v_mm_s * ppm)

    def tourner_deg(self, niveau_dir: int, deg: float, v_deg_s: float) -> Mouvement:
        ppd = self.pas_par_tour(self.R) / 360.0
        return self.deplacer(self.R, niveau_dir, max(1, round(deg * ppd)), v_deg_s * ppd)
