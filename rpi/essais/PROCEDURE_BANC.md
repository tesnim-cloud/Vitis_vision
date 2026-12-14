# Procédure de banc : première mise en route de la machine

Pour Julien ou Tesnim, sur la machine réelle. Ordre à respecter. Chaque essai écrit un rapport dans `essais/resultats/` et affiche à la fin les lignes à reporter dans `vitis_rpi/config.py`. Lancement : ouvrir **`rpi/lancer.py` dans Geany et F5** : un menu lance chaque essai et programme dans la même fenêtre, puis y revient. Chaque fichier reste lançable seul (F5, ou terminal depuis `/home/bebl/Desktop/Vitis_vision/rpi`), sans argument. Arrêt : `q` + Entrée. Copies d'écran par Raspberry Pi Connect (navigateur) ; le rapport texte de `essais/resultats/` contient tout.

## Sécurité (à lire avant tout)
- **Pas de butée mécanique** après les fins de course de la translation : un dépassement peut casser la machine. Main sur l'**AU** pendant tout mouvement de translation.
- **Au 14/12, l'AU coupe tout, RPi comprise** (Julien ; le cadrage prévoyait 48 V et 24 V seulement, `memoire/05` C20). Après un AU : la RPi redémarre, l'essai en cours s'arrête net, le **mandrin se desserre** (la branche peut tomber), la **position de translation est perdue** (prise d'origine à refaire). Au redémarrage, les drivers sont excités avant le programme (pull-down, ci-dessous).
- **Lame** : jamais la main dans la zone de coupe quand l'air est branché.
- **Galets de fin de course : câbler en NF si possible** (contact fermé au repos). En NO, un fil coupé passe pour « galet pas touché » : le chariot peut aller au choc (relecture du 14/12). Le code accepte les deux (`"contact": "NF"` dans config.py ; les trois galets sont NF, relevé du 14/12).
- `DEGAGEMENT_MAX_MM` (5 mm [H]) doit rester **plus petit** que la place libre mesurée après chaque galet.
- L'essai 1 partie B se fait sur la **translation** (driver 2) : aller-retour borné par la place libre mesurée, galets surveillés. La rotation (driver 1) reste possible (défaut mécanique au 14/12).
- Le contact de l'AU n'est **pas câblé** (14/12). Tant que l'AU coupe aussi la RPi, il ne sert à rien : la RPi s'éteint. Après tout AU : relancer le programme, puis refaire l'origine (ordre 1).
- À la mise sous tension, tant que le programme n'a pas démarré, les drivers sont **excités** (pull-down de la carte, memoire/10) : normal.

## 0. Avant de commencer
- [ ] RPi installée (README § Installation) : bibliothèques, I2C à 400 kHz, adresse Ethernet, code cloné.
- [ ] Service arrêté : `sudo systemctl stop vitis-rpi.service` (s'il est installé).
- [x] **Plaque des moteurs** (14/12, Julien) : 2 × StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, **5,0 A** par phase.
- [x] **Réglage des DM860H** (14/12, Julien, les deux pareils) : **4,86 A efficace (RMS)** sur le tableau SW1-SW3 (précisé par Julien le 14/12) ; **6400 pas/tr** sur les deux (`PAS_PAR_TOUR` de config.py mis à jour). Courant à l'arrêt (SW4) : à décider à l'essai 3 (échauffement).
- **Conséquence** : à 6400 pas/tr et 1 324 pas/s (plafond provisoire), la translation va à **0,31 mm/s** au plus. Les vitesses de translation de config.py sont abaissées (0,3 mm/s, origine lente 0,05 mm/s) jusqu'à l'essai 1. Une prise d'origine sur 300 mm peut durer plus de 15 min : c'est normal à ce stade.

## 1. Essai 0 : le système est-il prêt ? (aucun mouvement)
`python3 essais/essai_00_verification_systeme.py` → tout OK, sauf PC / Internet si absents. Corriger les ÉCHEC avant de continuer.

## 2. Câblage relevé le 14/12 (ancien essai 2, supprimé)
L'essai 2 (« qui est qui ») a servi une fois ; il est supprimé (récupérable dans l'historique git, commit `21989e4`). Résultat, reporté dans `config.py` :

| Fonction | Numéro | Brochage |
|---|---|---|
| Translation | **driver 2** | PUL GPIO 27, DIR 0x25 GPA6, ENA 0x25 GPB1 |
| Rotation | **driver 1** | PUL GPIO 17, DIR 0x25 GPA7, ENA 0x25 GPB0 |
| EV coupe | relais 0x24 GPA2 | activé = lame basse |
| EV mandrin | relais 0x24 GPA3 | activé = mandrin serré |
| Galet d'origine | 0x26 GPB3 | NF |
| Galet de fin | 0x26 GPB2 | NF |
| Capteur intermédiaire | 0x26 GPB4 | NF |

Drivers 3 à 8, relais GPA4 à GPA7 et autres entrées : inutilisés. Contact de l'AU : non câblé.

