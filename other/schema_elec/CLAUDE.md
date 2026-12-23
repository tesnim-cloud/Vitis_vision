# schema_elec/ : schéma électrique (Julien, BEBL ; repris par Tesnim le 15/12/2026)

Schéma WinRelais de la machine vision 1 (armoire +A1, pupitre +P1), plus tard peut-être de la machine de tri.
Le schéma est **généré** par `outils/vitis_schema.py` ; méthode reprise de TTK. Détail : `README.md`.

## Sous-dossiers (chacun a son CLAUDE.md)
- `outils/` : script du schéma et bibliothèque d'écriture .xrs ; `outils/controles/` : contrôles par calcul.
- `schema/` : modèle, versions générées, releases reçues de WinRelais, images.
- `librairie_winrelais/` : symboles CUSTOM utilisés, copie du PC.
- `implantation/` : générateur du dossier d'implantation (copié de TTK, pas encore adapté).

## Règles
- Ne jamais modifier un .xrs à la main ; une retouche va dans le script.
- Contrôle : `sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA`, tout à 0. Pas d'aperçu image. Pas de note encadrée.
- Version générée seulement à la demande de la personne responsable (Tesnim depuis le 15/12/2026).
- Contexte, règles de dessin, points ouverts : `../memoire/` (README, 07, 04, 05).
