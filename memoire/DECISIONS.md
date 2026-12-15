# Décisions datées

Statuts : [D] décision de Julien, [C] confirmé, [H] hypothèse de l'assistant, [?] ouvert. La plus récente en haut.

## 15/12/2026 (vers 17:30) : passation à Tesnim
- [D] Julien : il arrête de travailler sur le projet ; Tesnim le mène seule (« tesnim est capable de le faire tout seul »).
- [D] Julien : une seule version du programme RPi. [H] retenu : `rpi/` (plus à jour que la copie de Tesnim `machine/vitis_machine/rpi/`, à supprimer par elle). `CLAUDE.md` racine et `rpi/GUIDE_TESNIM.md` réécrits pour la passation (Tesnim peut modifier `rpi/` ; `schema_elec/` inclus [H]).
- [C] `POSITION_INTERMEDIAIRE_MM = 135.8` (essai 3 de Tesnim, 15/12, 2 mm/s). Course gardée à 269,0 (mesure de Julien à 0,01 mm près, plus précise que 268,6) ; recherche gardée à 296.

## 15/12/2026 (17:00) : mouvements et mandrin
- [D] Julien : translation et rotation permises mandrin serré ou desserré (une seule à la fois, déjà garanti). Aucun changement de code.

## 15/12/2026 (16:50) : zone de coupe
- [D] Julien : ordre 7 COUPE accepté seulement entre le capteur intermédiaire et le galet de COUPE, ou sur ce galet. Sinon E15 HORS_ZONE_COUPE (nouveau code du protocole). Intermédiaire inconnu : refus [H] (sauf sur le galet de coupe).
- [D] Translation et rotation jamais ensemble (déjà : un seul ordre à la fois).

## 15/12/2026 (16:40) : galet COUPE, surcourse, essai 5
- [D] Julien : le galet de fin s'appelle **COUPE**. Code : `CAPTEUR_COUPE = "fdc_coupe"` ; le protocole v1 et le fichier de Tesnim gardent `"fdc_fin"` (traduit dans `materiel_tesnim.lire_capteurs`) : à renommer avec Tesnim.
- [C] Surcourse des galets d'origine et de coupe : environ 10 mm (Julien, à la main) → `SURCOURSE_GALET_MM = 10.0` ; arrêt à la vitesse max ≤ moitié [H].
- [D] Essai 2 au comparateur fixe abandonné (Julien) ; `PAS_VIS_MM = 8.0` gardé.
- Essai 5 (validation de la translation) ajouté.

## 15/12/2026 (16:20) : une seule copie du serveur, lancement par service.sh
- [D] Julien : une seule copie du serveur dans tout le dépôt, celle de Tesnim. La RPi lit `machine/vitis_machine/protocole/rpi_serveur_julien.py` dans son dossier ; `rpi/tesnim/rpi_serveur_julien.py` est supprimé. Le dépôt doit donc être cloné en entier sur la RPi.
- [D] Julien : on garde le protocole le plus à jour et le plus proche du projet. Les 3 `PROTOCOLE.md` sont identiques ; la référence reste `rpi/PROTOCOLE.md` (l'original, Julien). Les copies de Tesnim (`machine/vitis_machine/protocole/`, `machine/vitis_machine/rpi/`) sont à elle.
- [D] Julien : ici on ne gère que la RPi ; le PC est l'affaire de Tesnim.
- [H] Lancement : `rpi/service.sh` (installer, maj, etat, arreter, demarrer). `maj` vérifie le contrat avant de redémarrer, sinon l'ancienne version continue. Service : relances sans limite (`StartLimitIntervalSec=0`), relance aussi sur le code 3 (essai qui tient le PCB) ; pas sur le code 2. Une version de Tesnim non essayée démarre si le contrat est respecté, avec un avertissement au journal (`VERSIONS_ESSAYEES`). Empreinte sans fins de ligne.
- [?] Tesnim prévoit de faire tourner la RPi sur sa copie `machine/vitis_machine/rpi/` (son README du 15/12 au soir). À trancher par Julien.

## 15/12/2026 (16:00) : origine en 2 passes chez nous
- [D] Julien (15/12) : l'écart n° 8 (origine en une passe chez Tesnim) est traité côté RPi, sans attendre sa version. Question 1 de `rpi/memoire/QUESTIONS.md` réglée.
- [H] `ServiceVitis._origine` : recherche, dégagement + recul, passe lente, mêmes réglages que `axes.py`. Recul par pas de `RECUL_ORIGINE_MM` : son matériel ne s'arrête pas au relâchement d'un galet. Sortie du capteur à 1,0 mm (sa valeur). Durée max de l'ordre 1 : pire cas des 2 passes × 1,2 + 10 s (sa marge). À vérifier au banc : répétabilité ≤ 0,05 mm.

## 15/12/2026 (17:00) : galets jamais dépassés, origine plus rapide
- [D] Julien : origine et fin ne sont **jamais dépassés** ; seul l'intermédiaire se traverse (position selon le sens, galets à roulette). Code : moteur arrêté sur un de ces galets, il doit encore être actionné, sinon E22.
- [C] Saccades corrigées : aucune jusqu'à 50 mm/s (Julien). Plafond gardé à 10 mm/s [H] (arrêt jusqu'à v x 0,1 s après un galet).
- [D] Dégagement et recul de l'origine à `VITESSE_ORIGINE_DEGAGEMENT_MM_S = 2.0` (avant 0,2 mm/s).
- [C] « GPIO busy » de l'essai 4 : un programme de Tesnim tenait les sorties. Course : 269,0 mm (essai 3).

## 15/12/2026 (16:30) : saccades à 10 mm/s, course mesurée
- [C] Saccades de l'essai 3 à 10 mm/s : trou entre deux paquets tx_pulse (impulsions.py attendait la fin d'un paquet). Corrigé : un paquet d'avance en file lgpio, comme les essais 1 et 2. Arrêt au plus 0,1 s plus tard. À vérifier à l'oreille.
- [D] `COURSE_NOMINALE_MM = 268.8` (essai 3, 10 mm/s ; « 278 » était une faute de frappe, confirmé par Julien), `COURSE_MAX_RECHERCHE_MM = 296`, recherche de l'origine à 5 mm/s, essai 4 proposé à 5 mm/s.
- Anciens projets (Vitis-Optima, Clean-and-Protech) : pas de solution existante, pas émis en Python à basse vitesse.

