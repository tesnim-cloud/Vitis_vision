#!/bin/bash
# lancer_vitis.sh — démarre les 2 caméras + l'IHM tactile en une seule commande (ou un seul appui sur l'icône).
#   CAM_COUPE  = caméra « coupe »  (vue de côté : nœud, périgée, ligne et zone de coupe, face PRÉDITE) ;
#   CAM_OBLONG = caméra « oblong » (en face de la face coupée : contour, surface, grand D, petit D RÉELS).
# Numéro Basler (0, 1 : ordre USB) ou, plus sûr, N° DE SÉRIE (ex. 40123456 : ne change jamais).
# Si les images sont inversées sur l'écran : échanger les 2 valeurs ci-dessous.
CAM_COUPE=1
CAM_OBLONG=0
cd "$(dirname "$0")/methodes" || exit 1                                  # dossier du programme Python
exec python3 profil_coupe_0p01mm.py "$CAM_COUPE" --cam2 "$CAM_OBLONG" "$@"   # l'IHM C# est lancée par Python
