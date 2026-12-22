# machine/classification_diametre

Copie de `Vitis_vision/vitis_ihm` (vision caméra 1 + IHM tactile) avec, EN PLUS :

- **caméra 2 EN FACE de la face coupée** (l'oblong) : segmentation (Otsu classique) → **contour extérieur**
  (bord sub-pixel) → **surface**, **grand diamètre**, **petit diamètre** de la face RÉELLE ;
- **comparaison face PRÉDITE par la caméra 1 / face RÉELLE vue par la caméra 2** : surface, grand D, petit D
  et **catégorie** (tranche du petit diamètre), branche par branche : carte OPÉRATEUR + CSV ;
- **les 2 caméras en direct, côte à côte**, sur la page OPÉRATEUR ET sur la page RÉSULTATS
  (+ cartes « CAMÉRA 2 · FACE COUPÉE RÉELLE » et « COMPARAISON » dans RÉSULTATS).

`Vitis_vision/vitis_ihm` n'est pas modifié : les deux versions marchent chacune de leur côté.

## Fichiers

| Fichier | Rôle | Nouveau / modifié |
|---|---|---|
| `methodes/classification.py` | catégories (petit D), comparaison des faces cam 1 / cam 2, CSV, données IHM | **nouveau** |
| `methodes/profil_coupe_0p01mm.py` | vision caméra 1 (inchangée) + caméra 2 (face coupée) + comparaison | modifié |
| `methodes/serveur_ihm.py` | pont Python ↔ IHM C# | identique |
| `methodes/calibration.json` | calibration caméra 1 (copie) | identique |
| `VitisIHM/Comparaison.cs` | caméra 2 en direct (2 pages) + carte de comparaison | **nouveau** |
| `VitisIHM/MainWindow.axaml` | 2 caméras côte à côte (OPÉRATEUR et RÉSULTATS) + carte de comparaison | modifié |
| `VitisIHM/MainWindow.axaml.cs` | 2 cartes en plus dans RÉSULTATS (caméra 2, comparaison) | modifié |
| `VitisIHM/Pages.cs` | 1 ligne : appelle `MajComparaison` | modifié |
| `lancer_vitis.sh` | lance caméra 1 + caméra 2 (`--cam2 1`) | modifié |

## Comment ça marche

1. **Caméra 1** (avant la coupe) : face coupée PRÉDITE avec les diamètres tous les 0,01 mm
   (`face_surface`, `face_grand_D`, `face_petit_D`) → catégorie 1 (tranche du petit D).
   Quand la branche est stable et enregistrée, elle « attend » la caméra 2.
2. **Caméra 2** (après la coupe), en face de la face coupée :
   - segmentation Otsu classique (flou 21×21, seuil d'Otsu, nettoyage 7×7, forme remplie) = GUIDE ;
   - **bord sub-pixel** sur 720 rayons depuis le centre : moitié entre le fond et l'écorce (comme la caméra 1) ;
   - **surface** = aire dans le contour ; **petit D** = largeur minimale (pied à coulisse sur 360 directions) ;
     **grand D** = longueur perpendiculaire ; **surface oblong** = L × H − (4 − π) × (H/2)² ;
   - catégorie 2 = tranche du petit D. Seule une mesure stable prise APRÈS un mouvement compte.
3. **Comparaison** : même catégorie (=, vert) ou différente (≠, rouge, écart en classes) ;
   écarts de surface (%), de grand D et de petit D (mm) ; « près d'une limite » si un petit D est à moins
   de 0,05 mm d'une borne.

Essai sur des faces de synthèse (fond blanc ou gris, 3 formes) : écart ≤ 0,05 mm sur G et P, ≈ +0,6 % sur la surface.

Sorties (dans `methodes/`) :
- `csv/comparaison_<session>.csv` : 1 ligne par branche ;
- `image/comparaison_<session>_branche_NNN_cam2.jpg` : ce que la caméra 2 a mesuré.

## Lancer

```bash
cd VitisIHM && dotnet build -c Release && cd ..     # 1re fois (et après chaque modif du C#)
./lancer_vitis.sh                                   # caméra 1 = 0, caméra 2 = 1
```
Options : `--cam2 40123456` (n° de série Basler, conseillé : l'ordre USB peut changer), `--cam2 photo.png` (essai sur une photo).
Sans caméra 2, le programme continue avec la caméra 1 seule.

## À régler avant d'y croire

- **Calibrer les 2 caméras** en mm : `c` = caméra 1 (tige étalon vue de côté) ;
  `v` = caméra 2 (**DISQUE étalon vu de face** : bout d'une tige calibrée coupé droit, posé à la place de la face).
  Sans mm, pas de catégorie.
- **Fond derrière la face (caméra 2) : CLAIR (blanc) ou gris moyen.** Sur fond noir, l'écorce sombre se confond
  avec le fond et le contour rentre de l'épaisseur de l'écorce (essai : −0,8 mm).
- **Caméra 2 bien PERPENDICULAIRE à la face** : si elle la voit de biais, la face paraît plus petite.
- **`CAM2_OBJET`** (haut de `profil_coupe_0p01mm.py`) : `"auto"` (écart au fond, conseillé), `"sombre"` ou `"clair"`.
- **Tranches de diamètre** : `CATEGORIES_DIAMETRE` en haut de `classification.py` (départ : < 6, 6-7, 7-8, 8-9, ≥ 9 mm).
