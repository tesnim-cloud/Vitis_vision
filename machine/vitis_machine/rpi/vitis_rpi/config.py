# -*- coding: utf-8 -*-
"""
config.py : seul fichier de réglage du programme de la RPi 5 (machine vision 1).

Aucun numéro de broche, aucune durée, aucune adresse, aucune vitesse ailleurs
dans le code. Les autres modules font `from vitis_rpi import config as cfg`.
Logique : rpi/LOGIQUE.md. Interface avec le PC : rpi/PROTOCOLE.md.

Sources (lecture seule) :
  « V3 l. N »  = Vitis-Optima/indus_V3/config.py, ligne N ;
  « D jj/mm »  = memoire/DECISIONS.md, entrée de ce jour ;
  « P § N »    = rpi/PROTOCOLE.md, paragraphe N ;
  « [H] »      = choix de l'assistant, réversible.
Toute valeur marquée « à vérifier » est listée dans A_VERIFIER (fin de fichier)
et affichée au démarrage. Elle se relève au banc (essais de rpi/essais/).

verifier_config() contrôle la saisie AVANT tout accès au matériel.
"""

from __future__ import annotations

from pathlib import Path

# ═══════════════════════════════════════════════════════════════════════════
#  VOCABULAIRE (chaînes canoniques)
# ═══════════════════════════════════════════════════════════════════════════

AXE_TRANSLATION = "translation"   # M1, vis trapézoïdale (D 09/12)
AXE_ROTATION = "rotation"         # M2, sur le chariot, sans capteur (D 09/12)
AXES = (AXE_TRANSLATION, AXE_ROTATION)

CAPTEUR_ORIGINE = "fdc_origine"          # noms repris de P § 7 (champ "capteurs")
# Galet du bout côté lame : « fin » renommé « coupe » (Julien, 15/12). Le protocole v1 et le
# fichier de Tesnim l'appellent encore "fdc_fin" : traduit dans materiel_tesnim.lire_capteurs.
CAPTEUR_COUPE = "fdc_coupe"
CAPTEUR_INTERMEDIAIRE = "intermediaire"
CAPTEURS = (CAPTEUR_ORIGINE, CAPTEUR_COUPE, CAPTEUR_INTERMEDIAIRE)

EV_MANDRIN = "mandrin"
EV_COUPE = "coupe"
EVS = (EV_MANDRIN, EV_COUPE)

CONTACTS = ("NO", "NF")


# ═══════════════════════════════════════════════════════════════════════════
#  PROTOCOLE ET LIAISON AVEC LE PC  (P § 2, § 4.5)
# ═══════════════════════════════════════════════════════════════════════════

VERSION_PROTOCOLE = 1                  # P § 4.1
ADRESSE_ECOUTE = "192.168.10.2"        # P § 2 : Ethernet seulement [H] ; [C] code de Tesnim
PORT_ECOUTE = 5005                     # P § 2 ; [C] connection/test_msg/
TAILLE_MAX_LIGNE_OCTETS = 65536        # P § 2 : 64 Kio [H]
CHIEN_DE_GARDE_S = 3.0                 # P § 4.5 : sans message du PC → arrêt, E24 [H]
DELAI_HELLO_S = 5.0                    # [H] connexion sans HELLO fermée après ce délai (revue N10)
PERIODE_PROGRESSION_S = 0.5            # P § 4.4 : EVT PROGRESSION [H]

# duree_max_s de l'ACK = durée calculée × facteur + marge [H] (P § 4.3).
DUREE_MAX_FACTEUR = 1.5
DUREE_MAX_MARGE_S = 5.0


# ═══════════════════════════════════════════════════════════════════════════
#  BUS I2C ET TROIS MCP23017  (PCB Clean and Protech de la V3, D 10/12)
# ═══════════════════════════════════════════════════════════════════════════

I2C_BUS_ID = 1                         # V3 l. 79 (/dev/i2c-1)
I2C_FREQUENCE_ATTENDUE_HZ = 400_000    # V3 l. 85-90 (réglée dans /boot/firmware/config.txt)
I2C_RETRIES = 2                        # V3 l. 95 : nouvelles tentatives, puis E30
I2C_RETRY_DELAY_S = 0.005              # V3 l. 96
RELECTURE_CONFIG_MCP_PERIODE_S = 2.0   # V3 l. 98-102 : un MCP peut perdre sa configuration

MCP_RELAIS_ADDR = 0x24     # V3 l. 105 : port A = relais (A2..A7), port B = entrées B0..B5
MCP_DRIVERS_ADDR = 0x25    # V3 l. 106 : port A = DIR drivers 1..8 (A7..A0), port B = ENA (B0..B7)
MCP_ENTREES_ADDR = 0x26    # V3 l. 107 : port A = entrées A4..A7, port B = entrées B0..B4

# (port A, port B). IODIR : 1 = entrée. GPPU : pull-up. Un port = une direction.
MCP_IODIR = {0x24: (0x00, 0xFF), 0x25: (0x00, 0x00), 0x26: (0xFF, 0xFF)}   # V3 l. 113-117
MCP_GPPU = {0x24: (0x00, 0xFF), 0x25: (0x00, 0x00), 0x26: (0xFF, 0xFF)}    # V3 l. 114-118

# Entrées réellement câblées sur le PCB : (MCP, port) → bits. V3 l. 187-188. Ne pas modifier.
ENTREES_CABLEES = {(0x24, "B"): range(0, 6), (0x26, "A"): range(4, 8), (0x26, "B"): range(0, 5)}
# Relais câblés sur 0x24 A2..A7 ; A0 et A1 ne sortent nulle part. V3 l. 151-152.
RELAIS_CABLES = range(2, 8)


# ═══════════════════════════════════════════════════════════════════════════
#  GPIO DIRECTS  (RPi 5, numérotation BCM)
# ═══════════════════════════════════════════════════════════════════════════

GPIO_CHIP_CANDIDATS = (4, 0)    # V3 l. 129 : gpiochip4 puis gpiochip0
GPIO_CHIP_LIBELLE = "rp1"       # V3 l. 130
# Sorties présentes sur le PCB, non utilisées, maintenues à 0 : relais GPIO 16 et 20
# (V3 l. 141), buzzer GPIO 26 (V3 l. 136 ; aucun buzzer sur la machine vision, [H]).
GPIO_SORTIES_A_ZERO = (16, 20, 26)


