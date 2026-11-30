# 09 · Historique des prototypes (dépôt `Vitis-Optima`)

Créé le 30/11/2026 (nuit n° 2, tâche N1, Claude Code, sans Julien).
Source : dépôt `Vitis-Optima` (clone local `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima`, github.com/JulienBEBL/Vitis-Optima), lu en **lecture seule** au commit `0abe89e`.
Fichiers lus : `README.md` (vide), `indus_V2/README.md`, `indus_V2/LOGIQUE.md`, `indus_V3/README.md`, `indus_V3/LOGIQUE.md`, `indus_V3/CHANGEMENTS_V3.md`, en-têtes de `indus/` et `old/`, `git log`.
Le détail du code RPi (brochage, timings, service) est dans `10_CODE_RPI_PROTOTYPES.md` (tâche N2).

## En bref
- Le dépôt ne contient que du **code Raspberry Pi 5** (Python), pas de vision. Tout était piloté à la main par l'opérateur, bouton par bouton [C, consignes du 30/11 soir ; constaté].
- Objet travaillé : du **bois de vigne** (« branche ») [C, `indus_V2/LOGIQUE.md` l. 15 : « maintient le bois de vigne »].
- Trois générations de programme : `indus/` (juillet 2026), `indus_V2/` (septembre-octobre 2026), `indus_V3/` (octobre-novembre 2026). V3 validée sur machine le 04/11/2026 [C, `indus_V3/README.md` l. 12].
- Ce qui reste des prototypes vers la machine vision : la RPi 5, les MCP23017 en I2C, les drivers JK-DM860H, les moteurs pas-à-pas, des électrovannes pneumatiques (mandrin, coupe), l'AU câblé en dur.

## Client et attendus
- **Nom du client : absent du dépôt.** Aucune occurrence de « client ». Reste à demander (05 A5, `QUESTIONS_POUR_JULIEN.md` thème 2 q. 3).
- Principe (ce que disent les fichiers) : on serre une branche de vigne dans une pince (V2) ou un mandrin (V3), on la fait pivoter par un moteur, on la coupe avec une lame pneumatique.
- Deux postes nommés **mère** et **fille**. Le poste fille est aussi appelé « **greffon** » [C, `indus_V3/CHANGEMENTS_V3.md` l. 73-79 : « Greffon : plage 281,1° », « test_greffon.py »]. En V2, l'opération après la coupe s'appelait « **ligaturage** » (POSITION_LIGATURAGE).
- Lecture [H] : machine d'aide au **greffage** de la vigne (greffon sur le poste fille, l'autre partie sur le poste mère, ligature après mise en position). Le mot « greffage » n'est écrit nulle part : à vérifier avec Julien. Le rôle exact du poste mère (porte-greffe ?) n'est pas écrit.
- Le prompt du 30/11 parle de « saisir le sarment » pour les EV éventuelles de la machine vision [C, `PROMPT_INITIAL_2026-11-30.md` l. 93].

