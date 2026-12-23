# -*- coding: utf-8 -*-
"""Tests de executeur.py : ordres 0 à 10, vérifications avant ACK, un ordre à la
fois, ARRET prioritaire, id déjà reçu, défauts et ACQUITTER, chien de garde,
puissance, enregistrement en base. Sur faux matériel. Tâche N7 (11/12/2026).

Réglages FICTIFS de test_axes.py (100 pas/mm, course 30 mm) : ils ne valent
que pour les tests.
"""

import logging
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from test_axes import REGLAGES_TEST
from vitis_rpi import base
from vitis_rpi import config as cfg
from vitis_rpi import executeur as ex
from vitis_rpi.simulation import CablageSimule, MaterielSimule

_MUET = logging.NullHandler()


def setUpModule():
    journal = logging.getLogger("vitis_rpi")
    journal.addHandler(_MUET)
    journal.propagate = False


def tearDownModule():
    journal = logging.getLogger("vitis_rpi")
    journal.removeHandler(_MUET)
    journal.propagate = True


class Boite:
    """Messages envoyés par l'exécuteur, avec attente."""

    def __init__(self):
        self.messages = []
        self._cond = threading.Condition()

    def envoyer(self, message):
        with self._cond:
            self.messages.append(message)
            self._cond.notify_all()

    def attendre(self, predicat, delai=10.0):
        fin = time.monotonic() + delai
        with self._cond:
            while True:
                for m in self.messages:
                    if predicat(m):
                        return m
                reste = fin - time.monotonic()
                if reste <= 0:
                    raise AssertionError(f"message attendu absent ; reçus : "
                                         f"{[(m.get('type'), m.get('id'), m.get('code')) for m in self.messages]}")
                self._cond.wait(reste)

    def final(self, id_ordre, delai=10.0):
        return self.attendre(lambda m: m.get("id") == id_ordre and m["type"] in ("DONE", "ERR"), delai)

    def de_type(self, type_, id_ordre=None):
        return [m for m in self.messages if m["type"] == type_ and (id_ordre is None or m.get("id") == id_ordre)]


class BaseExecuteur(unittest.TestCase):
    km1 = False
    avec_base = False

    def setUp(self):
        reglages = dict(REGLAGES_TEST, KM1_CONTACT_PRESENT=self.km1)
        self._patch = mock.patch.multiple(cfg, **reglages)
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self.mat = MaterielSimule(CablageSimule(km1_present=self.km1, course_mm=30.0,
                                                position_intermediaire_mm=15.0, position_initiale_mm=10.0))
        self.mat.ouvrir()
        self.addCleanup(self.mat.fermer)
        self.boite = Boite()
        self.base = None
        if self.avec_base:
            dossier = tempfile.TemporaryDirectory()
            self.addCleanup(dossier.cleanup)
            self.base = base.Base(Path(dossier.name) / "test.db")
            self.base.ouvrir()
            self.addCleanup(self.base.fermer)
        self.ex = ex.Executeur(self.mat, self.boite.envoyer, base=self.base,
                               enregistrer_etat=lambda _e: None)
        self.ex.nouvelle_session("S1")
        self.ex.demarrer()
        self.addCleanup(self.ex.arreter)
        self._id = 0

    def ordre(self, numero, attendre=True, id_ordre=None, **params):
        if id_ordre is None:
            self._id += 1
            id_ordre = self._id
        self.ex.soumettre({"type": "ORDRE", "id": id_ordre, "ordre": numero, "params": params}, "S1")
        return self.boite.final(id_ordre) if attendre else id_ordre

    def origine(self):
        r = self.ordre(ex.ORIGINE)
        self.assertEqual(r["type"], "DONE", r)
        return r


