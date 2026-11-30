# 04 · Règles de dessin

Reprises de TTK (`TTK-SCHEMA-ELEC/memoire/04_REGLES_DESSIN.md`, décisions de Julien d'octobre-novembre 2026), validées pour Vitis le 30/11 [D]. Les règles propres à Vitis s'ajoutent en fin de fichier, datées.

## Plan des folios (proposition [H], 30/11 nuit, à valider)
Une dizaine par famille, numéros qui se suivent dans la famille, trous entre familles. Dans `vitis_schema.py`, **numéro interne = numéro affiché** (pas de table `NUMFOL`) [H].

| N° | Titre | Contenu | Matériel connu ? |
|---|---|---|---|
| 01 | Page de garde | Titre, client, caractéristiques d'alimentation, logos | logo et client manquants |
| 02 | Sommaire | Liste des folios, généré | oui |
| 03 | Synoptique | Par lieu : réseau (rallonge), armoire +A1, pupitre +P1, machine +M, RPi / PC hors armoire | oui (blocs sans référence) |
| 10 | Arrivée et protection | W1, X10, sectionnement [?], QF1 différentiel, départs QF2 à QF6, terre | références manquantes |
| 11 | Prises et voyants 230 V | XD1, XD2 (option), H1, H2 | point de piquage des voyants [?] |
| 12 | Arrêt d'urgence et contacteur | S1 AU, bobine KM1, pôles KM1, contact auxiliaire (option) | référence KM1 manquante |
| 20 | 48 V, drivers et moteurs | G1, U1, U2, M1, M2, bornier, câbles | G1 et moteurs [?] |
| 21 | 24 V et électrovannes | G2, YV1 à YV4, bornier, câbles | G2 et EV [?] |
| 22 | 5 V et RPi / PCB | QF4, G3 [?], entrée 5 V du PCB, option prise | électronique [?] |
| 50 | Pupitre opérateur | AU (si pupitre), boutons, voyants RPi | électronique [?] |
| 60 | E/S RPi / PCB | MCP23017, relais 5 V, caméra, signaux DM860H, contact auxiliaire KM1 | électronique [?] |
| 70 | Plans de bornier | Générés | après le schéma |
| 80 | Liste des câbles | Générée | après le schéma |
| 85 | Implantation | Image du plan quand il sera validé | plaque [?] |
| 90 | Nomenclature | Générée | après le schéma |

Le sommaire (f02) est généré depuis cette liste et tenu à jour à chaque version.

## Mise en page (TTK)
1. **Aucune note encadrée** sur les folios. Les points à vérifier vont dans `05_POINTS_OUVERTS.md`.
2. Contenu **centré** dans le cadre (`g.centrer`) ; exception : bus et barres en haut, à la même hauteur d'un folio à l'autre.
3. **Aucun texte qui se superpose** (textes, étiquettes de câble, renvois).
4. Rendu « comme un vrai schéma » : pas de longs fils qui font le tour du folio, pas de croisements inutiles ; appareils en parallèle l'un sous l'autre.
5. Folio trop chargé : le couper en deux. Folio inutile : le supprimer.
6. Fils assez longs entre deux appareils (1600 à 2400) pour lire le numéro ; appareils d'une même chaîne dans l'axe.
7. Arrivée réseau : texte dans un cadre pointillé.
8. Appareils hors armoire : cadre pointillé avec la localisation (+M, +P1).
9. Un tableau occupe la place disponible, centré, colonnes ajustées ; pas de texte d'explication autour.

## Couleurs des conducteurs (IEC 60204-1 13.2.4)
| Fonction | Fil réel | Type dans le script |
|---|---|---|
| Puissance CA 230 V (phase) | noir | `L` Puissance |
| Neutre | bleu clair | `N` Neutre Puissance |
| Terre | vert-jaune | `PE` Conducteur terre |
| Puissance CC (48 V, phases pas-à-pas) | noir | `PDC` Autre tension DC |
| Commande CC + 24 V | bleu foncé | `24` Commande 24VDC |
| 0 V commande | bleu foncé / blanc | `0V` |
Orange : circuits exceptés (sous tension sectionneur ouvert). À reconsidérer si la RPi ou les prises restent sous tension hors coupure : [?].

## Composants (TTK)
- Affichage : **fonction + caractéristiques** ; marque et référence (champ 3) masquées sauf sur les borniers ; la donnée reste dans le symbole (nomenclature).
- Repérage : lettres de fonction + n° d'ordre, sens de l'énergie. Maître = référence fabricant ; esclaves = même repère, sans référence. Contacteur utilisé comme relais : KA.
- Noms de broches : affichés par défaut ; masqués au cas par cas sur demande de Julien.

## Bornes (TTK)
- Repère **X + n° du folio + « . » + n° de borne**, une dizaine par fonction (ex. X20.11 à X20.14 moteur M1). Un seul point (WinRelais refuse X20.1.1). Prise : XD1.
- Tout appareil hors armoire passe par un bornier. Côté armoire en haut, côté terrain en bas. Une borne par conducteur qui sort ; bornes d'un même câble à la suite.
- Bornes de terre vert / jaune : symbole `Borne_4mm_terre_vert-jaune.xsy`.

## Renvois (TTK)
- Jamais dessiné sur le fil ; texte bien placé ; renvois voisins espacés d'au moins 4,4 mm ; renvois du haut à l'horizontale, alignés.

## Potentiels de commande (TTK)
- Barres + 24 V et 0 V en haut des folios de commande, seulement sur les folios qui s'y piquent.
- Distribution TBT : un fil par appareil depuis le bornier de distribution.

## Numéros de fil (TTK, convention v2)
- Tout fil porte un numéro ; le PE est repéré par sa couleur.
- Un numéro par potentiel ; il change à chaque appareil traversé ; une borne ne le change pas.
- Format **FFNN** sans point : FF = folio de naissance ; NN par dizaine = appareil ; unité = conducteur (1 L, 4 N ; continu 1 = +, 0 = 0 V).
- Numérotation à la fin, après validation du schéma par Julien. Taille 200.

## Câbles (TTK)
- Repère dans un ovale, composition dessous ; jamais de câble de longueur nulle.
- Câbles « G » : brins numérotés sans le vert / jaune.

## Règles propres à Vitis
(aucune à ce jour)
