# rpi/ : programme de la Raspberry Pi 5 (machine vision 1, Vitis Optima)

La RPi pilote la machine (translation, rotation, mandrin, coupe, capteurs) et obéit au PC vision (programme de Tesnim) par Ethernet. Interface : [PROTOCOLE.md](PROTOCOLE.md). Logique interne : [LOGIQUE.md](LOGIQUE.md). Pour Tesnim : [GUIDE_TESNIM.md](GUIDE_TESNIM.md). Essais sur la machine : [essais/PROCEDURE_BANC.md](essais/PROCEDURE_BANC.md).

État au 15/12/2026 : code complet, 257 tests unitaires verts **sur PC en simulation**. Sur la machine : essais 0, 1 et 2 faits (sens des moteurs, avance de 8 mm par tour) ; **le programme n'a pas encore tourné**. Les réglages de `vitis_rpi/config.py` marqués « À VÉRIFIER » se règlent avec les essais 0 à 4. Drivers DM860T : 6400 pas/tr, 4,86 A. Rapports des essais : `essais/resultats/`, ignorés par git (ils restent sur la RPi).

## Arborescence
```
rpi/
├── lancer.py              menu unique : F5 dans Geany (essais, programme, maintenance)
├── PROTOCOLE.md  LOGIQUE.md  GUIDE_TESNIM.md  README.md  CLAUDE.md
├── vitis-rpi.service      lancement au démarrage (systemd)
├── vitis_rpi/             le programme
│   ├── config.py          SEUL fichier de réglage (brochage, vitesses, durées)
│   ├── main.py            programme principal : lance le fichier de Tesnim, arrêt sûr
│   ├── reglages_tesnim.py charge le fichier de Tesnim, lui impose config.py, vérifie le contrat
│   ├── materiel_tesnim.py les 7 fonctions de son `Materiel` (moteurs, galets, EV)
│   ├── materiel.py        accès réel (I2C, MCP23017, GPIO)    simulation.py  faux matériel
│   ├── impulsions.py  axes.py                                  pas des moteurs, galets (essais)
│   └── journal.py  base.py                                      journaux, état
├── tesnim/README.md       où est le fichier de Tesnim, versions essayées (aucune copie ici)
├── GUIDE_TESNIM.md        reprise du projet par Tesnim (passation du 15/12/2026) : lire d'abord
├── service.sh             installer / mettre à jour / arrêter le service (systemd)
├── client_pc/             vitis_client.py (maintenance, tests), simulateur_rpi.py
├── old/                   code remplacé le 14/12 (exécuteur, serveur, actionneurs, ancien main)
├── essais/                essais guidés sur la machine (essai_00 à 04) + PROCEDURE_BANC.md
├── outils/maintenance.py  ordres à la main, sans le PC vision
├── tests/                 tests unitaires (sur PC, faux matériel)
└── memoire/               mémoire de la partie RPi
```
Hors git (créés sur la RPi) : `donnees/`, `logs/`, `essais/resultats/`.