class TestOrdres(BaseExecuteur):
    avec_base = True

    def test_etat(self):
        r = self.ordre(ex.ETAT)
        self.assertEqual(r["type"], "DONE")
        etat = r["resultat"]
        for champ in ("mode", "puissance", "origine_faite", "position_mm", "position_douteuse", "course_mm",
                      "angle_deg", "mandrin", "lame", "capteurs", "ordre_en_cours", "defauts",
                      "heure_rpi", "heure_source"):
            self.assertIn(champ, etat)
        self.assertEqual(etat["mode"], ex.PRET)
        self.assertIsNone(etat["puissance"])
        self.assertFalse(etat["origine_faite"])
        self.assertEqual(self.boite.de_type("ACK"), [])          # pas d'ACK pour ETAT

    def test_format(self):
        cas = [
            ("texte", "E01"),
            ({"type": "ORDRE", "id": "a", "ordre": 0}, "E01"),
            ({"type": "ORDRE", "id": True, "ordre": 0}, "E01"),
            ({"type": "ORDRE", "id": 50, "ordre": 11}, "E02"),
            ({"type": "ORDRE", "id": 51, "ordre": 2, "params": {"position_mm": 5, "x": 1}}, "E03"),
            ({"type": "ORDRE", "id": 52, "ordre": 2, "params": {}}, "E03"),
            ({"type": "ORDRE", "id": 53, "ordre": 4, "params": []}, "E03"),
        ]
        for message, code in cas:
            with self.subTest(message=message):
                n = len(self.boite.messages)
                self.ex.soumettre(message, "S1")
                self.assertEqual(self.boite.messages[n]["type"], "ERR")
                self.assertEqual(self.boite.messages[n]["code"], code)
        self.assertEqual(self.ex.mode, ex.PRET)

    def test_translation_sans_origine(self):
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=10.0)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E10"))
        self.assertEqual(self.boite.de_type("ACK", r["id"]), [])  # refus sans ACK
        self.assertEqual(self.ex.mode, ex.PRET)                    # un refus n'est pas un défaut

    def test_origine_puis_translations(self):
        r = self.origine()
        ack = self.boite.de_type("ACK", r["id"])[0]
        self.assertGreater(ack["duree_max_s"], 0)
        self.assertAlmostEqual(r["resultat"]["position_mm"], cfg.MARGE_LIMITE_LOGICIELLE_MM, places=2)
        self.assertEqual(r["resultat"]["course_mm"], 30.0)
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=12.0, stabilisation_s=0.0)
        self.assertEqual(r["type"], "DONE", r)
        self.assertAlmostEqual(r["resultat"]["position_mm"], 12.0, places=2)
        # Chariot simulé : zéro fixé quelques pas après le galet (lectures de confirmation).
        self.assertAlmostEqual(self.mat.position_mm(), 12.0, delta=0.05)
        ack = self.boite.de_type("ACK", r["id"])[0]
        self.assertEqual(ack["params"]["vitesse_mm_s"], cfg.VITESSE_TRANSLATION_DEFAUT_MM_S)
        r = self.ordre(ex.TRANSLATION_REL, distance_mm=-2.0, stabilisation_s=0.0)
        self.assertAlmostEqual(r["resultat"]["position_mm"], 10.0, places=2)
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=40.0)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E11"))
        self.assertEqual(r["etat"]["mode"], ex.PRET)
        # Base : chaque ordre enregistré avec sa réponse.
        enreg = self.base.retrouver_ordre("S1", 2)
        self.assertEqual(enreg["statut"], base.STATUT_DONE)
        self.assertIsNotNone(enreg["ack"])
        self.assertAlmostEqual(enreg["position_fin"], 12.0, places=2)

    def test_stabilisation(self):
        self.origine()
        t0 = time.monotonic()
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0, stabilisation_s=0.3)
        self.assertEqual(r["type"], "DONE", r)
        self.assertGreaterEqual(time.monotonic() - t0, 0.3)
        self.assertAlmostEqual(r["resultat"]["angle_deg"], 10.0)
        r = self.ordre(ex.ROTATION_REL, angle_deg=1.0, stabilisation_s=-1)
        self.assertEqual(r["code"], "E03")

    def test_id_deja_recu(self):
        r1 = self.ordre(ex.ROTATION_REL, angle_deg=30.0, stabilisation_s=0.0)
        pas = self.mat.pas_rotation
        n = len(self.boite.messages)
        self.ex.soumettre({"type": "ORDRE", "id": r1["id"], "ordre": ex.ROTATION_REL,
                           "params": {"angle_deg": 30.0}}, "S1")
        self.assertEqual(self.boite.messages[n], r1)        # même réponse, pas refait
        time.sleep(0.1)
        self.assertEqual(self.mat.pas_rotation, pas)
        # Même id dans une autre session : un autre ordre.
        self.ex.soumettre({"type": "ORDRE", "id": r1["id"], "ordre": ex.ETAT}, "S2")
        self.assertEqual(self.boite.messages[-1]["type"], "DONE")

    def test_occupe_etat_et_arret(self):
        self.origine()
        id_rot = self.ordre(ex.ROTATION_REL, attendre=False, angle_deg=720.0)
        self.boite.attendre(lambda m: m["type"] == "ACK" and m["id"] == id_rot)
        time.sleep(0.1)
        r = self.ordre(ex.ZERO_ROTATION)
        self.assertEqual(r["code"], "E04")
        r = self.ordre(ex.ETAT)
        self.assertEqual(r["resultat"]["mode"], ex.OCCUPE)
        self.assertEqual(r["resultat"]["ordre_en_cours"]["id"], id_rot)
        r = self.ordre(ex.ARRET)
        self.assertEqual(r["type"], "DONE")
        r = self.boite.final(id_rot)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E23"))
        self.assertEqual(r["etat"]["mode"], ex.PRET)          # ARRET : pas de défaut
        self.assertTrue(r["etat"]["origine_faite"])
        self.assertLess(abs(r["etat"]["angle_deg"]), 720.0)
        # L'ordre suivant repart normalement (drapeau d'arrêt remis à zéro).
        r = self.ordre(ex.ZERO_ROTATION)
        self.assertEqual(r["type"], "DONE")
        self.assertEqual(r["etat"]["angle_deg"], 0.0)

    def test_progression(self):
        id_rot = self.ordre(ex.ROTATION_REL, angle_deg=360.0, stabilisation_s=0.0)["id"]
        evts = [m for m in self.boite.de_type("EVT") if m["code"] == "PROGRESSION"]
        self.assertTrue(evts, id_rot)
        self.assertEqual(evts[0]["detail"]["axe"], cfg.AXE_ROTATION)

    def test_mandrin_et_coupe(self):
        r = self.ordre(ex.COUPE, duree_coupe_s=0.02)
        self.assertEqual(r["code"], "E13")
        r = self.ordre(ex.MANDRIN_SERRER, duree_s=0.02)
        self.assertEqual((r["type"], r["resultat"]["mandrin"]), ("DONE", "serre"))
        r = self.ordre(ex.COUPE, attente_avant_s=0, duree_coupe_s=0.02, attente_apres_s=0)
        self.assertEqual((r["type"], r["resultat"]["lame"]), ("DONE", "haute"), r)
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_COUPE))
        ack = self.boite.de_type("ACK", r["id"])[0]
        self.assertEqual(ack["params"], {"attente_avant_s": 0.0, "duree_coupe_s": 0.02, "attente_apres_s": 0.0})
        r = self.ordre(ex.MANDRIN_DESSERRER, duree_s=0.02)
        self.assertEqual(r["etat"]["mandrin"], "desserre")

    def test_base_indisponible(self):
        self.base.fermer()
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0)
        self.assertEqual(r["code"], "E31")
        r = self.ordre(ex.ETAT)                                  # ETAT toujours servi
        self.assertEqual(r["type"], "DONE")


