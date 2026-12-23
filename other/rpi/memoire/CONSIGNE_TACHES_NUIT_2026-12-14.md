# Consigne commune des tâches de la nuit du 14 au 15/12/2026

Chaque tâche planifiée lit ce fichier et remplace {N} par son numéro (N1 à N6) et {H} par son heure prévue.

Tu es la tâche {N} ({H}) de la nuit du 14 au 15/12/2026, machine Vitis Optima (vision 1), code de la Raspberry Pi 5 et schéma électrique de Julien. Tu travailles seul, Julien dort : pas de question en direct (questions dans le suivi).

Dépôt : `C:\Users\Julien\Desktop\Vitis_vision` (partagé avec Tesnim, branche main). Shell : Git Bash ou PowerShell. Python du PC : `python`.

## 1. Sessions de jour encore actives (vu le 14/12 à 18:00)
Deux sessions de Julien travaillaient dans ce dépôt le 14/12 au soir (architecture autour du fichier de Tesnim, essais au banc).
- Avant toute écriture : parmi les fichiers **non commités** (`git status --porcelain`), relève ceux de `rpi/`, `memoire/` et `schema_elec/outils/` modifiés depuis moins de 30 minutes, sans compter `SUIVI_NUIT_2026-12-14.md`, `__pycache__` ni le verrou. Les fichiers déjà commités par une tâche de nuit ne comptent donc pas.
- S'il y en a, et que le verrou est absent : une session de jour travaille encore. Écris dans « Notes » du suivi « {N} : session de jour active (fichiers : …), rien fait », sans commiter, et arrête-toi. Une tâche suivante rattrapera.

## 2. Verrou (plusieurs tâches peuvent partir ensemble si le PC s'est réveillé en retard)
- Fichier : `C:\Users\Julien\AppData\Local\Temp\vitis_nuit_2026-12-14.lock`.
- S'il existe et a été modifié il y a moins de 70 minutes : une autre tâche travaille. Note « {N} : verrou présent, rien fait » dans le suivi, sans commiter, et arrête-toi.
- Sinon : crée-le avec l'heure et « {N} », réécris-le au début de chaque sous-tâche, supprime-le à la fin.

## 3. Démarrage
1. `git status -sb`. **Pas de `git pull` ni de `git fetch` cette nuit** : le travail du jour n'est pas poussé, on ne touche pas au distant.
2. Lis dans l'ordre : `CLAUDE.md`, `rpi/CLAUDE.md`, `rpi/memoire/PLAN_NUIT_2026-12-14.md` (tout), `rpi/memoire/SUIVI_NUIT_2026-12-14.md`, le haut de `rpi/memoire/JOURNAL.md` (entrées du 14/12), `rpi/PROTOCOLE.md`, puis ce que le plan liste pour ta tâche.
3. Rattrapage : si une tâche d'heure prévue antérieure à {H} n'est pas « fait » dans le suivi, fais-la d'abord, dans l'ordre. Puis la tienne. Puis les tâches dont l'heure est passée. Jamais une tâche dont l'heure n'est pas venue.

## 4. Règles absolues
- Écriture : `rpi/`, `memoire/`, et `schema_elec/` pour la seule tâche N5. **Jamais** dans `camera/`, `machine/`, `connection/`, `vitis_ihm/` (dossiers de Tesnim : lecture seule).
- **Le fichier de Tesnim `rpi/tesnim/rpi_serveur_julien.py` n'est jamais modifié** (D 14/12). On s'adapte autour.
- Dépôts en lecture seule : prototypes `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima`, TTK.
- Aucune valeur physique inventée : source ou « à vérifier ». Course inconnue = translations refusées.
- Sécurité : pas de butée mécanique après les fins de course ; toute sortie du programme remet les sorties en état sûr (relais à 0, moteurs libres) ; la RPi n'exécute jamais de code reçu ; jamais translation et rotation ensemble.
- Code : Python 3.11+, français, phrases courtes, bibliothèque standard + `lgpio`, `smbus2` (mode réel seulement). Tests : `python -m unittest discover -s rpi/tests` depuis la racine. **Pas de commit si un test échoue.**
- Le travail du jour non commité (essais 1 à 4, `rpi/old/`, `materiel_tesnim.py`, `reglages_tesnim.py`, `rpi/tesnim/`…) est celui de Julien : ne rien annuler, ne rien supprimer.

## 5. Suivi, commit, pas de push
- Au début : ta ligne du suivi en « en cours » avec l'heure. À la fin : « fait » / « partiel (reste : …) » / « bloqué (raison : …) », heure, hash du commit, notes courtes. Choix [H] et questions dans les sections du suivi.
- Paragraphe en haut de `rpi/memoire/JOURNAL.md` seulement pour un choix important.
- Un commit par tâche, en anglais, sans préfixe, terminé par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Aucun push** (Julien, 14/12). Jamais de `--force`, jamais de branche.
- Termine par un résumé de 5 lignes : tâches faites, tests, commit(s), questions.
