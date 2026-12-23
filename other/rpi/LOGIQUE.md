# Logique du programme de la RPi 5 (machine vision 1)

Écrit le 10/12/2026 (tâche de nuit N1, sans Julien). **Mis à jour le 15/12/2026** : depuis le 14/12, le réseau et le service d'ordres sont le fichier de Tesnim (`machine/vitis_machine/protocole/rpi_serveur_julien.py`) ; les § 1 et 2 décrivent l'architecture actuelle. Les § 3 et suivants (états, translation, sécurités) restent la logique de référence, mise en œuvre dans `axes.py` (essais) et dans `materiel_tesnim.py` / `reglages_tesnim.py` (programme).
Interface avec le PC : `PROTOCOLE.md` (référence). Réglages : `vitis_rpi/config.py`. Exigences : `memoire/EXIGENCES.md`.
Inspiration (sans copie) : `Vitis-Optima/indus_V3/LOGIQUE.md`. Statuts : [D] décision de Julien, [H] choix de l'assistant.

## 1. En une page
- La RPi exécute des **ordres** du PC (0 à 10, `PROTOCOLE.md` § 5). Le PC mène le cycle [D 10/12].
- Trois couches : transport et service d'ordres = **fichier de Tesnim** (`Serveur`, `Service`, `machine/vitis_machine/protocole/rpi_serveur_julien.py`), entouré par `reglages_tesnim.py` (réglages de `config.py`, contournements, origine en 2 passes, règles des EV) ; pilotage technique = `materiel_tesnim.py` (ses 7 fonctions) sur `materiel`, `impulsions`. Lancement et arrêt sûr : `main.py`. L'ancien exécuteur / serveur / actionneurs est dans `rpi/old/`.
- Un seul processus, des fils, des files `queue.Queue` (`PROTOCOLE.md` § 12).
- Matériel : translation sur le driver 2 (vis : pas 2 mm, avance 8 mm par tour [H] ; 3 galets), rotation sur le driver 1 (sans capteur, infinie), EV mandrin et coupe (1 bobine), contact de KM1 (optionnel, pas câblé au 10/12).
- **Pas de butée mécanique après les fins de course** [D 09/12] : la translation est l'axe dangereux. Tout ce document en découle.

## 2. Fils et files
| Fil | Rôle | Échange |
|---|---|---|
| principal (`main`) | démarrage, mise en sécurité finale (`finally`) | lance et arrête les autres |
| serveur de Tesnim (`serveur-tesnim`) | lit les lignes, `HELLO` / `PONG`, chien de garde, réponses et `EVT` ; son `Service` traite un ordre à la fois (vérifie, `ACK`, exécute, `DONE` / `ERR`) | `ETAT` et `ARRET` traités tout de suite (§ 6) |
| entrées | lit les MCP à 1 kHz (V3 l. 471), anti-rebond, détecte les changements, puissance (KM1), relecture des MCP ; pose le drapeau d'arrêt sur coupure de puissance et sur E30. [H, N6] L'arrêt sur fin de course pendant un mouvement est fait par `axes.py` (lectures brutes, § 5.3) | drapeau d'arrêt ; `EVT CAPTEUR` / `PUISSANCE` ; défauts E12, E22 (deux fins de course au repos), E30 |
| impulsions | un fil par mouvement : pas sur PUL, rampe, budget de pas | drapeau d'arrêt ; compteur de pas lu sous verrou |

Règles : aucune variable partagée sans verrou ; l'état de la machine (position, défauts, mode) n'est modifié que par l'exécuteur, sauf le **drapeau d'arrêt** (posé par n'importe quel fil, lu par le fil d'impulsions à chaque pas).

## 3. États
`mode` (`PROTOCOLE.md` § 7) :
```
DEMARRAGE ──(matériel prêt)──▶ PRET ──(ordre accepté)──▶ OCCUPE ──(fin)──▶ PRET
                                 ▲                          │
                                 │                          ▼ (défaut)
                                 └──── ACQUITTER (9) ─── DEFAUT
```
- `DEMARRAGE` : config vérifiée, matériel ouvert, sorties sûres, état relu (§ 4). Aucun ordre de mouvement. Passe à `PRET` dès que le serveur écoute.
- `PRET` : aucun ordre en cours, aucun défaut.
- `OCCUPE` : un ordre en cours. Tout autre ordre → `E04`, sauf 0 et 8.
- `DEFAUT` : au moins un défaut actif. Tout ordre → `E14`, sauf 0, 8, 9.

