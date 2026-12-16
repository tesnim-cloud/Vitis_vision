# Vitis_vision : machine vision 1 de Vitis Optima

Machine de préparation des greffons de vigne. Deux caméras repèrent l'endroit de la coupe sur chaque branche. Une Raspberry Pi 5 déplace la branche, la serre et la coupe.
Responsable du projet : **Tesnim**, depuis le 15/12/2026. Julien (BEBL) a écrit le programme de la RPi et le schéma électrique jusqu'à cette date.

## La machine en une image
```
 caméra 1 (avant coupe) ─┐                                    câble Ethernet direct, TCP 5005
 caméra 2 (face coupée) ─┤► PC vision (Ubuntu)  ◄────────── protocole v1 ──────────► RPi 5 ► 2 moteurs pas à pas
 écran tactile (IHM)    ─┘   192.168.10.1                                            192.168.10.2   2 électrovannes (mandrin, lame)
                              MAÎTRE : mène le cycle                                 ESCLAVE        3 galets (origine, intermédiaire, coupe)
```
Le PC décide : il envoie un ordre numéroté à la fois (0 à 10), par exemple « aller à 120 mm », « serrer », « couper ».
La RPi exécute l'ordre ou le refuse avec un code clair, et garde les sécurités locales : course, galets, mandrin serré avant la coupe, zone de coupe.

Cycle d'une branche : origine, serrage, vers la caméra 1, détection de la coupe, vers la lame, coupe, vers la caméra 2, mesure de la face coupée, retour, desserrage.

## Les dossiers
| Dossier | Contenu |
|---|---|
| [`machine/vitis_machine/`](machine/vitis_machine/README.md) | **Ce qui tourne sur la machine** : `pc/` (vision, IHM tactile, cycle, client de la RPi `rpi_v1.py`) et `protocole/` (`rpi_serveur_julien.py`, le serveur de la RPi). |
| [`rpi/`](rpi/README.md) | **Le seul programme de la RPi** : matériel, réglages (`vitis_rpi/config.py`), lancement (`service.sh`), essais de banc, tests. Guide de reprise : [`rpi/GUIDE_TESNIM.md`](rpi/GUIDE_TESNIM.md). |
| `camera/` | Essais de vision numérotés (0 à 10), jusqu'au dernier essai avant la machine. |
| `machine/` (autres sous-dossiers) | Versions précédentes de la vision et de l'IHM, gardées. |
| `connection/`, `vitis_ihm/` | Premiers essais (liaison PC ↔ RPi, première IHM), gardés. |
| [`schema_elec/`](schema_elec/README.md) | Schéma électrique WinRelais, généré par script. |
| [`memoire/`](memoire/README.md) | Mémoire du projet : matériel, décisions datées, points ouverts, historique des échanges. |

## Une seule version de chaque chose
| Quoi | Le seul endroit |
|---|---|
| Programme de la RPi | `rpi/` |
| Serveur du protocole (côté RPi) | `machine/vitis_machine/protocole/rpi_serveur_julien.py`. La RPi le lit directement là, sans copie. |
| Protocole (messages, ordres, codes d'erreur) | [`rpi/PROTOCOLE.md`](rpi/PROTOCOLE.md) |
| Réglages de la machine (course, vitesses, capteurs) | `rpi/vitis_rpi/config.py` |
| Positions caméra 1, lame, caméra 2 | `machine/vitis_machine/pc/methodes/main.py` |

## Démarrer
**Sur la RPi** (depuis `/home/bebl/Desktop/Vitis_vision/rpi`, dépôt cloné en entier) :
```
sh service.sh installer    # une fois : démarre à chaque allumage
sh service.sh maj          # après chaque git pull : vérifie, puis redémarre
sh service.sh etat         # est-ce que ça tourne ?
```

**Sur le PC vision** (depuis `machine/vitis_machine/pc/`) :
```
./lancer_vitis.sh          # caméras + IHM + liaison avec la RPi
```

**Sans la machine** (simulation de la RPi, sur n'importe quel PC, depuis `rpi/`) :
```
python3 -m vitis_rpi.main --simulation
```
Puis le client du PC sur `127.0.0.1`.

**Tests du programme de la RPi** (depuis la racine, faux matériel) :
```
python -m unittest discover -s rpi/tests
```

## Où en est le projet (16/12/2026)
- Programme de la RPi : fait, 275 tests verts, dialogue complet avec le client du PC vérifié en simulation.
- Mesures faites : sens des moteurs, 8 mm par tour, course 269 mm, capteur intermédiaire 135,8 mm.
- Reste au banc : vitesses et rampes, répétabilité de l'origine (cible 0,05 mm), temps du mandrin et de la lame, sens positif de la rotation, positions caméra 1 / lame / caméra 2.
- Détail : [`rpi/memoire/AVANCEMENT.md`](rpi/memoire/AVANCEMENT.md).

## Sécurité
- Il n'y a pas de butée mécanique après les galets de fin de course : garder la main sur l'arrêt d'urgence pendant les translations.
- L'arrêt d'urgence coupe tout, RPi comprise. Après un arrêt d'urgence : acquitter, puis refaire l'origine.
- Jamais la main dans la zone de coupe quand l'air est branché.

## Pour les sessions Claude Code
Les consignes sont dans [`CLAUDE.md`](CLAUDE.md), lu automatiquement au démarrage.
