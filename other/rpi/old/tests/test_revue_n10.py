# -*- coding: utf-8 -*-
"""Non-régression des constats de la relecture critique N10 (14/12/2026).

1. budget de la recherche d'origine borné quand la position supposée est fiable ;
2. ARRET exécuté même si la base est en panne ou si l'id est déjà reçu ;
3. paramètre absurde (entier géant) : ERR E03, pas de silence ;
5. un ordre n'efface pas un drapeau d'arrêt levé par un défaut ;
6. connexion sans HELLO fermée après DELAI_HELLO_S ;
7. sens du moteur inversé : le galet « derrière » qui s'actionne arrête le mouvement ;
8. vitesse minuscule refusée (durée finie).
Réglages FICTIFS de test_axes.py.
"""

import socket
import time
import unittest
from unittest import mock

import _commun  # noqa: F401
from test_executeur import BaseExecuteur
from vitis_rpi import axes as axes_mod
from vitis_rpi import base
from vitis_rpi import config as cfg
from vitis_rpi import executeur as ex
from vitis_rpi.serveur import Serveur
from vitis_rpi.simulation import CablageSimule, MaterielSimule


class TestArret(BaseExecuteur):
    avec_base = True

    def _rotation_longue(self):
        id_rot = self.ordre(ex.ROTATION_REL, attendre=False, angle_deg=3600.0)
        self.boite.attendre(lambda m: m["type"] == "ACK" and m["id"] == id_rot)
        return id_rot

    def test_arret_base_en_panne(self):
        id_rot = self._rotation_longue()
        with mock.patch.object(self.base, "nouvel_ordre", side_effect=base.ErreurBase("disque plein")):
            self.ordre(ex.ARRET, attendre=False)
        r = self.boite.final(id_rot)
        self.assertEqual(r["type"], "ERR")
        self.assertEqual(r["code"], "E23")

    def test_arret_id_deja_recu(self):
        id_arret = self.ordre(ex.ARRET)["id"]          # premier ARRET, rien en cours
        id_rot = self._rotation_longue()
        self.ordre(ex.ARRET, attendre=False, id_ordre=id_arret)   # renvoyé (même id)
        r = self.boite.final(id_rot)
        self.assertEqual(r["code"], "E23")


class TestParametres(BaseExecuteur):
    def test_entier_geant(self):
        r = self.ordre(ex.ROTATION_REL, angle_deg=10 ** 400)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E03"))
        self.assertNotIn(ex.DEFAUT, (self.ex.mode,))

    def test_vitesse_minuscule(self):
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0, vitesse_deg_s=1e-320)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E03"))


class TestDrapeauDefaut(BaseExecuteur):
    def test_ordre_n_efface_pas_un_defaut_en_cours(self):
        # Drapeau levé par un défaut pas encore enregistré (fil des entrées, E30).
        self.ex.arret_commun.set()
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0)
        self.assertEqual((r["type"], r["code"]), ("ERR", "E14"))
        self.assertTrue(self.ex.arret_commun.is_set())

    def test_liaison_perdue_refuse_puis_acquitter(self):
        self.ex.liaison_perdue("test")
        r = self.ordre(ex.ROTATION_REL, angle_deg=10.0)
        self.assertEqual(r["type"], "ERR")
        self.ex.nouvelle_session("S1")
        self.assertEqual(self.ordre(ex.ACQUITTER)["type"], "DONE")
        self.assertEqual(self.ordre(ex.ROTATION_REL, angle_deg=10.0)["type"], "DONE")


class TestSensInverse(BaseExecuteur):
    def test_galet_derriere_arrete(self):
        self.origine()
        # Le moteur tourne désormais à l'envers : « + » rapproche de l'origine.
        self.mat.cablage.dir_positif[cfg.AXE_TRANSLATION] ^= 1
        r = self.ordre(ex.TRANSLATION_REL, distance_mm=5.0)
        self.assertEqual(r["type"], "ERR")
        self.assertIn(r["code"], ("E22", "E20"))
        self.assertFalse(self.mat.casse if hasattr(self.mat, "casse") else False)


class TestBudgetOrigine(unittest.TestCase):
    def test_budget_borne_si_position_fiable(self):
        from test_axes import REGLAGES_TEST
        with mock.patch.multiple(cfg, **REGLAGES_TEST):
            mat = MaterielSimule(CablageSimule(course_mm=30.0, position_intermediaire_mm=15.0,
                                               position_initiale_mm=10.0))
            mat.ouvrir()
            try:
                bilan = base.BilanDemarrage.__new__(base.BilanDemarrage)
                bilan.fiable, bilan.position_mm = True, 10.0
                for nom in ("intervalle", "raison", "destination_mm"):
                    setattr(bilan, nom, None)
                a = axes_mod.Axes(mat, enregistrer_etat=lambda _e: None, bilan_demarrage=bilan)
                budgets = []
                vrai = a._mouvement

                def espion(axe, sens, profil, budget, mode, echeance):
                    if mode == axes_mod.MODE_CHERCHER and not budgets:
                        budgets.append(budget)
                    return vrai(axe, sens, profil, budget, mode, echeance)
                a._mouvement = espion
                a.origine()
                attendu = round((10.0 + cfg.MARGE_BUDGET_ORIGINE_MM) * cfg.pas_par_mm())
                self.assertEqual(budgets[0], min(attendu, round(cfg.COURSE_MAX_RECHERCHE_MM * cfg.pas_par_mm())))
            finally:
                mat.fermer()


class TestHello(BaseExecuteur):
    def test_connexion_muette_fermee(self):
        with mock.patch.object(cfg, "DELAI_HELLO_S", 0.3):
            serveur = Serveur(self.ex, adresse="127.0.0.1", port=0)
            serveur.demarrer()
            self.addCleanup(serveur.arreter)
            muet = socket.create_connection(("127.0.0.1", serveur.port))
            self.addCleanup(muet.close)
            muet.settimeout(3)
            time.sleep(0.8)
            self.assertEqual(muet.recv(100), b"")       # fermée par la RPi
            autre = socket.create_connection(("127.0.0.1", serveur.port))
            self.addCleanup(autre.close)
            autre.sendall(b'{"type": "HELLO", "version": 1, "session": "S2"}\n')
            autre.settimeout(3)
            self.assertIn(b'"HELLO"', autre.recv(4096))  # la place est libre


if __name__ == "__main__":
    unittest.main()
