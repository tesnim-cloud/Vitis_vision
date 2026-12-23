# -*- coding: utf-8 -*-
"""Tests de axes.py : prise d'origine, translations (limites, approche dans un
sens, fins de course, capteur intermédiaire), rotation, arrêt, puissance,
enregistrement de l'état. Sur faux matériel. Tâche N5 (11/12/2026).

Les mouvements tournent en temps réel (fil d'impulsions + surveillance). Pour
que les tests soient courts, config.py est remplacé pendant chaque test par des
valeurs FICTIVES (100 pas/mm, vitesses de quelques mm/s, course de 30 mm). Ces
valeurs ne valent que pour les tests ; la machine garde celles de config.py.
"""

import logging
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import axes as ax
from vitis_rpi import base
from vitis_rpi import config as cfg
from vitis_rpi.simulation import CablageSimule, MaterielSimule

# Réglages FICTIFS des tests (voir l'en-tête).
REGLAGES_TEST = {
    "PAS_PAR_TOUR": {cfg.AXE_TRANSLATION: 800, cfg.AXE_ROTATION: 360},   # 100 pas/mm (8 mm/tr), 1 pas/°
    # Vitesses fictives élevées : « fil » (arrêt au pas près) pour tester la logique des galets.
    # La machine est en « train » (15/12) : voir TestTrainAxes.
    "METHODE_IMPULSIONS_AXES": "fil",
    "FREQUENCE_PAS_MAX_SPS": 4000,
    "COURSE_NOMINALE_MM": 30.0,
    "POSITION_INTERMEDIAIRE_MM": 15.0,
    "TOLERANCE_INTERMEDIAIRE_MM": 1.5,
    "MARGE_LIMITE_LOGICIELLE_MM": 1.0,
    "DEPASSEMENT_APPROCHE_MM": 0.5,
    "VITESSE_TRANSLATION_DEFAUT_MM_S": 30.0,
    "VITESSE_TRANSLATION_DEMARRAGE_MM_S": 2.0,
    "DUREE_RAMPE_TRANSLATION_S": 0.05,
    "VITESSE_ORIGINE_RAPIDE_MM_S": 30.0,
    "VITESSE_ORIGINE_LENTE_MM_S": 15.0,
    "VITESSE_ORIGINE_RECHERCHE_MM_S": 15.0,   # fictif : comme la lente (tests d'avant le 15/12)
    "VITESSE_ORIGINE_DEGAGEMENT_MM_S": 15.0,
    "RECUL_ORIGINE_MM": 1.0,
    "TOLERANCE_CONFIRMATION_ORIGINE_MM": 1.0,
    "DEGAGEMENT_MAX_MM": 2.0,
    "COURSE_MAX_RECHERCHE_MM": 60.0,
    "MARGE_ORIGINE_RAPIDE_MM": 3.0,
    "VITESSE_ROTATION_DEFAUT_DEG_S": 360.0,
    "VITESSE_ROTATION_DEMARRAGE_DEG_S": 36.0,
    "DUREE_RAMPE_ROTATION_S": 0.05,
    "PERIODE_PROGRESSION_S": 0.05,
    "MOTEUR_ENA_AVANT_DIR_S": 0.001,
    "MOTEUR_DIR_AVANT_PAS_S": 0.001,
}

UN_PAS_MM = 0.01


_MUET = logging.NullHandler()


def setUpModule():
    # Journal sans gestionnaire : éviter l'affichage des avertissements attendus.
    logging.getLogger("vitis_rpi").addHandler(_MUET)


def tearDownModule():
    logging.getLogger("vitis_rpi").removeHandler(_MUET)


def cablage_test(**options) -> CablageSimule:
    """Géométrie FICTIVE du chariot simulé, accordée aux réglages de test."""
    valeurs = dict(course_mm=30.0, position_intermediaire_mm=15.0, largeur_intermediaire_mm=2.0,
                   hysteresis_mm=0.3, depassement_casse_mm=3.0, position_initiale_mm=10.0)
    valeurs.update(options)
    return CablageSimule(**valeurs)