Informations portées à part : `origine_faite`, `position_douteuse`, `puissance` (`true` / `false` / `null`), `mandrin`, `lame`, `angle_deg`.
- `origine_faite` passe à `false` : au démarrage, à une coupure de puissance, à un défaut de translation (E20, E21, E22, E30 pendant une translation), si `position_douteuse`.
- `position_douteuse` passe à `true` : mêmes cas ; repasse à `false` à la fin d'une origine réussie.

## 4. Position mémorisée (`donnees/etat.json`)
[D 09/12] Avant chaque mouvement, la RPi enregistre la position connue et la destination ; au démarrage elle les relit.
- Contenu : `position_mm`, `destination_mm`, `origine_faite`, `en_mouvement`, `angle_deg`, `heure`.
- Écriture **atomique** : fichier temporaire, `fsync`, `os.replace` [H, E25].
- Quand : avant le premier pas (`en_mouvement: true`, destination), à la fin (`en_mouvement: false`, position atteinte), à chaque défaut. Jamais pendant le mouvement (une écriture sur carte SD peut bloquer, V3 l. 516-518).
- Au démarrage : `origine_faite` est **toujours** `false` (le chariot a pu être poussé à la main). L'état relu est une **indication** [H] :
  - fiable si `en_mouvement` est `false` : la prise d'origine peut aller vite jusqu'à `position − MARGE_ORIGINE_RAPIDE_MM`, puis lentement ;
  - sinon (coupure en mouvement, fichier absent ou illisible) : position dans l'intervalle [position, destination] ou inconnue → prise d'origine **lente** tout du long.
- La rotation n'a pas d'angle absolu : `angle_deg` relu n'est qu'informatif ; il est remis à 0 au démarrage [H] (`PROTOCOLE.md` § 3).

## 5. Séquences des ordres
Règles communes :
1. Vérifier format, paramètres, bornes, conditions **avant** `ACK` (`PROTOCOLE.md` § 6.2). Refus = `ERR` sans `ACK`, rien ne bouge.
2. Enregistrer l'ordre en base (paramètres, heure, position, capteurs).
3. `ACK` avec les paramètres réellement utilisés et `duree_max_s` = durée calculée × `DUREE_MAX_FACTEUR` + `DUREE_MAX_MARGE_S` [H].
4. Exécuter. Pendant un mouvement : `EVT PROGRESSION` toutes les 0,5 s.
5. `DONE` (après la stabilisation) ou `ERR`. Enregistrer la fin en base.

Conditions de mouvement communes : pas de défaut, pas d'ordre en cours, puissance `true` ou `null` (contact absent), l'autre axe à l'arrêt (jamais translation et rotation ensemble [D]).

### 5.1 Ordre 0 `ETAT`
Toujours accepté, même `OCCUPE` ou `DEFAUT`. Répond tout de suite par `DONE` avec l'état complet (`PROTOCOLE.md` § 7). Ne touche pas l'ordre en cours.

### 5.2 Ordre 1 `ORIGINE`
Repère : 0 = fin de course d'origine, positif vers le fin de course de fin (`PROTOCOLE.md` § 3).
1. Moteurs excités s'ils étaient libres (attente `MOTEUR_ENA_AVANT_DIR_S`).
2. Lecture des capteurs : les deux fins de course actionnés → `E22`.
3. **Déjà sur l'origine** : dégagement lent vers + jusqu'au relâchement ; galet encore actionné après `DEGAGEMENT_MAX_MM` → `E22` (moteur qui ne tourne pas, ou capteur collé). Puis recul de `RECUL_ORIGINE_MM`.
4. **Passe rapide** vers − à `VITESSE_ORIGINE_RAPIDE_MM_S` si l'état relu est fiable (§ 4), jusqu'à `position − MARGE_ORIGINE_RAPIDE_MM`, puis vitesse lente ; sinon lente dès le départ. Arrêt dès que l'origine est vue.
   Budget dur : `COURSE_MAX_RECHERCHE_MM`. Épuisé → `E21`. Fin de course de **fin** vu pendant la recherche → arrêt, `E22` (sens inversé ou capteurs inversés).
   Chariot déjà sur le galet de **fin** au départ (après un `E20`) : toléré tant qu'il se relâche dans `DEGAGEMENT_MAX_MM` (sinon `E22`) ; vu à nouveau ensuite → `E22` [H, N5]. L'origine est le seul moyen de dégager le chariot après un `E20`.
