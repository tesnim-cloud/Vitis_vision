# 04 · Règles de dessin

Reprises de TTK (`TTK-SCHEMA-ELEC/memoire/04_REGLES_DESSIN.md`, décisions de Julien d'octobre-novembre 2026), validées pour Vitis le 30/11 [D]. Les règles propres à Vitis s'ajoutent en fin de fichier, datées.

## Plan des folios (proposition [H], 30/11 nuit, à valider)
Une dizaine par famille, numéros qui se suivent dans la famille, trous entre familles. Dans `vitis_schema.py`, **numéro interne = numéro affiché** (pas de table `NUMFOL`) [H].

| N° | Titre | Contenu | Matériel connu ? |
|---|---|---|---|
| 01 | Page de garde | Titre, client, caractéristiques d'alimentation, logos | logo et client manquants |
| 02 | Sommaire | Liste des folios, généré | oui |
| 03 | Synoptique | Par lieu : réseau (rallonge), armoire +A1, pupitre +P1, machine +M, RPi / PC hors armoire | oui (blocs sans référence) |
| 10 | Arrivée et puissance | W1, X10, QF1 différentiel, pôles KM1, puis sous KM1 : QF2 (48 V), QF3 (24 V), QF4 (5 V), QF5 (prise RPi) ; terre (v2) | références manquantes |
| 11 | Services 230 V | Non coupés par l'AU : QF6 / XD2 (prise PC, option), QF7 commande (AU, bobine KM1) (v2) | calibres [?] |
| 12 | Arrêt d'urgence et contacteur | S1 AU (+P1), bobine KM1 ; pôles sur f10 (v2 : plus de contact auxiliaire) | référence KM1 manquante |
| 20 | 48 V, drivers et moteurs | G1, U1, U2, M1, M2, bornier, câbles | G1 et moteurs [?] |
| 21 | 24 V | G2, départ 24 V vers K1 ; bobines YV1 (coupe), YV2 (mandrin) sur f60 (v2) | G2 et EV [?] |
| 22 | 5 V | G3, départ 5 V vers K1 ; option prise XD1 (v2) | électronique [?] |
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

## Spécification v2 (nuit du 14 au 15/12, tâche N5) : écarts à la v1
Décidé par Julien le 14/12 (DECISIONS) ; mise en page [H]. La spécification v1 ci-dessous reste la base pour le reste.
- **L'AU coupe tout, RPi comprise** : sous les pôles de KM1 (f10), quatre disjoncteurs en ligne : QF2 (48 V), QF3 (24 V), QF4 (5 V), QF5 (prise RPi, option) ; renvois vers G1 (f20), G2 (f21), G3 et XD1 (f22). XD1 est dessinée sur le f22, à droite de G3.
- Contact auxiliaire de KM1, bornes X12.21 / X12.22, câble W9, cadre K1 du f12 : retirés. KM1 = pôles (f10) + bobine (f12).
- f11 = services non coupés par l'AU : QF6 → XD2 (prise PC vision, option) [H, 05 B16] ; QF7 « Disjoncteur commande (arrêt d'urgence) » → renvoi L / N vers S1 et la bobine de KM1 (f12).
- Voyants H1, H2 et bornes X11.21 / X11.22 : retirés.
- Électrovannes : YV1 = coupe, YV2 = mandrin [H, ordre des relais GPA2 / GPA3], 1 bobine 24 V CC ; toujours non dessinées (f60, PCB inconnu) ; textes du f03, du f21 et nomenclature à jour.
- f20 : U1 « Driver pas-à-pas rotation mandrin », U2 « Driver pas-à-pas translation » ; M1 = moteur de rotation, M2 = moteur de translation [H, 05 B17] ; bornes et câbles inchangés (X20.1x, W3, W5 = U1 / M1 ; X20.2x, W4, W6 = U2 / M2).
- Câbles : W1 à W8.

## Spécification v1 (nuit n° 2, tâche N5, 30/11) [H]
Pour dessiner f10, f11, f12, f20, f21, f22 sans les références (envoyées par Julien le 01/12). Choix motivés dans `DECISIONS.md` (N5) et `05_POINTS_OUVERTS.md` (B1-B10, B14). Tout est [H] et réversible.
Base : folios 10, 12, 13, 20, 21 de TTK v46 lus par calcul (`folio.py`, 30/11) ; broches relevées dans les `.xsy` de la librairie du PC.

