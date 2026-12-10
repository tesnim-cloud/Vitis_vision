# Journal des échanges

Un paragraphe par échange, le plus récent en haut.

## 10/12/2026 : script d'essai 1, fréquence des impulsions PUL (tâche planifiée, Julien absent)
Écrit `rpi/essais/essai_01_frequence_impulsions.py` et son `README.md` : partie A sans moteur (thread Python comme la V3, attente active, `lgpio.tx_pulse`), partie B sur la rotation M2 seulement. Vérifié en simulation sur le PC ; rien d'essayé sur la RPi. Doc `lgpio` : `tx_*` cadencés par logiciel. Aucune décision nouvelle. Détail et questions : `rpi/memoire/JOURNAL.md`.

## 10/12/2026 : mise en place de `rpi/memoire/` (tâche planifiée, Julien absent)
Créé `rpi/memoire/` (README, JOURNAL, EXIGENCES, AVANCEMENT, SUIVI_TESNIM, QUESTIONS), demandé le 09/12 au soir. `rpi/CLAUDE.md` et `rpi/README.md` mis à jour. Dépôt synchronisé (2 commits de Tesnim du 10/12, `vitis_ihm/` seulement) ; `.xrs` local gardé. Constats : protocole des ordres de Tesnim inexistant au 10/12 ; `rpi/essais/` absent à 09:21 (script de 06:30 non trouvé). Aucune décision nouvelle.

## 09/12/2026 (soir) : position mémorisée, repères fixes, règle `rpi/`, tâches de nuit (Julien)
Julien demande : la RPi, bien qu'esclave, garde ses informations et ses journaux ; avant chaque mouvement, elle enregistre la dernière position connue et la destination, pour savoir où elle est au redémarrage (arrêt, bogue, panne). Raison : pas de butée mécanique propre au-delà des fins de course ; le chariot peut aller taper et casser. Repères fixes du bâti : lame, caméra 1, capteurs min / max ; le calcul de report caméra ↔ translation est fait par Tesnim, mais la RPi doit savoir où elle est et comment rejoindre une position de coupe. Règle n° 1 : code et fichiers techniques seulement dans `rpi/` ; `memoire/` permise ; rien dans la vision. Demandes : un dossier `rpi/memoire/` (échanges, fait / pas fait, suivi de l'avancement de Tesnim et de `rpi/`), mis en place par une tâche de nuit ; le script d'essai de fréquence des impulsions préparé par une tâche vers 6 h 30 le 10/12. Détail : `11` § 6.

## 09/12/2026 : capteurs, vis, livrables, banc (Julien)
EV à 1 bobine confirmées. Capteurs de translation à galet, contact NO ou NF au choix ; le capteur intermédiaire donne une information en plus, usage à définir. Vis trapézoïdale, pas de réducteur sur la rotation. Livrables validés. PCB disponible le 10/12 ; drivers et moteurs prêts. Push autorisé.

## 09/12/2026 : PCB, EV, translation (Julien)
PCB Clean and Protech des prototypes ; EV identiques aux prototypes, 24 V CC ; pas de relais caméra ; translation par vis de pas 1,5 mm, course à définir, précision visée 0,1 mm ; Tesnim écrit le protocole en parallèle. Calcul : résolution 0,23 µm / pas à 6400 pas / tr, mais 0,31 mm/s seulement à la fréquence la plus haute essayée en V3 (1 324 pas/s). Lecture prise : EV « les mêmes » = 1 bobine (V2 / V3), à confirmer. Dépôt resynchronisé (1 commit de Tesnim). Détail : `11` § 6.

