# -*- coding: utf-8 -*-
"""Tests du programme de la RPi bâti sur le fichier de Tesnim (D 14/12/2026) :
contrat (noms, fonctions), réglages de config.py imposés, matériel (galets, arrêt,
EV, état sûr), et un cycle complet de bout en bout sur faux matériel."""

import _commun  # noqa: F401
import inspect
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from vitis_rpi import config as cfg
from vitis_rpi import journal
from vitis_rpi import main as programme
from vitis_rpi import reglages_tesnim as rt
from vitis_rpi.materiel_tesnim import FONCTIONS_DU_CONTRAT, MaterielVitis
from vitis_rpi.simulation import REGLAGES_SIMULATEUR, CablageSimule, MaterielSimule, appliquer_reglages_simulateur

sys.path.insert(0, str(_commun.RACINE_RPI / "client_pc"))
import vitis_client as vc  # noqa: E402

SOURCE_TESNIM = _commun.RACINE_RPI.parent / "machine" / "vision_machine_ihm" / "rpi_serveur_julien.py"


def config_isolee():
    """config.py remis tel quel après le test (la simulation remplace des valeurs)."""
    noms = list(REGLAGES_SIMULATEUR) + ["KM1_CONTACT_PRESENT"]
    return mock.patch.multiple(cfg, **{n: getattr(cfg, n) for n in noms})


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Contrat(unittest.TestCase):
    def test_copie_et_source(self):
        if not SOURCE_TESNIM.is_file():
            self.skipTest("fichier de Tesnim absent de machine/")
        if SOURCE_TESNIM.read_bytes() != rt.FICHIER_TESNIM.read_bytes():
            self.skipTest("NOUVELLE VERSION du fichier de Tesnim dans machine/ : copier dans rpi/tesnim/")

    def test_memes_fonctions_et_parametres(self):
        tesnim = rt.charger()
        for nom in FONCTIONS_DU_CONTRAT:
            attendu = list(inspect.signature(getattr(tesnim.Materiel, nom)).parameters)
            fourni = list(inspect.signature(getattr(MaterielVitis, nom)).parameters)
            self.assertEqual(attendu, fourni, nom)

    def test_reglages_de_config_imposes(self):
        tesnim = rt.charger()
        with tempfile.TemporaryDirectory() as d:
            anciens = rt.appliquer(tesnim, Path(d) / "e.json", Path(d) / "o.csv")
        self.assertEqual(anciens["PAS_PAR_MM"], 1066.67)        # valeur de Tesnim (1600 pas/tr)
        self.assertAlmostEqual(tesnim.PAS_PAR_MM, cfg.pas_par_mm())
        self.assertAlmostEqual(tesnim.VITESSE_MAX_MM_S, max(cfg.vitesse_max_mm_s(), 1.0))
        self.assertEqual(tesnim.DEFAUTS[7]["duree_coupe_s"], cfg.TEMPS_COUPE_S)
        self.assertEqual(tesnim.DEFAUTS[1]["vitesse_mm_s"], cfg.VITESSE_ORIGINE_RAPIDE_MM_S)
        self.assertEqual(tesnim.COURSE_MAX_MM, rt.course_mm())

    def test_sans_course_translations_refusees_origine_permise(self):
        tesnim = rt.charger()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cfg, "COURSE_NOMINALE_MM", None):
            rt.appliquer(tesnim, Path(d) / "e.json", Path(d) / "o.csv")
            service = tesnim.Service(MaterielVitis(MaterielSimule()), lambda code, detail: None)
            service.etat.update(mode="PRET", origine_faite=True, position_mm=10.0, puissance=None)
            for n, p in ((2, {"position_mm": 20.0}), (3, {"distance_mm": 1.0})):
                with self.assertRaises(tesnim.ErreurOrdre) as ctx:
                    service.verifier(n, p)
                self.assertEqual(ctx.exception.code, "E11")
            service.verifier(1, {})                       # origine permise
            service.verifier(4, {"angle_deg": 10.0})      # rotation permise
        with mock.patch.object(cfg, "COURSE_NOMINALE_MM", 300.0):
            service.verifier(2, {"position_mm": 20.0})    # course connue : permise
            with self.assertRaises(tesnim.ErreurOrdre) as ctx:
                service.verifier(2, {"position_mm": 20.0, "vitesse_mm_s": cfg.vitesse_max_mm_s() * 1.5})
            self.assertEqual(ctx.exception.code, "E03")   # au-delà du plafond des impulsions

    def test_ordres_sans_vitesse_acceptes_avec_les_vrais_reglages(self):
        # Sa borne VITESSE_MAX_MM_S sous 1 refusait 4, 5, 6, 7, 10 (défaut 1 mm/s, relevé le 14/12).
        tesnim = rt.charger()
        with tempfile.TemporaryDirectory() as d:
            rt.appliquer(tesnim, Path(d) / "e.json", Path(d) / "o.csv")
        service = tesnim.Service(MaterielVitis(MaterielSimule()), lambda code, detail: None)
        service.etat.update(mode="PRET", mandrin="serre")
        for n, p in ((4, {"angle_deg": 10.0}), (5, {}), (6, {}), (7, {}), (10, {})):
            service.verifier(n, p)

    def test_nom_disparu_refuse(self):
        tesnim = rt.charger()
        del tesnim.JEU_MM
        with self.assertRaises(rt.ErreurContrat):
            rt.appliquer(tesnim, Path("e.json"), Path("o.csv"))

    def test_fonction_nouvelle_refusee(self):
        tesnim = rt.charger()
        tesnim.Materiel.lire_camera = lambda self: None
        with self.assertRaises(rt.ErreurContrat) as ctx:
            rt.verifier_contrat(tesnim)
        self.assertIn("lire_camera", str(ctx.exception))

    def test_version_differente_refusee(self):
        tesnim = rt.charger()
        tesnim.VERSION = 2
        with self.assertRaises(rt.ErreurContrat):
            rt.verifier_contrat(tesnim)

    def test_verifier_lit_le_fichier(self):
        with mock.patch("builtins.print"):
            self.assertEqual(programme.main(["--verifier"]), 0)
        with mock.patch.object(rt, "FICHIER_TESNIM", Path("absent.py")), mock.patch("builtins.print"):
            self.assertEqual(programme.main(["--verifier"]), 2)


