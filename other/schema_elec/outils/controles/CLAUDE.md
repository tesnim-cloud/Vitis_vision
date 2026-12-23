# schema_elec/outils/controles/ : contrôles par calcul

## Fichiers clés
- `tout.sh` : génère un essai et lance tous les contrôles. Depuis la racine du dépôt :
  `sh schema_elec/outils/controles/tout.sh <scratchpad>/essai.xrs JJ/MM/AAAA`
- `symboles.py` : symboles CUSTOM du dépôt identiques à ceux du PC ; format des contours.
- `cadres.py`, `textes.py`, `bornes.py`, `bbox.py`, `centrage.py` : géométrie, textes, bornes.
- `folio.py` : lecture d'un folio (aussi sur une release de TTK, en lecture seule).
- `retouche.py` : compare une release réenregistrée par WinRelais à la release générée.

## Règles
- Attendu : 0 problème, 0 erreur au verifier, 0 chevauchement, cadres 0, textes 0, bornes 0, symboles 0.
- Un dessin qui ne passe pas à 0 n'est pas commité ; l'écart est consigné dans la mémoire.
- Essais dans le scratchpad, jamais dans `schema/generes/` sauf version demandée.
- Pas d'aperçu image : contrôle par calcul seulement.
