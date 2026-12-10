# ihm — l'interface tactile de la machine (C# Avalonia)

**UN SEUL AFFICHAGE** pour les 2 caméras : l'IHM de la caméra 1 (celle de `vitis_ihm` / `classification_diametre`,
qui marchait bien) + l'affichage de la caméra 2 (celui de `camera/7test_oblong_cam2` : « ce que voit la caméra »
+ « zoom » avec les 2 oblongs) + la comparaison des catégories.

## Qui fait quoi

| | |
|---|---|
| **Python** (`../vision/`) | caméras, mesures, catégories, comparaison, CSV, **et les images avec leurs dessins** |
| **C#** (ce dossier) | **affiche** : images, cartes, graphiques ; envoie les **boutons** à Python (comme des touches) |
| Liaison | TCP local `127.0.0.1:5055` : 1 trame par image (JSON + JPEG) ; C# → Python : `K <code touche>` |

Python lance l'IHM tout seul (`IHM_LANCER_AUTO = True`) : il n'y a qu'**une** commande, `../lancer_vitis.sh`.

## Sur quel écran ?

**L'ÉCRAN TACTILE** (Golday, celui qui n'est pas l'écran principal du PC), en plein écran :
Python (`../vision/serveur_ihm.py`) choisit l'écran avec `xrandr` et lance l'IHM avec `--ecran-xy X,Y` (le centre de
cet écran) ; l'IHM (`MainWindow.axaml.cs` → `PleinEcranTactile()`) se met en plein écran sur l'écran qui contient
ce point. Autre écran : `../lancer_vitis.sh --ecran 0` ou `--ecran HDMI-2`. Fenêtre normale : `--fenetre`.

**Le toucher** (ce qui marche, validé le 09/12/2026 — ne pas changer sans raison) :
- Ubuntu : lien GNOME « tactile SiS `0457:0819` → écran Golday `CEX / CX156 / 0x00000001` », remis à chaque
  lancement par Python (`TACTILE_USB`, `TACTILE_ECRAN`) ; après un changement : débrancher / rebrancher l'USB ;
- IHM : le toucher normal d'Avalonia (PAS de `EnableMultiTouch = false`) et les boutons cliquent à l'appui
  (`ClickMode = Press`, `App.axaml`).

## Les pages

```
┌ VITIS OPTIMA · Caméra 1 (coupe) + caméra 2 (face coupée) · un seul écran      [cat.] [mode] [mm] [● connecté] ┐
│                                                                                                               │
│  OPÉRATEUR                                                                                                    │
│  ┌──────────── CAMÉRA 1 ─────────────┐┌──────────── CAMÉRA 2 ─────────────┐ ┌──── CATÉGORIE CAMÉRA 1 ──────┐ │
│  │ recadrée sur la coupe :           ││ cat. 4 Très allongé · d1/d2 2,04  │ │  4   Très allongé            │ │
│  │ ligne de coupe (blanc),           ││ ┌ CE QUE VOIT LA CAMÉRA ────────┐ │ │      d1/d2 = 2,04            │ │
│  │ zone de coupe (cyan)              ││ │ image entière + cadre « zoom »│ │ │                              │ │
│  │                                   ││ ├ PLACEMENT (jauge) ────────────┤ │ │ FACE COUPÉE PRÉDITE          │ │
│  │                                   ││ ├ ZOOM ─────────────────────────┤ │ │ surface   142,04 mm²         │ │
│  │                                   ││ │ oblong jaune (bois),          │ │ │ grand D   13,652 mm          │ │
│  │                                   ││ │ oblong orange (face entière), │ │ │ petit D   13,103 mm          │ │
│  │                                   ││ │ G violet, P cyan + valeurs    │ │ │                              │ │
│  └───────────────────────────────────┘└───────────────────────────────────┘ │                              │ │
│  ┌ CATÉGORIE DE FORME (d1/d2) · CAMÉRA 1 / CAMÉRA 2 (OBLONG ORANGE) ── concordance 7/8 ┐                  │ │
│  │ [ CAM 1 : 1 Rond ]   [ ≠  DIFFÉRENTE +3 classes ]   [ CAM 2 : 4 Très allongé ] [img] │                  │ │
│  │ écart d1/d2 +0,999 · …                                                               │                  │ │
│  └──────────────────────────────────────────────────────────────────────────────────────┘ └──────────────┘ │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```
- **ACCUEIL** : 3 gros boutons (Face coupée = OPÉRATEUR / Résultats / Admin).
- **OPÉRATEUR** : ci-dessus. Les **couleurs** des catégories sont les mêmes partout (1 vert → 5 rouge).
- **RÉSULTATS** (lecture seule) : caméra 1 complète (périgée, coupe, zone) | caméra 2 (image entière + zoom),
  2 graphiques (diamètre tous les 0,01 mm, face coupée), cartes de mesures dont
  « CAMÉRA 2 · FACE COUPÉE RÉELLE (OBLONGS) » et « COMPARAISON CAM 1 / CAM 2 ».
