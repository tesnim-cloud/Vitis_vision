# Suivi de la nuit du 10 au 11/12/2026

Une ligne par tâche, mise à jour par la tâche elle-même (début, fin, état, commit, notes courtes). Plan : `PLAN_NUIT_2026-12-10.md`.
États : à faire, en cours, fait, partiel (reste : …), bloqué (raison : …).

| N° | Heure prévue | État | Début | Fin | Commit | Notes |
|---|---|---|---|---|---|---|
| N1 | 20:00 | fait | 20:01 | 20:05 | « Add RPi logic, config and package skeleton » | `LOGIQUE.md`, `vitis_rpi/` (config complet + squelettes), `rpi/.gitignore`, `tests/test_config.py` : 31 tests verts |
| N2 | 21:00 | à faire | | | | |
| N3 | 22:00 | à faire | | | | |
| N4 | 23:00 | à faire | | | | |
| N5 | 00:00 | à faire | | | | |
| N6 | 01:00 | à faire | | | | |
| N7 | 02:00 | à faire | | | | |
| N8 | 03:00 | à faire | | | | |
| N9 | 04:00 | à faire | | | | |
| N10 | 05:00 | à faire | | | | |
| N11 | 06:00 | à faire | | | | |
| N12 | 07:00 | à faire | | | | |

## Choix [H] de la nuit
(une ligne par choix, avec la tâche)
- N1 : `COURSE_NOMINALE_MM = None` tant que l'essai 3 ne l'a pas mesurée : ordres 2 et 3 refusés (`E11`). Plus sûr qu'une course inventée (pas de butée mécanique). Pas de changement du protocole.
- N1 : galets en contact NO par défaut (câblage de la V3), polarité réglable par capteur ; NF reste proposé (QUESTIONS q. 1).
- N1 : plafond des vitesses = 1 324 pas/s (plus haute fréquence essayée en V3) en attendant l'essai 1 : 1,24 mm/s, 74,5 °/s.
- N1 : vitesses de translation, origine (rapide 1 mm/s, lente 0,1 mm/s, recul 2 mm, tolérance 3 mm), marge logicielle 1 mm, dépassement d'approche 0,5 mm, budget de recherche 400 mm : valeurs de départ, toutes « à vérifier ».
- N1 : moteurs libres au démarrage, excités au premier mouvement jusqu'à l'arrêt du programme ; excités en défaut (comme la V3).
- N1 : `ARRET` et chien de garde (E24) arrêtent sans rampe et gardent la position comptée (origine non perdue) ; fin de course, origine non trouvée, capteurs incohérents : origine perdue.
- N1 : sur coupure de puissance (contact KM1 présent) : relais mis à 0 en plus ; `angle_deg` remis à 0 au démarrage.

## Questions pour Julien
(au plus 4 à la fin de la nuit, reportées dans `QUESTIONS.md`)
