# schema_elec/librairie_winrelais/ : symboles CUSTOM utilisés par Vitis

Copie **octet pour octet** des symboles CUSTOM du PC (`C:\Users\Public\Documents\Elec-CAO\sym_electrotech\CUSTOM`) utilisés par le schéma. Détail : `README.md`.

## Règles
- cp1252 + CRLF ; `../.gitattributes` empêche la conversion. Ne rien ajouter d'autre que des `.xsy` dans `sym_electrotech/CUSTOM/`.
- Nouveau symbole : 4 textes éditables, même échelle que les existants, écrit dans le CUSTOM du PC **et** ici, puis `../outils/controles/symboles.py`.
- Référence inconnue : symbole de la librairie standard, pas de symbole CUSTOM inventé.
- Pièges (octets « · », contours) : `../../memoire/07_METHODE_TRAVAIL.md`.
