# schema_elec/outils/ : génération du schéma

## Fichiers clés
- `vitis_schema.py` : le schéma Vitis (folios). Seul fichier à modifier pour changer le schéma.
- `xrs_gen.py` : classe `Gen` (symboles, fils, renvois, textes, câbles, écriture, `check()`).
- `xrs_tool.py` : `verifier`, `nomenclature`, `resume` ; `xrs_edit.py` : lecture / écriture sûre.
- `xrs_chevauchements.py`, `xrs_numeros.py` : contrôles appelés par `controles/tout.sh`.
- `nomenclature.py` : f80 / f90, lit `../implantation/generateur/saisie.json` ; appelé en fin de `vitis_schema.py` (f70 = plans de bornier, dans `vitis_schema.py`).
- `librairie/` : copie de secours des symboles de TTK ; le script lit la librairie du PC (`VITIS_LIB`).
- `controles/` : voir son CLAUDE.md.

## Règles
- Copiés de TTK le 30/11 ; écarts listés dans `../../memoire/07_METHODE_TRAVAIL.md` (section Outils).
- Fichiers CRLF : remplacements par petit script Python (`assert t.count(a) == 1`), fins de ligne gardées.
- Scripts Python dans des fichiers, pas en heredoc (« \ » devient « \ »).
- Variables : `VITIS_LIB`, `VITIS_DATE`, `PYTHONIOENCODING=utf-8`.
