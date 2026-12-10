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

**QUITTER** est en haut à droite sur **toutes** les pages : 1er appui → « CONFIRMER ? » (4 s), 2e appui → arrêt propre
(Python ferme la session, puis l'IHM).

- **ACCUEIL** : 2 gros boutons, **OPÉRATEUR** et **MAINTENANCE**.
- **OPÉRATEUR** (lecture seule) :
  ```
  ┌─ CAMÉRA 1 (coupe) ─┐┌─ CAMÉRA 2 (image entière + zoom) ─┐ ┌─ CATÉGORIE CAMÉRA 1 · OBLONG ──┐
  │ ligne de coupe,    ││ cat. 4 Très allongé · d1/d2 2,04   │ │  1  Rond      d1/d2 = 1,04     │
  │ zone de coupe      ││ oblongs jaune / orange, G, P       │ ├─ CATÉGORIE CAMÉRA 2 · FACE ────┤
  └────────────────────┘└────────────────────────────────────┘ │  4  Très allongé  d1/d2 = 2,04 │
  ┌─ COMPARAISON : cam 1  [≠ / =]  cam 2  + image ───────────┐ │ PRÉDITE (cam 1) │ RÉELLE (cam 2)│
  └──────────────────────────────────────────────────────────┘ │ surface, grand D, petit D      │
                                                               └────────────────────────────────┘
  ```
- **MAINTENANCE** (identifiant + mot de passe : **les mêmes qu'avant**, voir `Pages.cs`) : tout l'affichage
  (caméra 1 complète, caméra 2, graphiques, toutes les cartes de mesures) + barre de boutons + **PARAMÈTRES**.

## PARAMÈTRES (page MAINTENANCE)

Bouton **PARAMÈTRES** → 3 colonnes : **CAMÉRA 1**, **CAMÉRA 2**, **CATÉGORIES** (les mêmes pour les 2 caméras).
- `−−` / `−` / `+` / `++` (10 pas / 1 pas) ; réglages à choix (gauche/droite, oblong/face…) : 1 bouton = choix suivant ;
- chaque changement est appliqué **tout de suite** (visible dans OPÉRATEUR) et écrit en **orange** tant qu'il n'est
  pas enregistré ;
- **ENREGISTRER** → `vision/parametres.json` : relu et appliqué à **chaque lancement** (les valeurs ne bougent plus) ;
- **VALEURS D'ORIGINE** → les valeurs écrites dans le code (puis ENREGISTRER pour les garder).

La liste des réglages est faite côté Python (`vision/vitis_vision.py`, bloc « PARAMÈTRES ») : pour en ajouter un,
une ligne `Param(...)` suffit ; l'IHM crée la ligne toute seule (`Parametres.cs`).

## Données reçues de Python (clés du JSON)

| Clé | Contenu | Affiché dans |
|---|---|---|
| `operateur_jpeg` | caméra 1 recadrée sur la coupe | OPÉRATEUR, carte caméra 1 |
| image JPEG de la trame | caméra 1 avec tous les dessins | RÉSULTATS / ADMIN |
| `cam2_jpeg` + `cam2_id` | caméra 2 : « ce que voit la caméra » + « zoom » (900 × 840). Décodée seulement si `cam2_id` change | OPÉRATEUR et RÉSULTATS, carte caméra 2 |
| `cam2_direct` | `ok, unite, S, G, P` (oblong orange), `G_bois, P_bois, e, cat{num,code,nom,rapport}, source, placement, calibration, msg` | texte cyan sous le titre caméra 2 |
| `categorie` | catégorie de la caméra 1 `{num, nom, rapport}` | grosse carte à droite + pastille du haut |
| `comparaison` | `etat, direct, attente, dernier{cam1, cam2, identique, ecart_rapport, ecart_classes, ecart_S_pct, ecart_G, ecart_P, limite}, n, identiques, id, image_cam2` | carte COMPARAISON |
| `mesures` | toutes les mesures (mêmes noms que l'Excel) + `cam2_*`, `cmp_*` | cartes MAINTENANCE |
| `parametres` | `liste` (cle, groupe, nom, unite, aide, valeur, mini, maxi, pas, choix, modifie), `modifie`, `message` | panneau PARAMÈTRES |

IHM → Python : `K <code>` (touche), `P <cle> <valeur>` (régler), `S` (enregistrer), `D` (valeurs d'origine).

## Fichiers

| Fichier | Rôle |
|---|---|
| `MainWindow.axaml` | la disposition (ce qui est où) |
| `MainWindow.axaml.cs` | réception des trames, caméra 1, graphiques, cartes RÉSULTATS, **choix de l'écran** |
| `Comparaison.cs` | **caméra 2 en direct + carte de comparaison + catégorie caméra 2 (OPÉRATEUR)** |
| `Parametres.cs` | **panneau PARAMÈTRES** (lignes créées depuis la liste de Python) |
| `Pages.cs` | accueil / opérateur / maintenance, connexion, QUITTER, couleurs des catégories (`CouleursCat`) |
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