class TestDefauts(BaseExecuteur):

    def test_chien_de_garde_et_acquitter(self):
        id_rot = self.ordre(ex.ROTATION_REL, attendre=False, angle_deg=720.0)
        self.boite.attendre(lambda m: m["type"] == "ACK" and m["id"] == id_rot)
        self.ex.liaison_perdue()
        r = self.boite.final(id_rot)
        self.assertEqual(r["code"], "E24")
        self.assertEqual(self.ex.mode, ex.DEFAUT)
        self.assertTrue(any(m["type"] == "EVT" and m["code"] == "DEFAUT" and m["detail"]["code"] == "E24"
                            for m in self.boite.messages))
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0)
        self.assertEqual(r["code"], "E14")
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["code"], "E24")                       # liaison pas rétablie
        self.assertEqual(self.ex.mode, ex.DEFAUT)
        self.ex.nouvelle_session("S1")
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["type"], "DONE", r)
        self.assertEqual(r["etat"]["mode"], ex.PRET)
        self.assertEqual(r["etat"]["defauts"], [])

    def test_defaut_d_axe(self):
        self.origine()
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, True)           # galet de fin collé devant
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=20.0)
        self.assertEqual(r["code"], "E20")
        self.assertEqual(r["etat"]["mode"], ex.DEFAUT)
        self.assertFalse(r["etat"]["origine_faite"])
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, None)
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["type"], "DONE", r)
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=5.0)
        self.assertEqual(r["code"], "E10")                       # origine à refaire

    def test_deux_fins_de_course_au_repos(self):
        self.mat.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, True)
        self.boite.attendre(lambda m: m["type"] == "EVT" and m["code"] == "DEFAUT")
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["code"], "E22")
        self.mat.forcer_capteur(cfg.CAPTEUR_ORIGINE, None)
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, None)
        self.boite.attendre(lambda m: m["type"] == "EVT" and m["code"] == "CAPTEUR"
                            and m["detail"]["capteur"] == cfg.CAPTEUR_FIN and not m["detail"]["actionne"])
        time.sleep(0.05)
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["type"], "DONE", r)

    def test_bus_en_panne(self):
        self.mat.panne_i2c = True
        self.boite.attendre(lambda m: m["type"] == "EVT" and m["code"] == "DEFAUT"
                            and m["detail"]["code"] == "E30")
        self.assertEqual(self.ex.mode, ex.DEFAUT)
        self.mat.panne_i2c = False
        time.sleep(0.05)
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["type"], "DONE", r)


