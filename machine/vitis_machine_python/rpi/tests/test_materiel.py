# -*- coding: utf-8 -*-
"""Tests de la classe réelle Materiel (materiel.py) avec de faux modules smbus2 et
lgpio : ordre d'ouverture, octets écrits, nouvelles tentatives I2C, mise en
sécurité qui continue malgré les erreurs. Tâche N2 (10/12/2026)."""

import sys
import unittest
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import config as cfg
from vitis_rpi import materiel as mat
from vitis_rpi.materiel import Materiel, ena_tous_libres

D_T = cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]
D_R = cfg.DRIVER_DE_L_AXE[cfg.AXE_ROTATION]


class FauxSMBus:
    """Registres de MCP en mémoire. `pannes` : nombre d'échecs à produire."""

    def __init__(self, numero):
        self.numero = numero
        self.regs = {}
        self.ecritures = []
        self.pannes = 0
        self.ferme = False

    def _peut_etre_panne(self):
        if self.pannes > 0:
            self.pannes -= 1
            raise OSError(121, "Remote I/O error")

    def write_byte_data(self, adresse, registre, valeur):
        self._peut_etre_panne()
        self.ecritures.append((adresse, registre, valeur))
        self.regs[(adresse, registre)] = valeur

    def read_i2c_block_data(self, adresse, registre, nombre):
        self._peut_etre_panne()
        return [self.regs.get((adresse, registre + i), 0xFF) for i in range(nombre)]

    def close(self):
        self.ferme = True


class FauxLgpio:
    TX_PWM = 0

    def __init__(self, libelle="pinctrl-rp1"):
        self.libelle = libelle
        self.niveaux = {}
        self.reservees = set()
        self.trains = []
        self.panne_ecriture = False
        self.ouvertes = []

    def gpiochip_open(self, numero):
        if numero not in (0, 4):
            raise OSError("absente")
        self.ouvertes.append(numero)
        return numero

    def gpiochip_close(self, puce):
        self.ouvertes.remove(puce)

    def gpio_get_chip_info(self, puce):
        return (0, 54, f"gpiochip{puce}", self.libelle if puce == 4 else "autre")

    def gpio_claim_output(self, _puce, broche, niveau=0):
        self.reservees.add(broche)
        self.niveaux[broche] = niveau

    def gpio_free(self, _puce, broche):
        self.reservees.discard(broche)

    def gpio_write(self, _puce, broche, niveau):
        if self.panne_ecriture:
            raise RuntimeError("GPIO")
        self.niveaux[broche] = niveau

    def tx_pulse(self, _puce, broche, haut, bas, _decalage=0, cycles=0):
        self.trains.append((broche, haut, bas, cycles))
        return 1

    def tx_busy(self, _puce, broche, _type):
        return 0


class Base(unittest.TestCase):
    def setUp(self):
        self.lg = FauxLgpio()
        self.bus = None

        def fabrique(numero):
            self.bus = FauxSMBus(numero)
            return self.bus

        self.m = Materiel(smbus_cls=fabrique, lgpio_mod=self.lg)
        with mock.patch.object(cfg, "I2C_RETRY_DELAY_S", 0):
            self.m.ouvrir()

    def tearDown(self):
        self.m.fermer()

    def latch(self, adresse, port):
        return self.bus.regs[(adresse, 0x14 + port)]