# ═══════════════════════════════════════════════════════════════════════════
#  DRIVERS DM860T V3.0, StepperOnline  (MCP 0x25 pour DIR / ENA, GPIO pour PUL)
#  Notice : rpi/docs/DM860T_V3.0.pdf ; synthèse : memoire/12_DRIVER_DM860T.md
# ═══════════════════════════════════════════════════════════════════════════
# Câblage du PCB : DIR driver n → port A bit (8 − n), ENA driver n → port B bit (n − 1)
# (V3 l. 241-243). Seuls les drivers 1 et 2 sont câblés (D 10/12).
DRIVERS_PCB = {
    1: {"pul_gpio": 17, "bit_dir": 7, "bit_ena": 0},   # V3 l. 134, 245, 246
    2: {"pul_gpio": 27, "bit_dir": 6, "bit_ena": 1},   # V3 l. 135, 247, 248
}

# Quel driver porte quel axe. Relevé par essai_02 le 14/12 (Julien) : driver 1 (PUL
# GPIO 17) = rotation, driver 2 (PUL GPIO 27) = translation. (D 10/12 supposait l'inverse.)
DRIVER_DE_L_AXE = {AXE_TRANSLATION: 2, AXE_ROTATION: 1}

# ENA du DM860T : actif = moteur désactivé (notice § 3.1). Étage du PCB non inverseur. V3 l. 250-254.
ENA_MOTEUR_EXCITE = 0
ENA_MOTEUR_LIBRE = 1

# Niveau de DIR qui fait avancer l'axe dans le sens positif (P § 3 : translation
# positive en s'éloignant de l'origine ; rotation positive à fixer au banc).
# Translation : mesuré le 15/12 (essai 1) : DIR 0 rapproche de l'origine, donc + = 1.
# Rotation : DIR 0 = antihoraire vu de l'arrière du moteur (15/12) ; sens + à convenir
# avec Tesnim, [H] 0 en attendant.
DIR_SENS_POSITIF = {AXE_TRANSLATION: 1, AXE_ROTATION: 0}

MOTEUR_LARGEUR_IMPULSION_US = 20   # V3 l. 284 : état haut de PUL (notice DM860T : mini 2,5 µs)
# COPIE (Tesnim 23/12) : 20 µs au lieu de 50 pour aller jusqu'à 20 000 pas/s (période 50 µs : haut 20 + bas 30)
MOTEUR_DIR_AVANT_PAS_S = 0.005     # V3 l. 282 : DIR stable avant le 1er front
MOTEUR_ENA_AVANT_DIR_S = 0.200     # notice DM860T § 10 : ENA avant DIR, mini 200 ms (V3 : 10 ms)

# Les moteurs restent excités en défaut (une remise sous tension décale le rotor,
# V3 : libs/machine.py l. 209 ; memoire/10). Libres à l'arrêt du programme.
MOTEURS_EXCITES_EN_DEFAUT = True

# Moteurs (D 14/12, plaque relevée par Julien) : 2 × StepperOnline 24IP65-30, NEMA 24,
# 3,0 N·m, 5,0 A par phase (identiques au moteur de la V3, V3 l. 526).
# DM860T (D 14/12 et 15/12, réglés par Julien, les deux pareils) : 4,86 A EFFICACE = 5,83 A
# crête (SW1 off, SW2 on, SW3 off) ; 6400 pas/tr (SW5 on, SW6 on, SW7 off, SW8 on) ;
# SW9 off = PUL/DIR ; SW10 on = lissage de la commande 12 ms (15/12).
#
# Carte des E/S de la machine vision 1 (Julien, 14/12, relevée par essai_02) : tout le reste
# du PCB est inutilisé (drivers 3 à 8, relais GPA4 à GPA7, autres entrées).
#   2 drivers : 1 = rotation (PUL GPIO 17), 2 = translation (PUL GPIO 27)
#   2 EV      : coupe 0x24 GPA2, mandrin 0x24 GPA3
#   3 galets  : origine 0x26 GPB3, fin 0x26 GPB2, intermédiaire 0x26 GPB4 (NF)
#   Contact de l'AU : non câblé (l'AU coupe tout, RPi comprise : memoire/05 C20).
# Micropas réglés par les DIP SW5..SW8. DOIT correspondre aux drivers.
PAS_PAR_TOUR = {AXE_TRANSLATION: 6400, AXE_ROTATION: 6400}   # D 14/12

# Plafond de toutes les vitesses (pas/s). V3 : 1 324 pas/s au plus haut essai (fil Python).
# 15/12, essai 2 (tx_pulse, translation) : 21 333 pas à 21 333 pas/s donnent 26,12 mm, soit
# les 3,33 tours attendus (7,85 mm/tr) : aucun pas perdu à cette vitesse.
# 15/12 (Julien) : aucune saccade jusqu'à 50 mm/s (40 000 pas/s) après la correction des paquets.
# [H] Gardé à 8 000 pas/s (10 mm/s) : un arrêt sur galet arrive jusqu'à v x 0,1 s plus loin
# (1 mm à 10 mm/s, 5 mm à 50 mm/s) et un galet d'origine ou de fin ne doit jamais être dépassé.
# À monter seulement avec la surcourse des galets mesurée (rampe d'approche près des bouts).
# COPIE vitis_machine (Tesnim 23/12) : translation PLUS RAPIDE → plafond 20 000 pas/s (25 mm/s). Julien : pas de
# saccade jusqu'à 40 000 pas/s ; arrêt sur galet jusqu'à 25 x 0,1 = 2,5 mm, moins que la moitié de la surcourse (5 mm).
FREQUENCE_PAS_MAX_SPS = 20000   # avant : 8000 (10 mm/s)

