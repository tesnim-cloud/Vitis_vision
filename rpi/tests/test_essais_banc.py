# -*- coding: utf-8 -*-
"""Tests des essais de banc sur le faux matériel : essai 1 (translation) et
essai 4 (distances entre capteurs). Ils vérifient le déroulé et les calculs,
pas le câblage réel."""

import builtins
import importlib
import re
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


class TestEssai04(_Base):
    def setUp(self):
        super().setUp()
        self.e4 = importlib.import_module("essai_04_distances_capteurs")
        sauve = {n: getattr(cfg, n) for n in (
            "PAS_PAR_TOUR", "FREQUENCE_PAS_MAX_SPS", "COURSE_NOMINALE_MM", "POSITION_INTERMEDIAIRE_MM",
            "COURSE_MAX_RECHERCHE_MM", "VITESSE_TRANSLATION_DEFAUT_MM_S", "VITESSE_TRANSLATION_DEMARRAGE_MM_S",
            "DUREE_RAMPE_TRANSLATION_S", "VITESSE_ORIGINE_RAPIDE_MM_S", "VITESSE_ORIGINE_LENTE_MM_S",
            "VITESSE_ORIGINE_RECHERCHE_MM_S", "VITESSE_ORIGINE_DEGAGEMENT_MM_S",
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
        # En « train » (15/12), une position de galet est juste à vitesse x DUREE_SEGMENT_TRAIN_S
        # près. Vitesse mini du simulateur : 10 mm/s ; paliers de 5 ms : 0,05 mm.
        with reponses("5", "5", "10", "2", "ORIGINE", "DISTANCES", "n"), \
                mock.patch.object(cfg, "DUREE_SEGMENT_TRAIN_S", 0.005):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        t = self.texte()
        # Le simulateur fait les pas d'un train dès son envoi : il voit le galet jusqu'à un
        # palier (0,05 mm ici) avant le compte « en direct » (pas_estimes). Tolérance 0,2 mm.
        def propose(nom):
            return float(re.search(rf"CONFIG PROPOSÉE : {nom} = ([0-9.]+)", t).group(1))
        self.assertAlmostEqual(propose("COURSE_NOMINALE_MM"), 300.0, delta=0.2)
        self.assertAlmostEqual(propose("POSITION_INTERMEDIAIRE_MM"), 150.0, delta=0.2)
        self.assertIn("intermédiaire → coupe (aller, actionnements) : moy 15", t)
        self.assertNotIn("[ECHEC]", t)
        self.assertFalse(self.m.sortie_de_course)

    def test_validation_essai_05(self):
        # Essai 5 (15/12) : origine, allers-retours, bilan, origine finale, sans réglage.
        e5 = importlib.import_module("essai_05_validation_translation")
        with reponses("VALIDATION"), mock.patch.object(cfg, "DUREE_SEGMENT_TRAIN_S", 0.005), \
                mock.patch.object(e5, "ORIGINE_MAX_S", 600.0):
            e5.valider(self.axes, self.espion, self.rapport, v=10.0, n=1)
        t = self.texte()
        self.assertNotIn("[ECHEC]", t)
        self.assertIn("course revue", t)
        self.assertIn("aucun galet dépassé", t)
        self.assertIn("origine (fin)", t)
        self.assertTrue(self.axes.origine_faite)

    def test_place_libre_trop_petite_signalee(self):
        with reponses("0.001", "0.001", "30", "1", "ORIGINE", "DISTANCES", "n"):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        self.assertIn("[ECHEC] après le galet de coupe", self.texte())


if __name__ == "__main__":
    unittest.main()


class _BaseBanc(unittest.TestCase):
    """Banc sur faux matériel ; tx_pulse simulé sans attente réelle."""

    def setUp(self):
        self.bm = importlib.import_module("banc_moteurs")
        self._dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self._dossier.cleanup)
        for cible, nom, valeur in ((ce, "DOSSIER_RESULTATS", Path(self._dossier.name)),
                                   (self.bm.FauxLgpio, "tx_busy", lambda *_a: 0),
                                   (self.bm.FauxLgpio, "tx_room", lambda *_a: 1),
                                   (self.bm.FauxLgpio, "tx_pulse", self._faux_tx)):
            p = mock.patch.object(cible, nom, valeur)
            p.start()
            self.addCleanup(p.stop)
        self.trains = []

    def _faux_tx(self, _puce, broche, on, off, _offset=0, cycles=0):
        if on or off:
            self.trains.append((broche, cycles))
        return 1

    def jouer(self, module, reponses):
        sortie = []
        it = iter(reponses)

        def entree(*_a):
            try:
                return next(it)
            except StopIteration:
                raise EOFError() from None
        with mock.patch.object(builtins, "input", entree), \
                mock.patch.object(builtins, "print", lambda *a, **_k: sortie.append(" ".join(map(str, a)))), \
                mock.patch.dict("os.environ", {"VITIS_LANCEUR": "1"}):
            module.main(["--simulation"])
        return "\n".join(sortie)

    def pas_sur(self, broche):
        return [n for b, n in self.trains if b == broche]


class TestBanc(_BaseBanc):
    def test_driver_par_fonction(self):
        banc = self.bm.Banc(True)
        self.assertEqual(banc.numero_driver(banc.T), 2)
        self.assertEqual(banc.numero_driver(banc.R), 1)
        self.assertEqual(self.bm.nom_driver(2), "driver 2 (translation)")
        g = self.bm.galets_config()
        self.assertEqual(g[cfg.CAPTEUR_ORIGINE], (0x26, "B", 3, "NF"))
        self.assertEqual(g[cfg.CAPTEUR_COUPE], (0x26, "B", 2, "NF"))

    def test_profil_pas_exact(self):
        for pas in (1, 7, 100, 5000, 40000):
            self.assertEqual(len(self.bm.profil_pas(17.8, 4267, 0.5, pas)), pas)

    def test_deplacer_mm_envoie_le_bon_nombre_de_pas(self):
        banc = self.bm.Banc(True)
        banc.ouvrir()
        self.addCleanup(banc.fermer)
        mv = banc.deplacer_mm(0, 10.0, 1.0)
        self.assertEqual(mv.pas_demandes, round(10 * 6400 / 8.0))
        self.assertEqual(sum(self.pas_sur(27)), mv.pas_demandes)     # PUL du driver 2
        self.assertEqual(self.pas_sur(17), [])                       # rotation intacte
        self.assertEqual(mv.galet, "")

    def test_galet_arrete_la_translation(self):
        banc = self.bm.Banc(True)
        banc.ouvrir()
        self.addCleanup(banc.fermer)
        n = {"k": 0}

        def galets(_g):
            n["k"] += 1
            return [] if n["k"] < 2 else [cfg.CAPTEUR_COUPE]
        banc.m.galets_actionnes = galets
        with mock.patch.object(self.bm, "emettre_tx_pulse",
                               lambda _m, _b, _s, _l, stop: stop.wait(1.0)):
            mv = banc.deplacer_mm(0, 5.0, 1.0)
        self.assertEqual(mv.galet, cfg.CAPTEUR_COUPE)
        self.assertTrue(mv.interrompu)


class TestEssai01SensVitesse(_BaseBanc):
    def test_translation_sens_et_vitesses(self):
        e1 = importlib.import_module("essai_01_sens_vitesse")
        t = self.jouer(e1, ["t", "40", "", "e", "", "o", "", "s", "f"])
        self.assertIn("DIR = 0 ÉLOIGNE du galet d'origine", t)
        self.assertIn("DIR_SENS_POSITIF[AXE_TRANSLATION] = 0", t)
        self.assertIn("FREQUENCE_PAS_MAX_SPS = 640", t)             # 80 % de 800 (1 mm/s, 8 mm/tr)
        # 1/4 tour aller-retour, puis 2 vitesses x 20 mm aller-retour à 800 pas/mm
        self.assertEqual(sum(self.pas_sur(27)), 2 * 1600 + 2 * 2 * 16000)
        self.assertIn('METHODE_IMPULSIONS = "train"', t)
        self.assertEqual(set(self.pas_sur(17)), set())

    def test_rotation_sur_le_driver_1(self):
        e1 = importlib.import_module("essai_01_sens_vitesse")
        t = self.jouer(e1, ["r", "", "a", "", "o", "f"])
        self.assertIn("rotation (driver 1) : DIR = 0 = antihoraire", t)
        self.assertEqual(self.pas_sur(27), [])
        self.assertEqual(sum(self.pas_sur(17)), 2 * 1600 + 2 * 2 * 6400)   # 90° aller-retour, 2 tours aller-retour

    def test_place_trop_courte(self):
        e1 = importlib.import_module("essai_01_sens_vitesse")
        t = self.jouer(e1, ["t", "3"])
        self.assertIn("place trop courte", t)
        self.assertEqual(self.trains, [])


class TestEssai02Precision(_BaseBanc):
    def test_distance_sens_vitesse_mesure(self):
        e2 = importlib.import_module("essai_02_precision_mm")
        with mock.patch.object(e2.bm.Banc, "galets_actionnes", side_effect=AssertionError("galets lus")):
            t = self.jouer(e2, ["20", "2", "20.03", "-5", "", "4.99", "f"])
        self.assertIn("+20 mm à 2 mm/s : 16000 pas à 1600 pas/s", t)
        self.assertIn("-5 mm à 2 mm/s : 4000 pas", t)
        self.assertIn("mesuré 20.030 mm, écart +30 µm", t)
        self.assertIn("écart proportionnel : +0.27 %", t)
        self.assertIn("PAS_VIS_MM = 8.0213", t)
        self.assertEqual(sum(self.pas_sur(27)), 16000 + 4000)

    def test_mouvement_non_mesure(self):
        e2 = importlib.import_module("essai_02_precision_mm")
        t = self.jouer(e2, ["", "", "", "f"])
        self.assertIn("+10 mm à 1 mm/s : 8000 pas", t)
        self.assertIn("aucune mesure", t)

    def test_mode_tours(self):
        e2 = importlib.import_module("essai_02_precision_mm")
        t = self.jouer(e2, ["3t", "1", "3", "", "-2t", "", "8", "", "-5t", "", "5", "37.5", "f"])
        self.assertIn("+3 tours (= +24 mm théoriques) à 1 mm/s : 19200 pas à 800 pas/s", t)
        self.assertIn("-2 tours à 1 mm/s (800 pas/s) : 8 tours comptés (x 4.00)", t)
        self.assertIn("Avance mesurée : 7.500 mm par tour moteur", t)
        self.assertEqual(sum(self.pas_sur(27)), 19200 + 12800 + 32000)

    def test_droite(self):
        e2 = importlib.import_module("essai_02_precision_mm")
        a, b = e2.droite([(1, 1.1), (2, 2.1), (4, 4.1)])
        self.assertAlmostEqual(a, 1.0)
        self.assertAlmostEqual(b, 0.1)
