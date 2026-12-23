# -*- coding: utf-8 -*-
"""
essai_06_electrovannes.py : piloter les 2 électrovannes à la main (mandrin, lame).

Lancer depuis Geany (F5) ou un terminal, sans argument :
    python3 essais/essai_06_electrovannes.py
Service arrêté avant (sinon « GPIO busy ») : sh service.sh arreter

Commandes (puis Entrée) :
    m        mandrin : serrer / desserrer (bascule)
    l        lame : descendre / remonter (bascule)
    r N      relais N (2 à 7) : bascule, pour retrouver un câblage
    0        tout à 0 (mandrin desserré, lame haute)
    q        quitter (tout à 0, moteurs libres)

Relais lus dans config.py : EV_BIT (mandrin = A3, coupe = A2 au 15/12).
DANGER : la lame descend vraiment. Mains hors de la machine, air comprimé ouvert.
Aucun moteur ne bouge dans cet essai.
"""

from __future__ import annotations

import sys
import time

import commun_essais as ce

from vitis_rpi import config as cfg
from vitis_rpi.materiel import autre_programme_actif, creer_materiel

NOMS = {cfg.EV_BIT[cfg.EV_MANDRIN]: "mandrin", cfg.EV_BIT[cfg.EV_COUPE]: "lame"}


def afficher(m) -> None:
    serre = m.relais(cfg.EV_BIT[cfg.EV_MANDRIN])
    lame = m.relais(cfg.EV_BIT[cfg.EV_COUPE])
    autres = "  ".join(f"A{b}={m.relais(b)}" for b in cfg.RELAIS_CABLES)
    ce.info(f"mandrin : {'SERRÉ' if serre else 'desserré'}   lame : {'BASSE' if lame else 'haute'}   ({autres})")


def basculer(m, bit: int, rapport: ce.Rapport) -> None:
    niveau = 0 if m.relais(bit) else 1
    m.ecrire_relais(bit, niveau)
    nom = NOMS.get(bit, "?")
    rapport.ecrire(f"{time.strftime('%H:%M:%S')}  relais A{bit} ({nom}) = {niveau}")


def boucle(m, rapport: ce.Rapport) -> None:
    afficher(m)
    while True:
        reponse = ce.demander("m = mandrin, l = lame, r N = relais N, 0 = tout à 0").lower()
        if reponse == "m":
            basculer(m, cfg.EV_BIT[cfg.EV_MANDRIN], rapport)
        elif reponse == "l":
            if not m.relais(cfg.EV_BIT[cfg.EV_COUPE]):
                ce.info("La lame DESCEND. Mains hors de la machine.")
            basculer(m, cfg.EV_BIT[cfg.EV_COUPE], rapport)
        elif reponse.startswith("r"):
            try:
                bit = int(reponse[1:].strip())
            except ValueError:
                bit = -1
            if bit not in cfg.RELAIS_CABLES:
                ce.info(f"Relais de {min(cfg.RELAIS_CABLES)} à {max(cfg.RELAIS_CABLES)}, ex. : r 3")
                continue
            basculer(m, bit, rapport)
        elif reponse == "0":
            for bit in cfg.RELAIS_CABLES:
                m.ecrire_relais(bit, 0)
            rapport.ecrire(f"{time.strftime('%H:%M:%S')}  tout à 0")
        else:
            ce.info("Commande inconnue.")
            continue
        afficher(m)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 6 : ÉLECTROVANNES À LA MAIN" + ("  (SIMULATION)" if simulation else ""))
    ce.info("DANGER : la lame descend vraiment. Mains hors de la machine, air ouvert.")
    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            ce.info(f"NON LANCÉ : {occupe}")
            ce.info("Arrêter le service d'abord : sh service.sh arreter")
            ce.attendre_fin_fenetre()
            return 3
    cfg.verifier_config()
    rapport = ce.Rapport("essai_06", simulation)
    m = creer_materiel(simulation)
    code = 0
    try:
        m.ouvrir()
        boucle(m, rapport)
    except ce.Quitter:
        ce.info("Fin demandée.")
    except KeyboardInterrupt as e:
        ce.info(f"ARRÊT ({e.__class__.__name__}).")
    except OSError as e:
        rapport.mesure(False, f"erreur matérielle : {e}")
        code = 1
    finally:
        if m.fermer():
            ce.info("État sûr : relais à 0 (mandrin desserré, lame haute), moteurs libres.")
        else:
            ce.info("ATTENTION : état sûr non confirmé. Appuyer sur l'AU.")
            code = 1
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