class TestPuissance(BaseExecuteur):
    km1 = True

    def test_coupure_pendant_un_mouvement(self):
        self.origine()
        r = self.ordre(ex.MANDRIN_SERRER, duree_s=0.02)
        self.assertEqual(r["type"], "DONE")
        id_rot = self.ordre(ex.ROTATION_REL, attendre=False, angle_deg=720.0)
        self.boite.attendre(lambda m: m["type"] == "ACK" and m["id"] == id_rot)
        time.sleep(0.1)
        self.mat.mettre_puissance(False)
        r = self.boite.final(id_rot)
        self.assertEqual(r["code"], "E12")
        self.assertEqual(r["etat"]["mode"], ex.DEFAUT)
        self.assertFalse(r["etat"]["puissance"])
        self.assertFalse(r["etat"]["origine_faite"])
        self.assertEqual(r["etat"]["mandrin"], "desserre")
        self.assertEqual(self.mat.relais_alimentes(), [])
        self.assertTrue(any(m["type"] == "EVT" and m["code"] == "PUISSANCE" for m in self.boite.messages))
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["code"], "E12")
        self.mat.mettre_puissance(True)
        self.boite.attendre(lambda m: m["type"] == "EVT" and m["code"] == "PUISSANCE"
                            and m["detail"]["presente"])
        r = self.ordre(ex.ACQUITTER)
        self.assertEqual(r["type"], "DONE", r)
        r = self.ordre(ex.TRANSLATION_ABS, position_mm=5.0)
        self.assertEqual(r["code"], "E10")

    def test_serrer_refuse_sans_puissance(self):
        self.mat.mettre_puissance(False)
        self.boite.attendre(lambda m: m["type"] == "EVT" and m["code"] == "PUISSANCE")
        r = self.ordre(ex.MANDRIN_SERRER)
        self.assertEqual(r["code"], "E14")                       # déjà en défaut E12


if __name__ == "__main__":
    unittest.main()