class BaseAxes(unittest.TestCase):
    """Config de test, faux matériel ouvert, état enregistré dans une liste."""

    def setUp(self):
        self._patch = mock.patch.multiple(cfg, **REGLAGES_TEST)
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self.etats: list[base.EtatPersistant] = []
        self.puissance = None

    def creer(self, cablage=None, **options):
        self.sim = MaterielSimule(cablage or cablage_test())
        self.sim.ouvrir()
        self.addCleanup(self.sim.fermer)
        options.setdefault("enregistrer_etat", self.etats.append)
        options.setdefault("puissance", lambda: self.puissance)
        self.axes = ax.Axes(self.sim, **options)
        return self.axes

    def faire_origine(self):
        bilan = self.axes.origine()
        self.assertTrue(self.axes.origine_faite)
        return bilan

    def ecart_reel_mm(self):
        """Écart entre la position comptée et la position simulée (repère du galet)."""
        return abs(self.axes.position_mm() - self.sim.position_mm())

    def tearDown(self):
        # Pas de butée mécanique : le chariot simulé ne doit jamais sortir de la course.
        if hasattr(self, "sim"):
            self.assertFalse(self.sim.sortie_de_course, "chariot sorti de la course")


class TestConfigDeTest(BaseAxes):
    def test_reglages_de_test_coherents(self):
        cfg.verifier_config()


class TestLectureCapteurs(BaseAxes):
    def test_polarite_no(self):
        self.creer(cablage_test(position_initiale_mm=-0.1))
        etats = ax.lire_capteurs_bruts(self.sim)
        self.assertEqual(etats, {cfg.CAPTEUR_ORIGINE: True, cfg.CAPTEUR_COUPE: False,
                                 cfg.CAPTEUR_INTERMEDIAIRE: False})

    def test_polarite_nf(self):
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs[cfg.CAPTEUR_COUPE]["contact"] = "NF"
        with mock.patch.object(cfg, "CAPTEURS_TRANSLATION", capteurs):
            self.creer(cablage_test(capteurs={k: dict(v) for k, v in capteurs.items()},
                                    position_initiale_mm=30.5))
            etats = ax.lire_capteurs_bruts(self.sim)
        self.assertTrue(etats[cfg.CAPTEUR_COUPE])
        self.assertFalse(etats[cfg.CAPTEUR_ORIGINE])


class TestTrainAxes(BaseAxes):
    """Méthode de la machine (15/12) : trains tx_pulse. Passe lente lente : arrêt précis."""

    def setUp(self):
        super().setUp()
        # Recherche à 5 mm/s (position inconnue), passe lente à 1 mm/s : le 0 reste précis.
        # Dégagement à 2 mm/s (comme la machine) : il dépasse le relâchement de 0,2 mm au plus.
        p = mock.patch.multiple(cfg, METHODE_IMPULSIONS_AXES="train", VITESSE_ORIGINE_LENTE_MM_S=1.0,
                                VITESSE_ORIGINE_RECHERCHE_MM_S=5.0, VITESSE_ORIGINE_DEGAGEMENT_MM_S=2.0)
        p.start()
        self.addCleanup(p.stop)

    def test_origine_et_translation_en_train(self):
        self.creer()
        self.faire_origine()
        # 1 mm/s x DUREE_SEGMENT_TRAIN_S (0,05 s) = 0,05 mm au plus après le bord du galet.
        self.assertLess(self.ecart_reel_mm(), 0.1)
        self.axes.translation_abs(12.0)
        self.assertAlmostEqual(self.axes.position_mm(), 12.0)
        self.assertLess(self.ecart_reel_mm(), 0.1)


