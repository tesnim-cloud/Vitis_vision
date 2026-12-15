# 03 · Architecture électrique (machine vision 1)

Source : cadrage du 30/11/2026. Repères : proposition [H], voir `02_MATERIEL.md`.

## Vue d'ensemble
```
Rallonge 230 V (W1) -> X10 -> [sectionnement QS1 ?] -> QF1 différentiel 30 mA
   |-> KM1 (pôles) -> QF2 -> G1 48 V -> U1, U2 (DM860H) -> M1, M2      (coupé par l'AU)
   |               -> QF3 -> G2 24 V -> électrovannes YV1, YV2         (coupé par l'AU)
   |               -> QF4 -> G3 5 V -> entrée 5 V du PCB -> RPi 5      (coupé par l'AU, v2)
   |               -> QF5 -> XD1 prise RPi (option)                    (coupé par l'AU, v2)
   |-> QF6 -> XD2 prise PC vision (option)                            (non coupé par l'AU [H], 05 B16)
   |-> QF7 -> circuit AU : phase -> S1 AU (NC) -> bobine KM1 -> neutre
```
Schéma v2 (15/12/2026) : l'AU coupe tout, RPi comprise [D 14/12] ; plus de voyants [D 09/12] ; plus de contact auxiliaire de KM1 vers la RPi ; 2 électrovannes à 1 bobine [D 09/12]. Les paragraphes ci-dessous datent du cadrage du 30/11 : là où ils disent l'inverse, la v2 fait foi.

## 230 V
- [D] Arrivée mono par rallonge coupée, borniers de distribution, goulottes.
- [D] Différentiel 30 mA en tête ; type [?].
- [D] Un disjoncteur par prise et par alimentation.
- [?] Sectionnement : fiche de la rallonge ou interrupteur-sectionneur (05).

## Arrêt d'urgence
- [D] Contacteur Schneider déjà acheté (référence à fournir). Commande : phase après le différentiel → AU (NC) → bobine → neutre.
- [D] Pôles du contacteur : coupent seulement la puissance (alimentations 48 V et 24 V). Ni PC, ni RPi, ni prises.
- [D] Pas de relais de sécurité, pas de réarmement, pas d'auto-maintien : le contacteur se referme au déverrouillage de l'AU. Risque consigné dans `05_POINTS_OUVERTS.md`.
- [D] Option si la place le permet : contact auxiliaire du contacteur vers une entrée de la RPi (état de la puissance).
- [?] Coupure en amont (230 V des alimentations, probable) ou en aval (continu).

## 48 V
- [D] Une alimentation 48 V pour 2 × JK-DM860H. Modèle [?].
- [D] DM860H : ENA actif (1) = moteur libre, 0 = moteur excité ; PUL pris en compte sur le front descendant.
- [?] Niveau des entrées PUL / DIR / ENA depuis le PCB (5 V ou 24 V) : à préciser avec l'électronique du PCB.

## 24 V
- [D] Une alimentation 24 V pour les électrovannes bistables (3 ou 4).
- Une électrovanne bistable garde sa position à la coupure du 24 V (05).

## 5 V et RPi
- [D] Option principale : ligne 5 V vers l'entrée 5 V du PCB, qui alimente la RPi 5.
- [D] Option : prise XD1 + bloc USB-C officiel. Choix au montage ; le schéma doit permettre les deux.
- [D] E/S : PCB indus avec MCP23017, sorties relais 5 V ; caméra 1 déclenchée par un relais. À revoir avec Julien.
- Électronique du pupitre et de la RPi : à préciser par Julien, ne pas l'inventer.

### Constaté sur les prototypes (code V1 / V3, tâche N2 du 30/11)
Source : `10_CODE_RPI_PROTOTYPES.md` (dépôt `Vitis-Optima`, lecture seule). Pour mémoire, non décidé pour la machine vision.
- RPi 5, Python 3, I2C bus 1 à 400 kHz, 3 MCP23017 (0x24, 0x25, 0x26) ; boucle à 1 kHz [`indus_V3/config.py` l. 79-107, 471].
- Commande des drivers : PUL en GPIO direct (front descendant, impulsion 50 µs), DIR / ENA par MCP ; moteurs excités en permanence après l'initialisation [`config.py` l. 245-285].
- Mise sous tension : les 8 drivers sont excités tant que le programme n'a pas écrit ENA = 1 (pull-down sur les sorties du MCP) [`config.py` l. 255-257].
- EV : relais à 0 = état sûr (monostables V2 / V3). Bistable (V1) : 2 relais, jamais ensemble, RESET exigé au démarrage car la position est inconnue [`indus/config.py` l. 35-43, 87-92].
- AU des prototypes : câblé en dur, coupe tout **RPi comprise**, non vu par le logiciel [`config.py` l. 32-33]. Machine vision : l'AU ne coupe que la puissance [D] ; la RPi reste alimentée.
- Programme lancé par un service systemd (`vitis-optima.service`, relance sur erreur, remise en sécurité sur SIGTERM).

### Code de contrôle de la machine vision (contexte, tâche N3 du 30/11)
Détail : `11_CONTEXTE_CODE.md` § 2. Rien n'est décidé.
- Changements par rapport à la V3 : translation motorisée (M1, prise d'origine, fins de course [?]) ; EV bistables (2 sorties par EV, position inconnue au démarrage) ; la RPi survit à l'AU et doit le savoir ; sortie caméra ; voyants du pupitre.
- Comptage indicatif : 4 EV bistables + caméra = 9 relais ; le PCB des prototypes en a 8 (05 B12).

## Liaison PC vision
- [D] Mini PC vision hors armoire ; option prise XD2 dans l'armoire.
- Liaison PC ↔ RPi : [?] (pas de switch Ethernet [D]).
- Constaté (code de Tesnim, `camera/00rotation_test/rotation.py` l. 272-281) : esquisse « PLUS TARD » d'un client TCP vers la RPi (`192.168.1.50:5000`, message `ROT <degrés>`, réponse `OK`, « protocole à définir »). Valeurs d'essai, non décidées.
- Options simples, non tranchées (`11_CONTEXTE_CODE.md` § 3) : A câble Ethernet direct + TCP ; B USB-série vers l'UART de la RPi ; C Wi-Fi ; D fils logiques via un module d'E/S USB. RPi et PC étant hors armoire, la liaison ne passe pas par l'armoire (A à C).

## Vision (Tesnim)
Renseigné seulement avec ce que Julien ou Tesnim fournissent.
Constaté dans le code de Tesnim (`camera/`, lecture seule, commit `73ae75c` du 26/11 ; détail `11_CONTEXTE_CODE.md` § 4) :
- Python 3, OpenCV, `pypylon` ; PC sous Ubuntu probable.
- Caméras Basler USB 3, jusqu'à 2 testées ensemble ; modèle réel à confirmer (exemple en commentaire : a2A1920-160ucBAS).
- Déclenchement libre ou **logiciel** seulement ; pas de déclenchement matériel dans le code (cadrage : relais du PCB, 05 C6).
- Rétro-éclairage mentionné ; ni alimentation ni commande prévues au cadrage (05 C8).
- La mesure attend une branche immobile, un angle de mandrin connu, une caméra et un éclairage fixes.
