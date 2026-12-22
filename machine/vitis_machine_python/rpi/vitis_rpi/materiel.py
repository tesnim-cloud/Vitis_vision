# -*- coding: utf-8 -*-
"""
materiel.py : accès réel au matériel. Bus I2C (smbus2), trois MCP23017, GPIO (lgpio).

Écrit par la tâche N2 (10/12/2026). Logique : rpi/LOGIQUE.md (§ 2, § 7, § 8).
Inspiré (sans copie) de Vitis-Optima/indus_V3/libs/materiel.py et moteur.py.

Couche la plus basse : aucune logique de machine ici. Ce module ne connaît que
des numéros de driver (1, 2), des bits de relais et des octets d'entrée. Les axes,
les capteurs et les EV (noms, polarité, sécurité) sont dans axes.py et actionneurs.py.

Même interface que simulation.py (classe InterfaceMateriel ci-dessous) : tout le
reste du programme reçoit l'une ou l'autre et ne sait pas laquelle.

lgpio et smbus2 sont importés seulement dans Materiel.ouvrir() (mode réel) : ce
module se charge sur un PC sans ces bibliothèques.

Fils : le bus I2C est partagé par le fil des entrées (lecture à 1 kHz) et par
l'exécuteur (DIR, ENA, relais). Chaque transaction passe sous un verrou. Le fil
d'impulsions ne fait jamais d'I2C : il n'écrit que PUL (GPIO, sans verrou).
"""

from __future__ import annotations

import os
import subprocess
import threading
import time

from vitis_rpi import config as cfg

# Registres du MCP23017, mode BANK = 0 : A et B consécutifs (fiche Microchip).
# Une lecture de 2 octets à partir de GPIOA donne A puis B, du même instant.
_IODIRA = 0x00
_IOCON = 0x0A
_GPPUA = 0x0C
_GPIOA = 0x12
_OLATA = 0x14

PORT_A = 0
PORT_B = 1
PORTS = {"A": PORT_A, "B": PORT_B}

# Drivers du PCB : 8 sorties DIR (0x25 port A) et 8 ENA (0x25 port B). Seuls 1 et 2
# sont câblés (D 10/12) ; les 6 autres restent libres en permanence.
NB_DRIVERS_PCB = 8


def ena_tous_libres() -> int:
    """Octet du port B du 0x25 avec les 8 drivers libres (V3 l. 250-257)."""
    return 0xFF if cfg.ENA_MOTEUR_LIBRE else 0x00


def avec_bit(octet: int, bit: int, niveau: int) -> int:
    """Octet avec le bit `bit` mis à `niveau` (0 ou 1)."""
    return ((octet | (1 << bit)) if niveau else (octet & ~(1 << bit))) & 0xFF


def bit_de(octet: int, bit: int) -> int:
    """Niveau (0 ou 1) du bit `bit` de l'octet."""
    return (octet >> bit) & 1


def olat_initial(adresse: int) -> tuple[int, int]:
    """Valeurs sûres des latchs (port A, port B) avant le passage en sortie.

    0x24 : relais à 0 (EV au repos, état sûr, V3 l. 147-149).
    0x25 : DIR à 0, ENA des 8 drivers à « libre » (V3 l. 255-257 : tant que le
    port B n'est pas en sortie, la pull-down du PCB EXCITE les huit drivers).
    0x26 : entrées seulement.
    """
    if adresse == cfg.MCP_DRIVERS_ADDR:
        return (0x00, ena_tous_libres())
    return (0x00, 0x00)


# ═══════════════════════════════════════════════════════════════════════════
#  INTERFACE COMMUNE (réel et simulation)
# ═══════════════════════════════════════════════════════════════════════════