class TestOrigine(BaseAxes):
    def test_origine_depuis_position_inconnue(self):
        self.creer()
        bilan = self.faire_origine()
        self.assertFalse(self.axes.position_douteuse)
        self.assertAlmostEqual(bilan.position_mm, cfg.MARGE_LIMITE_LOGICIELLE_MM, places=6)
        # Zéro fixé à l'arrêt lent sur le galet : quelques pas au-delà du bord au plus.
        self.assertLess(self.ecart_reel_mm(), 0.2)
        self.assertEqual(bilan.details["course_mm"], 30.0)
        # Avant le 1er pas : en mouvement, position inconnue ; à la fin : arrêt propre.
        self.assertTrue(self.etats[0].en_mouvement)
        self.assertIsNone(self.etats[0].position_mm)
        dernier = self.etats[-1]
        self.assertFalse(dernier.en_mouvement)
        self.assertTrue(dernier.origine_faite)
        self.assertAlmostEqual(dernier.position_mm, 1.0)

    def test_origine_repetable(self):
        self.creer()
        self.faire_origine()
        reel_1 = self.sim.position_mm()
        self.axes.translation_abs(12.0)
        self.faire_origine()
        self.assertLess(abs(self.sim.position_mm() - reel_1), 0.1)

    def test_origine_deja_sur_le_galet(self):
        self.creer(cablage_test(position_initiale_mm=-0.2))
        self.faire_origine()
        self.assertLess(self.ecart_reel_mm(), 0.2)

    def test_origine_sur_le_fin_de_course_de_fin(self):
        self.creer(cablage_test(position_initiale_mm=30.2))
        self.faire_origine()
        self.assertLess(self.ecart_reel_mm(), 0.2)

    def test_passe_rapide_si_position_fiable(self):
        bilan = base.BilanDemarrage(True, 20.0, (20.0, 20.0), "arrêt propre")
        self.creer(cablage_test(position_initiale_mm=20.0), bilan_demarrage=bilan)
        self.assertEqual(self.axes.indication_mm, 20.0)
        rapide = self.axes.origine().duree_s
        self.assertLess(self.ecart_reel_mm(), 0.2)
        # Même trajet sans position fiable : tout en lent, nettement plus long.
        self.creer(cablage_test(position_initiale_mm=20.0))
        lente = self.axes.origine().duree_s
        self.assertLess(rapide, lente)

    def test_position_supposee_fausse_reste_sure(self):
        # Chariot poussé à la main après l'arrêt : l'origine est plus près que prévu.
        bilan = base.BilanDemarrage(True, 25.0, (25.0, 25.0), "arrêt propre")
        self.creer(cablage_test(position_initiale_mm=2.0), bilan_demarrage=bilan)
        self.faire_origine()
        self.assertLess(self.ecart_reel_mm(), 0.2)

    def test_sens_inverse_detecte(self):
        cablage = cablage_test(position_initiale_mm=26.0)
        cablage.dir_positif[cfg.AXE_TRANSLATION] = 1 - cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION]
        self.creer(cablage)
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.origine()
        self.assertEqual(e.exception.code, "E22")
        self.assertFalse(self.axes.origine_faite)
        self.assertTrue(self.axes.position_douteuse)

    def test_sens_inverse_sur_le_galet_de_fin(self):
        cablage = cablage_test(position_initiale_mm=30.2)
        cablage.dir_positif[cfg.AXE_TRANSLATION] = 1 - cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION]
        self.creer(cablage)
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.origine()
        self.assertEqual(e.exception.code, "E22")
        # Arrêt après DEGAGEMENT_MAX_MM au plus, avant la casse.
        self.assertLess(self.sim.position_mm(), 30.2 + cfg.DEGAGEMENT_MAX_MM + 0.2)

    def test_origine_non_trouvee(self):
        # Galet d'origine NO, fil coupé : jamais vu. (En NF, fil coupé = vu actionné : E22.)
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs[cfg.CAPTEUR_ORIGINE]["contact"] = "NO"
        with mock.patch.object(cfg, "COURSE_MAX_RECHERCHE_MM", 5.0), \
                mock.patch.object(cfg, "CAPTEURS_TRANSLATION", capteurs):
            self.creer(cablage_test(capteurs={k: dict(v) for k, v in capteurs.items()},
                                    position_initiale_mm=3.5))
            self.sim.couper_fil(cfg.CAPTEUR_ORIGINE)
            with self.assertRaises(ax.ErreurAxe) as e:
                self.axes.origine()
        self.assertEqual(e.exception.code, "E21")
        self.assertTrue(e.exception.origine_perdue)
        self.assertFalse(self.etats[-1].en_mouvement)

    def test_deux_fins_de_course(self):
        self.creer()
        self.sim.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        self.sim.forcer_capteur(cfg.CAPTEUR_COUPE, True)
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.origine()
        self.assertEqual(e.exception.code, "E22")
        self.assertEqual(self.sim.pas_emis[cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]], 0)

    def test_galet_colle(self):
        self.creer()
        self.sim.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.origine()
        self.assertEqual(e.exception.code, "E22")
        # Dégagement borné : au plus DEGAGEMENT_MAX_MM parcourus.
        self.assertLess(self.sim.position_mm() - 10.0, cfg.DEGAGEMENT_MAX_MM + UN_PAS_MM)

    def test_moteurs_excites(self):
        self.creer()
        self.assertFalse(self.sim.driver_excite(cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]))
        self.faire_origine()
        for axe in cfg.AXES:
            self.assertTrue(self.sim.driver_excite(cfg.DRIVER_DE_L_AXE[axe]))


