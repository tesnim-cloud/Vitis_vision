# -*- coding: utf-8 -*-
"""
config.py : tous les réglages du programme PC vision (vision_machine_ihm).

Rien d'autre ne contient de valeur en dur : on règle ici, au banc.
Les valeurs marquées [BANC] sont à mesurer avec Julien (réponse au protocole, § mesures du 11/12).
"""

# ---------------------------------------------------------------------------
# Liaison PC -> RPi (protocole RPi <-> PC vision v1, § 2)
# ---------------------------------------------------------------------------
RPI_IP = "192.168.10.2"          # adresse de la RPi sur le câble Ethernet direct
RPI_PORT = 5005                  # port TCP du serveur de la RPi
PROTOCOLE_VERSION = 1            # numéro de version envoyé dans HELLO
PING_PERIODE_S = 1.0             # le PC envoie PING si rien envoyé depuis 1 s (§ 4.5)
DELAI_ACK_S = 5.0                # temps max pour recevoir ACK ou ERR après un ordre
MARGE_DONE_S = 5.0               # marge ajoutée à duree_max_s avant d'abandonner l'attente de DONE
DELAI_CONNEXION_S = 3.0          # temps max pour ouvrir le socket TCP
TAILLE_MAX_LIGNE = 64 * 1024     # 64 Kio par message, comme la RPi (§ 2)

# Simulateur (pour essayer sans la machine) : python main.py --simulateur
SIMU_IP = "127.0.0.1"            # le simulateur écoute en local
SIMU_PORT = 5005                 # même port que la vraie RPi

# ---------------------------------------------------------------------------
# Liaison IHM C# <-> programme Python (local au mini PC)
# ---------------------------------------------------------------------------
IHM_IP = "127.0.0.1"             # l'IHM tourne sur le même PC : écoute locale seulement
IHM_PORT = 5010                  # port du serveur IHM (différent de celui de la RPi)

# ---------------------------------------------------------------------------
# Repère machine (mm, repère de la RPi : 0 = fin de course d'origine) [BANC]
# ---------------------------------------------------------------------------
POS_CHARGEMENT_MM = 10.0         # [BANC] position où l'opérateur pose / retire la branche
POS_CAMERA1_MM = 120.0           # [BANC] position où le point visé est sur l'axe de la caméra 1
DECALAGE_CAM1_LAME_MM = 60.0     # [BANC] position(lame) - position(caméra 1) pour un même point de la branche
DECALAGE_LAME_CAM2_MM = 40.0     # [BANC] position(caméra 2) - position(lame) pour amener la face coupée devant la caméra 2

# ---------------------------------------------------------------------------
# Cycle
# ---------------------------------------------------------------------------
PAS_ROTATION_DEG = 10.0          # [à confirmer] pas de l'analyse en rotation
NB_PAS_ROTATION = 26             # [à confirmer] 26 x 10° = 260° (protocole § 5)
STABILISATION_S = 0.3            # [BANC] attente RPi après l'arrêt moteur, avant DONE (pas de flou)
TOLERANCE_CENTRAGE_MM = 0.05     # le nœud est "centré" sous la caméra 1 si l'écart est plus petit
NB_MAX_CORRECTIONS = 3           # corrections de centrage au plus (ordre 3) avant de continuer

# ---------------------------------------------------------------------------
# Déplacements manuels (écran Machine de l'IHM)
# ---------------------------------------------------------------------------
JOG_MAX_MM = 50.0                # [à confirmer avec Julien] pas manuel max en translation
JOG_MAX_DEG = 90.0               # [à confirmer avec Julien] pas manuel max en rotation

# ---------------------------------------------------------------------------
# Dossiers
# ---------------------------------------------------------------------------
DOSSIER_IMAGES = "images"        # images enregistrées par branche (relatif au dossier du programme)
DOSSIER_JOURNAL = "journal"      # journaux texte du programme
