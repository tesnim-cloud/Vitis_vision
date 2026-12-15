# Vitis_vision : consignes pour l'assistant

Lu automatiquement au démarrage d'une session Claude Code dans ce dépôt. Mis à jour le 15/12/2026.

## Objet du dépôt
Machine **vision 1** de Vitis Optima (bois de vigne, greffons) : vision à 2 caméras (Tesnim), contrôle par une RPi 5 et schéma électrique (Julien, BEBL). Plus tard, peut-être une machine de **tri** sur la même base.
Avant : prototypes V1 à V3 sans vision (dépôt `Vitis-Optima`, lecture seule) ; voir `memoire/09` à `11`.
Dépôt GitHub : `tesnim-cloud/Vitis_vision`, branche `main` (Tesnim pousse aussi sous le nom `Tisu-star`).

## Machine en une image
```
 caméra 1 (avant coupe) ─┐                                   Ethernet direct, TCP 5005, protocole v1
 caméra 2 (face coupée) ─┤► PC vision (Ubuntu, Tesnim) ◄──────────────────────► RPi 5 (Julien) ► 2 DM860H, 2 EV, 3 galets
 écran tactile (IHM C#) ─┘   192.168.10.1, MAÎTRE du cycle                         192.168.10.2, ESCLAVE
```
Cycle mené par le PC : translation vers la caméra 1, analyse en rotation, translation vers la lame, coupe, analyse caméra 2, translation, desserrage. La RPi exécute des ordres numérotés (0 à 10) et garde les sécurités locales.

## Carte des dossiers
| Dossier | Responsable | Contenu |
|---|---|---|
| `camera/` | Tesnim | Essais de vision numérotés : `0` à `6` (identification, œil, nœud, périgée, coupe), `7test_oblong_cam2` (caméra 2), `8test_classification_diametre`, `9test_ihm` (IHM des 2 caméras), `10test_vision_avant_machine` (dernier essai avant la machine). |
| `machine/` | Tesnim | Ce qui tourne sur la machine. `vision/` + `ihm/` + `lancer_vitis.sh` : vision des 2 caméras sur un seul écran tactile (`LISEZMOI.md`). `classification_diametre/` : version précédente, gardée. **`vision_machine_ihm/`** : vision + machine (`main.py` cycle et boutons, `rpi_v1.py` client de la RPi, `rpi_serveur_julien.py` programme écrit pour la RPi, `README.md`). |
| `connection/` | Tesnim | Premiers essais de liaison PC ↔ RPi (`test_msg/`, `test_send_file/`, ce dernier exécute tout `.py` reçu : essai seulement, `memoire/05` C16). |
| `vitis_ihm/` | Tesnim | Première vision caméra 1 + IHM tactile C# (Avalonia), gardée. |
| `rpi/` | Julien | Programme de la RPi 5 (`rpi/CLAUDE.md`). |
| `schema_elec/` | Julien | Schéma électrique WinRelais généré par script (`schema_elec/CLAUDE.md`). |
| `memoire/` | partagée | Mémoire du projet entier (`memoire/CLAUDE.md`, `README.md`). |

Chaque dossier de Julien et `memoire/` a son `CLAUDE.md` court. Les dossiers de Tesnim ont des `LISEZMOI.md` / `README.md` (pas de CLAUDE.md). `.gitignore` racine (Tesnim, 15/12) : `__pycache__`, `bin/`, `obj/` jamais commités.

## Programme de la RPi (D 14/12/2026)
- Base : le fichier de Tesnim `machine/vitis_machine/protocole/rpi_serveur_julien.py` (réseau + service des ordres), **une seule copie dans le dépôt, la sienne** (D 15/12/2026), lue directement dans son dossier, **jamais modifiée**. Nouvelle version : `rpi/tesnim/README.md`. Lancement sur la RPi : `rpi/service.sh` (systemd).
- Julien fournit autour : `rpi/vitis_rpi/materiel_tesnim.py` (ses 7 fonctions matériel), `reglages_tesnim.py` (réglages de `config.py` imposés, écarts de sa version contournés), `main.py` (lancement, arrêt sûr), `impulsions.py` (tx_pulse), `config.py` (seul fichier de réglage). Code remplacé : `rpi/old/`.
- Écarts de son fichier avec le protocole : `rpi/memoire/RELECTURE_SERVEUR_TESNIM.md` (message prêt pour Tesnim à la fin).
- Interface : `rpi/PROTOCOLE.md` (v1, référence). Banc : `rpi/essais/` et `PROCEDURE_BANC.md`. État : `rpi/memoire/AVANCEMENT.md`, dernier rapport `rpi/memoire/RAPPORT_*.md`.