class Ouverture(Base):
    def test_pas_de_lgpio_a_l_import(self):
        self.assertNotIn("lgpio", sys.modules)
        self.assertNotIn("smbus2", sys.modules)

    def test_bus_et_puce(self):
        self.assertEqual(self.bus.numero, cfg.I2C_BUS_ID)
        self.assertEqual(self.m.puce, 4)                    # la puce « rp1 »
        self.assertEqual(self.lg.ouvertes, [4])

    def test_ordre_et_valeurs(self):
        e = self.bus.ecritures
        adresses = [a for a, _, _ in e]
        self.assertEqual(adresses[0], cfg.MCP_RELAIS_ADDR)
        self.assertLess(adresses.index(cfg.MCP_RELAIS_ADDR), adresses.index(cfg.MCP_DRIVERS_ADDR))
        self.assertLess(adresses.index(cfg.MCP_DRIVERS_ADDR), adresses.index(cfg.MCP_ENTREES_ADDR))
        # Latch ENA « libres » écrit AVANT que le port B du 0x25 passe en sortie.
        d = [(r, v) for a, r, v in e if a == cfg.MCP_DRIVERS_ADDR]
        self.assertLess(d.index((0x15, ena_tous_libres())), d.index((0x01, 0x00)))
        for adresse in self.m.adresses():
            self.assertEqual(self.bus.regs[(adresse, 0x00)], cfg.MCP_IODIR[adresse][0])
            self.assertEqual(self.bus.regs[(adresse, 0x01)], cfg.MCP_IODIR[adresse][1])
            self.assertEqual(self.bus.regs[(adresse, 0x0C)], cfg.MCP_GPPU[adresse][0])
            self.assertEqual(self.bus.regs[(adresse, 0x0A)], 0x00)   # IOCON, BANK = 0
        self.assertEqual(self.latch(cfg.MCP_RELAIS_ADDR, 0), 0x00)

    def test_gpio_reservees_a_zero(self):
        attendues = {d["pul_gpio"] for d in cfg.DRIVERS_PCB.values()} | set(cfg.GPIO_SORTIES_A_ZERO)
        self.assertEqual(self.lg.reservees, attendues)
        self.assertTrue(all(self.lg.niveaux[b] == 0 for b in attendues))

    def test_gpio_deja_pris(self):
        # 15/12 (essai 4) : lgpio lève « GPIO busy » ; message clair en OSError.
        lg = FauxLgpio()
        def occupe(_puce, broche, niveau=0):
            raise RuntimeError("GPIO busy")
        lg.gpio_claim_output = occupe
        m = Materiel(smbus_cls=FauxSMBus, lgpio_mod=lg)
        with self.assertRaises(OSError) as ctx:
            m.ouvrir()
        self.assertIn("déjà pris", str(ctx.exception))
        m.fermer()

    def test_puce_introuvable(self):
        m = Materiel(smbus_cls=FauxSMBus, lgpio_mod=FauxLgpio(libelle="autre"))
        with self.assertRaises(RuntimeError):
            m.ouvrir()
        m.fermer()


class Sorties(Base):
    def test_relais(self):
        bit = cfg.EV_BIT[cfg.EV_COUPE]
        self.m.ecrire_relais(bit, 1)
        self.assertEqual(self.latch(cfg.MCP_RELAIS_ADDR, 0), 1 << bit)
        self.assertEqual(self.m.relais(bit), 1)
        with self.assertRaises(ValueError):
            self.m.ecrire_relais(0, 1)

    def test_ena_et_dir(self):
        self.m.ecrire_ena(D_T, True)
        bit = cfg.DRIVERS_PCB[D_T]["bit_ena"]
        self.assertEqual((self.latch(cfg.MCP_DRIVERS_ADDR, 1) >> bit) & 1, cfg.ENA_MOTEUR_EXCITE)
        self.assertTrue(self.m.est_excite(D_T))
        self.assertFalse(self.m.est_excite(D_R))
        n = len(self.bus.ecritures)
        self.m.ecrire_ena(D_T, True)                        # inchangé : aucune transaction
        self.assertEqual(len(self.bus.ecritures), n)
        self.m.ecrire_dir(D_R, 1)
        self.assertEqual(self.latch(cfg.MCP_DRIVERS_ADDR, 0), 1 << cfg.DRIVERS_PCB[D_R]["bit_dir"])
        self.m.liberer_tous()
        self.assertEqual(self.latch(cfg.MCP_DRIVERS_ADDR, 1), ena_tous_libres())

    def test_pul_et_train(self):
        broche = cfg.DRIVERS_PCB[D_R]["pul_gpio"]
        self.m.ecrire_pul(D_R, 1)
        self.assertEqual(self.lg.niveaux[broche], 1)
        self.m.emettre_train(D_R, 50, 700, 100)
        self.assertEqual(self.lg.trains[-1], (broche, 50, 700, 100))
        self.assertFalse(self.m.train_en_cours(D_R))
        self.m.arreter_train(D_R)
        self.assertEqual(self.lg.trains[-1], (broche, 0, 0, 0))
        self.assertEqual(self.lg.niveaux[broche], 0)

    def test_lecture(self):
        self.bus.regs[(cfg.MCP_ENTREES_ADDR, 0x12)] = 0xF0
        b = 0xFF & ~(1 << cfg.CAPTEURS_TRANSLATION[cfg.CAPTEUR_ORIGINE]["bit"])
        self.bus.regs[(cfg.MCP_ENTREES_ADDR, 0x13)] = b
        self.assertEqual(self.m.lire_ports(cfg.MCP_ENTREES_ADDR), (0xF0, b))
        self.assertEqual(self.m.lire_entree(cfg.CAPTEURS_TRANSLATION[cfg.CAPTEUR_ORIGINE]), 0)