class InterfaceMateriel:
    """Ce que le reste du programme peut demander au matériel.

    Erreurs : un échec du bus I2C lève OSError (après I2C_RETRIES nouvelles
    tentatives) ; un argument hors brochage lève ValueError.
    """

    nom = "abstrait"          # "reel" ou "simulation" (journal, état)

    # ── Cycle de vie
    def ouvrir(self) -> None:
        """Ouvre et configure tout, chaque sortie dans son état sûr. Ordre :
        0x24 (relais à 0), 0x25 (ENA libres), 0x26 (entrées), puis GPIO à 0."""
        raise NotImplementedError

    def mettre_en_securite(self) -> bool:
        """Chemin d'arrêt unique : trains arrêtés, PUL à 0, ENA des 8 drivers libres,
        relais à 0, GPIO à zéro. Chaque étape est tentée même si la précédente
        échoue. Renvoie False si l'une a échoué. Ne lève jamais."""
        raise NotImplementedError

    def fermer(self) -> bool:
        """Mise en sécurité puis libération du bus et des GPIO. Renvoie le résultat
        de la mise en sécurité. Peut être appelée plusieurs fois."""
        raise NotImplementedError

    # ── Entrées
    def lire_ports(self, adresse: int) -> tuple[int, int]:
        """(GPIOA, GPIOB) du MCP en UNE transaction : les deux octets datent du même instant."""
        raise NotImplementedError

    # ── Sorties sur MCP
    def ecrire_relais(self, bit: int, niveau: int) -> None:
        """Un relais du 0x24 port A (bits RELAIS_CABLES). 1 = bobine alimentée."""
        raise NotImplementedError

    def relais(self, bit: int) -> int:
        """Dernier niveau écrit avec succès sur ce relais (image du latch)."""
        raise NotImplementedError

    def ecrire_dir(self, driver: int, niveau: int) -> None:
        """DIR du driver (0x25 port A). Écrit seulement si le niveau change."""
        raise NotImplementedError

    def ecrire_ena(self, driver: int, excite: bool) -> None:
        """ENA du driver (0x25 port B). Écrit seulement si l'état change."""
        raise NotImplementedError

    def est_excite(self, driver: int) -> bool:
        """Vrai si le dernier ENA écrit avec succès excite le driver."""
        raise NotImplementedError

    def liberer_tous(self) -> None:
        """ENA des 8 drivers à « libre »."""
        raise NotImplementedError

    # ── Impulsions (PUL, GPIO direct, sans I2C)
    def ecrire_pul(self, driver: int, niveau: int) -> None:
        """Niveau de PUL. Le front descendant fait un pas (notice DM860T). Appelée
        par le fil d'impulsions : pas de verrou, pas d'I2C."""
        raise NotImplementedError

    def emettre_train(self, driver: int, haut_us: int, bas_us: int, nombre: int) -> None:
        """Train de `nombre` impulsions cadencé par lgpio (tx_pulse). Seconde
        méthode d'émission, à choisir après l'essai 1 (impulsions.py)."""
        raise NotImplementedError

    def train_en_cours(self, driver: int) -> bool:
        raise NotImplementedError

    def arreter_train(self, driver: int) -> None:
        raise NotImplementedError

    # ── Surveillance des MCP (V3 l. 98-102 : un MCP peut perdre sa configuration)
    def ecarts_config(self, adresse: int) -> list[str]:
        """Relit IODIR, GPPU et les latchs de sortie ; renvoie les écarts (vide = bon)."""
        raise NotImplementedError

    def reconfigurer(self, adresse: int) -> None:
        """Réécrit la configuration du MCP avec l'image courante des sorties."""
        raise NotImplementedError

    # ── Aides communes
    def driver(self, numero: int) -> dict:
        """Brochage d'un driver câblé (DRIVERS_PCB), sinon ValueError."""
        if numero not in cfg.DRIVERS_PCB:
            raise ValueError(f"driver {numero!r} non câblé (attendu {sorted(cfg.DRIVERS_PCB)})")
        return cfg.DRIVERS_PCB[numero]

    @staticmethod
    def verifier_relais(bit: int) -> None:
        if bit not in cfg.RELAIS_CABLES:
            raise ValueError(f"relais A{bit!r} non câblé (A{cfg.RELAIS_CABLES[0]}..A{cfg.RELAIS_CABLES[-1]})")

    @staticmethod
    def verifier_niveau(niveau: int) -> None:
        if niveau not in (0, 1):
            raise ValueError(f"niveau {niveau!r} : 0 ou 1")

    def lire_entree(self, entree: dict) -> int:
        """Niveau brut d'une entrée décrite comme dans config.py ({'mcp', 'port', 'bit'})."""
        ports = self.lire_ports(entree["mcp"])
        return bit_de(ports[PORTS[entree["port"]]], entree["bit"])

    def adresses(self) -> tuple[int, int, int]:
        """Les trois MCP, dans l'ordre d'ouverture."""
        return (cfg.MCP_RELAIS_ADDR, cfg.MCP_DRIVERS_ADDR, cfg.MCP_ENTREES_ADDR)


