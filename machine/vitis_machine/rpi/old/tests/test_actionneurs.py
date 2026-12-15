# -*- coding: utf-8 -*-
"""Tests de actionneurs.py : anti-rebond, polarité, événements des capteurs,
puissance (contact de KM1), relecture des MCP, bus en panne, mandrin, coupe,
arrêt. Sur faux matériel. Tâche N6 (11/12/2026).

Les durées des EV passées en paramètre sont courtes (quelques centièmes de
seconde) pour que les tests soient rapides : ce ne sont pas des valeurs de la machine.
"""

import logging
import threading
import time
import unittest
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import actionneurs as act
from vitis_rpi import config as cfg
from vitis_rpi.axes import ErreurAxe, MouvementArrete, Refus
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


class Rappels:
    """Collecte des événements et défauts envoyés par Entrees."""

    def __init__(self):
        self.evenements = []
        self.defauts = []

    def evenement(self, code, detail):
        self.evenements.append((code, detail))

    def defaut(self, code, texte):
        self.defauts.append((code, texte))


# ═══════════════════════════════════════════════════════════════════════════
#  Anti-rebond
# ═══════════════════════════════════════════════════════════════════════════

class TestFiltre(unittest.TestCase):

    def test_premiere_lecture_sans_changement(self):
        f = act.FiltreAntiRebond(0.02)
        self.assertFalse(f.maj(True, 0.0))
        self.assertTrue(f.stable)

    def test_changement_apres_stabilite(self):
        f = act.FiltreAntiRebond(0.02)
        f.maj(False, 0.0)
        self.assertFalse(f.maj(True, 0.001))
        self.assertFalse(f.maj(True, 0.015))
        self.assertTrue(f.maj(True, 0.021))
        self.assertTrue(f.stable)
        self.assertFalse(f.maj(True, 0.030))   # un seul changement signalé

    def test_rebond_ignore(self):
        f = act.FiltreAntiRebond(0.02)
        f.maj(False, 0.0)
        for i, v in enumerate([True, False, True, False, True, False]):
            self.assertFalse(f.maj(v, 0.001 * (i + 1)))
        self.assertFalse(f.maj(False, 0.1))
        self.assertFalse(f.stable)
        self.assertFalse(f.brut)


# ═══════════════════════════════════════════════════════════════════════════
#  Entrées
# ═══════════════════════════════════════════════════════════════════════════

class BaseEntrees(unittest.TestCase):
    km1 = False

    def setUp(self):
        self._patch = mock.patch.object(cfg, "KM1_CONTACT_PRESENT", self.km1)
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self.mat = MaterielSimule(CablageSimule(km1_present=self.km1))
        self.mat.ouvrir()
        self.addCleanup(self.mat.fermer)
        self.arret = threading.Event()
        self.r = Rappels()
        self.coupures = 0
        self.ent = act.Entrees(self.mat, self.arret, evenement=self.r.evenement,
                               defaut=self.r.defaut, sur_coupure=self._coupure)
        self.t = 0.0

    def _coupure(self):
        self.coupures += 1

    def tour(self, pas_s=0.005, n=1):
        for _ in range(n):
            self.t += pas_s
            self.ent.lire_une_fois(self.t)

    def stabiliser(self):
        """Assez de tours pour passer tous les anti-rebonds."""
        self.tour(0.01, n=int(max(cfg.ANTI_REBOND_CAPTEUR_S, cfg.ANTI_REBOND_KM1_S) / 0.01) + 3)


