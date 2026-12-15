# Mémoire du projet Vitis Optima

Point d'entrée unique pour reprendre le projet sans relire l'historique. Mémoire de **tout le projet** (schéma électrique, RPi, vision), pas seulement du schéma.
Créée le 30/11/2026 (nuit, Claude Code, sans Julien) à partir de `PROMPT_INITIAL_2026-11-30.md`.

## Ordre de lecture
| Fichier | Contenu |
|---|---|
| [01_PROJET.md](01_PROJET.md) | Client, machines, personnes, planning, partage du dépôt |
| [02_MATERIEL.md](02_MATERIEL.md) | Matériel repère par repère, avec sa source ; symboles WinRelais |
| [03_ARCHITECTURE.md](03_ARCHITECTURE.md) | 230 V, AU, 48 V, 24 V, 5 V, RPi, liaison PC vision |
| [04_REGLES_DESSIN.md](04_REGLES_DESSIN.md) | Règles de dessin (reprises de TTK, puis celles de Julien) ; plan des folios |
| [05_POINTS_OUVERTS.md](05_POINTS_OUVERTS.md) | Questions, valeurs à vérifier, incohérences, risques |
| [06_EN_COURS.md](06_EN_COURS.md) | Version actuelle du schéma, travail en cours |
| [07_METHODE_TRAVAIL.md](07_METHODE_TRAVAIL.md) | Dépôt, génération, contrôles, git, façon de répondre ; méthode reprise de TTK |
| [08_IMPLANTATION.md](08_IMPLANTATION.md) | Implantation de l'armoire |
| [09_HISTORIQUE_PROTOTYPES.md](09_HISTORIQUE_PROTOTYPES.md) | Prototypes V1-V3 (dépôt `Vitis-Optima`) : client, principe, historique, ce qui a marché ou non |
| [10_CODE_RPI_PROTOTYPES.md](10_CODE_RPI_PROTOTYPES.md) | Code RPi des prototypes : brochage MCP23017, drivers, timings, défauts, journal, service systemd |
| [11_CONTEXTE_CODE.md](11_CONTEXTE_CODE.md) | Contexte du code à venir : contrôle RPi, options de liaison RPi ↔ PC vision, entrées attendues par la vision de Tesnim |
| [12_DRIVER_DM860T.md](12_DRIVER_DM860T.md) | Drivers pas-à-pas DM860T (StepperOnline) : notice, réglages DIP de la machine, délais, ce que ça change pour la RPi |
| [DECISIONS.md](DECISIONS.md) | Décisions datées avec statut |
| [JOURNAL_ECHANGES.md](JOURNAL_ECHANGES.md) | Un paragraphe par échange |
| [QUESTIONS_POUR_JULIEN.md](QUESTIONS_POUR_JULIEN.md) | Questions en attente de réponse, par thème |
| [revues/](revues/) | Retours de Julien par version (`AAAA-MM-JJ_retours_julien_vNN.md`) |
| `PROMPT_INITIAL_2026-11-30.md` | Cadrage du 30/11/2026, mot pour mot (référence, ne pas modifier) |
| `PLAN_NUIT_2026-11-30.md`, `RAPPORT_NUIT_2026-11-30.md` | Nuit n° 1 du 30/11 (faite) |
| `CONSIGNES_JULIEN_2026-11-30_soir.md`, `SUIVI_NUIT_2026-11-30.md`, `RAPPORT_NUIT_2_2026-12-01.md` | Nuit n° 2 : retours de Julien, suivi des 12 tâches, rapport du matin |

## Statuts
- **[D]** décision de Julien
- **[C]** confirmé (document, fournisseur, essai)
- **[H]** hypothèse ou proposition de l'assistant, non validée
- **[?]** ouvert

## Règle de mise à jour
- **Consigner chaque échange, même une simple question** : fichier du thème, `DECISIONS.md`, `JOURNAL_ECHANGES.md`.
- Une information nouvelle va dans le fichier de son thème, avec sa date et son statut.
- Une information qui change **remplace** l'ancienne dans le fichier de thème. L'historique reste dans `DECISIONS.md` et `JOURNAL_ECHANGES.md`.
- Les points « à vérifier » vont dans `05_POINTS_OUVERTS.md`, **jamais sur le schéma** (pas de note encadrée).
- Aucune valeur inventée : source citée, ou « à vérifier ».
- Partie vision : seulement ce que Julien ou Tesnim fournissent (sections « Vision (Tesnim) » de 01 et 03).

Dernière mise à jour : 01/12/2026 (nuit n° 2 ; brouillon v1 ; rapport `RAPPORT_NUIT_2_2026-12-01.md`).
