# 02 · Matériel (machine vision 1)

Source : cadrage du 30/11/2026, sauf mention. Références **déjà achetées** : à fournir par Julien (Q1 de `QUESTIONS_POUR_JULIEN.md`). Aucune référence n'est supposée achetée tant que Julien ne l'a pas dit.

Repères : proposés par l'assistant le 30/11 [H], sur la règle TTK (lettres de fonction IEC 81346-2 + n° d'ordre). À valider.

## Armoire +A1
| Repère [H] | Appareil | Référence | Statut | Remarque |
|---|---|---|---|---|
| +A1 | Coffret acier IP66, 600 × 400 × 210 mm, porte opaque, plaque de montage | RS PRO 775-5338 | [D] | Dimensions de la plaque : [?] (à relever par Julien) |
| W1 | Arrivée 230 V mono : rallonge coupée | à vérifier (section, longueur) | [D] | |
| X10 | Bornes d'arrivée L, N, PE | à vérifier | [D] borniers de distribution | |
| QS1 | Sectionnement | [?] | [?] | Fiche de la rallonge ou interrupteur-sectionneur : non tranché (05) |
| QF1 | Disjoncteur différentiel 30 mA de tête | à fournir | [D] 30 mA ; type (AC, A…) [?] | |
| QF2 | Disjoncteur alimentation 48 V | à fournir | [D] un disjoncteur par alimentation | Calibre à vérifier |
| QF3 | Disjoncteur alimentation 24 V | à fournir | [D] | Calibre à vérifier |
| QF4 | Disjoncteur ligne 5 V RPi (alimentation 5 V) | à fournir | [D] ligne 5 V, option principale | Source du 5 V : [?] (alimentation 5 V dédiée ?) |
| QF5, QF6 | Disjoncteurs des prises (RPi, PC vision) | à fournir | [D] un disjoncteur par prise ; prises jugées optionnelles | |
| XD1, XD2 | Prises dans l'armoire : XD1 RPi (bloc USB-C officiel), XD2 PC vision | à fournir | [D] option | Choix prise / 5 V au montage : le schéma permet les deux |
| KM1 | Contacteur de puissance, coupé par l'AU | Schneider, déjà acheté, référence à fournir | [D] | Bobine 230 V CA : à vérifier sur la référence |
| G1 | Alimentation 48 V (drivers) | [?] | [D] 48 V | NDR-240-48 utilisée sur la V2 : ne pas la supposer achetée |
| G2 | Alimentation 24 V (électrovannes) | [?] | [D] 24 V | |
| G3 | Alimentation 5 V (RPi via PCB) | [?] | [H] | Existence et modèle à confirmer |
| U1, U2 | Drivers pas-à-pas | Jkongmotor JK-DM860H (2 ×) | [D] | Dans l'armoire si la place le permet, sinon dehors. ENA actif (1) = moteur libre ; 0 = moteur excité ; PUL sur front descendant [D] |
| H1 | Voyant intérieur armoire, 230 V | à fournir | [D] | Ce qu'il signale : [?] (05) |
| H2 | Voyant porte, 230 V | à fournir | [D] | Idem |
| X… | Borniers de distribution, goulottes | à fournir | [D] | |

## Hors armoire
| Repère [H] | Appareil | Lieu [H] | Référence | Statut |
|---|---|---|---|---|
| M1 | Moteur pas-à-pas, axe de translation | +M | NEMA 24 ou 34 [?] | [D] 2 moteurs |
| M2 | Moteur pas-à-pas, rotation du mandrin (monté sur la pièce qui translate) | +M | NEMA 24 ou 34 [?] | [D] |
| YV1 à YV4 | Électrovannes **bistables** 24 V : coupe, mandrin, puis 1 ou 2 éventuelles (saisir le sarment) | +M | [?] | [D] 3 ou 4 |
| K1 | Raspberry Pi 5 + PCB indus (MCP23017, sorties relais 5 V) | hors armoire [D] | RPi 5 ; PCB : [?] | [D] |
| — | Mini PC vision | hors armoire [D] | [?] | [D] |
| S1 | Arrêt d'urgence (NC) | pupitre ou porte [?] | [?] | [D] |
| +P1 | Pupitre opérateur : AU, boutons, voyants pilotés par la RPi | +P1 | électronique à préciser par Julien | [D] |
| — | Caméra 1 (déclenchée par un relais du PCB) | +M | [?] | [D] |

Pas de switch Ethernet, pas de colonne lumineuse [D].

## Symboles WinRelais
Inventaire : voir la section « Symboles » ci-dessous (tâche T9).
