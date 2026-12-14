# Avancement de `rpi/`

État au 14/12/2026, 11:50 (session de Julien).

| Sujet | État | Détail |
|---|---|---|
| Protocole v1 | fait | `rpi/PROTOCOLE.md`, validé le 10/12 ; précision du 14/12 : ordres 0 et 8 sans ACK |
| Logique interne | fait | `rpi/LOGIQUE.md` (nuit N1) |
| Code de la RPi (couches) | fait | `vitis_rpi/` : config, matériel réel et simulé, journal, base SQLite, état, impulsions, axes, actionneurs, exécuteur, serveur (nuit N1 à N8) |
| Programme principal, service | fait | `main.py`, `vitis-rpi.service` (14/12, N9) |
| Client du PC, simulateur, exemple | fait | `client_pc/` (N8) ; exemple de cycle passé contre le simulateur le 14/12 |
| Outil de maintenance | fait | `outils/maintenance.py` (14/12) |
| Essais 0 à 3 | écrits, **pas passés sur la machine** | 0 système, 1 impulsions (menu), 2 qui est qui, 3 sens / origine / course ; 2 et 3 déroulés en simulation |
| Tests unitaires | fait | 268 verts sur PC (~2 min), faux matériel |
| Relecture critique | fait | N10 (14/12) : 10 constats, 8 corrigés dans le code, 2 dans la procédure (`RAPPORT_2026-12-14.md`) |
| Documentation | fait | `README.md` (installation), `GUIDE_TESNIM.md`, `essais/PROCEDURE_BANC.md` |
| **Programme sur la vraie RPi** | **à faire** | jamais lancé ; installation, essais 0 → 2 → 1 → 3, réglages dans `config.py` |
| Réglages « À VÉRIFIER » de config.py | à faire | 17 lignes (`python3 -m vitis_rpi.main --verifier`) ; course inconnue → translations refusées (E11) |
| Contact de l'AU (KM1) | à câbler | prévu 0x26 GPB3 ; sans lui la RPi ne voit pas l'AU |
| Mesures sur machine | à faire | jeu de la vis, distance d'arrêt, positions caméra 1 / lame / caméra 2 dans le repère de la translation |
| Intégration côté PC (Tesnim) | à faire (Tesnim) | client prêt ; programme du cycle chez Tesnim |
