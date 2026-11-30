# Librairie WinRelais (symboles CUSTOM utilisés par Vitis)

Copie **octet pour octet** des symboles CUSTOM du PC (`C:\Users\Public\Documents\Elec-CAO\sym_electrotech\CUSTOM`) **utilisés par le schéma Vitis**. Pas la librairie entière (celle de TTK est dans le dépôt TTK).
Fichiers en cp1252, fins de ligne CRLF ; `schema_elec/.gitattributes` empêche git de les convertir.
Contrôle : `outils/controles/symboles.py` (chaque fichier d'ici identique à celui du PC ; format des contours).

| Symbole | Utilisé pour | Depuis |
|---|---|---|
| `Jkongmotor_JKDM860H_driver_pas-a-pas.xsy` | U1, U2 (drivers) | 30/11, copié du PC (identique à TTK) |
| `Borne_4mm_terre_vert-jaune.xsy` | bornes de terre | 30/11, copié du PC |

## Nouveau symbole
Créer le `.xsy` (4 textes éditables : repère ; fonction ; fabricant + référence ; caractéristiques / réglage ; même échelle que les existants), l'écrire dans le dossier CUSTOM du PC **et** ici, en cp1252 + CRLF, puis lancer `symboles.py`. Pièges : `memoire/07_METHODE_TRAVAIL.md`.

## Installer sur un autre PC
Copier `librairie_winrelais\sym_electrotech\CUSTOM\*.xsy` dans `C:\Users\Public\Documents\Elec-CAO\sym_electrotech\CUSTOM\`.
