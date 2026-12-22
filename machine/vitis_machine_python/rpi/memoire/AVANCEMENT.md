# Avancement de `rpi/`

État au 15/12/2026, soir : **passation à Tesnim** (Julien arrête le projet). Guide de reprise : `rpi/GUIDE_TESNIM.md`.

| Sujet | État | Détail |
|---|---|---|
| Protocole v1 | fait | `rpi/PROTOCOLE.md` (seule référence) ; 15/12 : zone de coupe pour l'ordre 7 (E15) |
| Programme | fait, testé en simulation | serveur de Tesnim lu dans `machine/vitis_machine/protocole/rpi_serveur_julien.py` (une seule copie) ; autour : `materiel_tesnim.py`, `reglages_tesnim.py` (réglages de `config.py` imposés, contournements de `RELECTURE_SERVEUR_TESNIM.md`, origine en 2 passes, règles des EV dans `regles_ev.py`), `main.py` (lancement, arrêt sûr) |
| Lancement sur la RPi | fait (pas encore installé par `service.sh` sur la machine) | `rpi/service.sh` (installer, maj, etat, arreter, demarrer) ; relances sans limite ; `securite.py` après tout arrêt |
| Copie de Tesnim `machine/vitis_machine/rpi/` | à supprimer (Tesnim) | plus ancienne que `rpi/` ; son `essai_relais_ev.py` à déplacer dans `rpi/essais/` |
| Impulsions | fait | tx_pulse partout ; nombre de pas juste au moteur (essai 2, jusqu'à 21 333 pas/s). Reste : bruit entre paliers (essai 1) |
| Réglage des drivers | fait (14/12, revérifié 15/12) | DM860T : 6400 pas/tr, 4,86 A RMS ; driver 1 = rotation, driver 2 = translation ; `memoire/12_DRIVER_DM860T.md` |
| Mesures faites | fait | sens des moteurs ; 8 mm par tour (à affiner au comparateur) ; course 269 mm ; capteur intermédiaire 135,8 mm (Tesnim) |
| À vérifier au banc | à faire | liste : `python3 -m vitis_rpi.main --verifier` (vitesses, rampes, répétabilité de l'origine ≤ 0,05 mm, temps mandrin et lame, sens + de la rotation « horaire » ou « antihoraire » vu de la lame) |
| Positions caméra 1, lame, caméra 2 | à faire (Tesnim) | côté PC : `machine/vitis_machine/pc/methodes/main.py` (`[BANC]`) |
| Contact de l'AU (KM1) | non câblé | l'AU coupe aussi la RPi (schéma v2) ; `KM1_CONTACT_PRESENT = False` |
| Tests | fait | 275 verts sur PC, faux matériel : `python -m unittest discover -s rpi/tests` depuis la racine |
