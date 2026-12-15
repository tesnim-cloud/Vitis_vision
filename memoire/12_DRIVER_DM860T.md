# 12. Driver pas-à-pas DM860T (V3.0), StepperOnline

Les deux drivers de la machine vision 1 (U1 = driver 1 = rotation, U2 = driver 2 = translation). Modèle exact donné par Julien le 15/12/2026 : **DM860T V3.0 de StepperOnline** (omc-stepperonline.com). Les fichiers plus anciens disent « DM860H » ou « JK-DM860H » (Jkongmotor) : c'est le même nom de famille, mais **le modèle exact est le DM860T**.

Notice : [`rpi/docs/DM860T_V3.0.pdf`](../rpi/docs/DM860T_V3.0.pdf) (révision 3.0, oct. 2020). Les numéros de § ci-dessous renvoient à cette notice.

## Caractéristiques utiles
| Grandeur | Valeur | § |
|---|---|---|
| Alimentation | 18-80 V AC ou 24-110 V DC (conseillé 20-70 V AC / 30-100 V DC) ; pas de polarité | 2.1, 3.3 |
| Courant de sortie | 2,4 à 7,2 A crête (6,0 A efficace maxi) | 2.1, 7.2 |
| Fréquence des impulsions | 0 à 200 kHz | 2.1 |
| Impulsion PUL | largeur mini 2,5 µs, état bas mini 2,5 µs, 50 % conseillé | 2.1, 10 |
| DIR avant le front de PUL | mini 5 µs | 2.1, 10 |
| **ENA avant DIR** | **mini 200 ms** ; ENA non câblé par défaut | 3.1, 10 |
| Entrées PUL / DIR / ENA | optocouplées, 7 à 16 mA ; haut 4,5-5 V **ou** 24 V selon le sélecteur S2 ; bas 0-0,5 V | 3.1, 4.1 |
| ENA | 4,5-24 V = driver désactivé (moteur libre) ; 0-0,5 V = activé | 3.1 |
| Sorties | ALM (défaut) et BRK (frein) : 30 V / 100 mA maxi | 3.2 |
| Température de fonctionnement | 0 à 40 °C ; montage vertical conseillé | 2.2, 2.4 |
| Masse | environ 510 g | 2.2 |

## Interrupteurs DIP (SW1 à SW10) et sélecteur S2
Réglages des 2 drivers revérifiés par Julien le 15/12 : corrects et identiques.

| Réglage | Interrupteurs | Machine vision 1 (Julien) |
|---|---|---|
| Courant | SW1-SW3 | **4,86 A efficace = 5,83 A crête** : SW1 off, SW2 on, SW3 off (14/12) |
| Courant à l'arrêt | SW4 : off = 50 %, on = 90 % ; réduction 0,4 s après la dernière impulsion | à décider (échauffement), relevé à faire |
| Micro-pas | SW5-SW8 | **6400 pas/tr** : SW5 on, SW6 on, SW7 off, SW8 on (14/12) |
| Mode de commande | SW9 : off = PUL/DIR, on = CW/CCW | **off (PUL/DIR)** (15/12) |
| Lissage | SW10 : on = commande lissée en S, 12 ms | **on** (15/12) |
| Niveau des signaux | S2 (sur le dessus) : 24 V réglage d'usine, ou 5 V | **5 V** (Julien, 15/12) ; sortie du PCB à confirmer (B8) |

Table complète des micro-pas (§ 7.1) : 400, 800, 1600, 3200, 6400, 12800, 25600, 51200 (SW8 on) et 1000, 2000, 4000, 5000, 8000, 10000, 20000, 40000 (SW8 off).

## Autres points de la notice
- **Réglage automatique** à la mise sous tension : le driver mesure le moteur (§ 7.5). Le moteur doit donc être branché avant la mise sous tension.
- **Ne jamais brancher ni débrancher** P1, P2 ou P3 sous tension (§ 3.3, § 8) : surtension, risque de casse.
- Câbles des signaux **blindés**, à au moins 10 cm des câbles moteur (§ 3.1, § 8).
- Plusieurs drivers sur une même alimentation : un câble par driver, pas de câblage en guirlande (§ 6.1).
- **LED rouge** (§ 11) : 1 clignotement = surintensité ; 2 = surtension (> 160 V DC). Le moteur est alors libre. On réarme en coupant puis en remettant l'alimentation.
- Le lissage SW10 « on » donne un mouvement plus doux à faible résolution ; « off » répond plus vite à forte résolution (§ 7.4). Il ajoute environ 12 ms de retard : sans effet sur le nombre de pas.
- Dépannage (§ 12), « le moteur décroche à l'accélération » : courant trop faible, moteur trop petit, **accélération trop forte**, tension d'alimentation trop basse.

## Ce que ça change pour la RPi (15/12/2026)
- `MOTEUR_ENA_AVANT_DIR_S` passe de 10 ms (V3) à **200 ms** (§ 10) ; les essais aussi (`ENA_AVANT_DIR_S`).
- Les autres délais du code respectent la notice : 50 µs d'impulsion (≥ 2,5 µs), 5 ms entre DIR et le premier pas (≥ 5 µs).
- La sortie **ALM** existe : on pourrait la câbler sur une entrée libre pour détecter un driver en défaut. À décider (non câblée aujourd'hui).
- Le symbole du schéma est encore `Jkongmotor_JKDM860H` : à remplacer par un DM860T (le brochage diffère : bornes AC au lieu de +V / -V, sorties BRK et ALM en plus).
