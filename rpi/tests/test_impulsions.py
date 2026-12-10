# -*- coding: utf-8 -*-
"""Tests de impulsions.py : profils de vitesse, fil d'impulsions, budget de pas,
arrêt, méthode « train ». Sur faux matériel. Tâche N4 (10/12/2026).

La plupart des tests utilisent une fausse horloge (le temps n'avance que quand le
fil dort) : ils sont rapides et vérifient les instants exacts des pas."""

import threading
import time
import unittest

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import config as cfg
from vitis_rpi import impulsions as imp
from vitis_rpi.simulation import MaterielSimule

D_T = cfg.DRIVER_DE_L_AXE[cfg.AXE_TRANSLATION]
D_R = cfg.DRIVER_DE_L_AXE[cfg.AXE_ROTATION]
PLAFOND = cfg.FREQUENCE_PAS_MAX_SPS


class FausseHorloge(imp.Horloge):
    """Le temps n'avance que par dormir() et attendre_actif()."""

    def __init__(self):
        self.t = 100.0
        self.verrou = threading.Lock()

    def maintenant(self):
        with self.verrou:
            return self.t

    def dormir(self, duree_s):
        with self.verrou:
            self.t += max(0.0, duree_s)

    def attendre_actif(self, duree_s):
        self.dormir(duree_s)


class MaterielEspion(MaterielSimule):
    """Note l'instant de chaque pas (front descendant) ; peut appeler une action
    au pas n (pour poser un arrêt au milieu d'un mouvement)."""

    def __init__(self, horloge=None, **options):
        super().__init__(**options)
        self.horloge = horloge
        self.instants = {n: [] for n in cfg.DRIVERS_PCB}
        self.actions = {}          # (driver, n° de pas) → fonction
        self.panne_pul = False

    def ecrire_pul(self, driver, niveau):
        if self.panne_pul and niveau == 1:
            raise OSError("GPIO : panne simulée")
        avant = self.niveau_pul(driver)
        super().ecrire_pul(driver, niveau)
        if avant == 1 and niveau == 0:
            self.instants[driver].append(self.horloge.maintenant() if self.horloge else time.perf_counter())
            action = self.actions.get((driver, len(self.instants[driver])))
            if action:
                action()


