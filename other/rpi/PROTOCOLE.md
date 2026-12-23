# Protocole RPi ↔ PC vision : version 1 (10/12/2026)

Échange des ordres entre le PC vision (programme de Tesnim, **maître**) et la Raspberry Pi 5 (programme `rpi/`, écrit par Julien, repris par Tesnim le 15/12/2026, **esclave**).
Statut : **v1 validée par Julien le 10/12/2026**, transmise à Tesnim. Points marqués [H] : choix proposés, ajustables après les essais. Toute modification après le 14/12/2026 garde la compatibilité (champs ajoutés, jamais retirés) ou change le numéro de version.
Décisions de fond : `memoire/DECISIONS.md` (09-10/12/2026). Logique interne de la RPi : `rpi/LOGIQUE.md` (à écrire).

## 1. Principes
1. Le PC décide **quoi** faire (cycle, positions, angles, moment de la coupe). La RPi décide **comment** le faire sans casser la machine.
2. Un ordre = un **numéro** + des **paramètres**. La RPi répond `ACK` (accepté) puis `DONE` (fini) ou `ERR` (refusé ou échoué).
3. **Un seul ordre à la fois.** Translation et rotation ne bougent jamais ensemble.
4. La RPi **refuse** tout ordre interdit (hors course, coupe mandrin ouvert, puissance absente…), quoi que dise le PC.
5. La RPi **n'exécute jamais de code** reçu du PC. Seulement les ordres de ce document.
6. La RPi envoie d'elle-même les **événements** : défaut, capteur qui change, puissance coupée ou revenue.
7. La RPi **enregistre tout** (ordres, paramètres, heures, positions, capteurs) dans sa base. Le PC n'a pas à le faire pour elle.

## 2. Transport
| Point | Valeur | Statut |
|---|---|---|
| Liaison | câble Ethernet direct PC ↔ RPi, sans switch | [D] |
| Adresses | PC 192.168.10.1, RPi 192.168.10.2 (déjà utilisées par Tesnim, `connection/test_msg/`) | [C] essais de Tesnim |
| Port | TCP 5005, RPi serveur, PC client | [C] essais de Tesnim |
| Écoute | sur l'adresse Ethernet seulement (pas le Wi-Fi ou Internet de la RPi) | [H] |
| Clients | un seul à la fois ; une 2e connexion est refusée tant que la 1re vit | [H] |
| Format | un objet **JSON** par ligne, UTF-8, terminé par `\n`, 64 Kio au plus | [H] |

## 3. Unités et repères
| Grandeur | Unité | Repère |
|---|---|---|
| Position de translation | mm | **0 = fin de course d'origine** (lequel : à fixer au banc le 11/12). Positif vers l'autre fin de course. |
| Angle de rotation | degrés | Angle cumulé (peut dépasser 360°), 0 à la mise sous tension ou par l'ordre 10. Sens positif : à fixer au banc. Pas d'angle absolu (aucun capteur, [D] 09/12). |
| Vitesses | mm/s, °/s | |
| Durées | s (nombre décimal) | |
| Heures | ISO 8601 avec fuseau, ex. `2026-12-14T09:30:12.123+01:00` | |

La RPi ne connaît **ni les caméras ni la lame** : elle ne parle qu'en mm dans son repère. Le report caméra ↔ translation est fait côté PC (Tesnim, [D] 09/12). Les positions de la caméra 1, de la lame et de la caméra 2 dans le repère de la RPi sont à mesurer au banc et à donner au PC.

## 4. Messages
### 4.1 Ouverture : `HELLO`
Le PC envoie d'abord, à chaque connexion :
```json
{"type": "HELLO", "version": 1, "session": "2026-12-14T09:30:00+01:00", "heure_pc": "2026-12-14T09:30:00.120+01:00"}
```
La RPi répond :
```json
{"type": "HELLO", "version": 1, "heure_rpi": "2026-12-14T09:30:00.180+01:00", "etat": { ... }}
```
- Tant que le `HELLO` n'est pas fait, tout ordre reçoit `ERR` code `E05`.
- Version différente : `ERR` code `E06`, puis la RPi ferme la connexion.
- `session` : texte choisi par le PC, le même tant que son programme tourne. Il sert à reconnaître un ordre renvoyé après une reconnexion (§ 6.3).
- `heure_pc` : si la RPi n'a pas l'heure d'Internet, elle prend celle du PC ; elle enregistre l'écart dans tous les cas.

