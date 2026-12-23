# Optimisation du système de la RPi 5

Créé le 15/12/2026, mis à jour le 15/12/2026 après le relevé de Julien (copies d'écran, 14:17).
Demande : désactiver ce qui ne servira jamais, pour moins de charge et moins de chaleur. **Rien n'est encore appliqué.**

## Réponses de Julien (15/12/2026) [D]
- Production : l'accès par Raspberry Pi Connect **en mode bureau** reste possible.
- Ventilateur branché sur le connecteur ventilateur 4 broches de la RPi 5.
- Mises à jour par Internet (automatiques ou à la main : question 2).
- Pas de SSH. Pas de clé USB.

## Relevé du 15/12/2026 [C]
- Mesures prises **1 min après le démarrage** (charge 1,67 : démarrage en cours), VS Code ouvert : 50,5 °C, `throttled=0x0`, 2,4 GHz, CPU 90,9 % libre, 1 970 Mo utilisés sur 8 062, swap 2 048 Mo (zram, timer `rpi-zram-writeback`), 0 utilisé. Pas représentatif : à refaire (§ 5).
- 47 unités système et 24 unités utilisateur actives (liste complète dans les copies d'écran ; reprise par lot ci-dessous).
- `config.txt` : `i2c_arm=on`, `spi` commenté, `audio=on`, `camera_auto_detect=1`, `display_auto_detect=1`, `vc4-kms-v3d`, `arm_boost=1`, `[pi5] nospi10`, et sous `[all]` : `uart0=on`, `dtoverlay=w1-gpio`, `i2c_arm_baudrate=400000`.
- Absents : ModemManager, `hciuart`, `wayvnc.service` autonome, rsyslog.
- GPIO du programme : PUL 17 et 27, sorties à 0 : 16, 20, 26, I2C 2/3 [C `config.py`]. `uart0` prend GPIO 14/15 ; `w1-gpio` prend GPIO 4 par défaut : rien dans le dépôt ne les utilise.

## Lot 1 : à désactiver (aucun usage, réversible)
| Élément | Unités / ligne | Pourquoi |
|---|---|---|
| Bluetooth | `bluetooth.service` ; utilisateur `mpris-proxy.service` ; `dtoverlay=disable-bt` | aucun usage, aucun prévu |
| Impression | `cups.service`, `cups.socket`, `cups.path` | aucune imprimante |
| Noms `.local` | `avahi-daemon.service`, `avahi-daemon.socket` | aucun usage dans le dépôt ; le PC vise 192.168.10.2 ; Connect passe par Internet |
| Partages NFS | `rpcbind.service`, `rpcbind.socket`, `nfs-blkmap.service`, `nfs-client.target` | aucun partage réseau dans le projet |
| Clés USB | `udisks2.service` | pas de clé USB (D) ; peut être relancé à la demande par le bureau, à voir au relevé |
| SSH | `ssh.service`, `sshswitch.service` | pas de SSH (D) ; moins de portes ouvertes |
| Audio | `dtparam=audio=off` | aucun son |
| Caméra CSI | `camera_auto_detect=0` | caméras sur le PC |
| Écran DSI | `display_auto_detect=0` | jamais d'écran |

## Lot 2 : en attente d'une vérification ou d'une réponse
| Élément | Ce qui manque |
|---|---|
| `dtparam=uart0=on` (GPIO 14/15) | question 1 : qui l'a ajouté, quelque chose est-il câblé ? |
| `dtoverlay=w1-gpio` (GPIO 4) | **mesuré [C 15/12] : le fil noyau `w1_bus_master1` prend 9,2 % du CPU** (2e après `labwc`, 11,7 %). Retrait si `ls /sys/bus/w1/devices/` ne montre que `w1_bus_master1` (aucune sonde vue) et si rien n'est câblé sur GPIO 4 (question 1). Retrait : ligne mise en commentaire. |
| cloud-init (`cloud-*`, `cloud-init-hotplugd.socket`) | sert à la 1re mise en route ; vérifier d'abord que le Wi-Fi ne dépend pas de lui (`ls /etc/netplan`, `nmcli -f NAME,FILENAME con show`). Perdre le Wi-Fi = perdre Connect, sans écran pour réparer |
| `apt-daily.timer`, `apt-daily-upgrade.timer` | question 2 |
| PipeWire (`pipewire*`, `wireplumber`, `filter-chain`) | effet sur Connect bureau non vérifié ; gain à mesurer d'abord |

## À garder
Bureau et Connect (`lightdm`, `accounts-daemon`, `rpi-connect*`, `wayvnc-control`, `xdg-desktop-portal-*`, `glamor-test`) ; réseau (`NetworkManager*`, `wpa_supplicant`, `NetworkManager-wait-online` : `vitis-rpi.service` attend `network-online.target`) ; `systemd-timesyncd` ; `apparmor` ; `cron` ; `rpi-eeprom-update` ; `rp1-test` ; maintenance (`fstrim`, `e2scrub*`, `logrotate`, `dpkg-db-backup`, `systemd-tmpfiles`, `man-db`) ; zram ; sockets utilisateur (`gpg-agent*`, `gnome-keyring*`, `gcr-ssh-agent`, `ssh-agent`, `keyboxd`, `dirmngr`, `pk-debconf-helper` : aucun processus tant qu'ils ne servent pas) ; `getty@`, `console-setup`, `keyboard-setup` ; `systemd-pstore` ; `regenerate_ssh_host_keys` (1er démarrage seulement). Ventilateur : courbe du firmware par défaut. Gouverneur CPU et `arm_boost` : inchangés (tx_pulse mesuré ainsi, C17).

## Ventilateur toujours à fond (demande de Julien, 15/12/2026) [D]
Source : `overlays/README` (raspberrypi/linux, rpi-6.12.y, section base DTB) et documentation Raspberry Pi 5 (« Raspberry Pi 5 fans »).
- Documenté : 4 paliers `fan_temp0` à `fan_temp3` (millidegrés, défauts 50000, 60000, 67500, 75000), `fan_tempN_hyst` (défaut 5000), `fan_tempN_speed` (0-255, défauts 75, 125, 175, 250). Sous `fan_temp0`, ventilateur arrêté.
- **Pas d'option documentée « toujours à fond ».** Moyen retenu : les 4 vitesses à 255 (sinon le palier 1 redescend à 125 au-dessus de 60 °C) et `fan_temp0` à 1000 (1 °C) avec `fan_temp0_hyst=1000`. Ces deux dernières valeurs sont un choix : le comportement en bas de plage n'est pas documenté. **Vérification obligatoire** après redémarrage : `pwm1` = 255 et `fan1_input` (tr/min) non nul.
- Non documenté : vitesse pendant le démarrage avant le noyau. RPi hors tension (AU) : ventilateur arrêté.
- Conséquence : usure du ventilateur plus rapide (à surveiller, à remplacer plus tôt).

## Commandes du lot 1 (sur la RPi, programme arrêté)
```bash
sudo systemctl disable --now bluetooth.service
systemctl --user disable --now mpris-proxy.service
sudo systemctl disable --now cups.service cups.socket cups.path
sudo systemctl disable --now avahi-daemon.service avahi-daemon.socket
sudo systemctl disable --now rpcbind.service rpcbind.socket nfs-blkmap.service nfs-client.target
sudo systemctl disable --now udisks2.service
sudo systemctl disable --now ssh.service sshswitch.service
sudo cp /boot/firmware/config.txt /boot/firmware/config.txt.avant_optim
sudo sed -i 's/^dtparam=audio=on/dtparam=audio=off/; s/^camera_auto_detect=1/camera_auto_detect=0/; s/^display_auto_detect=1/display_auto_detect=0/' /boot/firmware/config.txt
echo "dtoverlay=disable-bt" | sudo tee -a /boot/firmware/config.txt
sudo reboot
```
La dernière section de `config.txt` est `[all]` (relevé) : la ligne ajoutée y tombe. Retour arrière : `sudo cp /boot/firmware/config.txt.avant_optim /boot/firmware/config.txt` et `sudo systemctl enable --now <unité>`.

## Contrôles après redémarrage
1. Connect en mode bureau fonctionne (Wi-Fi).
2. `systemctl --failed` : aucune unité en échec.
3. `ping -c 3 192.168.10.1` (PC vision allumé) et essai 0 sans nouvel échec.

## 5. Mesure avant / après (même conditions)
RPi démarrée depuis **au moins 10 min**, programme arrêté, VS Code fermé, puis la même chose VS Code ouvert :
```bash
uptime ; vcgencmd measure_temp ; vcgencmd get_throttled ; free -m
top -b -n 1 -o %CPU | head -20
```
À faire une fois avant le lot 1, une fois après.

## Questions à Julien (15/12/2026, après le relevé)
1. `dtparam=uart0=on` et `dtoverlay=w1-gpio` sont dans `config.txt` : est-ce que quelque chose est câblé sur GPIO 4 (sonde 1-Wire) ou sur GPIO 14/15 (série) ? Sinon on les retire.
2. Mises à jour : automatiques sans toi, ou lancées à la main (`sudo apt update && sudo apt full-upgrade`) ? En production, une mise à jour seule peut changer Python ou lgpio sans prévenir. Pour savoir ce qui est installé : `dpkg -l unattended-upgrades`.
