# Suivi de la nuit du 10 au 11/12/2026

Une ligne par tâche, mise à jour par la tâche elle-même (début, fin, état, commit, notes courtes). Plan : `PLAN_NUIT_2026-12-10.md`.
États : à faire, en cours, fait, partiel (reste : …), bloqué (raison : …).

| N° | Heure prévue | État | Début | Fin | Commit | Notes |
|---|---|---|---|---|---|---|
| N1 | 20:00 | fait | 20:01 | 20:05 | « Add RPi logic, config and package skeleton » | `LOGIQUE.md`, `vitis_rpi/` (config complet + squelettes), `rpi/.gitignore`, `tests/test_config.py` : 31 tests verts |
| N2 | 21:00 | fait | 21:00 | 21:05 | bf18f02 « Add real and simulated hardware layers » | `materiel.py` (InterfaceMateriel, Materiel réel, verrou I2C, contrôles système), `simulation.py` (MaterielSimule + CablageSimule) ; `test_materiel.py`, `test_simulation.py` : 79 tests verts |
| N3 | 22:00 | fait | 22:01 | 22:12 | « Add log and database layers » | `journal.py` (journal tournant via file + fil d'écriture, en-tête de démarrage), `base.py` (etat.json atomique, `bilan_demarrage`, SQLite : sessions, ordres, événements, mesures, id déjà reçu, base corrompue mise de côté) ; `test_journal.py`, `test_base.py` : 37 tests, 116 au total, verts |
| N4 | 23:00 | fait | 23:01 | 23:05 | 5101808 « Add step pulse generator » | `impulsions.py` (profils fermé / ouvert / avec ralenti, rampes en S découpées dans le temps, plafond vérifié, `GenerateurImpulsions` : un fil par mouvement, budget de pas, arrêt au pas suivant + drapeau commun, compteur sous verrou, méthodes « fil » et « train ») ; `test_impulsions.py` (fausse horloge) : 30 tests, 146 au total, verts. Défaut corrigé : palier d'un trajet court qui sautait à la vitesse de pointe |
| N5 | 00:00 | fait | 00:01 | 00:14 | 4b9e538 « Add translation and rotation axes » (poussé) | `axes.py` (`Axes` : origine en 4 temps (dégagement si déjà sur le galet, recherche rapide si position fiable sinon lente, relâchement + recul, passe lente qui fixe le 0, retour à la marge), translations abs / rel avec limites logicielles et approche dans un sens, rotation cumulée, zéro ; vérifications avant ACK (`Refus` E03 / E04 / E10 / E11 / E12) ; surveillance E20 / E22 / E12 / E25 / E30 / E31, ARRET = E23 sans défaut ; état enregistré avant et après chaque mouvement ; durées estimées) ; `test_axes.py` : 44 tests, 190 au total, verts (~90 s). Défaut corrigé : origine impossible depuis le galet de fin (après E20) |
| N6 | 01:00 | fait | 09:48 | 09:53 | 1cc2be5 « Add inputs, power and solenoid valve layer » | PC réveillé en retard (09:47). `actionneurs.py` : `FiltreAntiRebond` (stabilité, 1re lecture sans événement), `Entrees` (fil à 1 kHz, polarité par capteur, EVT CAPTEUR / PUISSANCE, KM1 : coupure → drapeau d'arrêt + relais à 0 + E12, E22 deux fins de course au repos, E30 bus en panne et MCP déconfiguré deux fois de suite (V3 l. 98-102), `causes_presentes()` pour ACQUITTER), `Actionneurs` (ordres 5, 6, 7 : vérifications avant ACK E03 / E04 / E12 / E13, mandrin `inconnu` pendant la manœuvre, lame remontée tout de suite sur ARRET / coupure / erreur, `tout_au_repos()`) ; `test_actionneurs.py` : 32 tests, 222 au total, verts (~92 s) |
| N7 | 02:00 | fait | 09:53 | 09:59 | 601ba70 « Add order executor » | rattrapage par la session N6. `executeur.py` : `Executeur` construit et relie `Entrees`, `Axes`, `Actionneurs` ; `soumettre()` (fil réseau : format E01 / E02 / E03, enregistrement en base avant tout, id déjà reçu renvoyé sans refaire, ETAT et ARRET immédiats, E04, E14) ; fil exécuteur (vérifications avant ACK, ACK avec paramètres utilisés et `duree_max_s`, exécution, stabilisation, DONE / ERR, base) ; défauts (`signaler_defaut`, EVT DEFAUT, origine perdue, relais à 0 sur E30 / E31), ACQUITTER avec causes vérifiées, chien de garde (`liaison_perdue`, E24, levé par `nouvelle_session`), EVT CAPTEUR / PUISSANCE / PROGRESSION ; registre en mémoire si pas de base ; `test_executeur.py` : 16 tests, 238 au total, verts (~106 s) |
| N8 | 03:00 | fait | 09:59 | 10:08 | 3d2298d « Add TCP server and PC client » | rattrapage par la session N6. `serveur.py` (TCP, JSON par ligne, un seul client (2e connexion : ERR E04 puis fermeture), HELLO (E05 avant, E06 version, écart d'heure), PING / PONG, chien de garde → `liaison_perdue` (E24) et fermeture, file de sortie unique) ; `client_pc/vitis_client.py` (bibliothèque standard seule : fil de lecture, réponses par id, file `evenements`, PING automatique, fonctions bloquantes par ordre, `ErreurRPi`, `LiaisonPerdue`, `reconnecter()` avec la même session) ; `client_pc/simulateur_rpi.py` (vrai programme sur faux matériel, 127.0.0.1:5005, réglages FICTIFS) ; `client_pc/exemple_cycle.py` (cycle du § 11 du protocole, passé en entier contre le simulateur) ; `test_serveur.py` (vrai socket local) : 10 tests, 248 au total, verts (~110 s). Défaut corrigé : un id donné à la main ne faisait pas avancer le compteur du client |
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
- N6 : l'arrêt sur galet pendant un mouvement reste dans `axes.py` (lectures brutes, comme la V3) ; le fil des entrées sert à l'état au repos, aux EVT, à la puissance et à la santé du bus. `Entrees.lire_capteurs_frais()` existe mais n'est pas branché dans `Axes`.
- N6 : exceptions des EV = celles de `axes.py` (`ErreurAxe`, `Refus`, `MouvementArrete`) : une seule famille pour l'exécuteur.
- N6 : coupure de puissance vue après l'anti-rebond de KM1 (`ANTI_REBOND_KM1_S`, 50 ms [H]) : sans 48 V les moteurs ne tournent plus, le retard ne fait pas bouger le chariot. Fil du contact coupé = vu comme une coupure (contact NO, sûr).
- N6 : E30 (bus en panne, MCP déconfiguré deux fois) pose aussi le drapeau d'arrêt commun. Deux fins de course actionnés au repos : E22 signalé une fois.
- N6 : ARRET pendant une manœuvre du mandrin : relais inchangé (P § 5), `mandrin: inconnu` (les mors n'ont peut-être pas fini) ; une coupe demandée ensuite est refusée (E13) tant que l'ordre 5 n'est pas refait.
- N6 : ARRET, coupure ou erreur pendant la coupe : relais de coupe à 0 tout de suite, `lame: haute` (pas de capteur de lame : état commandé). Durées des ordres 5, 6, 7 : `duree_s` et `duree_coupe_s` dans ]0, `DUREE_EV_MAX_S`], attentes dans [0, `DUREE_EV_MAX_S`].

- N7 : pas d'ACK pour 0 (ETAT) et 8 (ARRET) : DONE tout de suite. ACK pour tous les autres ordres acceptés (9 et 10 compris). Le client du PC (N8) doit accepter un DONE sans ACK.
- N7 : le drapeau d'arrêt commun est remis à zéro quand un ordre est accepté dans la file (fil réseau), pas quand il commence : un ARRET reçu juste après n'est jamais perdu.
- N7 : ordre arrêté → E23 (ARRET), E24 (chien de garde) ou le code du défaut qui a posé le drapeau (E12, E30…). La réponse DONE de l'ARRET part avant l'ERR de l'ordre arrêté.
- N7 : base indisponible à la réception : ordre refusé E31 (la protection « id déjà reçu » en dépend) ; ETAT reste servi. Message illisible (pas d'id sûr) : ERR avec `id` null, un événement REFUS en base, pas de ligne d'ordre.
- N7 : `stabilisation_s` borné à [0, `DUREE_EV_MAX_S`] (même borne que les EV) ; ARRET pendant la stabilisation → E23, position gardée. `defauts` de l'état = liste de {code, texte}.
- N7 : ordre déjà reçu au statut « interrompu » (programme arrêté pendant l'ordre) : ERR E31 « non refait ». ACQUITTER : E24 reste tant que `nouvelle_session` (HELLO) n'a pas été appelée.

- N8 : 2e connexion pendant que la 1re vit : ERR E04 (id null) puis fermeture. Messages de la RPi perdus tant qu'aucun client n'a fait HELLO (les réponses finales restent en base et repartent si l'id est renvoyé).
- N8 : chien de garde armé au HELLO, désarmé après un E24 jusqu'au HELLO suivant ; une déconnexion du PC donne aussi E24 après `CHIEN_DE_GARDE_S` (aucun message). Le chien de garde doit rester > période des PING du client (1 s).
- N8 : heure : si `heure_source` n'est pas « internet », un HELLO avec une heure lisible passe `heure_source` à « pc » ; l'écart est enregistré (table sessions), l'horloge système n'est pas changée par le programme. Qui règle « internet » : main.py (N9).
- N8 : `Serveur` remplace la fonction d'envoi de l'exécuteur (toutes les réponses et EVT passent par une seule file de sortie par client).
- N8 : client : `params` à None non envoyés (la RPi prend ses valeurs par défaut) ; délai d'un ordre = `duree_max_s` de l'ACK + 5 s ; 5 s pour une réponse immédiate ou l'ACK. Simulateur : course 300 mm, 100 pas/mm, vitesses rapides, tout FICTIF.

## Notes
- 11/12 09:52, N7 : PC réveillé en retard, N6 et N7 lancées ensemble vers 09:47. La session N6 écrit `actionneurs.py` ; N7 s'arrête pour ne pas travailler à deux sur le même dépôt (rien commité, verrou laissé à N6). N7 reste « à faire » : à reprendre par N6 en rattrapage, ou par N8 à N12.
- 11/12 09:51, N8 : verrou présent (N6 au travail, verrou modifié il y a moins d'une minute), rien fait. N8 reste « à faire » : à reprendre en rattrapage par la tâche suivante.
- 11/12 09:52, N10 : verrou présent (« N6 tests », modifié à 09:51), rien fait. N10 reste « à faire ».
- 11/12 09:52, N9 : verrou présent (N6 au travail, verrou modifié il y a environ une minute), rien fait. N9 reste « à faire » : à reprendre en rattrapage par la tâche suivante.
- 11/12 09:53, N11 : verrou présent (« N6 tests », modifié à 09:51), rien fait. N11 reste « à faire » : à reprendre en rattrapage par la tâche suivante.
- 11/12 09:53, N12 : verrou présent (« N6 (rattrapage N7) », modifié à 09:53), rien fait. N12 reste « à faire » (filet, tests, mémoire, rapport) : à relancer quand la session en cours a fini.
- 11/12 10:10, N6 : N6 faite, puis N7 et N8 en rattrapage (248 tests verts, trois commits poussés). Arrêt avant N9 : `memoire/02_MATERIEL.md` et `memoire/JOURNAL_ECHANGES.md` sont modifiés dans le dépôt par une autre session (Julien au banc ?) ; pas de travail à deux en même temps. N9 à N12 restent « à faire » (N9 = `main.py`, service, essais : le plus urgent pour le banc). Les heures de fin de N6 et N7 ont été corrigées d'après les commits.
- 11/12 12:50 (session de Julien) : bilan vérifié, 248 tests verts. N9 à N12 restent à faire. Les tâches planifiées sont supprimées (demande de Julien).