### Règles communes v1
- Symboles : chemins relatifs à la librairie (`VITIS_LIB`). Librairie standard, sauf U1 / U2 (référence sûre) et M1 / M2 (symbole générique à créer).
- Champs : 1 repère ; 2 fonction ; 3 fabricant + référence **vide** ; 4 caractéristiques : seulement le sûr (ex. « 30 mA », « 48 V CC », « 1P+N »), sinon vide. Jamais « à vérifier » sur un folio.
- Pas de numéros de fil en v1 (numérotation après validation par Julien).
- Types de fil : `L`, `N`, `PE` (230 V) ; `PDC` (noir) pour la puissance CC seule (48 V, phases des moteurs) ; `24` / `0V` (bleu foncé) pour la commande CC : 24 V, 5 V de la RPi, signaux PUL / DIR / ENA (+ en `24`, - en `0V`), contact aux. KM1 (corrigé par N11 le 01/12 : N5 avait mis le 5 V et les signaux en `PDC`, contraire au tableau des couleurs [D] ci-dessus et à TTK v46).
- Mise en page reprise de TTK v46 : bornes au pas de 800 ; disjoncteurs alignés sur une ligne (y ≈ 5600), départs espacés de 5600 ; textes du symbole à droite (x + 1100) ; bornes vers le terrain décalées d'une sur deux (y et y + 600) pour que les repères ne se touchent pas ; appareils hors armoire dans un cadre pointillé avec le lieu (+M, +P1, « K1 hors armoire ») ; contenu centré (`g.centrer`).
- Renvois : sortie d'un départ sur un folio → entrée de l'appareil sur le folio de destination (L et N, PE si l'appareil a une borne PE).

### Symboles retenus
| Repère | Symbole | Broches |
|---|---|---|
| QF1 | `Disjoncteurs\Disj Différentiel PN.xsy` | 1→2 = N, 3→4 = L (déclencheur sur 3-4, lu au .xsy par N6) |
| QF2 à QF7 | `Disjoncteurs\Disjoncteur PN.xsy` | 1→2 = N, 3→4 = L (idem) |
| KM1 pôles | `Contacteurs\Contacteur bipolaire.xsy` | dessiné (N6) : 1/L1→2/T1 (N), 3/L2→4/T2 (L), N à gauche partout |
| KM1 bobine | `Bobines\Bobine KM.xsy` | A1, A2 |
| KM1 contact aux. | `Contacteurs\Contact NO - Contacteur - KM.xsy` | 1, 2 |
| S1 | `BP & Commut & Voyants\Arret urgence NC déverr tournant.xsy` | 1, 2 |
| H1, H2 | `Signalisation et voyants\Voyant.xsy` (comme TTK H2) | X1, X2 |
| XD1, XD2 | `Prises de courant\Prise de courant MONO armoire.xsy` | 1 = N, 2 = L, 3 = PE (en bas) |
| G1, G2, G3 | `Alimentations\Alim 230ac_24dc.xsy` | L, N, GND (PE), 2 × 24V, 2 × 0V ; noms de broches **masqués** sur G1 (48 V) et G3 (5 V) |
| U1, U2 | `CUSTOM\Jkongmotor_JKDM860H_driver_pas-a-pas.xsy` | +V, -V, PUL±, DIR±, ENA±, A±, B± |
| M1, M2 | `CUSTOM\Moteur_pas-a-pas_bipolaire_generique.xsy` **à créer par N8** : copie de `StepperOnline_34IP65-85_moteur_pas-a-pas.xsy`, champs 3 et 4 vides, nom de fichier changé ; librairie du PC **et** `schema_elec/librairie_winrelais/` (cp1252, CRLF) | A+, A-, B+, B- |
| Bornes | `Bornes - Standard\Borne 4 mm.xsy` ; terre : `CUSTOM\Borne_4mm_terre_vert-jaune.xsy` | 1, 2 |

### f10 Arrivée et puissance
- Arrivée : comme TTK (pas de symbole de fiche) : texte dans un cadre pointillé « ARRIVEE RESEAU 230 V MONO + PE - 50 Hz » et « Rallonge, fiche 2P+T (sectionnement) » ; câble W1 « 3G » (section vide), désignation « Rallonge ».
- Bornes X10.11 (terre, PE), X10.12 (N), X10.13 (L).
- QF1 « Disjoncteur différentiel de tête », champ 4 « 1P+N - 30 mA ».
- Bus L / N sous QF1 : vers KM1 pôles (à gauche) et renvoi vers f11 (à droite).
- KM1 pôles « Contacteur de puissance (AU) » : L et N ; sous KM1, QF2 « Disjoncteur alimentation 48 V » et QF3 « Disjoncteur alimentation 24 V » côte à côte ; sorties en renvoi vers G1 (f20) et G2 (f21).
- PE : de X10.11 vers une borne / barre de terre, renvois PE vers f11, f20, f21, f22.

### f11 Services 230 V
- Entrée L / N en renvoi depuis f10, bus horizontal.
- QF4 « Disjoncteur alimentation 5 V » → renvoi vers G3 (f22).
- QF5 « Disjoncteur prise RPi (option) » → XD1 « Prise RPi (option) ».
- QF6 « Disjoncteur prise PC vision (option) » → XD2 « Prise PC vision (option) ».
- QF7 « Disjoncteur commande et voyants » → H1 « Voyant intérieur : tension armoire », H2 « Voyant porte : tension armoire » (en parallèle, l'un sous l'autre) ; H2 passe par les bornes X11.21 (L) et X11.22 (N) (porte, comme TTK X12.21 / X12.22) ; renvoi L et N de QF7 vers f12.

### f12 Arrêt d'urgence et contacteur
- L de QF7 (renvoi f11) → X12.11 → câble W2 « 3G » → S1 « Arrêt d'urgence » 1-2 dans le cadre pointillé « +P1 pupitre » → W2 → X12.12 → KM1 A1 ; A2 → N (renvoi f11). PE du pupitre : X12.13 (borne de terre), 3e conducteur de W2.
- Contact auxiliaire KM1 1-2 « Option : état puissance vers RPi » → X12.21, X12.22 → câble W9 « 2 conducteurs » → cadre pointillé « K1 RPi / PCB (hors armoire, f60) ». Côté PCB non dessiné.
- Références croisées : bobine, pôles (f10) et contact aux. portent le même repère KM1 ; WinRelais les relie (« Références croisées automatique »).
- Dessiné (N7, 01/12) avec un écart : X12.11 = terre (à gauche), X12.12 = phase vers S1, X12.13 = retour vers A1 (DECISIONS, N7).

### f20 48 V, drivers et moteurs
- G1 « Alimentation 48 V CC » ; champ 4 « 48 V CC » ; L / N / PE en renvoi depuis f10.
- Paire de sortie 1 → U1 +V / -V ; paire 2 → U2 +V / -V (type `PDC`).
- U1 « Driver pas-à-pas translation », U2 « Driver pas-à-pas rotation mandrin » ; champ 4 vide (réglage DIP à fixer avec Julien).
- Moteurs : X20.11 à X20.14 (M1 A+, A-, B+, B-), X20.15 terre (blindage) ; X20.21 à X20.25 pour M2 ; câbles W3 (M1) et W4 (M2) « 4 conducteurs + blindage » ; M1 « Moteur translation », M2 « Moteur rotation mandrin » dans le cadre pointillé « +M ».
- Signaux : X20.31 à X20.36 (U1 PUL+, PUL-, DIR+, DIR-, ENA+, ENA-), X20.41 à X20.46 (U2) ; câbles W5 (U1) et W6 (U2) « 6 conducteurs + blindage » vers le cadre pointillé « K1 RPi / PCB (hors armoire, f60) ». Si le folio est trop chargé : signaux sur f60, X60.xx, et noter le report dans le suivi.
- Dessiné (N8, 01/12), signaux gardés sur f20. Écarts : sorties de G1 croisées (3 croisements, minimum) ; compositions « 4 cond. blindé » / « 6 cond. blindé » ; cadre K1 sans « f60 » ; blindage de W5 / W6 non dessiné (DECISIONS, N8).

### f21 24 V
- G2 « Alimentation 24 V CC électrovannes » ; champ 4 « 24 V CC » ; L / N / PE en renvoi depuis f10.
- +24 V → X21.11, 0 V → X21.12 → câble W7 « 2 conducteurs » → cadre pointillé « K1 RPi / PCB : relais des électrovannes (hors armoire, f60) ».
- Bobines YV1 à YV4 (2 par électrovanne bistable) : **non dessinées en v1**, reportées à f60 (commandées par les relais du PCB, électronique à fournir par Julien).

### f22 5 V
- G3 « Alimentation 5 V CC RPi » ; champ 4 « 5 V CC » ; L / N / PE en renvoi depuis f11.
- +5 V → X22.11, 0 V → X22.12 → câble W8 « 2 conducteurs » → cadre pointillé « K1 RPi / PCB : entrée 5 V (hors armoire) ».
- L'option prise (XD1 + bloc USB-C) est sur f11 : le schéma permet les deux, le choix se fait au montage.
- Dessiné (N9, 01/12) avec f21, même écart sur les deux : borne .11 = 0 V, .12 = + (broches 0V à gauche sur le symbole, pas de croisement) ; cadre K1 sans « f60 » (DECISIONS, N9).

### Câbles v1
| Câble | De → à | Composition sur le folio |
|---|---|---|
| W1 | Rallonge → X10.11-13 | 3G |
| W2 | X12.11-13 → S1 (+P1) | 3G |
| W3, W4 | X20.11-15 → M1 ; X20.21-25 → M2 | 4 conducteurs + blindage |
| W5, W6 | X20.31-36 → K1 ; X20.41-46 → K1 | 6 conducteurs + blindage |
| W7 | X21.11-12 → K1 | 2 conducteurs |
| W8 | X22.11-12 → K1 | 2 conducteurs |
| W9 | X12.21-22 → K1 (option) | 2 conducteurs |
Sections : vides sur le folio, à fixer avec les calibres (05 A8).

### Hors v1 (reporté)
f50 pupitre, f60 E/S RPi (bobines YV1 à YV4, côté PCB des signaux et du contact aux.), caméra, liaison Ethernet RPi ↔ PC (synoptique f03 seulement, B10).
