# Guide pour Tesnim : la RPi de la machine

**Passation (15/12/2026, Julien) : à partir de maintenant, tu gères aussi la RPi.** Julien ne travaille plus sur le projet. Ce dossier `rpi/` est le seul programme de la RPi : tu peux le modifier.
Référence de l'interface : [PROTOCOLE.md](PROTOCOLE.md). Fonctionnement interne : [README.md](README.md). État et historique : `memoire/AVANCEMENT.md`, `memoire/JOURNAL.md`.

## 1. Une seule version de chaque chose
| Quoi | Le seul endroit | Remarque |
|---|---|---|
| Programme de la RPi | **`rpi/`** (ce dossier) | Ta copie `machine/vitis_machine/rpi/` est plus ancienne : la supprimer. Elle n'a ni l'origine en 2 passes, ni l'arrêt aux galets, ni la règle de zone de coupe, ni `service.sh`. Son `essai_relais_ev.py` est à déplacer dans `rpi/essais/` si tu le gardes. |
| Serveur du protocole | **`machine/vitis_machine/protocole/rpi_serveur_julien.py`** (ton fichier) | La RPi le lit directement dans ton dossier, sans copie. |
| Protocole | **`rpi/PROTOCOLE.md`** | Tes copies `machine/vitis_machine/protocole/PROTOCOLE.md` et `machine/vitis_machine/rpi/PROTOCOLE.md` sont identiques à ce jour : en garder une seule. |
| Réglages machine (course, vitesses, capteurs) | **`rpi/vitis_rpi/config.py`** | C'est le seul fichier de réglage. Tes valeurs mesurées vont là. Le capteur intermédiaire (135,8 mm) y est depuis le 15/12. |

