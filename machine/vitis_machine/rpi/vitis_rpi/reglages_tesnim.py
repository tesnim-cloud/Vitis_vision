# -*- coding: utf-8 -*-
"""
reglages_tesnim.py : charge le fichier de Tesnim et lui impose les réglages de config.py.

Décision de Julien (14/12/2026) : le fichier de Tesnim est pris tel quel ; ses
valeurs par défaut sont à vérifier ; les réglages de la machine viennent de
config.py (une seule source). Son fichier n'est jamais modifié : les valeurs sont
remplacées en mémoire, au lancement, avant de créer son Serveur.

Contrat : les noms de la table REGLAGES, les 7 fonctions de sa classe Materiel et
les fonctions de son Service et de son Serveur que nos sous-classes entourent
(FONCTIONS_SERVICE, FONCTIONS_SERVEUR). Si une nouvelle version de son fichier
change un de ces noms, le programme refuse de démarrer (ErreurContrat) au lieu de
tourner avec une valeur oubliée.

Contournements de la relecture N2 (rpi/memoire/RELECTURE_SERVEUR_TESNIM.md), tous
dans ce fichier, par sous-classes (ServiceVitis, ServeurVitis) et par l'horloge
monotone : n° 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 15, 18. Son fichier reste intact.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import math
import threading
import time as _time
from datetime import datetime
from pathlib import Path

from vitis_rpi import config as cfg
from vitis_rpi import journal
from vitis_rpi.materiel_tesnim import FONCTIONS_DU_CONTRAT

FICHIER_TESNIM = cfg.RACINE_RPI / "tesnim" / "rpi_serveur_julien.py"
NOM_MODULE = "rpi_serveur_julien"


class ErreurContrat(Exception):
    """Le fichier de Tesnim ne correspond plus à ce que la RPi lui fournit."""


def charger(chemin: Path | None = None):
    """Importe le fichier de Tesnim (copie de rpi/tesnim/). Ne lance rien."""
    chemin = chemin or FICHIER_TESNIM
    if not chemin.is_file():
        raise ErreurContrat(f"fichier de Tesnim absent : {chemin}")
    spec = importlib.util.spec_from_file_location(NOM_MODULE, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def empreinte(chemin: Path | None = None) -> str:
    """SHA-256 (12 premiers caractères) : dit au journal quelle version tourne."""
    chemin = chemin or FICHIER_TESNIM
    return hashlib.sha256(chemin.read_bytes()).hexdigest()[:12]


def course_mm() -> float:
    """Son COURSE_MAX_MM : bornes des ordres 2 / 3 et recherche d'origine sur 1,1 fois
    cette valeur. Course non mesurée : course de recherche (config.py, « doit dépasser
    la course réelle »), pour l'origine seulement : ServiceVitis refuse alors les
    translations (E11) et ne donne aucune course dans l'état."""
    return float(cfg.COURSE_NOMINALE_MM if cfg.COURSE_NOMINALE_MM is not None
                 else cfg.COURSE_MAX_RECHERCHE_MM)


def reglages(chemin_etat: Path, chemin_journal_ordres: Path) -> dict:
    """{nom dans le fichier de Tesnim : valeur venue de config.py}."""
    t, r = cfg.AXE_TRANSLATION, cfg.AXE_ROTATION
    v_tr, stab = cfg.VITESSE_TRANSLATION_DEFAUT_MM_S, cfg.STABILISATION_DEFAUT_S
    return {
        "TRANSLATION": t,
        "ROTATION": r,
        "PAS_PAR_MM": cfg.pas_par_mm(),
        "PAS_PAR_DEG": cfg.pas_par_degre(),
        "SENS_POSITIF_TRANSLATION": cfg.DIR_SENS_POSITIF[t],
        "SENS_POSITIF_ROTATION": cfg.DIR_SENS_POSITIF[r],
        "COURSE_MAX_MM": course_mm(),
        "JEU_MM": cfg.DEPASSEMENT_APPROCHE_MM,
        # Son verifier() compare q.get("vitesse_mm_s", 1) à VITESSE_MAX_MM_S pour TOUS les
        # ordres : sous 1, les ordres sans vitesse (4, 5, 6, 7, 10) seraient refusés E03.
        # Borne mise à au moins 1 ici ; la vraie borne est vérifiée par ServiceVitis.
        "VITESSE_MAX_MM_S": max(cfg.vitesse_max_mm_s(), 1.0),
        "VITESSE_MAX_DEG_S": max(cfg.vitesse_max_deg_s(), 1.0),
        "ROTATION_MAX_DEG": cfg.ANGLE_MAX_PAR_ORDRE_DEG,
        "DELAI_LIAISON_S": cfg.CHIEN_DE_GARDE_S,
        "PERIODE_PROGRESSION_S": cfg.PERIODE_PROGRESSION_S,
        "FICHIER_ETAT": str(chemin_etat),
        "FICHIER_JOURNAL": str(chemin_journal_ordres),
        "DEFAUTS": {
            1: {"vitesse_mm_s": cfg.VITESSE_ORIGINE_RAPIDE_MM_S},
            2: {"vitesse_mm_s": v_tr, "stabilisation_s": stab},
            3: {"vitesse_mm_s": v_tr, "stabilisation_s": stab},
            4: {"vitesse_deg_s": cfg.VITESSE_ROTATION_DEFAUT_DEG_S, "stabilisation_s": stab},
            5: {"duree_s": cfg.TEMPS_MANOEUVRE_MANDRIN_S},
            6: {"duree_s": cfg.TEMPS_MANOEUVRE_MANDRIN_S},
            7: {"attente_avant_s": cfg.TEMPS_AVANT_COUPE_S, "duree_coupe_s": cfg.TEMPS_COUPE_S,
                "attente_apres_s": cfg.TEMPS_APRES_COUPE_S},
        },
    }