class TestEntrees(BaseEntrees):

    def test_etat_initial_sans_evenement(self):
        self.mat.pousser_chariot(-self.mat.position_mm())   # sur le galet d'origine
        self.tour()
        self.assertEqual(self.ent.capteurs(),
                         {cfg.CAPTEUR_ORIGINE: True, cfg.CAPTEUR_FIN: False, cfg.CAPTEUR_INTERMEDIAIRE: False})
        self.assertEqual(self.r.evenements, [])

    def test_puissance_null_sans_contact(self):
        self.tour()
        self.assertIsNone(self.ent.puissance())

    def test_evenement_apres_anti_rebond(self):
        self.tour()
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, True)
        self.tour(0.005)
        self.assertEqual(self.r.evenements, [])                 # pas encore stable
        self.assertTrue(self.ent.capteurs_bruts()[cfg.CAPTEUR_INTERMEDIAIRE])
        self.stabiliser()
        self.assertEqual(self.r.evenements,
                         [("CAPTEUR", {"capteur": cfg.CAPTEUR_INTERMEDIAIRE, "actionne": True})])
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, None)
        self.stabiliser()
        self.assertEqual(self.r.evenements[-1],
                         ("CAPTEUR", {"capteur": cfg.CAPTEUR_INTERMEDIAIRE, "actionne": False}))

    def test_parasite_court_ignore(self):
        self.tour()
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, True)
        self.tour(0.001)
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, None)
        self.stabiliser()
        self.assertEqual(self.r.evenements, [])

    def test_polarite_nf(self):
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs[cfg.CAPTEUR_FIN]["contact"] = "NF"
        cablage = CablageSimule()
        cablage.capteurs[cfg.CAPTEUR_FIN]["contact"] = "NF"
        mat = MaterielSimule(cablage)
        mat.ouvrir()
        self.addCleanup(mat.fermer)
        with mock.patch.object(cfg, "CAPTEURS_TRANSLATION", capteurs):
            ent = act.Entrees(mat)
            ent.lire_une_fois(0.0)
            self.assertFalse(ent.capteurs()[cfg.CAPTEUR_FIN])
            mat.forcer_capteur(cfg.CAPTEUR_FIN, True)
            ent.lire_une_fois(0.001)
            ent.lire_une_fois(1.0)
            self.assertTrue(ent.capteurs()[cfg.CAPTEUR_FIN])
            # Fil coupé d'un NF : vu actionné (sûr).
            mat.forcer_capteur(cfg.CAPTEUR_FIN, None)
            mat.couper_fil(cfg.CAPTEUR_FIN)
            ent.lire_une_fois(2.0)
            ent.lire_une_fois(3.0)
            self.assertTrue(ent.capteurs()[cfg.CAPTEUR_FIN])
            self.assertTrue(ent.lire_capteurs_frais()[cfg.CAPTEUR_FIN])

    def test_lecture_fraiche_comme_axes(self):
        from vitis_rpi.axes import lire_capteurs_bruts
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, True)
        self.assertEqual(self.ent.lire_capteurs_frais(), lire_capteurs_bruts(self.mat))

    def test_deux_fins_de_course_au_repos(self):
        self.tour()
        self.mat.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, True)
        self.stabiliser()
        self.stabiliser()
        self.assertEqual([c for c, _ in self.r.defauts], ["E22"])     # une seule fois
        self.assertIn("E22", [c for c, _ in self.ent.causes_presentes()])
        self.mat.forcer_capteur(cfg.CAPTEUR_FIN, None)
        self.stabiliser()
        self.assertEqual(self.ent.causes_presentes(), [])

    def test_bus_en_panne(self):
        self.tour()
        self.mat.panne_i2c = True
        self.assertFalse(self.ent.lire_une_fois(1.0))
        self.assertFalse(self.ent.lire_une_fois(1.1))
        self.assertEqual([c for c, _ in self.r.defauts], ["E30"])     # une seule fois
        self.assertTrue(self.arret.is_set())
        self.assertIn("E30", [c for c, _ in self.ent.causes_presentes()])
        self.mat.panne_i2c = False
        self.assertTrue(self.ent.lire_une_fois(1.2))
        self.assertEqual(self.ent.causes_presentes(), [])

    def test_mcp_deconfigure(self):
        self.tour()
        self.mat.perdre_config(cfg.MCP_RELAIS_ADDR)
        self.ent.relire_config_mcp()
        self.assertEqual(self.r.defauts, [])                          # une fois : reconfiguré
        self.assertEqual(self.mat.ecarts_config(cfg.MCP_RELAIS_ADDR), [])
        self.mat.perdre_config(cfg.MCP_RELAIS_ADDR)
        self.ent.relire_config_mcp()
        self.mat.perdre_config(cfg.MCP_RELAIS_ADDR)
        self.ent.relire_config_mcp()
        self.assertEqual([c for c, _ in self.r.defauts], ["E30"])     # deux de suite, une fois
        self.assertTrue(self.arret.is_set())
        self.assertTrue(self.ent.causes_presentes())
        self.ent.relire_config_mcp()                                  # relu sans écart
        self.assertEqual(self.ent.causes_presentes(), [])

    def test_mcp_deconfigure_une_fois_sur_deux(self):
        for _ in range(3):
            self.mat.perdre_config(cfg.MCP_ENTREES_ADDR)
            self.ent.relire_config_mcp()
            self.ent.relire_config_mcp()
        self.assertEqual(self.r.defauts, [])

    def test_rappel_en_erreur_ne_casse_pas(self):
        def casse(*_):
            raise RuntimeError("rappel")
        ent = act.Entrees(self.mat, evenement=casse, defaut=casse)
        ent.lire_une_fois(0.0)
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, True)
        ent.lire_une_fois(0.001)
        self.assertTrue(ent.lire_une_fois(1.0))
        self.assertTrue(ent.capteurs()[cfg.CAPTEUR_INTERMEDIAIRE])

    def test_fil(self):
        self.ent.demarrer()
        self.addCleanup(self.ent.arreter)
        self.assertTrue(self.ent.en_marche)
        self.mat.forcer_capteur(cfg.CAPTEUR_INTERMEDIAIRE, True)
        fin = time.monotonic() + 2.0
        while not self.r.evenements and time.monotonic() < fin:
            time.sleep(0.01)
        self.assertEqual(self.r.evenements,
                         [("CAPTEUR", {"capteur": cfg.CAPTEUR_INTERMEDIAIRE, "actionne": True})])
        self.assertTrue(self.ent.arreter())
        self.assertFalse(self.ent.en_marche)
        self.assertGreater(self.ent.lectures, 5)


