# vitis_machine : la machine Vitis Optima complète (mini PC + Raspberry Pi)

> **VERSION 2 (`vitis_machine_v2`, Tesnim 23/12)** : copie de `vitis_machine` avec le **point de coupe à DROITE du nœud**
> (`ENTREE = "droite"` dans `pc/methodes/profil_coupe_0p01mm.py`) ; coupe hors course possible des 2 côtés (`main.py`).
> Icône ROUGE « Vitis Optima V2 » : `cd pc && bash installer_icone.sh` (la V1 garde son icône verte). V1 et V2 ne tournent
> jamais en même temps (même verrou, mêmes caméras). La RPi est la même pour les 2 (service de `vitis_machine/rpi`).


Un seul dossier pour tout le projet machine. Chaque partie a **un seul endroit** où on la modifie.

| Dossier | Qui le modifie | Où il tourne | Contenu |
|---|---|---|---|
| `pc/` | **Tesnim** | mini PC (Ubuntu, écran tactile, 2 caméras USB) | vision 2 caméras, IHM tactile, séquenceur de production, client RPi |
| `rpi/` | **Julien** | Raspberry Pi 5 (carte CLEANPROTECH) | moteurs, électrovannes, galets, sécurités, essais de banc |
| `protocole/` | Tesnim **et** Julien, ensemble | les deux | le contrat entre PC et RPi : `PROTOCOLE.md` + `rpi_serveur_julien.py` |

## Architecture : le PC est MAÎTRE, la RPi EXÉCUTE
```
 Opérateur ──► IHM tactile (pc/VitisIHM, C#)
                  │  boutons « B DEPART », affichage
                  ▼
           pc/methodes/serveur_ihm.py ◄── vision 2 caméras (pc/methodes/profil_coupe_0p01mm.py + classification.py)
                  │
                  ▼
           pc/methodes/main.py  (Machine : séquenceur de production)
                  │  UN ordre à la fois
                  ▼
           pc/methodes/rpi_v1.py ──── TCP 192.168.10.1 → 192.168.10.2:5005, JSON ────► RPi
                                                                                    rpi/vitis_rpi/main.py
                  ◄── ACK (accepté), puis DONE (réussi + résultat) ou ERR (code + texte) ──  + protocole/rpi_serveur_julien.py
```
Règles (protocole v1, `protocole/PROTOCOLE.md`) :
1. **Chaque commande a une réponse** : ACK puis DONE ou ERR. Jamais d'ordre considéré fait parce qu'il a été envoyé.
2. **Délais** : ACK en 5 s ; DONE avant `duree_max_s` (donné par la RPi dans ACK) + 5 s ; liaison : PING toutes les 1 s, la RPi s'arrête (E24) après 3 s sans message.
3. **Validation avant l'étape suivante** : le PC contrôle le résultat de chaque DONE (position atteinte à 0,05 mm près, mandrin serré / desserré, lame haute, angle à 0). Résultat faux → cycle arrêté avec le message, rien d'autre n'est envoyé.
4. **Détection** (caméras, sur le PC) : même règle. Elle doit rendre une mesure stable, calibrée, avec la ligne de coupe ; elle donne la **position de coupe (mm)**, la **catégorie**, le **grand / petit diamètre** et la **surface** ; sinon le cycle s'arrête avant d'aller à la lame.
5. **ARRÊT** est accepté à tout moment, même pendant un ordre.
6. **PAS À PAS** (bouton à côté de DÉPART) : le cycle s'arrête après chaque étape confirmée et attend **SUIVANT**. Pour les premiers essais sur la machine.

## Le cycle d'une branche (bouton DÉPART)
| # | Étape | Qui | Commande | Réponse vérifiée |
|---|---|---|---|---|
| 0 | Origine (si pas faite) | RPi | ordre 1 | origine faite |
| 1 | Serrer la branche | RPi | ordre 5 | `mandrin = serre` |
| 2 | Angle à zéro | RPi | ordre 10 | `angle_deg = 0` |
| 3 | Vers la caméra 1 | RPi | ordre 2 | position = `POS_CAMERA1_MM` |
| 4 | **Détection de la position de coupe** | PC (caméra 1) | vision | stable, calibrée, ligne de coupe, dans la course |
| 5 | Vers la lame | RPi | ordre 2 | position = position de coupe |
| 6 | Coupe | RPi | ordre 7 | `lame = haute` |
| 7 | Vers la caméra 2 | RPi | ordre 2 | position atteinte |
| 8 | Mesure de la face coupée, comparaison cam 1 / cam 2 | PC (caméra 2) | vision | comparaison reçue (message si absente) |
| 9 | Retour au chargement | RPi | ordre 2 | position = `POS_CHARGEMENT_MM` |
| 10 | Desserrer | RPi | ordre 6 | `mandrin = desserre` |