## 15/12/2026 (15:30) : recherche de l'origine plus rapide
- [H] Position inconnue (toujours au banc) : recherche du galet d'origine à `VITESSE_ORIGINE_RECHERCHE_MM_S = 2.0` mm/s au lieu de la vitesse lente (0,2 mm/s, jusqu'à 33 min). Le zéro reste fixé par la passe lente.

## 15/12/2026 (15:00) : rapports des essais hors git
- [D] Les rapports des essais (`rpi/essais/resultats/`) restent sur la RPi : `.gitignore` dans ce dossier (Julien).

## 15/12/2026 (14:30) : tx_pulse partout
- [D] Julien : tous les essais en tx_pulse. `METHODE_IMPULSIONS_AXES = "train"` (essais 3 et 4). Le compte de pas reste exact ; un arrêt sur galet arrive jusqu'à 0,05 s plus tard.
- [H] `FREQUENCE_PAS_MAX_SPS = 8000` (10 mm/s ; source : essai 2, aucun pas perdu à 21 333 pas/s). Vitesses : 5 mm/s (rapide, défaut), 0,2 mm/s (lente), 0,2 mm/s (départ de rampe). À confirmer par l'essai 1. Le plafond vaut aussi pour la rotation (saccade à 2 133 pas/s le 15/12 avec 0,5 s de rampe) : à vérifier.

## 15/12/2026 (14:15) : vitesses des essais 3 et 4
- [H] Vitesses de translation remontées (8 mm/tr) : passe rapide et défaut 1,2 mm/s (960 pas/s), passe lente 0,2 mm/s, départ de rampe 0,1 mm/s. Limite : la méthode « fil » des essais 3 et 4 saccade dès ~1100 pas/s.
- [?] Plus vite (Julien trouve les essais 3 et 4 trop lents) : passe rapide en « train » et plafond relevé par l'essai 1 ; à décider.

## 15/12/2026 (14:00) : 8 mm par tour confirmé
- [C] Essai 2 : 5 tours = 39,27 mm (7,85 mm/tr) ; -10 mm commandés = 9,91 mm (-0,9 %). Pied à coulisse tenu à la main. `PAS_VIS_MM = 8.0` gardé, à affiner au comparateur fixe.
- [C] Les arrêts sur le galet d'origine du matin s'expliquent : le code supposait 1,5 mm par tour au lieu de 8.

## 15/12/2026 (13:45) : avance de 8 mm par tour
- [C] Essai 2 en mode tours : 6400 pas = 1 tour, 51 200 pas = 8 tours. Les impulsions et le driver sont bons.
- [C] -10 mm commandés (32 000 pas = 5 tours) : le chariot va bien plus loin que 10 mm (Julien). Mesures précédentes : 7,4 à 7,8 mm par tour.
- [H] Avance = 8 mm par tour : pas du filet de 2 mm x 4 filets (vis du type Tr8x8). `PAS_VIS_MM = 8.0`, à confirmer par l'essai 2 (mode tours, puis mm mesurés).
- [C] La vitesse ne change pas la course : le nombre de pas ne dépend que de la distance (vérifié dans le code).

## 15/12/2026 (13:20) : réponses de Julien, on repart de zéro
- [D] Vis de 2 mm de pas : fiche Amazon de la vis (source donnée par Julien).
- [D] Aucun interrupteur des drivers touché pendant la revérification.
- [D] Mesure d'étalonnage de 1,49 mm écartée : on recommence depuis le début avec l'essai 2 (distance, sens, vitesse). Étalonnage retiré de l'essai 1.
- [D] Essai 2 : le mode mm reste, le mode tours s'ajoute.

## 15/12/2026 (13:00) : vis de 2 mm
- [D] Pas de la vis de translation = **2 mm** (info reçue par Julien), au lieu de 1,5 mm (D 09/12). `PAS_VIS_MM = 2.0`.
- [C] Essai 2 (vis encore à 1,5 mm dans le code) : -5 mm commandés = 26,12 mm mesurés ; -2 mm = 9,89 mm. Même avec 2 mm, le chariot va environ 4 fois trop loin (point B20).
- [D] Essai 2 : mode tours ajouté (3t = 3 tours moteur exacts, tours comptés sur un repère du coupleur) pour séparer l'électrique de la mécanique.

## 15/12/2026 (12:30) : drivers revérifiés
- [D] Les 2 DM860T sont correctement réglés (Julien a revérifié).

## 15/12/2026 (12:15) : étalonnage, essai 2 simplifié
- [C] Étalonnage (essai 1) : 1 tour moteur = 1,49 mm au pied à coulisse (Julien). L'avance de 1,5 mm par tour est confirmée à 1 % près ; à affiner sur plus grande distance. L'hypothèse « le chariot va bien plus loin » (11:30) est écartée.
- [?] Les 2 arrêts sur le galet d'origine de ce matin restent inexpliqués (point B20).
- [D] Essai 2 refait (Julien) : distance (+/-), vitesse, mouvement, distance réelle tapée. Galets non lus pendant cet essai.

## 15/12/2026 (11:45) : sélecteur S2
- [D] Sélecteur S2 des DM860T sur **5 V** (Julien).

## 15/12/2026 (11:30) : drivers DM860T, essais 0 et 1
- [D] Modèle exact des 2 drivers : **DM860T V3.0 de StepperOnline** (pas DM860H). Notice dans `rpi/docs/`, synthèse `12_DRIVER_DM860T.md`.
- [D] Les 2 drivers réglés pareil : 4,86 A efficace, 6400 pas/tr, SW9 off (PUL/DIR), SW10 on (lissage 12 ms).
- [C] Translation (driver 2) : DIR 0 rapproche de l'origine, donc `DIR_SENS_POSITIF[translation] = 1` (reporté dans config.py).
- [C] Rotation (driver 1) : DIR 0 = antihoraire vu de l'arrière du moteur ; 10 et 15 tr/min propres, 20 tr/min saccade à l'accélération (rampe 0,5 s).
- [C] Le chariot parcourt bien plus que la distance commandée : l'avance par tour n'est pas 1,5 mm (à étalonner). Julien : étalonnage 1 tour moteur ajouté à l'essai 1.
- [D] Délai ENA avant DIR : 200 ms (notice § 10), au lieu de 10 ms (V3). Rampe de rotation des essais : 2 s (config, comme la V3).