class TestPuissance(BaseEntrees):
    km1 = True

    def test_puissance_presente(self):
        self.tour()
        self.assertTrue(self.ent.puissance())
        self.assertEqual(self.r.evenements, [])

    def test_coupure_et_retour(self):
        self.tour()
        self.mat.mettre_puissance(False)
        self.tour(0.005)
        self.assertTrue(self.ent.puissance())                # anti-rebond pas fini
        self.assertFalse(self.arret.is_set())
        self.stabiliser()
        self.assertFalse(self.ent.puissance())
        self.assertTrue(self.arret.is_set())
        self.assertEqual(self.coupures, 1)
        self.assertEqual(self.r.evenements, [("PUISSANCE", {"presente": False})])
        self.assertEqual([c for c, _ in self.r.defauts], ["E12"])
        self.assertIn("E12", [c for c, _ in self.ent.causes_presentes()])
        self.mat.mettre_puissance(True)
        self.stabiliser()
        self.assertTrue(self.ent.puissance())
        self.assertEqual(self.r.evenements[-1], ("PUISSANCE", {"presente": True}))
        self.assertEqual(self.ent.causes_presentes(), [])
        self.assertEqual(self.coupures, 1)

    def test_fil_de_km1_coupe_vu_comme_coupure(self):
        # Contact NO fermé = puissance : fil coupé → pull-up → « ouvert » (sûr).
        self.tour()
        self.mat.couper_fil("km1")
        self.stabiliser()
        self.assertFalse(self.ent.puissance())


# ═══════════════════════════════════════════════════════════════════════════
#  Électrovannes
# ═══════════════════════════════════════════════════════════════════════════

