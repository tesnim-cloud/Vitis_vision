# -*- coding: utf-8 -*-
"""Tests du programme de la RPi bâti sur le fichier de Tesnim (D 14/12/2026) :
contrat (noms, fonctions), réglages de config.py imposés, matériel (galets, arrêt,
EV, état sûr), et un cycle complet de bout en bout sur faux matériel."""

import _commun  # noqa: F401
import importlib.util
import inspect
import json
import math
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

CLIENT_TESNIM = (_commun.RACINE_RPI.parent / "pc" / "methodes" / "rpi_v1.py"   # copie vitis_machine
                 if (_commun.RACINE_RPI.parent / "pc").exists()
                 else _commun.RACINE_RPI.parent / "machine" / "vitis_machine" / "pc" / "methodes" / "rpi_v1.py")


def config_isolee():
    """config.py remis tel quel après le test (la simulation remplace des valeurs)."""
    noms = list(REGLAGES_SIMULATEUR) + ["KM1_CONTACT_PRESENT"]
    return mock.patch.multiple(cfg, **{n: getattr(cfg, n) for n in noms})


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Contrat(unittest.TestCase):
    def test_une_seule_copie_la_sienne(self):
        """Le serveur est lu dans son dossier ; aucune copie dans rpi/ (hors old/)."""
        self.assertTrue(rt.FICHIER_TESNIM.is_file(), rt.FICHIER_TESNIM)
        self.assertEqual(rt.FICHIER_TESNIM.parent.name, "protocole")
        copies = [p for p in _commun.RACINE_RPI.rglob("rpi_serveur_julien.py") if "old" not in p.parts]
        self.assertEqual(copies, [])

    def test_empreinte_sans_fins_de_ligne(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            lf, crlf = Path(d) / "lf.py", Path(d) / "crlf.py"
            lf.write_bytes(b"a = 1\nb = 2\n")
            crlf.write_bytes(b"a = 1\r\nb = 2\r\n")
            self.assertEqual(rt.empreinte(lf), rt.empreinte(crlf))

    def test_version_actuelle_deja_essayee(self):
        if rt.version_essayee() is None:
            self.skipTest(f"NOUVELLE VERSION du fichier de Tesnim ({rt.empreinte()}) : la relire, "
                          "puis l'ajouter à VERSIONS_ESSAYEES")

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
        service.etat.update(mode="PRET", mandrin="serre", origine_faite=True, position_douteuse=False,
                            position_mm=cfg.COURSE_NOMINALE_MM - 1.0)
        with mock.patch.object(cfg, "POSITION_INTERMEDIAIRE_MM", 150.0):   # coupe : zone connue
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

    def test_methode_train_par_defaut(self):
        m, pcb = self.materiel()
        self.assertTrue(all(g.methode == "train" for g in m._generateurs.values()))
        faits = m.impulsions("rotation", 300, True, 1000.0, threading.Event(), lambda p: None)
        self.assertEqual(faits, 300)
        self.assertEqual(pcb.pas_rotation, 300)
        self.assertFalse(pcb.train_en_cours(cfg.DRIVER_DE_L_AXE["rotation"]))

    def test_stop_compte_exact_en_train(self):
        m, pcb = self.materiel()
        stop = threading.Event()
        threading.Timer(0.2, stop.set).start()
        t0 = time.monotonic()
        faits = m.impulsions("rotation", 100000, True, 1000.0, stop, lambda p: None)
        self.assertLess(time.monotonic() - t0, 0.2 + 0.15)            # arrêt en moins d'un palier (+ marge PC)
        self.assertEqual(faits, pcb.pas_rotation)                     # pas rendus = pas faits
        self.assertLess(faits, 100000)

    def test_train_coupe_position_douteuse(self):
        m, pcb = self.materiel()
        gen = m._generateurs["rotation"]

        def couper_au_milieu_d_un_palier():
            while gen.pas < 2000:                                     # rampe finie : paliers de 50 ms
                time.sleep(0.001)
            vu = gen.pas
            while gen.pas == vu:                                      # un palier vient de finir
                time.sleep(0.0005)
            time.sleep(0.01)                                          # le suivant est en vol
            gen.arreter(0.001)                                        # coupe de force
        threading.Thread(target=couper_au_milieu_d_un_palier, daemon=True).start()
        with self.assertRaises(RuntimeError) as ctx:
            m.impulsions("rotation", 100000, True, 1000.0, threading.Event(), lambda p: None)
        self.assertIn("incertain", str(ctx.exception))

    def test_position_comptee(self):
        m, pcb = self.materiel(position_initiale_mm=50.0)
        faits = m.impulsions("translation", 1000, True, 2000.0, threading.Event(), lambda p: None)
        self.assertEqual(faits, 1000)
        self.assertAlmostEqual(pcb.position_mm(), 60.0, places=2)

    def test_ev_puis_etat_sur(self):
        m, pcb = self.materiel()
        m.electrovanne_mandrin(True)
        m.electrovanne_lame(True)
        # copie vitis_machine : relais du mandrin selon MANDRIN_RELAIS_SERRE (0 depuis le 16/12 : serré = relais coupé)
        self.assertEqual(pcb.ev_alimentee("mandrin"), cfg.MANDRIN_RELAIS_SERRE == 1)
        self.assertTrue(pcb.ev_alimentee("coupe"))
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
                    with self.assertRaises(vc.ErreurRPi) as ctx:
                        client.coupe()                        # 80 mm : avant l'intermédiaire (150)
                    self.assertEqual(ctx.exception.code, "E15")
                    client.translation_abs(200.0)             # entre l'intermédiaire et la coupe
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


def programme_simule(test, **patches):
    """Lance main.py --simulation dans un fil ; renvoie le port. Arrêt à la fin du test."""
    port = port_libre()
    fin, codes = threading.Event(), []
    for patch in (config_isolee(), mock.patch("builtins.print"),
                  *(mock.patch.object(rt, nom, valeur) for nom, valeur in patches.items())):
        patch.start()
        test.addCleanup(patch.stop)
    fil = threading.Thread(target=lambda: codes.append(programme.main(
        ["--simulation", "--port", str(port), "--sans-console"], fin)), daemon=True)
    fil.start()

    def arreter():
        fin.set()
        fil.join(10)
        journal.fermer_journal()
        test.assertEqual(codes, [0])
    test.addCleanup(arreter)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            time.sleep(0.05)          # le serveur libère la place du client fermé
            return port
        except OSError:
            time.sleep(0.1)
    test.fail("programme simulé injoignable")


class LigneBrute:
    """Liaison TCP sans client : pour envoyer des messages faux."""

    def __init__(self, port):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.f = self.s.makefile("r", encoding="utf-8", newline="\n")

    def envoyer(self, texte):
        self.s.sendall((texte + "\n").encode("utf-8"))

    def lire(self, type_=None, delai=5.0):
        """Prochain message (du type demandé : les EVT sont sautés)."""
        limite = time.monotonic() + delai
        while time.monotonic() < limite:
            ligne = self.f.readline()
            if not ligne:
                raise ConnectionError("liaison fermée par la RPi")
            msg = json.loads(ligne)
            if type_ is None or msg.get("type") == type_:
                return msg
        raise TimeoutError(type_)

    def hello(self, session="essai"):
        self.envoyer(json.dumps({"type": "HELLO", "version": cfg.VERSION_PROTOCOLE, "session": session,
                                 "heure_pc": "2026-12-14T21:00:00.000+01:00"}))
        return self.lire("HELLO")

    def fermer(self):
        self.f.close()                  # sinon le socket reste ouvert (makefile le garde)
        self.s.close()


def service_tesnim(test, course=300.0, evts=None, chemin_mouvement=None):
    """Son Service (sous-classe ServiceVitis) sur faux matériel, réglages de simulation."""
    for patch in (config_isolee(),):
        patch.start()
        test.addCleanup(patch.stop)
    appliquer_reglages_simulateur()
    cfg.COURSE_NOMINALE_MM = course
    d = tempfile.TemporaryDirectory()
    test.addCleanup(d.cleanup)
    tesnim = rt.charger()
    rt.appliquer(tesnim, Path(d.name) / "e.json", Path(d.name) / "o.csv")
    pcb = MaterielSimule(CablageSimule(course_mm=300.0, position_initiale_mm=50.0))
    m = MaterielVitis(pcb, chemin_mouvement=chemin_mouvement)
    m.demarrer()
    test.addCleanup(m.fermer)
    vus = evts if evts is not None else []
    service = tesnim.Service(m, lambda code, detail: vus.append((code, detail)))
    service.demarrer()
    return tesnim, service


class Relecture(unittest.TestCase):
    """Contournements de la relecture N2 (RELECTURE_SERVEUR_TESNIM.md), sans toucher son fichier."""

    def test_n2_message_mal_forme_fil_vivant(self):
        port = programme_simule(self)
        lien = LigneBrute(port)
        self.addCleanup(lien.fermer)
        lien.hello()
        for texte, code in (("[1]", "E01"), ('{"type": "ORDRE", "id": 1, "ordre": 0, "params": [1]}', "E03"),
                            ('{"type": "ORDRE", "id": [1], "ordre": 0}', "E03"),
                            ('{"type": "ORDRE", "id": 2, "ordre": "0"}', "E02"),
                            ('{"type": "ORDRE", "id": 3, "ordre": 4, "params": {"angle_deg": NaN}}', "E03")):
            lien.envoyer(texte)
            self.assertEqual(lien.lire("ERR")["code"], code, texte)
        lien.envoyer('{"type": "ORDRE", "id": 4, "ordre": 0}')
        self.assertEqual(lien.lire("DONE")["id"], 4)               # le fil de lecture vit encore

    def test_n1_fermeture_pendant_un_ordre_arrete(self):
        port = programme_simule(self)
        lien = LigneBrute(port)
        lien.hello()
        lien.envoyer('{"type": "ORDRE", "id": 1, "ordre": 4, "params": {"angle_deg": 3000}}')
        self.assertEqual(lien.lire("ACK")["id"], 1)
        time.sleep(0.3)
        lien.fermer()
        time.sleep(0.5)
        lien = LigneBrute(port)
        self.addCleanup(lien.fermer)
        etat = lien.hello()["etat"]
        self.assertIn("E24", etat["defauts"])
        self.assertIsNone(etat["ordre_en_cours"])
        angle = etat["angle_deg"]
        time.sleep(0.3)
        lien.envoyer('{"type": "ORDRE", "id": 2, "ordre": 0}')
        self.assertEqual(lien.lire("DONE")["etat"]["angle_deg"], angle)   # plus rien ne tourne

    def test_n4_liaison_muette_place_liberee(self):
        port = programme_simule(self, SOCKET_DELAI_FACTEUR=0.2)    # 0,6 s au lieu de 6 s
        lien = LigneBrute(port)
        self.addCleanup(lien.fermer)
        lien.hello()
        with self.assertRaises(ConnectionError):
            lien.lire(delai=3.0)                                   # la RPi ferme la liaison muette
        lien2 = LigneBrute(port)
        self.addCleanup(lien2.fermer)
        self.assertEqual(lien2.hello()["type"], "HELLO")           # place libérée

    def test_n3_mandrin_inconnu_apres_arret(self):
        tesnim, service = service_tesnim(self)
        service.etat["mandrin"] = "serre"
        threading.Timer(0.1, service.stop.set).start()
        with self.assertRaises(tesnim.ErreurOrdre):
            service.executer(6, {"duree_s": 1.0})
        self.assertEqual(service.etat["mandrin"], "inconnu")
        service.stop.clear()
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.verifier(7, {})
        self.assertEqual(ctx.exception.code, "E13")                # coupe refusée

    def test_n5_horloge_monotone(self):
        tesnim, _ = service_tesnim(self)
        self.assertLess(abs(tesnim.time.time() - time.monotonic()), 1.0)
        self.assertIs(tesnim.time.sleep, time.sleep)

    def test_n9_cible_sous_le_jeu_en_descendant(self):
        tesnim, service = service_tesnim(self)
        service.etat.update(origine_faite=True, position_mm=50.0)
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.verifier(2, {"position_mm": tesnim.JEU_MM / 2})
        self.assertEqual(ctx.exception.code, "E11")
        service.verifier(2, {"position_mm": tesnim.JEU_MM})
        service.etat["position_mm"] = 0.0
        service.verifier(2, {"position_mm": tesnim.JEU_MM / 2})   # en montant : permis

    def test_n10_un_seul_evt_par_defaut(self):
        evts = []
        _, service = service_tesnim(self, evts=evts)
        for _ in range(5):
            service.defaut("E22", "deux galets")
        self.assertEqual([c for c, _ in evts], ["DEFAUT"])
        self.assertEqual(service.etat["mode"], "DEFAUT")

    def test_n11_vrai_code_de_l_arret(self):
        tesnim, service = service_tesnim(self)

        def depasse():
            service.defaut("E25", "trop long")
            service.stop.set()
        threading.Timer(0.2, depasse).start()
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.executer(4, {"angle_deg": 3000.0, "vitesse_deg_s": cfg.vitesse_max_deg_s()})
        self.assertEqual(ctx.exception.code, "E25")

    def test_n15_nombres_finis_durees_bornees(self):
        tesnim, service = service_tesnim(self)
        for n, p in ((4, {"angle_deg": math.nan}), (4, {"angle_deg": 10.0, "stabilisation_s": -1.0}),
                     (5, {"duree_s": rt.DUREE_PARAMETRE_MAX_S + 1}), (7, {"duree_coupe_s": math.inf})):
            service.etat["mandrin"] = "serre"
            with self.assertRaises(tesnim.ErreurOrdre, msg=str(p)) as ctx:
                service.verifier(n, p)
            self.assertEqual(ctx.exception.code, "E03", str(p))

    def test_n6_depart_et_cible_notes_avant(self):
        notes = []
        original = MaterielVitis._noter_mouvement

        def espion(materiel, axe, *args, **kwargs):
            if axe is not None:
                notes.append(dict(materiel._destination or {}))
            return original(materiel, axe, *args, **kwargs)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(MaterielVitis, "_noter_mouvement", espion):
            chemin = Path(d) / "mouvement.json"
            _, service = service_tesnim(self, chemin_mouvement=chemin)
            service.etat.update(origine_faite=True, position_mm=50.0)
            service.executer(2, {"position_mm": 40.0, "vitesse_mm_s": cfg.vitesse_max_mm_s()})
            self.assertFalse(chemin.exists())                     # effacé à la fin
        self.assertTrue(notes)
        for note in notes:                                        # 2 trains (rattrapage du jeu)
            self.assertEqual((note["depart"], note["cible"]), (50.0, 40.0))

    def test_n7_reponse_sous_la_session_de_l_ordre(self):
        tesnim, service = service_tesnim(self)
        serveur = tesnim.Serveur(service.m, "127.0.0.1", 0)
        serveur.session = "A"
        fil = threading.Thread(target=serveur._executer, args=(7, 6, {"duree_s": 0.3}, 5.0))
        fil.start()
        time.sleep(0.05)
        serveur.session = "B"                                     # le PC a redémarré
        fil.join(5)
        self.assertIn(("A", 7), serveur.service.reponses)
        self.assertNotIn(("B", 7), serveur.service.reponses)


class OrigineEnDeuxPasses(unittest.TestCase):
    """Écart n° 8 : ordre 1 en 2 passes (recherche, recul, passe lente), son fichier intact."""

    def preparer(self, apres_degagement=None):
        """Service sur faux matériel ; les trains de translation sont notés (pas, sens, mm/s).
        apres_degagement(pcb) : appelé après le 1er train vers + (le dégagement)."""
        tesnim, service = service_tesnim(self)
        pcb, trains = service.m.pcb, []
        impulsions = service.m.impulsions

        def espion(axe, n_pas, sens_positif, frequence_hz, stop, progression):
            if axe == tesnim.TRANSLATION:
                trains.append((n_pas, sens_positif, frequence_hz / cfg.pas_par_mm()))
            faits = impulsions(axe, n_pas, sens_positif, frequence_hz, stop, progression)
            if apres_degagement and sens_positif and sum(1 for t in trains if t[1]) == 1:
                apres_degagement(pcb)
            return faits
        service.m.impulsions = espion
        service.etat["position_mm"] = None                        # position inconnue (banc)
        return tesnim, service, pcb, trains

    def test_deux_passes_lente_en_dernier_arret_sur_le_galet(self):
        tesnim, service, pcb, trains = self.preparer()
        cfg.VITESSE_ORIGINE_LENTE_MM_S = 1.0      # simulation : 10 mm/s = recherche ; remis par config_isolee
        q = service.verifier(1, {})
        res = service.executer(1, q)
        vers_origine = [t for t in trains if not t[1]]
        self.assertEqual(len(vers_origine), 2, trains)            # recherche puis passe lente
        self.assertAlmostEqual(vers_origine[0][2], cfg.VITESSE_ORIGINE_RECHERCHE_MM_S)
        self.assertAlmostEqual(vers_origine[1][2], cfg.VITESSE_ORIGINE_LENTE_MM_S)
        i_lente = trains.index(vers_origine[1])
        self.assertTrue(any(t[1] for t in trains[:i_lente]))      # recul avant la passe lente
        self.assertTrue(all(t[1] for t in trains[i_lente + 1:]))  # puis on quitte le capteur en montant
        self.assertEqual(res["position_mm"], rt.SORTIE_CAPTEUR_MM)
        self.assertTrue(service.etat["origine_faite"])
        self.assertFalse(service.etat["position_douteuse"])
        # 0 fixé sur l'arrêt lent : position réelle = position annoncée à 0,05 mm près
        # (tolérance du cycle côté PC).
        self.assertAlmostEqual(pcb.position_mm(), rt.SORTIE_CAPTEUR_MM, delta=0.05)
        self.assertFalse(pcb.sortie_de_course)

    def test_position_connue_vitesse_de_l_ordre(self):
        tesnim, service, pcb, trains = self.preparer()
        service.etat["position_mm"] = 50.0
        service.executer(1, service.verifier(1, {"vitesse_mm_s": cfg.VITESSE_ORIGINE_RAPIDE_MM_S}))
        vers_origine = [t for t in trains if not t[1]]
        self.assertAlmostEqual(vers_origine[0][2], cfg.VITESSE_ORIGINE_RAPIDE_MM_S)
        self.assertAlmostEqual(vers_origine[-1][2], cfg.VITESSE_ORIGINE_LENTE_MM_S)

    def test_deja_sur_le_galet_degagement_puis_passe_lente(self):
        tesnim, service, pcb, trains = self.preparer()
        pcb.pas_translation = 0
        pcb._mettre_a_jour_galets()
        service.lire_entrees()
        service.executer(1, service.verifier(1, {}))
        self.assertTrue(trains[0][1])                             # d'abord vers + (dégagement)
        vers_origine = [t for t in trains if not t[1]]
        self.assertEqual(len(vers_origine), 1)
        self.assertAlmostEqual(vers_origine[0][2], cfg.VITESSE_ORIGINE_LENTE_MM_S)

    def test_e21_galet_jamais_vu(self):
        tesnim, service, pcb, trains = self.preparer()
        tesnim.COURSE_MAX_MM = 20.0                               # recherche courte (départ à 50 mm)
        pcb.forces[cfg.CAPTEUR_ORIGINE] = False
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.executer(1, service.verifier(1, {}))
        self.assertEqual(ctx.exception.code, "E21")
        self.assertIn("E21", service.etat["defauts"])
        self.assertFalse(service.etat["origine_faite"])
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:       # E14 tant que non acquitté
            service.verifier(1, {})
        self.assertEqual(ctx.exception.code, "E14")

    def test_e21_passe_lente_sans_galet(self):
        tesnim, service, pcb, trains = self.preparer(
            apres_degagement=lambda pcb: pcb.forces.__setitem__(cfg.CAPTEUR_ORIGINE, False))
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.executer(1, service.verifier(1, {}))
        self.assertEqual(ctx.exception.code, "E21")
        self.assertFalse(service.etat["origine_faite"])

    def test_e22_galet_colle(self):
        tesnim, service, pcb, trains = self.preparer()
        pcb.forces[cfg.CAPTEUR_ORIGINE] = True
        service.lire_entrees()
        with self.assertRaises(tesnim.ErreurOrdre) as ctx:
            service.executer(1, service.verifier(1, {}))
        self.assertEqual(ctx.exception.code, "E22")
        self.assertLessEqual(sum(t[0] for t in trains if t[1]) / cfg.pas_par_mm(), cfg.DEGAGEMENT_MAX_MM + 1e-6)

    def test_duree_max_couvre_les_2_passes(self):
        tesnim, service = service_tesnim(self)
        service.etat["position_mm"] = None
        q = service.verifier(1, {})
        attendu = rt.duree_max_origine(tesnim, cfg.VITESSE_ORIGINE_RECHERCHE_MM_S, q["vitesse_mm_s"])
        self.assertGreaterEqual(service.duree_max(1, q), attendu)
        self.assertIn("duree_max", rt.FONCTIONS_SERVICE)


class ClientDeTesnim(unittest.TestCase):
    """Dialogue complet avec son client du PC (machine/…/rpi_v1.py, lu sans le modifier).
    Sauté sur la RPi, qui n'a pas machine/."""

    def test_dialogue_rpi_v1(self):
        if not CLIENT_TESNIM.is_file():
            self.skipTest("client de Tesnim absent (machine/ pas sur cette machine)")
        spec = importlib.util.spec_from_file_location("rpi_v1_essai", CLIENT_TESNIM)
        rpi_v1 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rpi_v1)
        port = programme_simule(self)
        client = rpi_v1.ClientRPi("127.0.0.1", port)
        client.connecter()
        self.addCleanup(client.fermer)
        self.assertEqual(client.lire_etat()["mode"], "PRET")
        with self.assertRaises(rpi_v1.ErreurRPi) as ctx:
            client.translation_abs(10.0)
        self.assertEqual(ctx.exception.code, "E10")
        client.origine()
        self.assertAlmostEqual(client.translation_abs(120.0)["position_mm"], 120.0)
        self.assertAlmostEqual(client.translation_rel(-40.0)["position_mm"], 80.0)
        self.assertAlmostEqual(client.rotation_rel(90.0)["angle_deg"], 90.0)
        self.assertEqual(client.zero_rotation()["angle_deg"], 0.0)
        client.mandrin_serrer()
        client.translation_abs(200.0)                 # zone de coupe (D Julien 15/12)
        self.assertEqual(client.coupe()["lame"], "haute")
        client.mandrin_desserrer()
        client.arret()
        self.assertEqual(client.acquitter()["defauts"], [])
        with self.assertRaises(rpi_v1.ErreurRPi) as ctx:
            client.translation_abs(1000.0)
        self.assertEqual(ctx.exception.code, "E11")
        time.sleep(1.5)                                           # ses PING tiennent la liaison
        self.assertEqual(client.lire_etat()["defauts"], [])


if __name__ == "__main__":
    unittest.main()
