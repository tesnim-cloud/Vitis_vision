# -*- coding: utf-8 -*-
"""
commun_essais.py : outils partagés par les essais sur la RPi. Ce n'est pas un essai.

Règles (Julien, 10/12/2026) : les essais se lancent depuis Geany ou un terminal,
SANS argument obligatoire. Ctrl+C ferme la fenêtre de Geany : on arrête donc par
« q + Entrée » à chaque question. Ctrl+C, SIGTERM et la fermeture de la fenêtre
(SIGHUP) passent quand même par le chemin d'arrêt sûr (`finally` de l'essai).
Chaque essai écrit un rapport texte dans essais/resultats/, relisible après une
fenêtre fermée. Modèle : indus_V3/tests/_commun.py (l. 27-33, 232-260).
"""

from __future__ import annotations

import os
import signal
import sys
import time
from pathlib import Path

RACINE_RPI = Path(__file__).resolve().parent.parent
if str(RACINE_RPI) not in sys.path:
    sys.path.insert(0, str(RACINE_RPI))

DOSSIER_RESULTATS = Path(__file__).resolve().parent / "resultats"
LARGEUR = 64


class Quitter(Exception):
    """L'opérateur a tapé q : fin propre de l'essai."""


class ArretDemande(KeyboardInterrupt):
    """SIGTERM ou SIGHUP : traité comme Ctrl+C (chemin d'arrêt sûr)."""


def _signal_arret(sig, _frame) -> None:
    raise ArretDemande(f"signal {sig}")


def installer_signaux() -> None:
    signal.signal(signal.SIGTERM, _signal_arret)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, _signal_arret)


# ── Affichage ─────────────────────────────────────────────────────────────

def titre(texte: str) -> None:
    print("\n" + "=" * LARGEUR)
    print(f"  {texte}")
    print("=" * LARGEUR)


def etape(texte: str) -> None:
    print(f"\n--- {texte} " + "-" * max(0, LARGEUR - 5 - len(texte)))


def info(texte: str) -> None:
    print(f"  {texte}")


def resultat(ok: bool | None, texte: str) -> None:
    marque = {True: "[ OK ]", False: "[ÉCHEC]", None: "[ ?? ]"}[ok]
    print(f"  {marque} {texte}")


# ── Saisie (q = quitter, partout) ─────────────────────────────────────────

def demander(question: str, defaut: str | None = None) -> str:
    suffixe = f" [{defaut}]" if defaut else ""
    try:
        reponse = input(f"\n  {question}{suffixe} (q = quitter) : ").strip()
    except EOFError:
        raise Quitter() from None
    if reponse.lower() == "q":
        raise Quitter()
    return reponse if reponse or defaut is None else defaut


def oui_non(question: str, defaut: str = "n") -> bool:
    while True:
        r = demander(f"{question} [o/n]", defaut).lower()
        if r in ("o", "oui"):
            return True
        if r in ("n", "non"):
            return False
        info("Répondre o ou n.")


def nombre(question: str, defaut: float | None = None, mini: float | None = None,
           maxi: float | None = None) -> float:
    while True:
        r = demander(question, None if defaut is None else f"{defaut:g}")
        try:
            v = float(r.replace(",", "."))
        except ValueError:
            info("Nombre attendu.")
            continue
        if (mini is not None and v < mini) or (maxi is not None and v > maxi):
            info(f"Entre {mini:g} et {maxi:g}.")
            continue
        return v


def menu(titre_menu: str, choix: list[tuple[str, str]]) -> str:
    """choix : [(clé, libellé)]. Renvoie la clé choisie ; q lève Quitter."""
    etape(titre_menu)
    for cle, libelle in choix:
        print(f"   {cle}. {libelle}")
    cles = [c for c, _ in choix]
    while True:
        r = demander("Choix").lower()
        if r in cles:
            return r
        info(f"Choix possibles : {', '.join(cles)}.")


def taper_mot(question: str, mot: str) -> bool:
    """Confirmation forte avant un mouvement : il faut taper le mot exact."""
    return demander(f"{question} Taper {mot} pour continuer").upper() == mot.upper()


# ── Rapport ───────────────────────────────────────────────────────────────

class Rapport:
    """Rapport texte horodaté, écrit au fur et à mesure (survit à une fenêtre fermée)."""

    def __init__(self, nom_essai: str, simulation: bool) -> None:
        DOSSIER_RESULTATS.mkdir(parents=True, exist_ok=True)
        suffixe = "_simulation" if simulation else ""
        self.chemin = DOSSIER_RESULTATS / f"{nom_essai}_{time.strftime('%Y-%m-%d_%H%M%S')}{suffixe}.txt"
        self.lignes_config: list[str] = []
        self.ecrire(f"{nom_essai} : {time.strftime('%d/%m/%Y %H:%M:%S')}"
                    f"{'  (SIMULATION)' if simulation else ''}")

    def ecrire(self, ligne: str) -> None:
        with open(self.chemin, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")

    def mesure(self, ok: bool | None, texte: str) -> None:
        resultat(ok, texte)
        marque = {True: "OK", False: "ECHEC", None: "??"}[ok]
        self.ecrire(f"[{marque}] {texte}")

    def proposer_config(self, ligne: str) -> None:
        """Ligne à reporter dans vitis_rpi/config.py (par Julien, jamais automatiquement)."""
        self.lignes_config.append(ligne)
        self.ecrire(f"CONFIG PROPOSÉE : {ligne}")

    def conclure(self) -> None:
        if self.lignes_config:
            etape("Lignes à reporter dans vitis_rpi/config.py")
            for ligne in self.lignes_config:
                print(f"   {ligne}")
        info(f"Rapport : {self.chemin}")


def attendre_fin_fenetre() -> None:
    """Dans Geany, la fenêtre se ferme à la fin : laisser le temps de lire.
    Lancé par rpi/lancer.py : le menu attend déjà, pas de double Entrée."""
    if os.environ.get("VITIS_LANCEUR"):
        return
    try:
        input("\n  Entrée pour fermer. ")
    except (EOFError, KeyboardInterrupt):
        pass
