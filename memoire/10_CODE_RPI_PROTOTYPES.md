# 10 · Code Raspberry Pi des prototypes (dépôt `Vitis-Optima`)

Créé le 30/11/2026 (nuit n° 2, tâche N2, Claude Code, sans Julien).
Source : dépôt `Vitis-Optima`, **lecture seule**, commit `0abe89e`. Chemins relatifs à ce dépôt ; « l. » = ligne.
Fichiers lus : `indus_V3/config.py` (en entier), `indus_V3/main.py`, `indus_V3/vitis-optima.service`, `indus_V3/libs/materiel.py`, `moteur.py`, `machine.py`, `poste.py`, `journal.py` (en-têtes et passages cités), `indus_V3/README.md`, en-tête de `indus_V3/tests/test_10_modes.py`, `indus/config.py`, `indus/mcp23017.py`.
Contexte (client, historique) : `09_HISTORIQUE_PROTOTYPES.md`.

**Tout ce qui suit est constaté sur les prototypes (V1, V3), pas décidé pour la machine vision.** Ce qui peut servir au schéma est repris en fin de fichier.

## Plate-forme
| Élément | Valeur constatée | Source |
|---|---|---|
| Carte | Raspberry Pi 5, puce GPIO RP1 (`gpiochip4` ou `gpiochip0`, libellé « rp1 ») | `indus_V3/config.py` l. 125-130 |
| Langage, bibliothèques | Python 3, `smbus2` (I2C), `lgpio` (GPIO, PWM) | `indus_V3/libs/materiel.py` l. 27-28 |
| PCB | « indus V1 » de Clean and Protech, 8 emplacements de drivers ; drivers 1 et 2 utilisés | `indus_V3/config.py` l. 35-36 |
| Bus I2C | `/dev/i2c-1`, 400 kHz (réglé dans `/boot/firmware/config.txt` : `dtparam=i2c_arm_baudrate=400000`) | `indus_V3/config.py` l. 79, 85-90 |
| Lancement | service systemd `vitis-optima.service` | `indus_V3/vitis-optima.service` |

## Brochage V3 (PCB Clean and Protech)
### Trois MCP23017
| Adresse | Port A | Port B | Source |
|---|---|---|---|
| 0x24 « relais » | 6 relais sur A2..A7 (sorties) ; A0, A1 ne sortent nulle part | 6 boutons B0..B5 (entrées) | `config.py` l. 105, 151-152 |
| 0x25 « drivers » | DIR des drivers 1..8 sur A7..A0 (**inversé** : driver n → bit 8 − n) | ENA des drivers 1..8 sur B0..B7 (driver n → bit n − 1) | `config.py` l. 106, 241-243 |
| 0x26 « entrées » | entrées câblées A4..A7 (boutons) | entrées câblées B0..B4 (butées, 1 bouton libre) | `config.py` l. 107, 168-169, 187-188 |

Configuration écrite au démarrage : IOCON = 0x00 (BANK 0), pull-ups internes (~100 kΩ) sur toutes les entrées, un port = une seule direction [`config.py` l. 109-118 ; `libs/materiel.py` l. 113-117].
Les registres IODIR / GPPU sont relus toutes les 2 s : un MCP peut perdre sa configuration à cause des drivers de puissance voisins (défaut D7) [`config.py` l. 98-102].

### Sorties : électrovannes (0x24 port A)
| Bit | Relais du PCB | Fonction V3 | Source |
|---|---|---|---|
| GPA2 | relais 1 | EV mandrin fille | `config.py` l. 156 |
| GPA3 | relais 2 | EV mandrin mère | l. 157 |
| GPA4 | relais 3 | EV coupe mère | l. 158 |
| GPA5 | relais 4 | EV coupe fille | l. 159 |
| GPA6, GPA7 | relais 5, 6 | libres, maintenus à 0 | l. 160 |

EV à **1 bobine**. Bit 0 = bobine coupée = mandrin ouvert, lame haute (état sûr). Bit 1 = mandrin fermé, lame basse [`config.py` l. 147-149]. Toute sortie du programme et tout défaut d'un poste remettent ses relais à 0 [l. 29-30].
Deux relais en GPIO direct, présents sur le PCB, non utilisés : GPIO 16 et 20, mis en sortie à 0 [l. 138-141].

### Entrées : boutons (9 contacts NO)
| Bouton | Entrée | Source |
|---|---|---|
| BRIDAGE mère | 0x24 GPB5 | `config.py` l. 175 |
| ROTATION + mère | 0x24 GPB4 | l. 176 |
| ROTATION − mère | 0x24 GPB3 | l. 177 |
| COUPE mère | 0x26 GPA5 | l. 178 |
| BRIDAGE fille | 0x24 GPB1 | l. 179 |
| ROTATION + fille | 0x24 GPB0 | l. 180 |
| ROTATION − fille | 0x26 GPA7 | l. 181 |
| COUPE fille | 0x24 GPB2 | l. 182 |
| ACQUITTEMENT | 0x26 GPA6 | l. 183 |
| Libres | 0x26 GPA4, 0x26 GPB0 | l. 184 |