class TestVerifications(BaseAxes):
    def test_translation_sans_origine(self):
        self.creer()
        with self.assertRaises(ax.Refus) as e:
            self.axes.verifier_translation_abs(10.0)
        self.assertEqual(e.exception.code, "E10")
        self.assertFalse(e.exception.defaut)

    def test_course_inconnue(self):
        self.creer()
        self.faire_origine()
        with mock.patch.object(cfg, "COURSE_NOMINALE_MM", None):
            with self.assertRaises(ax.Refus) as e:
                self.axes.translation_abs(10.0)
        self.assertEqual(e.exception.code, "E11")

    def test_hors_course(self):
        self.creer()
        self.faire_origine()
        for cible in (0.5, 29.5, -3.0, 400.0):
            with self.subTest(cible=cible):
                with self.assertRaises(ax.Refus) as e:
                    self.axes.translation_abs(cible)
                self.assertEqual(e.exception.code, "E11")
        self.axes.verifier_translation_abs(1.0)
        self.axes.verifier_translation_abs(29.0)
        with self.assertRaises(ax.Refus) as e:
            self.axes.translation_rel(-5.0)                  # 1 − 5 = −4 mm
        self.assertEqual(e.exception.code, "E11")

    def test_parametres_invalides(self):
        self.creer()
        self.faire_origine()
        plafond = cfg.vitesse_max_mm_s()
        for valeur in (True, "10", float("nan"), float("inf"), None):
            with self.subTest(position=valeur):
                with self.assertRaises(ax.Refus) as e:
                    self.axes.verifier_translation_abs(valeur)
                self.assertEqual(e.exception.code, "E03")
        for vitesse in (0, -1.0, plafond * 1.01, False):
            with self.subTest(vitesse=vitesse):
                with self.assertRaises(ax.Refus) as e:
                    self.axes.verifier_translation_abs(10.0, vitesse)
                self.assertEqual(e.exception.code, "E03")
        for angle in (cfg.ANGLE_MAX_PAR_ORDRE_DEG + 1, 0.0, 0.2):
            with self.subTest(angle=angle):
                with self.assertRaises(ax.Refus) as e:
                    self.axes.verifier_rotation(angle)
                self.assertEqual(e.exception.code, "E03")

    def test_puissance_absente(self):
        self.creer()
        self.puissance = False
        with self.assertRaises(ax.Refus) as e:
            self.axes.origine()
        self.assertEqual(e.exception.code, "E12")
        with self.assertRaises(ax.Refus):
            self.axes.rotation_rel(10)

    def test_durees_estimees(self):
        self.creer()
        self.assertGreater(self.axes.duree_estimee_origine(20.0), 0)
        self.faire_origine()
        aller = self.axes.duree_estimee_translation(20.0, 20.0)
        self.assertGreater(aller, 19.0 / 20.0)
        self.assertLess(aller, 19.0 / 20.0 + 1.0)
        self.assertGreater(self.axes.duree_estimee_rotation(90, 360.0), 0.25)


