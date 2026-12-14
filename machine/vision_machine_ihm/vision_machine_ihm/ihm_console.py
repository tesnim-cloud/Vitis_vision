# -*- coding: utf-8 -*-
"""
ihm_console.py : une IHM de test en mode texte, qui remplace l'IHM C# pour les essais.

    python ihm_console.py
Commandes tapées : depart, arret, origine, serrer, desserrer, zero, acquitter,
                   jt <mm>  (déplacement manuel en translation),  jr <deg>  (en rotation),
                   etat, quitter
Elle utilise exactement les mêmes messages que l'IHM C# (voir serveur_ihm.py).
"""

import json
import socket
import threading

import config

COMMANDES = {"depart": "DEPART", "arret": "ARRET", "origine": "ORIGINE", "serrer": "SERRER",
             "desserrer": "DESSERRER", "zero": "ZERO_ROTATION", "acquitter": "ACQUITTER",
             "jt": "JOG_TRANSLATION", "jr": "JOG_ROTATION"}


def afficher(s):
    for ligne in s.makefile("r", encoding="utf-8"):
        m = json.loads(ligne)
        t = m.get("type")
        if t == "ETAT_RPI":
            e = m.get("etat", {})
            print(f"  [RPi] {'connectée' if m.get('connecte') else 'ABSENTE'} mode={e.get('mode')} "
                  f"pos={e.get('position_mm')} angle={e.get('angle_deg')} mandrin={e.get('mandrin')} "
                  f"origine={e.get('origine_faite')} défauts={e.get('defauts')}")
        elif t == "EVT" and m.get("code") == "PROGRESSION":
            continue                                       # trop bavard pour la console
        elif t == "BOUTONS":
            print(f"  [boutons actifs] {', '.join(m['actifs']) or 'aucun'}")
        else:
            print(f"  [{t}] {json.dumps({k: v for k, v in m.items() if k != 'type'}, ensure_ascii=False)}")


def main():
    s = socket.create_connection((config.IHM_IP, config.IHM_PORT))
    threading.Thread(target=afficher, args=(s,), daemon=True).start()
    print(__doc__)
    while True:
        mots = input("> ").strip().split()
        if not mots:
            continue
        if mots[0] == "quitter":
            break
        if mots[0] == "etat":
            msg = {"type": "DEMANDE_ETAT"}
        elif mots[0] in COMMANDES:
            msg = {"type": "BOUTON", "nom": COMMANDES[mots[0]]}
            if len(mots) > 1:
                msg["valeur"] = float(mots[1])
        else:
            print("commande inconnue"); continue
        s.sendall((json.dumps(msg) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
