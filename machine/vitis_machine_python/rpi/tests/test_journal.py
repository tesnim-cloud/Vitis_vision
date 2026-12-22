# -*- coding: utf-8 -*-
"""Tests de journal.py : fichier tournant, file (les fils pressés n'attendent pas
le disque), fermeture propre, en-tête de démarrage. Tâche N3 (10/12/2026)."""

import logging
import tempfile
import threading
import unittest
from pathlib import Path

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import config as cfg
from vitis_rpi import journal


class TestJournal(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.chemin = Path(self._tmp.name) / "logs" / "vitis_rpi.log"

    def tearDown(self):
        journal.fermer_journal()
        self._tmp.cleanup()

    def texte(self):
        journal.vider_journal()
        return self.chemin.read_text(encoding="utf-8")

    def test_ecrit_dans_le_fichier(self):
        journal.configurer_journal(self.chemin, console=False)
        journal.obtenir("axes").info("origine trouvée à %.3f mm", 0.0)
        t = self.texte()
        self.assertIn("vitis_rpi.axes : origine trouvée à 0.000 mm", t)
        self.assertIn("INFO", t)
        self.assertIn(f"[{threading.current_thread().name}]", t)

    def test_niveau(self):
        journal.configurer_journal(self.chemin, console=False, niveau=logging.WARNING)
        journal.obtenir("x").info("invisible")
        journal.obtenir("x").warning("visible")
        t = self.texte()
        self.assertNotIn("invisible", t)
        self.assertIn("visible", t)

    def test_rotation_des_fichiers(self):
        journal.configurer_journal(self.chemin, console=False, taille_max_octets=2000, nb_archives=2)
        log = journal.obtenir("test")
        for i in range(200):
            log.info("ligne %03d %s", i, "x" * 40)
        journal.fermer_journal()
        fichiers = sorted(p.name for p in self.chemin.parent.iterdir())
        self.assertEqual(fichiers, ["vitis_rpi.log", "vitis_rpi.log.1", "vitis_rpi.log.2"])
        self.assertIn("ligne 199", self.chemin.read_text(encoding="utf-8"))
        for p in self.chemin.parent.iterdir():
            self.assertLessEqual(p.stat().st_size, 2000)

    def test_reconfiguration_sans_doublon(self):
        journal.configurer_journal(self.chemin, console=False)
        journal.configurer_journal(self.chemin, console=False)
        journal.obtenir("x").info("une seule fois")
        self.assertEqual(self.texte().count("une seule fois"), 1)
        self.assertEqual(len(journal.obtenir().handlers), 1)

    def test_fermeture_ecrit_tout(self):
        journal.configurer_journal(self.chemin, console=False)
        for i in range(500):
            journal.obtenir("x").info("message %d", i)
        journal.fermer_journal()
        self.assertIn("message 499", self.chemin.read_text(encoding="utf-8"))
        journal.fermer_journal()             # deuxième fermeture sans effet
        journal.obtenir("x").info("après fermeture : perdu, sans erreur")

    def test_plusieurs_fils(self):
        journal.configurer_journal(self.chemin, console=False)

        def ecrire(n):
            for i in range(100):
                journal.obtenir("fil").info("fil %d message %d", n, i)

        fils = [threading.Thread(target=ecrire, args=(n,), name=f"f{n}") for n in range(4)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        t = self.texte()
        self.assertEqual(t.count("vitis_rpi.fil"), 400)
        self.assertIn("[f3]", t)

    def test_accents(self):
        journal.configurer_journal(self.chemin, console=False)
        journal.obtenir().warning("électrovanne coupée, fin de course « fdc_fin »")
        self.assertIn("électrovanne coupée, fin de course « fdc_fin »", self.texte())

    def test_journaliser_demarrage(self):
        journal.configurer_journal(self.chemin, console=False)
        journal.journaliser_demarrage("0.1.0", simulation=True)
        t = self.texte()
        self.assertIn("démarrage vitis_rpi 0.1.0 (SIMULATION)", t)
        for ligne in cfg.resume_a_verifier():
            self.assertIn(ligne, t)
        if not cfg.KM1_CONTACT_PRESENT:
            self.assertIn("ne voit pas l'AU", t)


if __name__ == "__main__":
    unittest.main()
