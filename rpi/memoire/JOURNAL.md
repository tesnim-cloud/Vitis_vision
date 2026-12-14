# Journal des échanges : RPi

Un paragraphe par échange, le plus récent en haut. Résumé ; détail dans `memoire/JOURNAL_ECHANGES.md` et `memoire/11_CONTEXTE_CODE.md` § 6.

## 14/12/2026 (17:05) : quels essais maintenant ?
Essais 0 et 2 faits. Suite donnée : essai 1 partie A (sans moteur), puis partie B en translation ; puis essai 3 (choix 5, translation) ; puis essai 4. Reporter dans config.py après chaque essai.

## 14/12/2026 (17:00) : courant efficace, carte des E/S complète
[C] Julien : courant des DM860H 4,86 A **efficace** (RMS), pas crête. [C] Carte des E/S complète de la machine vision 1 : 2 drivers (1 = rotation GPIO 17, 2 = translation GPIO 27), 2 EV (coupe 0x24 GPA2, mandrin 0x24 GPA3), 3 galets NF (origine 0x26 GPB3, fin GPB2, intermédiaire GPB4). Tout le reste du PCB est inutilisé : drivers 3 à 8, relais GPA4 à GPA7, autres entrées. Contact de l'AU non câblé. Noté dans config.py (en-tête des drivers) et la procédure. Le code ne pilote déjà que ces E/S ; l'arrêt sûr remet toujours les 8 ENA à 1 et tous les relais à 0 (sans risque). Poussé avec les essais 1 et 3 sur la translation.

