# rpi/essais/ : essais sur le banc

Scripts d'essai de la RPi 5 (machine vision 1). Autonomes : ils ne dépendent pas du code V3.
Résultats : `resultats/`, un CSV horodaté par lancement (séparateur `;`, décimales avec un point).

## Essai 1 : fréquence maximale des impulsions PUL

Script : `essai_01_frequence_impulsions.py`. Écrit le 10/12/2026 (tâche planifiée, sans Julien).

### Pourquoi
La V3 n'a pas essayé plus de 1 324 pas/s (74,5°/s à 6400 pas/tr, `indus_V3/CHANGEMENTS_V3.md` l. 72).
Sur la vis de 1,5 mm, cela fait 0,31 mm/s. Il faut savoir ce que la RPi 5 sort proprement sur PUL.

### Calcul pas/s ↔ mm/s (vis de pas 1,5 mm, sans réducteur)
Formules : `mm/s = pas/s × 1,5 / pas_par_tour` ; `pas/s = mm/s × pas_par_tour / 1,5`.

| Réglage du driver | mm par pas | 0,1 mm = | 1 mm/s demande | 1 324 pas/s donne |
|---|---|---|---|---|
| 6400 pas/tr (DIP de la V3) | 0,000 234 | 427 pas | 4 267 pas/s | 0,31 mm/s |
| 1600 pas/tr | 0,000 938 | 107 pas | 1 067 pas/s | 1,24 mm/s |

La vitesse de translation voulue n'est pas fixée : **à définir** par Julien.
Rotation, driver 1 (sans réducteur) : `°/s = pas/s × 360 / pas_par_tour`.

### Les trois méthodes comparées
| Méthode | Principe | Ce qui est mesuré sans fil de bouclage |
|---|---|---|
| `thread_v3` | Thread Python + `lgpio.gpio_write`, comme la V3 (sleep, impulsion haute 50 µs en attente active ; `libs/moteur.py` l. 238-269) | horodatage de chaque front, gigue, retard max |
| `boucle_active` | Même chose sans `sleep` : plafond de Python | idem |
| `tx_pulse` | `lgpio.tx_pulse` : impulsions cadencées par le thread C de `lgpio` | durée totale seulement |

Ce que dit la doc `lgpio` (abyz.me.uk/lg, lue le 10/12) : `tx_pulse`, `tx_pwm` et `tx_wave` sont **cadencés par logiciel** (« software timed »), pas par le matériel. `tx_pwm` : 0,1 à 10 000 Hz. Aucune limite ni gigue chiffrée pour `tx_pulse`. Rien sur la RPi 5.
**Non testé** : PWM matériel du RP1 (`/sys/class/pwm`). Les broches PUL 17 et 27 ne sont a priori pas des sorties PWM matérielles : à vérifier. Ce serait une autre piste si `tx_pulse` ne suffit pas (changement de broche, donc de PCB).