# Bornes des durées reçues du PC (écart n° 15 de la relecture N2).
DUREE_PARAMETRE_MAX_S = cfg.DUREE_EV_MAX_S      # ordres 5, 6, 7 : borne de config.py
STABILISATION_MAX_S = cfg.DUREE_EV_MAX_S        # [H] N3 14/12 : même borne (10 s), à vérifier
SOCKET_DELAI_FACTEUR = 2                        # [H] N3 14/12 : socket fermé après 2 × CHIEN_DE_GARDE_S sans rien
CODES_INTERRUPTION = ("E12", "E20", "E22", "E24", "E25")   # vrais codes d'un arrêt vu comme E23

# Fonctions de son fichier que nos sous-classes entourent : contrôlées au lancement.
FONCTIONS_SERVICE = ("verifier", "executer", "defaut", "_origine", "_mandrin",
                     "_translation_abs", "_rotation_rel")
FONCTIONS_SERVEUR = ("_lire", "_traiter", "repondre", "err", "_executer")

_log = journal.obtenir("tesnim")


class _HorlogeMonotone:
    """Remplace le module `time` dans son fichier (écart n° 5) : `time()` devient
    l'horloge monotone (ses `time.time()` ne servent qu'aux durées ; les heures
    passent par `datetime`). Tout le reste vient du vrai module `time`."""

    time = staticmethod(_time.monotonic)

    def __getattr__(self, nom):
        return getattr(_time, nom)