## 14/12/2026 (16:50) : essais 1 et 3 sur la translation
Demande de Julien : essai 1 sur la translation (moteur qui tourne bien), essai 3 sur ce moteur. Fait : essai 1 partie B, `--axe translation` (défaut, driver 2 proposé d'après config.py) : place libre jusqu'au galet le plus proche demandée, chaque palier = aller puis retour du même nombre de pas, au plus place − 2 mm (garde, choix de l'essai), palier raccourci ou refus si les rampes ne tiennent pas ; galets d'origine et de fin (config.py) lus toutes les 2 ms dans un thread, galet actionné = impulsions coupées sans retour ; refus si un galet est déjà actionné ; tx_pulse vraiment arrêté (file vidée). Rotation toujours possible (`--axe rotation`, driver 1). Essai 3 : « Tout » = translation seulement (2, 3, 4), rotation au choix 1 seul ; la rotation reste excitée (tenue). 6 tests ajoutés, 284 verts. À noter : tant que `FREQUENCE_PAS_MAX_SPS` = 1324 (0,31 mm/s), l'essai 3 est lent (course de 300 mm ≈ 16 min) : faire l'essai 1 d'abord.

## 14/12/2026 (16:45) : architecture du main et serveur de Tesnim (état des lieux)
Question de Julien : comment structurer `main.py` et intégrer `machine/vision_machine_ihm/rpi_serveur_julien.py` (Tesnim, 14/12) : un seul .py, deux programmes, deux processus ? Constat : ce fichier est une 2e mise en œuvre complète du côté RPi (transport, service d'ordres, matériel vide « A FAIRE (Julien) »), en double de `vitis_rpi/` (serveur, exécuteur, matériel, main, service). Écarts relevés : pas de remise en état sûr à l'arrêt (ni SIGTERM, ni `finally`) ; valeurs non mesurées (1066,67 pas/mm = 1600 pas/tr, contre 6400 décidés le 14/12 ; course 380 mm ; jeu 0,5 mm) ; ACK envoyé pour les ordres 0 et 8. Essai (simulation, 16:40) : le client PC de Tesnim (`rpi_v1.py`) dialogue avec `vitis_rpi.main --simulation` : HELLO, 0, 9, 4, 5, 7, 6, 10, 8 corrects ; 2 refusé E10 sans origine (normal) ; origine et translations non menées au bout (course non réglée ; origine lente en simulation). Avis donné : un seul programme RPi, un processus, des fils (déjà `vitis_rpi.main`) ; intégration par le protocole, pas par le code ; le fichier de Tesnim sert de relecture de la spécification. Aucune décision ; questions posées à Julien.

## 14/12/2026 (16:30) : essai 2 complet, drivers reportés
Essai 2 complet (16:26) : relais confirmés (coupe GPA2, mandrin GPA3, relais activé = serré / lame basse) ; galets confirmés (origine GPB3, fin GPB2, intermédiaire GPB4, NF) ; [C] drivers : driver 1 (GPIO 17) = rotation, driver 2 (GPIO 27) = translation. Reporté : `DRIVER_DE_L_AXE = {translation: 2, rotation: 1}` (D 10/12 supposait l'inverse), retiré des « à vérifier ». Le moteur de rotation « claque » (décroche) : problème mécanique selon Julien, il le règle. Question : la translation a fait horaire puis antihoraire, normal ? Oui : l'essai fait 1/8 de tour puis revient. 278 tests verts. Suite : essai 1 (fréquence), une fois la mécanique de la rotation réglée.

## 14/12/2026 (15:35) : trois galets reportés dans config.py
Test au fil (choix 5, 15:31), dans l'ordre origine, intermédiaire, fin : [C] origine 0x26 GPB3, intermédiaire 0x26 GPB4, fin 0x26 GPB2 ; les trois 0 au repos, 1 actionnés = NF. Reporté dans config.py (`CAPTEURS_TRANSLATION`, retiré des « à vérifier »). `KM1_ENTREE` déplacé de GPB3 (pris) à GPB1 [H] (non câblé). Tests du simulateur, du matériel, de config et de l'origine rendus indépendants du contact (NO / NF) : 278 tests verts. Suite : essai 1 (fréquence), puis 3, puis 4 (distances).

## 14/12/2026 (15:20) : galet de fin, test d'une entrée du MCP
Copie d'écran après recâblage : identique à la précédente (mêmes heures 15:12:09 et 15:12:12) ; à refaire. Question de Julien : comment savoir si le MCP ou un port est cassé ? Réponse : 0x26 port B répond et deux de ses entrées (GPB3, GPB4) changent : la puce et le port vivent. Test d'une entrée : choix 5 de l'essai 2 en marche, un fil entre la borne de l'entrée et le 0 V du PCB : 1 → 0 attendu (pull-up). Change : entrée bonne, défaut côté galet ou câble. Ne change pas : piste, borne ou broche du MCP. Mesures au multimètre (tension d'entrée ouverte : environ la tension d'alimentation du MCP, à vérifier). Aucun code ajouté.

## 14/12/2026 (15:12) : galets d'origine et intermédiaire trouvés
Essai 0 (nouvelle version, 15:10) : 0 échec ; groupes gpio / i2c lus OK, aucun autre programme Python, port 5005 libre ; seul « ?? » : PC vision muet. Essai 2, entrées en direct (15:12) : [C] galet d'origine sur 0x26 GPB3, capteur intermédiaire sur 0x26 GPB4 ; les deux à 0 au repos et 1 actionnés = contacts **NF** (fil coupé = vu actionné). Galet de fin pas encore vu : Julien règle le problème. Écarts : config par défaut origine GPB1, fin GPB4, intermédiaire GPB2 (D 10/12) ; GPB3 était prévu pour le contact de KM1 [H] : à déplacer si ce contact est câblé un jour. config.py pas encore modifié : il faut les trois galets (le choix 1 de l'essai 2 donne la ligne complète).

## 14/12/2026 (14:50) : essai 2, relais trouvés, galets non vus
Essai 2, partie relais, sur la machine : GPA2 = coupe, GPA3 = mandrin, GPA4 et GPA5 = rien, GPA6 et GPA7 non essayés ; relais activé = mandrin serré, lame basse (comme la V3). Reporté : `EV_BIT = {mandrin: 3, coupe: 2}` dans config.py (D 10/12 supposait mandrin 2, coupe 5). Partie entrées : galets intermédiaire et fin non détectés (origine vue, bit à relire dans le rapport). Demande de Julien : détection plus poussée sur toutes les entrées du PCB. Fait : parties 1 et 5 sur les 24 entrées des MCP (avant : 15 entrées de la V3) ; entrée hors liste V3 signalée, `ENTREES_CABLEES` élargie proposée ; partie 6 : tableau des entrées au repos (niveau, stabilité, contacts fermés) et lecture à la demande des GPIO libres de la RPi (pull-up, avertissement). 278 tests verts.

## 14/12/2026 (14:39) : essai 0 tout vert sur la RPi (Julien)
[C] Essai 0 après redémarrage : 0 échec. `/dev/i2c-1` présent, bus à 400 kHz, MCP23017 0x24, 0x25, 0x26 répondent, port 5005 libre, 192.168.10.2, pas de passerelle sur eth0, Internet et heure OK. Seul « ?? » utile : PC vision 192.168.10.1 muet (mini PC pas encore réglé). Corrigé dans l'essai 0 : groupes gpio / i2c lus (OK ou manquants), `lancer.py` exclu des « autres programmes », réglages « à vérifier » plus en double (17 → 15 lignes). Suite : essai 2.

## 14/12/2026 (14:42) : groupes de bebl (Julien)
[C] `bebl` est dans `gpio` et `i2c` (aussi `dialout`, `spi`, `sudo`). Rien à changer. Suite : `tail` de config.txt, redémarrage, essai 0.

## 14/12/2026 (14:40) : bus I2C à 400 kHz ajouté (Julien)
La ligne `dtparam=i2c_arm_baudrate=400000` manquait ; ajoutée en fin de `/boot/firmware/config.txt` (`tee -a`). Réponse : OK ; vérifier qu'elle tombe sous une section `[all]` (`tail`), les groupes, puis redémarrer et relancer l'essai 0.

## 14/12/2026 (14:35) : RPi redémarrée, étapes suivantes (Julien)
Réponse : vérifier le dépôt à jour (`git pull`), la ligne `dtparam=i2c_arm_baudrate=400000` et les groupes `gpio` / `i2c` (sinon corriger et redémarrer encore), puis essai 0 par `rpi/lancer.py`. Si l'essai 0 est tout vert : essai 2.

## 14/12/2026 (14:30) : alimentation de la RPi
Mesure avant redémarrage : `throttled=0x0` (aucune sous-tension depuis le démarrage), EXT5V_V = 4,957 V. L'alimentation tient. L'éclair jaune vient plus probablement de l'avertissement de la RPi 5 sur une alimentation qui n'annonce pas 5 A (courant USB limité à 600 mA) [H] : sans effet pour les essais (aucun périphérique USB lourd sur la RPi). À revérifier sous charge (moteurs, relais).

## 14/12/2026 (14:23) : rapport de l'essai 0, éclair jaune
Rapport identique au premier passage. Icône d'éclair jaune dans la barre de la RPi : sous-tension probable, à vérifier (`vcgencmd get_throttled`, `vcgencmd pmic_read_adc EXT5V_V`) avant les essais moteurs (memoire/05 D3).

## 14/12/2026 (14:20) : essai 0, premier passage sur la RPi
1 échec : I2C désactivé (activé ensuite par Julien). Le reste OK ou attendu (PC vision muet). RPi 5 8 Go, Debian 13 trixie, Python 3.13.5, noyau 6.18.65. À faire : bus à 400 kHz dans `/boot/firmware/config.txt`, redémarrer, relancer l'essai 0 (nouvelle version avec contrôle du port 5005).

## 14/12/2026 (après-midi) : chemin réel du dépôt sur la RPi
`/home/bebl/Desktop/Vitis_vision` (clone complet). Service, README, procédure, guides mis à jour. Essai 0 : vérifie que le port 5005 est libre et qu'aucun essai de Tesnim (`slave.py`, `pi_server.py`) ne tourne.

## 14/12/2026 (après-midi) : lancement par Geany, AU qui coupe tout
Menu `rpi/lancer.py` (F5 dans Geany) : essais 0, 2, 1, 3, 4, vérification de config.py, programme réel, simulation, maintenance ; retour au menu après chaque programme. `commun_essais.attendre_fin_fenetre` ne demande plus Entrée sous le menu (`VITIS_LANCEUR`). AU : coupe tout au 14/12, RPi comprise (05 C20). Ethernet vers le mini PC, Internet par Wi-Fi.

## 14/12/2026 (après-midi) : drivers réglés, essais à jour, essai 4
Julien : DM860H à 4,86 A et 6400 pas/tr (les deux), moteurs 24IP65-30 5,0 A 3 N·m ; air coupé, chariot au milieu. `config.py` : `PAS_PAR_TOUR` 6400 / 6400 ; vitesses de translation sous 0,31 mm/s (plafond provisoire de 1 324 pas/s). Essai 1 : driver de rotation lu dans config.py. Essai 2 : identification refaisable (« ? »), doublons signalés, test de maintien ENA si rien ne tourne, entrées en direct avec nom du bit. Essai 4 (nouveau) : distances entre capteurs par allers-retours, écart aller / retour, distance d'arrêt, lignes de config proposées. Déroulés en simulation ; 275 tests verts. Rien encore passé sur la machine.

## 14/12/2026 (12:39) : réponses de Julien, client de Tesnim vérifié
Julien vérifie les connexions électriques et l'armoire. Réponses : 1. les galets de translation sont câblés (NO ou NF : l'essai 2 le relèvera) ; 2. `config.py` sur la RPi : sûrement Julien ; 3. utilisateur `bebl` et dossier `/home/bebl/Vitis_vision` : normalement oui (fichier du service gardé tel quel). Dépôt à jour (`git fetch`) : aucun commit de Tesnim depuis 10:30. Ce matin, elle a écrit `machine/vision_machine_ihm/` (cycle, serveur pour l'IHM C#, son propre `client_rpi.py` et son simulateur). Vérifié : son `client_rpi.py` contre notre serveur et notre exécuteur (matériel simulé, réglages fictifs), 13 ordres OK : HELLO, état, origine, serrage, zéro, translations absolue et relative, rotation, coupe, E11 hors course, arrêt, acquittement, desserrage, PING pendant 2,5 s sans E24. Rien modifié chez elle.

## 11/12/2026 (nuit, tâche N5) : axes.py (sans Julien)
Écrit : `rpi/vitis_rpi/axes.py` (origine en passes rapide / recul / lente, translations avec limites logicielles et approche dans un sens, rotation cumulée, surveillance des galets, état enregistré avant et après chaque mouvement) et `rpi/tests/test_axes.py` (44 tests, 190 au total, verts). Choix importants [H] : la surveillance des galets pendant un mouvement tourne dans le fil qui lance le mouvement (l'exécuteur), avec une lecture des galets injectable (N6 pourra brancher son fil des entrées) ; un chariot arrêté sur le galet de fin (après `E20`) peut refaire son origine (galet de fin toléré tant qu'il se relâche dans `DEGAGEMENT_MAX_MM`). Autres choix : `SUIVI_NUIT_2026-12-10.md`.

## 10/12/2026 (nuit, tâche N1) : logique, config, squelette (sans Julien)
Écrits : `rpi/LOGIQUE.md` (fils, états, position mémorisée, séquences des ordres 0 à 10, défauts, démarrage, brochage), `rpi/vitis_rpi/config.py` (brochage de la V3 cité ligne par ligne, tout « à vérifier », `verifier_config()`, `resume_a_verifier()`), squelettes des modules, `rpi/.gitignore`, `rpi/tests/` (31 tests verts). Choix important [H] : tant que la course n'est pas mesurée (essai 3), `COURSE_NOMINALE_MM = None` et les translations 2 et 3 sont refusées (`E11`) : pas de course inventée sans butée mécanique. Autres choix [H] : `SUIVI_NUIT_2026-12-10.md`.

## 14/12/2026 (matin) : topo global, N9 à N12 faites ici
Julien demande un topo global et le feu vert pour tout finir. Constat à 10:06 : rien depuis le 11/12 midi (aucun commit de Julien ni de Tesnim, pas de résultat de banc), aucune tâche planifiée Vitis. Fait dans la session : N9 (`main.py`, service, maintenance, essais 0 à 3 au format menu, 259 tests verts, poussé), N11 (README d'installation, guide de Tesnim, procédure de banc, poussé), précision du protocole (0 et 8 sans ACK). Exemple de cycle passé contre le simulateur. N10 (relecture critique par un relecteur séparé) en cours. Choix [H] : écoute refusée → code de sortie 4 et relance par systemd ; essai 3 mesure la course avec le vrai code des axes (méthodes internes `_mouvement`) ; distance d'arrêt comparée à la place libre mesurée à la main.

## 11/12/2026 (midi) : bilan de la nuit, tâches supprimées
PC réveillé à 09:47 : N1 à N5 faites à l'heure, N6 à N8 faites en rattrapage le matin (une seule session, verrou respecté). N9 à N12 **non faites** : la session de rattrapage s'est arrêtée à 10:10 en voyant `memoire/02_MATERIEL.md`, `DECISIONS.md`, `JOURNAL_ECHANGES.md` modifiés par une autre session de Julien (choix du mini PC, non commité). Vérifié à 12:50 : 248 tests unitaires verts (110 s) ; `main.py` n'est qu'un squelette ; pas de service, pas d'essais 0 / 2 / 3, pas de relecture, pas de README d'installation, pas de guide de Tesnim, pas de rapport. Les 14 tâches planifiées Vitis (toutes passées) sont supprimées à la demande de Julien.

## 10/12/2026 (soir) : Raspberry Pi Connect en mode bureau
Précision de Julien : Raspberry Pi Connect s'utilise en mode bureau (souris, explorateur, Geany sur un bureau graphique à distance). Les tests et essais restent en ligne de commande. Plan de nuit corrigé. Julien valide l'ordre du plan d'action (banc du 11/12, puis week-end, puis 14/12).

## 10/12/2026 (soir) : installation de la RPi, moteurs, affichage des essais
Julien : RPi installée par Tesnim, normalement comme la V3 ; adresse Ethernet à régler (192.168.10.2, d'après le code de Tesnim) ; Internet par Wi-Fi ; code édité sur la RPi avec VS Code ; accès par Raspberry Pi Connect, jamais d'écran ni de clavier. Service de la V3 normalement absent, à vérifier. 2 moteurs identiques NEMA 24 (pas 34), courant à vérifier ; réglage de base des DM860H à proposer, puis affiner ; essai 1 à préparer proprement. Essais lancés depuis Geany : Ctrl+C ferme la fenêtre, donc affichage CLI propre. Temporisations des EV de la V3 comme base. Plan de nuit mis à jour (N9 : essai 0 de vérification du système, essai 1 repris ; tous les essais avec menu, `q`, rapport, SIGHUP ; N11 : installation sans écran, adresse sans passerelle).

## 10/12/2026 (soir) : vérification des tâches de nuit, nouvelles questions
Julien demande si les tâches de la nuit sont à jour et s'il reste des questions. Les 12 tâches (N1 20:00 à N12 07:00) sont actives ; elles lisent le plan et la consigne au moment de partir, donc les ajustements du soir sont pris en compte. Une autre tâche planifiée (FOLIOFORGE, autre projet) tourne vers 02:00 en parallèle. Questions posées : installation de la RPi (système, utilisateur, IP, Internet, copie du code), service de la V3 encore installé, moteurs et réglage des DM860H, temporisations des EV.

## 10/12/2026 (soir) : CLAUDE.md racine lisible par la session de Tesnim
Julien demande si Tesnim peut comprendre le protocole en faisant lire le dépôt à son Claude. Oui, tout est sur GitHub. Piège corrigé : le `CLAUDE.md` racine, écrit pour les sessions de Julien, disait « dossiers de la vision : ne pas modifier » et aurait bloqué le Claude de Tesnim sur son propre code. Ajout d'une section « Qui travaille ? » : pour Tesnim, lire `rpi/PROTOCOLE.md` (§ 12 d'abord), puis `rpi/GUIDE_TESNIM.md` et `rpi/client_pc/` ; ne pas modifier `rpi/` ni `schema_elec/`.

## 10/12/2026 (soir) : protocole v1 validé et transmis
Julien valide le protocole v1 et demande de l'envoyer à Tesnim, de commiter et de mettre le dépôt à jour. `rpi/PROTOCOLE.md` passe en « v1 validée » ; poussé sur GitHub (`rpi/PROTOCOLE.md`). L'assistant n'a pas de canal vers Tesnim : message prêt à envoyer rédigé pour Julien.

## 10/12/2026 (soir) : intégration côté PC, contact de l'AU, identification des E/S
Julien : le protocole est bon, mais Tesnim doit prendre en compte l'architecture des deux côtés pour intégrer la communication proprement (un ou plusieurs programmes, processus, fils) : fiable, simple à maintenir, performant. Brochage par défaut validé ; il faut des tests pour vérifier qui est connecté. Contact de l'AU non câblé, prévu sur une ancienne entrée de butée. Identification des capteurs pendant les essais, sans doute lundi. Principe : la RPi donne des outils fiables à Tesnim, qui écrit la logique des ordres. Fait : § 12 du protocole (couches, un processus et des fils côté RPi, module client et fil de lecture côté PC, 3 questions pour Tesnim), plan de nuit ajusté (contact AU optionnel, `essai_02` guidé pour Tesnim, API bloquante du client).

## 10/12/2026 (fin d'après-midi) : brochage, cycle, protocole v1, nuit planifiée
Julien : 2 caméras (avant et après la coupe) ; drivers 1 et 2, capteurs de translation et relais des EV aux mêmes broches que la V3 ; disponible le 11/12 toute la journée et le 14/12 au matin seulement ; Tesnim doit câbler la machine vite ; la branche est amenée devant la caméra 2 par translation ; cycle : translations vers la caméra 1, analyse en rotation, translation vers la coupe, coupe, analyse caméra 2, translation, desserrage ; push autorisé dès qu'un lot passe ses tests ; travail à faire de nuit (20:00-08:00) ; protocole à fixer en premier, contraintes et risques identifiés, puis envoi à Tesnim. Fait : `rpi/PROTOCOLE.md` (brouillon v1), plan et suivi de nuit, consigne commune, 12 tâches planifiées (N1 20:00 à N12 07:00, Auto, commit et push). Questions : attribution exacte des broches (3 entrées sur 4, 2 relais sur 4, driver de chaque axe, entrée du contact de l'AU), positions le long de la course.

## 10/12/2026 (après-midi) : réponses de Julien, analyse du dépôt, plan refait
Julien valide la liste des ordres (à revoir plus tard). Lundi 14/12, Tesnim fait les essais seule (Julien chez le client). Matériel présent : RPi, PCB de la V3 (Clean and Protech), DM860H, armoire complète, EV. Heure : RPi idéalement sur Internet, sinon le PC envoie l'heure. Analyse du dépôt : nouveau `machine/classification_diametre/` (Tesnim, 10/12) : copie de `vitis_ihm` + **caméra 2** en face de la face coupée, catégorie de diamètre (greffons 6 à 9 mm), comparaison caméra 1 / caméra 2 ; prévu pour le futur programme du cycle « PC maître, RPi esclave » (`classification.py` l. 15-18). Toujours aucun protocole d'ordres ni programme de cycle chez Tesnim. Binaires C#, `__pycache__`, images de sessions commités (pas de `.gitignore` racine). Réponse : plan refait sur l'échéance de lundi, 4 questions.

## 10/12/2026 : lancement du code RPi, échéance lundi / mardi (Julien)
Julien veut la machine qui tourne le lundi 14 ou le mardi 15/12. Il demande le code de la RPi : un `main` principal, des tests unitaires, la liaison avec le PC vision (RPi esclave). Logique : le code de Tesnim envoie un ordre (un numéro) avec ses paramètres (techniques, temporels, physiques), la RPi l'exécute (déplacement de X mm, rotation de X degrés, etc.). Journaux, informations annexes (états des capteurs, position réelle, angle, heures de début et de fin) consignés dans un dossier ou une base simple. Base d'inspiration : `indus_V3` (sans copier-coller). Réponse : questions (4) puis plan d'action en lots, avant tout code. Constats : les deux tâches planifiées ont tourné le 10/12 vers 09:20 (PC éteint la nuit) ; leurs commits ont été poussés à 12:49 hors de cette session.

## 10/12/2026 : script d'essai 1, fréquence des impulsions (tâche planifiée, Julien absent)
Écrit `rpi/essais/essai_01_frequence_impulsions.py` et `rpi/essais/README.md` (procédure, calcul pas/s ↔ mm/s). Partie A sans moteur (ENA = 1) : 3 méthodes comparées (`thread_v3` comme la V3, `boucle_active`, `lgpio.tx_pulse`), fil de bouclage optionnel. Partie B avec moteur, rotation M2 seulement (M1 interdite), paliers choisis par l'opérateur, tours entiers, repère visuel. Arrêt sûr unique (PUL 0, ENA 1, relais 0), Ctrl+C, SIGTERM. Doc `lgpio` lue : `tx_pulse` / `tx_pwm` / `tx_wave` sont cadencés par logiciel (thread C), `tx_pwm` 0,1-10 000 Hz ; rien sur la RPi 5 ; PWM matériel non testé. Vérifié en `--simulation` sur le PC (Python 3.15) : parties A et B, 3 méthodes, Ctrl+C, SIGTERM. Un défaut trouvé et corrigé en simulation : le thread d'impulsions pouvait écrire PUL après la mise en sécurité. Non vérifié : tout sur la RPi réelle. Aucune décision nouvelle.
Questions : 1. Quel driver du PCB porte M2 (rotation), lequel M1 ? *Défaut : à relever au câblage ; le script exige `--driver`.* 2. GPIO 22 est-il libre sur le PCB pour un fil de bouclage, ou un oscilloscope / analyseur logique est-il disponible ? *Défaut : bouclage sur GPIO 22, à vérifier.* 3. Vitesse de translation visée (mm/s) ? *Défaut : aucune ; l'essai donne le plafond.*

## 10/12/2026 : mise en place de `rpi/memoire/` (tâche planifiée, Julien absent)
Création de ce dossier (README, JOURNAL, EXIGENCES, AVANCEMENT, SUIVI_TESNIM, QUESTIONS), demandée par Julien le 09/12 au soir. Dépôt synchronisé : 2 commits de Tesnim du 10/12 (`vitis_ihm/` seulement), aucun conflit ; `.xrs` local gardé, non commité. Constat : `rpi/essais/` absent à 09:21 le 10/12 (script de fréquence des impulsions prévu à 06:30 par une autre tâche). Aucune décision nouvelle.

## 09/12/2026 (soir) : position mémorisée, repères fixes, règle `rpi/`
La RPi garde ses informations et ses journaux, bien qu'esclave. Avant chaque mouvement, elle enregistre la dernière position connue et la destination ; au démarrage, elle relit cet état. Raison : pas de butée mécanique après les fins de course (05 C18). Repères fixes : lame, caméra 1, capteurs min / max ; report caméra ↔ translation par Tesnim (05 C19). Règle n° 1 : technique dans `rpi/` seulement. Demandes : ce dossier `rpi/memoire/` ; script d'essai de fréquence des impulsions vers 06:30 le 10/12.

## 09/12/2026 : capteurs, vis, livrables, banc
EV à 1 bobine confirmées (relais à 0 = mandrin ouvert, lame haute). Capteurs de translation à galet, NO ou NF au choix ; capteur intermédiaire : usage à définir. Vis trapézoïdale ; rotation sans réducteur. Livrables au 10/01/2027 validés. PCB le 10/12 ; drivers et moteurs prêts.

## 09/12/2026 : PCB, EV, translation
PCB Clean and Protech des prototypes. EV des prototypes en 24 V CC. Pas de relais caméra. Vis de pas 1,5 mm, course à définir, précision visée 0,1 mm. Tesnim écrit le protocole en parallèle. Calcul : 0,31 mm/s seulement à 6400 pas / tr et 1 324 pas/s (plus haute fréquence de la V3) : la vitesse est la limite, pas la résolution.

## 09/12/2026 : réponses de Julien, dossier `rpi/`
Répartition validée : PC maître de la séquence, RPi exécutant. Protocole des ordres écrit par Tesnim. La RPi remonte défauts et état de chaque capteur. Rotation : analyse sur 260°, angle d'insertion inconnu, raccord tournant. Contact aux. KM1 vers la RPi. Aucun voyant. Jamais rotation et translation en même temps ; précision d'abord. Dossier `rpi/` créé.

## 09/12/2026 : lancement du code de contrôle RPi 5
Julien lance le code Python de la RPi 5. RPi esclave du PC vision par Ethernet ; 2 DM860H (M1 translation, M2 rotation sur le chariot) ; 3 capteurs de translation ; rotation sans capteur, infinie ; 2 EV (coupe, mandrin) ; l'AU n'agit que sur l'électrique. Lu le code de liaison de Tesnim : `slave.py` exécute tout `.py` reçu (05 C16). Frontière RPi / PC proposée puis validée.