## Qui travaille ? (lire d'abord)
Le dépôt est partagé : chaque personne ne modifie que ses dossiers.
- **Session de Tesnim (vision)** : elle modifie librement `camera/`, `machine/`, `connection/`, `vitis_ihm/`. Elle ne modifie pas `rpi/` ni `schema_elec/` (à Julien). Pour la machine, lire **`rpi/GUIDE_TESNIM.md`**, puis `rpi/PROTOCOLE.md` (§ 12 : architecture et intégration) et `rpi/memoire/RELECTURE_SERVEUR_TESNIM.md`. Simulation sans machine : `python3 -m vitis_rpi.main --simulation` depuis `rpi/` (ou son `rpi_serveur_julien.py --simule`). Une demande de changement du protocole passe par Julien. Le reste de ce fichier (« Avant de répondre », « Règles ») concerne les sessions de Julien.
- **Session de Julien (RPi, schéma)** : tout ce qui suit s'applique. Les dossiers de Tesnim : **lecture seule, ne pas modifier, ne pas commiter** (pas de CLAUDE.md non plus).
- Plusieurs sessions de Julien peuvent tourner en même temps dans ce dossier : avant d'écrire, regarder `git status` ; ne jamais annuler ni commiter à la légère un fichier modifié par une autre session.

## Avant de répondre (sessions de Julien)
1. Lire `memoire/` : `README.md`, puis `07_METHODE_TRAVAIL.md`, puis 01 à 08, `05_POINTS_OUVERTS.md` et `QUESTIONS_POUR_JULIEN.md`.
2. Selon le sujet :
   - code RPi : `rpi/CLAUDE.md`, `rpi/memoire/` (README, AVANCEMENT, QUESTIONS, haut du JOURNAL), puis `09_HISTORIQUE_PROTOTYPES.md`, `10_CODE_RPI_PROTOTYPES.md`, `11_CONTEXTE_CODE.md` ;
   - schéma : `schema_elec/CLAUDE.md` et ceux de ses sous-dossiers, `04_REGLES_DESSIN.md`, `06_EN_COURS.md` ;
   - côté PC (pour comprendre, sans modifier) : `machine/vision_machine_ihm/README.md`, `machine/LISEZMOI.md`.
3. Consigner chaque échange, même une simple question : fichier du thème, `memoire/DECISIONS.md`, `memoire/JOURNAL_ECHANGES.md` (et `rpi/memoire/JOURNAL.md` pour la RPi).

## Règles (sessions de Julien)
- **Règle n° 1 (09/12/2026)** : tout fichier technique (code, scripts, essais) va dans `rpi/` ; `memoire/` reste modifiable ; jamais rien dans les dossiers de Tesnim.
- Le fichier de Tesnim (`machine/vitis_machine/protocole/rpi_serveur_julien.py`) n'est jamais modifié ni copié : on s'adapte autour.
- Schéma **généré** par `schema_elec/outils/vitis_schema.py` ; jamais de .xrs modifié à la main ; ne jamais toucher `schema_elec/schema/modele/SCHEMA_ELEC_VITIS.xrs`. Dernier brouillon : `schema_elec/schema/generes/brouillon/VITIS_2026-12-15_v2.xrs`.
- Contrôle par calcul : `sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA`, tout à 0. Pas d'aperçu image. Pas de note encadrée sur les folios.
- Tests de la RPi (PC, faux matériel) : `python -m unittest discover -s rpi/tests` depuis la racine ; pas de commit si un test échoue.
- Aucune valeur inventée (« à vérifier »). Français, phrases courtes, au plus 3-4 questions numérotées.
- Dépôts en **lecture seule** : TTK (`C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC`, référence de méthode) et prototypes (`C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima`).
- Git : commits en anglais sans préfixe ; `git pull --rebase` avant de travailler ; **jamais de push sans l'accord de Julien** ; jamais de `--force`.

## Chemins utiles
- PC de Julien : `C:\Users\Julien\Desktop\Vitis_vision`.
- RPi : utilisateur `bebl`, `/home/bebl/Desktop/Vitis_vision` (clone complet, nécessaire : le serveur est dans `machine/`), accès par Raspberry Pi Connect, jamais d'écran branché.
- PC vision (Ubuntu) : `~/Desktop/vitis/Vitis_vision`.
