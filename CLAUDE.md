# Vitis_vision : consignes pour l'assistant

Lu automatiquement au démarrage d'une session Claude Code dans ce dépôt.

## Objet du dépôt
Machine **vision 1** de Vitis Optima (bois de vigne) : vision (Tesnim), contrôle RPi, schéma électrique (Julien, BEBL). Plus tard, peut-être une machine de **tri** sur la même base.
Avant : prototypes V1-V3 sans vision (dépôt `Vitis-Optima`, lecture seule) ; voir `memoire/09` à `11`.

## Partage du dépôt
| Partie | Responsable | Dossiers |
|---|---|---|
| Vision | Tesnim (propriétaire du dépôt) | `camera/`, `machine/`, `connection/`, `vitis_ihm/` |
| Schéma électrique | Julien (BEBL, contributeur) | `schema_elec/` |
| Code de la RPi 5 | Julien | `rpi/` |
| Mémoire du projet entier | partagée | `memoire/` |

Chaque dossier de Julien et `memoire/` a son `CLAUDE.md` court (rôle, fichiers clés, règles).

## Qui travaille ? (lire d'abord)
Le dépôt est partagé : chaque personne ne modifie que ses dossiers.
- **Session de Tesnim (vision)** : elle modifie librement ses dossiers de vision. Elle ne modifie pas `rpi/` ni `schema_elec/` (à Julien). Pour piloter la machine depuis le PC : lire **`rpi/PROTOCOLE.md`** (commencer par le § 12, architecture et intégration), puis, dès qu'ils existent, `rpi/GUIDE_TESNIM.md` et `rpi/client_pc/` (module client et simulateur de la RPi, à importer ou copier côté PC). Une demande de changement du protocole passe par Julien. Le reste de ce fichier (« Avant de répondre », « Règles ») concerne les sessions de Julien.
- **Session de Julien (RPi, schéma)** : tout ce qui suit s'applique. Les dossiers de vision : **ne pas modifier, ne pas committer** (pas de CLAUDE.md non plus).

## Avant de répondre (sessions de Julien)
1. Lire `memoire/` : `README.md`, puis `07_METHODE_TRAVAIL.md`, puis 01 à 08, `05_POINTS_OUVERTS.md` et `QUESTIONS_POUR_JULIEN.md`.
2. Selon le sujet (code RPi : lire aussi `rpi/CLAUDE.md`) : `09_HISTORIQUE_PROTOTYPES.md` (client, principe, V1-V3), `10_CODE_RPI_PROTOTYPES.md` (brochage, drivers, timings), `11_CONTEXTE_CODE.md` (contrôle RPi, liaison RPi ↔ PC vision, entrées de la vision).
3. Consigner chaque échange, même une simple question : fichier du thème, `memoire/DECISIONS.md`, `memoire/JOURNAL_ECHANGES.md`.

## Règles (sessions de Julien)
- **Règle n° 1 (09/12/2026)** : tout fichier technique (code, scripts, essais) va dans `rpi/` ; `memoire/` reste modifiable ; jamais rien dans les dossiers de la vision.
- Schéma **généré** par `schema_elec/outils/vitis_schema.py` ; jamais de .xrs modifié à la main ; ne jamais toucher `schema_elec/schema/modele/SCHEMA_ELEC_VITIS.xrs`.
- Contrôle par calcul : `sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA`, tout à 0. Pas d'aperçu image. Pas de note encadrée sur les folios.
- Aucune valeur inventée (« à vérifier »). Français, phrases courtes, au plus 3-4 questions numérotées.
- Dépôts en **lecture seule** : TTK (`C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC`, référence de méthode) et prototypes (`C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima`).
- Git : commits en anglais sans préfixe ; `git pull --rebase` avant de travailler ; **jamais de push sans l'accord de Julien** ; jamais de `--force`.