# Méthode d'émission des pas (impulsions.py) :
#   "fil"   : un fil Python écrit PUL pas à pas (comme la V3, libs/moteur.py) ;
#             compte de pas exact, arrêt au pas suivant. Saccade dès ~1100 pas/s
#             (essai 1 partie A, 14/12) ;
#   "train" : trains lgpio.tx_pulse (cadencés en C), un palier court à la fois ;
#             arrêt à la fin du palier en cours, compte de pas exact.
# "train" depuis la nuit du 14/12 (essai 1 partie A : fréquence tenue à 0,3 %). Avec le moteur
# (15/12, essai 2) : nombre de pas juste jusqu'à 21 333 pas/s. À VÉRIFIER : bruit et à-coups
# entre paliers, à l'oreille (essai 1, vitesses). Revenir à "fil" reste possible.
METHODE_IMPULSIONS = "train"
# axes.py (essais 3 et 4) : "train" aussi depuis le 15/12 (Julien : le fil saccade et limite
# à ~1,4 mm/s). Le compte de pas reste exact ; un arrêt sur galet arrive jusqu'à
# DUREE_SEGMENT_TRAIN_S plus tard : à 0,2 mm/s (passe lente), 0,01 mm ; à 5 mm/s, 0,25 mm.
# Les positions de galets se mesurent donc en passe LENTE.
METHODE_IMPULSIONS_AXES = "train"
# [H] Durée maxi d'un palier (un train). Un palier d'avance part en file (15/12) : un arrêt
# en méthode "train" arrive au plus 2 paliers plus tard (0,1 s).
# 0,05 s : à 8 000 pas/s, au plus 400 pas (0,5 mm à 8 mm par tour).
DUREE_SEGMENT_TRAIN_S = 0.05
# [H] Écart de vitesse maxi dans un palier d'une rampe (5 %, comme essais/banc_moteurs.py).
ECART_PALIER_TRAIN = 0.05
# Attente la plus longue sans regarder le drapeau d'arrêt, dans le fil d'impulsions [H].
ATTENTE_MAX_SANS_CONTROLE_S = 0.01


# ═══════════════════════════════════════════════════════════════════════════
#  TRANSLATION M1
# ═══════════════════════════════════════════════════════════════════════════

# AVANCE du chariot par tour moteur (mm). Ce n'est PAS le pas du filet si la vis a plusieurs
# filets : avance = pas x nombre de filets.
# D 15/12 (Julien, fiche Amazon) : pas du filet = 2 mm. Mesuré le 15/12 (essai 2) : le moteur
# fait bien ses tours (6400 pas = 1 tour, 51200 = 8 tours), mais le chariot avance d'environ
# 7,4 à 7,8 mm par tour (26,12 mm pour 3,33 tours ; 9,89 mm pour 1,33 tour).
# 8 mm = pas de 2 mm x 4 filets (vis du type Tr8x8). Confirmé le 15/12 (essai 2, pied à
# coulisse tenu à la main) : 5 tours = 39,27 mm (7,85 mm/tr) ; -10 mm = 9,91 mm (-0,9 %).
# Comparateur sur support fixe : abandonné (Julien, 15/12) ; 8 mm gardé.
PAS_VIS_MM = 8.0

# Course entre l'origine (0) et le fin de course de fin. None = inconnue : toute
# translation (ordres 2 et 3) est refusée (E11) tant qu'elle n'est pas écrite ici.
# Essai 3 du 15/12 à 10 mm/s : galet de coupe vu à 268,78 mm (avant la correction des saccades,
# à 0,5 mm près), puis 268,99 mm (après, à 0,01 mm près). Galet à roulette : position vue
# selon le sens d'arrivée ; ici toujours en allant vers la fin (Julien, 15/12).
# COPIE vitis_machine (Tesnim) : on garde la mesure de Tesnim, plus prudente (limite haute plus basse de 0,4 mm).
# Essai 3 du 15/12 (Tesnim, 2 mm/s) : galet de fin vu à 268,62 mm. Julien : 269,0 (10 mm/s).
COURSE_NOMINALE_MM = 268.6

# Surcourse des galets d'origine et de coupe : place encore libre après leur actionnement
# (Julien, 15/12, à la main : environ 10 mm des deux côtés). Un arrêt sur galet doit rester
# loin en deçà : au plus la moitié [H] (vitesse max x 2 paliers tx_pulse, contrôlé plus bas).
SURCOURSE_GALET_MM = 10.0

# Limites logicielles : cible autorisée dans [MARGE, course − MARGE]. [H] À VÉRIFIER.
MARGE_LIMITE_LOGICIELLE_MM = 1.0

# COPIE vitis_machine (Tesnim 16/12) : la règle de Julien « COUPE seulement entre le capteur intermédiaire
# et le galet de coupe » (E15, regles_ev.py) est DÉSACTIVÉE : la lame est fixe, la coupe est permise partout
# dans la course, à condition que la position soit connue (origine faite). True = règle de Julien.
ZONE_COUPE_LIMITEE = False

# Position du capteur intermédiaire dans le repère (mm). None = inconnue : pas de
# contrôle de cohérence, et la coupe (ordre 7) est refusée.
# Essai 3 du 15/12 par Tesnim, à 2 mm/s : actionné à 135,76 mm, relâché à 140,77 mm
# (relevé dans sa copie machine/vitis_machine/rpi/vitis_rpi/config.py). Elle y notait
# aussi course 268,6 et recherche 295 : non repris, la course de Julien (268,99 mm à
# 0,01 mm près, après correction des saccades) est plus précise.
POSITION_INTERMEDIAIRE_MM = 135.8
TOLERANCE_INTERMEDIAIRE_MM = 2.0     # [H] écart toléré avant E22. À VÉRIFIER

# Vitesses (mm/s). Toutes ≤ plafond (FREQUENCE_PAS_MAX_SPS = 8 000 pas/s = 10 mm/s à 8 mm/tr).
# 15/12 : 8 mm/tr (800 pas/mm) et tx_pulse partout. [H]
VITESSE_TRANSLATION_DEFAUT_MM_S = 20.0   # COPIE (Tesnim 23/12) : 20 mm/s = 16 000 pas/s ; avant 5,0. À VÉRIFIER
VITESSE_TRANSLATION_DEMARRAGE_MM_S = 0.2   # [H] départ de la rampe (160 pas/s). À VÉRIFIER
DUREE_RAMPE_TRANSLATION_S = 0.8          # COPIE (Tesnim 23/12) : rampe plus longue pour la vitesse plus haute ; avant 0,5

