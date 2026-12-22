# -*- coding: utf-8 -*-
"""Tests des outils communs des essais (rpi/essais/commun_essais.py) : saisie, q, rapport."""

import builtins
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _commun  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "essais"))

import commun_essais as ce   # noqa: E402


def reponses(*valeurs):
    it = iter(valeurs)
    return mock.patch.object(builtins, "input", lambda _q="": next(it))


class TestSaisie(unittest.TestCase):
    def test_q_quitte(self):
        with reponses("q"), self.assertRaises(ce.Quitter):
            ce.demander("question")

    def test_fin_de_saisie_quitte(self):
        def eof(_q=""):
            raise EOFError
        with mock.patch.object(builtins, "input", eof), self.assertRaises(ce.Quitter):
            ce.demander("question")

    def test_defaut(self):
        with reponses(""):
            self.assertEqual(ce.demander("question", "12"), "12")

    def test_oui_non(self):
        with reponses("x", "o"):
            self.assertTrue(ce.oui_non("ok ?"))
        with reponses(""):
            self.assertFalse(ce.oui_non("ok ?", "n"))

    def test_nombre_bornes_et_virgule(self):
        with reponses("abc", "500", "2,5"):
            self.assertEqual(ce.nombre("n", None, 0, 10), 2.5)

    def test_menu(self):
        with reponses("9", "2"):
            self.assertEqual(ce.menu("m", [("1", "a"), ("2", "b")]), "2")

    def test_taper_mot(self):
        with reponses("moteur"):
            self.assertTrue(ce.taper_mot("prêt ?", "MOTEUR"))
        with reponses("o"):
            self.assertFalse(ce.taper_mot("prêt ?", "MOTEUR"))


class TestRapport(unittest.TestCase):
    def test_rapport_ecrit_au_fil_de_l_eau(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ce, "DOSSIER_RESULTATS", Path(d)):
            r = ce.Rapport("essai_test", simulation=True)
            r.mesure(True, "mesure 1")
            r.proposer_config("X = 1")
            texte = r.chemin.read_text(encoding="utf-8")
            self.assertTrue(r.chemin.name.endswith("_simulation.txt"))
            self.assertIn("[OK] mesure 1", texte)
            self.assertIn("CONFIG PROPOSÉE : X = 1", texte)


if __name__ == "__main__":
    unittest.main()