- **ADMIN** (identifiant + mot de passe, voir `Pages.cs`) : comme RÉSULTATS + barre de boutons
  (enregistrer, coupe −/+, sens, périgée −/+, brut/lissé, moyenne, expo −/+, quitter).

## Données reçues de Python (clés du JSON)

| Clé | Contenu | Affiché dans |
|---|---|---|
| `operateur_jpeg` | caméra 1 recadrée sur la coupe | OPÉRATEUR, carte caméra 1 |
| image JPEG de la trame | caméra 1 avec tous les dessins | RÉSULTATS / ADMIN |
| `cam2_jpeg` + `cam2_id` | caméra 2 : « ce que voit la caméra » + « zoom » (900 × 840). Décodée seulement si `cam2_id` change | OPÉRATEUR et RÉSULTATS, carte caméra 2 |
| `cam2_direct` | `ok, unite, S, G, P` (oblong orange), `G_bois, P_bois, e, cat{num,code,nom,rapport}, source, placement, calibration, msg` | texte cyan sous le titre caméra 2 |
| `categorie` | catégorie de la caméra 1 `{num, nom, rapport}` | grosse carte à droite + pastille du haut |
| `comparaison` | `etat, direct, attente, dernier{cam1, cam2, identique, ecart_rapport, ecart_classes, ecart_S_pct, ecart_G, ecart_P, limite}, n, identiques, id, image_cam2` | carte COMPARAISON |
| `mesures` | toutes les mesures (mêmes noms que l'Excel) + `cam2_*`, `cmp_*` | cartes RÉSULTATS |

## Fichiers

| Fichier | Rôle |
|---|---|
| `MainWindow.axaml` | la disposition (ce qui est où) |
| `MainWindow.axaml.cs` | réception des trames, caméra 1, graphiques, cartes RÉSULTATS, **choix de l'écran** |
| `Comparaison.cs` | **caméra 2 en direct + carte de comparaison** |
| `Pages.cs` | accueil / opérateur / résultats / admin, connexion, couleurs des catégories (`CouleursCat`) |
| `ClientVision.cs` | connexion TCP à Python (se reconnecte tout seul) |
| `Program.cs` | options `--port`, `--plein-ecran`, `--ecran N`, `--ecran-xy X,Y` |
| `App.axaml` | couleurs et styles (Fond, Carte, Vigne, boutons tactiles…) |

## Compiler

```bash
cd ~/Desktop/vitis/Vitis_vision/machine/ihm && dotnet build -c Release
```
Le programme compilé est `bin/Release/net10.0/VitisIHM` (Python le lance). Erreur `error CS…` / `error AVLN…` :
copier les lignes à Claude.

Les fichiers `.cs` de cette version ont été **vérifiés à la compilation** (avec les bibliothèques Avalonia 11.2.3 et
ScottPlot 5.0.47 de `classification_diametre/VitisIHM/bin`) ; le `.axaml` n'a changé que par des textes et la
place d'une ligne de texte (vérifié : XML valide).
