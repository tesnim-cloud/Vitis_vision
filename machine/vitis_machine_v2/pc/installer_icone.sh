#!/bin/bash
# installer_icone.sh (V2, icône ROUGE « Vitis Optima V2 ») — À FAIRE UNE SEULE FOIS sur le mini PC (par Tesnim, avant de livrer la machine).
# Met une icône « Vitis Optima » sur le BUREAU, dans le MENU des applications et dans le DOCK.
# Le client clique sur l'icône → caméras + IHM + RPi démarrent (pas de terminal, pas de commande).
#   ./installer_icone.sh                  icône bureau + menu + dock
#   ./installer_icone.sh --demarrage-auto en plus : l'IHM s'ouvre toute seule à l'ouverture de session
#   ./installer_icone.sh --desinstaller   enlève tout (icônes, démarrage auto)
ICI="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"           # dossier pc/
NOM="vitis-optima-v2.desktop"               # V2 : icône à part (la V1 reste)
MENU="$HOME/.local/share/applications/$NOM"
AUTO="$HOME/.config/autostart/$NOM"
BUREAU="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"   # « Bureau » si Ubuntu en français

if [ "$1" = "--desinstaller" ]; then
  rm -f "$MENU" "$AUTO" "$BUREAU/$NOM"
  if command -v gsettings >/dev/null; then                         # retire du dock
    fav=$(gsettings get org.gnome.shell favorite-apps 2>/dev/null)
    [ -n "$fav" ] && gsettings set org.gnome.shell favorite-apps "$(echo "$fav" | sed "s/, '$NOM'//; s/'$NOM', //; s/'$NOM'//")"
  fi
  echo "Icônes Vitis Optima V2 enlevées (la V1 reste)."; exit 0
fi

echo "1/5  Droits d'exécution des scripts"
chmod +x "$ICI/vitis_optima.sh" "$ICI/lancer_vitis.sh"

echo "2/5  Petits outils d'affichage (messages à l'écran) — mot de passe du mini PC si demandé"
manque=()
command -v zenity >/dev/null || manque+=(zenity)                  # fenêtres de message (erreur, démarrage)
command -v wmctrl >/dev/null || manque+=(wmctrl)                  # ramener la fenêtre devant au 2e clic
if [ ${#manque[@]} -gt 0 ]; then
  sudo apt-get install -y "${manque[@]}" || echo "   (pas grave : sans eux, les messages vont seulement dans le journal)"
fi

echo "3/5  Compilation de l'IHM (pour que le 1er clic soit rapide)"
DOTNET="$(command -v dotnet || echo "$HOME/.dotnet/dotnet")"
if [ -x "$DOTNET" ]; then
  "$DOTNET" build -c Release "$ICI/VitisIHM" -v quiet -nologo || { echo "!! La compilation de l'IHM a échoué : corriger avant de livrer."; exit 1; }
else
  echo "!! dotnet introuvable : installer le SDK .NET avant de livrer (voir README)."; exit 1
fi

echo "4/5  Icône (bureau + menu des applications + dock)"
mkdir -p "$(dirname "$MENU")"
cat > "$MENU" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Vitis Optima V2
GenericName=Machine de coupe des greffons
Comment=V2 (point de coupe à droite du nœud) : démarre les caméras, l'écran de la machine et la liaison avec la Raspberry Pi
Exec="$ICI/vitis_optima.sh"
Path=$ICI
Icon=$ICI/icone/vitis_optima_v2.png
Terminal=false
Categories=Utility;
StartupNotify=true
SingleMainWindow=true
Actions=Arreter;SansRpi;Journaux;

[Desktop Action Arreter]
Name=Forcer l'arrêt
Exec="$ICI/vitis_optima.sh" --arreter

[Desktop Action SansRpi]
Name=Vision seule (sans la Raspberry Pi)
Exec="$ICI/vitis_optima.sh" --sans-rpi

[Desktop Action Journaux]
Name=Ouvrir les journaux
Exec=xdg-open "$HOME/.local/share/vitis_optima_v2/journaux"
EOF
chmod +x "$MENU"
mkdir -p "$HOME/.local/share/vitis_optima_v2/journaux"
if [ -d "$BUREAU" ]; then
  cp "$MENU" "$BUREAU/$NOM"
  chmod +x "$BUREAU/$NOM"
  gio set "$BUREAU/$NOM" metadata::trusted true 2>/dev/null       # Ubuntu : icône « de confiance » (lançable)
fi
command -v update-desktop-database >/dev/null && update-desktop-database "$(dirname "$MENU")" 2>/dev/null
if command -v gsettings >/dev/null; then                           # épinglée dans le dock (barre de gauche)
  fav=$(gsettings get org.gnome.shell favorite-apps 2>/dev/null)
  if [ -n "$fav" ] && [[ "$fav" != *"$NOM"* ]]; then
    if [ "$fav" = "@as []" ]; then gsettings set org.gnome.shell favorite-apps "['$NOM']"
    else gsettings set org.gnome.shell favorite-apps "$(echo "$fav" | sed "s/\]$/, '$NOM']/")"; fi
  fi
fi

echo "5/5  Démarrage automatique"
if [ "$1" = "--demarrage-auto" ]; then
  mkdir -p "$(dirname "$AUTO")"
  sed '/^\[Desktop Action/,$d; /^Actions=/d' "$MENU" > "$AUTO"   # sans le menu clic droit
  echo "X-GNOME-Autostart-Delay=2" >> "$AUTO"                     # 2 s après l'ouverture de session
  echo "   L'IHM s'ouvrira toute seule à chaque ouverture de session."
else
  rm -f "$AUTO"
  echo "   Non (relancer avec --demarrage-auto pour l'activer)."
fi

echo
echo "Fini. Icône ROUGE « Vitis Optima V2 » : sur le bureau ($BUREAU), dans le menu et dans le dock."
echo "Si l'icône du bureau affiche une croix : clic droit dessus → « Autoriser le lancement »."
