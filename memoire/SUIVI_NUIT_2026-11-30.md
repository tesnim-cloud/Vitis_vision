# Suivi de la nuit n° 2 (30/11 au 01/12/2026)

Fichier de suivi **commun** aux 12 tâches planifiées (une par heure, 18:30 à 05:30). Chaque tâche le lit en entrant et l'écrit en sortant. Elles ne se parlent pas : c'est leur seul canal.
Consignes : `PROMPT_INITIAL_2026-11-30.md` (cadrage) + `CONSIGNES_JULIEN_2026-11-30_soir.md` (retours du soir, priment en cas d'écart). Nuit n° 1 (faite) : `PLAN_NUIT_2026-11-30.md`, `RAPPORT_NUIT_2026-11-30.md`.

## Règles communes (toutes les tâches)
1. **Entrée** : `git pull --rebase` (si échec réseau : continuer en local) ; lire ce fichier, `CLAUDE.md`, `memoire/README.md`, `07`, `04`, `05`, et les sorties des tâches dont tu dépends.
2. **Statut** : passe ta ligne à « en cours (HH:MM) » et commite ce seul changement tout de suite.
3. **Ne jamais bloquer** : si une dépendance est « bloqué » ou « partiel », fais la part de ta tâche qui ne dépend pas d'elle, note le reste « reporté ». Si une autre tâche est « en cours » depuis **moins de 60 min**, ne touche pas à ses fichiers (liste « Fichiers » ci-dessous) ; si c'est **plus de 60 min**, elle est interrompue : passe-la à « interrompu » et la tâche N12 la reprendra.
4. **Interdits** : écrire dans `C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC` ou `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima` (lecture seule) ; toucher `camera/`, `machine/`, `connection/`, `test.txt` (Tesnim) ; modifier `schema_elec/schema/modele/` ; inventer une référence ou une valeur (« à définir » / « à vérifier » dans la mémoire, champ vide sur le folio) ; note encadrée sur un folio ; aperçu image ; `--force` ; push (sauf N12).
5. **Simple et propre** (Julien) : le moins d'appareils et de folios possible, symboles de la librairie standard quand la référence est inconnue.
6. **Contrôle** : tout folio dessiné passe `sh schema_elec/outils/controles/tout.sh <scratchpad>/essai.xrs 01/12/2026` à 0 avant commit. Sinon : ne pas commiter le dessin cassé, consigner l'écart ici.
7. **Commits** : petits, en anglais sans préfixe, un par étape logique (Julien veut lire le raisonnement). Toujours commiter avant de sortir.
8. **Sortie** : ta ligne à « fait », « partiel » ou « bloqué » + une ligne dans « Journal des tâches » (fait, décidé, erreurs, reste) ; `JOURNAL_ECHANGES.md` et `DECISIONS.md` si décision [H] ; commit.
9. Questions : jamais en direct ; dans `QUESTIONS_POUR_JULIEN.md` (au plus 3-4 par thème).

## Tâches
| N° | Heure | Objectif | Livrable | Dépend de | Fichiers touchés | Statut |
|---|---|---|---|---|---|---|
| N1 | 18:30 | Contexte des prototypes (1/3) : lire `README.md`, `indus_V3/README.md`, `LOGIQUE.md`, `CHANGEMENTS_V3.md`, `indus_V2/*.md` de Vitis-Optima. Client, attendus, principe de la machine (greffage ? sarments ?), historique V1-V3, ce qui a marché ou non | `memoire/09_HISTORIQUE_PROTOTYPES.md` ; 01 complété (client, machines) | — | 09, 01 | en cours (18:30) |
| N2 | 19:30 | Contexte (2/3) : code RPi V3 (`config.py`, `libs/*`, `main.py`, `vitis-optima.service`, `indus/mcp23017.py`, tests) : brochage MCP23017, E/S, moteurs (PUL/DIR/ENA, timings), relais, boutons, capteurs, modes, journal, service systemd | `memoire/10_CODE_RPI_PROTOTYPES.md` ; 02 et 03 complétés avec ce qui est **constaté** dans le code (source : fichier + ligne) | — | 10, 02, 03 | à faire |
| N3 | 20:30 | Contexte (3/3) : contexte pour le code à venir : contrôle RPi de la machine vision, communication RPi ↔ PC vision (options simples, sans trancher), entrées attendues par la vision de Tesnim (lire `camera/` de Tesnim **sans modifier**). Incohérences avec le cadrage → 05 | `memoire/11_CONTEXTE_CODE.md` ; 03 (sections RPi, liaison PC, Vision) ; 05 | N1, N2 (sinon partiel) | 11, 03, 05 | à faire |
| N4 | 21:30 | `CLAUDE.md` court dans chaque dossier de Julien (`memoire/`, `schema_elec/`, `schema_elec/outils/`, `schema_elec/outils/controles/`, `schema_elec/schema/`, `schema_elec/implantation/`, `schema_elec/librairie_winrelais/`) ; **pas** dans les dossiers de Tesnim (question à Julien). Mettre à jour le `CLAUDE.md` racine (machine vision, puis tri ; liens 09-11) | `CLAUDE.md` | — | CLAUDE.md | à faire |
| N5 | 22:30 | Choix par défaut **simples** pour dessiner sans les références (Julien enverra le matériel demain) : un choix [H] par point B1-B10 de 05, motivé en une ligne, réversible. Spécification des folios 10, 11, 12, 20, 21, 22 (appareils, symboles de librairie, bornes, câbles) dans 04. Lire les folios équivalents de TTK v46 par calcul (`folio.py` sur `TTK-SCHEMA-ELEC/schema/generes/release/TTK_2026-11-30_v46.xrs`) | 04 (section « Spécification v1 »), DECISIONS, 05 | N2 (sinon partiel) | 04, 05, DECISIONS | à faire |
| N6 | 23:30 | Dessiner f10 (arrivée, différentiel, disjoncteurs) et f11 (prises, voyants) dans `vitis_schema.py` | script + contrôles à 0 | N5 | vitis_schema.py | à faire |
| N7 | 00:30 | Dessiner f12 (AU, bobine et pôles du contacteur, contact auxiliaire en option) | idem | N5 (N6 conseillé) | vitis_schema.py | à faire |
| N8 | 01:30 | Dessiner f20 (alimentation 48 V, U1 / U2 DM860H, bornes, câbles, M1 / M2) | idem | N5 | vitis_schema.py | à faire |
| N9 | 02:30 | Dessiner f21 (alimentation 24 V, électrovannes bistables) et f22 (5 V RPi, option prise) ; f60 E/S RPi seulement si N2 donne un brochage sûr | idem | N5 | vitis_schema.py | à faire |
| N10 | 03:30 | Générer f70 (plans de bornier), f80 (câbles), f90 (nomenclature) : `saisie.json` Vitis (bornes, câbles), `nomenclature.py` ; synoptique et sommaire à jour | script, saisie.json | N6-N9 (ce qui existe) | vitis_schema.py, saisie.json | à faire |
| N11 | 04:30 | Contrôle croisé sévère : `tout.sh`, `folio.py` sur chaque folio, comparaison des pratiques avec TTK v46 (types de fil, couleurs, renvois, bornes, PE, cartouche), cohérence mémoire ↔ schéma ↔ 05. Corriger ce qui est faux, consigner le reste | corrections + section « Contrôle N11 » ici | N6-N10 | tous | à faire |
| N12 | 05:30 | Rattrapage des tâches « interrompu » / « reporté » si possible ; brouillon **v1** dans `schema_elec/schema/generes/brouillon/` (+ `_verification.md`) ; `RAPPORT_NUIT_2_2026-12-01.md` court ; contrôle final (TTK et Tesnim intacts) ; `git pull --rebase` puis **push** (autorisé par Julien le 30/11 au soir), jamais `--force` ; si conflit, ne pas forcer, consigner | rapport, push | toutes | tous | à faire |

## Journal des tâches
(une ligne par tâche : heure, statut, fait, décisions, erreurs, reste)
- 30/11 17:55, session interactive : retours de Julien consignés (`CONSIGNES_JULIEN_2026-11-30_soir.md`) ; cartouche Paris / Trappes réglé (05 C4 retiré) ; question dossier, CLAUDE.md, Tesnim : réglées ; 12 tâches programmées ; ancienne tâche filet supprimée.
