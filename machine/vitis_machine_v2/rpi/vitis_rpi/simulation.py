# -*- coding: utf-8 -*-
"""
simulation.py : faux matériel, même interface que materiel.py (InterfaceMateriel).

Écrit par la tâche N2 (10/12/2026). Logique : rpi/LOGIQUE.md.

Ce que la simulation imite :
  - les trois MCP23017 (registres IODIR, GPPU, OLAT ; pull-up sur les entrées) ;
  - les drivers 1 et 2 : un front descendant de PUL avec ENA excité et la
    puissance présente fait un pas, dans le sens donné par DIR ;
  - un chariot de translation avec ses trois galets, et la rotation (angle cumulé) ;
  - les deux EV (relais), le contact de KM1, des pannes (bus I2C, fil coupé,
    capteur collé, MCP qui perd sa configuration, chariot poussé à la main).

Le « câblage réel » de la machine simulée (CablageSimule) est séparé de config.py :
par défaut il lui est identique, mais un test peut le rendre différent (drivers
inversés, sens inversé, capteur NF, relais échangés) pour vérifier que le
programme et les essais le détectent.

VALEURS FICTIVES : la géométrie du chariot simulé (course, position des galets,
hystérésis, dépassement avant casse) n'est pas celle de la machine. Elle sert
seulement aux tests. Les vraies valeurs se mesurent à l'essai 3.

Pas de butée mécanique (D 09/12) : si le chariot simulé sort de la course de plus
de `depassement_casse_mm`, `sortie_de_course` passe à True et le chariot reste
bloqué. Les tests vérifient que cela n'arrive jamais.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field

from vitis_rpi import config as cfg
from vitis_rpi.materiel import (PORT_A, PORT_B, PORTS, InterfaceMateriel, avec_bit, bit_de,
                                comparer_config, ena_tous_libres, olat_initial)


def _copie_entree(entree: dict) -> dict:
    return dict(entree)


@dataclass
class CablageSimule:
    """Câblage et géométrie de la machine simulée. Défaut : identique à config.py."""

    driver_translation: int = field(default_factory=lambda: cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION])
    driver_rotation: int = field(default_factory=lambda: cfg.DRIVER_DE_L_AXE[cfg.AXE_ROTATION])
    # Niveau de DIR qui fait avancer réellement chaque axe dans le sens positif.
    dir_positif: dict = field(default_factory=lambda: dict(cfg.DIR_SENS_POSITIF))
    # Micropas réellement réglés sur les drivers (DIP).
    pas_par_tour: dict = field(default_factory=lambda: dict(cfg.PAS_PAR_TOUR))
    # Entrées réelles des galets : {'mcp', 'port', 'bit', 'contact'}.
    capteurs: dict = field(default_factory=lambda: {k: _copie_entree(v)
                                                    for k, v in cfg.CAPTEURS_TRANSLATION.items()})
    ev_bit: dict = field(default_factory=lambda: dict(cfg.EV_BIT))
    km1_present: bool = field(default_factory=lambda: cfg.KM1_CONTACT_PRESENT)
    km1_entree: dict = field(default_factory=lambda: _copie_entree(cfg.KM1_ENTREE))
    km1_contact: str = field(default_factory=lambda: cfg.KM1_CONTACT)

    # Géométrie FICTIVE (mm), repère du protocole : 0 = galet d'origine.
    course_mm: float = 300.0                 # galet de coupe actionné à partir d'ici
    position_intermediaire_mm: float = 150.0
    largeur_intermediaire_mm: float = 2.0    # zone où le galet intermédiaire est actionné
    hysteresis_mm: float = 0.5               # relâchement des galets d'origine et de fin
    depassement_casse_mm: float = 3.0        # au-delà d'un fin de course : casse (pas de butée)
    position_initiale_mm: float = 50.0


class MaterielSimule(InterfaceMateriel):
    """Faux matériel. Sûr entre fils (un verrou pour tout l'état)."""

    nom = "simulation"

    def __init__(self, cablage: CablageSimule | None = None) -> None:
        self.cablage = cablage or CablageSimule()
        self._verrou = threading.RLock()
        self.ouvert = False
        # Registres des MCP : iodir / gppu / olat (A, B). Au démarrage d'un MCP :
        # tout en entrée, sans pull-up, latch à 0 (fiche Microchip, état de reset).
        self._iodir = {a: [0xFF, 0xFF] for a in self.adresses()}
        self._gppu = {a: [0x00, 0x00] for a in self.adresses()}
        self._olat = {a: [0x00, 0x00] for a in self.adresses()}
        self._pul = {n: 0 for n in cfg.DRIVERS_PCB}
        self._gpio_a_zero = {b: 0 for b in cfg.GPIO_SORTIES_A_ZERO}
        self._trains: dict[int, float] = {}     # driver → instant de fin du train en cours
        self.horloge = None                     # tests : fausse horloge (maintenant())
        # État physique.
        self.pas_translation = round(self.cablage.position_initiale_mm * self._pas_par_mm())
        self.pas_rotation = 0
        self.pas_emis = {n: 0 for n in cfg.DRIVERS_PCB}   # fronts descendants reçus
        self.puissance = True
        self.sortie_de_course = False
        self._galet = {cfg.CAPTEUR_ORIGINE: False, cfg.CAPTEUR_COUPE: False}
        self._mettre_a_jour_galets()
        # Pannes injectables.
        self.panne_i2c = False
        self.fils_coupes: set[str] = set()
        self.forces: dict[str, bool] = {}
        # Trace des écritures sur le bus (adresse, registre, valeur), pour les tests.
        # Trace bornée (une simulation longue ne doit pas remplir la mémoire).
        self.ecritures: deque[tuple[int, int, int]] = deque(maxlen=10_000)
        # Image des latchs voulue par le programme (dernière écriture réussie).
        self._image = {a: list(olat_initial(a)) for a in self.adresses()}
        self.nb_mises_en_securite = 0

    # ═══════════════════════════════════════════════════════════════════════
    #  Physique
    # ═══════════════════════════════════════════════════════════════════════

    def _pas_par_mm(self) -> float:
        return self.cablage.pas_par_tour[cfg.AXE_TRANSLATION] / cfg.PAS_VIS_MM

    def _niveau_sortie(self, adresse: int, port: int, bit: int) -> int:
        """Niveau réel d'une sortie : le latch si le port est en sortie, sinon 0
        (pull-down du PCB sur ENA : V3 l. 255-257 ; relais non alimenté)."""
        if bit_de(self._iodir[adresse][port], bit):
            return 0
        return bit_de(self._olat[adresse][port], bit)

    def _driver_excite(self, driver: int) -> bool:
        bit = cfg.DRIVERS_PCB[driver]["bit_ena"]
        return self._niveau_sortie(cfg.MCP_DRIVERS_ADDR, PORT_B, bit) == cfg.ENA_MOTEUR_EXCITE

    def _dir(self, driver: int) -> int:
        return self._niveau_sortie(cfg.MCP_DRIVERS_ADDR, PORT_A, cfg.DRIVERS_PCB[driver]["bit_dir"])

    def _un_pas(self, driver: int) -> None:
        """Un front descendant sur PUL du driver."""
        self.pas_emis[driver] += 1
        if not (self.puissance and self._driver_excite(driver)):
            return                                   # pas de couple : le moteur ne bouge pas
        c = self.cablage
        if driver == c.driver_translation:
            if self.sortie_de_course:
                return                               # chariot bloqué hors de la vis
            sens = +1 if self._dir(driver) == c.dir_positif[cfg.AXE_TRANSLATION] else -1
            self.pas_translation += sens
            self._mettre_a_jour_galets()
            x = self.position_mm()
            if x < -c.depassement_casse_mm or x > c.course_mm + c.depassement_casse_mm:
                self.sortie_de_course = True
        elif driver == c.driver_rotation:
            sens = +1 if self._dir(driver) == c.dir_positif[cfg.AXE_ROTATION] else -1
            self.pas_rotation += sens

    def _mettre_a_jour_galets(self) -> None:
        c, x = self.cablage, self.position_mm()
        if x <= 0:
            self._galet[cfg.CAPTEUR_ORIGINE] = True
        elif x > c.hysteresis_mm:
            self._galet[cfg.CAPTEUR_ORIGINE] = False
        if x >= c.course_mm:
            self._galet[cfg.CAPTEUR_COUPE] = True
        elif x < c.course_mm - c.hysteresis_mm:
            self._galet[cfg.CAPTEUR_COUPE] = False

    def capteur_actionne(self, nom: str) -> bool:
        """État PHYSIQUE d'un galet (avant câblage, polarité, pannes)."""
        with self._verrou:
            if nom in self.forces:
                return self.forces[nom]
            if nom == cfg.CAPTEUR_INTERMEDIAIRE:
                c = self.cablage
                return abs(self.position_mm() - c.position_intermediaire_mm) <= c.largeur_intermediaire_mm / 2
            return self._galet[nom]

    def _niveau_entree(self, adresse: int, port: int, bit: int) -> int:
        """Niveau lu sur une entrée du MCP : pull-up (1) sauf contact qui tire à 0."""
        c = self.cablage
        sources = [(nom, e, self.capteur_actionne(nom)) for nom, e in c.capteurs.items()]
        if c.km1_present:
            sources.append(("km1", dict(c.km1_entree, contact=c.km1_contact), self.puissance))
        for nom, e, actionne in sources:
            if (e["mcp"], PORTS[e["port"]], e["bit"]) != (adresse, port, bit):
                continue
            if nom in self.fils_coupes:
                return 1                              # fil coupé : la pull-up gagne
            ferme = actionne if e["contact"] == "NO" else not actionne
            return 0 if ferme else 1
        return 1 if bit_de(self._gppu[adresse][port], bit) else 0

    # ═══════════════════════════════════════════════════════════════════════
    #  Lecture de l'état simulé (tests, essais en simulation)
    # ═══════════════════════════════════════════════════════════════════════

    def position_mm(self) -> float:
        return self.pas_translation / self._pas_par_mm()

    def angle_deg(self) -> float:
        return self.pas_rotation * 360.0 / self.cablage.pas_par_tour[cfg.AXE_ROTATION]

    def ev_alimentee(self, nom: str) -> bool:
        """Bobine réellement alimentée (selon le câblage simulé)."""
        with self._verrou:
            return bool(self._niveau_sortie(cfg.MCP_RELAIS_ADDR, PORT_A, self.cablage.ev_bit[nom]))

    def relais_alimentes(self) -> list[int]:
        with self._verrou:
            return [b for b in range(8) if self._niveau_sortie(cfg.MCP_RELAIS_ADDR, PORT_A, b)]

    def driver_excite(self, driver: int) -> bool:
        with self._verrou:
            return self._driver_excite(driver)

    def niveau_pul(self, driver: int) -> int:
        return self._pul[driver]

    def niveau_gpio_a_zero(self, broche: int) -> int:
        return self._gpio_a_zero[broche]

    def tout_est_sur(self) -> bool:
        """Relais à 0, 8 ENA libres, PUL et GPIO à 0, aucun train."""
        with self._verrou:
            return (not self.relais_alimentes()
                    and self._olat[cfg.MCP_DRIVERS_ADDR][PORT_B] == ena_tous_libres()
                    and self._iodir[cfg.MCP_DRIVERS_ADDR][PORT_B] == 0x00
                    and not any(self._pul.values()) and not any(self._gpio_a_zero.values())
                    and not self._trains_en_cours())

    # ── Pannes et actions extérieures
    def mettre_puissance(self, presente: bool) -> None:
        """Simule l'AU (KM1 qui retombe) ou le réarmement."""
        with self._verrou:
            self.puissance = presente

    def pousser_chariot(self, distance_mm: float) -> None:
        """Le chariot déplacé à la main (moteur libre ou hors tension)."""
        with self._verrou:
            self.pas_translation += round(distance_mm * self._pas_par_mm())
            self._mettre_a_jour_galets()

    def forcer_capteur(self, nom: str, actionne: bool | None) -> None:
        """Capteur collé (True / False) ; None rend le capteur normal."""
        with self._verrou:
            if actionne is None:
                self.forces.pop(nom, None)
            else:
                self.forces[nom] = actionne

    def couper_fil(self, nom: str, coupe: bool = True) -> None:
        """Fil d'un capteur (ou "km1") coupé : l'entrée lit 1 (pull-up)."""
        with self._verrou:
            (self.fils_coupes.add if coupe else self.fils_coupes.discard)(nom)

    def perdre_config(self, adresse: int) -> None:
        """Le MCP revient à son état de reset (parasite, coupure brève)."""
        with self._verrou:
            self._iodir[adresse] = [0xFF, 0xFF]
            self._gppu[adresse] = [0x00, 0x00]
            self._olat[adresse] = [0x00, 0x00]

    # ═══════════════════════════════════════════════════════════════════════
    #  Interface commune
    # ═══════════════════════════════════════════════════════════════════════

    def _bus(self, adresse: int) -> None:
        if not self.ouvert:
            raise OSError(f"MCP 0x{adresse:02X} non ouvert")
        if self.panne_i2c:
            raise OSError(f"I2C 0x{adresse:02X} : panne simulée")

    def _ecrire(self, adresse: int, registre: int, valeur: int) -> None:
        self._bus(adresse)
        self.ecritures.append((adresse, registre, valeur & 0xFF))
        if registre in (0x14, 0x15):
            self._image[adresse][registre - 0x14] = valeur & 0xFF

    def _configurer(self, adresse: int, olat: tuple[int, int]) -> None:
        iodir, gppu = cfg.MCP_IODIR[adresse], cfg.MCP_GPPU[adresse]
        for port in (PORT_A, PORT_B):
            self._ecrire(adresse, 0x14 + port, olat[port])
            self._olat[adresse][port] = olat[port]
            self._ecrire(adresse, 0x0C + port, gppu[port])
            self._gppu[adresse][port] = gppu[port]
            self._ecrire(adresse, 0x00 + port, iodir[port])
            self._iodir[adresse][port] = iodir[port]

    def ouvrir(self) -> None:
        with self._verrou:
            self.ouvert = True
            for adresse in self.adresses():
                self._configurer(adresse, olat_initial(adresse))
            for n in self._pul:
                self._pul[n] = 0
            for b in self._gpio_a_zero:
                self._gpio_a_zero[b] = 0

    def mettre_en_securite(self) -> bool:
        with self._verrou:
            self.nb_mises_en_securite += 1
            self._trains.clear()
            for n in self._pul:
                self._pul[n] = 0
            for b in self._gpio_a_zero:
                self._gpio_a_zero[b] = 0
            if not self.ouvert:
                return True
            ok = True
            for adresse, port, valeur in ((cfg.MCP_DRIVERS_ADDR, PORT_B, ena_tous_libres()),
                                          (cfg.MCP_RELAIS_ADDR, PORT_A, 0x00)):
                try:
                    self._ecrire(adresse, 0x14 + port, valeur)
                    self._olat[adresse][port] = valeur
                except OSError:
                    ok = False
            return ok

    def fermer(self) -> bool:
        with self._verrou:
            ok = self.mettre_en_securite()
            self.ouvert = False
            return ok

    def lire_ports(self, adresse: int) -> tuple[int, int]:
        with self._verrou:
            self._bus(adresse)
            octets = []
            for port in (PORT_A, PORT_B):
                valeur = 0
                for bit in range(8):
                    if bit_de(self._iodir[adresse][port], bit):
                        niveau = self._niveau_entree(adresse, port, bit)
                    else:
                        niveau = bit_de(self._olat[adresse][port], bit)
                    valeur |= niveau << bit
                octets.append(valeur)
            return octets[0], octets[1]

    def _ecrire_port(self, adresse: int, port: int, valeur: int) -> None:
        self._ecrire(adresse, 0x14 + port, valeur)
        self._olat[adresse][port] = valeur & 0xFF

    def ecrire_relais(self, bit: int, niveau: int) -> None:
        self.verifier_relais(bit)
        self.verifier_niveau(niveau)
        with self._verrou:
            a = cfg.MCP_RELAIS_ADDR
            self._ecrire_port(a, PORT_A, avec_bit(self._olat[a][PORT_A], bit, niveau))

    def relais(self, bit: int) -> int:
        self.verifier_relais(bit)
        with self._verrou:
            return bit_de(self._olat[cfg.MCP_RELAIS_ADDR][PORT_A], bit)

    def _ecrire_si_change(self, port: int, bit: int, niveau: int) -> None:
        with self._verrou:
            a = cfg.MCP_DRIVERS_ADDR
            valeur = avec_bit(self._olat[a][port], bit, niveau)
            if valeur != self._olat[a][port]:
                self._ecrire_port(a, port, valeur)

    def ecrire_dir(self, driver: int, niveau: int) -> None:
        self.verifier_niveau(niveau)
        self._ecrire_si_change(PORT_A, self.driver(driver)["bit_dir"], niveau)

    def ecrire_ena(self, driver: int, excite: bool) -> None:
        niveau = cfg.ENA_MOTEUR_EXCITE if excite else cfg.ENA_MOTEUR_LIBRE
        self._ecrire_si_change(PORT_B, self.driver(driver)["bit_ena"], niveau)

    def est_excite(self, driver: int) -> bool:
        bit = self.driver(driver)["bit_ena"]
        with self._verrou:
            return bit_de(self._olat[cfg.MCP_DRIVERS_ADDR][PORT_B], bit) == cfg.ENA_MOTEUR_EXCITE

    def liberer_tous(self) -> None:
        with self._verrou:
            self._ecrire_port(cfg.MCP_DRIVERS_ADDR, PORT_B, ena_tous_libres())

    def ecrire_pul(self, driver: int, niveau: int) -> None:
        self.driver(driver)
        with self._verrou:
            avant = self._pul[driver]
            self._pul[driver] = niveau
            if avant == 1 and niveau == 0:
                self._un_pas(driver)

    def _maintenant(self) -> float:
        return self.horloge.maintenant() if self.horloge is not None else time.perf_counter()

    def _trains_en_cours(self) -> list[int]:
        """Drivers dont le train n'est pas fini (les trains finis sont oubliés)."""
        t = self._maintenant()
        for driver in [d for d, fin in self._trains.items() if fin <= t]:
            del self._trains[driver]
        return list(self._trains)

    def emettre_train(self, driver: int, haut_us: int, bas_us: int, nombre: int) -> None:
        """Simulation : les `nombre` pas sont faits tout de suite ; le train reste
        « en cours » pendant sa durée (nombre × période), comme lgpio.tx_pulse. Un train
        émis pendant qu'un autre joue est mis en file derrière lui (comme lgpio)."""
        self.driver(driver)
        if nombre <= 0 or haut_us <= 0 or bas_us <= 0:
            raise ValueError("train : durées et nombre strictement positifs")
        with self._verrou:
            for _ in range(int(nombre)):
                self._un_pas(driver)
            depart = max(self._maintenant(), self._trains.get(driver, 0.0))
            self._trains[driver] = depart + int(nombre) * (haut_us + bas_us) * 1e-6

    def train_en_cours(self, driver: int) -> bool:
        self.driver(driver)
        with self._verrou:
            return driver in self._trains_en_cours()

    def arreter_train(self, driver: int) -> None:
        self.driver(driver)
        with self._verrou:
            self._trains.pop(driver, None)
            self._pul[driver] = 0

    def ecarts_config(self, adresse: int) -> list[str]:
        with self._verrou:
            self._bus(adresse)
            # Attendu : l'image que le programme a écrite (perdre_config() ne l'efface pas).
            attendu_olat = self._image_olat(adresse)
            return comparer_config(adresse, self._iodir[adresse], self._gppu[adresse],
                                   self._olat[adresse], cfg.MCP_IODIR[adresse],
                                   cfg.MCP_GPPU[adresse], attendu_olat)

    def _image_olat(self, adresse: int) -> list[int]:
        return list(self._image[adresse])

    def reconfigurer(self, adresse: int) -> None:
        with self._verrou:
            self._bus(adresse)
            self._configurer(adresse, tuple(self._image_olat(adresse)))


# ═══════════════════════════════════════════════════════════════════════════
#  RÉGLAGES FICTIFS DE LA SIMULATION  (main.py --simulation, essais 3 et 4 sur PC)
# ═══════════════════════════════════════════════════════════════════════════
# Repris de client_pc/simulateur_rpi.py (N8, 11/12) le 14/12. FICTIF : machine simulée
# de 300 mm, 100 pas/mm, vitesses rapides, pour que la simulation soit utilisable.
# Ce ne sont PAS les valeurs de la machine (essais 1 et 3).
REGLAGES_SIMULATEUR = {
    "PAS_PAR_TOUR": {cfg.AXE_TRANSLATION: 800, cfg.AXE_ROTATION: 3600},   # 100 pas/mm (8 mm/tr), 10 pas/°
    "FREQUENCE_PAS_MAX_SPS": 4000,
    "COURSE_NOMINALE_MM": 300.0,
    "POSITION_INTERMEDIAIRE_MM": 150.0,
    "COURSE_MAX_RECHERCHE_MM": 400.0,
    "VITESSE_TRANSLATION_DEFAUT_MM_S": 30.0,
    "VITESSE_TRANSLATION_DEMARRAGE_MM_S": 2.0,
    "DUREE_RAMPE_TRANSLATION_S": 0.1,
    "VITESSE_ORIGINE_RAPIDE_MM_S": 30.0,
    "VITESSE_ORIGINE_LENTE_MM_S": 10.0,
    "VITESSE_ORIGINE_RECHERCHE_MM_S": 10.0,
    "VITESSE_ORIGINE_DEGAGEMENT_MM_S": 10.0,
    "VITESSE_ROTATION_DEFAUT_DEG_S": 180.0,
    "VITESSE_ROTATION_DEMARRAGE_DEG_S": 10.0,
    "DUREE_RAMPE_ROTATION_S": 0.2,
}


def appliquer_reglages_simulateur() -> None:
    """Remplace en mémoire les valeurs de config.py par les réglages FICTIFS."""
    for nom, valeur in REGLAGES_SIMULATEUR.items():
        setattr(cfg, nom, valeur)
    cfg.verifier_config()
