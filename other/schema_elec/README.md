# schema_elec : schéma électrique de la machine vision 1

Schéma de l'armoire +A1 et du pupitre +P1, sous **WinRelais 2.6b Expert**. BEBL, dessinateur Julien Thro (THRO.J).
Le schéma n'est pas dessiné à la main : il est **généré** par `outils/vitis_schema.py`, puis ouvert et relu dans WinRelais. Méthode reprise du projet TTK.
Contexte et règles : `../memoire/` (README, puis 07, 04, 05).

## État (30/11/2026)
| | |
|---|---|
| Version | Aucune release. Brouillon **v0** (nuit du 30/11) : `schema/generes/brouillon/VITIS_2026-11-30_v0.xrs` (garde, sommaire, synoptique) |
| Contrôles du v0 | tout à 0 (0 problème, 0 erreur au verifier, 0 chevauchement) |
| En attente | Références du matériel acheté, plaque, électronique RPi / pupitre, logo : `../memoire/QUESTIONS_POUR_JULIEN.md` |

## Arborescence
| Dossier | Contenu |
|---|---|
| `outils/` | `vitis_schema.py` (le schéma), `xrs_gen.py` (écriture .xrs), `xrs_tool.py` (verifier, nomenclature WinRelais), `xrs_chevauchements.py`, `xrs_numeros.py`, `nomenclature.py` ; copiés de TTK le 30/11 |
| `outils/controles/` | `tout.sh` (génère + tout contrôle), `symboles.py`, `cadres.py`, `textes.py`, `bornes.py`, `bbox.py`, `folio.py`, `retouche.py`, `centrage.py` |
| `outils/librairie/` | Copie de secours des symboles de TTK (le script lit la librairie du PC via `VITIS_LIB`) |
| `librairie_winrelais/` | Symboles CUSTOM utilisés par Vitis, copie octet pour octet du PC |
| `schema/modele/` | `SCHEMA_ELEC_VITIS.xrs` : modèle (copie du modèle TTK, titre changé), **à ne jamais modifier** |
| `schema/images/` | Images posées par le script (logo BEBL ; logo Vitis Optima à fournir) |
| `schema/generes/release/` | La dernière version seule (+ vérification, nomenclature) |
| `schema/generes/old/` | Versions précédentes |
| `schema/generes/brouillon/` | Essais non demandés par Julien (base de discussion) |
| `schema/recus/` | Releases ouvertes et réenregistrées par WinRelais (retouches de Julien) |
| `implantation/generateur/` | Générateur d'implantation copié de TTK, **pas encore adapté** ; `saisie.json` Vitis vide ; `saisie_TTK_exemple.json` = structure de TTK |

## Générer et contrôler
Contrôle complet d'un essai (depuis la racine du dépôt) :
```
sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA
```
Version (à la demande de Julien seulement) :
```
cd schema_elec/outils
export PYTHONIOENCODING=utf-8 VITIS_LIB='C:\Users\Public\Documents\Elec-CAO\sym_electrotech' VITIS_DATE=JJ/MM/AAAA
python vitis_schema.py ../schema/generes/release/VITIS_AAAA-MM-JJ_vN.xrs
python xrs_tool.py verifier <fichier.xrs> > <fichier>_verification.md
python xrs_tool.py nomenclature <fichier.xrs> > <fichier>_nomenclature.csv
```
Avant de passer l'ancienne release dans `old/` : `git status`. Si WinRelais l'a réenregistrée : copie dans `schema/recus/AAAA-MM-JJ_vNN_ouverte_WinRelais.xrs`, comparaison (`outils/controles/retouche.py`), reprise des retouches dans le script, puis `git checkout` du fichier généré.