## Historique
| Génération | Dates (git) | Dossier | Machine | Ce qui a été fait |
|---|---|---|---|---|
| Essais de relais | 29-31/07/2026 | `old/` | 1 MCP23017 (0x24) | Tests unitaires des relais : « presse » (GPA2), « coupe avant » / « coupe arrière » (GPA3 / GPA4, vérin double effet), séquence des 3 chambres, boutons [C, `old/test_3` à `test_7`]. |
| V1 « indus » | 31/07/2026 | `indus/` | PCB v1, 1 seul MCP23017 (0x24), RPi 5 ; aucun moteur | 3 boutons : POSITION, COUPE, RESET. Vérin de **coupe** sur distributeur **monostable** (impulsion 0,75 s, retour ressort) ; vérin de **mise en position** sur distributeur **5/2 bistable** à deux bobines, bobine maintenue, jamais les deux ensemble [C, `indus/config.py` l. 29-45, `indus/vitis_optima.py` l. 4-24]. AU câblé en dur, non vu par le programme. Service systemd (`indus/vitis-optima.service`). |
| V2 « indus V2 » | logique validée le 24/09/2026 ; code 01/10 au 14/10/2026 | `indus_V2/` | PCB « indus V1 » Clean and Protech (8 emplacements de drivers), 3 MCP (0x24, 0x25, 0x26), 2 axes NEMA 34 + JK-DM860H | Deux postes symétriques **mère** / **fille** : un bridage (EV 1 bobine), une coupe (EV 1 bobine), un axe qui bascule entre POSITION_COUPE et POSITION_LIGATURAGE (2 fins de course par axe). Ordre maître / esclave (fille maître). 3 boutons par poste + ACQUITTEMENT, buzzer, aucun voyant [C, `indus_V2/LOGIQUE.md` § 1, § 16 ; `indus_V2/config.py` l. 29, 391]. Alimentation 48 V : MeanWell NDR-240-48 [C, prompt du 30/11]. |
| V3 « indus V3 » | 27/10 au 25/11/2026 ; validée le 04/11/2026 | `indus_V3/` | même PCB, mêmes 3 MCP, mêmes 4 relais, mêmes drivers ; moteurs **NEMA 24 StepperOnline 24IP65-30** (3 N·m, 5,0 A, IP65, sans réducteur) | Deux postes **totalement indépendants**. Chaque poste : **mandrin pneumatique** (EV 1 bobine, fait office de bridage), coupe (EV 1 bobine), moteur qui fait **tourner le mandrin** entre deux butées (plage 281,1° fille, 283,2° mère), bloc moteur sur un **guide de translation poussé à la main** (aucun capteur). 4 boutons par poste (BRIDAGE, ROTATION +, ROTATION −, COUPE) + ACQUITTEMENT, buzzer, aucun voyant. Service systemd (utilisateur `bebl`) [C, `indus_V3/LOGIQUE.md` § 1, `CHANGEMENTS_V3.md` § 1-3]. |

Mention d'un code plus ancien « V4 » (`libs/io_board.py`, « PCB V4 ») dans `indus_V2/config.py` l. 111-113, 207-218 : absent du dépôt, origine non écrite.

## Cycle opérateur (V3, le plus récent)
Par poste, rien ne s'enchaîne seul [C, `indus_V3/LOGIQUE.md` § 1] :
1. BRIDAGE : le mandrin se ferme sur la branche.
2. L'opérateur avance le bloc à la main.
3. ROTATION + ou − tenu : le mandrin tourne, s'arrête au relâchement ou sur une butée.
4. COUPE : séquence de coupe (refusée mandrin ouvert).
5. L'opérateur recule le bloc à la main.
6. BRIDAGE : le mandrin s'ouvre, la branche est récupérée.

ACQUITTEMENT : initialisation (recherche des deux butées, centrage) au démarrage ou après défaut ; retour au centre en marche.

