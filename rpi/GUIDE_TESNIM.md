# Guide pour Tesnim : piloter la machine depuis le PC vision

Ce dossier `rpi/` est à Julien : tu ne le modifies pas, tu t'en sers. Une demande de changement passe par Julien.
Référence : [PROTOCOLE.md](PROTOCOLE.md) (lire le § 12 d'abord). Mise en route de la machine : [essais/PROCEDURE_BANC.md](essais/PROCEDURE_BANC.md).

## 1. En une phrase
La RPi est une boîte à outils fiable : tu lui envoies un ordre numéroté (aller à 120 mm, tourner de 10°, serrer, couper…), elle l'exécute ou le refuse avec un code clair, et elle enregistre tout. **La logique du cycle est chez toi.**

## 2. Ce qui marche aujourd'hui (14/12/2026)
| Quoi | État |
|---|---|
| Programme de la RPi | **ton fichier** `machine/vitis_machine/protocole/rpi_serveur_julien.py`, lu directement dans ton dossier (une seule copie, la tienne : D 15/12), avec le matériel et les réglages de Julien autour |
| Ton client `rpi_v1.py` | dialogue complet testé contre ce programme en simulation (test automatique `test_dialogue_rpi_v1`) |
| Simulateur de la RPi `client_pc/simulateur_rpi.py` | lance ce même programme sur faux matériel (réglages FICTIFS : seuls les messages et les erreurs comptent) |
| Programme sur la vraie RPi | écrit, **jamais lancé sur la machine** : il faut d'abord les essais 0 à 3 |
| Translations (ordres 2 et 3) sur la machine | **refusées (E11)** tant que l'essai 3 n'a pas mesuré la course : voulu, pour ne pas casser la machine |

## 3. Commencer tout de suite, sans la machine
Sur ton PC, depuis la racine du dépôt :
```
python rpi/client_pc/simulateur_rpi.py          # terminal 1 : la RPi simulée, 127.0.0.1:5005
```
Puis ton programme avec ton client `rpi_v1.py` : `ClientRPi("127.0.0.1")`.

## 3 bis. Une nouvelle version de ton fichier `rpi_serveur_julien.py`
Pousse-la dans `machine/vitis_machine/protocole/rpi_serveur_julien.py` et dis-le à Julien : sur la RPi, `git pull` puis `sh service.sh maj` la prennent (pas de copie). Si un nom qu'il utilise a changé (réglages, fonctions de `Materiel`, de `Service` ou de `Serveur`), le programme refuse de démarrer et dit lequel : rien ne tourne à moitié.
Ce que Julien ajoute autour de ton fichier (sans le toucher), en attendant ta version corrigée : liste dans `rpi/memoire/RELECTURE_SERVEUR_TESNIM.md` (déconnexion pendant un mouvement, message mal formé, mandrin après ARRÊT, socket gardé, horloge monotone, etc.).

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

## 6. Sur la machine, lundi
1. Suivre [essais/PROCEDURE_BANC.md](essais/PROCEDURE_BANC.md) dans l'ordre : essai 0, essai 1 (sens, vitesse), essai 2 (précision en mm), essai 3, essai 4 (le câblage a été relevé le 14/12 : translation = driver 2, rotation = driver 1).
2. Les essais affichent des lignes à mettre dans `rpi/vitis_rpi/config.py` **sur la RPi** : à faire avec l'accord de Julien (c'est son dossier) ; il commitera les vraies valeurs.
3. Lancer le programme sur la RPi : `cd /home/bebl/Desktop/Vitis_vision/rpi && python3 -m vitis_rpi.main`.
4. Sur ton PC : `ClientRPi("192.168.10.2")`.

## 7. Sécurité
- Main sur l'**AU** pendant les translations : il n'y a pas de butée mécanique après les fins de course.
- Après un AU : la branche peut tomber (mandrin desserré), l'origine est à refaire.
- Jamais la main dans la zone de coupe quand l'air est branché.
- La RPi ne voit pas encore l'AU (contact non câblé) : après tout AU, acquitter et refaire l'origine, même si rien n'est signalé.

## 8. Ce qui n'existe pas encore (v1)
Rotation continue avec angle diffusé ; angle absolu de rotation (pas de capteur : le meilleur angle se retrouve par la vision) ; positions de la caméra 1, de la lame et de la caméra 2 dans le repère de la RPi (à mesurer à l'essai 3 et à te donner).