## 3. Essai 1 : vitesse maximale des impulsions
`python3 essais/essai_01_frequence_impulsions.py`
- Partie A (sans moteur) : la RPi mesure ce qu'elle sait émettre.
- Partie B, **translation** (défaut depuis le 14/12, driver 2) : chariot au milieu, mesurer la place jusqu'au galet le plus proche. Chaque palier fait un aller puis un retour du même nombre de pas, au plus la place libre moins 2 mm. Galet actionné = arrêt immédiat, sans retour. Repère fin sur le chariot (ou comparateur) ; noter la plus haute fréquence où le chariot revient exactement au repère.
- Partie B, rotation (driver 1) : paliers croissants, repère sur le mandrin.
- **Saccades au-dessus de ~4000 pas/s (14/12)** : la partie B émettait par défaut avec `thread_v3`, un fil Python qui s'endort entre deux pas (comme la V3). À 4000 pas/s, il y a 250 µs entre deux pas ; le réveil d'un fil Python sous Linux arrive souvent avec plusieurs dizaines de µs de retard, parfois beaucoup plus : les pas arrivent irréguliers, le moteur saccade. Défaut maintenant : `tx_pulse` (lgpio cadence les pas dans son propre fil en C, sans Python). Le programme de production utilise aussi le fil Python (`METHODE_IMPULSIONS = "fil"`) : à passer en `"train"` (tx_pulse) si l'essai le confirme.
- **Ne jamais lancer la partie A en simulation sur la RPi** : les chiffres viennent d'un faux matériel. Le menu ne pose plus la question (simulation seulement avec `--simulation`).
**Reporter** dans config.py : `FREQUENCE_PAS_MAX_SPS` (avec une marge, par exemple 80 % de la limite trouvée [H]) et `METHODE_IMPULSIONS`.

## 4. Essai 3 : sens, origine, course, distance d'arrêt
`python3 essais/essai_03_sens_origine_course.py`, partie par partie :
1. Rotation +90° : noter le sens ; convenir avec Tesnim du sens positif.
2. Translation +2 mm : le chariot doit **s'éloigner** du galet d'origine. Sinon : reporter `DIR_SENS_POSITIF`, relancer.
3. Prise d'origine (vitesses lentes de config.py).
4. Course : mesurer **avant** la place libre après le galet de fin ; commencer lent. L'essai mesure la course, la position du capteur intermédiaire et la distance d'arrêt.
**Reporter** : `COURSE_NOMINALE_MM`, `POSITION_INTERMEDIAIRE_MM`, `COURSE_MAX_RECHERCHE_MM`. Tant que `COURSE_NOMINALE_MM` est `None`, les translations 2 et 3 sont refusées (E11) : c'est voulu.

## 4 bis. Essai 4 : distances entre les capteurs
`python3 essais/essai_04_distances_capteurs.py` (après l'essai 3, parties 1 à 3).
1. Mesurer à la main la place libre après chaque galet (fin et origine).
2. Prise d'origine, puis N allers-retours lents entre les galets (3 par défaut). Le chariot s'arrête sur chaque galet, comme en production.
3. Bilan : origine ↔ intermédiaire ↔ fin dans les deux sens (moyenne, mini, maxi, dispersion), écart aller / retour de chaque capteur (largeur actionnée ou hystérésis, plus le jeu de la vis), distance d'arrêt après chaque galet.
**Reporter** : `COURSE_NOMINALE_MM`, `POSITION_INTERMEDIAIRE_MM`, `TOLERANCE_INTERMEDIAIRE_MM`, `COURSE_MAX_RECHERCHE_MM`. Durée : 2 × N × course / vitesse (à 0,3 mm/s, environ 33 min par aller-retour sur 300 mm).

## 5. Électrovannes : temps réels
Avec `outils/maintenance.py` (programme lancé : `python3 -m vitis_rpi.main --adresse 0.0.0.0` ou sur 192.168.10.2) : ordres 5, 6, 7. Chronométrer la fermeture des mors et la course de la lame ; reporter `TEMPS_MANOEUVRE_MANDRIN_S`, `TEMPS_COUPE_S` si les valeurs de la V3 ne suffisent pas.

## 6. Mise en service
- `python3 -m vitis_rpi.main` : écoute sur 192.168.10.2:5005. Le PC de Tesnim se connecte avec `client_pc/vitis_client.py`.
- Si tout va bien : installer le service (README § Service).
- Commiter `config.py` depuis la RPi (Julien) avec les valeurs mesurées et la date, pour que le dépôt garde les vrais réglages.

## Ce qui reste « à vérifier » après ces essais
La liste est affichée par `python3 -m vitis_rpi.main --verifier` et écrite dans le journal à chaque démarrage. Hors essais : jeu de la vis (précision 0,1 mm visée), positions de la caméra 1, de la lame et de la caméra 2 dans le repère de la translation (à donner à Tesnim).