def _fini(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def service_vitis(module):
    """Sous-classe de son Service, installée à la place du sien (son Serveur crée
    `Service(...)` au lancement). Ajouts, sans toucher son fichier :
      - course non mesurée (COURSE_NOMINALE_MM = None) → translations 2 / 3 refusées
        E11, jamais bornées par une course inventée ; l'origine reste permise ;
      - vraie vitesse maximale (plafond des impulsions), que sa borne ne peut pas porter sous 1 ;
      - relecture N2 : n° 3 (mandrin « inconnu » pendant la manœuvre), n° 6 (départ et
        cible notés avant chaque mouvement), n° 9 (cible sous JEU_MM en descendant
        refusée), n° 10 (un seul EVT par défaut), n° 11 (vrai code d'un arrêt),
        n° 15 (nombres finis, durées bornées)."""
    base = module.Service

    class ServiceVitis(base):
        def verifier(self, n, p):
            q = super().verifier(n, p)               # ses refus d'abord (E10 avant E11)
            for cle, v in q.items():
                if not _fini(v):
                    raise module.ErreurOrdre("E03", f"{cle} : nombre fini attendu")
            for cle, v in q.items():
                if cle.endswith("_s") and not cle.startswith("vitesse"):
                    maxi = STABILISATION_MAX_S if cle == "stabilisation_s" else DUREE_PARAMETRE_MAX_S
                    if not 0 <= v <= maxi:
                        raise module.ErreurOrdre("E03", f"{cle} hors bornes (0 à {maxi:g} s)")
            for cle, maxi in (("vitesse_mm_s", cfg.vitesse_max_mm_s()), ("vitesse_deg_s", cfg.vitesse_max_deg_s())):
                if cle in q and q[cle] > maxi:
                    raise module.ErreurOrdre("E03", f"{cle} hors bornes (0 à {maxi:.3f}, plafond des impulsions)")
            if n in (2, 3) and cfg.COURSE_NOMINALE_MM is None:
                raise module.ErreurOrdre("E11", "course non mesurée : COURSE_NOMINALE_MM "
                                                "de config.py à relever (essai 3)")
            if n in (2, 3):
                depart = self.etat["position_mm"]
                cible = q["position_mm"] if n == 2 else depart + q["distance_mm"]
                if cible < depart and cible - module.JEU_MM < 0:
                    raise module.ErreurOrdre("E11", f"cible {cible:.3f} mm atteinte en descendant : le "
                                                    f"rattrapage du jeu ({module.JEU_MM} mm) passerait sous 0")
            return q

        def defaut(self, code, texte):
            """Un seul EVT DEFAUT par code tant qu'il n'est pas acquitté (n° 10)."""
            with self.verrou:
                deja = code in self.etat["defauts"]
                if deja:
                    self.etat["mode"] = "DEFAUT"
            if not deja:
                _log.warning("défaut %s : %s", code, texte)
                super().defaut(code, texte)

        def executer(self, n, q):
            with self.verrou:
                avant = len(self.etat["defauts"])
            try:
                return super().executer(n, q)
            except module.ErreurOrdre as e:
                if e.code == "E23":                  # n° 11 : arrêt causé par un défaut, pas par l'ordre 8
                    with self.verrou:
                        nouveaux = [c for c in self.etat["defauts"][avant:] if c in CODES_INTERRUPTION]
                    if nouveaux:
                        raise module.ErreurOrdre(nouveaux[-1], f"ordre interrompu (défaut {nouveaux[-1]})") from e
                raise
            finally:
                self._noter(None)

        def _noter(self, axe, depart=None, cible=None):
            noter = getattr(self.m, "noter_destination", None)
            if noter is not None:
                noter(axe, depart, cible)

        def _translation_abs(self, q):
            self._noter(module.TRANSLATION, self.etat["position_mm"], q["position_mm"])   # n° 6
            return super()._translation_abs(q)

        def _rotation_rel(self, q):
            self._noter(module.ROTATION, self.etat["angle_deg"], self.etat["angle_deg"] + q["angle_deg"])
            return super()._rotation_rel(q)

        def _origine(self, q):
            self._noter(module.TRANSLATION, self.etat["position_mm"], "origine")
            resultat = super()._origine(q)
            if cfg.COURSE_NOMINALE_MM is None:
                with self.verrou:
                    self.etat["course_mm"] = None
                resultat = {**resultat, "course_mm": None}
            return resultat

        def _mandrin(self, serrer, q):
            """État « inconnu » avant de commander l'électrovanne (n° 3) : un ordre 5 / 6
            interrompu ne laisse jamais « serre » sur un mandrin desserré."""
            with self.verrou:
                self.etat["mandrin"] = "inconnu"
            return super()._mandrin(serrer, q)

    ServiceVitis.__name__ = ServiceVitis.__qualname__ = "ServiceVitis"
    return ServiceVitis


def serveur_vitis(module):
    """Sous-classe de son Serveur (relecture N2) :
      - n° 2 : message mal formé → ERR E01 / E02 / E03, le fil de lecture survit ;
      - n° 1 : liaison fermée pendant un ordre → arrêt et défaut E24 ;
      - n° 4 : délai de lecture sur le socket (liaison à moitié ouverte), socket fermé ;
      - n° 7 : réponse rangée sous la session de l'ordre ;
      - n° 18 : écart d'heure PC / RPi écrit au journal sur HELLO."""
    base = module.Serveur

    class ServeurVitis(base):
        def __init__(self, *args, **kwargs):
            self._local = threading.local()
            super().__init__(*args, **kwargs)

        def _lire(self, c):
            try:
                c.settimeout(SOCKET_DELAI_FACTEUR * module.DELAI_LIAISON_S)
            except OSError:
                pass
            try:
                super()._lire(c)
            finally:
                try:
                    c.close()
                except OSError:
                    pass
                fil = self.fil_ordre
                if fil is not None and fil.is_alive():
                    _log.warning("liaison fermée pendant un ordre : arrêt (E24)")
                    self.service.defaut("E24", "liaison fermée par le PC pendant un ordre")
                    self.service.stop.set()           # après le défaut : l'ordre finit en E24 (n° 11)
                    self.service.m.tout_arreter()

        def _traiter(self, msg):
            if not isinstance(msg, dict):
                return self.err(None, None, "E01", "objet JSON attendu")
            if msg.get("type") == "HELLO":
                self._noter_heure(msg.get("heure_pc"))
            i = n = None
            if msg.get("type") == "ORDRE":
                i, n, p = msg.get("id"), msg.get("ordre"), msg.get("params")
                if i is not None and (isinstance(i, bool) or not isinstance(i, (int, str))):
                    return self.err(None, None, "E03", "id : entier ou texte attendu")
                if isinstance(n, bool) or not isinstance(n, int):
                    return self.err(i, None, "E02", f"ordre {n!r} : entier attendu")
                if p is not None and not isinstance(p, dict):
                    return self.err(i, n, "E03", "params : objet JSON attendu")
            try:
                return super()._traiter(msg)
            except Exception as e:                    # noqa: BLE001 : le fil de lecture doit survivre
                _log.exception("message non traité : %r", msg)
                try:
                    self.err(i, n, "E01", f"message non traité ({type(e).__name__})")
                except Exception:                     # noqa: BLE001
                    _log.exception("réponse E01 impossible")

        def _executer(self, i, n, q, duree):
            self._local.session = self.session        # session de l'ordre (n° 7)
            return super()._executer(i, n, q, duree)

        def repondre(self, msg):
            super().repondre(msg)
            session = getattr(self._local, "session", self.session)
            i = msg.get("id")
            if session != self.session and i is not None and msg.get("type") in ("DONE", "ERR"):
                cle = (self.session, i)
                if self.service.reponses.get(cle) is msg:
                    del self.service.reponses[cle]
                self.service.reponses[(session, i)] = msg

        def _noter_heure(self, heure_pc):
            try:
                ecart = (datetime.now().astimezone() - datetime.fromisoformat(heure_pc)).total_seconds()
            except (TypeError, ValueError):
                _log.info("HELLO sans heure_pc lisible : %r", heure_pc)
                return
            _log.info("HELLO : heure RPi − heure PC = %+.3f s", ecart)

    ServeurVitis.__name__ = ServeurVitis.__qualname__ = "ServeurVitis"
    return ServeurVitis


def verifier_contrat(module) -> None:
    """Lève ErreurContrat si le fichier ne correspond plus (noms, fonctions, version)."""
    manquants = [nom for nom in ("Serveur", "Service", "Materiel", "VERSION", "ErreurOrdre")
                 if not hasattr(module, nom)]
    if manquants:
        raise ErreurContrat("fichier de Tesnim : absent(s) : " + ", ".join(manquants))
    if module.VERSION != cfg.VERSION_PROTOCOLE:
        raise ErreurContrat(f"fichier de Tesnim en protocole v{module.VERSION}, "
                            f"config.py en v{cfg.VERSION_PROTOCOLE}")
    for classe, noms in (("Service", FONCTIONS_SERVICE), ("Serveur", FONCTIONS_SERVEUR)):
        for nom in noms:
            if not callable(getattr(getattr(module, classe), nom, None)):
                raise ErreurContrat(f"fichier de Tesnim : {classe}.{nom} absente")
    if getattr(module, "time", None) is not _time:
        raise ErreurContrat("fichier de Tesnim : module time non importé sous ce nom")
    for nom in FONCTIONS_DU_CONTRAT:
        if not callable(getattr(module.Materiel, nom, None)):
            raise ErreurContrat(f"fichier de Tesnim : Materiel.{nom} absente")
    fonctions = {nom for nom, _ in inspect.getmembers(module.Materiel, inspect.isfunction)
                 if not nom.startswith("_")}
    nouvelles = fonctions - set(FONCTIONS_DU_CONTRAT)
    if nouvelles:
        raise ErreurContrat("fichier de Tesnim : Materiel demande des fonctions nouvelles : "
                            + ", ".join(sorted(nouvelles)))
    if cfg.SENS_APPROCHE != +1:
        raise ErreurContrat("config.py : SENS_APPROCHE ≠ +1, or le fichier de Tesnim "
                            "arrive toujours sur la cible en montant")


def appliquer(module, chemin_etat: Path, chemin_journal_ordres: Path) -> dict:
    """Vérifie le contrat puis remplace les valeurs. Renvoie les anciennes valeurs
    (celles de Tesnim) pour le journal."""
    verifier_contrat(module)
    valeurs = reglages(chemin_etat, chemin_journal_ordres)
    absents = [nom for nom in valeurs if not hasattr(module, nom)]
    if absents:
        raise ErreurContrat("fichier de Tesnim : réglage(s) absent(s) : " + ", ".join(absents))
    ordres_inconnus = set(module.DEFAUTS) - set(valeurs["DEFAUTS"])
    if ordres_inconnus:
        raise ErreurContrat(f"fichier de Tesnim : DEFAUTS pour des ordres non réglés : {sorted(ordres_inconnus)}")
    for n, params in module.DEFAUTS.items():
        inconnus = set(params) - set(valeurs["DEFAUTS"][n])
        if inconnus:
            raise ErreurContrat(f"fichier de Tesnim : DEFAUTS[{n}] : paramètre(s) non réglé(s) : {sorted(inconnus)}")
    anciens = {nom: getattr(module, nom) for nom in valeurs}
    for nom, valeur in valeurs.items():
        setattr(module, nom, valeur)
    module.time = _HorlogeMonotone()        # n° 5 : durées sur l'horloge monotone
    module.Service = service_vitis(module)
    module.Serveur = serveur_vitis(module)
    return anciens
