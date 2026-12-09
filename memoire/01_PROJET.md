# 01 · Projet

Source : cadrage du 30/11/2026 (`PROMPT_INITIAL_2026-11-30.md`), sauf mention.

## Bureau d'études
- BEBL : Bureau d'étude Bailly Levert. Adresse de l'entreprise (cartouche) : 70 boulevard Beaumarchais, Paris 75011 (boîte postale). Lieu d'exécution (où l'on travaille) : Trappes [D 30/11 soir]. Les deux sont distincts.
- Julien Thro : ingénieur électronique et électrotechnique, seul ingénieur de BEBL. Dessinateur du schéma (THRO.J au cartouche).

## Client
- Client du projet Vitis Optima : [?] (nom exact à écrire sur la page de garde, à demander à Julien).
- Absent du dépôt des prototypes `Vitis-Optima` (aucune occurrence, lecture du 30/11, N1). Objet travaillé : du bois de vigne (« branche ») ; poste fille appelé « greffon » ; lecture [H] : aide au greffage de la vigne, à confirmer. Détail : `09_HISTORIQUE_PROTOTYPES.md`.

## Machines
| Machine | Statut | Remarque |
|---|---|---|
| V1, V2, V3 | historiques (prototypes) | Pilotage manuel par RPi 5, sans vision. V1 (`indus/`, 07/2026) : 1 MCP23017, vérins de coupe et de mise en position, sans moteur. V2 (`indus_V2/`, 09-10/2026) : postes mère / fille liés (maître / esclave), NEMA 34 + JK-DM860H, MeanWell NDR-240-48 [C, prompt]. V3 (`indus_V3/`, validée le 04/11/2026) : postes indépendants, mandrin pneumatique tourné par un NEMA 24 StepperOnline 24IP65-30, translation à la main. Dépôt : `Vitis-Optima` (github.com/JulienBEBL/Vitis-Optima). Détail : `09_HISTORIQUE_PROTOTYPES.md`. |
| Machine vision 1 | en cours (ce schéma) | Échéance ferme : **10/01/2027** [D]. Plus des protos : « ça commence à être des machines » (Julien, 30/11 soir). |
| Machine de tri | éventuelle, plus tard [D 30/11 soir] | Le dépôt `Vitis_vision` pourra la servir aussi. |
| Machines vision 2 et 3 | hors sujet pour l'instant [D] | |

Ne pas confondre `Vitis-Optima` (ancien prototype) et `Vitis_vision` (machine vision, ce dépôt).

## Personnes et rôles
| Personne | Rôle |
|---|---|
| Julien Thro (BEBL) | Schéma électrique, armoire, pupitre, RPi et son PCB. Contributeur du dépôt. |
| Tesnim | Doctorante, propriétaire du dépôt `Vitis_vision` (github.com/tesnim-cloud/Vitis_vision). Partie vision. D'accord pour `memoire/` à la racine [D, prompt]. |

## Partage du dépôt `Vitis_vision`
| Dossier | Propriétaire | Règle |
|---|---|---|
| `camera/`, `machine/`, `connection/`, `vitis_ihm/` | Tesnim | Ne pas modifier, ne pas committer |
| `memoire/` | projet entier (créé par Julien) | Tesnim peut s'en inspirer |
| `schema_elec/` | Julien | Schéma électrique et outils |
| `rpi/` | Julien | Code et développement de la RPi 5 (créé le 09/12/2026) |
| `CLAUDE.md` (racine) | Julien | Renvoie vers `memoire/` |

## Planning
- 30/11/2026 : cadrage de la machine vision 1 (chat Claude), création de la mémoire et de `schema_elec/` (nuit).
- 10/01/2027 : échéance ferme de la machine 1 [D].

## Vision (Tesnim)
Renseigné seulement avec ce que Julien ou Tesnim fournissent.
- Constat du 30/11 (lecture du dépôt, sans interprétation) : `camera/` contient des essais Python numérotés (`00rotation_test` à `6test_coupe`) et leurs résultats (CSV, PNG) ; `machine/` et `connection/` sont vides.