# Prise d'origine (LOGIQUE.md § 5.2) : passe rapide, recul, passe lente.
VITESSE_ORIGINE_RAPIDE_MM_S = 5.0        # [H] 4 000 pas/s ; arrêt jusqu'à 0,25 mm après le galet (15/12). À VÉRIFIER
VITESSE_ORIGINE_LENTE_MM_S = 0.2         # [H] 160 pas/s, arrêt à 0,01 mm près sur le galet (15/12). À VÉRIFIER
# Recherche du galet quand la position est INCONNUE (toujours au banc). Avant le 15/12 : à la
# vitesse lente sur toute la course (400 mm à 0,2 mm/s : 33 min). Puis recul et passe lente :
# la précision du 0 ne dépend pas de cette vitesse. Arrêt jusqu'à 0,5 mm après le galet (2 paliers à 5 mm/s).
VITESSE_ORIGINE_RECHERCHE_MM_S = 5.0     # [H] 4 000 pas/s ; 270 mm en 1 min (15/12). À VÉRIFIER
# Dégagement du galet d'origine et recul : ne fixent pas le 0 (Julien, 15/12 : plus vite).
VITESSE_ORIGINE_DEGAGEMENT_MM_S = 2.0    # [H] 1 600 pas/s ; avant : 0,2 mm/s (~30 s de plus). À VÉRIFIER
RECUL_ORIGINE_MM = 2.0                   # [H] doit relâcher le galet. À VÉRIFIER
TOLERANCE_CONFIRMATION_ORIGINE_MM = 3.0  # [H] hystérésis du galet (V3 : 10° nécessaires, l. 377-381). À VÉRIFIER
DEGAGEMENT_MAX_MM = 5.0                  # [H] galet encore actionné après ça → E22 (moteur qui ne tourne pas). À VÉRIFIER
# Distance maximale parcourue en cherchant l'origine (budget de pas, borne dure).
# Doit dépasser la course réelle : course de l'essai 3 (268,8 mm) + 10 % (15/12).
COURSE_MAX_RECHERCHE_MM = 295.0   # copie vitis_machine : 268,6 + 10 %
# Marge avant la position enregistrée à partir de laquelle la passe rapide ralentit
# (seulement si l'état enregistré est fiable, LOGIQUE.md § 4). [H]
MARGE_ORIGINE_RAPIDE_MM = 10.0
# [H] Position supposée fiable (etat.json) : la recherche de l'origine ne va pas au-delà
# de position supposée + cette marge (sinon E21, puis recherche complète au coup suivant).
# Borne le dépassement si le galet d'origine ne répond plus (fil coupé, contact NO). À VÉRIFIER.
MARGE_BUDGET_ORIGINE_MM = 10.0
# [H] Vitesse demandée au moins égale à cette fraction du maximum (durée finie). À VÉRIFIER.
VITESSE_MIN_FRACTION = 0.001

# Jeu de la vis : arrivée toujours dans le même sens (P § 5). +1 = en montant.
SENS_APPROCHE = +1                       # [H]
DEPASSEMENT_APPROCHE_MM = 0.5            # [H] > jeu de la vis + coupleur. À MESURER (essai_02)

STABILISATION_DEFAUT_S = 0.3             # P § 4.3 (exemple) ; [H] À VÉRIFIER


# ═══════════════════════════════════════════════════════════════════════════
#  ROTATION M2  (sans capteur, infinie, raccord tournant : D 09/12)
# ═══════════════════════════════════════════════════════════════════════════

VITESSE_ROTATION_DEFAUT_DEG_S = 20.0     # V3 l. 353 (croisière choisie sur machine)
# COPIE vitis_machine (Tesnim 16/12) : à 1°/s (17,8 pas/s) la rampe finit par des trains d'UNE impulsion
# de ~49 ms que lgpio ne rend pas finis à temps → E31 « train non terminé après 0.099 s » à chaque rotation.
# Départ à 9°/s = 160 pas/s, comme la translation (qui marche), et rampe 0,5 s comme la translation.
VITESSE_ROTATION_DEMARRAGE_DEG_S = 9.0   # avant : 1,0 (V3 l. 354)
DUREE_RAMPE_ROTATION_S = 0.5             # avant : 2,0 (V3 l. 355)
RAMPES_EN_S = True                       # V3 l. 360 (demi-cosinus)
ANGLE_MAX_PAR_ORDRE_DEG = 3600.0         # [H] borne d'un ordre 4 (10 tours)


# ═══════════════════════════════════════════════════════════════════════════
#  CAPTEURS DE TRANSLATION  (galets, sur les entrées des butées de la V3)
# ═══════════════════════════════════════════════════════════════════════════
# Relevé par essai_02 le 14/12 (Julien, entrées en direct) : origine GPB3, intermédiaire
# GPB4, fin GPB2 (0x26), les trois à 0 au repos et 1 actionnés = contacts NF.
# (D 10/12 supposait origine GPB1, fin GPB4, intermédiaire GPB2, en NO.)
# Contact : "NO" ou "NF", avec pull-up. NO : actionné = niveau 0 (V3 l. 215-219).
# NF : actionné = niveau 1, fil coupé = vu actionné = arrêt (le plus sûr).
CAPTEURS_TRANSLATION = {
    CAPTEUR_ORIGINE: {"mcp": 0x26, "port": "B", "bit": 3, "contact": "NF"},
    CAPTEUR_COUPE: {"mcp": 0x26, "port": "B", "bit": 2, "contact": "NF"},
    CAPTEUR_INTERMEDIAIRE: {"mcp": 0x26, "port": "B", "bit": 4, "contact": "NF"},
}

ANTI_REBOND_CAPTEUR_S = 0.02      # V3 l. 223 : confirmation par stabilité
CAPTEUR_LECTURES_ARRET = 2        # V3 l. 227 : lectures brutes consécutives pour arrêter
FREQUENCE_LECTURE_ENTREES_HZ = 1000   # V3 l. 471 (bus à 400 kHz)
PYTHON_SWITCH_INTERVAL_S = 0.0005     # V3 l. 478
ARRET_THREAD_MAX_S = 0.2              # V3 l. 482


# ═══════════════════════════════════════════════════════════════════════════
#  CONTACT AUXILIAIRE DE KM1  (puissance 48 V / 24 V, AU)  P § 6.5
# ═══════════════════════════════════════════════════════════════════════════
# Pas câblé (D 10/12). GPB3 (prévu d'abord) porte le galet d'origine depuis le 14/12 :
# prévu sur 0x26 GPB1, entrée de butée de la V3 restée libre [H].
# Au 14/12, l'AU coupe aussi la RPi (memoire/05 C20) : ce contact ne servirait à rien.
# Absent : "puissance" = null, risque écrit au journal au démarrage.
KM1_CONTACT_PRESENT = False
KM1_ENTREE = {"mcp": 0x26, "port": "B", "bit": 1}
# "NO" : contact fermé quand KM1 est collé (puissance présente) → niveau 0. À VÉRIFIER.
KM1_CONTACT = "NO"
ANTI_REBOND_KM1_S = 0.05          # [H] À VÉRIFIER


