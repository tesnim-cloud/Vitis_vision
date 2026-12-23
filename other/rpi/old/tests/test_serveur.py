# -*- coding: utf-8 -*-
"""Tests de bout en bout : serveur.py + client_pc/vitis_client.py sur un vrai
socket local (127.0.0.1, port libre), exécuteur sur faux matériel.
HELLO, E05, E06, PING, un seul client, ordres bloquants, ARRET depuis un autre
fil, chien de garde (E24), reconnexion avec la même session et id renvoyé.
Tâche N8 (11/12/2026). Réglages FICTIFS de test_axes.py.
"""

import json
import logging
import socket
import sys
import threading
import time
import unittest
from unittest import mock

import _commun
from test_axes import REGLAGES_TEST
from vitis_rpi import config as cfg
from vitis_rpi.executeur import Executeur
from vitis_rpi.serveur import Serveur, ecart_heure_s
from vitis_rpi.simulation import CablageSimule, MaterielSimule

sys.path.insert(0, str(_commun.RACINE_RPI / "client_pc"))
import vitis_client as vc  # noqa: E402

_MUET = logging.NullHandler()


def setUpModule():
    journal = logging.getLogger("vitis_rpi")
    journal.addHandler(_MUET)
    journal.propagate = False


def tearDownModule():
    journal = logging.getLogger("vitis_rpi")
    journal.removeHandler(_MUET)
    journal.propagate = True


class SocketBrut:
    """Client minimal ligne par ligne, pour les cas que le module client évite."""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.fichier = self.sock.makefile("rb")

    def envoyer(self, message):
        donnees = message if isinstance(message, bytes) else (json.dumps(message) + "\n").encode()
        self.sock.sendall(donnees)

    def lire(self):
        ligne = self.fichier.readline()
        return json.loads(ligne) if ligne else None

    def lire_type(self, *types):
        while True:
            m = self.lire()
            if m is None or m["type"] in types:
                return m

    def fermer(self):
        self.fichier.close()
        self.sock.close()


class BaseServeur(unittest.TestCase):

    def setUp(self):
        self._patch = mock.patch.multiple(cfg, **dict(REGLAGES_TEST, CHIEN_DE_GARDE_S=2.0))   # > PERIODE_PING_S du client (1 s)
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self.mat = MaterielSimule(CablageSimule(course_mm=30.0, position_intermediaire_mm=15.0,
                                                position_initiale_mm=10.0))
        self.mat.ouvrir()
        self.addCleanup(self.mat.fermer)
        self.ex = Executeur(self.mat, enregistrer_etat=lambda _e: None)
        self.ex.demarrer()
        self.addCleanup(self.ex.arreter)
        self.serveur = Serveur(self.ex, adresse="127.0.0.1", port=0)
        self.serveur.demarrer()
        self.addCleanup(self.serveur.arreter)
        self.port = self.serveur.port

    def client(self, **options):
        c = vc.ClientRPi("127.0.0.1", self.port, **options)
        c.connecter()
        self.addCleanup(c.fermer)
        return c


class TestTransport(BaseServeur):

    def test_ordre_avant_hello(self):
        s = SocketBrut(self.port)
        self.addCleanup(s.fermer)
        s.envoyer({"type": "ORDRE", "id": 1, "ordre": 0})
        self.assertEqual(s.lire()["code"], "E05")
        s.envoyer({"type": "PING"})
        self.assertEqual(s.lire()["type"], "PONG")

    def test_version_differente(self):
        s = SocketBrut(self.port)
        self.addCleanup(s.fermer)
        s.envoyer({"type": "HELLO", "version": 99, "session": "x", "heure_pc": None})
        self.assertEqual(s.lire()["code"], "E06")
        self.assertIsNone(s.lire())                         # connexion fermée par la RPi
        with self.assertRaises(vc.ErreurRPi) as ctx:
            with mock.patch.object(vc, "VERSION_PROTOCOLE", 2):
                vc.ClientRPi("127.0.0.1", self.port).connecter()
        self.assertEqual(ctx.exception.code, "E06")

    def test_json_invalide(self):
        s = SocketBrut(self.port)
        self.addCleanup(s.fermer)
        s.envoyer({"type": "HELLO", "version": 1, "session": "S", "heure_pc": None})
        self.assertEqual(s.lire()["type"], "HELLO")
        s.envoyer(b"{pas du json\n")
        self.assertEqual(s.lire_type("ERR")["code"], "E01")
        s.envoyer({"type": "INCONNU"})
        self.assertEqual(s.lire_type("ERR")["code"], "E01")

    def test_un_seul_client(self):
        self.client()
        s = SocketBrut(self.port)
        self.addCleanup(s.fermer)
        m = s.lire()
        self.assertEqual((m["type"], m["code"]), ("ERR", "E04"))
        self.assertIsNone(s.lire())

    def test_hello_et_heure(self):
        c = self.client()
        self.assertEqual(c.dernier_etat["mode"], "PRET")
        self.assertEqual(self.ex.heure_source, "pc")
        self.assertIsNotNone(ecart_heure_s("2026-12-14T09:30:00+01:00"))
        self.assertIsNone(ecart_heure_s("hier"))


