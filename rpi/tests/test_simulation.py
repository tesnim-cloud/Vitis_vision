# -*- coding: utf-8 -*-
"""Tests du faux matériel (simulation.py) : même interface que le réel, physique
du chariot, capteurs, EV, KM1, pannes. Tâche N2 (10/12/2026)."""

import threading
import time
import unittest

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import config as cfg
from vitis_rpi.materiel import (PORT_A, PORT_B, InterfaceMateriel, Materiel, bit_de, creer_materiel,
                                ena_tous_libres)
from vitis_rpi.simulation import CablageSimule, MaterielSimule

D_T = cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]
D_R = cfg.DRIVER_DE_L_AXE[cfg.AXE_ROTATION]


def pas(materiel, driver, nombre):
    """Émet `nombre` impulsions sur PUL (comme le fera le fil d'impulsions)."""
    for _ in range(nombre):
        materiel.ecrire_pul(driver, 1)
        materiel.ecrire_pul(driver, 0)


def mm_en_pas(mm):
    return round(mm * cfg.pas_par_mm())


def niveau(materiel, nom):
    """Niveau brut lu sur l'entrée configurée d'un capteur."""
    return materiel.lire_entree(cfg.CAPTEURS_TRANSLATION[nom])


def actionne(nom):
    """Niveau attendu capteur actionné, selon son contact dans config.py (NO / NF)."""
    return cfg.niveau_actionne(cfg.CAPTEURS_TRANSLATION[nom]["contact"])


def repos(nom):
    return 1 - actionne(nom)


class Base(unittest.TestCase):
    def setUp(self):
        self.m = MaterielSimule()
        self.m.ouvrir()

    def tearDown(self):
        self.m.fermer()


class Interface(unittest.TestCase):
    def test_memes_methodes_que_le_reel(self):
        publiques = [n for n, v in vars(InterfaceMateriel).items()
                     if callable(v) and not n.startswith("_")]
        communes = {"driver", "verifier_relais", "verifier_niveau", "lire_entree", "adresses"}
        for nom in publiques:
            if nom in communes:
                continue
            # Chaque méthode abstraite est redéfinie des deux côtés.
            self.assertIn(nom, vars(MaterielSimule), nom)
            self.assertIn(nom, vars(Materiel), nom)

    def test_fabrique(self):
        self.assertIsInstance(creer_materiel(True), MaterielSimule)
        self.assertIsInstance(creer_materiel(False), Materiel)

    def test_acces_avant_ouverture(self):
        m = MaterielSimule()
        with self.assertRaises(OSError):
            m.lire_ports(cfg.MCP_ENTREES_ADDR)
        self.assertTrue(m.mettre_en_securite())


class Ouverture(Base):
    def test_etat_sur_apres_ouverture(self):
        self.assertTrue(self.m.tout_est_sur())
        self.assertFalse(self.m.driver_excite(D_T))
        self.assertFalse(self.m.driver_excite(D_R))

    def test_ordre_d_ouverture(self):
        # 0x24 (relais) avant 0x25 (drivers), avant 0x26 ; latch avant direction.
        adresses = [a for a, _, _ in self.m.ecritures]
        premier = {a: adresses.index(a) for a in self.m.adresses()}
        self.assertLess(premier[cfg.MCP_RELAIS_ADDR], premier[cfg.MCP_DRIVERS_ADDR])
        self.assertLess(premier[cfg.MCP_DRIVERS_ADDR], premier[cfg.MCP_ENTREES_ADDR])
        regs = [(r, v) for a, r, v in self.m.ecritures if a == cfg.MCP_DRIVERS_ADDR]
        self.assertLess(regs.index((0x15, ena_tous_libres())), regs.index((0x01, 0x00)))

    def test_mcp_au_reset_excite_les_drivers(self):
        # Avant configuration, la pull-down du PCB excite les drivers (V3 l. 255-257).
        m = MaterielSimule()
        self.assertTrue(m.driver_excite(D_T))