# ═══════════════════════════════════════════════════════════════════════════
#  BUS I2C ET MCP23017 (réel)
# ═══════════════════════════════════════════════════════════════════════════

class BusI2C:
    """SMBus partagé entre fils : une transaction à la fois, nouvelles tentatives
    bornées sur OSError (V3 l. 95-96), puis OSError qui cite l'adresse."""

    def __init__(self, smbus) -> None:
        self._smbus = smbus
        self.verrou = threading.RLock()

    def _essayer(self, operation, adresse: int, registre: int):
        with self.verrou:
            for tentative in range(cfg.I2C_RETRIES + 1):
                try:
                    return operation()
                except OSError as erreur:
                    if tentative == cfg.I2C_RETRIES:
                        raise OSError(f"I2C 0x{adresse:02X} registre 0x{registre:02X} : {erreur}") from erreur
                    time.sleep(cfg.I2C_RETRY_DELAY_S)

    def ecrire(self, adresse: int, registre: int, valeur: int) -> None:
        self._essayer(lambda: self._smbus.write_byte_data(adresse, registre, valeur & 0xFF),
                      adresse, registre)

    def lire_bloc(self, adresse: int, registre: int, nombre: int) -> list[int]:
        return list(self._essayer(lambda: self._smbus.read_i2c_block_data(adresse, registre, nombre),
                                  adresse, registre))

    def fermer(self) -> None:
        with self.verrou:
            self._smbus.close()


class Mcp23017:
    """Un MCP23017 et l'image de ses deux latchs de sortie.

    Une sortie s'écrit par octet complet, calculé depuis l'image : jamais de
    lecture-modification-écriture sur le bus. L'image n'est mise à jour qu'après
    une écriture réussie.
    """

    def __init__(self, bus: BusI2C, adresse: int) -> None:
        self.bus = bus
        self.adresse = adresse
        self.iodir = cfg.MCP_IODIR[adresse]
        self.gppu = cfg.MCP_GPPU[adresse]
        self._olat = list(olat_initial(adresse))

    def configurer(self) -> None:
        """Latch AVANT direction : aucune sortie ne prend un état transitoire."""
        with self.bus.verrou:
            self.bus.ecrire(self.adresse, _IOCON, 0x00)   # BANK = 0, lecture séquentielle
            for port in (PORT_A, PORT_B):
                self.bus.ecrire(self.adresse, _OLATA + port, self._olat[port])
                self.bus.ecrire(self.adresse, _GPPUA + port, self.gppu[port])
                self.bus.ecrire(self.adresse, _IODIRA + port, self.iodir[port])

    def image(self, port: int) -> int:
        return self._olat[port]

    def ecrire_port(self, port: int, valeur: int) -> None:
        valeur &= 0xFF
        self.bus.ecrire(self.adresse, _OLATA + port, valeur)
        self._olat[port] = valeur

    def lire_ports(self) -> tuple[int, int]:
        a, b = self.bus.lire_bloc(self.adresse, _GPIOA, 2)
        return a, b

    def ecarts_config(self) -> list[str]:
        with self.bus.verrou:
            iodir = self.bus.lire_bloc(self.adresse, _IODIRA, 2)
            gppu = self.bus.lire_bloc(self.adresse, _GPPUA, 2)
            olat = self.bus.lire_bloc(self.adresse, _OLATA, 2)
        return comparer_config(self.adresse, iodir, gppu, olat, self.iodir, self.gppu, self._olat)


