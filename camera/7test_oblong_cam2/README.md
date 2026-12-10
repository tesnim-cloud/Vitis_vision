# 7test_oblong_cam2 — test de la CAMÉRA 2 seule (face coupée = l'oblong)

Quand ça marche ici, on le remet dans `machine/classification_diametre`.

## 2 programmes, 2 méthodes de détection

| Fichier | Méthode | Forme imposée |
|---|---|---|
| `oblong_cam2.py` | **bois + ellipse** : bord le long de 720 rayons, puis ellipse ajustée | oui (ellipse) |
| `oblong_cam2_contours.py` | **contours dépliés** : image dépliée autour du centre + programmation dynamique | **non** (vrai contour) |

Mêmes touches, même écran opérateur, mêmes catégories, même calibration (`calibration_cam2.json`).

### `oblong_cam2_contours.py` — contours dépliés (nouvelle, 10/12)

Une vraie face n'est pas une ellipse parfaite (côté aplati, bosse, fente) : la version « ellipse » ne collait au bord
que d'un côté. Celle-ci suit le **vrai contour** :

1. **Guide** (Otsu du bois clair) : seulement pour trouver le centre et la taille approximative.
2. **Image dépliée** autour du centre : chaque colonne = un rayon (720, 1 tous les 0,5°), chaque ligne = une distance
   au centre (tous les 0,25 px). Le bord de la face devient une ligne presque horizontale (fenêtre 2).
3. **Bord du bois (jaune)** = le chemin qui fait le **tour complet**, passe par le plus fort « clair → sombre » et ne
   saute jamais de plus de 0,75 px d'un rayon au suivant : **programmation dynamique** (meilleur chemin exact).
   Les taches du bois ne peuvent pas l'attirer : il doit rester continu.
4. **Bord extérieur de l'écorce (orange) par la COULEUR** (corrigé le 10/12 après les vraies photos : l'écorce beige
   était parfois PLUS CLAIRE que le fond gris, l'ancien calcul en niveaux de gris coupait à travers l'écorce) :
   - couleur du fond = médiane (Lab) d'un anneau à 1,6–2,4 × le rayon de la face ;
   - ΔE = écart de couleur de chaque pixel à ce fond ; Otsu sur ΔE → pixels « colorés » (face) / « fond » ;
   - sur chaque rayon, frontière qui laisse le moins de fond dedans + le moins de couleur dehors, continue tout le tour
     (programmation dynamique), puis position sous-pixel à 50 % face / fond, puis médiane glissante (pas de dents).
   Marche que l'écorce soit plus claire OU plus foncée que le fond.
5. Là où ce bord **n'est pas vu** (côté de la tige, fond du même gris, flou) : épaisseur donnée par un **modèle lisse**
   ajusté sur les rayons où il est vu (`c0 + c2·cos 2θ + s2·sin 2θ`). **Vert** = bord de l'écorce vraiment vu.
   Vu sur moins de 20 % du tour → « écorce non mesurée », catégorie sur le bois.
6. **Mesures sur les vrais contours** : petit D = largeur minimale (pied à coulisse 360°), grand D perpendiculaire,
   surface = aire dans le contour.

