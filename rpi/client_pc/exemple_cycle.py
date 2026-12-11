# -*- coding: utf-8 -*-
"""
exemple_cycle.py : exemple d'un cycle mené par le PC (P § 11), pour Tesnim.

Écrit par la tâche N8 (11/12/2026, rattrapage par la session N6).
Avec le simulateur (python rpi/client_pc/simulateur_rpi.py) : lancer sans argument.
Avec la machine : python exemple_cycle.py 192.168.10.2

Les positions ci-dessous (caméra 1, lame, caméra 2) sont des EXEMPLES : les vraies
positions se mesurent au banc dans le repère de la RPi (P § 3) et sont données au PC.
Ici, la vision est remplacée par des print : seul l'enchaînement des ordres compte.
"""

import sys
import threading

from vitis_client import ClientRPi, ErreurRPi, LiaisonPerdue

# EXEMPLES, pas des valeurs de la machine.
POSITION_CAMERA_1_MM = 100.0
POSITION_LAME_MM = 200.0
PAS_ANALYSE_DEG = 10.0
NB_PAS_ANALYSE = 26          # 260° (P § 5)


def afficher_evenements(rpi: ClientRPi, fin: threading.Event) -> None:
    """Fil séparé : les EVT arrivent à tout moment (P § 4.4)."""
    while not fin.is_set():
        try:
            evt = rpi.evenements.get(timeout=0.2)
        except Exception:     # queue.Empty
            continue
        if evt["code"] != "PROGRESSION":
            print(f"  [EVT {evt['code']}] {evt['detail']}")


def cycle(rpi: ClientRPi) -> None:
    etat = rpi.etat()
    print(f"État : mode {etat['mode']}, origine faite {etat['origine_faite']}, défauts {etat['defauts']}")
    if etat["mode"] == "DEFAUT":
        rpi.acquitter()
    if not etat["origine_faite"]:
        print("Prise d'origine…")
        print("  ", rpi.origine())

    print("Branche posée : serrage du mandrin")
    rpi.mandrin_serrer()
    print("Translation vers la caméra 1")
    print("  ", rpi.translation_abs(POSITION_CAMERA_1_MM))
    print("Analyse en rotation")
    for i in range(NB_PAS_ANALYSE):
        res = rpi.rotation_rel(PAS_ANALYSE_DEG)
        # Ici : prendre l'image (la branche est immobile après DONE).
        if i % 5 == 0:
            print(f"   image à {res['angle_deg']:.1f}°")
    print("Translation vers la lame")
    rpi.translation_abs(POSITION_LAME_MM)
    print("Coupe")
    print("  ", rpi.coupe())
    print("Retour et libération")
    rpi.translation_abs(POSITION_CAMERA_1_MM)
    rpi.mandrin_desserrer()
    print("Cycle fini.")


def main() -> int:
    hote = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    rpi = ClientRPi(hote)
    fin = threading.Event()
    try:
        rpi.connecter()
        threading.Thread(target=afficher_evenements, args=(rpi, fin), daemon=True).start()
        cycle(rpi)
    except ErreurRPi as e:
        print(f"ERREUR de la RPi {e.code} : {e.texte}")
        return 1
    except LiaisonPerdue as e:
        print(f"Liaison perdue : {e}")
        return 2
    finally:
        fin.set()
        rpi.fermer()
    return 0


if __name__ == "__main__":
    sys.exit(main())
