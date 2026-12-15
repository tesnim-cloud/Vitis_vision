# Avancement de `rpi/`

État au 15/12/2026, 06:30 (tâche de nuit N6). Rapport de la nuit : `RAPPORT_2026-12-15.md`. **Rien de la nuit n'est poussé.**

| Sujet | État | Détail |
|---|---|---|
| Protocole v1 | fait | `rpi/PROTOCOLE.md`, validé le 10/12 ; précision du 14/12 : ordres 0 et 8 sans ACK (le fichier de Tesnim en envoie un : laissé, son client accepte les deux) |
| Logique interne | fait | `rpi/LOGIQUE.md` |
| Couches de base | fait | `vitis_rpi/` : config, matériel réel et simulé, journal, état, impulsions, axes |
| **Programme bâti sur le fichier de Tesnim** | fait en simulation (14/12) | D 14/12 : `tesnim/rpi_serveur_julien.py` tel quel ; `materiel_tesnim.py`, `reglages_tesnim.py`, `main.py` 1.0.0 ; ancien exécuteur, serveur, actionneurs dans `old/`. **Pas encore tourné sur la vraie RPi.** |
| Relecture du fichier de Tesnim | fait (nuit N2) | `RELECTURE_SERVEUR_TESNIM.md` : 24 écarts (3 critiques, 8 importants, 13 mineurs). Message pour Tesnim prêt, **non envoyé** |
| Contournements autour de son fichier | fait (nuit N3) | 12 écarts contournés par `ServeurVitis` et `ServiceVitis` (`reglages_tesnim.py`), un test par point ; dialogue avec son client `rpi_v1.py` testé. Restent : n° 8 (origine en une passe, question 1), n° 12 (côté PC, à demander à Tesnim), mineurs |
| Impulsions par tx_pulse | fait en simulation (nuit N4) | `METHODE_IMPULSIONS = "train"` : un palier ≤ 0,05 s [H] à la fois, arrêt à la fin du palier, compte exact. `axes.py` (essais 3 et 4) reste en « fil ». **À vérifier au banc** (essai 1 partie B) |
| Programme principal, service | fait | `main.py`, `vitis-rpi.service` (`ExecStopPost` sur `securite.py`) |
| Client du PC, simulateur | fait | `client_pc/` |
| Outil de maintenance | fait | `outils/maintenance.py` |
| Essais 0 à 4 | 0 fait ; ancien essai « qui est qui » fait ; 1 partie A faite (14/12) | 0 système, 1 sens et vitesse, 2 précision au comparateur, 3 origine et course, 4 distances entre capteurs. **Restent : 1 partie B (moteur), 2, 3, 4** |
| Réglage des drivers | fait (14/12, Julien) | 6400 pas/tr sur les deux, 4,86 A RMS ; driver 1 = rotation (GPIO 17), driver 2 = translation (GPIO 27) |
| Tests unitaires | fait | 254 verts sur PC (~4 min), faux matériel (15/12) |
| Documentation | fait | `README.md`, `GUIDE_TESNIM.md`, `tesnim/README.md`, `essais/PROCEDURE_BANC.md` |
| **Programme sur la vraie RPi** | **en cours** | installation faite (I2C 400 kHz, groupes, Ethernet 192.168.10.2) ; essai 0 vert le 14/12 ; code de la nuit pas encore sur la RPi |
| Réglages « à vérifier » de `config.py` | à faire | 13 lignes (`python3 -m vitis_rpi.main --verifier`) ; course inconnue → translations refusées (E11) |
| Contact de l'AU (KM1) | non câblé | schéma v2 (15/12) : l'AU coupe aussi la RPi, le contact est retiré du schéma ; `KM1_CONTACT_PRESENT = False` ; à retirer du code si la v2 est validée |
| Mesures sur machine | à faire | jeu de la vis, distance d'arrêt, positions caméra 1 / lame / caméra 2 dans le repère de la translation |
| Intégration côté PC (Tesnim) | à faire (Tesnim) | son client `rpi_v1.py` dialogue avec notre programme en simulation ; lui envoyer le message de la relecture |
