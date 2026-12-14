# -*- coding: utf-8 -*-
"""Tests des essais de banc sur le faux matériel : essai 2 (relais, drivers) et
essai 4 (distances entre capteurs). Ils vérifient le déroulé et les calculs,
pas le câblage réel."""

import builtins
import importlib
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


class TestEssai02(_Base):
    def setUp(self):
        super().setUp()
        self.e2 = importlib.import_module("essai_02_entrees_sorties")
        self.m = creer_materiel(True)
        self.m.ouvrir()
        self.addCleanup(self.m.fermer)

    def test_relais_refaire_et_doublon(self):
        # GPA2 : « ? » puis mandrin ; GPA3 : mandrin encore (doublon) ; GPA4 : coupe ; reste non.
        with reponses("RELAIS", "o", "?", "m", "o", "m", "o", "c", "n", "n", "n"):
            self.e2.partie_relais(self.m, self.rapport)
        t = self.texte()
        self.assertIn("relais GPA2 : MANDRIN", t)
        self.assertIn("deux relais pour la même EV", t)
        self.assertNotIn("CONFIG PROPOSÉE : EV_BIT", t)

    def test_relais_propose_ev_bit(self):
        with reponses("RELAIS", "o", "c", "n", "n", "o", "m", "n", "n", "o"):
            self.e2.partie_relais(self.m, self.rapport)
        self.assertIn("CONFIG PROPOSÉE : EV_BIT = {'mandrin': 5, 'coupe': 2}", self.texte())

    def test_drivers_inverses_et_maintien(self):
        with mock.patch.object(self.e2, "VITESSE_DRIVER_PAS_S", 1e6), \
                reponses("MOTEUR", "200", "o", "r", "200", "o", "?", "t"):
            self.e2.partie_drivers(self.m, self.rapport)
        self.assertIn("DRIVER_DE_L_AXE = {AXE_TRANSLATION: 2, AXE_ROTATION: 1}", self.texte())

    def test_driver_muet_test_de_maintien(self):
        with mock.patch.object(self.e2, "VITESSE_DRIVER_PAS_S", 1e6), \
                reponses("MOTEUR", "200", "o", "n", "o", "", "t", "200", "n"):
            self.e2.partie_drivers(self.m, self.rapport)
        t = self.texte()
        self.assertIn("ENA agit sur la TRANSLATION", t)
        self.assertNotIn("CONFIG PROPOSÉE : DRIVER_DE_L_AXE", t)


class FauxPorts:
    """Faux matériel pour les entrées : niveaux des ports réglés par le test."""

    def __init__(self):
        self.ports = {0x24: [0x00, 0xFF], 0x25: [0x00, 0x00], 0x26: [0xFF, 0xFF]}

    def lire_ports(self, adresse):
        return tuple(self.ports[adresse])

    def poser(self, adresse, port, bit, niveau):
        p = 0 if port == "A" else 1
        if niveau:
            self.ports[adresse][p] |= 1 << bit
        else:
            self.ports[adresse][p] &= ~(1 << bit)


class TestEssai02Balayage(_Base):
    def setUp(self):
        super().setUp()
        self.e2 = importlib.import_module("essai_02_entrees_sorties")
        self.m = FauxPorts()

    def test_24_entrees_surveillees(self):
        self.assertEqual(len(self.e2.lire_entrees(self.m)), 24)
        self.assertEqual(len(self.e2.lire_entrees(self.m, toutes=False)), 15)

    def test_galet_hors_liste_v3_trouve_et_liste_elargie(self):
        m, e2 = self.m, self.e2

        def entree(question=""):
            if "MAINTENANT" in question:
                m.poser(0x26, "A", 1, 0)          # galet NO sur 0x26 GPA1 (hors liste V3)
            elif "Relâcher" in question:
                m.poser(0x26, "A", 1, 1)
            return ""
        with mock.patch.object(builtins, "input", entree):
            res = e2.identifier_un_contact(m, self.rapport, "Galet de FIN", "actionner")
        self.assertEqual(res, ((0x26, "A", 1), "NO"))
        e2.proposer_entrees_cablees(self.rapport, [res[0]])
        t = self.texte()
        self.assertIn("hors liste V3", t)
        self.assertIn('(0x26, "A"): range(1, 8)', t)

    def test_tableau_repos_signale_zero_et_instable(self):
        self.m.poser(0x26, "B", 5, 0)
        compte = {"n": 0}
        lire = self.m.lire_ports

        def lire_bruit(adresse):
            a, b = lire(adresse)
            if adresse == 0x24:
                compte["n"] += 1
            if adresse == 0x24 and compte["n"] % 2:
                b ^= 0x80                           # 0x24 GPB7 qui bagote
            return a, b
        self.m.lire_ports = lire_bruit
        with mock.patch.object(self.e2.time, "sleep", lambda _s: None):
            self.e2.tableau_repos(self.m, self.rapport, lectures=6)
        t = self.texte()
        self.assertIn("0x26 GPB5 (hors liste V3)", t)
        self.assertIn("instables", t)
        self.assertIn("0x24 GPB7", t)


