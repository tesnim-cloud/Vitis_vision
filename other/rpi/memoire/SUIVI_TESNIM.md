# Suivi de Tesnim (lecture seule)

Avancement de Tesnim vu depuis la RPi. **Lecture seule** : on ne modifie rien dans `camera/`, `machine/`, `connection/`, `vitis_ihm/`.
Mis à jour le 14/12/2026 à 12:45 (après `git fetch`, HEAD `41e891f`).

## Commits depuis le 26/11/2026
Commande : `git log --format='%h %ad %an %s' --date=short --since=2026-11-26 -- camera/ connection/ machine/ vitis_ihm/`
| Commit | Date | Message |
|---|---|---|
| bfe2c42 | 14/12 | Add vision algorithms and logging for IHM server |
| 97bbbd5 | 14/12 | feat: Implement cycle management and IHM communication for vision machine |
| 366a7b6 | 14/12 | feat: Implement vision machine cycle and IHM console |
| 62b8cba | 11/12 | Update AssemblyInfo with new informational version and cache input |
| 0d930a2 | 10/12 | chore: update binary files and assembly info for VitisIHM |
| d549120 | 10/12 | refactor: improve code documentation and remove unused functions in profil_coupe_0p01mm.py and serveur_ihm.py |
| f3d82e5 | 09/12 | chore: remove empty code change entries from the changes log |
| 4caf840 | 07/12 | Refactor code structure for improved readability and maintainability |
| 4831647 | 07/12 | Add test.txt file for testing file sending functionality |
| 7505162 | 03/12 | Refactor click.py to control LED blinking instead of buzzer; update master.py for improved file sending; recreate test.txt |
| d44d030 | 03/12 | Refactor connection scripts and reorganize result files for clarity |
| 4aa88bb | 03/12 | Add pc_send.py and pi_server.py for PC-Raspberry Pi communication |
| 73ae75c | 26/11 | Reorganize into camera/ and add machine/ and connection/ dirs |

## Ce qui concerne la RPi
- **14/12 (12:57)** [C] : commit `98458d9` : `client_rpi.py` renommé `rpi_v1.py` ; `cycle.py`, `config.py`, `simulateur_rpi.py`, `vision.py`, `ihm_console.py` retirés, `main.py` et `serveur_ihm.py` réécrits. Ajout de `rpi_serveur_julien.py` (629 lignes) : serveur RPi du protocole v1 écrit par Tesnim, partie matériel vide (« A FAIRE (Julien) »). Doublon de `rpi/vitis_rpi/` (déjà complet) : à clarifier avec Tesnim (quel programme tourne sur la RPi). Valeurs `[BANC]` maintenant en haut de `main.py`.
- **14/12 (matin)** [C] : `machine/vision_machine_ihm/` : programme du PC vision. `main.py`, `cycle.py` (origine, serrage, zéro, caméra 1 + 3 corrections, 26 × 10°, lame, coupe, caméra 2, retour), `serveur_ihm.py` (IHM C# sur 127.0.0.1:5010), `client_rpi.py` (son client du protocole v1), `simulateur_rpi.py`, `ihm_console.py`. Valeurs `[BANC]` dans son `config.py` : chargement 10 mm, caméra 1 à 120 mm, décalages caméra 1 → lame 60 mm et lame → caméra 2 40 mm (fictives, à mesurer). Déplacements manuels : ±50 mm et ±90° (à confirmer par Julien). **Vérifié le 14/12** : son client marche contre notre serveur (13 ordres, voir `JOURNAL.md`). Remarques : le commit `bfe2c42` contient des `__pycache__/*.pyc` ; ses positions devront rester dans la course mesurée (en simulation : 1 à 299 mm).
- **10/12 (après-midi)** [C] : `machine/classification_diametre/` (commit `c1c5a96`) : copie de `vitis_ihm` + caméra 2 en face de la face coupée, catégorie de diamètre (6 à 9 mm), comparaison caméra 1 / caméra 2 ; `classification.py` l. 15-18 vise le futur programme du cycle (PC maître, RPi esclave). Pas encore de protocole d'ordres ni de programme de cycle. Le dépôt contient des binaires C#, des `__pycache__` et des images de sessions (pas de `.gitignore` racine).
- **Liaison TCP** [C] (essais) : `connection/test_msg/pi_server.py` (RPi, écoute sur le port 5005, une ligne par message, répond `OK`) ; `pc_send.py` (PC, vers 192.168.10.2). `connection/test_send_file/` : même port ; `master.py` (PC) ; `slave.py` (RPi) n'accepte les fichiers que de 192.168.10.1.
- **Attention** [C] : `connection/test_send_file/slave.py` enregistre dans `~/received` et **exécute** tout `.py` reçu (délai 30 s), puis répond `DONE exit=...`. À ne pas reprendre sur le contrôleur (05 C16 ; exigence E6). Le mot `DONE` y a un autre sens que dans nos ordres (E4).
- **Protocole des ordres machine** [C] : **n'existe pas** au 10/12. Aucun fichier de Tesnim ne cite d'ordre machine ; `machine/` est vide. Seule trace : l'esquisse `MoteurPi` de `camera/00rotation_test/rotation.py` (TCP 192.168.1.50:5000, `ROT <degrés>`, réponse `OK`), valeurs d'essai anciennes.
- **IHM** [C] : `vitis_ihm/` (C# Avalonia, écran tactile du PC) parle au Python de vision en TCP local (127.0.0.1, port 5055). Aucun lien avec la RPi pour l'instant. Commits du 10/12 : nettoyage de `profil_coupe_0p01mm.py` et `serveur_ihm.py`, binaires recompilés.