class Profils(unittest.TestCase):
    def test_ferme_nombre_de_pas_exact(self):
        for n in (1, 2, 3, 10, 57, 1000, 5000):
            p = imp.profil_ferme(n, 1000.0, 100.0, 0.5)
            self.assertEqual(p.nombre_pas, n)
            self.assertEqual(len(p.intervalles), n - 1)
            self.assertTrue(p.ferme)

    def test_ferme_symetrique_et_sous_la_cible(self):
        p = imp.profil_ferme(2000, 1000.0, 100.0, 0.5)
        self.assertEqual(p.intervalles, tuple(reversed(p.intervalles)))
        self.assertLessEqual(p.frequence_max_sps(), 1000.0 + 1e-6)
        self.assertAlmostEqual(min(p.intervalles), 1 / 1000.0)
        self.assertAlmostEqual(p.intervalles[0], 1 / 100.0)    # premier pas à la vitesse de départ

    def test_rampe_monotone_en_s(self):
        montee = imp.intervalles_rampe(100.0, 1000.0, 0.5, en_s=True)
        self.assertTrue(all(a >= b for a, b in zip(montee, montee[1:])))
        self.assertAlmostEqual(sum(montee[:-1]), 0.5, delta=montee[-1] + 1e-9)
        droite = imp.intervalles_rampe(100.0, 1000.0, 0.5, en_s=False)
        self.assertTrue(all(a >= b for a, b in zip(droite, droite[1:])))

    def test_pente_nulle_aux_bouts_en_s(self):
        v = [imp.vitesse_rampe(t, 1.0, 100.0, 1000.0, en_s=True) for t in (0.0, 0.01, 0.99, 1.0)]
        self.assertAlmostEqual(v[0], 100.0)
        self.assertAlmostEqual(v[3], 1000.0)
        self.assertLess(v[1] - v[0], 1.0)          # démarrage en douceur
        self.assertLess(v[3] - v[2], 1.0)

    def test_trajet_court_rampes_tronquees(self):
        p = imp.profil_ferme(20, 1000.0, 100.0, 0.5)
        self.assertEqual(p.nombre_pas, 20)
        self.assertLess(p.frequence_max_sps(), 1000.0)

    def test_depart_au_dessus_de_la_cible(self):
        p = imp.profil_ferme(10, 50.0, 100.0, 0.5)
        self.assertTrue(all(abs(i - 1 / 50.0) < 1e-12 for i in p.intervalles))

    def test_plafond_et_parametres(self):
        with self.assertRaises(ValueError):
            imp.profil_ferme(100, PLAFOND + 1, 10.0, 0.5)
        with self.assertRaises(ValueError):
            imp.profil_ouvert(PLAFOND * 2, 10.0, 0.5)
        for mauvais in (0, -1, 2.5, True, None):
            with self.assertRaises(ValueError):
                imp.profil_ferme(mauvais, 100.0, 10.0, 0.5)
        for mauvaise in (0.0, -5.0, float("nan"), float("inf"), "10"):
            with self.assertRaises(ValueError):
                imp.profil_ferme(10, mauvaise, 10.0, 0.5)
        imp.profil_ferme(10, PLAFOND, 10.0, 0.5)    # le plafond lui-même est permis

    def test_ouvert(self):
        p = imp.profil_ouvert(500.0, 100.0, 0.5)
        self.assertFalse(p.ferme)
        self.assertIsNone(p.nombre_pas)
        self.assertAlmostEqual(p.intervalle(10 ** 6), 1 / 500.0)

    def test_avec_ralenti(self):
        p = imp.profil_avec_ralenti(3000, 1000.0, 100.0, 100.0, 0.5)
        self.assertEqual(len(p.intervalles), 3000)
        self.assertAlmostEqual(p.intervalle_suite, 1 / 100.0)
        self.assertAlmostEqual(min(p.intervalles), 1 / 1000.0)
        self.assertGreater(p.intervalles[-1], 1 / 150.0)   # déjà presque à la vitesse lente
        # Trajet trop court : vitesse rapide réduite, ou tout à la vitesse lente.
        court = imp.profil_avec_ralenti(200, 1000.0, 100.0, 100.0, 0.5)
        self.assertLessEqual(len(court.intervalles), 200)
        self.assertLess(court.frequence_max_sps(), 1000.0)
        rien = imp.profil_avec_ralenti(0, 1000.0, 100.0, 100.0, 0.5)
        self.assertAlmostEqual(rien.frequence_max_sps(), 100.0)
        with self.assertRaises(ValueError):
            imp.profil_avec_ralenti(100, 100.0, 1000.0, 100.0, 0.5)

    def test_duree(self):
        p = imp.Profil((0.01, 0.02), None)
        self.assertAlmostEqual(p.duree_s(3), cfg.MOTEUR_DIR_AVANT_PAS_S + 0.03)
        self.assertAlmostEqual(p.duree_s(1), cfg.MOTEUR_DIR_AVANT_PAS_S)
        with self.assertRaises(ValueError):
            p.duree_s(4)
        o = imp.Profil((0.01,), 0.5)
        self.assertAlmostEqual(o.duree_s(4), cfg.MOTEUR_DIR_AVANT_PAS_S + 0.01 + 2 * 0.5)

    def test_profils_par_axe_depuis_config(self):
        v_t = cfg.VITESSE_TRANSLATION_DEFAUT_MM_S * cfg.pas_par_mm()
        p = imp.profil_ferme_axe(cfg.AXE_TRANSLATION, 500, v_t)
        self.assertEqual(p.nombre_pas, 500)
        v_r = cfg.VITESSE_ROTATION_DEFAUT_DEG_S * cfg.pas_par_degre()
        self.assertFalse(imp.profil_ouvert_axe(cfg.AXE_ROTATION, v_r).ferme)
        lent = cfg.VITESSE_ORIGINE_LENTE_MM_S * cfg.pas_par_mm()
        rapide = cfg.VITESSE_ORIGINE_RAPIDE_MM_S * cfg.pas_par_mm()
        self.assertFalse(imp.profil_avec_ralenti_axe(cfg.AXE_TRANSLATION, 5000, rapide, lent).ferme)
        with self.assertRaises(ValueError):
            imp.profil_ferme_axe("z", 10, 100.0)