### 4.2 Ordre : PC → RPi
```json
{"type": "ORDRE", "id": 17, "ordre": 2, "params": {"position_mm": 120.0, "vitesse_mm_s": 1.0}}
```
- `id` : entier choisi par le PC, **unique dans la session**, croissant.
- `ordre` : numéro du § 5.
- `params` : paramètres du § 5. Un paramètre absent prend la valeur par défaut de la RPi (fichier `config.py`), renvoyée dans `ACK`.

### 4.3 Réponses : RPi → PC
Ordre accepté, envoyé avant tout mouvement :
```json
{"type": "ACK", "id": 17, "ordre": 2, "params": {"position_mm": 120.0, "vitesse_mm_s": 1.0, "stabilisation_s": 0.3}, "duree_max_s": 140.0}
```
- `params` : les valeurs **réellement utilisées** (avec les valeurs par défaut).
- `duree_max_s` : au-delà, le PC peut considérer la RPi comme bloquée (elle-même se met en défaut avant).

Ordre fini :
```json
{"type": "DONE", "id": 17, "ordre": 2, "debut": "...", "fin": "...", "duree_s": 120.4, "resultat": {"position_mm": 120.0}, "etat": { ... }}
```
Ordre refusé (sans `ACK` avant) ou échoué (après `ACK`) :
```json
{"type": "ERR", "id": 17, "ordre": 2, "code": "E11", "texte": "position 512.0 mm hors course (0 à 380.2 mm)", "etat": { ... }}
```
Chaque ordre reçoit **exactement une** réponse finale : `DONE` ou `ERR`.
Ordres 0 (`ETAT`) et 8 (`ARRET`) : réponse immédiate, `DONE` **sans `ACK`** avant (précision du 14/12/2026, conforme au code ; le client `rpi/client_pc/vitis_client.py` le gère).