class Sorties(Base):
    def test_relais(self):
        bit = cfg.EV_BIT[cfg.EV_MANDRIN]
        self.m.ecrire_relais(bit, 1)
        self.assertEqual(self.m.relais(bit), 1)
        self.assertTrue(self.m.ev_alimentee(cfg.EV_MANDRIN))
        self.assertFalse(self.m.ev_alimentee(cfg.EV_COUPE))
        self.m.ecrire_relais(bit, 0)
        self.assertEqual(self.m.relais_alimentes(), [])

    def test_relais_non_cable_refuse(self):
        for bit in (0, 1, 8):
            with self.assertRaises(ValueError):
                self.m.ecrire_relais(bit, 1)
        with self.assertRaises(ValueError):
            self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 2)

    def test_driver_non_cable_refuse(self):
        for appel in (lambda: self.m.ecrire_ena(3, True), lambda: self.m.ecrire_dir(0, 1),
                      lambda: self.m.ecrire_pul(5, 1)):
            with self.assertRaises(ValueError):
                appel()

    def test_ena_dir_sans_ecriture_inutile(self):
        self.m.ecrire_ena(D_T, True)
        n = len(self.m.ecritures)
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_dir(D_T, 0)            # déjà 0 après ouverture
        self.assertEqual(len(self.m.ecritures), n)
        self.assertTrue(self.m.est_excite(D_T))
        self.assertFalse(self.m.est_excite(D_R))

    def test_mise_en_securite(self):
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_ena(D_R, True)
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1)
        self.m.ecrire_pul(D_R, 1)
        self.assertFalse(self.m.tout_est_sur())
        self.assertTrue(self.m.mettre_en_securite())
        self.assertTrue(self.m.tout_est_sur())

    def test_mise_en_securite_bus_en_panne(self):
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1)
        self.m.panne_i2c = True
        self.assertFalse(self.m.mettre_en_securite())     # ne lève pas
        self.assertEqual(self.m.niveau_pul(D_T), 0)


class Mouvements(Base):
    def test_pas_sans_ena_ne_bouge_pas(self):
        x0 = self.m.position_mm()
        pas(self.m, D_T, 100)
        self.assertEqual(self.m.position_mm(), x0)
        self.assertEqual(self.m.pas_emis[D_T], 100)

    def test_translation_positive_et_negative(self):
        x0 = self.m.position_mm()
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_dir(D_T, cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION])
        pas(self.m, D_T, mm_en_pas(1.5))
        self.assertAlmostEqual(self.m.position_mm(), x0 + 1.5, places=6)
        self.m.ecrire_dir(D_T, 1 - cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION])
        pas(self.m, D_T, mm_en_pas(3.0))
        self.assertAlmostEqual(self.m.position_mm(), x0 - 1.5, places=6)
        self.assertEqual(self.m.angle_deg(), 0)

    def test_rotation(self):
        self.m.ecrire_ena(D_R, True)
        pas(self.m, D_R, round(90 * cfg.pas_par_degre()))
        self.assertAlmostEqual(self.m.angle_deg(), 90.0)
        x0 = self.m.position_mm()
        self.assertEqual(self.m.position_mm(), x0)

    def test_train(self):
        self.m.ecrire_ena(D_R, True)
        self.m.emettre_train(D_R, 50, 700, 6400)
        self.assertAlmostEqual(self.m.angle_deg(), 360.0)
        self.assertTrue(self.m.train_en_cours(D_R))    # 6400 × 750 µs = 4,8 s
        self.assertFalse(self.m.tout_est_sur())
        self.m.arreter_train(D_R)
        self.assertFalse(self.m.train_en_cours(D_R))
        self.m.emettre_train(D_R, 50, 700, 4)          # 3 ms : fini tout seul
        time.sleep(0.02)
        self.assertFalse(self.m.train_en_cours(D_R))
        with self.assertRaises(ValueError):
            self.m.emettre_train(D_R, 50, 700, 0)

    def test_sans_puissance_ne_bouge_pas(self):
        self.m.ecrire_ena(D_R, True)
        self.m.mettre_puissance(False)
        pas(self.m, D_R, 100)
        self.assertEqual(self.m.angle_deg(), 0)

    def test_mcp_reset_pendant_mouvement(self):
        # ENA flottant → pull-down → driver excité, DIR flottant à 0.
        self.m.perdre_config(cfg.MCP_DRIVERS_ADDR)
        self.assertTrue(self.m.driver_excite(D_T))


