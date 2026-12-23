# -*- coding: utf-8 -*-
"""Tests de base.py : état persistant atomique, bilan au démarrage, base SQLite
(ordres, id déjà reçu, événements, mesures, base corrompue). Tâche N3 (10/12/2026)."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import _commun  # noqa: F401  (chemin vers vitis_rpi)
from vitis_rpi import base as b


class DossierTemporaire(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class TestEtatPersistant(DossierTemporaire):
    def test_aller_retour(self):
        chemin = self.dossier / "sous" / "etat.json"     # dossier créé s'il manque
        etat = b.EtatPersistant(position_mm=12.5, destination_mm=80.0, origine_faite=True,
                                en_mouvement=True, angle_deg=-90.0)
        b.ecrire_etat(etat, chemin)
        relu = b.lire_etat(chemin)
        self.assertEqual(relu.position_mm, 12.5)
        self.assertEqual(relu.destination_mm, 80.0)
        self.assertTrue(relu.origine_faite)
        self.assertTrue(relu.en_mouvement)
        self.assertEqual(relu.angle_deg, -90.0)
        self.assertTrue(relu.heure)                       # heure remplie à l'écriture

    def test_pas_de_fichier_temporaire_restant(self):
        chemin = self.dossier / "etat.json"
        b.ecrire_etat(b.EtatPersistant(position_mm=1.0), chemin)
        b.ecrire_etat(b.EtatPersistant(position_mm=2.0), chemin)
        self.assertEqual(sorted(p.name for p in self.dossier.iterdir()), ["etat.json"])
        self.assertEqual(b.lire_etat(chemin).position_mm, 2.0)

    def test_echec_d_ecriture_garde_l_ancien_etat(self):
        """Coupure simulée pendant l'écriture : l'ancien fichier reste entier."""
        chemin = self.dossier / "etat.json"
        b.ecrire_etat(b.EtatPersistant(position_mm=10.0), chemin)
        with mock.patch.object(b.os, "replace", side_effect=OSError("disque")):
            with self.assertRaises(OSError):
                b.ecrire_etat(b.EtatPersistant(position_mm=99.0), chemin)
        self.assertEqual(b.lire_etat(chemin).position_mm, 10.0)

    def test_fichier_absent(self):
        with self.assertRaises(b.ErreurEtat):
            b.lire_etat(self.dossier / "absent.json")

    def test_fichiers_invalides(self):
        chemin = self.dossier / "etat.json"
        cas = ["{pas du json", "[]", '{"origine_faite": true}',
               '{"origine_faite": 1, "en_mouvement": false}',
               '{"origine_faite": true, "en_mouvement": false, "position_mm": "12"}',
               '{"origine_faite": true, "en_mouvement": false, "position_mm": true}',
               '{"origine_faite": true, "en_mouvement": false, "position_mm": NaN}']
        for texte in cas:
            with self.subTest(texte=texte):
                chemin.write_text(texte, encoding="utf-8")
                with self.assertRaises(b.ErreurEtat):
                    b.lire_etat(chemin)

    def test_octets_invalides(self):
        chemin = self.dossier / "etat.json"
        chemin.write_bytes(b"\xff\xfe\x00garbage")
        with self.assertRaises(b.ErreurEtat):
            b.lire_etat(chemin)


class TestBilanDemarrage(DossierTemporaire):
    def bilan(self, **champs):
        chemin = self.dossier / "etat.json"
        b.ecrire_etat(b.EtatPersistant(**champs), chemin)
        return b.bilan_demarrage(chemin)

    def test_arret_propre_fiable(self):
        r = self.bilan(position_mm=50.0, destination_mm=50.0, origine_faite=True,
                       en_mouvement=False, angle_deg=30.0)
        self.assertTrue(r.fiable)
        self.assertEqual(r.position_mm, 50.0)
        self.assertEqual(r.intervalle_mm, (50.0, 50.0))
        self.assertFalse(r.origine_faite)          # toujours à refaire (LOGIQUE § 4)
        self.assertEqual(r.angle_deg, 0.0)         # remis à 0 au démarrage
        self.assertEqual(r.angle_precedent_deg, 30.0)

    def test_coupure_en_mouvement_intervalle(self):
        r = self.bilan(position_mm=120.0, destination_mm=40.0, origine_faite=True, en_mouvement=True)
        self.assertFalse(r.fiable)
        self.assertEqual(r.intervalle_mm, (40.0, 120.0))

    def test_coupure_en_mouvement_sans_destination(self):
        r = self.bilan(position_mm=120.0, origine_faite=True, en_mouvement=True)
        self.assertFalse(r.fiable)
        self.assertIsNone(r.intervalle_mm)

    def test_sans_origine_pas_fiable(self):
        r = self.bilan(position_mm=120.0, origine_faite=False, en_mouvement=False)
        self.assertFalse(r.fiable)
        self.assertIsNone(r.intervalle_mm)

    def test_position_inconnue(self):
        r = self.bilan(position_mm=None, origine_faite=False)
        self.assertFalse(r.fiable)
        self.assertIsNone(r.position_mm)

    def test_fichier_absent_ou_corrompu(self):
        self.assertFalse(b.bilan_demarrage(self.dossier / "absent.json").fiable)
        chemin = self.dossier / "etat.json"
        chemin.write_text("{", encoding="utf-8")
        r = b.bilan_demarrage(chemin)
        self.assertFalse(r.fiable)
        self.assertIn("inconnu", r.raison)


class TestBase(DossierTemporaire):
    def setUp(self):
        super().setUp()
        self.base = b.Base(self.dossier / "donnees" / "vitis.db")
        self.base.ouvrir()

    def tearDown(self):
        self.base.fermer()
        super().tearDown()

    def test_cycle_d_un_ordre(self):
        capteurs = {"fdc_origine": False, "fdc_coupe": False, "intermediaire": True}
        self.base.nouvel_ordre("S1", 17, 2, {"position_mm": 120.0, "vitesse_mm_s": 1.0},
                               position_mm=10.0, angle_deg=0.0, capteurs=capteurs)
        self.assertEqual(self.base.retrouver_ordre("S1", 17)["statut"], b.STATUT_RECU)
        ack = {"type": "ACK", "id": 17, "duree_max_s": 140.0}
        self.base.ordre_accepte("S1", 17, ack)
        self.assertEqual(self.base.retrouver_ordre("S1", 17)["statut"], b.STATUT_EN_COURS)
        reponse = {"type": "DONE", "id": 17, "resultat": {"position_mm": 120.0, "pas": 117333}}
        self.base.ordre_termine("S1", 17, reponse, position_mm=120.0, angle_deg=0.0,
                                capteurs=capteurs, pas=117333)
        o = self.base.retrouver_ordre("S1", 17)
        self.assertEqual(o["statut"], b.STATUT_DONE)
        self.assertEqual(o["parametres"]["position_mm"], 120.0)
        self.assertEqual(o["ack"], ack)
        self.assertEqual(o["reponse"], reponse)
        self.assertEqual(o["capteurs_debut"], capteurs)
        self.assertEqual(o["pas"], 117333)
        self.assertIsNone(o["code_erreur"])
        self.assertTrue(o["recu"] and o["acquitte"] and o["fin"])

    def test_refus_sans_ack(self):
        self.base.nouvel_ordre("S1", 3, 2, {"position_mm": -5})
        self.base.ordre_termine("S1", 3, {"type": "ERR", "id": 3, "code": "E11", "message": "hors course"})
        o = self.base.retrouver_ordre("S1", 3)
        self.assertEqual(o["statut"], b.STATUT_ERR)
        self.assertEqual(o["code_erreur"], "E11")
        self.assertIsNone(o["acquitte"])

    def test_id_deja_recu_jamais_refait(self):
        self.base.nouvel_ordre("S1", 5, 7, {})
        self.base.ordre_termine("S1", 5, {"type": "DONE", "id": 5})
        with self.assertRaises(b.IdDejaRecu) as contexte:
            self.base.nouvel_ordre("S1", 5, 7, {})
        self.assertEqual(contexte.exception.enregistrement["reponse"], {"type": "DONE", "id": 5})
        # même id dans une autre session : nouvel ordre
        self.base.nouvel_ordre("S2", 5, 7, {})

    def test_id_deja_recu_en_cours(self):
        self.base.nouvel_ordre("S1", 6, 1, {})
        self.base.ordre_accepte("S1", 6, {"type": "ACK", "id": 6})
        with self.assertRaises(b.IdDejaRecu) as contexte:
            self.base.nouvel_ordre("S1", 6, 1, {})
        enr = contexte.exception.enregistrement
        self.assertEqual(enr["statut"], b.STATUT_EN_COURS)
        self.assertEqual(enr["ack"], {"type": "ACK", "id": 6})

    def test_maj_d_un_ordre_absent(self):
        with self.assertRaises(b.ErreurBase):
            self.base.ordre_accepte("S1", 999, {})
        self.base.nouvel_ordre("S1", 1, 0, {})
        with self.assertRaises(b.ErreurBase):
            self.base.ordre_termine("S1", 1, {"type": "ACK"})

    def test_marquer_interrompus(self):
        self.base.nouvel_ordre("S1", 1, 2, {})
        self.base.nouvel_ordre("S1", 2, 2, {})
        self.base.ordre_accepte("S1", 2, {})
        self.base.nouvel_ordre("S1", 3, 0, {})
        self.base.ordre_termine("S1", 3, {"type": "DONE"})
        self.assertEqual(self.base.marquer_interrompus(), 2)
        statuts = {o["id_ordre"]: o["statut"] for o in self.base.derniers_ordres()}
        self.assertEqual(statuts, {1: b.STATUT_INTERROMPU, 2: b.STATUT_INTERROMPU, 3: b.STATUT_DONE})

    def test_derniers_ordres_ordre_decroissant(self):
        for i in range(1, 6):
            self.base.nouvel_ordre("S1", i, 0, {})
        self.assertEqual([o["id_ordre"] for o in self.base.derniers_ordres(3)], [5, 4, 3])

    def test_sessions(self):
        self.base.enregistrer_session("2026-12-14T09:30", heure_pc="2026-12-14T09:30:00.120+01:00",
                                      ecart_s=0.12)
        ligne = self.base._executer("SELECT * FROM sessions").fetchone()
        self.assertEqual(ligne["session"], "2026-12-14T09:30")
        self.assertAlmostEqual(ligne["ecart_s"], 0.12)

    def test_evenements_et_mesures(self):
        self.base.ajouter_evenement("CAPTEUR", {"nom": "fdc_origine", "actionne": True}, session="S1")
        self.base.ajouter_evenement("DEFAUT", {"position_mm": 3.2}, code="E20")
        self.base.ajouter_mesure("distance_arret_mm", 0.12, "mm", {"vitesse_mm_s": 1.0})
        self.assertTrue(self.base.vider())
        evts = self.base.evenements()
        self.assertEqual([e["type"] for e in evts], ["DEFAUT", "CAPTEUR"])
        self.assertEqual(evts[0]["code"], "E20")
        self.assertEqual(self.base.evenements(type_evenement="CAPTEUR")[0]["details"]["nom"],
                         "fdc_origine")
        m = self.base.mesures("distance_arret_mm")[0]
        self.assertEqual((m["valeur"], m["unite"]), (0.12, "mm"))

    def test_ecritures_concurrentes(self):
        """Plusieurs fils écrivent en même temps : rien de perdu."""
        def ecrire(n):
            for i in range(50):
                self.base.ajouter_evenement("CAPTEUR", {"fil": n, "i": i})
                self.base.ajouter_mesure("m", float(i))

        def ordres():
            for i in range(50):
                self.base.nouvel_ordre("S", i, 0, {})
                self.base.ordre_termine("S", i, {"type": "DONE", "id": i})

        fils = [threading.Thread(target=ecrire, args=(n,)) for n in range(4)]
        fils.append(threading.Thread(target=ordres))
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertTrue(self.base.vider())
        self.assertEqual(len(self.base.evenements(nombre=1000)), 200)
        self.assertEqual(len(self.base.mesures(nombre=1000)), 200)
        self.assertEqual(len(self.base.derniers_ordres(1000)), 50)
        self.assertEqual(self.base.echecs_ecriture, 0)

    def test_echec_d_evenement_ne_tue_pas_le_fil(self):
        with mock.patch.object(self.base, "_executer", side_effect=b.ErreurBase("disque plein")):
            with self.assertLogs("vitis_rpi.base", level="ERROR"):
                self.base.ajouter_evenement("X")
                self.assertTrue(self.base.vider())
        self.assertEqual(self.base.echecs_ecriture, 1)
        self.base.ajouter_evenement("Y")
        self.assertTrue(self.base.vider())
        self.assertEqual(self.base.evenements()[0]["type"], "Y")

    def test_persistance_apres_reouverture(self):
        self.base.nouvel_ordre("S1", 1, 4, {"angle_deg": 90})
        self.base.ajouter_evenement("HELLO")
        self.base.fermer()
        self.base = b.Base(self.dossier / "donnees" / "vitis.db")
        self.base.ouvrir()
        self.assertIsNotNone(self.base.retrouver_ordre("S1", 1))
        self.assertEqual(len(self.base.evenements()), 1)

    def test_base_fermee(self):
        self.base.fermer()
        with self.assertRaises(b.ErreurBase):
            self.base.nouvel_ordre("S1", 1, 0, {})
        self.base.fermer()      # deuxième fermeture sans effet


class TestBaseCorrompue(DossierTemporaire):
    def test_base_illisible_mise_de_cote(self):
        chemin = self.dossier / "vitis.db"
        chemin.write_bytes(b"ceci n'est pas une base SQLite" * 100)
        base = b.Base(chemin)
        with self.assertLogs("vitis_rpi.base", level="ERROR"):
            base.ouvrir()
        try:
            self.assertIsNotNone(base.base_mise_de_cote)
            self.assertTrue(base.base_mise_de_cote.exists())
            base.nouvel_ordre("S1", 1, 0, {})          # base neuve utilisable
        finally:
            base.fermer()

    def test_version_de_schema_differente(self):
        chemin = self.dossier / "vitis.db"
        base = b.Base(chemin)
        base.ouvrir()
        base._executer("UPDATE meta SET valeur='99' WHERE cle='version_schema'")
        base.fermer()
        base = b.Base(chemin)
        with self.assertLogs("vitis_rpi.base", level="ERROR"):
            base.ouvrir()
        try:
            self.assertIsNotNone(base.base_mise_de_cote)
        finally:
            base.fermer()


class TestDivers(unittest.TestCase):
    def test_heure_iso_avec_fuseau(self):
        h = b.maintenant_iso()
        self.assertRegex(h, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d$")

    def test_json_accents(self):
        self.assertEqual(json.loads(b._json({"message": "fin de course"})), {"message": "fin de course"})
        self.assertIn("é", b._json({"m": "é"}))


if __name__ == "__main__":
    unittest.main()