### 4.4 Événements : RPi → PC, à tout moment
```json
{"type": "EVT", "code": "CAPTEUR", "heure": "...", "detail": {"capteur": "intermediaire", "actionne": true}, "etat": { ... }}
```
| Code | Quand |
|---|---|
| `CAPTEUR` | un capteur change d'état |
| `DEFAUT` | un défaut apparaît (code d'erreur dans `detail`) |
| `PUISSANCE` | la puissance (48 V / 24 V, contact de l'AU) est coupée ou revient |
| `PROGRESSION` | pendant un mouvement, toutes les 0,5 s [H] : position ou angle courant |

Les événements arrivent **entre** les réponses : le PC doit lire la connexion dans un fil séparé et trier par `type` et `id`.

### 4.5 Vie de la liaison
- Le PC envoie `{"type": "PING"}` toutes les 1 s [H] s'il n'a rien d'autre à envoyer. La RPi répond `{"type": "PONG", "heure_rpi": "..."}`.
- Sans aucun message du PC pendant 3 s [H] : la RPi arrête le mouvement en cours, se met en défaut `E24`. Les électrovannes ne changent pas (le mandrin reste serré).

## 5. Ordres
Valeurs par défaut, bornes et vitesses : dans `config.py` de la RPi, **à régler au banc**. Aucune valeur physique n'est fixée ici.

| N° | Nom | Paramètres (unité ; obligatoire *) | Conditions (sinon `ERR`) | `resultat` dans `DONE` |
|---|---|---|---|---|
| 0 | `ETAT` | aucun | toujours accepté, même occupé ou en défaut | état complet (§ 7) |
| 1 | `ORIGINE` | `vitesse_mm_s` | puissance présente ; pas de défaut | `position_mm` = 0, `course_mm` mesurée si connue |
| 2 | `TRANSLATION_ABS` | `position_mm`* ; `vitesse_mm_s` ; `stabilisation_s` | origine faite ; puissance ; position dans la course autorisée | `position_mm` atteinte, `pas` |
| 3 | `TRANSLATION_REL` | `distance_mm`* (signé) ; `vitesse_mm_s` ; `stabilisation_s` | comme 2 | comme 2 |
| 4 | `ROTATION_REL` | `angle_deg`* (signé) ; `vitesse_deg_s` ; `stabilisation_s` | puissance ; pas de défaut | `angle_deg` cumulé |
| 5 | `MANDRIN_SERRER` | `duree_s` (temps de manœuvre) | puissance ; axes arrêtés | `mandrin` = `serre` |
| 6 | `MANDRIN_DESSERRER` | `duree_s` | axes arrêtés | `mandrin` = `desserre` |
| 7 | `COUPE` | `attente_avant_s` ; `duree_coupe_s` ; `attente_apres_s` | puissance ; mandrin serré ; axes arrêtés ; chariot entre le capteur intermédiaire et le galet de coupe, ou sur ce galet (D Julien 15/12) | `lame` = `haute` |
| 8 | `ARRET` | aucun | **toujours accepté** | l'ordre en cours finit en `ERR` `E23` ; électrovannes inchangées |
| 9 | `ACQUITTER` | aucun | causes du défaut disparues (sinon `ERR` avec la cause) | défauts effacés ; l'origine peut rester à refaire |
| 10 | `ZERO_ROTATION` | aucun | axes arrêtés | `angle_deg` = 0 |

- `stabilisation_s` : attente après l'arrêt du moteur, avant `DONE`. Quand le PC reçoit `DONE`, la branche est **immobile** (la vision moyenne des images sur une branche immobile).
- Translation : la RPi arrive toujours sur la cible **dans le même sens** (rattrapage du jeu de la vis trapézoïdale) : elle peut dépasser un peu puis revenir. Invisible pour le PC.
- Analyse sur 260° : le PC envoie une suite d'ordres 4 (ex. 26 × 10°) et prend ses images après chaque `DONE`. Une rotation continue avec angle diffusé n'est **pas** dans la v1 (§ 9).

## 6. Règles
### 6.1 Un ordre à la fois
Pendant un ordre, tout autre ordre reçoit `ERR` `E04`, **sauf** 0 (`ETAT`) et 8 (`ARRET`).

### 6.2 Vérification avant mouvement
Format, numéro, paramètres (présence, type, bornes) et conditions sont vérifiés **avant** `ACK`. Un ordre refusé ne fait rien bouger.

### 6.3 Ordre renvoyé
Si le PC renvoie un `id` déjà reçu dans la même `session` (ex. après une reconnexion), la RPi **ne le refait pas** : elle renvoie la réponse finale enregistrée, ou `ACK` s'il est encore en cours. Une coupe ou une translation ne peut donc pas être faite deux fois par erreur.

### 6.4 Défaut
En défaut, la RPi refuse tout sauf 0, 8, 9 (`ERR` `E14`). Le PC lit le code, corrige la cause, envoie 9, et l'ordre 1 si l'origine est perdue.

### 6.5 Puissance coupée (AU)
Contact auxiliaire de l'AU ouvert : mouvement arrêté, événement `PUISSANCE`, défaut `E12`. Les moteurs perdent leur couple : la position de translation devient **douteuse**, l'origine est à refaire. Les électrovannes (1 bobine, [D] 09/12) perdent leur 24 V : **mandrin desserré, lame haute** (la branche peut tomber). Au retour : 9 puis 1.
Le contact auxiliaire n'est **pas encore câblé** (10/12) ; il est prévu sur une entrée libre des anciennes butées de la V3. Tant qu'il ne l'est pas, `puissance` vaut `null` (inconnue) : la RPi ne voit pas l'AU, ce qui est consigné comme risque (`memoire/05` D1).

### 6.6 Démarrage de la RPi
La RPi relit sa dernière position enregistrée et la destination de l'ordre en cours au moment de l'arrêt. L'état dit `origine_faite: false` tant que l'ordre 1 n'est pas fait : aucune translation absolue avant. La position enregistrée sert à choisir le sens et la vitesse de la prise d'origine, pas à repartir sans elle.

## 7. État
```json
{
  "mode": "PRET",
  "puissance": true,
  "origine_faite": true,
  "position_mm": 120.0,
  "position_douteuse": false,
  "course_mm": 380.2,
  "angle_deg": 270.0,
  "mandrin": "serre",
  "lame": "haute",
  "capteurs": {"fdc_origine": false, "fdc_fin": false, "intermediaire": true},   // fdc_fin = galet de COUPE (renommé côté RPi le 15/12, nom gardé dans le protocole v1)
  "ordre_en_cours": null,
  "defauts": [],
  "heure_rpi": "...",
  "heure_source": "internet"
}
```
| Champ | Valeurs |
|---|---|
| `mode` | `DEMARRAGE`, `PRET`, `OCCUPE`, `DEFAUT` |
| `mandrin` | `serre`, `desserre`, `inconnu` |
| `lame` | `haute`, `basse` |
| `capteurs` | `true` = galet actionné |
| `ordre_en_cours` | `null` ou `{"id": 17, "ordre": 2, "debut": "..."}` |
| `puissance` | `true`, `false`, `null` (contact de l'AU non câblé) |
| `heure_source` | `internet`, `pc`, `aucune` |

## 8. Codes d'erreur
| Code | Nom | Cause |
|---|---|---|
| E01 | FORMAT | ligne illisible, JSON invalide, trop longue |
| E02 | ORDRE_INCONNU | numéro absent du § 5 |
| E03 | PARAMETRE | paramètre manquant, de mauvais type, hors bornes ou inconnu |
| E04 | OCCUPE | un ordre est en cours |
| E05 | PAS_DE_HELLO | ordre avant `HELLO` |
| E06 | VERSION | version de protocole différente |
| E10 | ORIGINE_A_FAIRE | translation absolue sans origine |
| E11 | HORS_COURSE | cible en dehors de la course autorisée |
| E12 | PUISSANCE_ABSENTE | contact de l'AU ouvert |
| E13 | MANDRIN_DESSERRE | coupe demandée mandrin desserré |
| E14 | EN_DEFAUT | ordre refusé tant que le défaut n'est pas acquitté |
| E15 | HORS_ZONE_COUPE | coupe demandée hors de la zone : avant le capteur intermédiaire, ou position inconnue (ajouté le 15/12, D Julien) |
| E20 | FIN_DE_COURSE | fin de course atteint pendant un mouvement (hors prise d'origine) |
| E21 | ORIGINE_NON_TROUVEE | fin de course d'origine non vu sur la course maximale |
| E22 | CAPTEURS_INCOHERENTS | deux fins de course actionnés ensemble, ou capteur intermédiaire vu au mauvais endroit |
| E23 | ARRETE | ordre interrompu par l'ordre 8 |
| E24 | LIAISON_PERDUE | plus de message du PC depuis 3 s [H] |
| E25 | DUREE_DEPASSEE | ordre plus long que `duree_max_s` |
| E30 | MATERIEL | bus I2C, carte d'entrées-sorties |
| E31 | INTERNE | erreur du programme de la RPi (journal à lire) |

## 9. Limites de la v1 (connues, acceptées pour le 14/12)
- **Pas de synchronisation fine** image ↔ mouvement : TCP sous Linux n'est pas temps réel. La vision prend ses images après `DONE` (branche immobile). Pas de rotation continue avec angle diffusé.
- **Pas d'angle absolu** de rotation : le PC retrouve le meilleur angle par la vision à chaque branche.
- **Vitesse de translation** : plafond provisoire de 8 000 pas/s, soit 10 mm/s avec 8 mm par tour (15/12) ; à confirmer par l'essai 1.
- **Pas de cycle complet dans la RPi** : le cycle est dans le programme du PC.
- **Un seul client** : l'IHM, un script d'essai et le programme du cycle ne peuvent pas parler à la RPi en même temps.

## 10. Ce que le programme du PC doit faire
1. Ouvrir la connexion, envoyer `HELLO`, lire l'état.
2. Lire la connexion dans un fil séparé ; ranger les réponses par `id` ; traiter les `EVT` à part.
3. Envoyer `PING` toutes les secondes quand il n'envoie rien d'autre.
4. Attendre `DONE` ou `ERR` avant l'ordre suivant ; temps limite = `duree_max_s` de l'`ACK`.
5. Ne jamais réutiliser un `id` pour un autre ordre dans la même session.
6. Après une coupure de liaison : se reconnecter, `HELLO` (même `session`), `ETAT`, puis décider.
Un module client Python prêt à l'emploi sera fourni dans `rpi/client_pc/` (à copier ou importer côté PC), avec un simulateur de la RPi pour essayer sans la machine.

## 11. Exemple : un cycle (résumé de Julien, 10/12)
| Étape | Ordre(s) |
|---|---|
| Branche posée, mandrin serré | 5 |
| Placer la branche sous la caméra 1 (critère de la vision) | 2 ou 3, une ou plusieurs fois |
| Analyse en rotation | 4 répété (ex. 10° par 10°), images après chaque `DONE` |
| Aller à la zone de coupe | 2 |
| Coupe | 7 |
| Analyse caméra 2 (face coupée) | 2 si la face doit être amenée devant la caméra 2 |
| Retour et libération | 2, puis 6 |

## 12. Architecture et intégration (à lire par Tesnim avant de coder)
Principe de Julien (10/12) : **la RPi fournit des outils fiables, le PC décide**. La logique des ordres (le cycle) est chez Tesnim. La RPi sépare nettement :
| Couche RPi | Rôle | Change si… |
|---|---|---|
| Pilotage technique | moteurs, impulsions, capteurs, électrovannes, sécurités matérielles | le matériel change |
| Service d'ordres | ordres 0 à 10 : vérifications, un ordre à la fois, enregistrement en base | on ajoute un ordre |
| Transport | TCP, JSON, `HELLO`, `PING` | on change de liaison |
Chaque couche se teste seule (tests unitaires sur faux matériel).

### Côté RPi (un seul programme)
- **Un seul processus**, lancé par systemd. Plusieurs processus obligeraient à partager l'état (position, défauts) entre eux : plus de code, plus de pannes possibles, aucun gain ici.
- **Des fils (threads)**, comme la V3 validée sur machine : un fil pour le réseau (lecture et écriture des messages), un fil pour l'exécution de l'ordre en cours, un fil d'impulsions par mouvement, une boucle de lecture des entrées. Ils échangent par des **files** (`queue.Queue`) : pas de variable partagée sans verrou.
- Charge : quelques messages courts par seconde. Le réseau n'est pas le facteur limitant ; la vitesse des impulsions l'est (essai 1).

### Côté PC (recommandation, à étudier par Tesnim)
- **Un module client unique** (`rpi/client_pc/`, fourni) importé par son programme. Rien d'autre ne parle à la RPi.
- Dans le module : **un fil de lecture** qui reçoit tout, range les réponses par `id`, met les `EVT` dans une file, envoie les `PING`. C'est le schéma que Tesnim utilise déjà dans `vitis_ihm/methodes/serveur_ihm.py` (fils + `queue.Queue` + verrou).
- Pour le programme du cycle : des **fonctions simples et bloquantes**, ex. `rpi.translation_abs(120.0)`, qui renvoient le résultat de `DONE` ou lèvent une exception claire sur `ERR`. Le cycle s'écrit alors comme une suite d'étapes lisibles.
- Le cycle tourne dans **son propre fil**, jamais dans celui de l'IHM ni de la caméra : une translation lente ne doit figer ni l'écran ni l'acquisition.
- Pas besoin de plusieurs processus ni d'`asyncio` : le PC envoie un ordre à la fois et attend.

### Questions pour Tesnim
1. Ton programme du cycle : dans `profil_coupe_0p01mm.py` ou dans un programme à part qui l'appelle ?
2. Qui lance quoi au démarrage du PC (vision, IHM, cycle) ?
3. L'IHM doit-elle afficher l'état de la RPi (position, capteurs, défauts) ? Si oui, il passe par le même module client (pas de 2e connexion).

