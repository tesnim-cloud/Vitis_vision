# -*- coding: utf-8 -*-
"""Tests de config.py : la configuration livrée est valide, et chaque erreur de
saisie courante est détectée par verifier_config()."""

import importlib
import unittest
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import config as cfg


class ConfigLivree(unittest.TestCase):
    def test_config_livree_valide(self):
        cfg.verifier_config()

    def test_brochage_v3_par_defaut(self):
        # D 10/12 : driver 1 = translation, driver 2 = rotation ; brochage de la V3.
        self.assertEqual(cfg.DRIVER_DE_L_AXE, {"translation": 2, "rotation": 1})   # essai_02 du 14/12
        self.assertEqual(cfg.DRIVERS_PCB[1], {"pul_gpio": 17, "bit_dir": 7, "bit_ena": 0})
        self.assertEqual(cfg.DRIVERS_PCB[2], {"pul_gpio": 27, "bit_dir": 6, "bit_ena": 1})
        # Relevés par essai_02 le 14/12 : origine GPB3, fin GPB2, intermédiaire GPB4, NF.
        self.assertEqual(cfg.CAPTEURS_TRANSLATION["fdc_origine"]["bit"], 3)
        self.assertEqual(cfg.CAPTEURS_TRANSLATION["fdc_fin"]["bit"], 2)
        self.assertEqual(cfg.CAPTEURS_TRANSLATION["intermediaire"]["bit"], 4)
        self.assertTrue(all(c["contact"] == "NF" for c in cfg.CAPTEURS_TRANSLATION.values()))
        self.assertEqual(cfg.EV_BIT, {"mandrin": 3, "coupe": 2})   # essai_02 du 14/12
        self.assertFalse(cfg.KM1_CONTACT_PRESENT)

    def test_calculs(self):
        self.assertAlmostEqual(cfg.pas_par_mm(), 6400 / 8.0)      # D 14/12 : 6400 pas/tr ; 15/12 : 8 mm par tour [H]
        self.assertAlmostEqual(cfg.pas_par_degre(), 6400 / 360)
        # 8 000 pas/s [H] (15/12) : 10 mm/s (8 mm/tr) et 450 °/s à 6400 pas/tr.
        self.assertAlmostEqual(cfg.vitesse_max_mm_s(), 10.0, places=4)
        self.assertAlmostEqual(cfg.vitesse_max_deg_s(), 450.0, places=3)
        self.assertEqual(cfg.niveau_actionne("NO"), 0)
        self.assertEqual(cfg.niveau_actionne("NF"), 1)

    def test_course_inconnue_pas_de_limites(self):
        with mock.patch.object(cfg, "COURSE_NOMINALE_MM", None):
            self.assertIsNone(cfg.limites_translation())
        with mock.patch.object(cfg, "COURSE_NOMINALE_MM", 200.0):
            self.assertEqual(cfg.limites_translation(), (1.0, 199.0))
            cfg.verifier_config()

    def test_course_mesuree(self):
        # Essai 3 du 15/12 : galet de fin vu à 268,78 mm.
        self.assertEqual(cfg.COURSE_NOMINALE_MM, 268.6)  # copie vitis_machine : mesure essai 3 du 15/12
        self.assertEqual(cfg.limites_translation(), (1.0, 267.6))

    def test_resume_a_verifier(self):
        lignes = cfg.resume_a_verifier()
        self.assertTrue(any("KM1_CONTACT_PRESENT" in l for l in lignes))
        self.assertTrue(any("COURSE_NOMINALE_MM" in l for l in lignes))

    def test_methode_train_a_verifier(self):
        # Nuit du 14/12 : le programme émet par tx_pulse ; à confirmer à l'oreille (essai 1, vitesses).
        self.assertEqual(cfg.METHODE_IMPULSIONS, "train")
        self.assertIn("METHODE_IMPULSIONS", cfg.A_VERIFIER)
        self.assertIn("DUREE_SEGMENT_TRAIN_S", cfg.A_VERIFIER)
        self.assertEqual(cfg.METHODE_IMPULSIONS_AXES, "train")   # 15/12 (Julien)
        self.assertLess(cfg.DUREE_SEGMENT_TRAIN_S, cfg.ARRET_THREAD_MAX_S / 2)
        with mock.patch.object(cfg, "DUREE_SEGMENT_TRAIN_S", cfg.ARRET_THREAD_MAX_S):
            with self.assertRaises(ValueError):
                cfg.verifier_config()
        with mock.patch.object(cfg, "METHODE_IMPULSIONS", "fil"):     # le fil reste possible
            cfg.verifier_config()

    def test_valeurs_a_verifier_existent(self):
        for nom in cfg.A_VERIFIER:
            if " " not in nom:
                self.assertTrue(hasattr(cfg, nom), nom)

    def test_chemins_dans_rpi(self):
        for chemin in (cfg.CHEMIN_ETAT, cfg.CHEMIN_BASE, cfg.CHEMIN_JOURNAL):
            self.assertEqual(chemin.relative_to(cfg.RACINE_RPI).parts[0] in ("donnees", "logs"), True)


