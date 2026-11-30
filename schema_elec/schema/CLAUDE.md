# schema_elec/schema/ : fichiers .xrs WinRelais

## Dossiers
- `modele/SCHEMA_ELEC_VITIS.xrs` : modèle (en-tête, folio de garde). **Ne jamais modifier.**
- `generes/release/` : la dernière version seule (+ `_verification.md`, nomenclature).
- `generes/old/` : versions précédentes (`git mv`).
- `generes/brouillon/` : essais non demandés par Julien (base de discussion).
- `recus/` : releases ouvertes et réenregistrées par WinRelais (`AAAA-MM-JJ_vNN_ouverte_WinRelais.xrs`).
- `images/` : images posées par le script (logo BEBL ; logo Vitis Optima à fournir).

## Règles
- Aucun .xrs modifié à la main : tout vient de `../outils/vitis_schema.py`.
- Avant de passer une release dans `old/` : `git status`. Si WinRelais l'a réenregistrée : copie dans `recus/`, comparaison (`retouche.py`), reprise dans le script, `git checkout` du fichier.
- Nom : `VITIS_AAAA-MM-JJ_vN.xrs`. Format .xrs : UTF-8 BOM, CRLF (`.gitattributes`).
- Boucle d'une version : `../../memoire/07_METHODE_TRAVAIL.md`.
