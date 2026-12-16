# rpi/tesnim/ : où est le programme de Tesnim

**Une seule copie du serveur dans tout le dépôt : celle de Tesnim** (D Julien 15/12/2026) :
`machine/vitis_machine/protocole/rpi_serveur_julien.py`.
La RPi la lit directement dans son dossier (`vitis_rpi/reglages_tesnim.py`, `FICHIER_TESNIM`). Elle n'est jamais copiée ni modifiée côté RPi.
Conséquence : sur la RPi, le dépôt doit être cloné en entier.

Le fichier contient le réseau (TCP, HELLO, PING, chien de garde) et le service d'ordres (0 à 10, vérifications, défauts). Sa classe `Materiel` est remplie par `vitis_rpi/materiel_tesnim.py`. Ses réglages sont remplacés au lancement par ceux de `config.py`, et ses écarts au protocole sont contournés par `reglages_tesnim.py`.

## Une nouvelle version de Tesnim
Sur la RPi, depuis `rpi/` :
```
git pull
sh service.sh maj
```
`maj` lance d'abord `python3 -m vitis_rpi.main --verifier`. Si un nom a changé (réglages, fonctions de `Materiel`, `Service`, `Serveur`), la vérification échoue et dit lequel. Le service n'est alors **pas** redémarré : l'ancienne version continue de tourner. Il faut alors adapter `reglages_tesnim.py` ou `materiel_tesnim.py`, jamais son fichier.
Une version qui respecte le contrat mais qui n'a jamais été essayée démarre quand même, pour ne pas bloquer son travail. Le journal dit « nouvelle version, pas encore essayée ». Julien la relit, lance les tests, puis ajoute son empreinte à `VERSIONS_ESSAYEES`.

## Versions essayées
Empreinte = SHA-256 sans les fins de ligne (même valeur sous Windows et sur la RPi).
| Version | Commit | Empreinte | Note |
|---|---|---|---|
| 1 | `98458d9` | `45191a16ec44` | 14/12/2026, première version (copiée alors dans `rpi/tesnim/`) |
| 2 | `eaa0141` | `785bf72c6eab` | 15/12/2026, borne de vitesse corrigée (`memoire/RAPPORT_DEFAUT_VITESSE_TESNIM.md`). Notre contournement de la borne reste en place, sans effet |

Jusqu'au 15/12/2026, une copie était gardée ici. Elle est supprimée pour qu'il n'en reste qu'une, la sienne (dans l'historique git, version 2 : commit `d88aa5d`).
