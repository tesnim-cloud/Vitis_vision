# 11test_calibration — test de calibration des caméras 1 et 2 (Vitis Optima)

Tesnim, 18/12/2026. Le script `test_calibration.py` mesure des étalons avec **exactement la même vision que la
machine** (il importe `machine/vitis_machine/pc/methodes/profil_coupe_0p01mm.py`, rien n'est recopié), calcule la
calibration `D_mm = a × D_px + b`, la **vérifie** sur un objet qui n'a pas servi, et mesure la **répétabilité**.

## Ce qu'il faut apporter

| Matériel | Pour | Détail |
|---|---|---|
| **Pied à coulisse numérique** (0,01 mm) | mesurer chaque étalon | mesurer chaque étalon 3 fois à l'endroit vu par la caméra, garder la moyenne |
| **3 tiges étalons cylindriques, droites, lisses** | caméra 1 (vue de côté) | diamètres qui encadrent les branches : par ex. **Ø 6, Ø 8, Ø 10 mm** (ou 12). Idéal : piges / tiges rectifiées h6, ou queues de forets. 2 servent à la calibration, la 3e au contrôle |
| **3 disques étalons** (même Ø : 6, 8, 10 mm) | caméra 2 (vue de face) | un bout de chaque tige **coupé bien droit, à 90°**, face plane et nette (ébavurée). Sombre ou mat si possible (contraste avec le fond) |
| Chiffon / gants | éviter les traces sur les étalons | les traces et la poussière changent le bord vu par la caméra |
| (option) Marqueur | repérer le sens de l'étalon | pour le remettre pareil en phase C |

Règles importantes :
- l'étalon doit être **exactement là où sera la branche** : serré dans le mandrin, chariot à la position caméra 1
  (MAINTENANCE : ORIGINE, SERRER, ±10 / ±1 mm) ; pour la caméra 2, la face du disque à la place de la face coupée ;
- **même éclairage et même exposition** que pendant la production (ne pas toucher EXPO pendant le test) ;
- un étalon qui n'est pas parfaitement rond ou droit fausse tout : si une tige est ovale (2 mesures au pied
  à coulisse à 90° différentes de plus de 0,01 mm), ne pas l'utiliser.

## Lancer (sur le MINI PC, programme de la machine FERMÉ)

Une caméra ne peut être ouverte que par un seul programme : quitter `lancer_vitis.sh` avant.

```
cd ~/Desktop/vitis/Vitis_vision/camera/11test_calibration
python3 test_calibration.py --camera 1
python3 test_calibration.py --camera 2
```
Si le verdict est OK et que tu veux que la machine utilise cette calibration :
```
python3 test_calibration.py --camera 1 --installer
python3 test_calibration.py --camera 2 --installer
```
(`--installer` écrit `calibration.json` ou `calibration_cam2.json` de la machine **seulement si les 3 phases
sont OK** ; l'ancien fichier est gardé en `.bak`.)

## Déroulé (le script guide à chaque étape)

1. **A. Calibration** : taper les Ø des étalons de calibration (ex. `6.00 10.00`). Pour chacun : le placer,
   regarder l'image en direct (la mesure en px s'affiche), **ENTRÉE dans la fenêtre**, ne plus toucher pendant
   les 30 images. → droite `a`, `b` et écart de chaque étalon.
2. **B. Validation** : taper le Ø de l'objet de contrôle (ex. `8.00`), le placer, ENTRÉE → mesuré en mm,
   comparé au pied à coulisse.
3. **C. Répétabilité** : 5 fois **retirer puis remettre** le dernier étalon (desserrer / resserrer), ENTRÉE
   → écart-type.
4. **Verdict** + fichiers dans `resultats/` : `<date>_cameraX.json` (résultats) et `.csv` (chaque image).

`q` dans la fenêtre = annuler.

## Critères (modifiables en haut de `test_calibration.py`)

| Phase | Critère OK | Si PAS OK |
|---|---|---|
| A. Calibration | chaque étalon à ≤ **0,02 mm** de la droite, au moins 2 étalons | étalon mal mesuré au pied à coulisse, ovale, sale, ou mal placé |
| B. Validation | objet de contrôle à ≤ **0,03 mm** du pied à coulisse | étalons pas à la bonne distance de la caméra, flou, éclairage différent |
| C. Répétabilité | écart-type ≤ **0,02 mm** | étalon mal tenu dans le mandrin, vibration, mise au point |

Repères : avec la calibration actuelle (0,035 mm/px), 1 px = 0,035 mm ; un bon résultat est un écart de
quelques centièmes de mm. `b` doit rester petit (≈ ± 0,1 mm) : un grand `b` = un étalon mal mesuré.

## Essai sans caméra (sur Windows par exemple)

```
python test_calibration.py --camera 1 --source photo_tige.png
```
(la même photo sert pour toutes les mesures : utile seulement pour vérifier que le script tourne.)