class Base(unittest.TestCase):
    methode = "fil"

    def setUp(self):
        self.h = FausseHorloge()
        self.m = MaterielEspion(horloge=self.h)
        self.m.ouvrir()
        self.arret = threading.Event()
        self.m.ecrire_ena(D_T, True)
        self.m.ecrire_ena(D_R, True)
        self.g = imp.GenerateurImpulsions(self.m, D_T, self.arret, methode=self.methode, horloge=self.h)

    def tearDown(self):
        self.g.arreter()
        self.m.fermer()


class GenerateurFil(Base):
    def test_profil_ferme_complet(self):
        depart = self.m.pas_translation
        p = imp.profil_ferme(400, 1000.0, 100.0, 0.2)
        r = self.g.executer(cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION], p)
        self.assertTrue(r.complet)
        self.assertEqual((r.pas, r.budget, r.raison), (400, 400, imp.FIN_BUDGET))
        self.assertTrue(r.pas_exacts)
        self.assertEqual(self.m.pas_translation - depart, 400)
        self.assertEqual(self.m.niveau_pul(D_T), 0)
        self.assertEqual(self.g.pas, 400)

    def test_instants_des_pas(self):
        p = imp.profil_ferme(50, 800.0, 100.0, 0.05)
        debut = self.h.maintenant()
        self.g.executer(0, p)
        instants = self.m.instants[D_T]
        largeur = cfg.MOTEUR_LARGEUR_IMPULSION_US * 1e-6
        self.assertAlmostEqual(instants[0] - debut, cfg.MOTEUR_DIR_AVANT_PAS_S + largeur, places=9)
        for k in range(1, 50):
            # Échéance comptée depuis le pas émis : intervalle + largeur de l'impulsion.
            self.assertAlmostEqual(instants[k] - instants[k - 1], p.intervalles[k - 1] + largeur, places=9)

    def test_sens_inverse(self):
        depart = self.m.pas_translation
        niveau = 1 - cfg.DIR_SENS_POSITIF[cfg.AXE_TRANSLATION]
        self.g.executer(niveau, imp.profil_ferme(30, 500.0, 100.0, 0.1))
        self.assertEqual(self.m.pas_translation - depart, -30)

    def test_budget_borne_dure(self):
        r = self.g.executer(0, imp.profil_ferme(100, 500.0, 100.0, 0.1), budget=40)
        self.assertEqual(r.pas, 40)
        r = self.g.executer(0, imp.profil_ouvert(500.0, 100.0, 0.1), budget=75)
        self.assertEqual((r.pas, r.raison), (75, imp.FIN_BUDGET))
        self.assertEqual(len(self.m.instants[D_T]), 115)

    def test_parametres_refuses(self):
        ferme = imp.profil_ferme(10, 500.0, 100.0, 0.1)
        ouvert = imp.profil_ouvert(500.0, 100.0, 0.1)
        for niveau, profil, budget in ((2, ferme, None), (0, ferme, 11), (0, ouvert, None),
                                       (0, ouvert, 0), (0, ouvert, -3), (0, ouvert, 2.0),
                                       (0, "profil", 10)):
            with self.assertRaises(ValueError):
                self.g.lancer(niveau, profil, budget)
        trop_vite = imp.Profil((1 / (PLAFOND * 2),) * 5, None)
        with self.assertRaises(ValueError):
            self.g.lancer(0, trop_vite)
        self.assertEqual(self.m.pas_emis[D_T], 0)

    def test_moteur_libre_refuse(self):
        self.m.ecrire_ena(D_T, False)
        with self.assertRaises(RuntimeError):
            self.g.lancer(0, imp.profil_ferme(10, 500.0, 100.0, 0.1))
        self.assertEqual(self.m.pas_emis[D_T], 0)

    def test_arret_commun_pose_refuse(self):
        self.arret.set()
        with self.assertRaises(RuntimeError):
            self.g.lancer(0, imp.profil_ferme(10, 500.0, 100.0, 0.1))

    def test_dir_ecrit_avant_le_fil(self):
        self.g.executer(1, imp.profil_ferme(5, 500.0, 100.0, 0.1))
        bit = cfg.DRIVERS_PCB[D_T]["bit_dir"]
        self.assertEqual((self.m.lire_ports(cfg.MCP_DRIVERS_ADDR)[0] >> bit) & 1, 1)

    def test_arret_au_pas_suivant(self):
        self.m.actions[(D_T, 37)] = self.g.demander_arret
        depart = self.m.pas_translation
        r = self.g.executer(0, imp.profil_ouvert(500.0, 100.0, 0.1), budget=10_000)
        self.assertEqual((r.pas, r.raison), (37, imp.FIN_ARRET))
        self.assertTrue(r.pas_exacts)
        self.assertFalse(r.complet)
        self.assertEqual(abs(self.m.pas_translation - depart), 37)   # compte = pas faits
        self.assertEqual(self.m.niveau_pul(D_T), 0)

    def test_drapeau_commun_arrete_tous_les_generateurs(self):
        g2 = imp.GenerateurImpulsions(self.m, D_R, self.arret, horloge=self.h)
        self.m.actions[(D_T, 20)] = self.arret.set
        r1 = self.g.executer(0, imp.profil_ouvert(500.0, 100.0, 0.1), budget=10_000)
        self.assertEqual((r1.pas, r1.raison), (20, imp.FIN_ARRET))
        with self.assertRaises(RuntimeError):          # drapeau encore posé
            g2.lancer(0, imp.profil_ferme(10, 500.0, 100.0, 0.1))
        self.arret.clear()
        self.assertTrue(g2.executer(0, imp.profil_ferme(10, 500.0, 100.0, 0.1)).complet)

    def test_relance_apres_arret(self):
        self.m.actions[(D_T, 5)] = self.g.demander_arret
        self.g.executer(0, imp.profil_ouvert(500.0, 100.0, 0.1), budget=100)
        r = self.g.executer(0, imp.profil_ferme(12, 500.0, 100.0, 0.1))
        self.assertTrue(r.complet)
        self.assertEqual(r.pas, 12)                    # compteur remis à zéro

    def test_erreur_gpio(self):
        self.m.panne_pul = True
        r = self.g.executer(0, imp.profil_ferme(10, 500.0, 100.0, 0.1))
        self.assertEqual(r.raison, imp.FIN_ERREUR)
        self.assertIsInstance(r.erreur, OSError)
        self.assertEqual(r.pas, 0)
        self.assertEqual(self.m.niveau_pul(D_T), 0)

    def test_retard_mesure(self):
        class HorlogeLente(FausseHorloge):
            def dormir(self, duree_s):                 # le système rend la main en retard
                super().dormir(duree_s + 0.002)
        h = HorlogeLente()
        g = imp.GenerateurImpulsions(self.m, D_T, self.arret, horloge=h)
        r = g.executer(0, imp.profil_ferme(10, 200.0, 100.0, 0.1))
        self.assertGreaterEqual(r.retard_max_s, 0.002 - 1e-9)
        self.assertTrue(r.complet)

    def test_driver_non_cable(self):
        with self.assertRaises(ValueError):
            imp.GenerateurImpulsions(self.m, 5)
        with self.assertRaises(ValueError):
            imp.GenerateurImpulsions(self.m, D_T, methode="pwm")


