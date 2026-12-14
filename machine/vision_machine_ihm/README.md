# vision_machine_ihm : machine Vitis Optima (PC vision + RPi)

Ajoute la MACHINE (RPi de Julien, protocole v1) à la vision qui marche déjà, **sans la modifier**.
La vision est lue dans `..\classification_diametre\methodes\` (profil_coupe_0p01mm.py, classification.py, VitisIHM).

## Les 4 fichiers
| Fichier | Où il tourne | Rôle |
|---|---|---|
| `main.py` | PC | Démarre tout : liaison RPi, Machine (cycle, boutons, réglages `[BANC]`), puis votre vision telle quelle |
| `serveur_ihm.py` | PC | Votre pont avec l'IHM C# (port 5055) + touches machine + lignes « MACHINE : … » dans l'IHM |
| `rpi_v1.py` | PC | Seule liaison avec la RPi : HELLO, PING, ordres 0 à 10, ACK / DONE / ERR |
| `rpi_serveur_julien.py` | RPi | Pour Julien : protocole v1 fait, fonctions matériel `A FAIRE (Julien)` à écrire |

```
IHM C# ⇄ (5055) ⇄ serveur_ihm.py ⇄ main.py ⇄ rpi_v1.py ⇄ (TCP 5005) ⇄ rpi_serveur_julien.py ⇄ moteurs / EV
                        ↑ chaque image de la vision (classification_diametre)
```

## Lancer
```
python main.py 1 --cam2 0                    vraie RPi (192.168.10.2)
python main.py 1 --cam2 0 --sans-rpi         vision seule
```
Essai sans machine, sur le PC (2 terminaux) :
```
python rpi_serveur_julien.py --simule
python main.py 1 --cam2 0 --rpi 127.0.0.1
```

## Touches machine (clavier du C# en ADMIN)
`d` départ cycle · `x` ARRÊT · `h` origine · `m` / `n` serrer / desserrer · `z` zéro rotation · `e` acquitter ·
`w` / `b` ±1 mm · `t` / `y` ±10°

## Avant la vraie machine
1. Programme de Julien lancé sur la RPi ; PC en 192.168.10.1 sur l'Ethernet.
2. Caméra 1 calibrée (touche `c`).
3. Valeurs `[BANC]` en haut de `main.py` mesurées.
4. Essais manuels (`h`, `m`/`n`, `w`/`b`, `t`/`y`) avant le premier `d`, AU à portée de main.
