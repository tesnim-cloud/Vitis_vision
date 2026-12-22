# -*- coding: utf-8 -*-
"""Règles des électrovannes (regles_ev.py, D Julien 15/12)."""

import unittest
from unittest import mock

import _commun  # noqa: F401

from vitis_rpi import config as cfg
from vitis_rpi import regles_ev as r

SUR = {"origine_faite": True, "position_douteuse": False}


class ZoneDeCoupe(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(cfg, "POSITION_INTERMEDIAIRE_MM", 150.0)
        p.start()
        self.addCleanup(p.stop)
        z = mock.patch.object(cfg, "ZONE_COUPE_LIMITEE", True, create=True)   # règle de Julien (ces tests)
        z.start()
        self.addCleanup(z.stop)

    def test_copie_zone_libre(self):
        """Copie vitis_machine : règle désactivée → coupe permise avant l'intermédiaire, position connue exigée."""
        with mock.patch.object(cfg, "ZONE_COUPE_LIMITEE", False):
            self.assertIsNone(r.refus_coupe(dict(SUR, position_mm=100.0), {}))
            self.assertIsNotNone(r.refus_coupe({"origine_faite": False, "position_mm": 100.0}, {}))

    def test_sur_le_galet_de_coupe_toujours_permis(self):
        self.assertIsNone(r.refus_coupe({"origine_faite": False}, {r.CLE_ETAT_COUPE: True}))

    def test_entre_intermediaire_et_coupe(self):
        self.assertIsNone(r.refus_coupe(dict(SUR, position_mm=200.0), {}))
        self.assertIsNone(r.refus_coupe(dict(SUR, position_mm=150.0), {}))

    def test_avant_intermediaire_refuse(self):
        self.assertIn("avant le capteur intermédiaire", r.refus_coupe(dict(SUR, position_mm=100.0), {}))

    def test_position_inconnue_refuse(self):
        self.assertIsNotNone(r.refus_coupe({"origine_faite": False, "position_mm": 200.0}, {}))
        self.assertIsNotNone(r.refus_coupe(dict(SUR, position_douteuse=True, position_mm=200.0), {}))

    def test_intermediaire_inconnu_refuse(self):
        with mock.patch.object(cfg, "POSITION_INTERMEDIAIRE_MM", None):
            self.assertIn("intermédiaire inconnue", r.refus_coupe(dict(SUR, position_mm=200.0), {}))


if __name__ == "__main__":
    unittest.main()