# ═══════════════════════════════════════════════════════════════════════════
#  ÉLECTROVANNES  (1 bobine, 24 V CC, relais 0x24 port A)
# ═══════════════════════════════════════════════════════════════════════════
# Bit 0 = bobine coupée = mandrin desserré, lame haute : état sûr (V3 l. 147-149, D 09/12).
# Relevé par essai_02 le 14/12 (Julien) : coupe GPA2, mandrin GPA3 ; relais activé =
# mandrin serré, lame basse, comme la V3. (D 10/12 supposait mandrin GPA2, coupe GPA5.)
EV_BIT = {EV_MANDRIN: 3, EV_COUPE: 2}
# COPIE vitis_machine (Tesnim 16/12, sur la machine) : SERRER desserrait et DESSERRER serrait.
# Niveau du relais du mandrin qui SERRE : 0 = relais coupé (avant : 1, relevé du 14/12).
# Conséquence : programme arrêté, AU ou sécurité (relais à 0) = mandrin SERRÉ (la branche ne tombe pas).
MANDRIN_RELAIS_SERRE = 0

# Temporisations de la V3, base à corriger au banc (D 10/12). À VÉRIFIER.
TEMPS_AVANT_COUPE_S = 0.2         # V3 l. 443
TEMPS_COUPE_S = 0.75              # V3 l. 444
TEMPS_APRES_COUPE_S = 0.5         # V3 l. 445
TEMPS_MANOEUVRE_MANDRIN_S = 0.5   # V3 l. 450
DUREE_EV_MAX_S = 10.0             # [H] borne des paramètres de durée des ordres 5, 6, 7


# ═══════════════════════════════════════════════════════════════════════════
#  DONNÉES, JOURNAUX, SERVICE  (hors git : rpi/.gitignore)
# ═══════════════════════════════════════════════════════════════════════════

RACINE_RPI = Path(__file__).resolve().parent.parent
DOSSIER_DONNEES = RACINE_RPI / "donnees"
CHEMIN_ETAT = DOSSIER_DONNEES / "etat.json"       # position + destination, écriture atomique
CHEMIN_BASE = DOSSIER_DONNEES / "vitis_rpi.db"    # SQLite : ordres, événements, mesures
DOSSIER_JOURNAUX = RACINE_RPI / "logs"
CHEMIN_JOURNAL = DOSSIER_JOURNAUX / "vitis_rpi.log"
JOURNAL_TAILLE_MAX_OCTETS = 1_000_000   # V3 l. 513
JOURNAL_NB_ARCHIVES = 5                 # V3 l. 514

NOM_SERVICE = "vitis-rpi.service"
NOM_SERVICE_V3 = "vitis-optima.service"   # V3 l. 83 : ne doit pas tourner (D 10/12)


# ═══════════════════════════════════════════════════════════════════════════
#  VALEURS À VÉRIFIER AU BANC  (affichées au démarrage)
# ═══════════════════════════════════════════════════════════════════════════

A_VERIFIER = {
    "DIR_SENS_POSITIF": "rotation seulement : sens + à convenir avec Tesnim (translation mesurée le 15/12)",
    "FREQUENCE_PAS_MAX_SPS": "essai_01 : plus haute vitesse propre",
    "METHODE_IMPULSIONS": "essai_01 (vitesses) : \"train\" (tx_pulse) sans à-coups au moteur ? sinon \"fil\"",
    "DUREE_SEGMENT_TRAIN_S": "essai_01 (vitesses) : palier de 0,05 s [H] (retard d'arrêt, raccord entre paliers)",
    "COURSE_NOMINALE_MM": "essai_03 à 5 mm/s : 269,0 mm mesuré à 10 mm/s le 15/12 ; confirmer à 5 mm/s",
    "POSITION_INTERMEDIAIRE_MM": "135,8 mesuré par Tesnim (essai 3, 15/12, 2 mm/s) : confirmer à l'essai_04",
    "TOLERANCE_INTERMEDIAIRE_MM": "essai_04 : hystérésis + jeu + dispersion du capteur intermédiaire",
    "COURSE_MAX_RECHERCHE_MM": "essai_03 : doit dépasser la course réelle",
    "DEPASSEMENT_APPROCHE_MM": "essai_02 : +D puis -D, le retour donne le jeu à l'inversion (vis + coupleur)",
    "KM1_CONTACT_PRESENT": "câblage du contact auxiliaire de l'AU",
    "TEMPS_MANOEUVRE_MANDRIN_S": "banc : chronométrer les mors",
    "TEMPS_COUPE_S": "banc : course de la lame",
    "vitesses et rampes [H]": "essai_03 : précision, distance d'arrêt",
}


# ═══════════════════════════════════════════════════════════════════════════
#  CALCULS  (fonctions : elles relisent les valeurs au moment de l'appel)
# ═══════════════════════════════════════════════════════════════════════════

def pas_par_mm() -> float:
    """Pas de M1 par millimètre de translation (sans réducteur)."""
    return PAS_PAR_TOUR[AXE_TRANSLATION] / PAS_VIS_MM


def pas_par_degre() -> float:
    """Pas de M2 par degré de rotation (sans réducteur, V3 l. 298-299)."""
    return PAS_PAR_TOUR[AXE_ROTATION] / 360.0


def vitesse_max_mm_s() -> float:
    """Vitesse de translation au plafond de fréquence des pas."""
    return FREQUENCE_PAS_MAX_SPS / pas_par_mm()


def vitesse_max_deg_s() -> float:
    """Vitesse de rotation au plafond de fréquence des pas."""
    return FREQUENCE_PAS_MAX_SPS / pas_par_degre()


def niveau_actionne(contact: str) -> int:
    """Niveau lu quand le contact est actionné (pull-up) : NO → 0, NF → 1."""
    return 0 if contact == "NO" else 1


def limites_translation() -> tuple[float, float] | None:
    """Cibles autorisées (min, max) en mm, ou None si la course est inconnue."""
    if COURSE_NOMINALE_MM is None:
        return None
    return (MARGE_LIMITE_LOGICIELLE_MM, COURSE_NOMINALE_MM - MARGE_LIMITE_LOGICIELLE_MM)


# ═══════════════════════════════════════════════════════════════════════════
#  VÉRIFICATION DE LA CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════