class GenerateurTempsReel(unittest.TestCase):
    """Vraie horloge : un mouvement lent s'arrête dans ARRET_THREAD_MAX_S."""

    def setUp(self):
        self.m = MaterielSimule()
        self.m.ouvrir()
        self.m.ecrire_ena(D_R, True)
        self.g = imp.GenerateurImpulsions(self.m, D_R)

    def tearDown(self):
        self.g.arreter()
        self.m.fermer()

    def test_arret_rapide_meme_lent(self):
        # 5 pas/s : 200 ms entre deux pas, plus que ARRET_THREAD_MAX_S.
        self.g.lancer(0, imp.Profil((), 0.2), budget=1000)
        time.sleep(0.25)
        self.assertTrue(self.g.en_marche)
        with self.assertRaises(RuntimeError):          # un mouvement à la fois
            self.g.lancer(0, imp.profil_ferme(5, 100.0, 10.0, 0.1))
        t0 = time.perf_counter()
        self.assertTrue(self.g.arreter())
        self.assertLess(time.perf_counter() - t0, cfg.ARRET_THREAD_MAX_S)
        self.assertEqual(self.g.resultat.raison, imp.FIN_ARRET)
        self.assertIn(self.g.resultat.pas, (1, 2))
        self.assertEqual(self.m.pas_rotation, self.g.resultat.pas)

    def test_frequence_reelle_approchee(self):
        imp.preparer_processus()
        p = imp.profil_ferme(60, 300.0, 300.0, 0.0)    # 300 pas/s constants, 59 intervalles
        r = self.g.executer(0, p)
        self.assertTrue(r.complet)
        # Au moins la durée théorique (jamais plus vite que demandé).
        self.assertGreaterEqual(r.duree_s, 59 / 300.0)


