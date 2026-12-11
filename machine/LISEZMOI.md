# machine : vision de la machine Vitis Optima (caméra 1 + caméra 2 + IHM tactile)

Tout ce qu'il faut pour faire tourner la vision de la machine, **sur un seul écran** :

```
                    ┌──────────────────────────── PC vision (Ubuntu) ────────────────────────────┐
 caméra 1 (coupe) ──►  vision/vitis_vision.py   (boucle principale : caméra 1, enregistrement)    │
                    │        │  fil à part :                                                      │
 caméra 2 (oblong) ─►        └► vision/cam2_oblong.py  Camera2 (mesure ≈ 0,3 s, ne ralentit pas)  │
                    │        │                                                                    │
                    │        ├► vision/classification.py  catégorie d1/d2 + comparaison cam 1/2   │
                    │        │                                                                    │
                    │        └► vision/serveur_ihm.py ── TCP 127.0.0.1:5055 ──► ihm/ (C# Avalonia)│
                    │                     (JSON + images)        ◄── boutons tactiles (touches)   │
                    └──────────────────────────── écran TACTILE, plein écran, toucher limité à lui ┘
```

| Dossier / fichier | Rôle |
|---|---|
| `lancer_vitis.sh` | **la seule commande** : caméra 1 + caméra 2 + IHM |
| `Vitis_Machine.desktop` | icône du bureau (lance `lancer_vitis.sh`) |
| `vision/vitis_vision.py` | programme principal : caméra 1 (identique à `profil_coupe_0p01mm.py`), caméra 2, comparaison, IHM |
| `vision/cam2_oblong.py` | caméra 2 : méthode « contours dépliés » (= `camera/7test_oblong_cam2/oblong_cam2_contours.py`) + fil à part + image pour l'IHM. Marche aussi **tout seul** pour tester la caméra 2 |
| `vision/parametres.py` | réglages de la page MAINTENANCE, enregistrés dans `vision/parametres.json` (relu à chaque lancement) |
| `vision/classification.py` | **LA** table des catégories (forme d1/d2) + comparaison cam 1 / cam 2 + CSV |
| `vision/serveur_ihm.py` | pont Python ↔ IHM (TCP local), lance l'IHM |
| `vision/calibration.json` | calibration caméra 1 (copie de `classification_diametre`) |
| `vision/calibration_cam2.json` | calibration caméra 2 (créée par la touche `v`) |
| `ihm/` | l'IHM tactile C# (Avalonia) — **voir `ihm/LISEZMOI_IHM.md`** |
| `classification_diametre/` | version précédente (gardée telle quelle, elle marche toujours) |

## 1. Installer (une seule fois)

```bash
sudo apt install -y dotnet-sdk-10.0                              # .NET (déjà fait si classification_diametre compile)
cd ~/Desktop/vitis/Vitis_vision/machine/ihm && dotnet build -c Release   # compile l'IHM (≈ 1 min la 1re fois)
cp ~/Desktop/vitis/Vitis_vision/machine/Vitis_Machine.desktop ~/.local/share/applications/   # icône (facultatif)
```
**À refaire après chaque modification du C# :** `dotnet build -c Release` dans `ihm/`.

## 2. Lancer

```bash
~/Desktop/vitis/Vitis_vision/machine/lancer_vitis.sh              # caméra 1 = 1, caméra 2 = 0, IHM plein écran
~/Desktop/vitis/Vitis_vision/machine/lancer_vitis.sh --ecran 1    # IHM sur l'écran n° 1
~/Desktop/vitis/Vitis_vision/machine/lancer_vitis.sh --fenetre    # IHM en fenêtre (pour développer)
```
- Les numéros des caméras sont en haut de `lancer_vitis.sh` (`CAM_COUPE`, `CAM_OBLONG`). **Images inversées ?**
  échanger les 2 valeurs. Le plus sûr : mettre les **numéros de série** Basler (ils ne changent jamais).
- **Écran** : l'IHM s'ouvre en plein écran sur l'**écran TACTILE** (Golday, celui qui n'est PAS l'écran principal).
  La liste des écrans est écrite dans le terminal ; `--ecran 0` / `--ecran HDMI-2` en impose un autre.
- **Tactile décalé** (on appuie sur A, ça tape O) : le tactile n'est pas lié au bon écran. Le lien qui marche
  (validé le 09/12) est remis à chaque lancement (`TACTILE_USB`, `TACTILE_ECRAN` dans `vision/serveur_ihm.py`).
  À la main, une fois :
  ```bash
  dconf reset -f /org/gnome/desktop/peripherals/touchscreens/      # efface les liens faux
  gsettings set org.gnome.desktop.peripherals.touchscreen:/org/gnome/desktop/peripherals/touchscreens/0457:0819/ \
    output "['CEX', 'CX156', '0x00000001']"                         # tactile SiS → écran Golday
  ```
  puis **débrancher / rebrancher l'USB du tactile** (GNOME n'applique le lien qu'au branchement).
