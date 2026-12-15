# protocole/ : le contrat entre le mini PC et la RPi

| Fichier | Rôle | Qui le change |
|---|---|---|
| `PROTOCOLE.md` | protocole v1 : messages, ordres 0 à 10, codes d'erreur (copie de `rpi/PROTOCOLE.md` du 15/12/2026, Julien) | Tesnim et Julien ensemble |
| `rpi_serveur_julien.py` | le serveur du protocole côté RPi (réseau, règles des ordres) ; son matériel est fourni par Julien (`rpi/vitis_rpi/materiel_tesnim.py`) | Tesnim, puis Julien le reprend |

Côté PC, le client du protocole est `pc/methodes/rpi_v1.py`.

## Changer le protocole
1. Écrire le changement dans `PROTOCOLE.md` (garder la compatibilité, sinon changer le numéro de version).
2. Côté RPi : `rpi_serveur_julien.py` ; Julien le copie dans `rpi/tesnim/`, lance `python3 -m vitis_rpi.main --verifier` et les tests (`rpi/tesnim/README.md`).
3. Côté PC : `pc/methodes/rpi_v1.py` et, si besoin, le cycle dans `pc/methodes/main.py`.

## Version
| Date | Changement |
|---|---|
| 15/12/2026 | borne de vitesse contrôlée seulement si l'ordre a une vitesse (rapport `rpi/memoire/RAPPORT_DEFAUT_VITESSE_TESNIM.md`) |