## Installation une fois (depuis le mini PC, sans toucher la RPi)
Dans un terminal du mini PC (Ubuntu) :
```
ssh-keygen -t ed25519                     # Entrée à chaque question (une seule fois sur ce PC)
ssh-copy-id bebl@192.168.10.2             # mot de passe de bebl sur la RPi, une dernière fois
ssh -t bebl@192.168.10.2 "cd /home/bebl/Desktop/Vitis_vision && git pull && cd machine/vitis_machine/rpi && sudo cp vitis-rpi.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now vitis-rpi.service && sudo systemctl restart vitis-rpi.service"
```
Ensuite le programme de la RPi démarre tout seul à chaque allumage de la RPi, **depuis la copie** `/home/bebl/Desktop/Vitis_vision/machine/vitis_machine/rpi` (le `rpi/` de Julien n'est jamais lancé ni modifié).
**Course de la translation** : mesurée à l'essai 3 du 15/12/2026 et déjà écrite dans la copie `rpi/vitis_rpi/config.py` : `COURSE_NOMINALE_MM = 268.6`, `POSITION_INTERMEDIAIRE_MM = 135.8`, `COURSE_MAX_RECHERCHE_MM = 295.0`. Pour refaire la mesure plus tard (depuis le mini PC) :
```
ssh -t bebl@192.168.10.2 "sudo systemctl stop vitis-rpi.service; cd /home/bebl/Desktop/Vitis_vision/machine/vitis_machine/rpi && python3 essais/essai_03_origine_course.py"
ssh -t bebl@192.168.10.2 "sudo systemctl start vitis-rpi.service"
```
puis reporter les valeurs dans `machine/vitis_machine/rpi/vitis_rpi/config.py` (sur Windows, git push, puis git pull sur la RPi).

## Lancer (chaque jour, mini PC seulement)
```
cd pc/VitisIHM && dotnet build -c Release && cd ..      # après chaque changement du C#
./lancer_vitis.sh                                        # caméras + IHM + RPi (redémarre le service RPi s'il ne répond pas)
./lancer_vitis.sh --sans-rpi                             # vision seule
```
Pour le client : l'icône « Vitis Optima » du bureau fait la même chose (voir « Livrer au client »).

## Livrer au client : l'icône « Vitis Optima » (pas de terminal)
Une seule fois, sur le mini PC, après `git pull` (Tesnim) :
```
cd pc
bash installer_icone.sh                   # icône sur le bureau + dans le menu + dans le dock
bash installer_icone.sh --demarrage-auto  # pareil + l'IHM s'ouvre toute seule à l'ouverture de session
bash installer_icone.sh --desinstaller    # enlève tout
```
Ensuite le client **clique sur l'icône** : `pc/vitis_optima.sh` lance `lancer_vitis.sh` sans terminal.
- 2e clic pendant que ça tourne : rien de neuf (« déjà ouvert »). Si l'IHM a disparu mais Python tient encore les caméras : arrêt de l'ancien et relance.
- Erreur : une fenêtre montre les dernières lignes ; journaux dans `~/.local/share/vitis_optima/journaux/` (20 derniers).
- Clic droit sur l'icône : **Forcer l'arrêt**, **Vision seule (sans la Raspberry Pi)**, **Ouvrir les journaux**.
- La RPi démarre seule (service). Si elle ne répond pas, l'icône essaie de redémarrer son service par SSH sans mot de passe (clé SSH de « Installation une fois ») ; sinon l'IHM s'ouvre quand même et se connecte dès que la RPi répond.
- Après une mise à jour du C#, le 1er clic recompile l'IHM (≈ 30 s) : faire `bash installer_icone.sh` après chaque `git pull` pour que le client n'attende pas.
- Icône du bureau avec une croix : clic droit → « Autoriser le lancement ».

## Où changer quoi
| Je veux changer… | Fichier |
|---|---|
| positions caméra 1 / lame / caméra 2 / chargement, tolérances, délais | `pc/methodes/main.py` (haut du fichier, `[BANC]`) |
| les étapes du cycle | `pc/methodes/main.py` (`_une_branche`) |
| les boutons et la barre MACHINE de l'IHM | `pc/VitisIHM/Machine.cs` |
| la vision, les catégories | `pc/methodes/profil_coupe_0p01mm.py`, `pc/methodes/classification.py` |
| adresse de la RPi, délais réseau | `pc/methodes/rpi_v1.py` (haut du fichier) |
| moteurs, électrovannes, galets, vitesses, course | `rpi/vitis_rpi/config.py` (Julien) |
| un ordre du protocole (nouveau, modifié) | `protocole/` : Tesnim et Julien ensemble, puis les deux côtés |

## CYCLE ACTUEL (16/12, + boutons ANGLE et COUPE le 21/12) — page OPÉRATEUR
| # | Étape | Qui | Contrôle |
|---|---|---|---|
| 1 | DÉPART → ORIGINE, chariot au chargement (1 mm). Analyse arrêtée | auto | position ±0,05 mm |
| 2 | Mandrin à la main : SERRER / DESSERRER autant que voulu, puis VALIDER (sous SERRER / DESSERRER) | opérateur | OK refusé si la RPi n'a pas « serre » (E13 à la coupe sinon) |
| 3 | Angle à 0 | auto | angle 0 |
| 4 | Translation vers la caméra 1 (`POS_CAMERA1_MM`, 10 mm) | auto | position |
| 5 | Bouton ANGLE → BALAYAGE DU BOURGEON (21/12, `angle_bourgeon.py`, code du test 00rotation_test) : 1 tour de 10° en 10°, 1 photo caméra 1 à chaque pas, meilleur angle (bourgeon qui dépasse le plus en haut, parabole) → rotation (plus court chemin) jusqu'à meilleur + `OFFSET_VERIN_DEG` → angle remis à 0. Résultats : `pc/methodes/angle/<date>/` (CSV, image, courbe) | auto | chaque pas +10° ± 0,1° ; bourgeon ≥ 3 px, sinon retour à l'angle de départ + message |
| 6 | VALIDER (sous ANGLE) | opérateur | — |
| 7 | Analyse caméra 1 démarre (détection + enregistrement) — pas avant | auto | — |
| 8 | POINT ROUGE (milieu du nœud) amené au milieu du cadre 100 × 100 mm : UNE translation, sans autre contrôle | auto | point rouge dans le cadre ; position ±0,05 mm |
| 9 | Déplacement vers la lame = 120 mm (centre caméra → point de coupe, FIXE) + distance point rouge → périgée | auto | zone de coupe RPi ≥ 135,8 mm (E15) |
| 10 | Si > 267,6 mm : « OUI, COUPER ICI » (coupe à 267,6 mm, message : écart à la périgée) / « NON, RETOUR ORIGINE » (retour + desserrage) | opérateur | — |
| 11 | Translation vers la lame, bouton COUPE (21/12), puis la coupe | auto + opérateur | position ; lame « haute » après la coupe |
| 12 | On RESTE là ; analyse caméra 2 (face coupée) — pas avant ; « Analyse terminée » + TERMINÉ | auto + opérateur | — |
| 13 | TERMINÉ → retour à l'origine (1 mm), PUIS desserrage du mandrin | auto | position ; mandrin « desserre » |

## Changements du 21/12 : écrans OPÉRATEUR et MAINTENANCE (dessin de Tesnim)
- **OPÉRATEUR** : caméra 1 (avant coupe) et caméra 2 (après coupe) côte à côte ; sous chacune : diamètre d (petit), diamètre D (grand),
  surface S et la CATÉGORIE ; en bas la ligne de comparaison des 2 catégories.
- **MAINTENANCE** : caméra 1 + FACE PRÉDITE + COUPE −/+, SENS COUPE, PÉRIGÉE −/+, BRUIT/LISSÉ, EXPO CAM 1 +/− │ au milieu :
  mouvements manuels (±1 / ±10 mm, ±10°, ZÉRO °, REPÈRE CAM 1 / LAME / CAM 2, ACQUITTER), ENREGISTRER, MOYENNE, graphique
  0,01 mm et toutes les mesures │ caméra 2 + FACE RÉELLE + BRUIT/LISSÉ, EXPO CAM 2 −/+.
- **Barre du bas (les 2 pages)** : DÉPART, SERRER, DESSERRER, ANGLE, COUPE, PAS À PAS, SUIVANT ; dessous ORIGINE, VALIDER (mandrin),
  VALIDER (angle) ; boutons du moment (OUI COUPER ICI / NON RETOUR ORIGINE / TERMINÉ / ACQUITTER) ; ARRÊT toujours à droite.
  Le bouton que le cycle attend est en vert vif. QUITTER est en haut à droite sur toutes les pages.
- `main.py` : 2 nouvelles attentes opérateur : ANGLE (lance l'essai de rotation) et COUPE (ordre de couper, à la lame).
- `profil_coupe_0p01mm.py` : touches `<` / `>` = exposition caméra 2 −/+, `%` = bord caméra 2 brut / lissé (9 rayons) ;
  l'image brute de la caméra 2 est envoyée même quand son analyse est arrêtée (pour régler l'exposition en MAINTENANCE).

## Changements du 16/12 (passation de Julien : rpi/GUIDE_TESNIM.md)
- **Julien quitte le projet, la RPi est à Tesnim.** Choix de Tesnim : on GARDE la copie `vitis_machine/rpi/` (c'est elle que la RPi exécute).
  Elle est remise à jour avec TOUT le `rpi/` de Julien du 15/12 au soir (origine en 2 passes, arrêt aux galets, règle de la zone de
  coupe E15, `regles_ev.py`, `service.sh`, essai 5, 275 tests), avec nos changements :
  - `vitis_rpi/config.py` : course 268,6 mm et recherche 295 mm (mesure de Tesnim, plus prudente ; Julien : 269,0) ;
  - `vitis_rpi/reglages_tesnim.py` : le serveur est lu dans `vitis_machine/protocole/rpi_serveur_julien.py` (à côté de la copie) ;
  - `tests/test_config.py`, `tests/test_tesnim.py` : valeurs et chemins de la copie ;
  - `vitis-rpi.service` : `machine/vitis_machine/rpi` ; `essais/essai_relais_ev.py` : test des relais.
  - `rpi/tesnim/rpi_serveur_julien.py` n'existe plus (une seule copie du serveur : `protocole/`).
- Installer / mettre à jour le service (sur la RPi, depuis la copie) : `cd /home/bebl/Desktop/Vitis_vision/machine/vitis_machine/rpi && sh service.sh maj`
  (vérifie puis redémarre ; `etat`, `arreter`, `demarrer`). La 1re fois : `sh service.sh installer`.
- `pc/methodes/rpi_v1.py` (client) : après E24 (ou E05), il se reconnecte tout seul avec la même session (écart n° 12 de Julien) ;
  ids de départ pris sur l'heure (écart n° 7). Le défaut E24 reste à ACQUITTER (bouton).
- `pc/methodes/main.py` (cycle) : **analyse en rotation** après la caméra 1 : 26 × 10° (moteur 2), une mesure stable caméra 1 après
  chaque rotation, retour au meilleur angle (`ROTATION_CRITERE`, à confirmer), puis détection et coupe.
  Coupe : la RPi refuse avant le capteur intermédiaire (135,8 mm, E15) : la lame doit être après.

## Changements du 15/12 après l'essai sur la machine
- Caméras inversées à l'écran : n° de série échangés dans `pc/lancer_vitis.sh` (coupe = 42057811, oblong = 41968012).
- IHM, accueil : 2 boutons seulement, **OPÉRATEUR** et **MAINTENANCE** (ancien ADMIN, même identifiant / mot de passe).
- IHM, page OPÉRATEUR : plus de colonne de catégorie à côté des caméras ; la catégorie est seulement **sous chaque caméra**
  (caméra 1 prédite / caméra 2 réelle). Messages (calibration, compteur) sous les catégories.
- Mandrin qui ne serre pas : test des relais `rpi/essais/essai_relais_ev.py` (copie seulement), à lancer depuis le mini PC.

## Origine des fichiers (15/12/2026)
- `pc/methodes/profil_coupe_0p01mm.py`, `classification.py`, `calibration.json`, `pc/VitisIHM/*` : **copies** de `machine/classification_diametre` (qui reste intact, en secours). L'IHM a en plus la barre machine (`Machine.cs` + 3 branchements).
- `pc/methodes/main.py`, `serveur_ihm.py`, `rpi_v1.py` : de `machine/vision_machine_ihm`, avec la validation de chaque réponse et l'étape de détection.
- `rpi/` : copie de `Vitis_vision/rpi` (Julien), remise à jour le 15/12/2026 au soir. **C'est elle que la RPi exécute.** `Vitis_vision/rpi` reste l'original de Julien, jamais modifié. Différences avec l'original :
  - `vitis_rpi/config.py` : course 268.6, capteur intermédiaire 135.8, recherche max 295.0 (essai 3) ;
  - `tests/test_config.py` : attend ces valeurs (268.6, limite 267.6) ;
  - `tesnim/rpi_serveur_julien.py` : version corrigée (borne de vitesse) + ligne 2 dans `tesnim/README.md` ;
  - `vitis-rpi.service` : lance depuis `machine/vitis_machine/rpi`.
  Quand Julien change son `rpi/` : recopier ses fichiers ici, sans écraser ces 4 changements.
- `protocole/rpi_serveur_julien.py` : version corrigée (borne de vitesse, rapport de Julien du 15/12). Julien la prend dans `rpi/tesnim/` selon `rpi/tesnim/README.md`.

## Essais faits (15/12/2026, sans machine)
Programme PC contre **le programme RPi de Julien en simulation** (`python3 -m vitis_rpi.main --simulation`) :
origine, cycle complet (10 étapes, chaque réponse vérifiée), détection refusée (caméra non calibrée : arrêt avant la lame,
aucun autre ordre envoyé), ARRÊT pendant le cycle, déplacement manuel borné à 50 mm.
