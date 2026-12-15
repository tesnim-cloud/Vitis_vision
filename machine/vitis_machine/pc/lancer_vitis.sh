#!/bin/bash
# lancer_vitis.sh — démarre TOUT le poste PC (Ubuntu) : 2 caméras + IHM tactile + pilotage de la RPi.
#   CAM_COUPE  = caméra « coupe »  (vue de côté : nœud, ligne de coupe, face PRÉDITE)
#   CAM_OBLONG = caméra « oblong » (en face de la face coupée : surface, grand D, petit D RÉELS)
# N° DE SÉRIE Basler (ne change jamais). Si les images sont inversées : échanger les 2 valeurs.
# Options en plus : --sans-rpi (vision seule) · --rpi 192.168.10.2 (autre adresse)
CAM_COUPE=41968012
CAM_OBLONG=42057811
cd "$(dirname "$0")/methodes" || exit 1
exec python3 main.py "$CAM_COUPE" --cam2 "$CAM_OBLONG" "$@"
