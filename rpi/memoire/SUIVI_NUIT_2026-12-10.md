# Suivi de la nuit du 10 au 11/12/2026

Une ligne par tâche, mise à jour par la tâche elle-même (début, fin, état, commit, notes courtes). Plan : `PLAN_NUIT_2026-12-10.md`.
États : à faire, en cours, fait, partiel (reste : …), bloqué (raison : …).

| N° | Heure prévue | État | Début | Fin | Commit | Notes |
|---|---|---|---|---|---|---|
| N1 | 20:00 | fait | 20:01 | 20:05 | « Add RPi logic, config and package skeleton » | `LOGIQUE.md`, `vitis_rpi/` (config complet + squelettes), `rpi/.gitignore`, `tests/test_config.py` : 31 tests verts |
| N2 | 21:00 | fait | 21:00 | 21:05 | bf18f02 « Add real and simulated hardware layers » | `materiel.py` (InterfaceMateriel, Materiel réel, verrou I2C, contrôles système), `simulation.py` (MaterielSimule + CablageSimule) ; `test_materiel.py`, `test_simulation.py` : 79 tests verts |
| N3 | 22:00 | fait | 22:01 | 22:12 | « Add log and database layers » | `journal.py` (journal tournant via file + fil d'écriture, en-tête de démarrage), `base.py` (etat.json atomique, `bilan_demarrage`, SQLite : sessions, ordres, événements, mesures, id déjà reçu, base corrompue mise de côté) ; `test_journal.py`, `test_base.py` : 37 tests, 116 au total, verts |
| N4 | 23:00 | fait | 23:01 | 23:05 | 5101808 « Add step pulse generator » | `impulsions.py` (profils fermé / ouvert / avec ralenti, rampes en S découpées dans le temps, plafond vérifié, `GenerateurImpulsions` : un fil par mouvement, budget de pas, arrêt au pas suivant + drapeau commun, compteur sous verrou, méthodes « fil » et « train ») ; `test_impulsions.py` (fausse horloge) : 30 tests, 146 au total, verts. Défaut corrigé : palier d'un trajet court qui sautait à la vitesse de pointe |
| N5 | 00:00 | fait | 00:01 | 00:14 | « Add translation and rotation axes » | `axes.py` (`Axes` : origine en 4 temps (dégagement si déjà sur le galet, recherche rapide si position fiable sinon lente, relâchement + recul, passe lente qui fixe le 0, retour à la marge), translations abs / rel avec limites logicielles et approche dans un sens, rotation cumulée, zéro ; vérifications avant ACK (`Refus` E03 / E04 / E10 / E11 / E12) ; surveillance E20 / E22 / E12 / E25 / E30 / E31, ARRET = E23 sans défaut ; état enregistré avant et après chaque mouvement ; durées estimées) ; `test_axes.py` : 44 tests, 190 au total, verts (~90 s). Défaut corrigé : origine impossible depuis le galet de fin (après E20) |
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
- N2 : interface du matériel par numéro de driver (1, 2), bit de relais et octets d'entrée ; noms d'axes, de capteurs et d'EV traités plus haut (axes.py, actionneurs.py).
- N2 : bus I2C partagé entre fils sous un verrou (fil des entrées à 1 kHz + exécuteur) ; le fil d'impulsions n'écrit que PUL (GPIO), jamais d'I2C.
- N2 : deux méthodes d'émission exposées (`ecrire_pul` comme la V3, `emettre_train` = lgpio.tx_pulse) pour choisir après l'essai 1.
- N2 : `autre_programme_actif()` refuse toujours le service de la V3, et `vitis-rpi.service` sauf si on est ce service.
- N2 : simulation avec un « câblage réel » séparé de config.py (drivers, sens, NO / NF, relais, KM1) pour tester la détection des erreurs ; géométrie du chariot simulé FICTIVE (course 300 mm, intermédiaire 150 mm, hystérésis 0,5 mm, casse à 3 mm au-delà d'un fin de course), servant aux tests seulement.
- N3 : journal écrit par une file (`QueueHandler`) et un fil dédié : les fils d'impulsions et d'entrées n'attendent jamais la carte SD (V3 l. 516-518).
- N3 : événements et mesures écrits en base par un fil « base » (non bloquant, échec journalisé et compté) ; ordres et sessions écrits tout de suite par l'exécuteur (hors mouvement).
- N3 : ordre enregistré dès sa réception, avant les vérifications ; (session, id) unique : `IdDejaRecu` porte la réponse enregistrée (P § 6.3). Un ordre refusé garde aussi sa réponse `ERR`. Ordres restés « reçu » / « en cours » au démarrage : marqués « interrompu ».
- N3 : `bilan_demarrage` : état fiable seulement si arrêt propre, origine faite et position connue ; sinon intervalle [position, destination] ou inconnu. `origine_faite` toujours faux, angle remis à 0.
- N3 : base SQLite illisible ou de version différente au démarrage : renommée `*.illisible_<date>.db`, base neuve (la machine démarre quand même). Pas de purge automatique de la base (durée de conservation non décidée).
- N4 : config.py : `METHODE_IMPULSIONS = "fil"` (comme la V3), `DUREE_SEGMENT_TRAIN_S = 0.05`, `ATTENTE_MAX_SANS_CONTROLE_S = 0.01` (le fil ne dort jamais plus sans regarder le drapeau d'arrêt : arrêt < 10 ms même à 1 °/s). Méthode « train » : un arrêt au milieu d'un train donne des pas ESTIMÉS (`pas_exacts = False`) ; axes.py devra alors marquer la position douteuse.
- N4 : `lancer()` refuse un moteur libre (ENA), un drapeau d'arrêt commun encore posé, un profil au-dessus du plafond, un profil ouvert sans budget. DIR est écrit par l'appelant (I2C), jamais dans le fil.
- N4 : le drapeau d'arrêt commun (`threading.Event`) est partagé par les deux générateurs ; l'exécuteur le remet à zéro avant chaque ordre. Si le fil ne s'arrête pas dans `ARRET_THREAD_MAX_S`, `arreter()` force PUL à 0 et renvoie False (à traiter en E31 par l'exécuteur).
- N4 : profil fermé : le dernier pas n'a pas d'intervalle (n pas = n − 1 intervalles) ; l'échéance de chaque pas est comptée depuis le pas réellement émis (V3), donc un pas dure intervalle + largeur d'impulsion (50 µs). `preparer_processus()` règle `sys.setswitchinterval` (à appeler par main et les essais).
- N5 : surveillance des galets dans le fil qui lance le mouvement (exécuteur), lecture injectable `lire_capteurs` (par défaut : lecture directe des MCP, une transaction par MCP) ; N6 peut brancher son fil des entrées. Le budget de pas reste la borne dure.
- N5 : les deux moteurs excités au premier mouvement (1 ou 4), la rotation tient la branche pendant une translation.
- N5 : origine : galet de fin actionné au départ toléré tant qu'il se relâche dans `DEGAGEMENT_MAX_MM` (sinon E22) ; dégagement et recul à la vitesse lente ; recul en profil fermé à vitesse constante ; `vitesse_mm_s` de l'ordre 1 = vitesse de la passe rapide (jamais sous la lente).
- N5 : approche dans un sens : état enregistré avant CHAQUE étape (point de dépassement compris), destination = point de l'étape.
- N5 : rotation : état enregistré avant (en_mouvement vrai, destination = position de translation) et après. Un arrêt pendant la prise d'origine laisse l'origine perdue (normal : elle n'était pas faite).
- N5 : échec d'écriture de etat.json avant un mouvement → E31, mouvement refusé ; après → journalisé seulement.
- N5 : l'exécuteur (N7) transforme `MouvementArrete` (E23, sans défaut) en E24 si l'arrêt vient du chien de garde ; `Refus` = ERR sans défaut ; autres `ErreurAxe` = défaut.