**Distance et position libres (10/12)** : la face est trouvée **où qu'elle soit et quelle que soit sa taille**
(loin, près, entièrement dans l'image, dans un coin) : chaque tache claire de l'image est notée (ovale, pleine,
entourée d'un anneau plus sombre, pas trop allongée) et la meilleure gagne ; tous les réglages sont relatifs à la
taille de la face. Essais : face de 4 % à 79 % de la hauteur de l'image → bois ± 1 px, face entière ± 1,5 px.
**Aide au placement** sous l'image (écran opérateur) : TROP LOIN / TROP PRÈS / OK + jauge (zone idéale en vert :
face = 30 à 60 % de la hauteur de l'image). Réglages : `PLACE_LOIN`, `PLACE_PRES`, `PLACE_IDEAL`.
Sur la machine, le mandrin amène toujours la face au même endroit : la position sera fixe ; pour les essais à la main,
une cale en V à la bonne distance évite de chercher la position.

Fenêtres de la vue technique : 1 image · 2 **image dépliée + chemins** · 3 **épaisseur d'écorce sur 360°** (vert = vue,
orange = modèle) · 4 résultats + catégorie. ≈ 0,3 s par image.

Essais : 9 vues de synthèse → bois ± 1,2 px, face entière ± 2 px, écorce ± 1 px (sauf écorce de 3 px très floue :
non mesurée, comme il faut). Vraie image `mesure_001` : les contours suivent la forme réelle de la face.

## Le problème de la 1re version

La coupe est **en biais**. Quand la caméra 2 regarde la face bien en face, **la tige qui reste derrière se voit
aussi** : une bande d'écorce qui part de l'oblong d'un côté. La 1re version gardait « tout ce qui n'est pas le
fond » : elle prenait la face **et** la tige.

Essai sur 5 vues de synthèse (face + tige derrière, fond blanc / gris / noir, coupe de 8° à 40°) :

| | Méthode 1 « silhouette » (1re version) | Méthode 2 « bois + ellipse » (nouvelle) |
|---|---|---|
| grand D | **≈ 1200 px au lieu de 346** (la tige est comptée) | +1 px |
| petit D | +1 à +6 px | +1 px |
| surface | **× 4** | +0,6 à +1 % |
| écorce | — | ± 0,3 px |
| angle de coupe (contrôle) | — | ± 0,1° |
| fond noir | | marche (2e seuil d'Otsu) |

## La méthode 2 (conseillée)

1. **Segmentation Otsu classique du BOIS** (le plus clair de la branche) : flou 21×21, seuil d'Otsu, nettoyage 7×7 ;
   on garde la plus grosse forme claire qui **ne touche pas le bord de l'image** (le fond touche les bords, pas le bois).
   Fond sombre : un 2e seuil d'Otsu sur la partie claire. La forme est remplie (la moelle ne fait pas de trou).
2. **Bord sub-pixel bois / écorce, ancré sur l'anneau d'écorce** : sur 720 rayons, on prend le point le plus
   SOMBRE près du bord (l'anneau d'écorce), puis on revient vers le centre jusqu'à la moitié entre l'écorce et le bois
   (image non floutée). Les taches sombres du bois, plus loin, ne gênent plus.
3. **Ellipse** ajustée sur ces points (points aberrants enlevés : éclat, fente) : une coupe plane d'une tige ronde
   **est une ellipse**, donc grand D et petit D restent justes même là où l'écorce de la face touche celle de la tige.
4. **Épaisseur d'écorce** mesurée aux 2 bouts du **petit axe** (là, derrière l'écorce, il y a le fond, jamais la tige),
   par la **surface sombre** de l'anneau ÷ sa profondeur : juste même si l'anneau est fin et flou (essai : 3,45 px
   pour 3 px réels, contre 5,5 px avant). Fond plus sombre que l'écorce (fond noir) : palier de l'écorce puis 50 %.
   Un rayon n'est accepté que si le FOND contraste avec l'écorce (≥ 12 niveaux) et si le bord est NET (20 % → 80 %
   en moins de 8 px, `FLOU_MAX_PX`). Sinon : « ÉCORCE NON MESURÉE », pas d'oblong orange, catégorie sur le bois.
5. **Face entière** (écorce comprise, comme la face prédite par la caméra 1) :
   `P_ext = P_bois + 2e` · `G_ext = G_bois × P_ext / P_bois` · `S_ext = π/4 × G_ext × P_ext` ;
   contrôle : angle de coupe `a = arccos(P / G)`.

La méthode 1 reste dans le programme (touche `m`) pour comparer, et elle sert à la calibration (disque vu en entier).

## Lancer

```bash
cd ~/Desktop/vitis/Vitis_vision/camera/7test_oblong_cam2
python3 oblong_cam2.py 0                 # caméra Basler n° 0 (ou 1, ou son N° de série)
python3 oblong_cam2.py photo.png         # une photo
python3 oblong_cam2.py --dossier photos  # toutes les photos d'un dossier, les 2 méthodes → CSV + images
```

**Au démarrage : ÉCRAN OPÉRATEUR en plein écran sur l'écran tactile** (le 2e écran, trouvé avec `xrandr`) :
image avec l'oblong ORANGE (face entière, écorce comprise) et l'oblong JAUNE (bois) + ses grand D (violet) et petit D
(cyan) écrits à côté ; à droite la CATÉGORIE en gros (calculée sur l'oblong orange) et les mesures ; en bas 3 boutons
tactiles : ENREGISTRER · VUE TECHNIQUE (les 4 fenêtres) · QUITTER.
Options : `--fenetre` (fenêtre normale, pour le PC de bureau) · `--ecran-principal` (plein écran sur le 1er écran).

Touches : `e` écran opérateur / vue technique · `m` méthode 1 / 2 · `c` calibrer · `r` effacer la calibration · `s` enregistrer (photo brute + 4 fenêtres +
ligne CSV dans `sessions/`) · `a` moyenne sur 15 images (répétabilité) · `+` / `-` exposition · `q` quitter.

4 fenêtres :
1. **image + dessins** (zoom ; traits tracés APRÈS le zoom : 2 px à l'écran, `EPAIS`) : orange = oblong de la face entière (écorce comprise) ·
   jaune = oblong du bois · violet = grand D du bois · cyan = petit D du bois (valeurs écrites à côté) ·
   vert = bord mesuré · rouge = centre ;
2. **segmentation Otsu expliquée** : NOIR = plus sombre que le seuil (écorce, tige, ombre) · GRIS = plus clair
   mais rejeté (touche le bord de l'image = fond) · VERT = forme gardée (le bois) ; en dessous, l'histogramme des
   gris (échelle log) avec le seuil d'Otsu (rouge) et le 2e seuil si fond sombre (orange) : tout ce qui est à
   droite du seuil devient blanc dans le masque ;
3. **écart du bord à l'ellipse** sur 360° (plat = la face est bien une ellipse) ;
4. **résultats** + **CATÉGORIE DE L'OBLONG** en couleur (comme la caméra 1).

## Catégories

**Les mêmes que la caméra 1** (`CATEGORIES` de `vitis_ihm/methodes/profil_coupe_0p01mm.py`) : forme de l'oblong
= allongement **d1 / d2**, calculée sur l'**oblong ORANGE** (face entière, écorce comprise), sans unité :

| n° | nom | d1 / d2 |
|---|---|---|
| 1 | Rond | < 1,20 |
| 2 | Peu allongé | 1,20 à 1,45 |
| 3 | Allongé | 1,45 à 1,75 |
| 4 | Très allongé | 1,75 à 2,10 |
| 5 | Hors norme | ≥ 2,10 (à vérifier à la main) |

Le rapport d1/d2 et la catégorie sont aussi dans le CSV.

## Comment tester (dans l'ordre)

1. **Calibrer** (`c`) avec un **disque étalon vu de face** à la place de la face coupée : bout d'une tige calibrée
   coupé droit, ou pièce de monnaie. Faire 2 étalons de tailles différentes (`c` 2 fois) : la droite corrige le petit
   biais du bord.
2. **Répétabilité** : une face immobile, `a` → écart-type sur 15 images.
3. **Justesse** : 5 à 10 faces coupées, mesurer chaque face au **pied à coulisse** (grand D, petit D, épaisseur
   d'écorce), `s` à chaque fois, comparer avec `sessions/…/mesures.csv`.
4. Si une mesure est fausse : envoyer la `mesure_NNN_brute.png` (le programme la garde pour ça).

## Les 2 OBLONGS dessinés (version du 10/12 après-midi)

- **Oblong intérieur (jaune)** = ellipse ajustée sur le bord du bois trouvé (3 tours, points aberrants enlevés).
- **Oblong extérieur (orange)** = l'oblong du bois agrandi de l'écorce : même centre, même direction,
  `P_ext = P_bois + 2e`, `G_ext = G_bois × P_ext / P_bois` ; `e` est mesurée aux 2 bouts du petit axe (là où
  derrière l'écorce il y a le fond, pas la tige). Bois et écorce = 2 cylindres de même axe coupés par le même plan.
- **Toutes les valeurs affichées sont prises sur ces oblongs** (ce qui est dessiné = ce qui est mesuré) ;
  surface = π/4 × G × P ; catégorie sur l'oblong orange.
- Vue technique : petits points verts = bord de l'écorce vraiment vu (pour contrôler l'oblong). Vue opérateur : non.

## Écran opérateur : image entière + zoom

À gauche, 2 vues l'une sous l'autre :
- **CE QUE VOIT LA CAMÉRA** : l'image entière (oblongs en fin), avec un **cadre blanc « zoom »** = la partie agrandie
  en dessous ; juste sous elle, la jauge de placement (taille de la face dans l'image).
- **ZOOM sur la face** : la face agrandie (le grossissement est écrit dans le titre, ex. ×4,5), oblongs jaune / orange,
  grand D (violet) et petit D (cyan) avec leurs valeurs.

## Quel écran ?

Au démarrage, le programme affiche la liste des écrans (`xrandr`) et ouvre le plein écran sur l'écran TACTILE :
celui qui n'est pas le principal (ou, si aucun n'est marqué principal, celui qui n'est pas en (0, 0)).
Si ce n'est pas le bon : `python3 oblong_cam2_contours.py 0 --ecran HDMI-1` (nom pris dans la liste), ou une fois
pour toutes `export VITIS_ECRAN=HDMI-1`. Le toucher est aussi branché sur cet écran (`xinput map-to-output`).
En session Wayland, la fenêtre est lancée en X11 (XWayland) pour pouvoir être placée ; si le doigt agit encore sur
le mauvais écran : Paramètres → Écrans (ou se connecter en « Ubuntu sur Xorg »).

## Vraies photos du 10/12 (sessions 130256 / 130659)

- Ancienne version : orange qui coupe l'écorce à droite et zigzague en haut (écorce beige ≈ même gris que le fond).
- Nouvelle version : l'orange suit le vrai bord de l'écorce ; écorce ≈ 11 px ; 5 photos de la même branche :
  bois G 271–278 px / P 137–144 px, face G 313–334 / P 162–170, catégorie 4 à chaque fois.
- Il reste : sous la face, l'orange descend un peu dans l'ombre / le reflet de la table ; du côté de la tige
  (caméra très inclinée, angle ≈ 58–60°) la face et la tige se touchent. → caméra en face de la coupe, branche tenue
  en l'air (pas posée), fond uni.

## Ce que montre la 1re vraie image (10/12, `mesure_001_brute.png`)

- La face fait **≈ 180 px** sur 1920 : la caméra est trop loin → peu de pixels sur l'écorce (≈ 4-5 px).
- **Mise au point** pas sur la face : le bord de l'écorce s'étale sur ≈ 30 px.
- Derrière la face : tissu gris foncé + table claire → d'un côté le fond a **le même gris que l'écorce** (≈ 95 / 91).
- La branche **posée sur la table** : ombre et reflet sous la face.
→ Le bois (jaune) est bien mesuré ; l'écorce, non (aucun programme ne peut voir un bord qui n'est pas dans l'image).

## Montage de la caméra 2 (important)

- **Plus près** (ou objectif plus long) : la face doit remplir **50 à 70 % de la hauteur** de l'image.
- **Mise au point SUR la face** (et diaphragme un peu fermé pour plus de profondeur de champ).
- **Branche tenue en l'air** (mandrin), pas posée : pas d'ombre ni de reflet sous la face.
- **Fond uni clair** (carton blanc mat) derrière la face, à quelques cm : l'écorce sombre ressort partout.
- **Bien perpendiculaire à la face** : vue de biais, la face paraît plus petite (l'angle mesuré `arccos(P/G)` doit
  rester proche de l'angle de coupe réel).
- **Éclairage de face, diffus** (anneau LED) : le bois doit être nettement **plus clair** que l'écorce.
- **Fond** : blanc, gris ou noir marchent ; l'écorce est mieux mesurée sur un fond **clair** (plus de contraste
  écorce / fond aux bouts du petit axe).
- Si l'écorce n'est pas mesurée (moins de 5 rayons) : mettre son épaisseur au pied à coulisse dans `ECORCE_MM`.

## Limites connues

- Essais faits sur des **images de synthèse** seulement : à valider sur les vraies faces.
- La face doit être **plane** (une lame qui arrache le bois donne un bord irrégulier : voir la fenêtre 3).
- Le bois doit être plus clair que l'écorce : sur un bois très foncé ou sali, la segmentation du bois peut rater.
