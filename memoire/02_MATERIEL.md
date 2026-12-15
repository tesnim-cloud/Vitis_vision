# 02 · Matériel (machine vision 1)

Source : cadrage du 30/11/2026, sauf mention. Références **déjà achetées** : à fournir par Julien (Q1 de `QUESTIONS_POUR_JULIEN.md`). Aucune référence n'est supposée achetée tant que Julien ne l'a pas dit.

Repères : proposés par l'assistant le 30/11 [H], sur la règle TTK (lettres de fonction IEC 81346-2 + n° d'ordre). À valider.

## Armoire +A1
| Repère [H] | Appareil | Référence | Statut | Remarque |
|---|---|---|---|---|
| +A1 | Coffret acier IP66, 600 × 400 × 210 mm, porte opaque, plaque de montage | RS PRO 775-5338 | [D] | Dimensions de la plaque : [?] (à relever par Julien) |
| W1 | Arrivée 230 V mono : rallonge coupée | à vérifier (section, longueur) | [D] | |
| X10 | Bornes d'arrivée L, N, PE | à vérifier | [D] borniers de distribution | |
| QS1 | Sectionnement | [?] | [?] | Fiche de la rallonge ou interrupteur-sectionneur : non tranché (05) ; défaut [H] N5 : pas de QS1, la fiche sectionne |
| QF1 | Disjoncteur différentiel 30 mA de tête | à fournir | [D] 30 mA ; type (AC, A…) [?] | |
| QF2 | Disjoncteur alimentation 48 V | à fournir | [D] un disjoncteur par alimentation | Calibre à vérifier |
| QF3 | Disjoncteur alimentation 24 V | à fournir | [D] | Calibre à vérifier |
| QF4 | Disjoncteur ligne 5 V RPi (alimentation 5 V) | à fournir | [D] ligne 5 V, option principale | Source du 5 V : [?] (alimentation 5 V dédiée ?) |
| QF5, QF6 | Disjoncteurs des prises (RPi, PC vision) | à fournir | [D] un disjoncteur par prise ; prises jugées optionnelles | |
| QF7 | Disjoncteur commande (circuit AU, bobine KM1) ; voyants retirés en v2 (15/12) | à fournir | [H] N5 (30/11) | Calibre à vérifier |
| XD1, XD2 | Prises dans l'armoire : XD1 RPi (bloc USB-C officiel), XD2 PC vision | à fournir | [D] option | Choix prise / 5 V au montage : le schéma permet les deux |
| KM1 | Contacteur de puissance, coupé par l'AU | Schneider, déjà acheté, référence à fournir | [D] | Bobine 230 V CA : à vérifier sur la référence |
| G1 | Alimentation 48 V (drivers) | [?] | [D] 48 V | NDR-240-48 utilisée sur la V2 : ne pas la supposer achetée |
| G2 | Alimentation 24 V (électrovannes) | [?] | [D] 24 V | |
| G3 | Alimentation 5 V (RPi via PCB) | [?] | [H] | Existence et modèle à confirmer |
| U1, U2 | Drivers pas-à-pas | **StepperOnline DM860T V3.0** (2 ×), notice `rpi/docs/DM860T_V3.0.pdf`, voir `12_DRIVER_DM860T.md` (avant le 15/12 : « JK-DM860H ») | [D] 15/12 | Dans l'armoire si la place le permet, sinon dehors. ENA actif (1) = moteur libre ; 0 = moteur excité ; PUL sur front descendant [D] |
| X… | Borniers de distribution, goulottes | à fournir | [D] | |

## Hors armoire
| Repère [H] | Appareil | Lieu [H] | Référence | Statut |
|---|---|---|---|---|
| M1 | Moteur pas-à-pas, rotation du mandrin (monté sur la pièce qui translate) ; sur U1 = driver 1 (v2, 15/12 : le moteur suit son driver [H], 05 B17 ; M1 était la translation en v1) | +M | NEMA 24 ou 34 [?] | [D] 2 moteurs |
| M2 | Moteur pas-à-pas, axe de translation ; sur U2 = driver 2 (v2) | +M | NEMA 24 ou 34 [?] | [D] |
| YV1, YV2 | Électrovannes à **1 bobine** 24 V CC : YV1 coupe, YV2 mandrin (repères [H] v2) | +M | [?] | [D] 09/12 : 2 EV (avant : 3 ou 4 bistables) |
| K1 | Raspberry Pi 5 + PCB indus (MCP23017, sorties relais 5 V) | hors armoire [D] | RPi 5 ; PCB : [?] | [D] |
| — | Mini PC vision | hors armoire [D] | Geekom IT13 Max, Core Ultra 9 185H, 24 Go LPDDR, SSD 512 Go [D 11/12] | [D] |
| S1 | Arrêt d'urgence (NC) | pupitre ou porte [?] | [?] | [D] |
| +P1 | Pupitre opérateur : AU, boutons, voyants pilotés par la RPi | +P1 | électronique à préciser par Julien | [D] |
| — | Caméra 1 (déclenchée par un relais du PCB) | +M | [?] | [D] |

Pas de switch Ethernet, pas de colonne lumineuse [D].