## 09/12/2026 : réponses de Julien sur le code RPi, dossier `rpi/`
Julien valide la répartition (PC maître, RPi exécutant). Le protocole des ordres est à écrire par Tesnim. La RPi doit renvoyer au PC les défauts et l'état de chaque capteur. Rotation : analyse sur 260°, branche insérée à un angle inconnu, donc recherche du meilleur angle à chaque branche ; raccord tournant pneumatique présent. Contact auxiliaire de l'AU vers la RPi : OK. Voyants supprimés : écran (IHM) et AU seulement. Jamais rotation et translation en même temps ; précision d'abord, vitesse ensuite. Dossier `rpi/` créé (à Julien). Dépôt vérifié puis synchronisé (5 commits de Tesnim, aucun conflit) ; la modification locale du brouillon v1 `.xrs` est gardée, non commitée. Questions restantes : thème 7 de `QUESTIONS_POUR_JULIEN.md`.

## 09/12/2026 : lancement du code de contrôle RPi 5 (Julien, Claude Code)
Julien lance le code Python de la RPi 5 (axes, capteurs, EV, voyants, bloc de communication). Il donne : RPi esclave du PC vision par Ethernet ; 2 DM860H (translation M1, rotation M2 portée par le chariot) ; 3 capteurs sur la translation (2 fins de course, 1 position intermédiaire) ; rotation sans capteur, infinie dans les deux sens ; 2 EV (lame de coupe, mandrin) ; 2 ou 3 voyants 12 / 24 V CC par les relais du PCB ; boutons [?] ; l'AU n'agit que sur l'électrique. Il demande d'abord des questions (contexte, livrables, tests) et une frontière RPi / PC. Lu : mémoire 01-11, 05, questions ; code de liaison poussé par Tesnim (`connection/test_msg`, `connection/test_send_file`, `vitis_ihm/`, 03-07/12). Constat : `slave.py` de Tesnim exécute tout fichier `.py` reçu du PC. Réponse : frontière proposée (PC maître de la séquence, RPi exécutant par ordres discrets acquittés, sécurité locale à la RPi), points durs, 4 questions (thème 7 de `QUESTIONS_POUR_JULIEN.md`). Détail : `11_CONTEXTE_CODE.md` § 6.

