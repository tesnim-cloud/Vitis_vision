# 05 · Points ouverts

Questions, valeurs à vérifier, incohérences, risques. Jamais sur les folios. Un point réglé sort d'ici (historique dans `DECISIONS.md`).
Questions posées à Julien : `QUESTIONS_POUR_JULIEN.md`.

## A. Données manquantes (à fournir par Julien)
| N° | Point | Bloque |
|---|---|---|
| A1 | Liste complète du matériel déjà acheté (marques, références exactes), dont le contacteur Schneider et le différentiel | f10, f12, nomenclature |
| A2 | Dimensions de la plaque de montage du coffret RS PRO 775-5338 | implantation, place des DM860H |
| A3 | Électronique du pupitre et de la RPi (PCB, MCP23017, relais, entrées). Tensions des relais, des bobines d'EV et des entrées PUL / DIR / ENA absentes du code des prototypes (`10`, 30/11 N2) | f22, f50, f60 |
| A4 | Logo Vitis Optima (fichier image) | f01 |
| A5 | Nom du client à écrire sur la page de garde | f01 |
| A6 | Modèles des alimentations 48 V, 24 V (et 5 V si dédiée) | f20, f21, f22 |
| A7 | Électrovannes (2, à 1 bobine 24 V CC [D 09/12] : YV1 coupe, YV2 mandrin) : références, puissance des bobines | f21, calcul 24 V |
| A8 | Calibres des disjoncteurs (prises, alimentations) | f10, f11 |