## 2. État au 15/12/2026
| Quoi | État |
|---|---|
| Programme | ton serveur, avec autour le matériel (`vitis_rpi/materiel_tesnim.py`), les réglages imposés et les contournements (`vitis_rpi/reglages_tesnim.py`, voir `memoire/RELECTURE_SERVEUR_TESNIM.md`), le lancement et l'arrêt sûr (`vitis_rpi/main.py`) |
| Tests | 275 verts sur PC (faux matériel) : `python -m unittest discover -s rpi/tests` depuis la racine |
| Mesures faites | 8 mm par tour, course 269 mm, capteur intermédiaire 135,8 mm, sens de la translation |
| À vérifier au banc | liste affichée par `python3 -m vitis_rpi.main --verifier` (vitesses, rampes, répétabilité de l'origine à 0,05 mm, temps du mandrin et de la lame, sens + de la rotation, à dire « horaire » ou « antihoraire » vu de la lame) |
| Ordre 7 COUPE | accepté seulement entre le capteur intermédiaire et le galet de COUPE (règle ajoutée le 15/12) |

## 3. Faire tourner la RPi
Sur la RPi, depuis `/home/bebl/Desktop/Vitis_vision/rpi` (dépôt cloné en entier : ton serveur est dans `machine/`) :
```
sh service.sh installer    # une fois : démarre à chaque allumage, et tout de suite
sh service.sh maj          # après chaque git pull : vérifie d'abord, puis redémarre (sinon l'ancienne version continue)
sh service.sh etat         # est-ce que ça tourne ? 20 dernières lignes du journal
sh service.sh arreter      # avant un essai de banc
sh service.sh demarrer     # après l'essai
```
Si tu as installé le service depuis ta copie, `sh service.sh installer` le remplace par celui de `rpi/`. Contrôle : `systemctl cat vitis-rpi.service | grep WorkingDirectory` doit finir par `Vitis_vision/rpi`.
Le service se relance tout seul toutes les 5 s en cas de problème (réseau absent au démarrage, I2C, essai qui tient la carte). Il ne se relance pas si `config.py` est faux ou si ton serveur ne colle plus au contrat : le journal dit pourquoi.

Sans la machine, sur ton PC : `python rpi/client_pc/simulateur_rpi.py` (réglages FICTIFS : seuls les messages et les erreurs comptent), puis `ClientRPi("127.0.0.1")`.

## 3 bis. Changer ton serveur
Tu le modifies dans `machine/vitis_machine/protocole/rpi_serveur_julien.py`. Sur la RPi : `git pull`, puis `sh service.sh maj`. Si un nom utilisé par `reglages_tesnim.py` ou `materiel_tesnim.py` a changé (réglages, fonctions de `Materiel`, de `Service` ou de `Serveur`), le programme refuse de démarrer et dit lequel. Il faut alors adapter ces deux fichiers. Une version qui respecte le contrat démarre, avec un avertissement au journal tant que son empreinte n'est pas dans `VERSIONS_ESSAYEES` (`reglages_tesnim.py`) : ajoute-la après tes tests.

## 4. Intégrer le client dans ton code
```python
from vitis_client import ClientRPi, ErreurRPi, LiaisonPerdue

rpi = ClientRPi("192.168.10.2")      # "127.0.0.1" avec le simulateur
rpi.connecter()                      # HELLO, fil de lecture, PING toutes les secondes
rpi.origine()                        # bloque jusqu'à la fin (DONE) ; ErreurRPi si refus (ERR)
rpi.mandrin_serrer()
rpi.translation_abs(120.0)           # renvoie le résultat (position atteinte…)
for _ in range(26):                  # analyse sur 260° : 26 × 10°, une image après chaque DONE
    rpi.rotation_rel(10.0)
    # ... prendre l'image ici : la branche est immobile
rpi.translation_abs(200.0)           # vers la lame
rpi.coupe()
rpi.mandrin_desserrer()
rpi.fermer()
```
- Mets le cycle dans **son propre fil**, jamais dans celui de l'IHM ni de la caméra (une translation lente ne doit rien figer).
- **Un seul programme** parle à la RPi : si l'IHM doit afficher l'état, elle passe par le même objet `rpi` (`rpi.dernier_etat`, file `rpi.evenements`).
- `rpi.arret()` peut être appelé depuis n'importe quel fil, pendant un autre ordre.
- Les événements (capteur, défaut, puissance, progression) arrivent dans `rpi.evenements` (`queue.Queue`).

## 5. Erreurs à traiter
| Code | Sens | Que faire |
|---|---|---|
| E04 | un ordre est déjà en cours | attendre sa fin |
| E10 | origine pas faite | `rpi.origine()` |
| E11 | hors course, ou course pas encore mesurée | corriger la cible ; course : essai 3 |
| E12 | puissance absente (AU) | déverrouiller l'AU, `rpi.acquitter()`, `rpi.origine()` |
| E13 | coupe demandée mandrin desserré | `rpi.mandrin_serrer()` d'abord |
| E14 | la RPi est en défaut | lire `rpi.etat()["defauts"]`, corriger, `rpi.acquitter()` |
| E20, E21, E22 | fin de course atteint, origine non trouvée, capteurs incohérents | appeler Julien si ça se répète ; sinon acquitter puis origine |
| E24 | liaison perdue (plus de PING depuis 3 s, ou liaison fermée pendant un ordre) | se reconnecter (même session, HELLO), `ETAT`, `ACQUITTER` : la RPi répond E05 à tout tant qu'il n'y a pas de nouveau HELLO |
Liste complète : PROTOCOLE.md § 8.

## 6. Sur la machine
1. Essais de banc : [essais/PROCEDURE_BANC.md](essais/PROCEDURE_BANC.md) (`sh service.sh arreter` avant, `sh service.sh demarrer` après). Ils affichent les lignes à reporter dans `rpi/vitis_rpi/config.py`.
2. Programme : le service (§ 3). Sur ton PC : `ClientRPi("192.168.10.2")`.

## 7. Sécurité
- Main sur l'**AU** pendant les translations : il n'y a pas de butée mécanique après les fins de course.
- Après un AU : la branche peut tomber (mandrin desserré), l'origine est à refaire.
- Jamais la main dans la zone de coupe quand l'air est branché.
- La RPi ne voit pas encore l'AU (contact non câblé) : après tout AU, acquitter et refaire l'origine, même si rien n'est signalé.

## 8. Ce qui n'existe pas encore (v1)
Rotation continue avec angle diffusé ; angle absolu de rotation (pas de capteur : le meilleur angle se retrouve par la vision) ; les positions de la caméra 1, de la lame et de la caméra 2 sont côté PC (`machine/vitis_machine/pc/methodes/main.py`, `[BANC]`), à mesurer sur la machine.