class Capteurs(Base):
    def test_au_repos_aucun_capteur(self):
        for nom in cfg.CAPTEURS:
            self.assertEqual(niveau(self.m, nom), repos(nom), nom)

    def test_origine_avec_hysteresis(self):
        self.m.pousser_chariot(-50.0)                       # x = 0
        self.assertTrue(self.m.capteur_actionne(cfg.CAPTEUR_ORIGINE))
        self.assertEqual(niveau(self.m, cfg.CAPTEUR_ORIGINE), actionne(cfg.CAPTEUR_ORIGINE))
        self.m.pousser_chariot(0.3)                         # dans l'hystérésis
        self.assertTrue(self.m.capteur_actionne(cfg.CAPTEUR_ORIGINE))
        self.m.pousser_chariot(0.3)
        self.assertFalse(self.m.capteur_actionne(cfg.CAPTEUR_ORIGINE))

    def test_fin_et_intermediaire(self):
        c = self.m.cablage
        self.m.pousser_chariot(c.position_intermediaire_mm - c.position_initiale_mm)
        self.assertEqual(niveau(self.m, cfg.CAPTEUR_INTERMEDIAIRE), actionne(cfg.CAPTEUR_INTERMEDIAIRE))
        self.assertEqual(niveau(self.m, cfg.CAPTEUR_COUPE), repos(cfg.CAPTEUR_COUPE))
        self.m.pousser_chariot(c.course_mm - c.position_intermediaire_mm)
        self.assertEqual(niveau(self.m, cfg.CAPTEUR_COUPE), actionne(cfg.CAPTEUR_COUPE))
        self.assertEqual(niveau(self.m, cfg.CAPTEUR_INTERMEDIAIRE), repos(cfg.CAPTEUR_INTERMEDIAIRE))

    def test_lecture_des_ports_entier(self):
        def attendu(fin_actionne):
            b = 0xFF                                        # pull-up partout
            for nom, e in cfg.CAPTEURS_TRANSLATION.items():
                v = actionne(nom) if (nom == cfg.CAPTEUR_COUPE and fin_actionne) else repos(nom)
                b = (b | (1 << e["bit"])) if v else (b & ~(1 << e["bit"]))
            return b
        a, b = self.m.lire_ports(cfg.MCP_ENTREES_ADDR)
        self.assertEqual((a, b), (0xFF, attendu(False)))
        self.m.forcer_capteur(cfg.CAPTEUR_COUPE, True)
        a, b = self.m.lire_ports(cfg.MCP_ENTREES_ADDR)
        self.assertEqual(b, attendu(True))
        # Port A du 0x24 en sortie : relu = latch.
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1)
        a, _ = self.m.lire_ports(cfg.MCP_RELAIS_ADDR)
        self.assertEqual(bit_de(a, cfg.EV_BIT[cfg.EV_COUPE]), 1)

    def test_contact_nf(self):
        cablage = CablageSimule()
        cablage.capteurs[cfg.CAPTEUR_ORIGINE]["contact"] = "NF"
        m = MaterielSimule(cablage)
        m.ouvrir()
        self.assertEqual(niveau(m, cfg.CAPTEUR_ORIGINE), 0)  # NF au repos : fermé
        m.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        self.assertEqual(niveau(m, cfg.CAPTEUR_ORIGINE), 1)

    def test_fil_coupe(self):
        for contact in ("NO", "NF"):
            with self.subTest(contact=contact):
                cablage = CablageSimule()
                cablage.capteurs[cfg.CAPTEUR_COUPE]["contact"] = contact
                m = MaterielSimule(cablage)
                m.ouvrir()
                entree = dict(cablage.capteurs[cfg.CAPTEUR_COUPE])
                # NO : forcé actionné (0), fil coupé → 1 = jamais vu.
                # NF : au repos (0), fil coupé → 1 = vu actionné (arrêt).
                m.forcer_capteur(cfg.CAPTEUR_COUPE, contact == "NO")
                self.assertEqual(m.lire_entree(entree), 0)
                m.couper_fil(cfg.CAPTEUR_COUPE)
                self.assertEqual(m.lire_entree(entree), 1)
                m.couper_fil(cfg.CAPTEUR_COUPE, False)
                self.assertEqual(m.lire_entree(entree), 0)

    def test_capteur_ailleurs_que_prevu(self):
        # Câblage réel différent de config.py : l'entrée prévue ne voit rien.
        cablage = CablageSimule()
        cablage.capteurs[cfg.CAPTEUR_ORIGINE].update(bit=1, contact="NO")
        m = MaterielSimule(cablage)
        m.ouvrir()
        m.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        self.assertEqual(niveau(m, cfg.CAPTEUR_ORIGINE), 1)   # rien sur l'entrée prévue : pull-up
        self.assertEqual(m.lire_entree({"mcp": 0x26, "port": "B", "bit": 1}), 0)


