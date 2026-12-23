#!/bin/bash
# lancer_vitis.sh — démarre TOUT depuis le mini PC : 2 caméras + IHM tactile + pilotage de la RPi.
# On ne touche jamais la RPi : son programme tourne en service (démarré à l'allumage, voir ../README.md
# « Installation une fois ») ; s'il ne répond pas, ce script le redémarre à distance (SSH).
#   CAM_COUPE  = caméra « coupe »  (vue de côté : nœud, ligne de coupe, face PRÉDITE)
#   CAM_OBLONG = caméra « oblong » (en face de la face coupée : surface, grand D, petit D RÉELS)
# N° DE SÉRIE Basler (ne change jamais). Si les images sont inversées : échanger les 2 valeurs.
# Options en plus : --sans-rpi (vision seule) · --rpi 192.168.10.2 (autre adresse)
# 15/12 (Tesnim, sur la machine) : images inversées -> valeurs échangées.
CAM_COUPE=42057811
CAM_OBLONG=41968012
RPI=192.168.10.2                 # adresse de la RPi sur le câble Ethernet
RPI_USER=bebl                    # compte de la RPi

# Sans terminal (lancé par l'icône du bureau) : ssh ne peut pas demander de mot de passe → BatchMode + sudo -n
if [ -t 0 ]; then SSH_OPT=(-t); SUDO="sudo"; else SSH_OPT=(-o BatchMode=yes); SUDO="sudo -n"; fi

rpi_repond() { timeout 2 bash -c "</dev/tcp/$RPI/5005" 2>/dev/null; }   # le port 5005 répond-il ?

# RPi vérifiée EN PARALLÈLE (Tesnim 23/12) : la vision et l'IHM démarrent tout de suite ;
# le PC se connecte tout seul à la RPi dès qu'elle répond (nouvel essai chaque seconde).
verifier_rpi() {
  if [[ " $* " != *" --sans-rpi "* ]]; then
    if ! rpi_repond; then
      echo "RPi : programme pas joignable sur $RPI:5005 -> redémarrage du service à distance"
      echo "      (mot de passe de $RPI_USER sur la RPi si demandé)"
      ssh "${SSH_OPT[@]}" -o ConnectTimeout=5 "$RPI_USER@$RPI" "$SUDO systemctl restart vitis-rpi.service" \
        || echo "!! SSH impossible : câble ? RPi allumée ? (voir README, « Installation une fois »)"
      for i in $(seq 1 30); do rpi_repond && break; sleep 1; done   # 30 s : la RPi peut être en train de démarrer
      if rpi_repond; then echo "RPi : programme démarré"; else
        echo "!! RPi toujours pas joignable : journal sur la RPi :"
        ssh -o BatchMode=yes -o ConnectTimeout=5 "$RPI_USER@$RPI" "journalctl -u vitis-rpi.service -n 15 --no-pager" 2>/dev/null
        echo "   Le programme PC démarre quand même et se connectera dès que la RPi répond."
      fi
    else
      echo "RPi : programme joignable ($RPI:5005)"
    fi
  fi
}
verifier_rpi "$@" &

cd "$(dirname "$0")/methodes" || exit 1
exec python3 main.py "$CAM_COUPE" --cam2 "$CAM_OBLONG" "$@"
