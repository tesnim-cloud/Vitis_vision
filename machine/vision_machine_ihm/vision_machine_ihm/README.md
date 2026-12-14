# vision_machine_ihm : programme PC vision (Tesnim) pour la machine Vitis Optima

Programme du mini PC vision. Il parle à la Raspberry Pi de Julien avec le **protocole RPi ↔ PC vision v1 (10/12/2026)** et à l'IHM tactile (C#).
Emplacement : `Vitis_vision/machine/vision_machine_ihm/`.

## Principe
- **L'IHM C#** (écran tactile) affiche et transmet les appuis. Elle ne parle jamais à la RPi.
- **Ce programme Python** (un seul processus) pilote les caméras, fait les mesures, déroule le cycle. C'est le **seul client** de la RPi.
- **La RPi** exécute les ordres 0 à 10 du protocole v1 et refuse ce qui est dangereux.

```
IHM C#  <--TCP 127.0.0.1:5010-->  serveur_ihm.py --+-- cycle.py (fil du cycle) -- vision.py (caméras 1 et 2)
                                                   +-- client_rpi.py  <--TCP 192.168.10.2:5005-->  RPi (Julien)
```

## Fichiers
| Fichier | Rôle |
|---|---|
| `main.py` | point d'entrée : démarre le client RPi, la surveillance de liaison, le serveur IHM et le cycle |
| `config.py` | tous les réglages (adresses, positions mesurées au banc, pas de rotation, délais) |
| `client_rpi.py` | protocole v1 : HELLO, PING toutes les 1 s, fil de lecture, fonctions bloquantes (`translation_abs`, `coupe`…), exception `ErreurRPi` sur `ERR` |
| `cycle.py` | le cycle d'une branche, dans son propre fil |
| `vision.py` | frontière avec la vision : `VisionSimulee` (fausses mesures) et `VisionReelle` (à brancher) |
| `serveur_ihm.py` | passerelle avec l'IHM C# : boutons → ordres RPi, état → affichage |
| `simulateur_rpi.py` | fausse RPi qui suit le protocole v1, pour essayer sans la machine |
| `ihm_console.py` | IHM de test en mode texte (remplace l'IHM C# pour les essais) |

## Lancer
Python 3.10 ou plus, aucune bibliothèque à installer pour le simulateur.
```
python main.py --simulateur        # tout simulé : RPi + vision
python ihm_console.py              # dans un 2e terminal : taper origine, puis depart
python main.py --vision-simulee    # vraie RPi, fausses mesures (essais de mouvements)
python main.py                     # vraie RPi + vraie vision (VisionReelle à brancher)
```
Essayé sur le simulateur : origine, cycle complet, ARRÊT pendant le cycle (E23), liaison coupée (E24), défaut puis acquittement, id renvoyé (§ 6.3), refus E10 / E13 / E14.

## Ordres envoyés pendant un cycle
| Étape | Ordre RPi |
|---|---|
| Origine si `origine_faite` est faux | 1 |
| Serrage | 5 |
| Angle à zéro | 10 |
| Vers la caméra 1, puis corrections (3 au plus) | 2, puis 3 |
| Analyse en rotation : 26 × 10°, image après chaque `DONE` | 4 |
| Meilleur angle | 4 |
| Vers la lame | 2 |
| Coupe | 7 |
| Face coupée devant la caméra 2 | 2 |
| Retour au chargement, libération | 2, puis 6 |

## Boutons de l'IHM
| Bouton | Ordre(s) RPi | Actif quand |
|---|---|---|
| ARRÊT | 8 | toujours, même pendant un ordre |
| Départ cycle | le cycle ci-dessus | RPi `PRET`, origine faite, pas de cycle |
| Origine | 1, puis 2 vers le chargement | RPi `PRET`, pas de cycle |
| Serrer / Desserrer | 5 / 6 | RPi `PRET`, pas de cycle |
| Zéro rotation | 10 | RPi `PRET`, pas de cycle |
| Déplacement manuel | 3 (±50 mm max) / 4 (±90° max) | RPi `PRET`, pas de cycle (origine faite pour la translation) |
| Acquitter | 9 | RPi en `DEFAUT` |

## Messages IHM ↔ Python (pour l'IHM C#)
Un objet JSON par ligne, UTF-8, terminé par `\n`.

IHM → Python :
```json
{"type": "BOUTON", "nom": "DEPART"}
{"type": "BOUTON", "nom": "JOG_TRANSLATION", "valeur": 1.0}
{"type": "DEMANDE_ETAT"}
```
Python → IHM :
```json
{"type": "ETAT_RPI", "connecte": true, "etat": {"mode": "PRET", "position_mm": 120.0, "...": "..."}}
{"type": "BOUTONS", "actifs": ["ARRET", "DEPART", "ORIGINE"]}
{"type": "CYCLE", "etape": "rotation", "texte": "Rotation 4/26"}
{"type": "RESULTAT", "camera1": {}, "camera2": {}, "categorie1": "A", "categorie2": "A", "meme_categorie": true}
{"type": "ERREUR", "source": "RPi", "code": "E11", "texte": "position 512.0 mm hors course (0 à 380.2 mm)"}
{"type": "EVT", "code": "PROGRESSION", "detail": {"position_mm": 87.5}}
```

## Sûreté de fonctionnement
- **Si l'IHM plante**, les `PING` continuent et la machine ne s'arrête pas.
- **Si ce programme plante**, les `PING` cessent : la RPi s'arrête au bout de 3 s (`E24`) et le mandrin reste serré.
- **Après une coupure**, la reconnexion est automatique toutes les 2 s, avec la même `session`. Le cycle ne repart jamais seul.

## Reste à faire
- [ ] Remplir les valeurs `[BANC]` de `config.py` (positions caméra 1, lame, caméra 2, chargement ; stabilisation).
- [ ] Vérifier au banc les **signes** des corrections dans `cycle.py` (repérés `[BANC]`).
- [ ] Brancher `VisionReelle` sur `profil_coupe_0p01mm.py` (caméra 1) et sur le programme de l'oblong (caméra 2).
- [ ] Julien : confirmer les bornes des déplacements manuels et les noms des capteurs dans `capteurs`.
- [ ] Remplacer `client_rpi.py` par le module `rpi/client_pc/` de Julien quand il sera prêt, si on préfère le sien (mêmes fonctions).