class I2C(Base):
    def test_nouvelles_tentatives(self):
        with mock.patch.object(cfg, "I2C_RETRY_DELAY_S", 0):
            self.bus.pannes = cfg.I2C_RETRIES
            self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_MANDRIN], 1)    # réussit au dernier essai
            self.bus.pannes = cfg.I2C_RETRIES + 1
            with self.assertRaises(OSError) as ctx:
                self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_MANDRIN], 0)
        self.assertIn("0x24", str(ctx.exception))
        # Image inchangée après un échec : on sait que le relais est encore à 1.
        self.assertEqual(self.m.relais(cfg.EV_BIT[cfg.EV_MANDRIN]), 1)

    def test_ecarts_config(self):
        for a in self.m.adresses():
            self.assertEqual(self.m.ecarts_config(a), [])
        self.bus.regs[(cfg.MCP_DRIVERS_ADDR, 0x01)] = 0xFF   # port B repassé en entrée
        ecarts = self.m.ecarts_config(cfg.MCP_DRIVERS_ADDR)
        self.assertEqual(len(ecarts), 1)
        self.assertIn("IODIRB", ecarts[0])
        self.m.reconfigurer(cfg.MCP_DRIVERS_ADDR)
        self.assertEqual(self.m.ecarts_config(cfg.MCP_DRIVERS_ADDR), [])


class Securite(Base):
    def test_mise_en_securite(self):
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1)
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_pul(D_T, 1)
        self.assertTrue(self.m.mettre_en_securite())
        self.assertEqual(self.latch(cfg.MCP_RELAIS_ADDR, 0), 0)
        self.assertEqual(self.latch(cfg.MCP_DRIVERS_ADDR, 1), ena_tous_libres())
        self.assertTrue(all(v == 0 for v in self.lg.niveaux.values()))

    def test_continue_malgre_les_erreurs(self):
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1)
        self.lg.panne_ecriture = True
        with mock.patch.object(cfg, "I2C_RETRY_DELAY_S", 0):
            self.bus.pannes = cfg.I2C_RETRIES + 1          # ENA échoue, relais réussit
            self.assertFalse(self.m.mettre_en_securite())
        self.assertEqual(self.latch(cfg.MCP_RELAIS_ADDR, 0), 0)

    def test_fermer(self):
        self.assertTrue(self.m.fermer())
        self.assertTrue(self.bus.ferme)
        self.assertEqual(self.lg.reservees, set())
        self.assertEqual(self.lg.ouvertes, [])
        self.assertTrue(self.m.fermer())                     # deuxième appel sans erreur
        with self.assertRaises(OSError):
            self.m.lire_ports(cfg.MCP_ENTREES_ADDR)


class Systeme(unittest.TestCase):
    def test_autre_programme(self):
        with mock.patch.object(mat, "service_actif", side_effect=lambda nom: nom == cfg.NOM_SERVICE_V3):
            self.assertIn(cfg.NOM_SERVICE_V3, mat.autre_programme_actif())
        with mock.patch.object(mat, "service_actif", return_value=None):
            self.assertIsNone(mat.autre_programme_actif())
        with mock.patch.object(mat, "service_actif", side_effect=lambda nom: nom == cfg.NOM_SERVICE), \
             mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop("INVOCATION_ID", None)
            self.assertIn(cfg.NOM_SERVICE, mat.autre_programme_actif())
            env["INVOCATION_ID"] = "x"
            self.assertIsNone(mat.autre_programme_actif())

    def test_frequence_i2c_inconnue_sur_pc(self):
        with mock.patch.object(mat, "frequence_bus_i2c", return_value=None):
            self.assertIn("inconnue", mat.verifier_frequence_bus_i2c())
        with mock.patch.object(mat, "frequence_bus_i2c", return_value=cfg.I2C_FREQUENCE_ATTENDUE_HZ):
            self.assertIsNone(mat.verifier_frequence_bus_i2c())


if __name__ == "__main__":
    unittest.main()