class TestOrdresBoutEnBout(BaseServeur):

    def test_cycle_court(self):
        c = self.client()
        self.assertAlmostEqual(c.origine()["position_mm"], cfg.MARGE_LIMITE_LOGICIELLE_MM, places=2)
        self.assertEqual(c.mandrin_serrer(0.02)["mandrin"], "serre")
        self.assertAlmostEqual(c.translation_abs(12.0, stabilisation_s=0)["position_mm"], 12.0, places=2)
        self.assertAlmostEqual(c.rotation_rel(30.0, stabilisation_s=0)["angle_deg"], 30.0)
        self.assertEqual(c.coupe(0, 0.02, 0)["lame"], "haute")
        self.assertEqual(c.mandrin_desserrer(0.02)["mandrin"], "desserre")
        with self.assertRaises(vc.ErreurRPi) as ctx:
            c.translation_abs(100.0)
        self.assertEqual(ctx.exception.code, "E11")
        self.assertEqual(ctx.exception.etat["mode"], "PRET")
        self.assertEqual(c.etat()["mode"], "PRET")

    def test_arret_depuis_un_autre_fil(self):
        c = self.client()
        erreurs = []

        def tourner():
            try:
                c.rotation_rel(720.0)
            except vc.ErreurRPi as e:
                erreurs.append(e)
        fil = threading.Thread(target=tourner)
        fil.start()
        time.sleep(0.3)
        c.arret()
        fil.join(5)
        self.assertEqual(erreurs[0].code, "E23")
        self.assertEqual(c.etat()["mode"], "PRET")

    def test_ping_garde_la_liaison(self):
        c = self.client()
        time.sleep(1.5 * cfg.CHIEN_DE_GARDE_S)               # rien que des PING automatiques
        self.assertEqual(c.etat()["mode"], "PRET")

    def test_chien_de_garde_et_reconnexion(self):
        c = self.client()
        id_rot = 1
        resultat = []

        def tourner():
            try:
                c.envoyer_ordre(vc.ROTATION_REL, {"angle_deg": 720.0}, id_ordre=id_rot)
            except (vc.ErreurRPi, vc.LiaisonPerdue) as e:
                resultat.append(e)
        fil = threading.Thread(target=tourner)
        fil.start()
        time.sleep(0.2)
        # Le PC se tait (ni ordre ni PING) : simulé en coupant le fil de PING.
        c._stop.set()
        fil.join(5)
        self.assertTrue(resultat)
        fin = time.monotonic() + 5
        while self.ex.mode != "DEFAUT" and time.monotonic() < fin:
            time.sleep(0.05)
        self.assertEqual(self.ex.mode, "DEFAUT")
        self.assertIn("E24", [d["code"] for d in self.ex.defauts])
        # Reconnexion, même session : l'ordre 1 renvoyé n'est pas refait.
        c.fermer()
        c.connecter()
        pas = self.mat.pas_rotation
        with self.assertRaises(vc.ErreurRPi) as ctx:
            c.envoyer_ordre(vc.ROTATION_REL, {"angle_deg": 720.0}, id_ordre=id_rot)
        self.assertEqual(ctx.exception.code, "E24")              # réponse enregistrée
        self.assertEqual(self.mat.pas_rotation, pas)
        c.acquitter()
        self.assertEqual(c.etat()["mode"], "PRET")

    def test_evenements(self):
        c = self.client()
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, True)
        evt = c.evenements.get(timeout=3)
        self.assertEqual((evt["code"], evt["detail"]["capteur"]), ("CAPTEUR", cfg.CAPTEUR_INTERMEDIAIRE))
        self.assertTrue(c.dernier_etat["capteurs"][cfg.CAPTEUR_INTERMEDIAIRE])


if __name__ == "__main__":
    unittest.main()