## B. Choix non tranchés
| N° | Point | Statut |
|---|---|---|
| B1 | Sectionnement : la fiche de la rallonge sert-elle de sectionneur (EN 60204-1 §5.3.2, à vérifier dans le texte) ou faut-il un interrupteur-sectionneur ? | [?] ; défaut [H] N5 : la fiche de la rallonge sert de sectionneur, pas de QS1 (texte de la norme à vérifier) |
| B2 | Type du différentiel 30 mA (AC, A…) | [?] ; défaut [H] N5 : type A |
| B3 | Le contacteur coupe-t-il le 230 V en amont des alimentations 48 V / 24 V, ou le continu en aval ? Probablement en amont | [?] ; défaut [H] N5 : amont, 2 pôles L + N de KM1 entre QF1 et QF2 / QF3 |
| B5 | Emplacement de l'AU : pupitre ou porte | [?] ; défaut [H] N5 : pupitre +P1 |
| B6 | Moteurs NEMA 24 ou 34 (voir C1) | [?] ; défaut [H] N5 : NEMA 24 comme la V3, symbole générique sans référence |
| B7 | DM860H dans l'armoire ou dehors : calcul de place et de dissipation dans un coffret IP66 fermé | [?] ; défaut [H] N5 : dans l'armoire |
| B8 | Niveau des signaux PUL / DIR / ENA des DM860T depuis le PCB de la RPi (5 V ou 24 V). Le DM860T a un sélecteur S2 (24 V d'usine, 5 V possible ; notice § 7) : S2 relevé sur **5 V** (Julien, 15/12) ; reste à confirmer que le PCB sort bien 5 V (les moteurs tournent, donc cohérent) | [C] S2 = 5 V ; défaut [H] N5 : 5 V ; câblage côté PCB non dessiné (f60) |
| B9 | Source du 5 V de la ligne RPi (alimentation 5 V dédiée ?) | [?] ; défaut [H] N5 : alimentation 5 V dédiée G3 sur rail |
| B10 | Liaison PC vision ↔ RPi (pas de switch Ethernet). Options A à D dans `11_CONTEXTE_CODE.md` § 3 ; esquisse TCP de Tesnim (`rotation.py` l. 272-281) | [?] ; défaut [H] N5 : option A, Ethernet direct, hors armoire, synoptique seulement |
| B11 | Translation M2 motorisée (à la main sur la V3) : fins de course, nombre, type (galet NO actif bas comme la V3 ?), prise d'origine (09, 30/11 N1) | [?] |
| B12 | PCB de la RPi : celui des prototypes (Clean and Protech, 8 relais) ou un autre ? 4 EV bistables + caméra = 9 relais (10, 30/11 N2) | [?] |
| B13 | Séquence machine + vision : qui la mène (RPi ou PC), messages, conduite si l'autre ne répond plus (`11` § 3) | [?] |
| B14 | 0 V des alimentations 48 V, 24 V, 5 V : relié à la terre (TBTP) ou flottant (TBTS) ? (N5, 30/11) | [?] ; défaut [H] N5 : flottant, aucune liaison dessinée |
| B16 | Prise du PC vision XD2 (option) : coupée par l'AU ou non ? « L'AU coupe tout, RPi comprise » ne cite pas le PC (N5, 15/12) | [?] ; défaut [H] N5 v2 : non coupée (QF6 avant KM1, f11) : une coupure brutale du PC n'apporte rien à la sécurité |
| B18 | Symbole des drivers sur le schéma : `Jkongmotor_JKDM860H` alors que le modèle est un DM860T StepperOnline (15/12) ; bornes AC au lieu de +V / -V, sorties ALM et BRK en plus (`12_DRIVER_DM860T.md`) | [?] ; à refaire dans le générateur |
| B19 | Sortie ALM (défaut) des DM860T vers une entrée libre de la RPi : utile pour détecter un driver en défaut | [?] ; non câblée aujourd'hui |
| B20 | **Résolu (15/12, 14:00)** : 5 tours = 39,27 mm, -10 mm = 9,91 mm (pied à coulisse à la main). Les arrêts sur le galet du matin venaient de là (1,5 mm supposé au lieu de 8). Avant : le moteur fait bien ses tours (mode tours) ; la vis avance d'environ 8 mm par tour (pas de 2 mm, 4 filets [H]) ; `PAS_VIS_MM = 8.0` à confirmer. Historique : le chariot allait 4 à 5 fois trop loin. Essai 2 du 15/12 (vis à 1,5 mm dans le code) : -5 mm donnent 26,12 mm (21 333 pas à 21 333 pas/s), -2 mm donnent 9,89 mm (8 533 pas à 4 267 pas/s). Avec la vis de 2 mm (D 15/12), c'est encore environ 4 fois trop : comme si le driver faisait 1600 pas/tr au lieu de 6400. Les 2 arrêts sur le galet d'origine du matin vont dans le même sens. La mesure d'étalonnage de 1,49 mm est écartée (Julien, 15/12) ; les interrupteurs des drivers n'ont pas bougé. Pistes : sens de déplacement, vitesse, signal PUL (5 V, câble). | [?] ; essai 2 en mode tours (tours comptés sur le coupleur, plusieurs vitesses, les deux sens) |
| B17 | Repères des moteurs : U1 = driver 1 = rotation, U2 = driver 2 = translation [C 14/12]. Le moteur suit-il son driver ? (N5, 15/12) | [?] ; défaut [H] N5 v2 : oui, M1 = rotation du mandrin, M2 = translation (l'inverse de la v1) |
| B15 | Blindages : câbles moteur W3 / W4 (côté armoire à la terre, côté moteur ?) et câbles de signaux W5 / W6 (à la terre côté armoire, côté PCB, ou pas du tout ?) (N8, 01/12) | [?] ; défaut [H] N8 : W3 / W4 sur X20.15 / X20.25 (terre), côté moteur non raccordé ; W5 / W6 non dessiné |

## C. Incohérences connues (non tranchées)
| N° | Incohérence |
|---|---|
| C1 | Moteurs : NEMA 34 dans une décision d'octobre 2026, « NEMA 24 en principe » en novembre ; la V3 tourne en NEMA 24 StepperOnline 24IP65-30. |
| C3 | Dépôt de l'ancien prototype `Vitis-Optima` (github.com/JulienBEBL/Vitis-Optima) ≠ `Vitis_vision` (machine vision). Ne pas les confondre. |
| C5 | Le modèle TTK contient une image collée (section `¤#Logo¤`, chemin `C:\Users\Julien\Documents\10. TTK\Schema Elec\Image_Collée_U2ZYIWOR21.jpg`) sur son folio 4. Le générateur ne reprend pas les folios du modèle : sans effet sur les schémas générés. Laissée dans le modèle Vitis (copie), à confirmer (30/11, nuit). |
| C6 | Caméra : déclenchement par un relais du PCB [D, cadrage] ; le code de Tesnim n'utilise que le mode libre ou le déclenchement logiciel (`camera/1test_init_camera/cam.py` l. 73-74, 143-150). Entrée de déclenchement de la caméra (tension, isolement) à vérifier. |
| C7 | 2 caméras [D 10/12] : avant et après la coupe ; la branche va devant la caméra 2 par translation. Positions de la caméra 1, de la lame et de la caméra 2 dans le repère de la translation : à mesurer au banc. |
| C8 | Éclairage : le code de Tesnim suppose un rétro-éclairage (`rotation.py` l. 19) ; ni alimentation ni commande d'éclairage au cadrage de l'armoire. |
| C9 | Usage : « greffage » non écrit dans `Vitis-Optima` (poste fille = « greffon ») ; lecture [H] dans 09. |
| C10 | EV : 1 bobine sur V2 / V3 (relais à 0 = mandrin ouvert, lame haute : état sûr) ; bistables sur la machine vision (pas d'état sûr par coupure, voir D2). |
| C11 | Mandrin sans joint tournant sur la V3 (tuyau protégé par comptage de pas) : même contrainte sur M1 (rotation, v2) ? |
| C17 | Translation : 0,31 mm/s seulement à 6400 pas / tr et 1 324 pas/s (plus haute fréquence essayée en V3, `CHANGEMENTS_V3.md` l. 72). Impulsions sur RPi 5 [C 14/12, essai 1 partie A, sans moteur] : le fil Python n'atteint pas 1 324 pas/s (saccades) ; `tx_pulse` (lgpio) tient la fréquence à 0,3 % près jusqu'à 50 000 pas/s. Programme passé sur `tx_pulse` (nuit du 14/12, N4), **pas encore essayé avec le moteur** (essai 1 partie B) : plus haute vitesse propre à relever. Jeu de la vis trapézoïdale et de son écrou, répétabilité du capteur d'origine : à mesurer (précision 0,1 mm visée). |
| C16 | `connection/test_send_file/slave.py` (Tesnim, 03/12) : la RPi enregistre et exécute tout `.py` envoyé par le PC. Acceptable en essai, pas sur le contrôleur de la machine. |
| C18 | Pas de butée mécanique après les fins de course de la translation : place disponible entre chaque fin de course et le choc, distance d'arrêt du chariot à la vitesse maximale : à mesurer. |
| C19 | Repères du bâti (lame, caméra 1, capteurs min / max) : cotes à relever ; repère commun RPi ↔ vision à fixer avec Tesnim (unité, origine, sens). |
| C20 | AU : « l'AU coupe tout » (Julien, 14/12), RPi comprise, comme les prototypes. **Schéma v2 (15/12) dessiné ainsi** [D 14/12 18:00] : 5 V et prise RPi sous KM1, contact aux. de KM1 retiré. Restent : coupure brutale de la RPi (carte SD) ; au retour de la tension, drivers excités avant le programme (D5) ; D1 (la puissance revient seule, la RPi redémarre avec elle). |
| C21 | PC où le dépôt est sur le Bureau (vu le 15/12) : pas de dossier `CUSTOM` dans la librairie WinRelais (`C:\Users\Public\Documents\Elec-CAO\sym_electrotech`). `vitis_schema.py` ne tourne pas sans `VITIS_LIB` vers une librairie complète ; `controles/symboles.py` donne 3 problèmes. À faire par Julien : copier `schema_elec/librairie_winrelais/sym_electrotech/CUSTOM/*.xsy` dans ce dossier (README de `librairie_winrelais/`). |
| C22 | Fichier de Tesnim `rpi_serveur_julien.py` (base du programme de la RPi, D 14/12), relu contre le protocole v1 (nuit du 14/12) : 24 écarts, dont 3 critiques (mouvement qui continue si le PC ferme la liaison ; message mal formé qui rend la RPi sourde ; coupe acceptée mandrin desserré après un ordre 5 / 6 interrompu). 12 contournés dans `rpi/vitis_rpi/reglages_tesnim.py`, son fichier intact. Restent : origine en une seule passe (question à Julien) ; son client `rpi_v1.py` ne refait pas HELLO après E24 (à lui demander). Message pour Tesnim prêt, **non envoyé** : `rpi/memoire/RELECTURE_SERVEUR_TESNIM.md` § 5. |
| C12 | Prototypes, pour mémoire : commentaire de `indus_V3/config.py` l. 261 (« moteurs libres en défaut ») en retard sur le code (excités) ; code « V4 » (`libs/io_board.py`) cité mais absent du dépôt. |

## D. Risques (consignés une fois, non rediscutés)
| N° | Risque |
|---|---|
| D1 | **AU sans réarmement** : à la libération de l'AU, la puissance revient seule. La RPi reste alimentée : si une sortie est encore active, un moteur ou une EV peut bouger sans action de l'opérateur. EN 60204-1 et EN ISO 13850 demandent que le réarmement de l'AU ne redémarre pas la machine. Mesure possible sans changer la décision : le contact auxiliaire vers la RPi et un acquittement logiciel avant tout mouvement. **Décision de Julien : pas de réarmement matériel.** |
| D2 | L'AU coupe l'électricité, pas l'air. Avec des EV bistables, mandrin et vérin de coupe restent dans leur dernière position à la coupure du 24 V. |
| D3 | RPi 5 alimentée en 5 V sans négociation USB-PD : la RPi limite le courant USB à 600 mA. À vérifier selon la façon dont le PCB alimente la RPi. |
| D4 | Dissipation des 2 DM860H dans un coffret IP66 fermé (B7). |
| D5 | Sur les prototypes, les 8 drivers sont excités à la mise sous tension, avant que le programme écrive ENA = 1 (pull-down des sorties du MCP, `indus_V3/config.py` l. 255-257). Sur la machine vision, l'AU laisse la RPi alimentée : à revoir pour le démarrage de la RPi avec le 48 V présent. |
