# Questions pour Julien

Questions de la nuit du 30/11/2026 (règle de nuit : pas de question en direct). Au plus 3-4 par thème, numérotées.
Pour chaque question : lecture prise par défaut cette nuit. Réponses à reporter dans le fichier du thème, `DECISIONS.md` et `JOURNAL_ECHANGES.md`.

## Thème 1 : dépôt et organisation
1. Nom du dossier : `schema_elec/` (tu avais dit « schema elec »). Je garde ? *Défaut : `schema_elec/` créé.*
2. `CLAUDE.md` à la racine : relis-le avant tout push. *Défaut : créé et commité en local, pas poussé.*
3. Tesnim est-elle prévenue de l'arrivée de `memoire/`, `schema_elec/` et `CLAUDE.md` à la racine de son dépôt ? *Défaut : rien poussé.*

## Thème 2 : données à fournir (bloquantes pour la v1)
1. Liste du matériel déjà acheté, avec marques et références exactes (contacteur Schneider, différentiel, disjoncteurs, alimentations, voyants, AU, borniers, électrovannes).
2. Dimensions de la plaque de montage du RS PRO 775-5338.
3. Logo Vitis Optima (fichier image) et nom du client pour la page de garde.
4. Électronique du pupitre et de la RPi (PCB, MCP23017, relais, entrées, niveau des signaux vers les DM860H).

## Thème 3 : choix électriques non tranchés
1. Voyants H1 / H2 : présence tension (après le différentiel) ou puissance active (après le contacteur) ? *Défaut : non dessinés en v0.*
2. Contacteur : coupe le 230 V en amont des alimentations 48 V / 24 V (probable) ou le continu en aval ? *Défaut : non dessiné en v0.*
3. Sectionnement : fiche de la rallonge ou interrupteur-sectionneur ? *Défaut : rien dessiné entre les bornes d'arrivée et le différentiel.*
4. AU : sur le pupitre ou sur la porte ? *Défaut : non dessiné en v0.*

## Thème 4 : schéma
1. Plan des folios proposé dans `04_REGLES_DESSIN.md` [H] : validé tel quel ? Je garde les numéros internes = numéros affichés (pas de table `NUMFOL` comme sur TTK).
2. Repères proposés dans `02_MATERIEL.md` [H] (QF1 différentiel, KM1 contacteur, G1 / G2 / G3 alimentations, U1 / U2 drivers, YV1 à YV4 électrovannes, K1 RPi) : d'accord ? Sur TTK les alimentations étaient T1 à T3 ; ici G (IEC 81346-2, source d'énergie).
3. Cartouche : le modèle TTK porte l'adresse « 70 BOULEVARD BEAUMARCHAIS PARIS 75011 » ; le cadrage dit BEBL à Trappes. Le modèle est repris tel quel (ta décision). On change l'adresse ?
