# -*- coding: utf-8 -*-
"""
main.py : programme principal de la RPi (lancé par systemd ou à la main).

Assemble les couches (LOGIQUE.md, PROTOCOLE.md § 12) : matériel (réel ou simulé),
journal, base, bilan de démarrage, exécuteur, serveur TCP. Un seul processus,
des fils. Toute sortie, sur erreur comprise, passe par un chemin d'arrêt unique :
serveur fermé, exécuteur arrêté, sorties en état sûr (relais à 0, moteurs libres).

Lancement (depuis le dossier rpi/) :
    python3 -m vitis_rpi.main                  # machine réelle, écoute sur ADRESSE_ECOUTE
    python3 -m vitis_rpi.main --simulation     # faux matériel (PC ou RPi), 127.0.0.1
Options : --adresse, --port, --verifier (config seulement), --km1 (simulation).
Arrêt : Ctrl+C, SIGTERM (systemd), SIGHUP (fenêtre fermée), ou q + Entrée en console.

Codes de sortie (comme la V3, memoire/10) :
  0 arrêt normal ; 1 erreur à l'exécution ; 2 config.py incorrect ;
  3 un autre programme pilote déjà le PCB ; 4 adresse d'écoute indisponible.
"""

from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

if __package__ in (None, ""):                         # lancé comme fichier (Geany)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vitis_rpi import base, journal                   # noqa: E402
from vitis_rpi import config as cfg                   # noqa: E402
from vitis_rpi import impulsions                      # noqa: E402
from vitis_rpi.executeur import Executeur             # noqa: E402
from vitis_rpi.materiel import autre_programme_actif, creer_materiel, verifier_frequence_bus_i2c  # noqa: E402
from vitis_rpi.serveur import Serveur                 # noqa: E402

VERSION = "0.9.0 (14/12/2026)"

SORTIE_OK, SORTIE_ERREUR, SORTIE_CONFIG, SORTIE_OCCUPE, SORTIE_ADRESSE = 0, 1, 2, 3, 4


class ArretDemande(Exception):
    """SIGTERM ou SIGHUP : même chemin que Ctrl+C."""


def _signal_arret(sig, _frame) -> None:
    raise ArretDemande(f"signal {sig}")


def installer_signaux() -> None:
    if threading.current_thread() is not threading.main_thread():
        return                                # tests : main() lancé dans un fil
    signal.signal(signal.SIGTERM, _signal_arret)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, _signal_arret)


def ignorer_signaux() -> None:
    if threading.current_thread() is not threading.main_thread():
        return
    for nom in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, nom):
            signal.signal(getattr(signal, nom), signal.SIG_IGN)


def heure_synchronisee() -> bool | None:
    """True si l'heure système est synchronisée par Internet (NTP), None si inconnu."""
    try:
        sortie = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return sortie.stdout.strip() == "yes" if sortie.returncode == 0 else None


def lire_arguments(argv=None):
    p = argparse.ArgumentParser(description="Programme de la RPi Vitis (esclave du PC vision).")
    p.add_argument("--simulation", action="store_true", help="faux matériel, écoute sur 127.0.0.1")
    p.add_argument("--adresse", default=None, help=f"adresse d'écoute (défaut : {cfg.ADRESSE_ECOUTE})")
    p.add_argument("--port", type=int, default=None, help=f"port (défaut : {cfg.PORT_ECOUTE})")
    p.add_argument("--verifier", action="store_true", help="vérifier config.py et sortir")
    p.add_argument("--km1", action="store_true", help="simulation : contact de KM1 câblé")
    p.add_argument("--sans-console", action="store_true",
                   help="ne pas lire le clavier (implicite sous systemd)")
    return p.parse_args(argv)


def _attendre_q(fin: threading.Event) -> None:
    try:
        for ligne in sys.stdin:
            if ligne.strip().lower() == "q":
                break
    except (OSError, ValueError):
        return
    fin.set()


