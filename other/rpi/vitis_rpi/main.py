# -*- coding: utf-8 -*-
"""
main.py : programme principal de la RPi (lancé par systemd ou à la main).

Décision de Julien (14/12/2026) : le programme de la RPi est le fichier de Tesnim
(machine/vitis_machine/protocole/rpi_serveur_julien.py, lu dans son dossier), pris tel quel, jamais modifié. Ce main fait
seulement ce que son fichier ne fait pas :
  1. vérifier config.py et qu'aucun autre programme ne pilote le PCB ;
  2. charger son fichier et lui imposer les réglages de config.py (reglages_tesnim.py) ;
  3. ouvrir le PCB (relais à 0, moteurs libres) et lui donner le matériel
     (materiel_tesnim.py : ses 7 fonctions « A FAIRE (Julien) ») ;
  4. lancer son Serveur dans un fil, puis attendre ;
  5. à l'arrêt, dans tous les cas : impulsions arrêtées, relais à 0, moteurs libres.
Nouvelle version de Tesnim : git pull ; --verifier dit si elle colle (rpi/tesnim/README.md).

Lancement (depuis le dossier rpi/) :
    python3 -m vitis_rpi.main                  # machine réelle, écoute sur ADRESSE_ECOUTE
    python3 -m vitis_rpi.main --simulation     # faux matériel (PC ou RPi), 127.0.0.1, réglages FICTIFS
Options : --adresse, --port, --verifier (config seulement), --km1 (simulation).
Arrêt : Ctrl+C, SIGTERM (systemd), SIGHUP (fenêtre fermée), ou q + Entrée en console.

Codes de sortie (comme la V3, memoire/10) :
  0 arrêt normal ; 1 erreur à l'exécution ; 2 config.py incorrect ou fichier de
  Tesnim incompatible ; 3 un autre programme pilote déjà le PCB ;
  4 adresse d'écoute indisponible.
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

from vitis_rpi import config as cfg                   # noqa: E402
from vitis_rpi import impulsions, journal             # noqa: E402
from vitis_rpi import reglages_tesnim                 # noqa: E402
from vitis_rpi.materiel import autre_programme_actif, creer_materiel, verifier_frequence_bus_i2c  # noqa: E402
from vitis_rpi.materiel_tesnim import MaterielVitis   # noqa: E402

VERSION = "1.0.0 (14/12/2026)"

SORTIE_OK, SORTIE_ERREUR, SORTIE_CONFIG, SORTIE_OCCUPE, SORTIE_ADRESSE = 0, 1, 2, 3, 4

DELAI_ECOUTE_S = 1.0        # le fil du serveur doit être en vie après ce délai (sinon : bind refusé)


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
    p.add_argument("--simulation", action="store_true", help="faux matériel, 127.0.0.1, réglages fictifs")
    p.add_argument("--adresse", default=None, help=f"adresse d'écoute (défaut : {cfg.ADRESSE_ECOUTE})")
    p.add_argument("--port", type=int, default=None, help=f"port (défaut : {cfg.PORT_ECOUTE})")
    p.add_argument("--verifier", action="store_true", help="vérifier config.py et le fichier de Tesnim, puis sortir")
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


def _chemins(simulation: bool) -> dict[str, Path]:
    if simulation:
        dossier = Path(tempfile.gettempdir()) / "vitis_rpi_simulation"
        return {"journal": dossier / "vitis_rpi.log", "etat": dossier / "etat_tesnim.json",
                "ordres": dossier / "ordres_tesnim.csv", "mouvement": dossier / "mouvement_en_cours.json"}
    return {"journal": cfg.CHEMIN_JOURNAL,
            "etat": cfg.DOSSIER_DONNEES / "etat_tesnim.json",
            "ordres": cfg.DOSSIER_JOURNAUX / "ordres_tesnim.csv",
            "mouvement": cfg.DOSSIER_DONNEES / "mouvement_en_cours.json"}


def _lancer_serveur(serveur, erreurs: list) -> None:
    """Fil « serveur-tesnim » : son Serveur.demarrer() (bloquant, sans fin)."""
    try:
        serveur.demarrer()
    except BaseException as erreur:          # noqa: BLE001 : remonté à main()
        erreurs.append(erreur)


def main(argv=None, fin: threading.Event | None = None) -> int:
    """`fin` : pour les tests (arrêt sans signal)."""
    args = lire_arguments(argv)
    simulation = args.simulation
    if simulation:
        from vitis_rpi.simulation import appliquer_reglages_simulateur   # noqa: PLC0415
        appliquer_reglages_simulateur()
        cfg.KM1_CONTACT_PRESENT = bool(args.km1)
    try:
        cfg.verifier_config()
    except ValueError as erreur:
        print(f"config.py incorrect :\n{erreur}", file=sys.stderr)
        return SORTIE_CONFIG

    chemins = _chemins(simulation)
    try:
        tesnim = reglages_tesnim.charger()
        anciens = reglages_tesnim.appliquer(tesnim, chemins["etat"], chemins["ordres"])
    except reglages_tesnim.ErreurContrat as erreur:
        print(f"FICHIER DE TESNIM INCOMPATIBLE : {erreur}", file=sys.stderr)
        return SORTIE_CONFIG
    if args.verifier:
        note = reglages_tesnim.version_essayee() or "NOUVELLE VERSION, pas encore essayée"
        print(f"config.py : correct. Fichier de Tesnim : compatible ({reglages_tesnim.empreinte()}, {note}).")
        print(f"  {reglages_tesnim.FICHIER_TESNIM}")
        print("À vérifier au banc :")
        for ligne in cfg.resume_a_verifier():
            print(f"  - {ligne}")
        return SORTIE_OK

    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            print(f"NON LANCÉ : {occupe}", file=sys.stderr)
            return SORTIE_OCCUPE
    adresse = args.adresse or ("127.0.0.1" if simulation else cfg.ADRESSE_ECOUTE)
    port = cfg.PORT_ECOUTE if args.port is None else args.port

    installer_signaux()
    chemins["etat"].parent.mkdir(parents=True, exist_ok=True)
    chemins["ordres"].parent.mkdir(parents=True, exist_ok=True)
    journal.configurer_journal(chemins["journal"])
    journal.journaliser_demarrage(VERSION, simulation)
    log = journal.obtenir("main")
    log.info("fichier de Tesnim : %s (empreinte %s)", reglages_tesnim.FICHIER_TESNIM,
             reglages_tesnim.empreinte())
    if reglages_tesnim.version_essayee() is None:
        log.warning("fichier de Tesnim : nouvelle version, pas encore essayée par Julien "
                    "(contrat respecté, le programme tourne)")
    for nom, ancien in anciens.items():
        nouveau = getattr(tesnim, nom)
        if ancien != nouveau:
            log.info("réglage de config.py imposé : %s = %r (valeur de Tesnim : %r)", nom, nouveau, ancien)
    if cfg.COURSE_NOMINALE_MM is None:
        log.warning("course non mesurée : translations refusées (E11) ; origine cherchée sur %.0f mm",
                    reglages_tesnim.course_mm() * 1.1)
    for ligne in cfg.resume_a_verifier():
        log.warning("à vérifier : %s", ligne)
    if chemins["mouvement"].exists():
        log.warning("coupure pendant un mouvement : %s",
                    chemins["mouvement"].read_text(encoding="utf-8", errors="replace"))
    if not simulation:
        message = verifier_frequence_bus_i2c()
        if message:
            log.warning(message)
    impulsions.preparer_processus()

    fin = fin or threading.Event()
    options = {}
    if simulation:
        from vitis_rpi.simulation import CablageSimule   # noqa: PLC0415
        options["cablage"] = CablageSimule(course_mm=reglages_tesnim.course_mm(), km1_present=bool(args.km1))
    materiel = MaterielVitis(creer_materiel(simulation, **options), chemin_mouvement=chemins["mouvement"])
    serveur = None
    code = SORTIE_OK
    try:
        materiel.demarrer()                   # sorties en état sûr dès ici
        serveur = tesnim.Serveur(materiel, adresse, port)
        if not simulation and heure_synchronisee():
            serveur.service.etat["heure_source"] = "internet"
        erreurs: list = []
        fil = threading.Thread(target=_lancer_serveur, args=(serveur, erreurs),
                               name="serveur-tesnim", daemon=True)
        fil.start()
        fil.join(DELAI_ECOUTE_S)
        if not fil.is_alive():
            erreur = erreurs[0] if erreurs else RuntimeError("serveur arrêté sans erreur")
            if isinstance(erreur, OSError):
                log.error("écoute impossible sur %s:%d : %s", adresse, port, erreur)
                print(f"ÉCOUTE IMPOSSIBLE sur {adresse}:{port} : {erreur}\n"
                      "Adresse Ethernet de la RPi réglée ? (rpi/README.md) "
                      "Sinon : --adresse 0.0.0.0 pour un essai.", file=sys.stderr)
                return SORTIE_ADRESSE
            raise erreur
        print("=" * 64)
        print(f" RPi Vitis {VERSION}{'  (SIMULATION, réglages FICTIFS)' if simulation else ''}")
        print(f" Programme de Tesnim : {reglages_tesnim.empreinte()}   écoute sur {adresse}:{port}")
        print(f" Journal : {chemins['journal']}")
        print(f" Contact de l'AU : {'câblé' if cfg.KM1_CONTACT_PRESENT else 'NON câblé (puissance inconnue)'}")
        print(" Arrêt : q + Entrée, Ctrl+C, ou sudo systemctl stop " + cfg.NOM_SERVICE)
        print("=" * 64)
        if not args.sans_console and sys.stdin is not None and sys.stdin.isatty():
            threading.Thread(target=_attendre_q, args=(fin,), daemon=True, name="console").start()
        while not fin.wait(0.5):
            if not fil.is_alive():
                raise erreurs[0] if erreurs else RuntimeError("le serveur de Tesnim s'est arrêté")
        log.info("arrêt demandé (console)")
    except (KeyboardInterrupt, ArretDemande) as e:
        log.info("arrêt demandé (%s)", e.__class__.__name__)
    except Exception:                         # noqa: BLE001 (chemin d'arrêt unique)
        log.exception("erreur fatale")
        code = SORTIE_ERREUR
    finally:
        ignorer_signaux()                     # un 2e Ctrl+C / SIGTERM ne doit pas sauter fermer()
        if serveur is not None:
            serveur.service.stop.set()        # l'ordre en cours s'arrête (E23 chez Tesnim)
        if materiel.fermer():
            log.info("état sûr : relais à 0, moteurs libres, PUL à 0")
        else:
            log.error("état sûr NON confirmé : couper la puissance")
            code = SORTIE_ERREUR
        journal.fermer_journal()
        print("RPi Vitis arrêtée.")
    return code


if __name__ == "__main__":
    sys.exit(main())
