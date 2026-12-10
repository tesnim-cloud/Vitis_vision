#!/bin/bash
# lancer_vitis.sh — VISION DE LA MACHINE : caméra 1 + caméra 2 + IHM tactile, en UNE commande (ou un appui sur l'icône).
#   CAM_COUPE  = caméra 1 « coupe »  (vue de côté, AVANT la coupe : nœud, oblong, périgée, ligne et zone de coupe) ;
#   CAM_OBLONG = caméra 2 « oblong » (EN FACE de la face coupée, APRÈS la coupe : 2 oblongs, diamètres, catégorie).
# Numéro Basler (0, 1 : ordre USB) ou, plus sûr, N° DE SÉRIE (ex. 40123456 : ne change jamais).
# Images inversées sur l'écran ? échanger les 2 valeurs ci-dessous.
# Options en plus (ajoutées à la fin) : --ecran 1 (IHM sur l'écran n° 1) · --fenetre (IHM en fenêtre, pour développer)
CAM_COUPE=1
CAM_OBLONG=0
cd "$(dirname "$0")/vision" || exit 1                                    # dossier du programme Python
exec python3 vitis_vision.py "$CAM_COUPE" --cam2 "$CAM_OBLONG" "$@"      # l'IHM C# (../ihm) est lancée par Python
