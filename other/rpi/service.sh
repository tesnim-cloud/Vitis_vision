#!/bin/sh
# service.sh : le programme de la RPi en service systemd, en une commande.
#
#   sh service.sh installer   première fois : installe, démarre au boot, démarre maintenant
#   sh service.sh maj         après un git pull : vérifie PUIS redémarre (sinon garde l'ancien)
#   sh service.sh etat        tourne ? dernières lignes du journal
#   sh service.sh arreter     avant un essai de banc (le service et les essais ne tournent jamais ensemble)
#   sh service.sh demarrer    après l'essai
#
# Chemins et utilisateur pris là où se trouve ce script : rien à adapter à la main.
# Le fichier de Tesnim est lu dans machine/vitis_machine/protocole/ (dépôt cloné en entier).
set -eu

RPI="$(cd "$(dirname "$0")" && pwd)"
SERVICE=vitis-rpi.service
UTILISATEUR="${SUDO_USER:-$(id -un)}"

verifier() {
    echo "== vérification (config.py + fichier de Tesnim)"
    if ! (cd "$RPI" && python3 -m vitis_rpi.main --verifier); then
        echo "!! VÉRIFICATION ÉCHOUÉE : service NON (re)démarré. Voir le message ci-dessus."
        exit 2
    fi
}

installer_fichier() {
    # Copie du modèle avec le vrai dossier et le vrai utilisateur.
    sed -e "s|^User=.*|User=$UTILISATEUR|" \
        -e "s|^WorkingDirectory=.*|WorkingDirectory=$RPI|" \
        "$RPI/$SERVICE" | sudo tee "/etc/systemd/system/$SERVICE" > /dev/null
    sudo systemctl daemon-reload
}

etat() {
    systemctl --no-pager --lines=0 status "$SERVICE" || true
    echo "== journal (20 dernières lignes)"
    journalctl -u "$SERVICE" -n 20 --no-pager || true
}

case "${1:-}" in
    installer) verifier; installer_fichier; sudo systemctl enable "$SERVICE"; sudo systemctl restart "$SERVICE"; sleep 2; etat ;;
    maj)       verifier; installer_fichier; sudo systemctl restart "$SERVICE"; sleep 2; etat ;;
    etat)      etat ;;
    arreter)   sudo systemctl stop "$SERVICE"; echo "service arrêté (relais à 0, moteurs libres)" ;;
    demarrer)  sudo systemctl start "$SERVICE"; sleep 2; etat ;;
    *) sed -n '2,9p' "$0"; exit 1 ;;
esac