5. **Recul** lent vers + : relâchement puis `RECUL_ORIGINE_MM` comptés depuis le relâchement (leçon de la V3 : `LOGIQUE.md` V3 § 3.1). Galet encore actionné après `DEGAGEMENT_MAX_MM` → `E22`.
6. **Passe lente** vers − à `VITESSE_ORIGINE_LENTE_MM_S`. Budget : `RECUL_ORIGINE_MM + TOLERANCE_CONFIRMATION_ORIGINE_MM`, sinon `E21`. **Cet arrêt lent fixe la position 0.**
7. Dégagement : aller à `MARGE_LIMITE_LOGICIELLE_MM` (dans la course autorisée), arrivée dans le sens d'approche (§ 5.3).
8. `origine_faite: true`, `position_douteuse: false`, état enregistré. `DONE` : `position_mm`, `course_mm` (= `COURSE_NOMINALE_MM`, `null` si inconnue).

Le capteur intermédiaire, s'il change d'état pendant la recherche, est seulement journalisé (position pas encore connue).

### 5.3 Ordres 2 `TRANSLATION_ABS` et 3 `TRANSLATION_REL`
Conditions en plus : `origine_faite` (sinon `E10`) ; course connue et cible dans [`MARGE_LIMITE_LOGICIELLE_MM`, `course − MARGE`] (sinon `E11`) ; vitesse dans ]0, plafond]. Pour l'ordre 3, cible = position + `distance_mm`.
1. Enregistrer position et destination (§ 4).
2. **Approche dans un seul sens** (jeu de la vis, `PROTOCOLE.md` § 5) : si la cible est atteinte dans le sens contraire de `SENS_APPROCHE`, aller d'abord à `cible − SENS_APPROCHE × DEPASSEMENT_APPROCHE_MM`, puis revenir sur la cible. Le point intermédiaire reste dans la course (vérifié par `verifier_config`).
3. Mouvement : rampe en S, palier, rampe de descente, arrêt sur le compte de pas. Budget de pas = distance exacte (borne dure dans le fil d'impulsions).
4. Surveillance, à chaque lecture (`FREQUENCE_LECTURE_ENTREES_HZ`) ; [H, N5] faite dans `axes.py` par le fil qui a lancé le mouvement (l'exécuteur), la lecture des galets étant une fonction injectable (lecture directe des MCP, ou fil des entrées de `actionneurs.py`) :
   - fin de course dans le sens du mouvement actionné (`CAPTEUR_LECTURES_ARRET` lectures brutes) → arrêt immédiat, `E20`, défaut, position douteuse ;
   - les deux fins de course actionnés → `E22` ;
   - capteur intermédiaire qui change loin de `POSITION_INTERMEDIAIRE_MM` (± tolérance, si connue) → arrêt, `E22`, position douteuse ;
   - puissance perdue → arrêt, `E12` (§ 7).
5. Attente `stabilisation_s`, état enregistré, `DONE` : `position_mm`, `pas`.

Un fin de course déjà actionné dans le sens **opposé** au mouvement n'empêche pas le mouvement (on s'en éloigne).

### 5.4 Ordre 4 `ROTATION_REL`
`angle_deg` non nul, |angle| ≤ `ANGLE_MAX_PAR_ORDRE_DEG` [H]. Pas d'origine ni de capteur. Rampe en S (V3 l. 353-360), arrêt sur le compte de pas, stabilisation. `angle_deg` cumulé, enregistré. `DONE` : `angle_deg`.

### 5.5 Ordres 5 `MANDRIN_SERRER` et 6 `MANDRIN_DESSERRER`
Axes à l'arrêt. 5 demande la puissance (6 non : desserrer est le sens sûr). Relais du mandrin à 1 (serrer) ou 0, `mandrin: inconnu` pendant `duree_s` (défaut `TEMPS_MANOEUVRE_MANDRIN_S`), puis `serre` / `desserre`. Pas de capteur de mandrin : l'état est celui commandé.

### 5.6 Ordre 7 `COUPE`
Conditions : puissance, mandrin `serre` (sinon `E13`), axes à l'arrêt. Séquence de la V3 (l. 442-445) : attente `attente_avant_s`, relais de coupe à 1 (`lame: basse`) pendant `duree_coupe_s`, relais à 0, attente `attente_apres_s`, `lame: haute`. Un `ARRET` ou une perte de liaison pendant la coupe remet le relais de coupe à 0 tout de suite.

### 5.7 Ordre 8 `ARRET`
Toujours accepté. Pose le drapeau d'arrêt : les impulsions s'arrêtent au pas suivant (méthode « fil ») ou à la fin du palier en cours et de celui mis en file derrière lui, au plus 0,1 s (méthode « train », celle du programme depuis le 14/12 : 2 × `DUREE_SEGMENT_TRAIN_S`), la coupe remet sa lame en haut. L'ordre en cours finit en `ERR E23`, l'`ARRET` lui-même en `DONE`. **Électrovannes inchangées** (le mandrin reste serré, `PROTOCOLE.md` § 5). Pas de défaut ; une translation arrêtée garde sa position (pas comptés), pas douteuse.
Arrêt d'un mouvement : immédiat, sans rampe de descente [H] (V3 l. 349-350 : à ces vitesses le pas-à-pas s'arrête sans perdre de pas). À vérifier au banc (essai_03, distance d'arrêt).

### 5.8 Ordre 9 `ACQUITTER`
Chaque défaut a une cause vérifiable (§ 7). Si une cause est toujours là (puissance absente, deux fins de course actionnés, bus I2C en panne…) → `ERR` avec cette cause, défauts gardés. Sinon défauts effacés, `mode: PRET`. `origine_faite` reste `false` si elle l'était : l'ordre 1 est à refaire.

### 5.9 Ordre 10 `ZERO_ROTATION`
Axes à l'arrêt. `angle_deg = 0`.

## 6. Ordres reçus pendant un autre
- `ETAT` (0) : répondu tout de suite.
- `ARRET` (8) : traité tout de suite, par le fil réseau qui pose le drapeau, sans attendre l'exécuteur.
- Autres : `E04`.
- `id` déjà reçu dans la session : réponse finale enregistrée renvoyée, ou `ACK` si en cours. Jamais refait (`PROTOCOLE.md` § 6.3). Les `id` et réponses sont gardés en base par session.

## 7. Défauts et sécurités
Réaction commune à un défaut : drapeau d'arrêt, attente de la fin du fil d'impulsions (≤ `ARRET_THREAD_MAX_S`), `mode: DEFAUT`, `EVT DEFAUT`, état enregistré, journal (code, position, capteurs, pas). Moteurs **excités** (`MOTEURS_EXCITES_EN_DEFAUT`, comme la V3). Électrovannes : voir le tableau.

| Code | Détection | EV | Origine perdue | Cause à vérifier pour `ACQUITTER` |
|---|---|---|---|---|
| E12 | contact de KM1 ouvert | coupées par l'AU lui-même ; relais mis à 0 [H] | oui | puissance revenue |
| E20 | fin de course atteint pendant une translation (hors origine) | inchangées | oui | aucune (le dégagement se fait par l'origine) |
| E21 | origine non vue dans le budget | inchangées | oui | aucune |
| E22 | deux fins de course ensemble ; galet qui ne se relâche pas ; intermédiaire au mauvais endroit ; fin vu pendant l'origine | inchangées | oui | plus deux fins de course ensemble |
| E24 | plus de message du PC depuis `CHIEN_DE_GARDE_S` | inchangées (mandrin serré, `PROTOCOLE.md` § 4.5) ; coupe en cours : lame remontée | non [H] (arrêt propre, pas comptés) | liaison rétablie (`HELLO`) |
| E25 | ordre plus long que `duree_max_s` | inchangées | oui si translation | aucune |
| E30 | erreur I2C après `I2C_RETRIES`, MCP déconfiguré deux fois de suite (V3 l. 98-102) | relais à 0 si le bus répond | oui | bus relu sans erreur |
| E31 | exception du programme | relais à 0 | oui | aucune |

Pour E24 [H] : une translation arrêtée par le chien de garde garde sa position comptée (arrêt propre, comme `ARRET`) ; l'origine n'est pas perdue. Choix à confirmer au banc.

Sécurités permanentes (pas des ordres) :
- **Sorties sûres** à toute sortie du programme (`finally`, SIGTERM, SIGHUP, Ctrl+C) : PUL à 0, ENA = libre sur les 8 drivers, relais à 0, GPIO 16 / 20 / 26 à 0. Chemin d'arrêt **unique** (comme la V3, `memoire/10`).
- Au démarrage, avant tout : ENA = 1 sur les 8 drivers (ils sont excités par la pull-down tant que Python ne tourne pas, V3 l. 255-257), relais à 0.
- Refus de démarrer si `vitis-optima.service` (V3) ou un autre `vitis-rpi` tourne : deux programmes sur le même PCB = danger [D 10/12].
- Budget de pas dans le fil d'impulsions : un mouvement ne peut pas dépasser sa distance, même si le reste du programme est figé.
- Limites logicielles, en plus des fins de course. La distance d'arrêt réelle se mesure à l'essai 3 et doit rester sous `MARGE_LIMITE_LOGICIELLE_MM`.
- **Aucun code reçu n'est exécuté** : seuls les ordres de `PROTOCOLE.md` sont reconnus ; les paramètres sont des nombres vérifiés.

### 7.1 Puissance (contact de KM1)
- `KM1_CONTACT_PRESENT = False` (10/12) : `puissance: null`. La RPi ne voit pas l'AU : après un AU, elle peut croire sa position bonne alors que le moteur a perdu son couple. Écrit au journal à chaque démarrage (risque `memoire/05` D1). Parade du PC : refaire l'origine après tout AU.
- Contact présent : ouverture → arrêt, relais à 0, `EVT PUISSANCE`, `E12`, origine perdue, `mandrin: desserre`, `lame: haute`. Retour → `EVT PUISSANCE` ; le défaut reste jusqu'à `ACQUITTER`, puis ordre 1.
- [H] Moteurs gardés excités (ENA) pendant la coupure : sans 48 V, sans effet ; au retour, ils retrouvent leur couple tout de suite.

### 7.2 Polarité des capteurs
Réglée par capteur (`contact` : `NO` ou `NF`, pull-up). NO : actionné = 0, fil coupé = jamais vu (repli : budget de pas, limites logicielles). NF : actionné = 1, fil coupé = vu actionné = arrêt (plus sûr pour les fins de course, `memoire/QUESTIONS.md` q. 1). Défaut [H] : NO, comme le câblage de la V3. À relever par `essai_02`.

## 8. Démarrage
1. `verifier_config()` ; erreur → code de sortie 2 (pas de relance par systemd, comme la V3).
2. Autre programme sur le PCB ? → code 3.
3. Journal ; liste « à vérifier au banc » (`config.resume_a_verifier()`).
4. Ouverture du matériel (réel ou simulation) ; sorties sûres ; configuration des MCP relue.
5. Base ouverte ; état relu (§ 4) ; `origine_faite: false`.
6. Heure : NTP si disponible, sinon heure du PC au `HELLO` ; écart enregistré [D 10/12].
7. Fils lancés (entrées, exécuteur, réseau) ; `mode: PRET`.
8. Moteurs **libres** jusqu'au premier ordre de mouvement [H] (1 ou 4), puis excités jusqu'à l'arrêt du programme.

## 9. Brochage relevé au banc le 14/12 (config.py)
| Fonction | Entrée / sortie | Source |
|---|---|---|
| PUL translation / rotation | GPIO 27 (driver 2) / GPIO 17 (driver 1) | essai 2, 14/12 ; V3 l. 134-135 |
| DIR translation / rotation | 0x25 GPA6 / GPA7 | V3 l. 245, 247 |
| ENA translation / rotation | 0x25 GPB1 / GPB0 (1 = libre) | V3 l. 246, 248, 253-254 |
| Fin de course origine | 0x26 GPB3, NF | essai 2, 14/12 |
| Capteur intermédiaire | 0x26 GPB4, NF | essai 2, 14/12 |
| Fin de course fin | 0x26 GPB2, NF | essai 2, 14/12 |
| Contact de KM1 (pas câblé) | 0x26 GPB1 [H] | GPB3 pris par l'origine |
| EV coupe / mandrin | 0x24 GPA2 / GPA3 (activé = lame basse / serré) | essai 2, 14/12 |

Le reste du PCB (drivers 3 à 8, relais GPA4 à GPA7, autres entrées) est inutilisé.

## 10. Ce qui reste à mesurer
Liste à jour : `config.A_VERIFIER`. Principaux : sens des moteurs, fréquence maximale des impulsions (essai 1), course, position du capteur intermédiaire, jeu de la vis, distance d'arrêt, temps des EV.