def verifier_config() -> None:
    """Détecte les erreurs de saisie de ce fichier, avant tout accès matériel.

    Lève ValueError avec la liste complète des erreurs.
    """
    erreurs: list[str] = []

    def _positif(nom: str, valeur) -> None:
        if not isinstance(valeur, (int, float)) or isinstance(valeur, bool) or not valeur > 0:
            erreurs.append(f"{nom} = {valeur!r} : doit être un nombre strictement positif")

    def _entree_cablee(nom: str, entree: dict) -> tuple | None:
        try:
            cle = (entree["mcp"], entree["port"])
            bit = entree["bit"]
        except (KeyError, TypeError):
            erreurs.append(f"{nom} = {entree!r} : attendu {{'mcp', 'port', 'bit'}}")
            return None
        if cle not in ENTREES_CABLEES:
            erreurs.append(f"{nom} : port {cle} sans entrée câblée")
            return None
        if bit not in ENTREES_CABLEES[cle]:
            erreurs.append(f"{nom} : bit {bit} non câblé sur {cle} "
                           f"({list(ENTREES_CABLEES[cle])})")
            return None
        return (cle[0], cle[1], bit)

    # ── Adresses MCP
    adresses = (MCP_RELAIS_ADDR, MCP_DRIVERS_ADDR, MCP_ENTREES_ADDR)
    if len(set(adresses)) != 3:
        erreurs.append("MCP_RELAIS_ADDR / MCP_DRIVERS_ADDR / MCP_ENTREES_ADDR : trois adresses distinctes attendues")
    if set(MCP_IODIR) != set(adresses) or set(MCP_GPPU) != set(adresses):
        erreurs.append("MCP_IODIR / MCP_GPPU : une entrée par adresse de MCP attendue")

    # ── Drivers et axes
    if set(DRIVER_DE_L_AXE) != set(AXES):
        erreurs.append(f"DRIVER_DE_L_AXE : une valeur par axe attendue {AXES}")
    else:
        for axe, driver in DRIVER_DE_L_AXE.items():
            if driver not in DRIVERS_PCB:
                erreurs.append(f"DRIVER_DE_L_AXE[{axe}] = {driver!r} : attendu parmi {sorted(DRIVERS_PCB)}")
        if len(set(DRIVER_DE_L_AXE.values())) != len(AXES):
            erreurs.append("DRIVER_DE_L_AXE : les deux axes sur le même driver")
    for table, nom in ((DIR_SENS_POSITIF, "DIR_SENS_POSITIF"), (PAS_PAR_TOUR, "PAS_PAR_TOUR")):
        if set(table) != set(AXES):
            erreurs.append(f"{nom} : une valeur par axe attendue {AXES}")
    for axe, niveau in DIR_SENS_POSITIF.items():
        if niveau not in (0, 1):
            erreurs.append(f"DIR_SENS_POSITIF[{axe}] = {niveau!r} : 0 ou 1")
    for axe, pas in PAS_PAR_TOUR.items():
        _positif(f"PAS_PAR_TOUR[{axe}]", pas)
    for n, d in DRIVERS_PCB.items():
        if not (0 <= d.get("bit_dir", -1) <= 7 and 0 <= d.get("bit_ena", -1) <= 7):
            erreurs.append(f"DRIVERS_PCB[{n}] : bit_dir et bit_ena entre 0 et 7")
    bits_dir = [d["bit_dir"] for d in DRIVERS_PCB.values()]
    bits_ena = [d["bit_ena"] for d in DRIVERS_PCB.values()]
    if len(set(bits_dir)) != len(bits_dir) or len(set(bits_ena)) != len(bits_ena):
        erreurs.append("DRIVERS_PCB : deux drivers sur le même bit DIR ou ENA")
    if {ENA_MOTEUR_EXCITE, ENA_MOTEUR_LIBRE} != {0, 1}:
        erreurs.append("ENA_MOTEUR_EXCITE / ENA_MOTEUR_LIBRE : 0 et 1, différents")

    # ── GPIO : aucune broche en double
    gpio = [d["pul_gpio"] for d in DRIVERS_PCB.values()] + list(GPIO_SORTIES_A_ZERO)
    if len(set(gpio)) != len(gpio):
        erreurs.append(f"GPIO en double parmi PUL et sorties à zéro : {gpio}")

    # ── Entrées : câblées, contact connu, pas de doublon
    if set(CAPTEURS_TRANSLATION) != set(CAPTEURS):
        erreurs.append(f"CAPTEURS_TRANSLATION : un capteur par nom attendu {CAPTEURS}")
    occupees: dict[tuple, str] = {}
    entrees = dict(CAPTEURS_TRANSLATION)
    if KM1_CONTACT_PRESENT:
        entrees["KM1_ENTREE"] = KM1_ENTREE
    for nom, entree in entrees.items():
        cle = _entree_cablee(nom, entree)
        if cle is None:
            continue
        if cle in occupees:
            erreurs.append(f"{nom} et {occupees[cle]} sur la même entrée {cle}")
        occupees[cle] = nom
    for nom, entree in CAPTEURS_TRANSLATION.items():
        if isinstance(entree, dict) and entree.get("contact") not in CONTACTS:
            erreurs.append(f"CAPTEURS_TRANSLATION[{nom}] : contact {entree.get('contact')!r}, attendu {CONTACTS}")
    if KM1_CONTACT not in CONTACTS:
        erreurs.append(f"KM1_CONTACT = {KM1_CONTACT!r} : attendu {CONTACTS}")
    if not isinstance(KM1_CONTACT_PRESENT, bool):
        erreurs.append("KM1_CONTACT_PRESENT : True ou False")

    # ── Électrovannes
    if set(EV_BIT) != set(EVS):
        erreurs.append(f"EV_BIT : une valeur par EV attendue {EVS}")
    for nom, bit in EV_BIT.items():
        if bit not in RELAIS_CABLES:
            erreurs.append(f"EV_BIT[{nom}] = {bit!r} : relais câblés sur A{RELAIS_CABLES[0]}..A{RELAIS_CABLES[-1]}")
    if len(set(EV_BIT.values())) != len(EV_BIT):
        erreurs.append("EV_BIT : deux EV sur le même relais")

    # ── Grandeurs strictement positives
    for nom in ("PORT_ECOUTE", "TAILLE_MAX_LIGNE_OCTETS", "CHIEN_DE_GARDE_S", "PERIODE_PROGRESSION_S",
                "DUREE_MAX_FACTEUR", "I2C_RETRY_DELAY_S", "RELECTURE_CONFIG_MCP_PERIODE_S",
                "MOTEUR_LARGEUR_IMPULSION_US", "MOTEUR_DIR_AVANT_PAS_S", "MOTEUR_ENA_AVANT_DIR_S",
                "FREQUENCE_PAS_MAX_SPS", "PAS_VIS_MM", "MARGE_LIMITE_LOGICIELLE_MM",
                "TOLERANCE_INTERMEDIAIRE_MM", "VITESSE_TRANSLATION_DEFAUT_MM_S",
                "VITESSE_TRANSLATION_DEMARRAGE_MM_S", "DUREE_RAMPE_TRANSLATION_S",
                "VITESSE_ORIGINE_RAPIDE_MM_S", "VITESSE_ORIGINE_LENTE_MM_S", "VITESSE_ORIGINE_RECHERCHE_MM_S",
                "VITESSE_ORIGINE_DEGAGEMENT_MM_S",
                "RECUL_ORIGINE_MM",
                "TOLERANCE_CONFIRMATION_ORIGINE_MM", "DEGAGEMENT_MAX_MM", "COURSE_MAX_RECHERCHE_MM",
                "MARGE_ORIGINE_RAPIDE_MM", "DEPASSEMENT_APPROCHE_MM",
                "VITESSE_ROTATION_DEFAUT_DEG_S", "VITESSE_ROTATION_DEMARRAGE_DEG_S",
                "DUREE_RAMPE_ROTATION_S", "ANGLE_MAX_PAR_ORDRE_DEG", "ANTI_REBOND_CAPTEUR_S",
                "CAPTEUR_LECTURES_ARRET", "FREQUENCE_LECTURE_ENTREES_HZ", "PYTHON_SWITCH_INTERVAL_S",
                "ARRET_THREAD_MAX_S", "ANTI_REBOND_KM1_S", "TEMPS_COUPE_S",
                "TEMPS_MANOEUVRE_MANDRIN_S", "DUREE_EV_MAX_S", "JOURNAL_TAILLE_MAX_OCTETS",
                "DUREE_SEGMENT_TRAIN_S", "ECART_PALIER_TRAIN", "ATTENTE_MAX_SANS_CONTROLE_S",
                "JOURNAL_NB_ARCHIVES"):
        _positif(nom, globals()[nom])
    for nom in ("DUREE_MAX_MARGE_S", "I2C_RETRIES", "TEMPS_AVANT_COUPE_S", "TEMPS_APRES_COUPE_S",
                "STABILISATION_DEFAUT_S"):
        valeur = globals()[nom]
        if not isinstance(valeur, (int, float)) or valeur < 0:
            erreurs.append(f"{nom} = {valeur!r} : doit être positif ou nul")
    if not 1 <= PORT_ECOUTE <= 65535:
        erreurs.append(f"PORT_ECOUTE = {PORT_ECOUTE} : entre 1 et 65535")
    if DUREE_MAX_FACTEUR < 1:
        erreurs.append("DUREE_MAX_FACTEUR doit être >= 1")
    if SENS_APPROCHE not in (-1, +1):
        erreurs.append(f"SENS_APPROCHE = {SENS_APPROCHE!r} : -1 ou +1")
    if ATTENTE_MAX_SANS_CONTROLE_S >= ARRET_THREAD_MAX_S:
        erreurs.append("ATTENTE_MAX_SANS_CONTROLE_S doit être < ARRET_THREAD_MAX_S")
    if not 50 <= FREQUENCE_LECTURE_ENTREES_HZ <= 1000:
        erreurs.append("FREQUENCE_LECTURE_ENTREES_HZ : entre 50 et 1000 (V3 l. 677)")
    if DUREE_SEGMENT_TRAIN_S >= ARRET_THREAD_MAX_S / 2:
        erreurs.append("DUREE_SEGMENT_TRAIN_S doit être < ARRET_THREAD_MAX_S / 2 (arrêt d'un palier à temps)")
    if ECART_PALIER_TRAIN > 0.2:
        erreurs.append("ECART_PALIER_TRAIN : au plus 0,2 (saut de vitesse entre deux paliers)")
    for nom in ("METHODE_IMPULSIONS", "METHODE_IMPULSIONS_AXES"):
        if globals()[nom] not in ("fil", "train"):
            erreurs.append(f"{nom} = {globals()[nom]!r} : \"fil\" ou \"train\"")
    if CHIEN_DE_GARDE_S <= PERIODE_PROGRESSION_S:
        erreurs.append("CHIEN_DE_GARDE_S doit dépasser PERIODE_PROGRESSION_S")

    # Les erreurs de type arrêtent ici : la suite compare des nombres.
    if erreurs:
        raise ValueError("config.py :\n  - " + "\n  - ".join(erreurs))

    # ── Vitesses : sous le plafond, cohérentes entre elles
    vmax_mm, vmax_deg = vitesse_max_mm_s(), vitesse_max_deg_s()
    for nom in ("VITESSE_TRANSLATION_DEFAUT_MM_S", "VITESSE_ORIGINE_RAPIDE_MM_S",
                "VITESSE_ORIGINE_LENTE_MM_S", "VITESSE_ORIGINE_RECHERCHE_MM_S",
                "VITESSE_ORIGINE_DEGAGEMENT_MM_S", "VITESSE_TRANSLATION_DEMARRAGE_MM_S"):
        if globals()[nom] > vmax_mm + 1e-9:
            erreurs.append(f"{nom} = {globals()[nom]} mm/s > plafond {vmax_mm:.3f} mm/s "
                           f"(FREQUENCE_PAS_MAX_SPS)")
    for nom in ("VITESSE_ROTATION_DEFAUT_DEG_S", "VITESSE_ROTATION_DEMARRAGE_DEG_S"):
        if globals()[nom] > vmax_deg + 1e-9:
            erreurs.append(f"{nom} = {globals()[nom]} °/s > plafond {vmax_deg:.1f} °/s")
    if not VITESSE_ORIGINE_LENTE_MM_S < VITESSE_ORIGINE_RAPIDE_MM_S:
        erreurs.append("VITESSE_ORIGINE_LENTE_MM_S doit être < VITESSE_ORIGINE_RAPIDE_MM_S")
    # Dégagement en « train » : jusqu'à 2 paliers de plus après le relâchement ; la passe lente
    # (budget recul + tolérance) doit couvrir ce surplus.
    if METHODE_IMPULSIONS_AXES == "train" and \
            VITESSE_ORIGINE_DEGAGEMENT_MM_S * 2 * DUREE_SEGMENT_TRAIN_S >= TOLERANCE_CONFIRMATION_ORIGINE_MM:
        erreurs.append("VITESSE_ORIGINE_DEGAGEMENT_MM_S trop haute pour TOLERANCE_CONFIRMATION_ORIGINE_MM")
    if not VITESSE_ORIGINE_LENTE_MM_S <= VITESSE_ORIGINE_RECHERCHE_MM_S <= VITESSE_ORIGINE_RAPIDE_MM_S:
        erreurs.append("VITESSE_ORIGINE_RECHERCHE_MM_S doit être entre la vitesse lente et la rapide")
    if not VITESSE_TRANSLATION_DEMARRAGE_MM_S <= VITESSE_TRANSLATION_DEFAUT_MM_S:
        erreurs.append("VITESSE_TRANSLATION_DEMARRAGE_MM_S doit être <= VITESSE_TRANSLATION_DEFAUT_MM_S")
    if not VITESSE_ROTATION_DEMARRAGE_DEG_S <= VITESSE_ROTATION_DEFAUT_DEG_S:
        erreurs.append("VITESSE_ROTATION_DEMARRAGE_DEG_S doit être <= VITESSE_ROTATION_DEFAUT_DEG_S")
    # Impulsion haute plus courte qu'une demi-période à la fréquence maximale (V3 l. 697).
    if MOTEUR_LARGEUR_IMPULSION_US * 1e-6 >= 0.5 / FREQUENCE_PAS_MAX_SPS:
        erreurs.append("MOTEUR_LARGEUR_IMPULSION_US trop grand pour FREQUENCE_PAS_MAX_SPS")

    # ── Galets jamais dépassés (Julien, 15/12) : arrêt à la vitesse max ≤ moitié de la surcourse
    arret_max_mm = vmax_mm * 2 * DUREE_SEGMENT_TRAIN_S
    if arret_max_mm > SURCOURSE_GALET_MM / 2:
        erreurs.append(f"arrêt sur galet jusqu'à {arret_max_mm:.2f} mm à {vmax_mm:.1f} mm/s : plus que la "
                       f"moitié de SURCOURSE_GALET_MM ({SURCOURSE_GALET_MM} mm). Baisser FREQUENCE_PAS_MAX_SPS")

    # ── Géométrie de la translation
    if COURSE_NOMINALE_MM is not None:
        if not isinstance(COURSE_NOMINALE_MM, (int, float)) or COURSE_NOMINALE_MM <= 0:
            erreurs.append(f"COURSE_NOMINALE_MM = {COURSE_NOMINALE_MM!r} : None ou nombre > 0")
        else:
            if COURSE_NOMINALE_MM <= 2 * MARGE_LIMITE_LOGICIELLE_MM:
                erreurs.append("COURSE_NOMINALE_MM doit dépasser 2 × MARGE_LIMITE_LOGICIELLE_MM")
            if COURSE_MAX_RECHERCHE_MM <= COURSE_NOMINALE_MM:
                erreurs.append("COURSE_MAX_RECHERCHE_MM doit dépasser COURSE_NOMINALE_MM")
            if POSITION_INTERMEDIAIRE_MM is not None and not (
                    0 < POSITION_INTERMEDIAIRE_MM < COURSE_NOMINALE_MM):
                erreurs.append("POSITION_INTERMEDIAIRE_MM doit être dans la course")
    if POSITION_INTERMEDIAIRE_MM is not None and (
            not isinstance(POSITION_INTERMEDIAIRE_MM, (int, float)) or POSITION_INTERMEDIAIRE_MM <= 0):
        erreurs.append(f"POSITION_INTERMEDIAIRE_MM = {POSITION_INTERMEDIAIRE_MM!r} : None ou nombre > 0")
    if RECUL_ORIGINE_MM >= DEGAGEMENT_MAX_MM:
        erreurs.append("RECUL_ORIGINE_MM doit être < DEGAGEMENT_MAX_MM (sinon E22 au recul)")
    if DEPASSEMENT_APPROCHE_MM >= MARGE_LIMITE_LOGICIELLE_MM:
        # L'approche dans un sens peut dépasser la cible : elle doit rester dans la course.
        erreurs.append("DEPASSEMENT_APPROCHE_MM doit être < MARGE_LIMITE_LOGICIELLE_MM")
    # Distance parcourue entre l'arrivée sur un galet et l'arrêt, à la vitesse par
    # défaut : lectures consécutives + une période de lecture. Doit rester sous la
    # marge logicielle (pas de butée mécanique, D 09/12). Distance réelle : essai_03.
    retard_mm = VITESSE_TRANSLATION_DEFAUT_MM_S * (CAPTEUR_LECTURES_ARRET + 1) / FREQUENCE_LECTURE_ENTREES_HZ
    if retard_mm >= MARGE_LIMITE_LOGICIELLE_MM:
        erreurs.append(f"MARGE_LIMITE_LOGICIELLE_MM trop petite : le retard de lecture fait déjà {retard_mm:.3f} mm")
    if ANTI_REBOND_CAPTEUR_S * FREQUENCE_LECTURE_ENTREES_HZ < CAPTEUR_LECTURES_ARRET:
        erreurs.append("ANTI_REBOND_CAPTEUR_S plus court que CAPTEUR_LECTURES_ARRET lectures")

    if erreurs:
        raise ValueError("config.py :\n  - " + "\n  - ".join(erreurs))


def resume_a_verifier() -> list[str]:
    """Lignes à afficher au démarrage : ce qui n'est pas encore relevé au banc."""
    # Un réglage déjà annoncé par sa valeur actuelle n'est pas répété (essai 0, 14/12).
    deja = set()
    tete = []
    if not KM1_CONTACT_PRESENT:
        tete.append("KM1_CONTACT_PRESENT = False : la RPi ne voit pas l'AU (puissance = null)")
        deja.add("KM1_CONTACT_PRESENT")
    if COURSE_NOMINALE_MM is None:
        tete.append("COURSE_NOMINALE_MM = None : translations 2 et 3 refusées (E11)")
        deja.add("COURSE_NOMINALE_MM")
    return tete + [f"{nom} : {raison}" for nom, raison in A_VERIFIER.items() if nom not in deja]