def comparer_config(adresse, iodir, gppu, olat, iodir_attendu, gppu_attendu, olat_attendu) -> list[str]:
    """Écarts entre registres relus et attendus (sorties seulement pour OLAT)."""
    ecarts = []
    for port, nom in ((PORT_A, "A"), (PORT_B, "B")):
        if iodir[port] != iodir_attendu[port]:
            ecarts.append(f"0x{adresse:02X} IODIR{nom}=0x{iodir[port]:02X} au lieu de 0x{iodir_attendu[port]:02X}")
        if gppu[port] != gppu_attendu[port]:
            ecarts.append(f"0x{adresse:02X} GPPU{nom}=0x{gppu[port]:02X} au lieu de 0x{gppu_attendu[port]:02X}")
        sorties = ~iodir_attendu[port] & 0xFF
        if (olat[port] & sorties) != (olat_attendu[port] & sorties):
            ecarts.append(f"0x{adresse:02X} OLAT{nom}=0x{olat[port]:02X} au lieu de 0x{olat_attendu[port]:02X}")
    return ecarts


# ═══════════════════════════════════════════════════════════════════════════
#  MATÉRIEL RÉEL
# ═══════════════════════════════════════════════════════════════════════════

class Materiel(InterfaceMateriel):
    """Le PCB de la V3 sur la RPi 5. Utilisé à l'identique par main.py et les essais."""

    nom = "reel"

    def __init__(self, smbus_cls=None, lgpio_mod=None) -> None:
        # smbus_cls / lgpio_mod : seulement pour les tests unitaires (faux modules).
        self._smbus_cls = smbus_cls
        self._lg = lgpio_mod
        self.bus: BusI2C | None = None
        self.mcp: dict[int, Mcp23017] = {}
        self.puce: int | None = None
        self._broches: list[int] = []

    # ── Cycle de vie
    def ouvrir(self) -> None:
        if self._smbus_cls is None:
            from smbus2 import SMBus                  # noqa: PLC0415 (RPi seulement)
            self._smbus_cls = SMBus
        if self._lg is None:
            import lgpio                              # noqa: PLC0415 (RPi seulement)
            self._lg = lgpio
        self.bus = BusI2C(self._smbus_cls(cfg.I2C_BUS_ID))
        # 0x24 d'abord (relais), puis 0x25 : jusqu'ici la pull-down excite les 8 drivers.
        for adresse in self.adresses():
            mcp = Mcp23017(self.bus, adresse)
            mcp.configurer()
            self.mcp[adresse] = mcp
        self.puce = self._ouvrir_puce()
        broches = [d["pul_gpio"] for d in cfg.DRIVERS_PCB.values()] + list(cfg.GPIO_SORTIES_A_ZERO)
        for broche in broches:
            try:
                self._lg.gpio_claim_output(self.puce, broche, 0)
            except Exception as e:                    # noqa: BLE001 (lgpio.error : « GPIO busy »)
                # 15/12 (essai 4) : sortie tenue par un autre programme encore ouvert.
                raise OSError(
                    f"GPIO {broche} déjà pris ({e}) : un autre programme tient les sorties "
                    "(essai encore ouvert dans une autre fenêtre, autre lancer.py, vitis-rpi). "
                    "Voir : ps aux | grep python ; le fermer, puis relancer.") from e
            self._broches.append(broche)

    def _ouvrir_puce(self) -> int:
        """Seule la puce dont le libellé contient GPIO_CHIP_LIBELLE (« rp1 ») est retenue :
        selon le noyau, gpiochip0 est le RP1 ou un autre contrôleur (V3 l. 129-130)."""
        for numero in cfg.GPIO_CHIP_CANDIDATS:
            try:
                puce = self._lg.gpiochip_open(numero)
            except Exception:                         # noqa: BLE001 (puce absente)
                continue
            try:
                infos = self._lg.gpio_get_chip_info(puce)
            except Exception:                         # noqa: BLE001
                infos = ()
            if any(cfg.GPIO_CHIP_LIBELLE in str(champ).lower() for champ in infos):
                return puce
            self._lg.gpiochip_close(puce)
        raise RuntimeError(f"aucune puce GPIO « {cfg.GPIO_CHIP_LIBELLE} » parmi gpiochip"
                           f"{cfg.GPIO_CHIP_CANDIDATS} (ls /dev/gpiochip*)")

    def mettre_en_securite(self) -> bool:
        ok = True
        if self.puce is not None:
            for broche in self._broches:
                try:
                    self._lg.tx_pulse(self.puce, broche, 0, 0)     # arrête un train en cours
                except Exception:                                  # noqa: BLE001
                    pass
                try:
                    self._lg.gpio_write(self.puce, broche, 0)
                except Exception:                                  # noqa: BLE001
                    ok = False
        drivers = self.mcp.get(cfg.MCP_DRIVERS_ADDR)
        if drivers is not None:
            try:
                drivers.ecrire_port(PORT_B, ena_tous_libres())
            except OSError:
                ok = False
        relais = self.mcp.get(cfg.MCP_RELAIS_ADDR)
        if relais is not None:
            try:
                relais.ecrire_port(PORT_A, 0x00)
            except OSError:
                ok = False
        return ok

    def fermer(self) -> bool:
        ok = self.mettre_en_securite()
        if self.puce is not None:
            for broche in self._broches:
                try:
                    self._lg.gpio_free(self.puce, broche)
                except Exception:                                  # noqa: BLE001
                    pass
            try:
                self._lg.gpiochip_close(self.puce)
            except Exception:                                      # noqa: BLE001
                pass
            self.puce = None
            self._broches = []
        if self.bus is not None:
            try:
                self.bus.fermer()
            except OSError:
                pass
            self.bus = None
        self.mcp = {}
        return ok

    def _mcp(self, adresse: int) -> Mcp23017:
        try:
            return self.mcp[adresse]
        except KeyError:
            raise OSError(f"MCP 0x{adresse:02X} non ouvert") from None

    # ── Entrées
    def lire_ports(self, adresse: int) -> tuple[int, int]:
        return self._mcp(adresse).lire_ports()

    # ── Sorties sur MCP
    def ecrire_relais(self, bit: int, niveau: int) -> None:
        self.verifier_relais(bit)
        self.verifier_niveau(niveau)
        mcp = self._mcp(cfg.MCP_RELAIS_ADDR)
        with mcp.bus.verrou:
            mcp.ecrire_port(PORT_A, avec_bit(mcp.image(PORT_A), bit, niveau))

    def relais(self, bit: int) -> int:
        self.verifier_relais(bit)
        return bit_de(self._mcp(cfg.MCP_RELAIS_ADDR).image(PORT_A), bit)

    def _ecrire_si_change(self, port: int, bit: int, niveau: int) -> None:
        mcp = self._mcp(cfg.MCP_DRIVERS_ADDR)
        with mcp.bus.verrou:
            valeur = avec_bit(mcp.image(port), bit, niveau)
            if valeur != mcp.image(port):
                mcp.ecrire_port(port, valeur)

    def ecrire_dir(self, driver: int, niveau: int) -> None:
        self.verifier_niveau(niveau)
        self._ecrire_si_change(PORT_A, self.driver(driver)["bit_dir"], niveau)

    def ecrire_ena(self, driver: int, excite: bool) -> None:
        niveau = cfg.ENA_MOTEUR_EXCITE if excite else cfg.ENA_MOTEUR_LIBRE
        self._ecrire_si_change(PORT_B, self.driver(driver)["bit_ena"], niveau)

    def est_excite(self, driver: int) -> bool:
        octet = self._mcp(cfg.MCP_DRIVERS_ADDR).image(PORT_B)
        return bit_de(octet, self.driver(driver)["bit_ena"]) == cfg.ENA_MOTEUR_EXCITE

    def liberer_tous(self) -> None:
        mcp = self._mcp(cfg.MCP_DRIVERS_ADDR)
        with mcp.bus.verrou:
            mcp.ecrire_port(PORT_B, ena_tous_libres())

    # ── Impulsions
    def ecrire_pul(self, driver: int, niveau: int) -> None:
        self._lg.gpio_write(self.puce, self.driver(driver)["pul_gpio"], niveau)

    def emettre_train(self, driver: int, haut_us: int, bas_us: int, nombre: int) -> None:
        if nombre <= 0 or haut_us <= 0 or bas_us <= 0:
            raise ValueError("train : durées et nombre strictement positifs")
        self._lg.tx_pulse(self.puce, self.driver(driver)["pul_gpio"], int(haut_us), int(bas_us), 0, int(nombre))

    def train_en_cours(self, driver: int) -> bool:
        return bool(self._lg.tx_busy(self.puce, self.driver(driver)["pul_gpio"], self._lg.TX_PWM))

    def arreter_train(self, driver: int) -> None:
        broche = self.driver(driver)["pul_gpio"]
        self._lg.tx_pulse(self.puce, broche, 0, 0)
        self._lg.gpio_write(self.puce, broche, 0)

    # ── Surveillance des MCP
    def ecarts_config(self, adresse: int) -> list[str]:
        return self._mcp(adresse).ecarts_config()

    def reconfigurer(self, adresse: int) -> None:
        self._mcp(adresse).configurer()