## Ce qui a marché
- Méthode : logique écrite et validée (`LOGIQUE.md`) avant le code, `config.py` seul fichier à modifier, banc logiciel sur PC (faux matériel : 62 vérifications en V2, 45 en V3), puis tests numérotés sur machine [C, `indus_V2/LOGIQUE.md` § 15, `CHANGEMENTS_V3.md` § 6].
- Règle « une commande d'actionneur n'est jamais instantanée » (état changé en fin d'action, poste occupé pendant ce temps) : reprise de V2 en V3 [C, `indus_V3/LOGIQUE.md` § 2].
- Un thread d'impulsions par moteur (broche PUL en GPIO direct), boucle principale à 250 Hz puis 1 kHz avec I2C à 400 kHz ; rampes en S [C, `CHANGEMENTS_V3.md` l. 72-73].
- V3 sur machine : aucune perte de pas de 10 à 74,5°/s (écart de recalage ±0,06 à ±0,17°) ; croisière choisie 20°/s, rampes 2 s, passe rapide d'initialisation 40°/s [C, `CHANGEMENTS_V3.md` l. 72, 81-83].
- Défauts par poste : un défaut sur un poste n'arrête pas l'autre (sauf bus I2C : D6, D7).

## Ce qui n'a pas marché ou a posé problème
- V1 : `time.sleep()` au milieu d'une action, variable d'état qui « ment » si on réappuie vite → abandon pour des machines à états (V2) [C, `indus_V2/LOGIQUE.md` § 2.2].
- V2 : vibrations aux essais (→ rampes en S) ; course de la mère trop courte pour atteindre la vitesse max ; axes montés en miroir (sens par axe) [C, `indus_V2/LOGIQUE.md` § 15, relevés du 08/10].
- V2 → V3 : ordre maître / esclave abandonné, postes rendus indépendants ; machine V2 démontée [C, `CHANGEMENTS_V3.md` l. 3-5].
- V3 : **pas de joint tournant** pneumatique sur le mandrin : le tuyau suit la rotation, sortir de la plage l'arracherait. Protection logicielle par comptage de pas (D1) [C, `indus_V3/LOGIQUE.md` § 1, § 6.1].
- V3 : butées de la mère inversées au remontage ; mandrin qui traverse le capteur de butée (pas de butée mécanique, retour impossible) → interlock I6 et dégagement lent [C, `CHANGEMENTS_V3.md` l. 86-88].
- V3 : hystérésis du galet des fins de course > 3° (tolérance portée à 10°) [C, `CHANGEMENTS_V3.md` l. 74].
- V3 : moteurs **toujours sous tension** (décision de Julien du 30/10) et plein courant à l'arrêt (SW4 = ON) : échauffement à surveiller [C, `CHANGEMENTS_V3.md` l. 77, 84].
- Parasites des drivers de puissance sur les MCP23017 envisagés (défaut D7 « MCP qui perd sa configuration », test d'endurance I2C `test_1b`) [C, `indus_V3/README.md` § 6].

## Ce qui sert pour la machine vision (constaté, à confirmer par Julien)
| Sujet | Prototypes | Machine vision 1 (cadrage du 30/11) |
|---|---|---|
| Commande | RPi 5 + 3 MCP23017 sur PCB Clean and Protech | RPi 5 et son PCB par Julien [C, 01] ; PCB à confirmer |
| Moteurs | V2 NEMA 34, V3 NEMA 24 24IP65-30, drivers JK-DM860H 6400 pas/tr, 4,28 A RMS | 2 pas-à-pas + 2 DM860H ; NEMA 24 ou 34 [?] (05 C1) |
| Rôle des moteurs | V3 : 2 postes, chacun 1 moteur de rotation ; translation **à la main** | M1 translation, M2 rotation du mandrin (02) : la translation devient motorisée |
| Électrovannes | V2 / V3 : EV **1 bobine** (monostables), relais à 0 = mandrin ouvert / lame haute (état sûr). V1 : un 5/2 bistable | EV **bistables** 24 V [D, prompt] |
| AU | câblé en dur, coupe tout y compris la RPi, non vu par le logiciel | AU simplifié sans réarmement [D, prompt] |
| Signalisation | aucun voyant, un buzzer (GPIO 26) | voyants H1 / H2 prévus (03) |
| Alimentation 48 V | V2 : NDR-240-48 | modèle [?] |

## À reporter dans `05_POINTS_OUVERTS.md` (tâche N3 ou N12)
Je ne touche pas à 05 (fichier de N3, N5). Points relevés :
1. Nom du client toujours inconnu (déjà A5).
2. Principe « greffage » non écrit dans le dépôt : à confirmer.
3. EV : monostables (1 bobine) sur V2 / V3, état sûr = relais à 0 ; bistables sur la machine vision : à la coupure (AU), l'organe reste en place (déjà D2). Le choix bistable est-il voulu malgré ce changement ?
4. V3 : translation à la main ; machine vision : M1 translation motorisée. Fins de course de translation : nombre, type (galet NO actif bas comme V3 ?) à définir.
5. Mandrin sans joint tournant (V3) : même contrainte sur la machine vision ? (protection du tuyau).
6. Le PCB Clean and Protech « indus V1 » est-il réutilisé (8 emplacements de drivers, 6 relais sur 0x24 A2..A7, 2 relais en GPIO 16 / 20) ?