class Km1(unittest.TestCase):
    def test_absent_entree_au_repos(self):
        m = MaterielSimule()
        m.ouvrir()
        m.mettre_puissance(False)
        self.assertEqual(m.lire_entree(cfg.KM1_ENTREE), 1)

    def test_present(self):
        m = MaterielSimule(CablageSimule(km1_present=True))
        m.ouvrir()
        self.assertEqual(m.lire_entree(cfg.KM1_ENTREE), cfg.niveau_actionne(cfg.KM1_CONTACT))
        m.mettre_puissance(False)
        self.assertEqual(m.lire_entree(cfg.KM1_ENTREE), 1 - cfg.niveau_actionne(cfg.KM1_CONTACT))


class Pannes(Base):
    def test_panne_i2c(self):
        self.m.panne_i2c = True
        with self.assertRaises(OSError):
            self.m.lire_ports(cfg.MCP_ENTREES_ADDR)
        with self.assertRaises(OSError):
            self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_MANDRIN], 1)
        self.m.panne_i2c = False
        self.assertEqual(self.m.relais(cfg.EV_BIT[cfg.EV_MANDRIN]), 0)  # image inchangée

    def test_perte_de_config_detectee_et_reparee(self):
        self.m.ecrire_relais(cfg.EV_BIT[cfg.EV_MANDRIN], 1)
        for a in self.m.adresses():
            self.assertEqual(self.m.ecarts_config(a), [], hex(a))
        self.m.perdre_config(cfg.MCP_RELAIS_ADDR)
        self.assertFalse(self.m.ev_alimentee(cfg.EV_MANDRIN))
        ecarts = self.m.ecarts_config(cfg.MCP_RELAIS_ADDR)
        self.assertTrue(any("IODIRA" in e for e in ecarts), ecarts)
        self.m.reconfigurer(cfg.MCP_RELAIS_ADDR)
        self.assertEqual(self.m.ecarts_config(cfg.MCP_RELAIS_ADDR), [])
        self.assertTrue(self.m.ev_alimentee(cfg.EV_MANDRIN))   # image rétablie

    def test_sortie_de_course(self):
        # Pas de butée : le chariot simulé « casse » au-delà du dépassement.
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_dir(D_T, 1 - cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION])
        pas(self.m, D_T, mm_en_pas(self.m.cablage.position_initiale_mm + 2.0))
        self.assertFalse(self.m.sortie_de_course)
        pas(self.m, D_T, mm_en_pas(2.0))
        self.assertTrue(self.m.sortie_de_course)
        x = self.m.position_mm()
        pas(self.m, D_T, 100)
        self.assertEqual(self.m.position_mm(), x)          # bloqué

    def test_cablage_inverse(self):
        # Drivers échangés et sens inversé : détectable par les essais.
        m = MaterielSimule(CablageSimule(driver_translation=D_R, driver_rotation=D_T,
                                         dir_positif={cfg.AXE_TRANSLATION: 1, cfg.AXE_ROTATION: 0}))
        m.ouvrir()
        x0 = m.position_mm()
        m.ecrire_ena(D_T, True)
        pas(m, D_T, 6400)
        self.assertEqual(m.position_mm(), x0)
        self.assertAlmostEqual(m.angle_deg(), 360.0)
        m.ecrire_ena(D_R, True)
        m.ecrire_dir(D_R, 0)
        pas(m, D_R, mm_en_pas(1.5))
        self.assertAlmostEqual(m.position_mm(), x0 - 1.5)


class Fils(Base):
    def test_lectures_et_pas_en_parallele(self):
        self.m.ecrire_ena(D_R, True)
        erreurs = []

        def lire():
            try:
                for _ in range(2000):
                    self.m.lire_ports(cfg.MCP_ENTREES_ADDR)
            except Exception as e:      # noqa: BLE001
                erreurs.append(e)

        fil = threading.Thread(target=lire)
        fil.start()
        pas(self.m, D_R, 6400)
        fil.join()
        self.assertEqual(erreurs, [])
        self.assertAlmostEqual(self.m.angle_deg(), 360.0)


if __name__ == "__main__":
    unittest.main()
