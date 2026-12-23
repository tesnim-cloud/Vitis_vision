#!/bin/bash
# lancer_vitis.sh — démarre la caméra 1 + l'IHM tactile en une seule commande (ou un seul appui sur l'icône).
cd "$(dirname "$0")/methodes" || exit 1      # dossier du programme Python
exec python3 profil_coupe_0p01mm.py 0 "$@"   # caméra 0 ; l'IHM C# est lancée par Python, en plein écran
