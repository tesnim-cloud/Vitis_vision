# Vitis_vision : consignes pour l'assistant

Lu automatiquement au démarrage d'une session Claude Code dans ce dépôt.

## Partage du dépôt
| Partie | Responsable | Dossiers |
|---|---|---|
| Vision | Tesnim (propriétaire du dépôt) | `camera/`, `machine/`, `connection/`, `test.txt` : **ne pas modifier, ne pas committer** |
| Schéma électrique et RPi | Julien (BEBL, contributeur) | `schema_elec/` |
| Mémoire du projet entier | partagée | `memoire/` |

## Avant de répondre
1. Lire `memoire/` : `README.md`, puis `07_METHODE_TRAVAIL.md`, puis 01 à 08, `05_POINTS_OUVERTS.md` et `QUESTIONS_POUR_JULIEN.md`.
2. Consigner chaque échange, même une simple question : fichier du thème, `memoire/DECISIONS.md`, `memoire/JOURNAL_ECHANGES.md`.

## Règles
- Schéma **généré** par `schema_elec/outils/vitis_schema.py` ; jamais de .xrs modifié à la main ; ne jamais toucher `schema_elec/schema/modele/SCHEMA_ELEC_VITIS.xrs`.
- Contrôle par calcul : `sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA`, tout à 0. Pas d'aperçu image. Pas de note encadrée sur les folios.
- Aucune valeur inventée (« à vérifier »). Français, phrases courtes, au plus 3-4 questions numérotées.
- Dépôt TTK (`C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC`) : référence en **lecture seule**.
- Git : commits en anglais sans préfixe ; `git pull --rebase` avant de travailler ; **jamais de push sans l'accord de Julien** ; jamais de `--force`.
