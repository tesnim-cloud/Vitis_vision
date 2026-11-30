# 11 · Contexte pour le code à venir (RPi, liaison RPi ↔ PC, vision)

Créé le 30/11/2026 (nuit n° 2, tâche N3, Claude Code, sans Julien).
But : donner à qui écrira le code (Julien pour la RPi, Tesnim pour la vision) le contexte utile. **Aucun choix d'architecture n'est tranché ici** : on décrit ce qui est constaté et des options simples.
Sources :
- Cadrage : `PROMPT_INITIAL_2026-11-30.md`, `CONSIGNES_JULIEN_2026-11-30_soir.md`, `DECISIONS.md`.
- Prototypes : `09_HISTORIQUE_PROTOTYPES.md`, `10_CODE_RPI_PROTOTYPES.md` (dépôt `Vitis-Optima`, commit `0abe89e`).
- Vision : dossier `camera/` de Tesnim, **lu sans modification**, dernier commit `73ae75c` du 26/11/2026. Fichiers lus : `README.md`, `1test_init_camera/cam.py`, `1test_init_camera/vitis_core.py` (en-tête, S0-S2), `00rotation_test/rotation.py`, en-têtes de `6test_coupe/COUPE1.py` et `precision_coupe.py`, `calibration.json`, en-tête d'un `mesures.csv`. `machine/` et `connection/` sont vides.

## 1. Qui écrit quoi
| Code | Où il tourne | Qui | État au 30/11 |
|---|---|---|---|
| Contrôle de la machine | RPi 5 + PCB (hors armoire [D]) | Julien | rien pour la machine vision ; prototypes V1-V3 dans `Vitis-Optima` |
| Vision | mini PC vision (hors armoire [D]) | Tesnim | essais numérotés dans `camera/` (mesure sur image fixe, pilotage manuel) |
| Liaison RPi ↔ PC | les deux | à définir ensemble | une esquisse TCP dans `rotation.py` (section 3) |

`machine/` et `connection/` (vides) laissent penser que Tesnim prévoit d'y mettre le code machine et la liaison. Lecture [H], à confirmer avec elle.

## 2. Code de contrôle sur la RPi
### Ce que les prototypes apportent (constaté, 10)
- Méthode : logique écrite et validée (`LOGIQUE.md`) avant le code ; `config.py` seul fichier de réglage ; banc logiciel sur PC (faux matériel) ; tests numérotés sur machine.
- Structure : machines à états, « une commande n'est jamais instantanée », un thread d'impulsions par moteur (PUL en GPIO direct), boucle à 1 kHz, I2C à 400 kHz, défauts numérotés, journal tournant, service systemd avec remise en sécurité sur SIGTERM.
- Bibliothèques : Python 3, `smbus2`, `lgpio`.

### Ce qui change pour la machine vision 1 (cadrage, [D] sauf mention)
| Sujet | Prototype V3 | Machine vision 1 | Conséquence pour le code |
|---|---|---|---|
| Axes | 2 rotations (mère, fille), translation à la main | M1 translation, M2 rotation du mandrin | prise d'origine de la translation ; fins de course de M1 : nombre et type non définis (05 B11) |
| EV | 1 bobine, relais à 0 = état sûr | bistables 24 V (3 ou 4) | 2 sorties par EV, jamais ensemble ; position inconnue au démarrage (cas de la V1 : RESET exigé) ; pas d'état sûr « relais à 0 » |
| AU | coupe tout, RPi comprise | coupe seulement 48 V et 24 V ; la RPi reste alimentée | la RPi doit savoir que la puissance est coupée (contact auxiliaire de KM1 en option [D]) ; acquittement logiciel avant tout mouvement (05 D1) |
| Caméra | aucune | caméra 1 déclenchée par un relais du PCB | une sortie relais réservée ; synchronisation avec le PC (section 4) |
| Voyants | aucun (buzzer) | voyants pilotés par la RPi sur le pupitre | sorties à prévoir ; le pupitre reste à préciser par Julien |
| Opérateur | boutons, rien ne s'enchaîne | séquence avec la vision | à écrire (`LOGIQUE.md` de la machine vision) |

### Sorties et entrées à compter (sans brochage, rien de décidé)
Pour dimensionner le PCB, d'après le cadrage :
- Sorties : 2 × (PUL, DIR, ENA) ; 2 relais par EV bistable (6 ou 8) ; 1 relais caméra ; voyants du pupitre (nombre [?]).
- Entrées : boutons du pupitre (nombre [?]) ; fins de course de M1 et butées de M2 (nombre [?]) ; contact auxiliaire de KM1 (option).
- Le PCB des prototypes a 8 relais (6 sur MCP 0x24 + 2 en GPIO 16 / 20) : 4 EV bistables + caméra en demandent 9 (question déjà posée, thème 5 q. 3).

## 3. Communication RPi ↔ PC vision
### Constaté
- [D] RPi et PC hors armoire, pas de switch Ethernet.
- Esquisse de Tesnim, `camera/00rotation_test/rotation.py` l. 272-281 : classe `MoteurPi` « PLUS TARD : envoie la rotation au Raspberry Pi (TCP) qui pilote le DM860H. Pas utilisé en test manuel ». Connexion TCP vers `192.168.1.50:5000`, message texte `ROT <degrés>\n`, réponse attendue `OK` ; commentaire « protocole à définir avec le code Pi ». Ces valeurs sont des valeurs d'essai, pas une décision.

