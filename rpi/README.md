# rpi/ : programme de la Raspberry Pi 5 (machine vision 1, Vitis Optima)

La RPi pilote la machine (translation, rotation, mandrin, coupe, capteurs) et obéit au PC vision (programme de Tesnim) par Ethernet. Interface : [PROTOCOLE.md](PROTOCOLE.md). Logique interne : [LOGIQUE.md](LOGIQUE.md). Pour Tesnim : [GUIDE_TESNIM.md](GUIDE_TESNIM.md). Essais sur la machine : [essais/PROCEDURE_BANC.md](essais/PROCEDURE_BANC.md).

État au 14/12/2026 : code complet, 275 tests unitaires verts **sur PC en simulation**. **Rien n'a encore tourné sur la vraie RPi.** Les réglages de `vitis_rpi/config.py` marqués « À VÉRIFIER » se règlent avec les essais 0 à 4. Drivers réglés le 14/12 : 6400 pas/tr sur les deux axes, 4,86 A.

## Arborescence
```
rpi/
├── lancer.py              menu unique : F5 dans Geany (essais, programme, maintenance)
├── PROTOCOLE.md  LOGIQUE.md  GUIDE_TESNIM.md  README.md  CLAUDE.md
├── vitis-rpi.service      lancement au démarrage (systemd)
├── vitis_rpi/             le programme
│   ├── config.py          SEUL fichier de réglage (brochage, vitesses, durées)
│   ├── main.py            programme principal
│   ├── materiel.py        accès réel (I2C, MCP23017, GPIO)    simulation.py  faux matériel
│   ├── impulsions.py  axes.py  actionneurs.py                  pilotage technique
│   ├── executeur.py       ordres 0 à 10                         serveur.py     TCP
│   └── journal.py  base.py                                      journaux, base SQLite, état
├── client_pc/             pour le PC : vitis_client.py, simulateur_rpi.py, exemple_cycle.py
├── essais/                essais guidés sur la machine (essai_00 à 04) + PROCEDURE_BANC.md
├── outils/maintenance.py  ordres à la main, sans le PC vision
├── tests/                 tests unitaires (sur PC, faux matériel)
└── memoire/               mémoire de la partie RPi
```
Hors git (créés sur la RPi) : `donnees/` (base SQLite, `etat.json`), `logs/` (journal tournant), `essais/resultats/`.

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
| Vérifier config.py seulement | `python3 -m vitis_rpi.main --verifier` |
| Écoute sur toutes les interfaces (essai) | `python3 -m vitis_rpi.main --adresse 0.0.0.0` |
| Ordres à la main | `python3 outils/maintenance.py` (le programme doit tourner, PC déconnecté) |
Arrêt : `q` + Entrée, ou fermer la fenêtre. Toute sortie remet relais à 0 et moteurs libres.
Codes de sortie : 0 normal, 1 erreur, 2 config.py incorrect, 3 un autre programme pilote le PCB, 4 adresse d'écoute indisponible.

## Service au démarrage
Adapter `User`, `WorkingDirectory` et `ExecStart` dans `vitis-rpi.service` (utilisateur `bebl`, clone dans `/home/bebl/Desktop/Vitis_vision`, relevés le 14/12), puis :
```
sudo cp vitis-rpi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vitis-rpi.service
journalctl -u vitis-rpi.service -f
```
Service et essais ne tournent jamais ensemble : `sudo systemctl stop vitis-rpi.service` avant un essai. Le service de la V3 (`vitis-optima.service`) ne doit pas exister ou doit être désactivé (essai 0).

## Données
- `logs/vitis_rpi.log` : journal tournant (au démarrage : liste des réglages « à vérifier »).
- `donnees/vitis_rpi.db` : SQLite. Tables : sessions, ordres (paramètres, heures de début et de fin, réponse, positions, capteurs), événements, mesures. Lecture : `sqlite3 donnees/vitis_rpi.db "select * from ordres order by rowid desc limit 10;"` (paquet `sqlite3`).
- `donnees/etat.json` : dernière position et destination, écrit avant et après chaque mouvement.

## Tests unitaires (sur PC)
Depuis la racine du dépôt : `python -m unittest discover -s rpi/tests` (environ 2 min). Ils tournent sur le faux matériel : ils vérifient la logique, pas le câblage (pour le câblage : essais 0 à 4).
