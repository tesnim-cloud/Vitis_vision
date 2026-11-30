# 01 · Projet

Source : cadrage du 30/11/2026 (`PROMPT_INITIAL_2026-11-30.md`), sauf mention.

## Bureau d'études
- BEBL : Bureau d'étude Bailly Levert. Adresse de l'entreprise (cartouche) : 70 boulevard Beaumarchais, Paris 75011 (boîte postale). Lieu d'exécution (où l'on travaille) : Trappes [D 30/11 soir]. Les deux sont distincts.
- Julien Thro : ingénieur électronique et électrotechnique, seul ingénieur de BEBL. Dessinateur du schéma (THRO.J au cartouche).

## Client
- Client du projet Vitis Optima : [?] (nom exact à écrire sur la page de garde, à demander à Julien).

## Machines
| Machine | Statut | Remarque |
|---|---|---|
| V1, V2, V3 | historiques (prototypes) | La V2 utilisait une MeanWell NDR-240-48 [C, prompt]. La V3 tourne en NEMA 24 StepperOnline 24IP65-30 [C, prompt]. Dépôt de l'ancien prototype : `Vitis-Optima` (github.com/JulienBEBL/Vitis-Optima). |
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
| `camera/`, `machine/`, `connection/`, `test.txt` | Tesnim | Ne pas modifier, ne pas committer |
| `memoire/` | projet entier (créé par Julien) | Tesnim peut s'en inspirer |
| `schema_elec/` | Julien | Schéma électrique et outils |
| `CLAUDE.md` (racine) | Julien | Renvoie vers `memoire/` |

## Planning
- 30/11/2026 : cadrage de la machine vision 1 (chat Claude), création de la mémoire et de `schema_elec/` (nuit).
- 10/01/2027 : échéance ferme de la machine 1 [D].

## Vision (Tesnim)
Renseigné seulement avec ce que Julien ou Tesnim fournissent.
- Constat du 30/11 (lecture du dépôt, sans interprétation) : `camera/` contient des essais Python numérotés (`00rotation_test` à `6test_coupe`) et leurs résultats (CSV, PNG) ; `machine/` et `connection/` sont vides.