## 15/12/2026 (01:00) : schéma v2, choix de dessin (nuit, N5)
- [H] 5 V (QF4) et prise RPi (QF5) sous les pôles de KM1, sur le f10, à côté de QF2 et QF3 ; XD1 dessinée sur le f22. Raison : un seul endroit pour tout ce que l'AU coupe.
- [H] Prise du PC vision (QF6 / XD2) laissée avant KM1 : la décision cite la RPi, pas le PC (05 B16).
- [H] QF7 gardé (il alimente l'AU et la bobine de KM1), renommé « Disjoncteur commande (arrêt d'urgence) ». Il reste avant KM1 : sans cela KM1 ne pourrait jamais coller.
- [H] Contact auxiliaire de KM1 vers la RPi retiré avec X12.21-22 et W9 : la RPi est coupée avec la puissance, elle ne peut plus lire cet état.
- [H] YV1 = coupe, YV2 = mandrin (ordre des relais GPA2, GPA3). Bobines toujours non dessinées (PCB inconnu, f60).
- [H] Le moteur suit son driver : M1 = rotation du mandrin (U1), M2 = translation (U2). C'est l'inverse de la v1 (05 B17).
- [H] Sur ce PC, le dossier CUSTOM de WinRelais manque : v2 générée avec une librairie d'essai (standard du PC + CUSTOM du dépôt). Le contrôle « symboles CUSTOM » reste à 3 (05 C21) ; tous les autres à 0.

## 14/12/2026 (18:00) : nuit du 14 au 15/12, choix par défaut validés
- [D] Julien : 6 tâches de nuit (commit du jour, relecture du fichier de Tesnim, architecture autour de son fichier, tx_pulse en production, schéma v2, mémoire). Commits locaux seulement, **pas de push** sans son accord.
- [D] Julien (défaut accepté) : copie du fichier de Tesnim dans `rpi/tesnim/`, jamais modifiée.
- [D] Julien (défaut accepté) : `executeur.py`, `serveur.py`, `actionneurs.py`, `client_pc/` gardés, non utilisés (rangés dans `rpi/old/` par la session du jour).
- [D] Julien (défaut accepté) : schéma v2 dessiné avec « l'AU coupe tout, RPi comprise » (05 C20), comme les prototypes.