## Comment le programme est bâti (D 14/12/2026)
Le programme de la RPi est le fichier de Tesnim (`machine/vitis_machine/protocole/rpi_serveur_julien.py`, **une seule copie dans le dépôt, la sienne**, lue directement dans son dossier, D 15/12/2026), écrit d'après le protocole et les demandes de Julien, pris **tel quel**. Il contient le réseau et les règles des ordres ; sa classe `Materiel` est vide. Julien fournit :
| Fichier | Rôle |
|---|---|
| `vitis_rpi/materiel_tesnim.py` | les 7 fonctions de son `Materiel`, sur `materiel.py` et `impulsions.py` |
| `vitis_rpi/reglages_tesnim.py` | ses réglages remplacés au lancement par ceux de `config.py` (ses valeurs par défaut sont à vérifier) ; refus de démarrer si son fichier change de contrat ; course non mesurée : translations refusées (E11), origine permise (sous-classe de son `Service`, son fichier intact) |
| `vitis_rpi/main.py` | ce que son fichier ne fait pas : vérifications, ouverture du PCB, son serveur dans un fil, arrêt sûr (relais à 0, moteurs libres) sur Ctrl+C, SIGTERM, SIGHUP et dans un `finally` ; `vitis-rpi.service` le lance, `ExecStopPost` relance `securite.py` après tout arrêt |
| `vitis_rpi/reglages_tesnim.py` (suite) | contournements de la relecture N2 (`memoire/RELECTURE_SERVEUR_TESNIM.md`), par sous-classes `ServiceVitis` et `ServeurVitis` : message mal formé → ERR sans tuer la lecture ; liaison fermée pendant un ordre → arrêt E24 ; socket fermé après 2 × 3 s de silence ; durées sur l'horloge monotone ; mandrin « inconnu » pendant sa manœuvre ; départ et cible notés avant chaque mouvement ; cible sous le jeu en descendant refusée ; un EVT par défaut ; vrai code d'un arrêt ; nombres finis et durées bornées ; réponse rangée sous la session de l'ordre |
Nouvelle version de Tesnim : `git pull` puis `sh service.sh maj` (vérifie le contrat, redémarre seulement si c'est bon). Voir `tesnim/README.md`.

## Installation sur la RPi (une fois)
Accès : Raspberry Pi Connect en mode bureau (souris, explorateur, terminal, Geany) et VS Code. Commandes à taper dans un terminal de la RPi. **À vérifier** sur la RPi installée par Tesnim (utilisateur, nom de la connexion réseau).

1. **Bibliothèques et I2C** (comme la V3, `indus_V3/README.md`) :
   ```
   sudo apt install python3-lgpio python3-smbus2 git
   sudo raspi-config        # Interface Options → I2C → activer
   ```
   Ajouter `dtparam=i2c_arm_baudrate=400000` dans `/boot/firmware/config.txt`, puis redémarrer.
2. **Adresse Ethernet** 192.168.10.2, **sans passerelle** (sinon la RPi perd Internet par le Wi-Fi). Avec NetworkManager (Raspberry Pi OS Bookworm) ; le nom de la connexion se lit avec `nmcli con show` (souvent « Wired connection 1 », à vérifier) :
   ```
   sudo nmcli con mod "Wired connection 1" ipv4.method manual ipv4.addresses 192.168.10.2/24 ipv4.gateway "" ipv4.never-default yes
   sudo nmcli con up "Wired connection 1"
   ```
   Côté PC : 192.168.10.1/24, sans passerelle non plus sur ce port.
3. **Code** : sur la RPi de la machine, le dépôt est **déjà cloné en entier** dans `/home/bebl/Desktop/Vitis_vision` (relevé le 14/12/2026). Mise à jour : `cd /home/bebl/Desktop/Vitis_vision && git pull`. Pour une autre RPi, clone partiel (seulement `rpi/` et `memoire/`, le dépôt complet pèse ~300 Mo à cause des images) :
   ```
   cd ~
   git clone --filter=blob:none --sparse https://github.com/tesnim-cloud/Vitis_vision.git
   cd Vitis_vision
   git sparse-checkout set rpi memoire
   ```
   Le dépôt est privé : il faut un compte GitHub autorisé (identifiants de Julien ou de Tesnim). Mise à jour ensuite : `git pull`.
4. **Vérification** : essai 0 (aucun mouvement) :
   ```
   cd /home/bebl/Desktop/Vitis_vision/rpi
   python3 essais/essai_00_verification_systeme.py
   ```
   Tout doit être OK, sauf ce qui dépend du câblage (PC éteint, Internet).

## Lancer
Depuis `/home/bebl/Desktop/Vitis_vision/rpi` :
| Quoi | Commande |
|---|---|
| Programme (machine réelle) | `python3 -m vitis_rpi.main` |
| Programme sur faux matériel | `python3 -m vitis_rpi.main --simulation` (écoute sur 127.0.0.1) |
| Vérifier config.py et le fichier de Tesnim | `python3 -m vitis_rpi.main --verifier` |
| Écoute sur toutes les interfaces (essai) | `python3 -m vitis_rpi.main --adresse 0.0.0.0` |
| Ordres à la main | `python3 outils/maintenance.py` (le programme doit tourner, PC déconnecté) |
Arrêt : `q` + Entrée, ou fermer la fenêtre. Toute sortie remet relais à 0 et moteurs libres.
Codes de sortie : 0 normal, 1 erreur, 2 config.py incorrect ou fichier de Tesnim incompatible, 3 un autre programme pilote le PCB, 4 adresse d'écoute indisponible.

## Service au démarrage
Le dépôt doit être cloné **en entier** (le fichier de Tesnim est dans `machine/`). Depuis `rpi/` :
```
sh service.sh installer    # une fois : démarre à chaque allumage, et tout de suite
sh service.sh maj          # après chaque git pull : vérifie, puis redémarre (sinon garde l'ancien)
sh service.sh etat         # tourne ? 20 dernières lignes du journal
journalctl -u vitis-rpi.service -f
```
Robustesse : relance toutes les 5 s sans limite (réseau absent au démarrage, I2C, essai qui occupe le PCB) ; pas de relance si `config.py` est faux ou le fichier de Tesnim incompatible (code 2, le journal dit pourquoi) ; après tout arrêt, `securite.py` remet relais et moteurs en sécurité (sauf si un essai tient le PCB).
Service et essais ne tournent jamais ensemble : `sh service.sh arreter` avant un essai, `sh service.sh demarrer` après (le service revient aussi seul s'il était en relance). Le service de la V3 (`vitis-optima.service`) ne doit pas exister ou doit être désactivé (essai 0).

## Données
- `logs/vitis_rpi.log` : journal tournant (au démarrage : liste des réglages « à vérifier »).
- `logs/ordres_tesnim.csv` : tous les ordres reçus et les réponses (journal du fichier de Tesnim).
- `donnees/etat_tesnim.json` : dernière position et angle, écrits après chaque ordre (fichier de Tesnim).
- `donnees/mouvement_en_cours.json` : écrit avant chaque mouvement, effacé à la fin ; présent au démarrage = coupure pendant un mouvement (écrit au journal).
- `donnees/etat.json` : utilisé par les essais 3 et 4.

## Tests unitaires (sur PC)
Depuis la racine du dépôt : `python -m unittest discover -s rpi/tests` (environ 2 min). Ils tournent sur le faux matériel : ils vérifient la logique, pas le câblage (pour le câblage : essais 0 à 4).