- Sans caméra 2, tout marche avec la caméra 1 seule. Essai sans caméra :
  `cd vision && python3 vitis_vision.py photo_cam1.png --cam2 photo_cam2.png`
- Tester **la caméra 2 seule** (sans caméra 1, sans IHM) : `cd vision && python3 cam2_oblong.py 0`

## 3. Ce que fait chaque caméra

**Caméra 1 (vue de côté, avant la coupe)** — inchangée : nœud, oblong (d1, d2), périgée, ligne et zone de coupe,
diamètre tous les 0,01 mm, face coupée prédite. **Catégorie** = forme de son oblong, `d1 / d2`.

**Caméra 2 (en face de la face coupée, après la coupe)** — méthode « contours dépliés » :
1. la face est trouvée **où qu'elle soit et quelle que soit sa taille** dans l'image ;
2. **bord du bois** = plus fort passage clair → sombre, contour continu (programmation dynamique) ;
3. **bord de l'écorce** = par la **couleur** (écart au fond) : marche avec une écorce plus claire OU plus foncée que le fond ;
4. **2 oblongs** : **jaune** = ellipse du bois ; **orange** = le jaune agrandi de l'épaisseur d'écorce
   (même centre, même rapport G/P) ; toutes les valeurs sont prises **sur ces oblongs** ;
5. **catégorie** = la **même** que la caméra 1 (forme `d1/d2`), sur l'oblong **orange**
   (sur le jaune si l'écorce n'est pas vue).

## 4. Comparaison caméra 1 / caméra 2

- Catégorie de forme (1 Rond, 2 Peu allongé, 3 Allongé, 4 Très allongé, 5 Hors norme), **même table** pour les
  2 caméras (`CATEGORIES` dans `vision/classification.py`) — sans unité, donc **marche même sans calibration**.
- **Quelle valeur de la caméra 1 ?** `COMPARER_CAM1` en haut de `vision/vitis_vision.py` :
  `"oblong"` (par défaut : l'oblong de la caméra 1, la catégorie qu'elle affiche) ou `"face"` (la face coupée prédite).
- Une branche = la caméra 1 l'enregistre quand elle est **stable** → elle attend la caméra 2 → la 1re mesure
  **stable après un mouvement** devant la caméra 2 termine la branche (même catégorie ? écart `d1/d2`, écarts en mm
  si les 2 caméras sont calibrées).
- Sorties (dans `vision/`) : `csv/comparaison_<session>.csv` (1 ligne par branche),
  `image/comparaison_<session>_branche_NNN_cam2.jpg`, + l'enregistrement auto de la caméra 1 (`csv/session_….csv`).

## 5. Réglages : page MAINTENANCE → PARAMÈTRES

Tous les réglages des 2 caméras et les seuils des catégories se changent dans l'IHM (MAINTENANCE → PARAMÈTRES) :
appliqués tout de suite, **ENREGISTRER** les garde dans `vision/parametres.json`, relu à chaque lancement.

## 6. Touches / boutons (clavier ou barre MAINTENANCE de l'IHM)

| | |
|---|---|
| `c` | calibrer la **caméra 1** (tige étalon vue de côté, diamètre tapé dans le terminal) |
| `v` | calibrer la **caméra 2** (**disque** étalon vu de face : bout de tige calibrée coupé droit) |
| `s` | enregistrer une ligne (Excel de la session, caméra 1) |
| `u / i`, `o` | angle de la coupe simulée −/+ 1°, sens de la coupe |
| `j / k` | angle de la périgée −/+ 1° |
| `a` | moyenne sur 15 images · `g` profil brut/lissé · `+ / -` exposition caméra 1 · `q` quitter |

## 7. Avant d'y croire

- **Calibrer les 2 caméras** (`c` puis `v`) pour avoir des mm ; la catégorie de forme marche déjà en pixels.
- **Caméra 2 bien EN FACE de la coupe** : vue de biais, la face paraît plus allongée → catégorie trop haute.
- **Branche tenue** (pas posée sur la table), **fond uni**, face nette ; la jauge « PLACEMENT » sous l'image de la
  caméra 2 dit si la face est trop loin / trop près (idéal : 30 à 60 % de la hauteur de l'image).
- Les seuils des catégories sont des valeurs de départ : à ajuster après un lot de test (`vision/classification.py`).
  