### Options simples (non tranchées)
| Option | Matériel | Pour | Contre |
|---|---|---|---|
| A. Câble Ethernet direct RPi ↔ PC, IP fixes, TCP texte (une ligne par message) | 1 câble RJ45 ; aucun switch | déjà esquissé par Tesnim ; RPi 5 et PC ont un port Ethernet ; facile à déboguer | si le PC n'a qu'un port, il perd le réseau filaire (Wi-Fi pour Internet) ; port du PC à vérifier |
| B. Liaison série : adaptateur USB-série côté PC, UART de la RPi (GPIO 14 / 15) | 1 adaptateur USB-UART | pas de réseau à configurer | débit faible (suffisant pour des ordres) ; niveaux 3,3 V à respecter ; GPIO 14 / 15 libres sur les prototypes, à vérifier sur le PCB final |
| C. Wi-Fi (RPi en point d'accès, ou réseau existant) | aucun | aucun câble | fiabilité et latence moins sûres en atelier ; dépend du lieu |
| D. Fils logiques (sorties du PC vers entrées du PCB) | module d'E/S USB côté PC | très simple à comprendre | un PC n'a pas d'E/S : module en plus ; peu d'information transmise (pas d'angle) |

Impact sur le schéma électrique : RPi et PC sont hors armoire, la liaison ne passe pas par l'armoire dans les options A à C. Au plus une mention sur le synoptique (f03) ; rien sur les folios de puissance.

### Messages probables (à définir avec Tesnim)
Liste de travail, pas un protocole :
- PC → RPi : rotation à un angle (`ROT`, déjà esquissé) ; translation à une position ; demande d'état.
- RPi → PC : mouvement terminé / branche immobile ; prêt pour une image ; défaut ; puissance coupée (AU).
- À trancher : qui mène la séquence (RPi maître qui demande une mesure, ou PC maître qui commande les axes) ; que fait chacun si l'autre ne répond plus.

## 4. Vision (Tesnim) : ce que son code attend (constaté)
### Matériel et logiciel
- Python 3, OpenCV, numpy, `pypylon` (SDK Basler) ; `openpyxl` en option (Excel avec photos) [`COUPE1.py` l. 1-17].
- PC sous Ubuntu probable : contournement d'un plantage « Qt/GNOME sur Ubuntu » en tête des scripts [`vitis_core.py`, `COUPE1.py`].
- Caméras **Basler en USB 3** : « Vérifie le câble USB 3, le port (bleu / SS) » [`cam.py` l. 39] ; le test ouvre jusqu'à **2 caméras** ensemble [`cam.py` l. 41]. Modèle cité en exemple dans un commentaire : a2A1920-160ucBAS, image 1920 × 1200 [`cam.py` l. 60, 116]. Modèle réel à confirmer.
- Réglages : exposition manuelle 5 à 8 ms, gain 0 dB, 20 à 30 images/s [`cam.py` l. 9-10 ; `vitis_core.py` S0].
- **Déclenchement** : caméra en continu ou déclenchement **logiciel** (`TriggerSource = Software`) [`cam.py` l. 73-74, 143-150]. Aucun déclenchement matériel (entrée de la caméra) dans le code.
- Éclairage : « branche plus sombre que le fond (rétro-éclairage) » [`rotation.py` l. 19]. Aucune commande d'éclairage dans le code.
- Calibration px → mm (`calibration.json`) : étalon posé « exactement où sera la branche (même distance à la caméra, même éclairage) » [`calibration_mm.py` l. 6] ; 0,0316 mm/px le 17/11 [`camera/calibration.json`], 0,04044 mm/px dans les sessions de coupe du 20/11.

### Ce que la vision mesure
Sur une image de la branche : tige, nœud (limites, renflement), oblong et diamètres, point milieu, « périgée », coupe simulée inclinée (30° par défaut, `COUPE1.py` l. 34) ; résultats par session en CSV (près de 80 colonnes) et Excel [`vitis_core.py` en-tête ; `COUPE1.py` l. 20-55 ; `mesures.csv`].
`rotation.py` : balayage de 360° pour trouver l'angle où le bourgeon dépasse le plus, puis angle cible = meilleur angle + décalage caméra → vérin (« à mesurer sur la machine ») [`rotation.py` l. 17, 203, 346]. La rotation est faite **à la main** dans ce test.

### Entrées attendues par la vision (déduites du code, à confirmer avec Tesnim)
- Branche **immobile** pendant la prise : le code moyenne jusqu'à 30 images et repart de zéro si la branche bouge [`COUPE1.py` l. 31-33]. Un signal « mouvement terminé » de la RPi éviterait d'attendre.
- **Angle** connu du mandrin (M2) pour le balayage, ou exécution d'un ordre de rotation (`ROT`).
- Position caméra / branche **fixe** (calibration à la distance de la branche) et éclairage constant.
- Côté d'entrée de la branche et côté du mandrin dans l'image : réglages fixes [`COUPE1.py` l. 27 ; `vitis_core.py` S0].

### Ce qui touche le schéma électrique
- Caméra(s) USB 3 sur le PC : alimentées par le câble USB (à vérifier sur la fiche Basler), pas par l'armoire.
- Déclenchement par relais du PCB [D] : il faut l'entrée de déclenchement de la caméra (tension, opto-isolée ?) et le code en mode déclenchement matériel. À vérifier (05 C6).
- Rétro-éclairage : alimentation et commande non prévues au cadrage (05 C8).

## 5. Points reportés dans 05 (30/11, N3)
Incohérences et points relevés par N1, N2 et N3 : 05 A3 (complété), B10 (complété), B11-B13, C6-C12, D5. Questions : `QUESTIONS_POUR_JULIEN.md` thème 6.