class Materiel(unittest.TestCase):
    def setUp(self):
        patch = config_isolee()
        patch.start()
        self.addCleanup(patch.stop)
        appliquer_reglages_simulateur()

    def materiel(self, **geometrie):
        pcb = MaterielSimule(CablageSimule(course_mm=300.0, **geometrie))
        m = MaterielVitis(pcb)
        m.demarrer()
        self.addCleanup(m.fermer)
        return m, pcb

    def test_arret_sur_galet_de_fin(self):
        m, pcb = self.materiel(position_initiale_mm=290.0)
        faits = m.impulsions("translation", 3000, True, 2000.0, threading.Event(), lambda p: None)
        self.assertLess(faits, 3000)
        self.assertTrue(m.lire_capteurs()["fdc_fin"])
        self.assertFalse(pcb.sortie_de_course)

    def test_deja_sur_le_galet_aucun_pas(self):
        m, pcb = self.materiel(position_initiale_mm=0.0)
        self.assertEqual(m.impulsions("translation", 100, False, 1000.0, threading.Event(), lambda p: None), 0)
        self.assertGreater(m.impulsions("translation", 100, True, 1000.0, threading.Event(), lambda p: None), 0)

    def test_stop_et_progression(self):
        m, _ = self.materiel()
        stop, vus = threading.Event(), []
        threading.Timer(0.3, stop.set).start()
        faits = m.impulsions("rotation", 100000, True, 2000.0, stop, vus.append)
        self.assertLess(faits, 100000)
        self.assertTrue(vus)

    def test_position_comptee(self):
        m, pcb = self.materiel(position_initiale_mm=50.0)
        faits = m.impulsions("translation", 1000, True, 2000.0, threading.Event(), lambda p: None)
        self.assertEqual(faits, 1000)
        self.assertAlmostEqual(pcb.position_mm(), 60.0, places=2)

    def test_ev_puis_etat_sur(self):
        m, pcb = self.materiel()
        m.electrovanne_mandrin(True)
        m.electrovanne_lame(True)
        self.assertTrue(pcb.ev_alimentee("mandrin") and pcb.ev_alimentee("coupe"))
        m.electrovanne_lame(False)
        self.assertFalse(pcb.ev_alimentee("coupe"))
        self.assertTrue(m.fermer())
        self.assertTrue(pcb.tout_est_sur())

    def test_puissance(self):
        m, _ = self.materiel()
        self.assertIsNone(m.lire_puissance())          # contact de KM1 non câblé


class BoutEnBout(unittest.TestCase):
    """main.py --simulation + client du PC : un cycle complet."""

    def test_cycle(self):
        port = port_libre()
        fin, codes = threading.Event(), []
        with config_isolee(), mock.patch("builtins.print"):
            fil = threading.Thread(target=lambda: codes.append(programme.main(
                ["--simulation", "--port", str(port), "--sans-console"], fin)), daemon=True)
            fil.start()
            try:
                client = None
                for _ in range(50):
                    try:
                        client = vc.ClientRPi("127.0.0.1", port)
                        client.connecter()
                        break
                    except (OSError, vc.LiaisonPerdue):
                        client = None
                        time.sleep(0.1)
                self.assertIsNotNone(client, "pas de connexion au programme simulé")
                try:
                    with self.assertRaises(vc.ErreurRPi) as ctx:
                        client.translation_abs(10.0)          # origine pas faite
                    self.assertEqual(ctx.exception.code, "E10")
                    client.origine()
                    r = client.translation_abs(120.0)
                    self.assertAlmostEqual(r["position_mm"], 120.0)
                    r = client.translation_abs(80.0)          # descente : rattrapage du jeu
                    self.assertAlmostEqual(r["position_mm"], 80.0)
                    client.rotation_rel(90.0)
                    with self.assertRaises(vc.ErreurRPi) as ctx:
                        client.coupe()                        # mandrin desserré
                    self.assertEqual(ctx.exception.code, "E13")
                    client.mandrin_serrer()
                    client.coupe()
                    client.mandrin_desserrer()
                    with self.assertRaises(vc.ErreurRPi) as ctx:
                        client.translation_abs(1000.0)        # hors course
                    self.assertEqual(ctx.exception.code, "E11")
                finally:
                    client.fermer()
            finally:
                fin.set()
                fil.join(10)
        journal.fermer_journal()
        self.assertEqual(codes, [0])


if __name__ == "__main__":
    unittest.main()
