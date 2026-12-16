# -*- coding: utf-8 -*-
"""
materiel_tesnim.py : les fonctions « A FAIRE (Julien) » du programme de Tesnim.

Le programme de la RPi est le fichier de Tesnim, pris tel quel (rpi/tesnim/,
D 14/12/2026). Il attend une classe Materiel à 7 fonctions. Celle-ci les remplit
avec les couches déjà essayées au banc :
  - materiel.py   : I2C, MCP23017, GPIO (relais, DIR, ENA, PUL, entrées) ;
  - impulsions.py : pas des moteurs (rampes, budget de pas, arrêt au pas suivant) ;
  - config.py     : brochage, sens, contacts NO / NF.

Règle de Tesnim (en tête de sa classe) : ces fonctions ne décident rien. Les
vérifications de course, d'ordre et de protocole sont dans son Service.

Ajouté ici, hors de son contrat : fermer() (relais à 0, moteurs libres), appelée
par main.py à l'arrêt du programme.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

from vitis_rpi import config as cfg
from vitis_rpi import impulsions as imp
from vitis_rpi import journal
from vitis_rpi.axes import lire_capteurs_bruts
from vitis_rpi.materiel import PORTS, bit_de

_log = journal.obtenir("materiel_tesnim")

# Noms des axes chez Tesnim (TRANSLATION, ROTATION de son fichier) = noms de config.py.
FONCTIONS_DU_CONTRAT = ("demarrer", "impulsions", "lire_capteurs", "lire_puissance",
                        "electrovanne_mandrin", "electrovanne_lame", "tout_arreter")

PERIODE_PROGRESSION_S = 0.05     # son contrat : progression() au moins toutes les 0,1 s


# Nom du galet de coupe dans le protocole v1 et le fichier de Tesnim (PROTOCOLE.md § 7).
CLE_PROTOCOLE_COUPE = "fdc_fin"


class MaterielVitis:
    """Le Materiel du fichier de Tesnim, sur le PCB réel ou simulé.

    `pcb` : objet de materiel.creer_materiel() (Materiel réel ou MaterielSimule).
    """

    def __init__(self, pcb, chemin_mouvement: Path | None = None) -> None:
        self.pcb = pcb
        self.chemin_mouvement = chemin_mouvement
        self._ouvert = False
        self._verrou = threading.Lock()
        self._destination = None         # {axe, depart, cible} de l'ordre en cours (ServiceVitis)
        self._generateurs = {axe: imp.GenerateurImpulsions(pcb, cfg.DRIVER_DE_L_AXE[axe])
                             for axe in cfg.AXES}

    # ── 1. demarrer ─────────────────────────────────────────────────────────
    def demarrer(self) -> None:
        """Ouvre l'I2C et les GPIO : relais à 0, moteurs libres, PUL à 0.
        Appelée par main.py avant le serveur, puis par le Service de Tesnim : la
        2e fois ne fait rien."""
        with self._verrou:
            if not self._ouvert:
                self.pcb.ouvrir()
                self._ouvert = True

    # ── 2. impulsions ───────────────────────────────────────────────────────
    def impulsions(self, axe, n_pas, sens_positif, frequence_hz, stop, progression) -> int:
        """n_pas pas sur l'axe, bloquant. S'arrête (au pas suivant en méthode « fil », à la
        fin du palier en cours, ≤ DUREE_SEGMENT_TRAIN_S, en méthode « train ») si `stop` est posé,
        ou, en translation, sur le galet d'origine (vers le négatif) ou de fin (vers
        le positif). Renvoie les pas réellement faits."""
        if axe not in cfg.AXES:
            raise ValueError(f"axe {axe!r} inconnu (attendu {cfg.AXES})")
        n_pas = int(n_pas)
        if n_pas <= 0 or stop.is_set():
            return 0
        galet = None
        if axe == cfg.AXE_TRANSLATION:
            galet = cfg.CAPTEUR_COUPE if sens_positif else cfg.CAPTEUR_ORIGINE
            if lire_capteurs_bruts(self.pcb)[galet]:
                return 0                                  # déjà sur le galet : aucun pas
        self._exciter_moteurs()
        self._noter_mouvement(axe, n_pas, sens_positif)  # règle : noté AVANT le mouvement
        niveau_dir = cfg.DIR_SENS_POSITIF[axe] if sens_positif else 1 - cfg.DIR_SENS_POSITIF[axe]
        frequence = min(float(frequence_hz), float(cfg.FREQUENCE_PAS_MAX_SPS))
        gen = self._generateurs[axe]
        gen.lancer(niveau_dir, imp.profil_ferme_axe(axe, n_pas, frequence))

        periode_lecture = 1.0 / cfg.FREQUENCE_LECTURE_ENTREES_HZ
        lectures_galet = 0
        derniere_progression = time.monotonic()
        try:
            while gen.en_marche:
                if stop.is_set():
                    gen.demander_arret()
                elif galet is not None:
                    lectures_galet = lectures_galet + 1 if lire_capteurs_bruts(self.pcb)[galet] else 0
                    if lectures_galet >= cfg.CAPTEUR_LECTURES_ARRET:
                        gen.demander_arret()
                if time.monotonic() - derniere_progression >= PERIODE_PROGRESSION_S:
                    derniere_progression = time.monotonic()
                    progression(gen.pas)
                time.sleep(periode_lecture)
        except BaseException:
            gen.arreter()                                 # erreur I2C : jamais de pas sans surveillance
            raise
        if not gen.attendre_fin(cfg.ARRET_THREAD_MAX_S):
            gen.arreter()
        self._noter_mouvement(None)
        resultat = gen.resultat
        if resultat is not None and resultat.erreur is not None:
            raise RuntimeError(f"impulsions {axe} : {resultat.erreur}")
        if resultat is not None and not resultat.pas_exacts:
            # Train tx_pulse coupé de force : position douteuse, jamais rendue comme sûre.
            raise RuntimeError(f"impulsions {axe} : compte de pas incertain "
                               f"(train coupé, environ {resultat.pas} pas) : refaire l'origine")
        return gen.pas

    # ── 3. lire_capteurs ────────────────────────────────────────────────────
    def lire_capteurs(self) -> dict:
        """{"fdc_origine", "fdc_fin", "intermediaire"} : True = galet actionné (NO / NF de config.py).
        « fdc_fin » est le nom du protocole et du fichier de Tesnim pour le galet de COUPE
        (renommé chez nous le 15/12, CAPTEUR_COUPE = "fdc_coupe") : traduit ici."""
        etats = lire_capteurs_bruts(self.pcb)
        return {cfg.CAPTEUR_ORIGINE: etats[cfg.CAPTEUR_ORIGINE],
                CLE_PROTOCOLE_COUPE: etats[cfg.CAPTEUR_COUPE],
                cfg.CAPTEUR_INTERMEDIAIRE: etats[cfg.CAPTEUR_INTERMEDIAIRE]}

    # ── 4. lire_puissance ───────────────────────────────────────────────────
    def lire_puissance(self):
        """True = puissance présente, False = coupée, None = contact de KM1 non câblé."""
        if not cfg.KM1_CONTACT_PRESENT:
            return None
        entree = cfg.KM1_ENTREE
        niveau = bit_de(self.pcb.lire_ports(entree["mcp"])[PORTS[entree["port"]]], entree["bit"])
        return niveau == cfg.niveau_actionne(cfg.KM1_CONTACT)

    # ── 5. electrovanne_mandrin ─────────────────────────────────────────────
    def electrovanne_mandrin(self, serrer) -> None:
        """Relais du mandrin : niveau MANDRIN_RELAIS_SERRE = serré (copie vitis_machine, 16/12 : 0 ; Julien 14/12 : 1)."""
        serre = getattr(cfg, "MANDRIN_RELAIS_SERRE", 1)
        self.pcb.ecrire_relais(cfg.EV_BIT[cfg.EV_MANDRIN], serre if serrer else 1 - serre)

    # ── 6. electrovanne_lame ────────────────────────────────────────────────
    def electrovanne_lame(self, basse) -> None:
        """Relais de la coupe : 1 = lame basse (relevé au banc le 14/12)."""
        self.pcb.ecrire_relais(cfg.EV_BIT[cfg.EV_COUPE], 1 if basse else 0)

    # ── 7. tout_arreter ─────────────────────────────────────────────────────
    def tout_arreter(self) -> None:
        """Plus d'impulsions, au pas suivant. Électrovannes inchangées, moteurs excités
        (ils tiennent la branche)."""
        for gen in self._generateurs.values():
            gen.demander_arret()

    # ── Hors contrat : arrêt du programme ───────────────────────────────────
    def fermer(self) -> bool:
        """Arrêt des impulsions, puis relais à 0, moteurs libres, PUL à 0.
        True si l'état sûr est confirmé."""
        arretes = all(gen.arreter() for gen in self._generateurs.values())
        if not arretes:
            _log.error("un fil d'impulsions ne s'est pas arrêté à temps")
        with self._verrou:
            if not self._ouvert:
                return self.pcb.fermer()
            self._ouvert = False
        return self.pcb.fermer() and arretes

    def noter_destination(self, axe, depart=None, cible=None) -> None:
        """Hors contrat, appelée par ServiceVitis avant chaque ordre de mouvement :
        dernière position connue et destination (mm ou °), écrites avec chaque
        mouvement. axe = None : ordre fini."""
        self._destination = None if axe is None else {"axe_ordre": axe, "depart": depart, "cible": cible}

    def _noter_mouvement(self, axe, n_pas=0, sens_positif=True) -> None:
        """Règle de rpi/CLAUDE.md : le mouvement est écrit sur la carte SD avant de partir
        (axe, pas, sens, heure, et position de départ et cible de l'ordre), effacé à la fin. Le Service de Tesnim enregistre la
        position, lui, après chaque ordre. Un fichier encore présent au démarrage
        = coupure pendant un mouvement (main.py l'écrit au journal)."""
        if self.chemin_mouvement is None:
            return
        try:
            if axe is None:
                self.chemin_mouvement.unlink(missing_ok=True)
                return
            self.chemin_mouvement.parent.mkdir(parents=True, exist_ok=True)
            provisoire = self.chemin_mouvement.with_suffix(".tmp")
            donnees = {"axe": axe, "pas": n_pas, "sens_positif": bool(sens_positif),
                       "heure": datetime.now().astimezone().isoformat()}
            donnees.update(self._destination or {})
            provisoire.write_text(json.dumps(donnees), encoding="utf-8")
            os.replace(provisoire, self.chemin_mouvement)  # écriture atomique
        except OSError as erreur:
            _log.warning("mouvement non noté sur la carte SD : %s", erreur)

    def _exciter_moteurs(self) -> None:
        """Les deux moteurs excités au premier mouvement, jusqu'à l'arrêt du programme
        (comme axes.py : la rotation tient la branche pendant une translation)."""
        change = False
        for axe in cfg.AXES:
            driver = cfg.DRIVER_DE_L_AXE[axe]
            if not self.pcb.est_excite(driver):
                self.pcb.ecrire_ena(driver, True)
                change = True
        if change:
            time.sleep(cfg.MOTEUR_ENA_AVANT_DIR_S)