class ErreursDetectees(unittest.TestCase):
    """Chaque cas : une valeur fausse → ValueError qui cite le nom fautif."""

    def _refuse(self, nom, valeur, extrait=None):
        with mock.patch.object(cfg, nom, valeur):
            with self.assertRaises(ValueError) as ctx:
                cfg.verifier_config()
        self.assertIn(extrait or nom, str(ctx.exception))

    def test_axes_sur_le_meme_driver(self):
        self._refuse("DRIVER_DE_L_AXE", {"translation": 1, "rotation": 1})

    def test_driver_inexistant(self):
        self._refuse("DRIVER_DE_L_AXE", {"translation": 1, "rotation": 3})

    def test_dir_hors_0_1(self):
        self._refuse("DIR_SENS_POSITIF", {"translation": 2, "rotation": 0})

    def test_pas_par_tour_nul(self):
        self._refuse("PAS_PAR_TOUR", {"translation": 0, "rotation": 6400})

    def test_ev_sur_a0(self):
        self._refuse("EV_BIT", {"mandrin": 0, "coupe": 5})

    def test_deux_ev_meme_relais(self):
        self._refuse("EV_BIT", {"mandrin": 5, "coupe": 5})

    def test_capteur_bit_non_cable(self):
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs["fdc_fin"]["bit"] = 7
        self._refuse("CAPTEURS_TRANSLATION", capteurs, "fdc_fin")

    def test_deux_capteurs_meme_entree(self):
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs["fdc_fin"]["bit"] = capteurs["fdc_origine"]["bit"]
        self._refuse("CAPTEURS_TRANSLATION", capteurs, "même entrée")

    def test_contact_inconnu(self):
        capteurs = {k: dict(v) for k, v in cfg.CAPTEURS_TRANSLATION.items()}
        capteurs["fdc_origine"]["contact"] = "NC"
        self._refuse("CAPTEURS_TRANSLATION", capteurs, "contact")

    def test_km1_sur_un_capteur(self):
        with mock.patch.object(cfg, "KM1_CONTACT_PRESENT", True):
            self._refuse("KM1_ENTREE", {"mcp": 0x26, "port": "B", "bit": 3}, "même entrée")

    def test_km1_present_valide(self):
        with mock.patch.object(cfg, "KM1_CONTACT_PRESENT", True):
            cfg.verifier_config()

    def test_vitesse_au_dessus_du_plafond(self):
        self._refuse("VITESSE_TRANSLATION_DEFAUT_MM_S", 50.0, "plafond")

    def test_vitesse_negative(self):
        self._refuse("VITESSE_ROTATION_DEFAUT_DEG_S", -1.0)

    def test_origine_lente_plus_rapide(self):
        self._refuse("VITESSE_ORIGINE_LENTE_MM_S", 6.0)   # > rapide (5)

    def test_course_plus_grande_que_recherche(self):
        self._refuse("COURSE_NOMINALE_MM", 500.0, "COURSE_MAX_RECHERCHE_MM")

    def test_intermediaire_hors_course(self):
        with mock.patch.object(cfg, "COURSE_NOMINALE_MM", 300.0):
            self._refuse("POSITION_INTERMEDIAIRE_MM", 350.0)

    def test_recul_plus_grand_que_degagement(self):
        self._refuse("RECUL_ORIGINE_MM", 6.0)

    def test_depassement_approche_hors_marge(self):
        self._refuse("DEPASSEMENT_APPROCHE_MM", 2.0)

    def test_sens_approche(self):
        self._refuse("SENS_APPROCHE", 0)

    def test_gpio_en_double(self):
        self._refuse("GPIO_SORTIES_A_ZERO", (17, 20, 26), "GPIO en double")

    def test_mcp_meme_adresse(self):
        self._refuse("MCP_ENTREES_ADDR", 0x24, "adresses")

    def test_toutes_les_erreurs_listees(self):
        with mock.patch.object(cfg, "EV_BIT", {"mandrin": 0, "coupe": 0}), \
             mock.patch.object(cfg, "DIR_SENS_POSITIF", {"translation": 3, "rotation": 0}):
            with self.assertRaises(ValueError) as ctx:
                cfg.verifier_config()
        texte = str(ctx.exception)
        self.assertIn("EV_BIT", texte)
        self.assertIn("DIR_SENS_POSITIF", texte)


class Squelette(unittest.TestCase):
    def test_modules_importables_sans_materiel(self):
        # Aucun module ne doit importer lgpio / smbus2 au chargement (PC sans matériel).
        for nom in ("materiel", "simulation", "journal", "base", "impulsions", "axes",
                    "materiel_tesnim", "reglages_tesnim", "main"):
            importlib.import_module(f"vitis_rpi.{nom}")

    def test_main_config_correcte(self):
        from vitis_rpi import main
        with mock.patch("builtins.print"):
            self.assertEqual(main.main(["--verifier"]), 0)
        with mock.patch.object(cfg, "EV_BIT", {"mandrin": 0, "coupe": 5}), \
             mock.patch("builtins.print"):
            self.assertEqual(main.main(["--verifier"]), 2)


if __name__ == "__main__":
    unittest.main()