class TestTranslation(BaseAxes):
    def setUp(self):
        super().setUp()
        self.creer()
        self.faire_origine()

    def test_aller_retour(self):
        bilan = self.axes.translation_abs(20.0)
        self.assertAlmostEqual(bilan.position_mm, 20.0)
        self.assertEqual(bilan.pas, 1900)
        self.assertLess(self.ecart_reel_mm(), 0.2)
        self.axes.translation_abs(5.0)
        self.assertAlmostEqual(self.axes.position_mm(), 5.0)
        self.assertLess(self.ecart_reel_mm(), 0.2)

    def test_approche_dans_un_sens(self):
        self.axes.translation_abs(20.0)
        self.etats.clear()
        self.axes.translation_abs(10.0)
        # Sens contraire à SENS_APPROCHE (+1) : dépassement à 9,5 puis retour à 10.
        destinations = [e.destination_mm for e in self.etats if e.en_mouvement]
        self.assertEqual(destinations, [9.5, 10.0])
        # Chaque mouvement est précédé d'un enregistrement avec la position de départ.
        self.assertAlmostEqual(self.etats[0].position_mm, 20.0)
        self.assertTrue(self.etats[0].origine_faite)
        # Dans le bon sens : une seule étape.
        self.etats.clear()
        self.axes.translation_abs(12.0)
        self.assertEqual([e.destination_mm for e in self.etats if e.en_mouvement], [12.0])

    def test_translation_relative(self):
        self.axes.translation_abs(10.0)
        bilan = self.axes.translation_rel(2.5)
        self.assertAlmostEqual(bilan.position_mm, 12.5)

    def test_meme_position(self):
        self.axes.translation_abs(10.0)
        bilan = self.axes.translation_abs(10.0)
        self.assertEqual(bilan.pas, 0)

    def test_progression(self):
        valeurs = []
        self.axes._progression = lambda axe, v: valeurs.append((axe, v))
        self.axes.translation_abs(25.0)
        self.assertTrue(valeurs)
        positions = [v for a, v in valeurs if a == cfg.AXE_TRANSLATION]
        self.assertTrue(all(1.0 <= p <= 25.0 for p in positions))

    def test_arret_garde_la_position(self):
        minuterie = threading.Timer(0.15, self.axes.arret_commun.set)
        minuterie.start()
        with self.assertRaises(ax.MouvementArrete) as e:
            self.axes.translation_abs(29.0, 5.0)
        minuterie.cancel()
        self.assertEqual(e.exception.code, "E23")
        self.assertFalse(e.exception.defaut)
        self.assertTrue(self.axes.origine_faite)
        self.assertFalse(self.axes.position_douteuse)
        self.assertLess(self.axes.position_mm(), 29.0)
        self.assertLess(self.ecart_reel_mm(), 0.2)
        self.assertFalse(self.etats[-1].en_mouvement)
        # Drapeau remis à zéro (exécuteur) : on repart.
        self.axes.arret_commun.clear()
        self.axes.translation_abs(10.0)
        self.assertLess(self.ecart_reel_mm(), 0.2)

    def test_arret_pose_avant(self):
        self.axes.arret_commun.set()
        with self.assertRaises(ax.MouvementArrete):
            self.axes.translation_abs(10.0)
        self.axes.arret_commun.clear()

    def test_puissance_perdue(self):
        threading.Timer(0.1, lambda: setattr(self, "puissance", False)).start()
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(29.0, 5.0)
        self.assertEqual(e.exception.code, "E12")
        self.assertFalse(self.axes.origine_faite)
        self.assertTrue(self.axes.position_douteuse)
        self.assertFalse(self.etats[-1].origine_faite)

    def test_duree_depassee(self):
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(29.0, 5.0, duree_max_s=0.1)
        self.assertEqual(e.exception.code, "E25")
        self.assertTrue(e.exception.origine_perdue)

    def test_panne_i2c(self):
        threading.Timer(0.1, lambda: setattr(self.sim, "panne_i2c", True)).start()
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(29.0, 5.0)
        self.sim.panne_i2c = False
        self.assertEqual(e.exception.code, "E30")
        self.assertFalse(self.axes.origine_faite)

    def test_etat_non_enregistre_refuse_le_mouvement(self):
        def refuser(_etat):
            raise OSError("carte SD pleine")
        self.axes._enregistrer = refuser
        reel = self.sim.position_mm()
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(10.0)
        self.assertEqual(e.exception.code, "E31")
        self.assertEqual(self.sim.position_mm(), reel)

    def test_un_seul_mouvement(self):
        resultat = {}

        def translation():
            try:
                self.axes.translation_abs(29.0, 10.0)
            except ax.ErreurAxe as erreur:
                resultat["erreur"] = erreur
        fil = threading.Thread(target=translation)
        fil.start()
        time.sleep(0.1)
        with self.assertRaises(ax.Refus) as e:
            self.axes.rotation_rel(10)
        self.assertEqual(e.exception.code, "E04")
        with self.assertRaises(ax.Refus):
            self.axes.translation_abs(5.0)
        with self.assertRaises(ax.Refus):
            self.axes.zero_rotation()
        fil.join()
        self.assertNotIn("erreur", resultat)
        self.assertEqual(self.sim.angle_deg(), 0.0)