## 14/12/2026 (17:45) : base du programme de la RPi
- [D] Julien : `machine/vision_machine_ihm/rpi_serveur_julien.py` (Tesnim, 14/12, d'après le protocole et les demandes de Julien) est pris **tel quel** comme base du programme de la RPi. Tesnim en fera d'autres versions ; on part de la version du jour sans la modifier.
- [D] Julien : ses valeurs par défaut (vitesses, durées, pas/mm, course, jeu) sont **à vérifier**.
- [D] Julien : architecture propre, pour ne plus y toucher ensuite. Validée (17:55) : copie exacte dans `rpi/tesnim/` ; réglages imposés depuis `config.py` au lancement ; code remplacé dans `rpi/old/` (rpi/README.md, « Comment le programme est bâti »).

## 14/12/2026 (17:30) : essais
- [D] Julien : essais renseignés par fonction (driver 2 = translation, driver 1 = rotation, jamais redemandé) ; essais devenus inutiles supprimés (essai 2).
- [C] Saccades au-dessus de ~4000 pas/s : émission par fil Python (thread_v3). Essai 1 passe par défaut en tx_pulse (lgpio, cadencé en C).

## 14/12/2026 (17:00) : E/S de la machine vision 1
- [C] DM860H : 4,86 A efficace (RMS).
- [C] E/S utilisées : 2 drivers (1 rotation, 2 translation), 2 EV (coupe GPA2, mandrin GPA3), 3 galets NF (0x26 GPB3 origine, GPB2 fin, GPB4 intermédiaire). Le reste du PCB est inutilisé.

## 14/12/2026 (16:50) : essai 1 sur la translation
- [D] Julien : essai 1 (fréquence) et essai 3 sur la translation, la rotation ayant un défaut mécanique. Translation de l'essai 1 en aller-retour borné par la place libre mesurée, galets surveillés.

## 14/12/2026 (16:30) : drivers
- [C] Driver 1 (PUL GPIO 17) = rotation, driver 2 (PUL GPIO 27) = translation. Remplace D 10/12.

## 14/12/2026 (15:35) : galets dans config.py
- [C] Origine GPB3, intermédiaire GPB4, fin GPB2 (0x26), contacts NF. Reporté dans `CAPTEURS_TRANSLATION`.
- [H] `KM1_ENTREE` déplacé sur 0x26 GPB1 (contact non câblé).

## 14/12/2026 (15:12) : galets
- [C] Galet d'origine : 0x26 GPB3, NF. Capteur intermédiaire : 0x26 GPB4, NF. Galet de fin : à relever.
- [?] Contact de KM1 : l'entrée prévue (0x26 GPB3) est prise par le galet d'origine.

## 14/12/2026 : relais des électrovannes
- [C] Essai 2 : coupe sur 0x24 GPA2, mandrin sur 0x24 GPA3 ; relais activé = mandrin serré, lame basse. Remplace mandrin GPA2 / coupe GPA5 (D 10/12).
- [D] Détection des galets étendue à toutes les entrées du PCB (demande de Julien).

## 14/12/2026 : dépôt sur la RPi
- [C] Utilisateur `bebl`, dépôt cloné en entier dans `/home/bebl/Desktop/Vitis_vision` (copie d'écran de Julien). Remplace l'hypothèse `/home/bebl/Vitis_vision`.

## 14/12/2026 : liaison, lancement des essais, AU
- [C] RPi sur Internet par Wi-Fi ; Ethernet direct RPi ↔ mini PC (P § 2).
- [D] Tous les essais lancés depuis Geany, affichage CLI lisible ; retours par copies d'écran (Raspberry Pi Connect). [H] Menu unique `rpi/lancer.py`.
- [C] Au 14/12, l'AU coupe tout, RPi comprise ; contact aux. KM1 non câblé. Provisoire ou définitif : [?] (05 C20).

## 14/12/2026 : réglage des drivers et moteurs
- [D] Moteurs M1 et M2 : StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, 5,0 A par phase (plaque relevée par Julien).
- [D] Les deux DM860H réglés pareil : 4,86 A sur le tableau SW1-SW3 (efficace, précisé le 14/12 à 17:00), 6400 pas/tr. Remplace « translation 1600 pas/tr » (10/12).
- [H] Vitesses de translation abaissées sous le plafond provisoire (0,3 mm/s ; origine lente 0,05 mm/s), à remonter après l'essai 1.
- [D] Essai des distances entre capteurs demandé : `rpi/essais/essai_04_distances_capteurs.py`.

## 10/12/2026 (soir) : installation, moteurs, essais
- [D] RPi sans écran branché : accès par Raspberry Pi Connect **en mode bureau** (bureau graphique à distance), code par VS Code ; tests et essais en ligne de commande. Ordre du plan d'action validé. Internet par Wi-Fi. Adresse Ethernet à régler : 192.168.10.2 (PC 192.168.10.1, code de Tesnim). [H] Sans passerelle sur l'Ethernet.
- [D] Vérifier que le service de la V3 n'est pas installé (essai 0).
- [D] 2 moteurs identiques, NEMA 24 ; courant à relever sur la plaque. Remplace l'hypothèse « comme la V3 (24IP65-30) » pour le courant.
- [D] DM860H : réglage de base proposé pour les essais, affiné ensuite. [H] Courant sous celui de la plaque ; translation 1600 pas / tr, rotation 6400 pas / tr.
- [D] Essais sur la RPi : affichage CLI propre, lancés depuis Geany (Ctrl+C ferme la fenêtre). [H] Menu au clavier, arrêt par `q`, rapport écrit, arrêt sûr sur SIGHUP.
- [D] Temporisations des EV de la V3 comme base, à corriger au banc.

## 10/12/2026 (soir) : protocole v1
- [D] `rpi/PROTOCOLE.md` v1 validé par Julien, transmis à Tesnim. Les points [H] restent ajustables après les essais ; après le 14/12, compatibilité gardée ou version changée.

## 10/12/2026 (soir) : principe des outils, contact de l'AU, identification
- [D] La RPi fournit des outils de pilotage fiables ; la logique des ordres (cycle) est chez Tesnim. Fonctions techniques séparées de la manière de piloter.
- [D] L'intégration de la communication doit être étudiée des deux côtés (architecture) : fiable, simple à maintenir, performante. [H] Un processus et des fils côté RPi ; un module client unique avec fil de lecture et fonctions bloquantes côté PC (`rpi/PROTOCOLE.md` § 12).
- [D] Brochage par défaut validé (driver 1 translation, driver 2 rotation, origine GPB1, fin GPB4, intermédiaire GPB2, mandrin GPA2, coupe GPA5), à vérifier par essai.
- [D] Contact auxiliaire de l'AU : pas câblé ; prévu sur une ancienne entrée de butée. [H] 0x26 GPB3 ; sans contact, `puissance` = inconnue.
- [D] Identification des capteurs (qui est qui) pendant les essais, sans doute le 14/12. [H] `essai_02` guidé, utilisable par Tesnim seule.

## 10/12/2026 (fin d'après-midi) : brochage, cycle, protocole, nuit
- [D] 2 caméras : caméra 1 avant la coupe, caméra 2 après la coupe (face coupée). La branche est amenée devant la caméra 2 par translation.
- [D] Brochage : drivers 1 et 2 du PCB, capteurs de translation aux entrées des butées de la V3, relais des EV de la V3 (`indus_V3/config.py`). Attribution exacte : à relever au banc le 11/12.
- [D] Cycle (mené par le PC) : translation(s) vers la caméra 1 (critère de la vision), analyse en rotation, translation vers la coupe, coupe, analyse caméra 2, translation, desserrage.
- [D] Julien : au banc le 11/12 toute la journée, le 14/12 au matin seulement. Tesnim câble la machine.
- [D] Push autorisé dès qu'un lot passe ses tests (`rpi/`, `memoire/`).
- [D] Protocole fixé en premier, contraintes et risques identifiés, puis envoyé à Tesnim. Brouillon v1 : `rpi/PROTOCOLE.md`.
- [D] Code de base écrit de nuit (20:00-08:00), à reprendre ensuite. [H] 12 tâches planifiées, une par heure, verrou contre les départs simultanés, consigne commune `rpi/memoire/CONSIGNE_TACHES_NUIT_2026-12-10.md`.
- [H] Protocole : JSON par ligne, HELLO avec version et heure du PC, ACK puis DONE / ERR, EVT, PING 1 s, chien de garde 3 s, un ordre à la fois (sauf ETAT et ARRET), ordre renvoyé jamais refait, ordre 10 `ZERO_ROTATION` ajouté, analyse en rotation par ordres successifs (pas de rotation continue en v1).

## 10/12/2026 (après-midi) : réponses de Julien
- [D] Liste des ordres validée comme base (0 état, 1 prise d'origine, 2 translation absolue, 3 translation relative, 4 rotation relative, 5 serrer, 6 desserrer, 7 coupe, 8 arrêt, 9 acquitter), à revoir plus tard.
- [D] Lundi 14/12 : Tesnim fait les essais seule ; Julien est chez le client.
- [D] Matériel disponible : RPi 5, PCB de la V3 (Clean and Protech), DM860H, armoire complète, EV.
- [D] Heure : RPi sur Internet si possible ; sinon le PC envoie l'heure. [H] Les deux : NTP si disponible, heure du PC à chaque connexion, horodatage monotone en plus.
- [H] Données : base SQLite et journaux tournants sur la RPi, hors git.

## 10/12/2026 : lancement du code RPi (Julien)
- [D] Échéance : machine qui tourne le lundi 14 ou le mardi 15/12/2026 (avant le 10/01/2027).
- [D] Le PC vision envoie un ordre numéroté avec ses paramètres ; la RPi l'exécute et renvoie le résultat.
- [D] Livrables du code : `main` principal, tests unitaires, journaux, informations annexes (capteurs, position, angle, horodatage début / fin) consignées dans un dossier ou une base simple.
- [D] `indus_V3` sert d'inspiration, pas de copier-coller.

## 09/12/2026 (soir) : position mémorisée, repères fixes, règle `rpi/` (Julien)
- [D] **Règle n° 1** : tout fichier technique (code, scripts, essais) va dans `rpi/` seulement. `memoire/` reste modifiable. Jamais rien dans la vision (`camera/`, `machine/`, `connection/`, `vitis_ihm/`).
- [D] La RPi garde ses informations et ses journaux, bien qu'esclave du PC.
- [D] Avant chaque mouvement, la RPi enregistre la dernière position connue et la destination ; au démarrage, elle relit cet état.
- [D] Pas de butée mécanique propre au-delà des fins de course : un dépassement peut casser la machine.
- [D] Lame, caméra 1 et capteurs min / max sont fixes sur le bâti. Report caméra ↔ translation : Tesnim.
- [D] `rpi/memoire/` : mémoire propre à la RPi (échanges, fait / pas fait, suivi de Tesnim et de `rpi/`). Mise en place par une tâche de nuit.
- [H] Proposé : l'état enregistré est une indication, pas une vérité (coupure pendant un mouvement, chariot poussé à la main) ; il sert à choisir le sens et la vitesse de la reprise d'origine, qui reste obligatoire. Écriture atomique (fichier temporaire, fsync, renommage).
- [H] Proposé : limites logicielles en plus des fins de course NF ; distance d'arrêt après un fin de course à mesurer et à garder sous la place disponible avant le choc.

## 09/12/2026 : capteurs, vis, livrables, banc (Julien)
- [D] EV à **1 bobine** (comme V2 / V3) : relais à 0 = mandrin ouvert, lame haute. Remplace les bistables du 30/11 (05 C13 : reste à reprendre au schéma).
- [D] Capteurs de translation à galet ; contact NO ou NF au choix. [H] Proposé : NF pour les 2 fins de course (fil coupé = vu comme actionné, donc arrêt).
- [D] Capteur intermédiaire : information en plus, usage à définir. [H] Origine prise sur une fin de course, capteur intermédiaire en contrôle de cohérence.
- [D] Vis **trapézoïdale** (pas 1,5 mm) ; pas de réducteur sur la rotation (moteur en direct, comme la V3).
- [D] Livrables au 10/01/2027 : code RPi lancé au démarrage ; document des ordres et états de la RPi pour Tesnim ; faux matériel pour essais sur PC.
- [D] Banc : PCB disponible le 10/12/2026 ; drivers et moteurs prêts. Premier essai [H] : fréquence maximale des impulsions.

## 09/12/2026 : PCB, EV, translation (Julien)
- [D] PCB : « indus V1 » Clean and Protech, comme les prototypes.
- [D] EV : les mêmes que les prototypes, pilotées en 24 V CC. Lecture [H] : EV à 1 bobine comme V2 / V3 (relais à 0 = mandrin ouvert, lame haute), ce qui remplace les « bistables » du 30/11. À confirmer (05 C13).
- [D] Pas de relais caméra (05 C6 réglé : la caméra n'est pas déclenchée par le PCB).
- [D] Translation : vis de pas 1,5 mm. Course : à définir. Précision : la meilleure possible, 0,1 mm visé.
- [D] Tesnim écrit le protocole en parallèle du code RPi.

## 09/12/2026 : réponses de Julien (code RPi)
- [D] Répartition validée : PC vision maître de la séquence ; RPi exécutant par ordres discrets acquittés ; sécurités locales à la RPi.
- [D] Le protocole des ordres machine est écrit par **Tesnim**.
- [D] La RPi transmet au PC les défauts et l'état de chaque capteur.
- [D] Rotation : la branche est insérée à un angle inconnu ; analyse sur 260° ; recherche du meilleur angle (analyse et / ou coupe) à chaque branche. L'absence de capteur de rotation est acceptée.
- [D] Raccord tournant pneumatique sur la rotation (règle C15).
- [D] Contact auxiliaire de KM1 (AU) vers une entrée de la RPi.
- [D] **Aucun voyant** : tout s'affiche sur l'écran de l'IHM ; seuls l'écran et l'AU servent à l'opérateur. Remplace les voyants H1 / H2 230 V (30/11) et les 2-3 voyants 12 / 24 V CC (09/12) ; le schéma (H1, H2, QF7) est à revoir (05 C14).
- [D] Jamais rotation et translation en même temps sur cette machine. Précision d'abord, vitesse ensuite.
- [D] Dossier `rpi/` à la racine : tout le code et le développement propres à la RPi (Julien).
- [D] Modification locale du brouillon v1 `.xrs` gardée, non commitée (Julien refera le schéma).

## 09/12/2026 : code de contrôle RPi 5 (Julien)
- [D] La RPi 5 est **esclave** du PC vision ; liaison par câble Ethernet (option A de `11` § 3).
- [D] Machine : 2 DM860H ; M1 translation, M2 rotation de la branche, M2 monté sur le chariot de translation.
- [D] Translation : 3 capteurs (2 fins de course, 1 position intermédiaire). Rotation : aucun capteur, rotation infinie horaire et antihoraire.
- [D] 2 électrovannes pilotées : lame de coupe, mandrin (serrer / desserrer). Remplace « 3 ou 4 » (30/11) pour le code ; type (bistable ?) à confirmer (05 C13).
- [D] 2 ou 3 voyants 12 / 24 V CC, commandés par les relais du PCB. Boutons : [?].
- [D] L'AU n'agit pas sur le code ni sur l'électronique de commande : il coupe seulement la puissance.
- [H → D le 09/12] Proposé : PC maître de la séquence ; RPi exécutant par ordres discrets (accusé de réception, puis fin d'exécution ou défaut) ; sécurités locales à la RPi (fins de course, verrouillages, perte de liaison) ; pas de commande en flux continu sauf marche par à-coups avec chien de garde ; la RPi n'exécute jamais de code reçu du PC. Détail : `11` § 6.

## 01/12/2026, nuit n° 2 : tâche N11, contrôle croisé
- [H] Types de fil corrigés : signaux PUL / DIR / ENA (f20 : + en `24`, - en `0V`), contact auxiliaire KM1 vers la RPi (f12 : `24`) et 5 V de la RPi (f22 : `24` / `0V`) passent de `PDC` (noir) au bleu foncé. Motif : tableau des couleurs de 04 (IEC 60204-1 13.2.4, repris de TTK, [D]) : noir = puissance, bleu foncé = commande CC ; TTK v46 met ses signaux de drivers en `24` / `0V`. Remplace les choix N5 (types) et N7 (contact aux. en `PDC`). Le nom du type « Commande 24VDC » reste pour le 5 V : seule la couleur compte (type dédié 5 V : question à Julien).
- [H] Cartouche : « Dessiné le » = 30/11/2026 (création du schéma Vitis, brouillon v0) au lieu du 23/09/2026 hérité du modèle TTK ; écrit par `xrs_gen.py` (`VITIS_DATE_DESSIN`), modèle inchangé.
- [H] Repère des esclaves aligné à gauche (la bobine KM de la librairie centrait « KM1 » sur le point d'accroche, décalé de la fonction).

## 01/12/2026, nuit n° 2 : tâche N10, folios 70, 80, 90
Tous [H], réversibles. Détail : `vitis_schema.py` (section 70 / 80 / 90), `nomenclature.py`, `saisie.json`.
- [H] Un seul folio de plans de bornier (f70, 2 rangées) au lieu de 4 sur TTK : 36 bornes. Pas de numéros de fil (v1). Un bornier trop long pour une rangée serait coupé ; si tout ne tient plus, le script s'arrête (ajouter un folio à `PLANS_FOL`).
- [H] Côté terrain (bas du plan) = côté du câble ; sans câble (X11.21-22, voyant de porte H2), côté des appareils hors armoire ou de porte (M, S, H2, YV). Potentiel commun : le disjoncteur d'abord (« -QF7:4 (f11) +1 ») ; bornes de terre reliées au peigne : « Terre PE (peigne f10) ». Conducteur sans numéro dans le trait du câble : « V/J », ou « blindage » pour un câble blindé (W3, W4).
- [H] Nomenclature : deux types de bornes, « passage » et « terre », d'après le symbole (PT 2,5 / PT 4 inconnus), références « à vérifier ». Matériel non dessiné : coffret +A1 RS PRO 775-5338 ([D]), K1 (RPi 5 + PCB), YV1 à YV4 (quantité à vérifier : 3 ou 4), rail / goulottes / butées. Mini PC vision et caméra non listés (partie de Tesnim).
- [H] `saisie.json` : bornes et câbles repris du schéma (composition = celle dessinée) ; destination des câbles vers la RPi : « K1 RPi / PCB (hors armoire) » (pas de colonne Loc. dans la nomenclature pour eux).
- [H] Synoptique : bloc 5 V = « -G3 alimentation 5 V », pupitre avec « -S1 arrêt d'urgence », liaison « -W2 arrêt d'urgence » vers +P1.

## 01/12/2026, nuit n° 2 : tâche N9, dessin de f21 et f22
Tous [H], réversibles. Détail : `vitis_schema.py` (section 21 et 22).
- [H] Bornes X21.11 = 0 V, X21.12 = +24 V ; X22.11 = 0 V, X22.12 = +5 V (la spécification v1 disait .11 = +, .12 = 0 V). Motif : sur le symbole standard, les broches 0V sont à gauche des broches 24V ; bornes dans l'axe des broches, numéros croissants de gauche à droite, aucun croisement.
- [H] f21 et f22 sur le modèle de G1 (f20) : alimentation en haut à gauche, L / N en renvoi (QF3, f10 ; QF4, f11), PE vers le peigne du f10, une seule paire de sortie utilisée (l'autre en parallèle dans l'alimentation, signalée « broches libres » en info par le verifier). Noms de broches visibles sur G2 (24 V, juste), masqués sur G3 (5 V).
- [H] Côté PCB non dessiné : fils en attente dans le cadre « K1 RPi / PCB (hors armoire) » ; 2e ligne « relais des électrovannes -YV1 à -YV4 » (f21) ou « entrée 5 V » (f22). Pas de « f60 » écrit (folio absent, comme N7 / N8).
- [H] f60 non dessiné : N2 (10) n'a constaté que les bits MCP23017 / GPIO des prototypes ; tensions des relais, des EV et entrées des drivers absentes du code ; électronique du PCB à fournir par Julien.

## 01/12/2026, nuit n° 2 : tâche N8, dessin de f20
Tous [H], réversibles. Détail : `vitis_schema.py` (section 20).
- [H] Sorties de G1 : les 2 paires sont en parallèle dans l'alimentation ; U2 sur « 24V » 1re broche et « 0V » 2e, U1 sur les 2 autres. Motif : l'ordre des bornes de G1 (0V 0V + +) et des drivers (+V -V +V -V) impose au moins 3 croisements ; cette affectation en donne 3 (une paire par driver : 4).
- [H] Signaux PUL / DIR / ENA sur f20 (pas de report sur f60) : bornes X20.31-36 (U1) et X20.41-46 (U2) par paires (pas 400, 800 entre paires, comme A+ A- / B+ B-), câbles W5 / W6, fils en attente dans le cadre « K1 RPi / PCB (hors armoire) ». Type `PDC`.
- [H] Composition des câbles écrite « 4 cond. blindé » (W3, W4) et « 6 cond. blindé » (W5, W6) au lieu de « 4 conducteurs + blindage » : place sur le folio. Section vide.
- [H] Blindage des câbles moteur : borne de terre X20.15 / X20.25, renvoi PE vers le peigne du f10 ; côté moteur non raccordé (fil arrêté sous le câble, comme TTK v46). Blindage de W5 / W6 : non dessiné (05, B15).
- [H] U1 / U2 : référence Jkongmotor JK-DM860H gardée dans le symbole (sûre, [D]), fonction seule affichée ; champ 4 vide (réglage DIP à fixer). Noms de broches masqués (déjà dessinés dans le symbole, comme TTK).
- [H] Nouveau symbole `CUSTOM\Moteur_pas-a-pas_bipolaire_generique.xsy` : copie du 34IP65-85, nom changé, champs 3 et 4 et référence vides, couleurs de fils (BK, GN, RD, BU) retirées (propres au moteur StepperOnline). Librairie du PC et `schema_elec/librairie_winrelais/`, identiques.

## 01/12/2026, nuit n° 2 : tâche N7, dessin de f12
Tous [H], réversibles. Détail : `vitis_schema.py` (section 12). AU sans réarmement ni auto-maintien : décision [D] de Julien, appliquée telle quelle.
- [H] Bornes du pupitre : X12.11 terre (à gauche, comme X10.11), X12.12 phase vers S1, X12.13 retour vers KM1 A1 (la spécification v1 disait X12.11 L, X12.12 retour, X12.13 PE). Motif : le renvoi PE monte sans croiser le fil X12.13 → A1 ; bornes du câble W2 à la suite.
- [H] S1 champ 4 « 1 NF » (sûr : AU sur contact NF, décision du 30/11) ; référence vide. Localisation P1.
- [H] Bobine et contact auxiliaire de KM1 : esclaves (même repère, référence effacée), repère + fonction affichés ; maître = pôles du f10. WinRelais relie les références croisées ; le verifier le signale en attention (comme TTK v46).
- [H] Terre du pupitre : 3e conducteur de W2, fil en attente dans le cadre +P1 (masse du boîtier, pas de symbole).
- [H] Contact auxiliaire (option) : fils de type `PDC` (signal TBT vers la RPi, tension à fixer avec le PCB) ; côté PCB en fils en attente dans le cadre « K1 RPi / PCB (hors armoire) », sans « f60 » (folio absent).

## 30/11/2026, nuit n° 2 : tâche N6, dessin de f10 et f11
Tous [H], réversibles. Détail : `vitis_schema.py` (sections 10, 11 et « liaisons entre folios »).
- [H] Pôles de KM1 : N sur 1/L1 - 2/T1, L sur 3/L2 - 4/T2 (la spécification v1 disait l'inverse). Motif : N à gauche partout (QF1 à QF7 : le pôle sans déclencheur 1-2 est à gauche dans le symbole), pas de croisement.
- [H] Disjoncteurs `Disjoncteur PN` / `Disj Différentiel PN` : 1-2 = N, 3-4 = L. Motif : lu dans le dessin du .xsy (déclencheur sur le pôle 3-4).
- [H] Prises XD1, XD2 : N sur 1, L sur 2, PE sur 3 (en bas du symbole).
- [H] Arrivée : bornes dans l'ordre N (X10.12), L (X10.13), PE (X10.11) de gauche à droite ; le peigne de terre part à droite sans croiser L et N.
- [H] KM1 champ 4 « 2P - bobine 230 V CA (f12) » : la bobine est sur la phase de QF7 (cadrage : phase, AU, bobine, neutre).
- [H] Voyants H1, H2 et prises : champ 4 « 230 V CA » / « 2P+T » (sûr d'après le circuit) ; disjoncteurs QF2 à QF7 « 1P+N ».
- [H] Liaisons vers les folios pas encore dessinés (f12, f20, f21, f22) : fil d'attente + dictionnaires `DEPART` / `ARRIVEE` (renvoi posé à la fin quand les deux bouts existent) et `PE_DEST` (un départ PE par appareil sur le peigne du f10, comme TTK). Centrage des folios 10 et plus à la toute fin du script ; f11 centré horizontalement seulement (barres L / N en haut).
- [H] Outil : `xrs_edit.shift_block` accepte la section `¤#Contacts¤` (liste des contacts du contacteur standard, sans coordonnée).

## 30/11/2026, nuit n° 2 : tâche N5, choix par défaut pour dessiner sans les références
Tous [H], réversibles, à confirmer par Julien le 01/12. Détail : `04_REGLES_DESSIN.md`, « Spécification v1 ».
- [H] B1 : la fiche de la rallonge sert de sectionneur, pas de QS1. Motif : le moins d'appareils ; ajout de QS1 entre X10 et QF1 si Julien le veut (EN 60204-1 § 5.3.2, texte à vérifier).
- [H] B2 : différentiel de type A. Motif : 3 alimentations à découpage en aval ; TTK a choisi le type A (QF9, v46).
- [H] B3 : KM1 coupe le 230 V en amont, 2 pôles (L et N) entre QF1 et les départs QF2 / QF3. Motif : une seule coupure pour les deux alimentations, contacteur CA (pas d'arc en continu), 2 pôles suffisent.
- [H] B4 : H1 et H2 signalent la présence tension, piqués après QF7. Motif : dernière formulation de Julien (« tension dans l'armoire ») ; l'état de KM1 va à la RPi par le contact auxiliaire.
- [H] Nouveau départ QF7 « commande et voyants » (circuit AU + bobine KM1 + H1 / H2). Motif : un circuit de commande doit être protégé (EN 60204-1) ; un seul appareil pour les deux.
- [H] B5 : AU S1 sur le pupitre +P1, câble 3G vers X12. Motif : le cadrage liste l'AU dans le pupitre ; poste de l'opérateur.
- [H] B6 : moteurs NEMA 24 (comme la V3), symbole générique sans référence (à créer par N8 sur le modèle du 34IP65-85, champs 3 et 4 vides). Motif : dernière indication de Julien ; aucune référence achetée connue.
- [H] B7 : DM860H dans l'armoire. Motif : décision « si la place le permet » ; le schéma ne change que par les bornes.
- [H] B8 : signaux PUL / DIR / ENA en 5 V ; seul le côté armoire (bornes, câbles vers K1) est dessiné. Motif : les prototypes les pilotent en logique directe (GPIO, MCP) ; PCB inconnu.
- [H] B9 : 5 V par une alimentation dédiée G3 sur rail. Motif : option principale du cadrage (ligne 5 V vers le PCB).
- [H] B10 : liaison PC ↔ RPi par câble Ethernet direct (option A), hors armoire, sur le synoptique seulement. Motif : esquisse TCP de Tesnim ; aucun appareil dans l'armoire.
- [H] B14 (nouveau) : 0 V des alimentations flottants, aucune liaison à la terre dessinée. Motif : point non tranché, réversible par un fil.
- [H] Symboles de la librairie standard (aucune référence achetée connue), champs fabricant et caractéristiques vides sauf donnée sûre ; noms de broches masqués sur G1 et G3 (symbole « 24V / 0V » utilisé pour 48 V et 5 V).
- [H] Électrovannes : bobines reportées à f60 (elles sont commandées par les relais du PCB, hors armoire). f21 dessine G2 et le départ 24 V vers K1.
- [H] Pas de numéros de fil en v1 (règle TTK : numérotation après validation du schéma).

## 30/11/2026, nuit n° 2 : tâche N4
- [H] CLAUDE.md seulement dans `memoire/` et les dossiers de Julien ; aucun dans `camera/`, `machine/`, `connection/` (dossiers de Tesnim). Question 1, thème 1.

## 30/11/2026 soir : retours de Julien (`CONSIGNES_JULIEN_2026-11-30_soir.md`)
- [D] `schema_elec/` validé ; un `CLAUDE.md` dans chaque dossier ; Tesnim prévenue.
- [D] Cartouche : adresse de l'entreprise à Paris (boîte postale), lieu d'exécution à Trappes ; on les sépare. Le modèle n'est pas modifié.
- [D] Ajouter à la mémoire le contexte des prototypes (dépôt `Vitis-Optima`) : client, attendus, code RPi ; contexte pour le code RPi, la liaison RPi ↔ PC vision et la vision de Tesnim.
- [D] Le dépôt `Vitis_vision` sert la machine vision, peut-être une machine de tri plus tard.
- [D] Dessiner sans les références (envoyées le 01/12) : simple et propre. L'assistant fait seul ses contrôles, en comparant à TTK.
- [D] Nuit n° 2 : 12 tâches planifiées, une par heure, Opus 5.5 effort Medium, fichier de suivi commun, aucune tâche ne bloque les autres ; commits petit à petit ; push final autorisé.

## 30/11/2026 (nuit) : travail autonome de l'assistant, sans Julien
- [H] Dossier du schéma nommé `schema_elec/` (« schema elec » de Julien). Question 1.1.
- [H] Exécution de la nuit dans la session courante, tâches enchaînées ; une tâche planifiée unique le 01/12 à 06:30 sert de filet (reprend le plan si une tâche est restée en route).
- [H] Numéros de folio internes = numéros affichés dans `vitis_schema.py` (pas de table `NUMFOL`).
- [H] Repères proposés (02_MATERIEL) ; alimentations en G1 à G3.
- [H] Brouillon v0 rangé dans `schema_elec/schema/generes/brouillon/`, pas dans `release/` : aucune version demandée par Julien.
- [H] Brouillon v0 limité à garde, sommaire, synoptique : aucun folio électrique n'a son matériel entièrement connu (même U1 / U2, sûrs, dépendent de G1, des moteurs et du PCB).
- [H] `saisie.json` Vitis vide ; celle de TTK gardée comme exemple (`saisie_TTK_exemple.json`).
- [H] Garde : pas de ligne « Client » tant que le client n'est pas connu ; cadre du logo Vitis vide ; logo BEBL repris de TTK.
- [H] `CLAUDE.md` racine créé et commité en local (à relire par Julien avant push).
- [H] Modèle Vitis : copie du modèle TTK, seul le titre du folio de garde change ; logo vide ; adresse société inchangée (C4 de 05).

## 30/11/2026 : cadrage de la machine vision 1 (chat Claude)
Source : `PROMPT_INITIAL_2026-11-30.md`.
- [D] Schéma de la machine vision 1 sous WinRelais 2.6 Expert, généré à 100 % par script Python, méthode TTK (folios par dizaine, bornes X + folio + « . » + n°, fils FFNN, couleurs IEC 60204-1, cartouche BEBL, release / old, contrôle par calcul, pas de note encadrée, pas d'aperçu image).
- [D] Modèle : copie du modèle TTK ; seuls titre, client et logo changent.
- [D] Périmètre : machine 1 seulement ; armoire, pupitre, borniers, câbles, nomenclature, implantation.
- [D] Coffret RS PRO 775-5338 (acier, IP66, 600 × 400 × 210, porte opaque). Hors armoire : RPi 5, mini PC vision, électrovannes. Pas de switch Ethernet, pas de colonne lumineuse.
- [D] DM860H dans l'armoire si la place le permet.
- [D] Arrivée 230 V mono par rallonge coupée ; différentiel 30 mA en tête ; un disjoncteur par prise et par alimentation.
- [D] Alimentations 48 V (2 × DM860H) et 24 V (EV bistables, 3 ou 4) ; ligne 5 V vers le PCB de la RPi (option principale) ; 2 prises en option (RPi, PC vision) ; choix au montage.
- [D] AU : contacteur Schneider déjà acheté, phase → AU (NC) → bobine → neutre ; pôles sur la puissance seule (48 V, 24 V). Pas de relais de sécurité, pas de réarmement, pas d'auto-maintien. Option : contact auxiliaire vers la RPi.
- [D] Un voyant intérieur et un voyant de porte, en 230 V. Voyants pilotés par la RPi sur le pupitre.
- [D] 2 moteurs pas-à-pas (translation, rotation du mandrin), 2 × JK-DM860H en 48 V ; ENA 1 = moteur libre ; PUL sur front descendant.
- [D] PCB indus avec MCP23017, sorties relais 5 V (caméra 1 sur un relais).
- [D] `memoire/` de tout le projet à la racine du dépôt de Tesnim (accord de Tesnim) ; `CLAUDE.md` racine.
- [D] Git : commits en anglais sans préfixe ; jamais de push sans accord de Julien ; ne pas toucher aux fichiers de Tesnim ni au dépôt TTK.

## 11/12/2026 : mini PC vision
- [D] Mini PC vision : Geekom IT13 Max, Core Ultra 9 185H, 24 Go LPDDR (soudée), SSD 512 Go, 2 × RJ45 2,5G, 2 × USB4 ; environ 749 € avec coupon (choix de Julien).

## 14/12/2026 : banc du lundi
- [D] Galets de translation câblés ; NO ou NF relevé par l'essai 2 (NF recommandé).
- [D] `config.py` de la RPi : modifié par Julien (sûrement).
- [D] Service `vitis-rpi` : utilisateur `bebl`, dossier `/home/bebl/Vitis_vision` (normalement).

## 15/12/2026 : système de la RPi (optimisation)
- [D] En production, l'accès par Raspberry Pi Connect en mode bureau reste possible.
- [D] Ventilateur branché sur le connecteur 4 broches de la RPi 5.
- [D] Mises à jour par Internet (automatiques ou à la main : à préciser).
- [D] Pas de SSH, pas de clé USB sur la RPi.
- Détail et lots : `rpi/memoire/OPTIMISATION_SYSTEME.md`.
- [D] Ventilateur de la RPi toujours à fond (`fan_tempN_speed=255`, `fan_temp0=1000`, à vérifier par `pwm1`).
