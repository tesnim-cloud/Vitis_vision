#!/bin/bash
# vitis_optima.sh (V2 : point de coupe à DROITE du nœud) — lancé par l'ICÔNE ROUGE « Vitis Optima V2 » du bureau (pas de terminal pour le client).
# Fait la même chose que ./lancer_vitis.sh, plus :
#   • un seul programme à la fois (2e clic pendant que ça tourne → rien de neuf, message) ;
#   • si l'IHM a disparu mais que Python tourne encore (caméras bloquées) → on arrête l'ancien et on relance ;
#   • messages à l'écran (démarrage, erreur) au lieu d'un terminal ;
#   • journal de chaque lancement dans ~/.local/share/vitis_optima_v2/journaux/ (les 20 derniers gardés).
# Options : --arreter = arrête tout (menu clic droit de l'icône « Forcer l'arrêt »)
#           les autres options passent à lancer_vitis.sh (ex. --sans-rpi).
ICI="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"           # dossier pc/ (même si lancé par un lien)
DOSSIER_LOG="$HOME/.local/share/vitis_optima_v2/journaux"   # V2 : journaux à part
VERROU="${XDG_RUNTIME_DIR:-/tmp}/vitis_optima.lock"              # MÊME verrou que la V1 : V1 et V2 jamais en même temps (caméras)
PIDS="${XDG_RUNTIME_DIR:-/tmp}/vitis_optima.pid"                 # n° du groupe de processus en cours
mkdir -p "$DOSSIER_LOG"

# Une icône lancée par le bureau n'a pas le PATH du terminal : on ajoute les endroits habituels
export PATH="$HOME/.dotnet:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
# DOTNET_ROOT = dossier où .NET est VRAIMENT installé (sinon l'IHM dit « You must install .NET »).
# ~/.dotnet existe souvent sans .NET dedans (cache, outils) : on ne s'y fie que s'il contient le programme dotnet.
unset DOTNET_ROOT
if [ -x "$HOME/.dotnet/dotnet" ]; then
  export DOTNET_ROOT="$HOME/.dotnet"                              # .NET installé à la main dans ~/.dotnet
elif command -v dotnet >/dev/null; then
  export DOTNET_ROOT="$(dirname "$(readlink -f "$(command -v dotnet)")")"   # .NET d'apt (ex. /usr/lib/dotnet)
fi

message() {   # message <info|erreur> <texte> : fenêtre si zenity, sinon notification, sinon journal
  local type="$1" texte="$2"
  if command -v zenity >/dev/null; then
    if [ "$type" = erreur ]; then zenity --error --title="Vitis Optima V2" --width=520 --text="$texte" 2>/dev/null
    else zenity --notification --text="Vitis Optima V2 : $texte" 2>/dev/null 9>&- & fi   # 9>&- : ne garde pas le verrou
  elif command -v notify-send >/dev/null; then
    notify-send -a "Vitis Optima V2" $([ "$type" = erreur ] && echo "-u critical") "Vitis Optima V2" "$texte"
  fi
  echo "[$type] $texte"
}

ihm_ouverte() { pgrep -u "$(id -u)" -x "VitisIHM" >/dev/null; }      # la fenêtre C# tourne-t-elle ? (nom exact du programme)
age_lancement() {   # secondes depuis le lancement en cours (grand nombre si inconnu)
  local t; t=$(cut -d' ' -f2 "$PIDS" 2>/dev/null); [ -n "$t" ] && echo $(( $(date +%s) - t )) || echo 99999
}

arreter_tout() {   # arrête le programme en cours (tout son groupe : Python + IHM)
  if [ -f "$PIDS" ]; then
    local g; g=$(cut -d' ' -f1 "$PIDS")
    kill -TERM -- "-$g" 2>/dev/null; sleep 2; kill -KILL -- "-$g" 2>/dev/null
    rm -f "$PIDS"
  fi
  pkill -u "$(id -u)" -f "methodes/main.py|python3 main.py" 2>/dev/null   # au cas où (lancé à la main)
  pkill -u "$(id -u)" -x "VitisIHM" 2>/dev/null
}

if [ "$1" = "--arreter" ]; then                                   # menu clic droit « Forcer l'arrêt »
  arreter_tout; message info "programme arrêté"; exit 0
fi

exec 9>"$VERROU"                                                  # prend le verrou (gardé jusqu'à la fin)
if ! flock -n 9; then                                             # déjà lancé
  if ihm_ouverte; then
    command -v wmctrl >/dev/null && wmctrl -a "Vitis" 2>/dev/null # ramène la fenêtre devant (si wmctrl installé)
    message info "déjà ouvert"
    exit 0
  fi
  if [ "$(age_lancement)" -lt 90 ]; then                          # lancé il y a moins de 90 s : il démarre encore
    message info "démarrage en cours…"
    exit 0
  fi
  arreter_tout                                                    # Python sans IHM depuis longtemps : on relance
  sleep 1
  flock -w 10 9 || { message erreur "Impossible d'arrêter l'ancien programme.
Redémarrer le mini PC."; exit 1; }
fi

ls -1t "$DOSSIER_LOG"/vitis_*.log 2>/dev/null | tail -n +21 | xargs -r rm -f   # garde les 20 derniers journaux
JOURNAL="$DOSSIER_LOG/vitis_$(date +%Y%m%d_%H%M%S).log"
message info "démarrage…"

setsid "$ICI/lancer_vitis.sh" "$@" >"$JOURNAL" 2>&1 < /dev/null & # nouveau groupe : arrêt propre de tout d'un coup
echo "$! $(date +%s)" > "$PIDS"                                   # n° de groupe + heure de lancement
wait $!
code=$?
kill -TERM -- "-$(cut -d' ' -f1 "$PIDS")" 2>/dev/null          # ferme ce qui resterait (IHM orpheline si Python a planté)
rm -f "$PIDS"

# 0 = QUITTER ; 139 = « segfault à la sortie » (connu, sans conséquence) ; 143 / 137 = arrêté par --arreter
case $code in
  0|139|143|137) exit 0 ;;
esac
fin=$(tail -n 12 "$JOURNAL" | sed 's/&/et/g; s/</(/g; s/>/)/g')  # zenity lit du balisage : on neutralise < > &
message erreur "Le programme s'est arrêté avec une erreur (code $code).

Dernières lignes :
$fin

Journal complet :
$JOURNAL"
exit $code