class TestFinsDeCourse(BaseAxes):
    def test_fin_de_course_atteint(self):
        # Machine réelle plus courte que la course écrite dans config.py.
        self.creer(cablage_test(course_mm=20.0))
        self.faire_origine()
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(25.0)
        self.assertEqual(e.exception.code, "E20")
        self.assertTrue(e.exception.defaut)
        self.assertFalse(self.axes.origine_faite)
        self.assertLess(self.sim.position_mm(), 20.0 + 0.5)
        # Après E20 : translation refusée, l'origine dégage le chariot.
        with self.assertRaises(ax.Refus):
            self.axes.translation_abs(10.0)
        self.faire_origine()

    def test_galet_de_fin_jamais_depasse(self):
        # Règle de Julien (15/12) : relâché moteur arrêté = galet dépassé = défaut.
        self.creer(cablage_test(course_mm=20.0))
        self.faire_origine()
        lire = self.axes._lire_capteurs
        gen = self.axes.generateurs[cfg.AXE_TRANSLATION]

        def lire_depasse():
            etats = dict(lire())
            if not gen.en_marche:
                etats[cfg.CAPTEUR_COUPE] = False       # le chariot est passé au-delà du galet
            return etats
        self.axes._lire_capteurs = lire_depasse
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(25.0)
        self.assertEqual(e.exception.code, "E22")
        self.assertIn("dépassé", e.exception.texte)
        self.assertFalse(self.axes.origine_faite)

    def test_fin_de_course_derriere_ne_bloque_pas(self):
        self.creer()
        self.faire_origine()
        self.sim.forcer_capteur(cfg.CAPTEUR_ORIGINE, True)    # galet derrière le chariot
        self.axes.translation_abs(5.0)
        self.assertAlmostEqual(self.axes.position_mm(), 5.0)

    def test_intermediaire_au_mauvais_endroit(self):
        self.creer(cablage_test(position_intermediaire_mm=22.0))
        self.faire_origine()
        with self.assertRaises(ax.ErreurAxe) as e:
            self.axes.translation_abs(28.0)
        self.assertEqual(e.exception.code, "E22")
        self.assertTrue(self.axes.position_douteuse)

    def test_intermediaire_au_bon_endroit(self):
        self.creer()
        self.faire_origine()
        self.axes.translation_abs(28.0)
        self.axes.translation_abs(2.0)


class TestRotation(BaseAxes):
    def setUp(self):
        super().setUp()
        self.creer()

    def test_rotation_cumulee(self):
        bilan = self.axes.rotation_rel(90)
        self.assertEqual(bilan.pas, 90)
        self.assertAlmostEqual(bilan.angle_deg, 90.0)
        self.axes.rotation_rel(-30)
        self.assertAlmostEqual(self.axes.angle_deg(), 60.0)
        self.assertAlmostEqual(self.sim.angle_deg(), 60.0)
        self.assertAlmostEqual(self.etats[-1].angle_deg, 60.0)
        # La translation n'a pas bougé.
        self.assertEqual(self.sim.pas_emis[cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]], 0)

    def test_rotation_sans_origine_permise(self):
        self.assertFalse(self.axes.origine_faite)
        self.axes.rotation_rel(10)

    def test_zero_rotation(self):
        self.axes.rotation_rel(45)
        self.axes.zero_rotation()
        self.assertEqual(self.axes.angle_deg(), 0.0)

    def test_arret_rotation(self):
        threading.Timer(0.1, self.axes.arret_commun.set).start()
        with self.assertRaises(ax.MouvementArrete):
            self.axes.rotation_rel(3600, 360.0)
        self.assertAlmostEqual(self.axes.angle_deg(), self.sim.angle_deg())
        self.assertLess(self.axes.angle_deg(), 3600)
        self.axes.arret_commun.clear()

    def test_rotation_garde_l_origine(self):
        self.creer()
        self.faire_origine()
        self.axes.rotation_rel(30)
        self.assertTrue(self.axes.origine_faite)
        self.assertTrue(self.etats[-1].origine_faite)


class TestEtatSurDisque(BaseAxes):
    def test_fichier_reel_et_bilan(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "etat.json"
            self.creer(enregistrer_etat=lambda e: base.ecrire_etat(e, chemin))
            self.faire_origine()
            self.axes.translation_abs(17.0)
            bilan = base.bilan_demarrage(chemin)
            self.assertTrue(bilan.fiable)
            self.assertAlmostEqual(bilan.position_mm, 17.0)
            # Redémarrage : la nouvelle instance s'en sert pour la passe rapide.
            self.creer(cablage_test(position_initiale_mm=self.sim.position_mm()),
                       bilan_demarrage=bilan, enregistrer_etat=lambda e: base.ecrire_etat(e, chemin))
            self.assertFalse(self.axes.origine_faite)
            self.assertEqual(self.axes.indication_mm, 17.0)
            self.faire_origine()

    def test_etat_pour_le_protocole(self):
        self.creer()
        etat = self.axes.etat()
        self.assertEqual(etat["position_mm"], None)
        self.assertFalse(etat["origine_faite"])
        self.assertTrue(etat["position_douteuse"])
        self.faire_origine()
        etat = self.axes.etat()
        self.assertEqual(etat["position_mm"], 1.0)
        self.assertEqual(etat["course_mm"], 30.0)
        self.assertFalse(etat["en_mouvement"])


if __name__ == "__main__":
    unittest.main()