class TestEssai04(_Base):
    def setUp(self):
        super().setUp()
        self.e4 = importlib.import_module("essai_04_distances_capteurs")
        sauve = {n: getattr(cfg, n) for n in (
            "PAS_PAR_TOUR", "FREQUENCE_PAS_MAX_SPS", "COURSE_NOMINALE_MM", "POSITION_INTERMEDIAIRE_MM",
            "COURSE_MAX_RECHERCHE_MM", "VITESSE_TRANSLATION_DEFAUT_MM_S", "VITESSE_TRANSLATION_DEMARRAGE_MM_S",
            "DUREE_RAMPE_TRANSLATION_S", "VITESSE_ORIGINE_RAPIDE_MM_S", "VITESSE_ORIGINE_LENTE_MM_S",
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
        with reponses("5", "5", "30", "2", "ORIGINE", "DISTANCES", "n"):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        t = self.texte()
        self.assertIn("CONFIG PROPOSÉE : COURSE_NOMINALE_MM = 300.0", t)
        self.assertIn("CONFIG PROPOSÉE : POSITION_INTERMEDIAIRE_MM = 150.0", t)
        self.assertIn("intermédiaire → fin (aller, actionnements) : moy 15", t)
        self.assertNotIn("[ECHEC]", t)
        self.assertFalse(self.m.sortie_de_course)

    def test_place_libre_trop_petite_signalee(self):
        with reponses("0.001", "0.001", "30", "1", "ORIGINE", "DISTANCES", "n"):
            self.e4.mesurer(self.axes, self.espion, self.rapport)
        self.assertIn("[ECHEC] après le galet de fin", self.texte())


if __name__ == "__main__":
    unittest.main()


class TestEssai01Translation(unittest.TestCase):
    """Essai 1, partie B en translation (14/12) : aller-retour borné, galets surveillés."""

    def setUp(self):
        self.e1 = importlib.import_module("essai_01_frequence_impulsions")
        self._dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self._dossier.cleanup)
        p = mock.patch.object(self.e1, "DOSSIER_RESULTATS", Path(self._dossier.name))
        p.start()
        self.addCleanup(p.stop)

    def lancer(self, reponses, galets_vus=None, rampe_s="0.05"):
        """Partie B simulée ; galets_vus(n) donne les galets actionnés à la n-ième lecture."""
        e1 = self.e1
        args = e1.lire_arguments(["b", "--axe", "translation", "--driver", "2", "--simulation",
                                  "--rampe-s", rampe_s, "--palier-s", "0.05"])
        args.simulation = True
        m = e1.Materiel(True)
        m.ouvrir([27, 17], None)
        lectures = {"n": 0}
        if galets_vus is not None:
            def faux(_galets):
                lectures["n"] += 1
                return galets_vus(lectures["n"])
            m.galets_actionnes = faux
        sortie = []
        it = iter(reponses)
        with mock.patch.object(builtins, "input", lambda *_a: next(it)), \
                mock.patch.object(builtins, "print", lambda *a, **_k: sortie.append(" ".join(map(str, a)))):
            e1.partie_b(m, args, e1.threading.Event())
        m.fermer()
        return "\n".join(sortie), lectures["n"]

    def test_galets_lus_dans_config(self):
        g = self.e1.galets_config()
        self.assertEqual(g[cfg.CAPTEUR_ORIGINE], (0x26, "B", 3, "NF"))
        self.assertEqual(g[cfg.CAPTEUR_FIN], (0x26, "B", 2, "NF"))
        self.assertEqual(self.e1.driver_config("translation"), "2")
        self.assertEqual(self.e1.driver_config("rotation"), "1")

    def test_profil_borne(self):
        e1 = self.e1
        p = e1.profil_borne(17.8, 2000, 0.5, 3.0, 3000)
        self.assertLessEqual(len(p), 3000)
        self.assertIsNone(e1.profil_borne(17.8, 20000, 2.0, 3.0, 1000))   # rampes trop longues

    def test_aller_retour_meme_nombre_de_pas(self):
        texte, _ = self.lancer(["40", "TRANSLATION", "o", "800", "o", "o", "n", "", "q"])
        csv = next(Path(self._dossier.name).glob("*.csv")).read_text(encoding="utf-8")
        ligne = csv.splitlines()[1].split(";")
        aller, retour = ligne[13].split("/")
        self.assertEqual(aller, retour)
        self.assertEqual(int(aller), int(ligne[12]))

    def test_galet_arrete_sans_retour(self):
        texte, _ = self.lancer(["40", "TRANSLATION", "o", "800", "o", "n", ""],
                               galets_vus=lambda n: [] if n < 4 else [cfg.CAPTEUR_FIN])
        self.assertIn("ARRÊT : galet actionné (fdc_fin)", texte)
        csv = next(Path(self._dossier.name).glob("*.csv")).read_text(encoding="utf-8")
        ligne = csv.splitlines()[1].split(";")
        self.assertNotIn("/", ligne[13])                  # pas de retour
        self.assertEqual(ligne[18], "fdc_fin")

    def test_refus_si_galet_deja_actionne_ou_place_trop_courte(self):
        texte, _ = self.lancer([], galets_vus=lambda n: [cfg.CAPTEUR_ORIGINE])
        self.assertIn("galet déjà actionné", texte)
        texte, _ = self.lancer(["3"])
        self.assertIn("Abandon : il faut au moins", texte)

    def test_rampes_trop_longues_refusees(self):
        texte, _ = self.lancer(["3.6", "TRANSLATION", "o", "20000", "q"], rampe_s="2")   # 6826 pas utiles
        self.assertIn("Refusé : les rampes", texte)