Câblage : bouton NO vers la masse + pull-up, appui = niveau bas ; anti-rebond 50 ms [`config.py` l. 190-198].

### Entrées : butées de rotation (0x26 port B)
| Butée | Bit | Source |
|---|---|---|
| Fille horaire | GPB1 | `config.py` l. 210 |
| Fille antihoraire | GPB4 | l. 211 |
| Mère horaire | GPB2 | l. 212 |
| Mère antihoraire | GPB3 | l. 213 |

Fins de course à galet, contact NO + pull-up : actionné = niveau bas ; fil coupé = « pas en butée » (repli : le budget de pas arrête le moteur) [`config.py` l. 215-219]. Les 4 sur le même port pour une lecture cohérente [l. 204-206].

### GPIO directs (BCM)
| GPIO | Fonction | Source |
|---|---|---|
| 17 | PUL driver 1 → moteur fille | `config.py` l. 134 |
| 27 | PUL driver 2 → moteur mère | l. 135 |
| 26 | buzzer passif 5 V (PWM 2 kHz, 50 %) | l. 136, 497-498 |
| 16, 20 | relais du PCB, non utilisés | l. 141 |

## Moteurs et drivers
| Point | Valeur | Source |
|---|---|---|
| Moteurs V3 | StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, 5,0 A / phase, IP65, sans réducteur | `config.py` l. 526, 298 |
| Drivers | JK-DM860H, **pas de sortie d'alarme** (LED rouge seulement) | l. 540-542 |
| DIP SW1..SW8 | `11011101` : 4,28 A RMS / 5,14 A crête ; SW4 = ON plein courant à l'arrêt ; 6400 pas / tr. Courant « à vérifier sur l'étiquette » | l. 527-538, 45 |
| ENA | 0 = moteur excité, 1 = arbre libre ; étage de sortie du PCB non inverseur | l. 250-254 |
| **Mise sous tension** | Avant que Python tourne, les broches du MCP sont en entrée et la pull-down force 0 : **les 8 drivers sont excités** ; le programme écrit ENA = 1 dès l'ouverture du bus | l. 255-257 ; `libs/materiel.py` l. 329-333 |
| Moteurs en marche | excités en permanence de la fin de l'initialisation à l'arrêt du programme (décision du 27/10) ; **en défaut aussi** (code) | `config.py` l. 259-261 ; `libs/machine.py` l. 209 |
| PUL | impulsion haute 50 µs (fiche : mini 2,5 µs), pas pris sur le **front descendant** | `config.py` l. 284-285 ; `libs/moteur.py` l. 257-262 |
| DIR → 1er pas | 5 ms (fiche : mini 5 µs) ; ENA → DIR : 10 ms (initialisation seulement) | `config.py` l. 281-282 |
| Impulsions | un thread Python par moteur, GPIO direct ; DIR et ENA par la boucle principale via I2C | `libs/moteur.py` l. 1-22 |
| Vitesses | croisière 20°/s, démarrage 1°/s, rampe en S de 2 s ; initialisation 40°/s (1re butée 20°/s), passe lente 3°/s ; approche des butées 3°/s sur 8° ; recentrage 10°/s | `config.py` l. 353-396 |
| Plages mesurées | fille 281,1°, mère 283,2° ; tolérance 15° ; marge de dépassement 10° (tuyau du mandrin) | l. 306-317 |

## Temporisations pneumatiques et boucle
| Point | Valeur | Source |
|---|---|---|
| Coupe | 0,2 s avant, EV 0,75 s, 0,5 s après (« à ajuster ») | `config.py` l. 443-445 |
| Mandrin | 0,5 s de manœuvre (« à ajuster ») | l. 450 |
| Garde après action | 0,3 s ; après rotation : 0 | l. 454, 458 |
| Boucle principale | 1 kHz ; butées lues à chaque tour, boutons 0x24 à 250 Hz ; ~20 % du bus | l. 464-473 |
| I2C | 2 nouvelles tentatives à 5 ms, puis défaut D6 (les deux postes) | l. 92-96 |