# ═══════════════════════════════════════════════════════════════════════════
#  VÉRIFICATIONS DU SYSTÈME (main.py, essai_00)
# ═══════════════════════════════════════════════════════════════════════════

def frequence_bus_i2c() -> int | None:
    """Vitesse du bus I2C en service (Hz), lue dans le device tree, ou None.
    Réglée par dtparam=i2c_arm_baudrate dans /boot/firmware/config.txt."""
    for chemin in (f"/sys/bus/i2c/devices/i2c-{cfg.I2C_BUS_ID}/of_node/clock-frequency",
                   f"/sys/class/i2c-adapter/i2c-{cfg.I2C_BUS_ID}/of_node/clock-frequency"):
        try:
            with open(chemin, "rb") as fichier:
                return int.from_bytes(fichier.read(4), "big")
        except OSError:
            continue
    return None


def verifier_frequence_bus_i2c() -> str | None:
    """Message si le bus n'est pas à I2C_FREQUENCE_ATTENDUE_HZ, sinon None."""
    frequence = frequence_bus_i2c()
    if frequence == cfg.I2C_FREQUENCE_ATTENDUE_HZ:
        return None
    lu = "inconnue" if frequence is None else f"{frequence / 1000:.0f} kHz"
    return (f"bus I2C à {lu}, attendu {cfg.I2C_FREQUENCE_ATTENDUE_HZ / 1000:.0f} kHz : ajouter "
            f"« dtparam=i2c_arm_baudrate={cfg.I2C_FREQUENCE_ATTENDUE_HZ} » dans "
            "/boot/firmware/config.txt puis redémarrer")