class GenerateurTrain(Base):
    methode = "train"

    def test_train_complet(self):
        depart = self.m.pas_translation
        p = imp.profil_ferme(500, 1000.0, 100.0, 0.2)
        r = self.g.executer(0, p)
        self.assertTrue(r.complet)
        self.assertTrue(r.pas_exacts)
        self.assertEqual(r.methode, "train")
        self.assertEqual(abs(self.m.pas_translation - depart), 500)

    def test_segments(self):
        p = imp.profil_ferme(800, 1000.0, 100.0, 0.2)
        segments = list(self.g._segments(p, 800))
        self.assertEqual(sum(n for _, n in segments), 800)
        for periode_us, nombre in segments:
            self.assertGreater(periode_us, cfg.MOTEUR_LARGEUR_IMPULSION_US)
            self.assertTrue(nombre == 1 or nombre * periode_us * 1e-6 <= cfg.DUREE_SEGMENT_TRAIN_S + 1e-9)
        ouvert = list(self.g._segments(imp.profil_ouvert(500.0, 100.0, 0.1), 300))
        self.assertEqual(sum(n for _, n in ouvert), 300)

    def test_arret_au_milieu_d_un_train(self):
        class TrainSansFin(MaterielEspion):
            def train_en_cours(self, driver):
                return True                            # le train ne finit jamais seul
        m = TrainSansFin(horloge=self.h)
        m.ouvrir()
        m.ecrire_ena(D_T, True)
        g = imp.GenerateurImpulsions(m, D_T, self.arret, methode="train", horloge=self.h)
        g.lancer(0, imp.profil_ouvert(500.0, 500.0, 0.0), budget=1000)
        time.sleep(0.05)
        self.assertTrue(g.arreter(1.0))
        r = g.resultat
        self.assertEqual(r.raison, imp.FIN_ARRET)
        self.assertFalse(r.pas_exacts)                 # position douteuse pour axes.py
        self.assertLessEqual(r.pas, 1000)
        m.fermer()


if __name__ == "__main__":
    unittest.main()
