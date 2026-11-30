# 08 · Implantation de l'armoire

## Données
- [D] Coffret RS PRO 775-5338 : acier, IP66, 600 × 400 × 210 mm, porte opaque, plaque de montage.
- [?] Dimensions de la plaque de montage : à relever par Julien.
- [D] Les 2 DM860H dans l'armoire si la place le permet, sinon dehors. Place et dissipation à vérifier (05, B7 / D4).
- [D] Borniers de distribution et goulottes.

## Générateur
- Modèle : TTK `implantation/generateur/` (`extraire.py` lit la release + `saisie.json` → `donnees.json` ; `generer.py` + `svg.py` → PDF via Edge ; vérification sans chevauchement).
- Copié dans `schema_elec/implantation/generateur/` le 30/11 (nuit), **non adapté** : il contient les données et la mise en page de TTK (armoire, rails, boîte +BJM). Adaptation après les dimensions de la plaque et la liste du matériel.
- `saisie.json` (TTK) : rails, bornes, types de bornes, câbles. La nomenclature et la liste des câbles du schéma la lisent : une `saisie.json` Vitis sera à créer.