def service_actif(nom: str) -> bool | None:
    """True / False selon systemctl, None si systemd est absent (PC de développement)."""
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", nom], timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None


def autre_programme_actif() -> str | None:
    """Message si un autre programme tient déjà le PCB, sinon None (LOGIQUE.md § 7).

    Deux programmes sur le même bus se disputeraient relais et moteurs (D 10/12).
    Le service de la V3 est toujours refusé ; vitis-rpi.service seulement si on
    n'est pas ce service (INVOCATION_ID est posé par systemd).
    """
    if service_actif(cfg.NOM_SERVICE_V3):
        return (f"le service de la V3 {cfg.NOM_SERVICE_V3} tourne. L'arrêter et le désactiver : "
                f"sudo systemctl disable --now {cfg.NOM_SERVICE_V3}")
    if not os.environ.get("INVOCATION_ID") and service_actif(cfg.NOM_SERVICE):
        return (f"le service {cfg.NOM_SERVICE} pilote déjà la machine. L'arrêter d'abord : "
                f"sudo systemctl stop {cfg.NOM_SERVICE}")
    return None


def creer_materiel(simulation: bool, **options) -> InterfaceMateriel:
    """Matériel réel, ou faux matériel (options passées à MaterielSimule)."""
    if simulation:
        from vitis_rpi.simulation import MaterielSimule   # noqa: PLC0415
        return MaterielSimule(**options)
    return Materiel()