def main(argv=None, fin: threading.Event | None = None) -> int:
    """`fin` : pour les tests (arrêt sans signal)."""
    args = lire_arguments(argv)
    try:
        cfg.verifier_config()
    except ValueError as erreur:
        print(f"config.py incorrect :\n{erreur}", file=sys.stderr)
        return SORTIE_CONFIG
    if args.verifier:
        print("config.py : correct. À vérifier au banc :")
        for ligne in cfg.resume_a_verifier():
            print(f"  - {ligne}")
        return SORTIE_OK

    simulation = args.simulation
    if simulation and args.km1:
        cfg.KM1_CONTACT_PRESENT = True
    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            print(f"NON LANCÉ : {occupe}", file=sys.stderr)
            return SORTIE_OCCUPE

    if simulation:
        dossier = Path(tempfile.gettempdir()) / "vitis_rpi_simulation"
        chemin_journal = dossier / "vitis_rpi.log"
        chemin_base = dossier / "vitis_rpi.db"
        chemin_etat = dossier / "etat.json"
        adresse = args.adresse or "127.0.0.1"
    else:
        chemin_journal, chemin_base, chemin_etat = cfg.CHEMIN_JOURNAL, cfg.CHEMIN_BASE, cfg.CHEMIN_ETAT
        adresse = args.adresse or cfg.ADRESSE_ECOUTE
    port = cfg.PORT_ECOUTE if args.port is None else args.port

    installer_signaux()
    journal.configurer_journal(chemin_journal)
    journal.journaliser_demarrage(VERSION, simulation)
    log = journal.obtenir("main")
    for ligne in cfg.resume_a_verifier():
        log.warning("à vérifier : %s", ligne)
    if not simulation:
        message = verifier_frequence_bus_i2c()
        if message:
            log.warning(message)
    impulsions.preparer_processus()

    fin = fin or threading.Event()
    materiel = creer_materiel(simulation)
    la_base = base.Base(chemin_base)
    executeur = serveur = None
    code = SORTIE_OK
    try:
        materiel.ouvrir()                     # sorties en état connu dès ici
        bilan = base.bilan_demarrage(chemin_etat)
        log.info("bilan de démarrage : %s", bilan)
        la_base.ouvrir()
        interrompus = la_base.marquer_interrompus()
        if interrompus:
            log.warning("%d ordre(s) interrompu(s) au dernier arrêt", interrompus)
        executeur = Executeur(materiel, base=la_base, bilan_demarrage=bilan,
                              enregistrer_etat=lambda e: base.ecrire_etat(e, chemin_etat))
        synchro = None if simulation else heure_synchronisee()
        executeur.heure_source = "internet" if synchro else "aucune"
        serveur = Serveur(executeur, adresse=adresse, port=port)
        try:
            serveur.demarrer()
        except OSError as erreur:
            log.error("écoute impossible sur %s:%d : %s", adresse, port, erreur)
            print(f"ÉCOUTE IMPOSSIBLE sur {adresse}:{port} : {erreur}\n"
                  "Adresse Ethernet de la RPi réglée ? (rpi/README.md) "
                  "Sinon : --adresse 0.0.0.0 pour un essai.", file=sys.stderr)
            serveur = None
            return SORTIE_ADRESSE
        executeur.demarrer()
        print("=" * 64)
        print(f" RPi Vitis {VERSION}{'  (SIMULATION)' if simulation else ''}")
        print(f" Écoute sur {adresse}:{serveur.port}   journal : {chemin_journal}")
        print(f" Heure : {executeur.heure_source}   contact de l'AU : "
              f"{'câblé' if cfg.KM1_CONTACT_PRESENT else 'NON câblé (puissance inconnue)'}")
        print(" Arrêt : q + Entrée, Ctrl+C, ou sudo systemctl stop " + cfg.NOM_SERVICE)
        print("=" * 64)
        if not args.sans_console and sys.stdin is not None and sys.stdin.isatty():
            threading.Thread(target=_attendre_q, args=(fin,), daemon=True, name="console").start()
        while not fin.wait(0.5):
            pass
        log.info("arrêt demandé (console)")
    except (KeyboardInterrupt, ArretDemande) as e:
        log.info("arrêt demandé (%s)", e.__class__.__name__)
    except Exception:                         # noqa: BLE001 (chemin d'arrêt unique)
        log.exception("erreur fatale")
        code = SORTIE_ERREUR
    finally:
        ignorer_signaux()                     # un 2e Ctrl+C / SIGTERM ne doit pas sauter fermer()
        if serveur is not None:
            serveur.arreter()
        if executeur is not None and not executeur.arreter():
            log.error("un fil ne s'est pas arrêté à temps")
            code = SORTIE_ERREUR
        if materiel.fermer():
            log.info("état sûr : relais à 0, moteurs libres, PUL à 0")
        else:
            log.error("état sûr NON confirmé : couper la puissance")
            code = SORTIE_ERREUR
        la_base.fermer()
        journal.fermer_journal()
        print("RPi Vitis arrêtée.")
    return code


if __name__ == "__main__":
    sys.exit(main())