class TestActionneurs(unittest.TestCase):

    def setUp(self):
        self.mat = MaterielSimule()
        self.mat.ouvrir()
        self.addCleanup(self.mat.fermer)
        self.arret = threading.Event()
        self.puissance = None
        self.mouvement = False
        self.act = act.Actionneurs(self.mat, self.arret, puissance=lambda: self.puissance,
                                   axes_en_mouvement=lambda: self.mouvement)

    def test_etat_initial_sur(self):
        self.assertEqual(self.act.etat(), {"mandrin": act.DESSERRE, "lame": act.HAUTE})
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_MANDRIN))

    def test_serrer_desserrer(self):
        res = self.act.serrer(0.03)
        self.assertEqual(res["mandrin"], act.SERRE)
        self.assertGreaterEqual(res["duree_s"], 0.03)
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_MANDRIN))
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_COUPE))
        self.assertEqual(self.act.desserrer(0.02)["mandrin"], act.DESSERRE)
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_MANDRIN))

    def test_mandrin_inconnu_pendant_la_manoeuvre(self):
        vus = []
        fil = threading.Thread(target=self.act.serrer, args=(0.2,))
        fil.start()
        time.sleep(0.05)
        vus.append(self.act.mandrin)
        with self.assertRaises(Refus) as ctx:                 # une action à la fois
            self.act.desserrer(0.01)
        self.assertEqual(ctx.exception.code, "E04")
        fil.join()
        self.assertEqual(vus, [act.INCONNU])
        self.assertEqual(self.act.mandrin, act.SERRE)

    def test_defauts_de_config(self):
        self.assertEqual(self.act.verifier_serrer(), cfg.TEMPS_MANOEUVRE_MANDRIN_S)
        d = self.act.verifier_desserrer()
        self.assertEqual(d, cfg.TEMPS_MANOEUVRE_MANDRIN_S)

    def test_parametres_invalides(self):
        for valeur in (0, -1, cfg.DUREE_EV_MAX_S + 1, "1", True, float("nan")):
            with self.subTest(valeur=valeur), self.assertRaises(Refus) as ctx:
                self.act.verifier_serrer(valeur)
            self.assertEqual(ctx.exception.code, "E03")
        self.act.serrer(0.01)
        with self.assertRaises(Refus) as ctx:
            self.act.verifier_coupe(duree_coupe_s=0)
        self.assertEqual(ctx.exception.code, "E03")
        self.assertEqual(self.act.verifier_coupe(attente_avant_s=0, attente_apres_s=0)["attente_avant_s"], 0.0)

    def test_refus_pendant_un_mouvement(self):
        self.mouvement = True
        with self.assertRaises(Refus) as ctx:
            self.act.serrer(0.01)
        self.assertEqual(ctx.exception.code, "E04")
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_MANDRIN))

    def test_puissance_absente(self):
        self.puissance = False
        with self.assertRaises(Refus) as ctx:
            self.act.serrer(0.01)
        self.assertEqual(ctx.exception.code, "E12")
        self.assertEqual(self.act.desserrer(0.01)["mandrin"], act.DESSERRE)   # permis
        with self.assertRaises(Refus) as ctx:
            self.act.verifier_coupe()
        self.assertEqual(ctx.exception.code, "E12")

    def test_coupe_mandrin_desserre(self):
        with self.assertRaises(Refus) as ctx:
            self.act.coupe(0, 0.01, 0)
        self.assertEqual(ctx.exception.code, "E13")
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_COUPE))

    def test_coupe(self):
        self.act.serrer(0.01)
        lames = []
        fil = threading.Thread(target=lambda: lames.append(self.act.coupe(0.02, 0.1, 0.02)))
        fil.start()
        time.sleep(0.07)
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_COUPE))
        self.assertEqual(self.act.lame, act.BASSE)
        fil.join()
        self.assertEqual(lames[0]["lame"], act.HAUTE)
        self.assertGreaterEqual(lames[0]["duree_s"], 0.14)
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_COUPE))
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_MANDRIN))   # mandrin toujours serré
        self.assertAlmostEqual(act.Actionneurs.duree_estimee_coupe(
            {"attente_avant_s": 0.2, "duree_coupe_s": 0.75, "attente_apres_s": 0.5}), 1.45)

    def test_arret_pendant_la_coupe(self):
        self.act.serrer(0.01)
        erreurs = []

        def couper():
            try:
                self.act.coupe(0.0, 5.0, 0.0)
            except ErreurAxe as e:
                erreurs.append(e)
        fil = threading.Thread(target=couper)
        fil.start()
        time.sleep(0.05)
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_COUPE))
        t0 = time.monotonic()
        self.arret.set()
        fil.join(1.0)
        self.assertLess(time.monotonic() - t0, 0.2)
        self.assertIsInstance(erreurs[0], MouvementArrete)
        self.assertEqual(erreurs[0].code, "E23")
        self.assertFalse(erreurs[0].defaut)
        self.assertFalse(self.mat.ev_alimentee(cfg.EV_COUPE))     # lame remontée tout de suite
        self.assertEqual(self.act.lame, act.HAUTE)
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_MANDRIN))    # EV du mandrin inchangée

    def test_arret_pendant_le_serrage(self):
        self.arret.set()
        with self.assertRaises(MouvementArrete):
            self.act.serrer(0.05)
        self.assertEqual(self.act.mandrin, act.INCONNU)
        self.assertTrue(self.mat.ev_alimentee(cfg.EV_MANDRIN))     # relais inchangé (P § 5)

    def test_puissance_perdue_pendant_la_coupe(self):
        self.act.serrer(0.01)
        erreurs = []

        def couper():
            try:
                self.act.coupe(0.0, 5.0, 0.0)
            except ErreurAxe as e:
                erreurs.append(e)
        fil = threading.Thread(target=couper)
        fil.start()
        time.sleep(0.05)
        self.puissance = False
        fil.join(1.0)
        self.assertEqual(erreurs[0].code, "E12")
        self.assertTrue(erreurs[0].defaut)
        self.assertEqual(self.mat.relais_alimentes(), [])
        self.assertEqual(self.act.etat(), {"mandrin": act.DESSERRE, "lame": act.HAUTE})

    def test_bus_en_panne(self):
        self.mat.panne_i2c = True
        with self.assertRaises(ErreurAxe) as ctx:
            self.act.serrer(0.01)
        self.assertEqual(ctx.exception.code, "E30")
        self.assertTrue(ctx.exception.defaut)
        self.assertEqual(self.act.mandrin, act.INCONNU)
        self.assertFalse(self.act.tout_au_repos())
        self.mat.panne_i2c = False
        self.assertTrue(self.act.tout_au_repos())
        self.assertEqual(self.act.mandrin, act.DESSERRE)

    def test_coupure_par_le_fil_des_entrees(self):
        """Branchement prévu pour l'exécuteur : coupure de KM1 → relais à 0."""
        with mock.patch.object(cfg, "KM1_CONTACT_PRESENT", True):
            mat = MaterielSimule(CablageSimule(km1_present=True))
            mat.ouvrir()
            self.addCleanup(mat.fermer)
            arret = threading.Event()
            ent = act.Entrees(mat, arret)
            ev = act.Actionneurs(mat, arret, puissance=ent.puissance)
            ent._sur_coupure = ev.tout_au_repos
            ent.lire_une_fois(0.0)
            ev.serrer(0.01)
            self.assertTrue(mat.ev_alimentee(cfg.EV_MANDRIN))
            mat.mettre_puissance(False)
            ent.lire_une_fois(0.01)
            ent.lire_une_fois(1.0)
            self.assertTrue(arret.is_set())
            self.assertEqual(mat.relais_alimentes(), [])
            self.assertEqual(ev.mandrin, act.DESSERRE)


if __name__ == "__main__":
    unittest.main()