## Constaté sur les prototypes V3 (code, 30/11 nuit, tâche N2)
Source : dépôt `Vitis-Optima` (lecture seule, commit `0abe89e`). Détail : `10_CODE_RPI_PROTOTYPES.md`. **Rien de ceci n'est décidé pour la machine vision.**
| Appareil | Constaté | Source |
|---|---|---|
| PCB RPi | « indus V1 » Clean and Protech : 3 MCP23017 (0x24 relais + boutons, 0x25 DIR / ENA des 8 drivers, 0x26 entrées), 6 relais (0x24 A2..A7) + 2 relais en GPIO 16 / 20, buzzer passif 5 V (GPIO 26) | `indus_V3/config.py` l. 35-36, 105-107, 136-141, 151-152 |
| Drivers JK-DM860H | PUL en GPIO direct (17, 27), DIR / ENA par MCP 0x25 ; ENA 0 = excité ; pas de sortie d'alarme ; DIP `11011101` (4,28 A RMS, 6400 pas / tr) | `config.py` l. 134-135, 245-254, 527-542 |
| Moteurs V3 | StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, 5,0 A / phase, IP65 | `config.py` l. 526 |
| EV V2 / V3 | 1 bobine, 1 relais chacune ; relais à 0 = état sûr | `config.py` l. 147-149 |
| EV V1 | 1 distributeur 5/2 **bistable** à 2 bobines (2 relais), bobine maintenue, jamais les deux ensemble | `indus/config.py` l. 35-43 |
| Boutons, fins de course | contacts NO vers la masse, pull-up interne du MCP ; fins de course à galet | `config.py` l. 190-192, 215-219 |
| Tensions des relais, bobines d'EV, entrées des drivers | **absentes du code** : à vérifier | — |

## Symboles WinRelais (inventaire du 30/11, nuit)
Règle : un symbole CUSTOM n'est réutilisé que si la référence correspond **exactement** au matériel acheté. Librairie lue : `C:\Users\Public\Documents\Elec-CAO\sym_electrotech`.

### Réutilisables tels quels
| Appareil | Symbole | Remarque |
|---|---|---|
| U1, U2 JK-DM860H | `CUSTOM\Jkongmotor_JKDM860H_driver_pas-a-pas.xsy` | Broches +V, -V, PUL±, DIR±, ENA±, A±, B± ; copié dans `schema_elec/librairie_winrelais/` |
| Bornes | `Bornes - Standard\Borne 4 mm.xsy` | Librairie standard |
| Bornes de terre | `CUSTOM\Borne_4mm_terre_vert-jaune.xsy` | Copié dans `schema_elec/librairie_winrelais/` |

### Réutilisables si Julien confirme que c'est le matériel acheté
| Appareil | Symbole existant | À confirmer |
|---|---|---|
| G1 alimentation 48 V | `CUSTOM\MeanWell_NDR-240-48_alim_48V_240W.xsy` | NDR-240-48 achetée pour la machine 1 ? (utilisée sur la V2) |
| G2 alimentation 24 V | `CUSTOM\RSPRO_284-0491_alim_24V_240W.xsy` | Seulement si c'est ce modèle |
| QF1 différentiel | `CUSTOM\IMO_B6CR1N1630A_disj_diff_1P+N_16A_30mA.xsy` | Seulement si c'est ce modèle (type AC / A [?]) |
| QF2 à QF6 | `CUSTOM\Hager_NFT702_...2A_C`, `Hager_NFT706_...6A_C`, `Schneider_A9P71606_iDT40K_...6A_C` | Référence et calibre |
| XD1, XD2 prises | `CUSTOM\Legrand_004280_prise_2P+T_16A.xsy` | Référence des prises |

### Ne correspondent pas (ne pas réutiliser)
| Symbole | Raison |
|---|---|
| `CUSTOM\Schneider_LC1D09BD_*` | Bobine 24 V CC (BD) ; le contacteur de Vitis a sa bobine dans le circuit 230 V (phase → AU → bobine → neutre). Référence du contacteur acheté à fournir. |
| `CUSTOM\StepperOnline_34IP65-85_moteur_pas-a-pas.xsy` | NEMA 34 de TTK ; moteurs Vitis NEMA 24 ou 34 [?] (la V3 : 24IP65-30). |

Moteurs M1, M2 (N8, 01/12) : `CUSTOM\Moteur_pas-a-pas_bipolaire_generique.xsy` créé (copie du 34IP65-85 sans fabricant, référence ni couleurs de fils ; broches A+, A-, B+, B-), dans la librairie du PC et `schema_elec/librairie_winrelais/`.

### Librairie standard (sans référence fabricant)
| Appareil | Symbole |
|---|---|
| H1, H2 voyants | `Signalisation et voyants\Voyant.xsy` (X1 / X2) ou `BP & Commut & Voyants\Voyant Blanc.xsy` |
| S1 AU | `BP & Commut & Voyants\Arret urgence NC déverr tournant.xsy` (1 / 2) |
| W1 fiche de la rallonge (si sectionnement par la fiche) | `Prises de courant\Prise mâle type E-F (européenne).xsy` |

### Manquants (à créer quand la référence sera connue)
| Appareil | Raison |
|---|---|
| KM1 contacteur Schneider (bobine, pôles, contact auxiliaire) | Référence inconnue |
| G3 alimentation 5 V (si dédiée) | Modèle inconnu |
| K1 RPi 5 + PCB indus (entrée 5 V, MCP23017, relais) | Électronique à préciser par Julien |
| YV1 à YV4 électrovannes bistables 24 V (2 bobines chacune) | Référence inconnue |
| M1, M2 moteurs pas-à-pas | NEMA 24 / 34 [?] ; si StepperOnline 24IP65-30 : symbole à créer sur le modèle du 34IP65-85 |
| Pupitre +P1 (boutons, voyants RPi) | Électronique à préciser |
| Mini PC vision, caméra 1 | Hors armoire ; à dessiner ? [?] |