## 01/12/2026, nuit n° 2 : tâche N12, brouillon v1, rapport et push (Claude Code, Julien absent)
Aucune tâche interrompue ou reportée à rattraper (f60 reste bloqué par l'électronique du PCB). `tout.sh` à 0 sur l'essai, puis brouillon v1 généré (`VITIS_2026-12-01_v1.xrs` + `_verification.md`, 12 folios) et recontrôlé (identique à l'essai). Rapport court `RAPPORT_NUIT_2_2026-12-01.md` (fait, bloqué, choix [H], questions, quoi ouvrir dans WinRelais, commits). Contrôle final : TTK et `Vitis-Optima` sans modification, fichiers de Tesnim sans différence depuis `73ae75c`. Puis `git pull --rebase` et `git push origin main` (autorisé par Julien le 30/11 au soir) ; résultat dans le suivi. Aucune décision [H] nouvelle (v1 dans `brouillon/`, comme la v0).

## 01/12/2026, nuit n° 2 : tâche N11, contrôle croisé (Claude Code, Julien absent)
Contrôle de tout le schéma : `tout.sh` (à 0), `folio.py` sur chaque folio, comparaison avec TTK v46 en lecture seule (types et couleurs de fil, bornes, PE, renvois, champs, cartouche, sommaire), cohérence mémoire ↔ schéma ↔ 05. Trois erreurs corrigées : signaux des drivers, contact aux. KM1 et 5 V de la RPi tracés en noir (puissance) au lieu du bleu foncé (commande CC) ; repère de la bobine KM1 centré par la librairie ; « Dessiné le » du cartouche resté à la date de TTK. Le reste est conforme ou consigné (section « Contrôle N11 » du suivi, questions 3 et 4 du thème 4).

## 01/12/2026, nuit n° 2 : tâche N10, folios 70, 80, 90 générés (Claude Code, Julien absent)
`saisie.json` de Vitis remplie avec ce qui est dessiné (bornes par câble, bornes de terre, câbles W1-W9 ; types, références, longueurs et rails « à définir »). `nomenclature.py` débarrassé des données de TTK. `vitis_schema.py` génère f70 (plans de bornier, sur le modèle de TTK v46), f80 (liste des câbles) et f90 (nomenclature). Sommaire et synoptique à jour. Contrôles à 0. Choix [H] dans `DECISIONS.md`.

## 01/12/2026, nuit n° 2 : tâche N9, dessin de f21 et f22 (Claude Code, Julien absent)
Dessin de f21 (G2 24 V, X21.11-12, câble W7 vers les relais des électrovannes du PCB de la RPi) et f22 (G3 5 V, X22.11-12, câble W8 vers l'entrée 5 V du PCB) dans `vitis_schema.py`, selon la spécification v1 et sur le modèle de G1 (f20). L / N en renvoi depuis QF3 (f10) et QF4 (f11), PE vers le peigne. Écart : 0 V sur la borne .11. f60 non dessiné (brochage non sûr). Contrôles à 0. Choix dans DECISIONS (N9).

## 01/12/2026, nuit n° 2 : tâche N8, dessin de f20 (Claude Code, Julien absent)
Dessin de f20 dans `vitis_schema.py` selon la spécification v1, mise en page lue sur le f20 de TTK v46 (`folio.py`) et dans `ttk_schema.py` (lecture seule) : G1 48 V (L / N en renvoi depuis QF2, f10 ; PE vers le peigne), U1 / U2 JK-DM860H, M1 / M2 par X20.11-15 / X20.21-25 et W3 / W4 blindés (blindage sur borne de terre), signaux PUL / DIR / ENA par X20.31-36 / X20.41-46 et W5 / W6 vers la RPi (fils en attente). Nouveau symbole moteur générique. Contrôles à 0. Point ouvert B15 (blindages). Choix dans DECISIONS (N8).

## 01/12/2026, nuit n° 2 : tâche N7, dessin de f12 (Claude Code, Julien absent)
Dessin de f12 dans `vitis_schema.py` selon la spécification v1 : AU S1 (NF) sur le pupitre +P1 par X12.11-13 et W2 3G, en série avec la bobine KM1 (phase et neutre en renvoi depuis QF7, f11) ; contact auxiliaire KM1 en option vers la RPi par X12.21-22 et W9. Sans réarmement (décision de Julien). Écart : ordre des bornes X12 (terre à gauche). Contrôles à 0 (attentions : fils en attente voulus, références croisées KM1 comme TTK). Erreur de suivi corrigée : N8 et N9 marquées « fait » par erreur par N6, remises à « à faire ». Choix dans DECISIONS (N7).

## 30/11/2026, nuit n° 2 : tâche N6, dessin de f10 et f11 (Claude Code, Julien absent)
Dessin de f10 (arrivée W1 3G, X10.11-13, QF1 différentiel 30 mA, pôles KM1, QF2 48 V, QF3 24 V, peigne de terre) et f11 (QF4 5 V, QF5 / XD1 et QF6 / XD2 en option, QF7, H1, H2 par X11.21 / X11.22) dans `vitis_schema.py`, selon la spécification v1 de N5. Symboles standard, référence vide. Départs vers f12, f20, f21, f22 en attente (dictionnaires `DEPART` / `ARRIVEE`, `PE_DEST`) pour N7 à N9. Correction d'outil : section `¤#Contacts¤` acceptée. Contrôles à 0 (11 fils en attente signalés par le verifier, attendus). Choix dans DECISIONS (N6).

## 30/11/2026, nuit n° 2 : tâche N5, choix par défaut et spécification v1 (Claude Code, Julien absent)
Consigne de Julien (soir du 30/11) : dessiner sans les références, simple et propre. Un choix [H] par point B1-B10 de 05, motivé en une ligne (DECISIONS) ; B14 ajouté (0 V flottants). Lu par calcul TTK v46 (f10, f12, f13, f20, f21) et les broches des symboles standard. Écrit la « Spécification v1 » de f10, f11, f12, f20, f21, f22 en fin de `04_REGLES_DESSIN.md` (symboles, bornes, câbles W1-W9, renvois). Ajouts : QF7 « commande et voyants » (02), défauts du thème 3 des questions. Aucune valeur inventée : références, calibres et sections laissés vides.

## 30/11/2026, nuit n° 2 : tâche N4, CLAUDE.md par dossier (Claude Code, Julien absent)
Demande de Julien (soir du 30/11) : un CLAUDE.md dans chaque dossier. Écrits, courts (rôle, fichiers clés, règles, renvoi vers `memoire/`) : `memoire/`, `schema_elec/`, `outils/`, `outils/controles/`, `schema/`, `implantation/`, `librairie_winrelais/`. Aucun dans les dossiers de Tesnim (question 1, thème 1). CLAUDE.md racine mis à jour : objet du dépôt (machine vision 1, puis peut-être tri), liens vers 09-11, dépôt des prototypes en lecture seule. Vérifié : les contrôles ne lisent que `*.xsy` / `*.xrs`, les CLAUDE.md ne les gênent pas. Une décision [H].

## 30/11/2026, nuit n° 2 : tâche N3, contexte du code à venir (Claude Code, Julien absent)
Lecture seule de `camera/` (Tesnim) et des sorties de N1 / N2. Créé `11_CONTEXTE_CODE.md` : contrôle RPi (apports des prototypes, changements pour la machine vision), liaison RPi ↔ PC (esquisse TCP de Tesnim, 4 options simples non tranchées), vision (Basler USB 3, `pypylon`, déclenchement logiciel seulement, rétro-éclairage, entrées attendues). Complété 03 (RPi, liaison PC, Vision) et 05 (points de N1 / N2 reportés ; incohérences C6 déclenchement caméra, C7 nombre de caméras, C8 éclairage). 4 questions (thème 6). Aucune décision.

## 30/11/2026, nuit n° 2 : tâche N2, code RPi des prototypes (Claude Code, Julien absent)
Lecture seule du code de `Vitis-Optima` (`indus_V3/config.py` en entier, `main.py`, `vitis-optima.service`, `libs/*`, en-tête des tests ; `indus/config.py`, `indus/mcp23017.py`). Créé `10_CODE_RPI_PROTOTYPES.md` (brochage des 3 MCP23017, GPIO, drivers, timings, défauts, journal, service, cas bistable de la V1) ; complété `02_MATERIEL.md` et `03_ARCHITECTURE.md` (sections « constaté sur les prototypes », source fichier + ligne). Constats : tensions des relais, EV et entrées drivers absentes du code ; 8 drivers excités à la mise sous tension avant le programme ; commentaire de `config.py` l. 261 en retard sur le code (moteurs excités en défaut). 1 question ajoutée (thème 5). Aucune décision.

## 30/11/2026, 17:50 : retours de Julien sur la nuit n° 1, avant de partir
Message dicté, résumé dans `CONSIGNES_JULIEN_2026-11-30_soir.md`. Nouvelle tâche (contexte des prototypes `Vitis-Optima`), cartouche Paris / Trappes expliqué, `schema_elec/` validé, CLAUDE.md partout, dessiner sans les références, 12 tâches horaires, push final autorisé. Réponse : plan de la nuit n° 2 dans `SUIVI_NUIT_2026-11-30.md`, 12 tâches planifiées de 18:30 à 05:30, ancienne tâche filet supprimée.

## 30/11/2026, nuit n° 2 : tâche N1, contexte des prototypes (Claude Code, Julien absent)
Lecture seule du dépôt `Vitis-Optima` (README, `indus_V2/*.md`, `indus_V3/*.md`, en-têtes de `indus/` et `old/`, git log). Créé `09_HISTORIQUE_PROTOTYPES.md` ; complété `01_PROJET.md` (client, machines V1-V3). Constats : pas de nom de client ; bois de vigne ; poste fille appelé « greffon » ; V3 validée le 04/11/2026 ; EV 1 bobine sur V2 / V3 (bistables prévues sur la machine vision) ; translation manuelle en V3. Points pour 05 listés en fin de 09 ; 2 questions (thème 5 de `QUESTIONS_POUR_JULIEN.md`). Aucune décision.

## 30/11/2026, nuit : travail autonome (Claude Code, Julien absent)
Julien a lancé le prompt de cadrage et est parti jusqu'au lendemain matin. Règles de nuit : pas de question en direct (questions dans `QUESTIONS_POUR_JULIEN.md`), pas de push, pas d'écriture dans TTK ni dans les dossiers de Tesnim. Suivi tâche par tâche : `PLAN_NUIT_2026-11-30.md` ; bilan : `RAPPORT_NUIT_2026-11-30.md`.
- T1 (fait) : prompt enregistré mot pour mot ; plan de nuit écrit ; tâche planifiée filet le 01/12 à 06:30.
- T2-T4 (fait) : lecture de Vitis_vision et de TTK (mémoire, format .xrs, outils, contrôles) ; synthèse dans `07_METHODE_TRAVAIL.md`.
- T5 (fait) : mémoire créée depuis le prompt.
- T6 (fait) : mémoire relue contre les sections 5 à 7 du prompt : tout est repris ; un statut corrigé (BEBL Trappes : [C]).
- T7 (fait) : `schema_elec/` créé ; outils TTK copiés (xrs_gen, xrs_edit, xrs_tool, xrs_chevauchements, xrs_numeros, nomenclature, controles, librairie de secours, générateur d'implantation) ; chemins TTK en dur remplacés ; `VITIS_LIB` / `VITIS_DATE` ; `tout.sh` réécrit pour `vitis_schema.py`. Non repris : `ttk_schema.py`, `d11.py`, scripts de retouche de symboles TTK (ils écrivent dans le dépôt TTK).
- T8 (fait) : modèle `schema_elec/schema/modele/SCHEMA_ELEC_VITIS.xrs` = copie du modèle TTK, seul le titre du folio de garde change (diff : 1 ligne). Logo vide ; adresse du cartouche inchangée (05, C4).
- T9 (fait) : inventaire des symboles dans `02_MATERIEL.md` ; DM860H et borne de terre copiés dans `schema_elec/librairie_winrelais/` ; aucun symbole créé (références inconnues).
- T10 (fait) : plan des folios proposé [H] dans `04_REGLES_DESSIN.md` (base du prompt, section 10.4).
- T11 (fait) : `vitis_schema.py` minimal ; brouillon v0 (garde, sommaire, synoptique) dans `schema_elec/schema/generes/brouillon/` ; `tout.sh` à 0 partout. Corrections d'outils : `xrs_chevauchements.py` accepte un schéma sans numéros de fil ; `saisie.json` de TTK renommée `saisie_TTK_exemple.json`, `saisie.json` Vitis vide créée (sinon le contrôle des bornes listait les bornes de TTK). `CLAUDE.md` racine et `schema_elec/README.md` écrits.
- T12 (fait) : contrôle croisé (TTK intact, fichiers de Tesnim intacts, librairie du PC non modifiée, plan à jour) ; rapport du matin `RAPPORT_NUIT_2026-11-30.md`.

## 30/11/2026 : cadrage de la machine vision 1 (chat Claude)
Cadrage fait par Julien dans un chat Claude, transmis comme prompt à Claude Code (`PROMPT_INITIAL_2026-11-30.md`). Contenu de l'armoire, arrêt d'urgence simplifié (sans réarmement, décision de Julien), départs 48 V / 24 V / 5 V, voyants, machine (2 pas-à-pas, EV bistables), organisation de la mémoire et du dépôt. Décisions : `DECISIONS.md`, 30/11.