### Avant de commencer
1. Rien à copier : les essais sont dans le dépôt, `/home/bebl/Desktop/Vitis_vision/rpi/essais/` (relevé le 14/12). Le plus simple : `rpi/lancer.py` dans Geany, F5.
2. Vérifier que `lgpio` et `smbus2` sont installés (ils l'étaient pour la V3) : `python3 -c "import lgpio, smbus2"`.
3. Arrêter le service s'il tourne (le script refuse de démarrer sinon) :
   `sudo systemctl stop vitis-optima.service`
4. Noter le réglage des DIP **SW5-SW8** de chaque driver. V3 : SW5=ON SW6=ON SW7=OFF SW8=ON = 6400 pas/tr (`config.py` l. 534). Le réglage pour 1600 pas/tr : **à lire sur l'étiquette du driver**.
5. Brochage (confirmé le 14/12) : **driver 2 = translation** (PUL GPIO 27, DIR 0x25 GPA6, ENA 0x25 GPB1) ; **driver 1 = rotation** (PUL GPIO 17, DIR 0x25 GPA7, ENA 0x25 GPB0). ENA = 1 : moteur libre. Le script déduit le driver de l'axe : il ne le demande plus.

### Partie A : sans moteur
Conseillé : **48 V des drivers coupé** (la RPi et le PCB restent alimentés). Le script met ENA = 1 de toute façon.

```
cd /home/bebl/Desktop/Vitis_vision/rpi/essais
python3 essai_01_frequence_impulsions.py a
```
Options utiles :
- `--frequences 500,1000,1324,2000,5000,10000,20000,50000` (défaut) ;
- `--methodes thread_v3,boucle_active,tx_pulse` (défaut : les trois) ;
- `--duree 2` : secondes par mesure ;
- `--largeur-us 50` : état haut de PUL (plafonné à 50 % de la période ; refusé sous 2,5 µs, fiche) ;
- `--driver` : broche PUL utilisée (défaut : driver 2, translation, GPIO 27).

**Fil de bouclage (optionnel, conseillé pour `tx_pulse`)** : il compte les impulsions réellement sorties.
- Un fil entre la broche PUL côté RPi (GPIO 27 = broche 13 du connecteur 40 points, driver 2) et une entrée libre, par exemple GPIO 22 (broche 15), avec une résistance de 1 kΩ en série par prudence.
- GPIO 22 libre sur le PCB Clean and Protech : **à vérifier** (non utilisé par la V3, mais le PCB n'est pas relevé).
- Lancer avec `--bouclage 22`.
- Limite : la relecture passe par un thread de `lgpio`. À très haute fréquence, des fronts peuvent manquer à la **relecture**, pas forcément à l'émission. Un oscilloscope ou un analyseur logique reste la mesure de référence.

À relever (le CSV le contient) : pour chaque méthode, la plus haute fréquence où `f_obtenue` ≈ `f_demandee`, gigue faible, `impulsions_manquees` = 0.

### Partie B : avec moteur, translation ou rotation
**Translation** (défaut depuis le 14/12, driver 2) : pas de butée mécanique après les galets. L'essai demande la place libre jusqu'au galet le plus proche ; chaque palier fait un ALLER puis un RETOUR du même nombre de pas, au plus cette place moins 2 mm. Les galets d'origine et de fin (lus dans `config.py`) sont surveillés toutes les 2 ms : un galet actionné coupe les impulsions, sans retour. Main sur l'AU.

**Rotation** (driver 1) : infinie, sans capteur, avec raccord tournant. Mandrin vide.

Au menu (lanceur, choix 1) : `t` = translation, `r` = rotation, puis la méthode (défaut `tx_pulse`).
```
python3 essai_01_frequence_impulsions.py b --axe translation --methode tx_pulse
python3 essai_01_frequence_impulsions.py b --axe rotation --methode tx_pulse
```
1. Translation : mesurer la place jusqu'au galet le plus proche, la taper, puis `TRANSLATION`. Faire un trait fin sur le chariot et un repère fixe en face (ou un comparateur).
2. Rotation : taper `ROTATION`, repère sur le mandrin.
3. Pour chaque palier, taper une fréquence en pas/s, croissante. Rampe en S (2 s, comme la V3), palier (3 s), rampe miroir. Translation : aller puis retour du même nombre de pas. Rotation : nombre entier de tours (au moins 5).
4. Répondre : revenu exactement au repère ? bruit ou décrochage ? Un repère décalé = pas perdus.
5. `q` pour finir. **Ctrl+C arrête tout de suite** (moteur libéré).

Options : `--methode thread_v3|boucle_active|tx_pulse` (défaut `tx_pulse` depuis le 14/12 : `thread_v3` saccade au-dessus de ~4000 pas/s), `--tours 5`, `--rampe-s 2`, `--palier-s 3`, `--dir 0`.
Avec `tx_pulse`, la rampe devient un escalier de marches à 5 % d'écart ; le nombre de pas reste exact.

Le moteur reste excité entre les paliers (une remise sous tension décale le rotor, `CHANGEMENTS_V3.md` l. 74). Il est libéré à la fin.

### Sécurités du script
- Refuse de démarrer si `vitis-optima.service` tourne.
- Au démarrage : relais (0x24 port A) à 0, ENA des 8 drivers à 1, DIR à 0, PUL à 0.
- Arrêt unique dans le `finally` : PUL à 0 (et `tx_pulse` arrêté), ENA des 8 drivers à 1, relais à 0. Sur Ctrl+C, SIGTERM, fermeture de la fenêtre.
- Translation : aller-retour borné, galets surveillés toutes les 2 ms.

### Ce qui est vérifié, ce qui ne l'est pas
| Point | État |
|---|---|
| Script lancé en `--simulation` sur le PC Windows (Python 3.15) : parties A et B, les 3 méthodes, Ctrl+C et SIGTERM | vérifié le 10/12/2026 |
| Chiffres de la simulation | **sans valeur** : faux matériel, horloge du PC |
| Fonctionnement sur la RPi 5 réelle, avec `lgpio` réel | **non vérifié** |
| Brochage (PUL 17 / 27, DIR, ENA, MCP 0x24 / 0x25) | repris de la V3, **à vérifier** sur le PCB du 10/12 |
| `tx_pulse`, `tx_room`, `tx_busy`, `callback` de `lgpio` sur RPi 5 | d'après la doc, **non essayé** |
| GPIO 22 libre pour le bouclage | **à vérifier** |
| Fréquence maximale acceptée par le DM860H | **à vérifier** sur la fiche |
| Lancement : `python3 essai_01_frequence_impulsions.py --help` | affiche toutes les options |

### Simulation sur PC
```
python essai_01_frequence_impulsions.py --simulation a
python essai_01_frequence_impulsions.py --simulation b --driver 2
```
Les CSV de simulation finissent par `_simulation.csv` et ne sont pas commités (`.gitignore`).
