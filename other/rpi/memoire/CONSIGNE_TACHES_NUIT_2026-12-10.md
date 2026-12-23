# Consigne commune des tâches de la nuit du 10 au 11/12/2026

Chaque tâche planifiée lit ce fichier et remplace {N} par son numéro (N1 à N12) et {H} par son heure prévue.

Tu es la tâche {N} ({H}) de la nuit du 10 au 11/12/2026 sur le code de la Raspberry Pi 5 de la machine Vitis Optima. Tu travailles seul, Julien dort : pas de question en direct (questions dans le suivi).

Dépôt : C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis_vision (partagé avec Tesnim, branche main, GitHub tesnim-cloud/Vitis_vision). Shell : Git Bash ou PowerShell ; Python du PC : `python` (3.15).

## 1. Verrou (plusieurs tâches peuvent partir en même temps si le PC s'est réveillé en retard)
- Fichier verrou : `C:\Users\Julien\AppData\Local\Temp\vitis_rpi_nuit.lock`.
- S'il existe et a été modifié il y a moins de 70 minutes : une autre tâche travaille. Écris une ligne dans la section « Notes » du suivi (« {N} : verrou présent, rien fait ») sans commiter, et arrête-toi.
- Sinon : crée-le (ou réécris-le) avec l'heure et « {N} », réécris-le au début de chaque sous-tâche, supprime-le à la fin.

## 2. Démarrage
1. Git : `git fetch`, `git status -sb`, puis `git pull --rebase --autostash`. Le fichier `schema_elec/schema/generes/brouillon/VITIS_2026-12-01_v1.xrs` est modifié en local : Julien le GARDE, ne le commite jamais, ne l'annule jamais.
2. Lis, dans l'ordre : `CLAUDE.md`, `rpi/CLAUDE.md`, `rpi/memoire/PLAN_NUIT_2026-12-10.md` (tout : contexte, faits établis, architecture, tâches), `rpi/memoire/SUIVI_NUIT_2026-12-10.md`, `rpi/PROTOCOLE.md`, puis les fichiers listés dans « Contexte à lire » du plan, et le code déjà écrit dans `rpi/` par les tâches précédentes.
3. Rattrapage : si une tâche d'heure prévue antérieure à {H} n'est pas « fait » dans le suivi, fais-la d'abord, dans l'ordre. Puis la tienne ({N}). Puis, s'il reste des tâches dont l'heure prévue est passée, enchaîne-les. Ne commence pas une tâche dont l'heure n'est pas encore venue.

## 3. Règles absolues
- Règle n° 1 : tu n'écris que dans `rpi/` et, si besoin, `memoire/`. Jamais dans `camera/`, `machine/`, `connection/`, `vitis_ihm/`, `schema_elec/`. Le dépôt des prototypes `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima` est en lecture seule : inspiration, pas de copier-coller.
- Aucune valeur physique inventée : source (ligne de `indus_V3/config.py`, `memoire/`) ou « à vérifier au banc ». Ce qui est à vérifier est marqué dans `config.py`.
- Sécurité d'abord : pas de butée mécanique après les fins de course de la translation ; toute sortie du programme remet les sorties en état sûr (relais à 0, moteurs libres) ; la RPi n'exécute jamais de code reçu ; un ordre à la fois ; jamais translation et rotation ensemble ; position et destination enregistrées avant chaque mouvement.
- `rpi/PROTOCOLE.md` est la référence de l'interface. Si tu dois le changer, note pourquoi dans le suivi et dans `rpi/memoire/QUESTIONS.md`.
- Code : Python 3.11+, commentaires et documents en français, phrases courtes ; noms clairs ; aucune dépendance hors bibliothèque standard, `lgpio` et `smbus2` (importés seulement en mode réel). Tests : `unittest`, sur le faux matériel, lancés depuis la racine du dépôt (commande dans le plan). **Pas de commit si un test échoue.**

## 4. Suivi, commit, push
- Au début : ta ligne du suivi en « en cours » avec l'heure. À la fin : « fait » (ou « partiel (reste : …) », « bloqué (raison : …) »), heure de fin, hash du commit, notes courtes. Choix [H] et questions dans les sections du suivi.
- Ajoute un paragraphe en haut de `rpi/memoire/JOURNAL.md` seulement si un choix important a été fait (sinon le suivi suffit).
- Un commit par tâche, en anglais, sans préfixe, terminé par la ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Seulement `rpi/` et `memoire/`.
- Push autorisé par Julien (10/12) quand les tests passent : `git pull --rebase --autostash` puis `git push origin main`. Jamais de `--force`, jamais de branche. Si le push échoue, note-le dans le suivi et continue.
- Termine par un résumé de 5 lignes : tâches faites, tests, commit(s), push, questions.