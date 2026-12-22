# -*- coding: utf-8 -*-
"""Tests de main.py : démarrage complet en simulation, HELLO, ETAT, arrêt propre."""

import socket
import sys
import threading
import time
import unittest
from pathlib import Path

import _commun  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client_pc"))

from vitis_client import ClientRPi                 # noqa: E402
from vitis_rpi import main as programme            # noqa: E402


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestMain(unittest.TestCase):
    def test_verifier_config(self):
        self.assertEqual(programme.main(["--verifier"]), programme.SORTIE_OK)

    def test_demarrage_simulation_hello_etat_arret(self):
        port = port_libre()
        fin = threading.Event()
        resultat = {}
        fil = threading.Thread(target=lambda: resultat.setdefault(
            "code", programme.main(["--simulation", "--port", str(port), "--sans-console"], fin=fin)))
        fil.start()
        try:
            client = None
            for _ in range(50):                      # le serveur met un peu de temps à écouter
                try:
                    client = ClientRPi("127.0.0.1", port)
                    client.connecter()
                    break
                except OSError:
                    client = None
                    time.sleep(0.1)
            self.assertIsNotNone(client, "le programme n'écoute pas")
            etat = client.etat()
            self.assertIn(etat["mode"], ("PRET", "DEFAUT"))
            self.assertFalse(etat["origine_faite"])
            client.fermer()
        finally:
            fin.set()
            fil.join(20)
        self.assertFalse(fil.is_alive(), "main ne s'arrête pas")
        self.assertEqual(resultat.get("code"), programme.SORTIE_OK)

    def test_adresse_indisponible(self):
        # 203.0.113.1 (plage de documentation) n'est pas une adresse de ce PC.
        code = programme.main(["--simulation", "--adresse", "203.0.113.1", "--sans-console"])
        self.assertEqual(code, programme.SORTIE_ADRESSE)


if __name__ == "__main__":
    unittest.main()