## Modes, défauts, journal
- **Mode de `main.py`** : manuel. Chaque bouton fait une action, rien ne s'enchaîne ; ACQUITTEMENT = initialisation (recherche des butées, centrage) ou retour au centre [`indus_V3/README.md` l. 69-72].
- `test_10_modes.py` ajoute MANU, SEMI-AUTO (cycle enchaîné, une étape par appui sur ACQUITTEMENT) et un 3e mode, en test seulement [`tests/test_10_modes.py` l. 1-20].
- Défauts par poste : D1 butée non vue (protection du tuyau), D2 deux butées actives, D4 moteur qui ne tourne pas, D5 butée inattendue, D6 bus I2C, D7 MCP déconfiguré, D8 / D9 initialisation [`libs/poste.py` l. 47-54]. D6 et D7 arrêtent les deux postes. En défaut : relais du poste à 0, moteur toujours excité, bip très long ; ACQUITTEMENT relance [`libs/machine.py` l. 199-216].
- Buzzer : 1 bip court (appui accepté), 2 bips (prêt), bip long (refus), bip très long (défaut) [`config.py` l. 486-502]. Aucun voyant.
- Journal : `logs/vitis_optima.log`, rotation à 1 Mo, 5 archives, niveau INFO ; compteurs JSON `etat/compteurs.json` écrits toutes les 30 s, jamais pendant un mouvement [`config.py` l. 510-520 ; `libs/journal.py` l. 1-12].
- **Arrêt d'urgence** : câblé en dur, coupe tout, RPi comprise ; non vu par le logiciel ; au réarmement, le programme repart de zéro [`config.py` l. 32-33].

## Service systemd
- Utilisateur `bebl`, groupes `i2c gpio`, dossier `/home/bebl/Desktop/Vitis-Optima/indus_V3`, `ExecStart=/usr/bin/python3 .../main.py` [`vitis-optima.service` l. 6-8, 46-50].
- `Restart=on-failure`, 5 s ; pas de relance sur code 2 (erreur de `config.py`) ni 3 (autre programme déjà actif) [l. 58-60 ; `main.py` l. 121-129].
- SIGTERM à l'arrêt : `main.py` remet relais à 0, ENA libres, PUL à 0 (chemin d'arrêt unique dans `finally`) [`vitis-optima.service` l. 62-64 ; `main.py` l. 11-18].
- Tant que le service tourne, `main.py` et les tests lancés à la main refusent de démarrer (`systemctl is-active`) [`libs/materiel.py` l. 190-197].

## V1 (`indus/`) : seul exemple de distributeur bistable
- 1 seul MCP23017 en 0x24, bus 1 ; aucun GPIO direct [`indus/config.py` l. 9, 20-21 ; `indus/vitis_optima.py` l. 15].
- Coupe : distributeur monostable sur GPA2. Mise en position : **5/2 bistable, 2 bobines** sur GPA3 (descente) et GPA4 (montée) [`indus/config.py` l. 30-43].
- Bobine **maintenue** tant que l'état est actif ; les deux bobines jamais ensemble, temps mort 50 ms ; écriture atomique de l'octet de sortie [`indus/config.py` l. 35-37, 72 ; `indus/mcp23017.py` l. 1-13].
- RESET exigé au démarrage : le bistable garde sa position hors tension, le programme ne sait pas où est le vérin [`indus/config.py` l. 87-92].

## Écarts et incohérences relevés (pour 05, tâche N3 ou N12)
1. `indus_V3/config.py` l. 261 dit les moteurs « libres en DÉFAUT » ; le code (`libs/machine.py` l. 209) et le README (l. 89) les laissent excités. Le commentaire de `config.py` est en retard sur le code.
2. Tension des relais, des bobines d'EV, des entrées PUL / DIR / ENA : **absentes du code**. Seul le buzzer est dit « 5 V » (`config.py` l. 136).
3. Aux premières millisecondes de la mise sous tension, les 8 drivers sont excités avant que le programme ne les libère (`config.py` l. 255-257). Sans conséquence sur le schéma, mais à connaître pour la machine vision.
4. Code « V4 » (`libs/io_board.py`, `CLAUDE.md` du PCB V4) cité comme source du brochage (`config.py` l. 152, 241) : absent du dépôt.

## Ce qui peut servir au schéma de la machine vision (à confirmer par Julien)
- Si le même PCB est réutilisé (question déjà posée, 09 point 6) : 6 relais sur 0x24 A2..A7 + 2 relais GPIO 16 / 20 = **8 relais**. Une EV bistable prend 2 relais ; 4 EV bistables = 8 relais, plus la caméra 1 : il en manquerait un. À vérifier avec le PCB réel.
- Drivers : PUL en GPIO direct (17, 27), DIR / ENA par MCP 0x25 ; une seule nappe PCB → driver par axe (PUL±, DIR±, ENA±). Câblage côté driver et niveau logique : à vérifier.
- Boutons et fins de course : contacts NO vers la masse du PCB, pull-up. Le pupitre +P1 de la machine vision peut suivre la même règle (proposition [H], non décidée).
- AU : sur les prototypes il coupait tout, RPi comprise ; sur la machine vision, l'AU ne coupe que la puissance (03, [D]). Changement voulu, à garder en tête pour le logiciel (la RPi survit à l'AU et doit le savoir : contact auxiliaire de KM1 en option, 03).
