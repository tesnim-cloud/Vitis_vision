# -*- coding: utf-8 -*-
"""Tests des essais de banc sur le faux matériel : essai 2 (relais, drivers) et
essai 4 (distances entre capteurs). Ils vérifient le déroulé et les calculs,
pas le câblage réel."""

import builtins
import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _commun  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "essais"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client_pc"))

import commun_essais as ce   # noqa: E402

from vitis_rpi import base, impulsions as imp   # noqa: E402
from vitis_rpi import config as cfg              # noqa: E402
from vitis_rpi.axes import Axes                  # noqa: E402
from vitis_rpi.materiel import creer_materiel    # noqa: E402


def reponses(*valeurs):
    it = iter(valeurs)
    return mock.patch.object(builtins, "input", lambda _q="": next(it))


class _Base(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self._dossier.cleanup)
        p = mock.patch.object(ce, "DOSSIER_RESULTATS", Path(self._dossier.name))
        p.start()
        self.addCleanup(p.stop)
        self.rapport = ce.Rapport("essai_test", simulation=True)

    def texte(self):
        return self.rapport.chemin.read_text(encoding="utf-8")


class TestConfig14_12(unittest.TestCase):
    def test_reglage_des_drivers(self):
        self.assertEqual(cfg.PAS_PAR_TOUR, {cfg.AXE_TRANSLATION: 6400, cfg.AXE_ROTATION: 6400})
        cfg.verifier_config()


class TestEssai02(_Base):
    def setUp(self):
        super().setUp()
        self.e2 = importlib.import_module("essai_02_entrees_sorties")
        self.m = creer_materiel(True)
        self.m.ouvrir()
        self.addCleanup(self.m.fermer)

    def test_relais_refaire_et_doublon(self):
        # GPA2 : « ? » puis mandrin ; GPA3 : mandrin encore (doublon) ; GPA4 : coupe ; reste non.
        with reponses("RELAIS", "o", "?", "m", "o", "m", "o", "c", "n", "n", "n"):
            self.e2.partie_relais(self.m, self.rapport)
        t = self.texte()
        self.assertIn("relais GPA2 : MANDRIN", t)
        self.assertIn("deux relais pour la même EV", t)
        self.assertNotIn("CONFIG PROPOSÉE : EV_BIT", t)

    def test_relais_propose_ev_bit(self):
        with reponses("RELAIS", "o", "c", "n", "n", "o", "m", "n", "n", "o"):
            self.e2.partie_relais(self.m, self.rapport)
        self.assertIn("CONFIG PROPOSÉE : EV_BIT = {'mandrin': 5, 'coupe': 2}", self.texte())

    def test_drivers_inverses_et_maintien(self):
        with mock.patch.object(self.e2, "VITESSE_DRIVER_PAS_S", 1e6), \
                reponses("MOTEUR", "200", "o", "r", "200", "o", "?", "t"):
            self.e2.partie_drivers(self.m, self.rapport)
        self.assertIn("DRIVER_DE_L_AXE = {AXE_TRANSLATION: 2, AXE_ROTATION: 1}", self.texte())

    def test_driver_muet_test_de_maintien(self):
        with mock.patch.object(self.e2, "VITESSE_DRIVER_PAS_S", 1e6), \
                reponses("MOTEUR", "200", "o", "n", "o", "", "t", "200", "n"):
            self.e2.partie_drivers(self.m, self.rapport)
        t = self.texte()
        self.assertIn("ENA agit sur la TRANSLATION", t)
        self.assertNotIn("CONFIG PROPOSÉE : DRIVER_DE_L_AXE", t)


class TestEssai04(_Base):
    def setUp(self):
        super().setUp()
        self.e4 = importlib.import_module("essai_04_distances_capteurs")
        sauve = {n: getattr(cfg, n) for n in (
            "PAS_PAR_TOUR", "FREQUENCE_PAS_MAX_SPS", "COURSE_NOMINALE_MM", "POSITION_INTERMEDIAIRE_MM",
            "COURSE_MAX_RECHERCHE_MM", "VITESSE_TRANSLATION_DEFAUT_MM_S", "VITESSE_TRANSLATION_DEMARRAGE_MM_S",
            "DUREE_RAMPE_TRANSLATION_S", "VITESSE_ORIGINE_RAPIDE_MM_S", "VITESSE_ORIGINE_LENTE_MM_S",
            "VITESSE_ROTATION_DEFAUT_DEG_S", "VITESSE_ROTATION_DEMARRAGE_DEG_S", "DUREE_RAMPE_ROTATION_S")}
        self.addCleanup(lambda: [setattr(cfg, n, v) for n, v in sauve.items()])
        self.e4.appliquer_simulation()
        imp.preparer_processus()
        self.m = creer_materiel(True)
        self.m.ouvrir()
        self.addCleanup(self.m.fermer)
        etat = Path(self._dossier.name) / "etat.json"
        self.axes = Axes(self.m, enregistrer_etat=lambda e: base.ecrire_etat(e, etat))
        self.espion = self.e4.Espion(self.axes, self.m)
        self.axes._lire_capteurs = self.espion

    def test_distances_simulateur(self):
        # Géométrie FICTIVE du simulateur : intermédiaire actionné de 149 à 151 mm, fin à 300 mm.
        with reponses("5", "5", "30", "2", "ORIGINE", "DISTANCES", "n"):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        t = self.texte()
        self.assertIn("CONFIG PROPOSÉE : COURSE_NOMINALE_MM = 300.0", t)
        self.assertIn("CONFIG PROPOSÉE : POSITION_INTERMEDIAIRE_MM = 150.0", t)
        self.assertIn("intermédiaire → fin (aller, actionnements) : moy 15", t)
        self.assertNotIn("[ECHEC]", t)
        self.assertFalse(self.m.sortie_de_course)

    def test_place_libre_trop_petite_signalee(self):
        with reponses("0.001", "0.001", "30", "1", "ORIGINE", "DISTANCES", "n"):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        self.assertIn("[ECHEC] après le galet de fin", self.texte())


if __name__ == "__main__":
    unittest.main()
