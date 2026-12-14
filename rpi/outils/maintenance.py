# -*- coding: utf-8 -*-
"""
maintenance.py : piloter la machine à la main, ordre par ordre, sans le PC vision.

Parle au programme de la RPi (main.py ou le service) avec le même protocole que
le PC (rpi/PROTOCOLE.md) : aucune sécurité n'est contournée. Le programme de la
RPi n'accepte qu'UN client : fermer le programme de Tesnim avant.

Lancement sans argument (Geany : F5 ; terminal : python3 outils/maintenance.py).
Sur la RPi : adresse 192.168.10.2. Avec le simulateur sur un PC : 127.0.0.1.
Arrêt : q + Entrée. Un mouvement en cours peut être arrêté par l'ordre 8 depuis
un autre terminal... qui n'existe pas (un seul client) : en cas de doute, l'AU.
"""

from __future__ import annotations

import queue
import sys
from pathlib import Path

RACINE_RPI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE_RPI / "client_pc"))
sys.path.insert(0, str(RACINE_RPI / "essais"))

import commun_essais as ce                                     # noqa: E402
from vitis_client import ClientRPi, ErreurRPi, LiaisonPerdue   # noqa: E402

# (numéro, libellé, [(paramètre, question, obligatoire)])
ORDRES = [
    (0, "ETAT", []),
    (1, "ORIGINE", [("vitesse_mm_s", "vitesse de recherche mm/s", False)]),
    (2, "TRANSLATION_ABS", [("position_mm", "position cible mm", True),
                            ("vitesse_mm_s", "vitesse mm/s", False)]),
    (3, "TRANSLATION_REL", [("distance_mm", "distance mm (signée)", True),
                            ("vitesse_mm_s", "vitesse mm/s", False)]),
    (4, "ROTATION_REL", [("angle_deg", "angle degrés (signé)", True),
                         ("vitesse_deg_s", "vitesse °/s", False)]),
    (5, "MANDRIN_SERRER", [("duree_s", "temps de manœuvre s", False)]),
    (6, "MANDRIN_DESSERRER", [("duree_s", "temps de manœuvre s", False)]),
    (7, "COUPE", [("attente_avant_s", "attente avant s", False), ("duree_coupe_s", "durée de coupe s", False),
                  ("attente_apres_s", "attente après s", False)]),
    (8, "ARRET", []),
    (9, "ACQUITTER", []),
    (10, "ZERO_ROTATION", []),
]


def afficher_etat(etat: dict) -> None:
    ce.info(f"mode {etat.get('mode')}  puissance {etat.get('puissance')}  "
            f"origine {'faite' if etat.get('origine_faite') else 'À FAIRE'}")
    ce.info(f"position {etat.get('position_mm')} mm (douteuse : {etat.get('position_douteuse')})  "
            f"course {etat.get('course_mm')}  angle {etat.get('angle_deg')}°")
    ce.info(f"mandrin {etat.get('mandrin')}  lame {etat.get('lame')}  capteurs {etat.get('capteurs')}")
    if etat.get("defauts"):
        ce.info(f"DÉFAUTS : {etat['defauts']}")


def vider_evenements(client: ClientRPi) -> None:
    while True:
        try:
            evt = client.evenements.get_nowait()
        except queue.Empty:
            return
        if evt.get("code") != "PROGRESSION":
            ce.info(f"EVT {evt.get('code')} : {evt.get('detail')}")


def demander_params(params: list) -> dict:
    valeurs = {}
    for nom, question, obligatoire in params:
        while True:
            r = ce.demander(f"{question}" + ("" if obligatoire else " (Entrée = défaut de la RPi)"),
                            None if obligatoire else "")
            if not r and not obligatoire:
                break
            try:
                valeurs[nom] = float(r.replace(",", "."))
                break
            except ValueError:
                ce.info("Nombre attendu.")
    return valeurs


def main() -> int:
    ce.titre("MAINTENANCE : ordres à la main (un seul client à la fois)")
    adresse = ce.demander("Adresse de la RPi", "192.168.10.2") if len(sys.argv) < 2 else sys.argv[1]
    client = ClientRPi(adresse)
    try:
        client.connecter()
    except (OSError, ErreurRPi, LiaisonPerdue) as e:
        ce.info(f"Connexion impossible : {e}. Programme de la RPi lancé ? Autre client connecté ?")
        ce.attendre_fin_fenetre()
        return 1
    ce.info("Connecté.")
    try:
        afficher_etat(client.etat())
        while True:
            vider_evenements(client)
            choix = ce.menu("Ordres", [(str(n), nom) for n, nom, _ in ORDRES])
            numero, nom, params = ORDRES[int(choix)]
            valeurs = demander_params(params)
            if numero in (1, 2, 3, 4, 7) and not ce.oui_non(f"Envoyer {nom} {valeurs or ''} ?", "o"):
                continue
            try:
                reponse = client.envoyer_ordre(numero, valeurs or None)
                ce.resultat(True, f"{nom} : {reponse}")
            except ErreurRPi as e:
                ce.resultat(False, f"{nom} : {e.code} {e.texte}")
            vider_evenements(client)
            afficher_etat(client.dernier_etat or client.etat())
    except ce.Quitter:
        pass
    except LiaisonPerdue as e:
        ce.info(f"Liaison perdue : {e}")
    finally:
        client.fermer()
        ce.info("Déconnecté. Le programme de la RPi continue de tourner.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
