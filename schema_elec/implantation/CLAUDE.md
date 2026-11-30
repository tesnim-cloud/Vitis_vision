# schema_elec/implantation/ : dossier d'implantation de l'armoire

## Fichiers clés
- `generateur/extraire.py` : lit la dernière release (`../schema/generes/release/`) et `saisie.json`, écrit `donnees.json`.
- `generateur/generer.py`, `svg.py` : PDF d'implantation via Edge.
- `generateur/saisie.json` : rails, bornes, types de bornes, câbles de Vitis (vide au 30/11). Lu aussi par `nomenclature.py` et `bornes.py`.
- `generateur/saisie_TTK_exemple.json` : structure de TTK, exemple seulement.

## Règles
- Copié de TTK, **pas encore adapté** : il contient la mise en page de TTK. Adaptation après les dimensions de la plaque et la liste du matériel.
- Aucune valeur inventée dans `saisie.json`.
- Contexte : `../../memoire/08_IMPLANTATION.md`.
