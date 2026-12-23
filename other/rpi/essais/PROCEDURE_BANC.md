# Procédure de banc : première mise en route de la machine

Pour Julien ou Tesnim, sur la machine réelle. Ordre à respecter. Chaque essai écrit un rapport dans `essais/resultats/` et affiche à la fin les lignes à reporter dans `vitis_rpi/config.py`. Lancement : ouvrir **`rpi/lancer.py` dans Geany et F5** : un menu lance chaque essai et programme dans la même fenêtre, puis y revient. Chaque fichier reste lançable seul (F5, ou terminal depuis `/home/bebl/Desktop/Vitis_vision/rpi`), sans argument. Arrêt : `q` + Entrée. Copies d'écran par Raspberry Pi Connect (navigateur) ; le rapport texte de `essais/resultats/` contient tout.

## Sécurité (à lire avant tout)
- **Pas de butée mécanique** après les fins de course de la translation : un dépassement peut casser la machine. Main sur l'**AU** pendant tout mouvement de translation.
- **Au 14/12, l'AU coupe tout, RPi comprise** (Julien ; le cadrage prévoyait 48 V et 24 V seulement, `memoire/05` C20). Après un AU : la RPi redémarre, l'essai en cours s'arrête net, le **mandrin se desserre** (la branche peut tomber), la **position de translation est perdue** (prise d'origine à refaire). Au redémarrage, les drivers sont excités avant le programme (pull-down, ci-dessous).
- **Lame** : jamais la main dans la zone de coupe quand l'air est branché.
- **Galets de fin de course : câbler en NF si possible** (contact fermé au repos). En NO, un fil coupé passe pour « galet pas touché » : le chariot peut aller au choc (relecture du 14/12). Le code accepte les deux (`"contact": "NF"` dans config.py ; les trois galets sont NF, relevé du 14/12).
- `DEGAGEMENT_MAX_MM` (5 mm [H]) doit rester **plus petit** que la place libre mesurée après chaque galet.
- Essais 1 et 2 : translation en aller-retour borné par la place libre mesurée, galets d'origine et de fin surveillés toutes les 2 ms (galet actionné = arrêt immédiat). Rotation (driver 1) : défaut mécanique au 14/12.
- Le contact de l'AU n'est **pas câblé** (14/12). Tant que l'AU coupe aussi la RPi, il ne sert à rien : la RPi s'éteint. Après tout AU : relancer le programme, puis refaire l'origine (ordre 1).
- À la mise sous tension, tant que le programme n'a pas démarré, les drivers sont **excités** (pull-down de la carte, memoire/10) : normal.

## 0. Avant de commencer
- [ ] RPi installée (README § Installation) : bibliothèques, I2C à 400 kHz, adresse Ethernet, code cloné.
- [ ] Service arrêté : `sudo systemctl stop vitis-rpi.service` (s'il est installé).
- [x] **Plaque des moteurs** (14/12, Julien) : 2 × StepperOnline 24IP65-30, NEMA 24, 3,0 N·m, **5,0 A** par phase.
- [x] **Réglage des DM860T (StepperOnline, notice `rpi/docs/DM860T_V3.0.pdf`)** (14/12, Julien, les deux pareils) : **4,86 A efficace (RMS)** sur le tableau SW1-SW3 (précisé par Julien le 14/12) ; **6400 pas/tr** sur les deux (`PAS_PAR_TOUR` de config.py mis à jour). Courant à l'arrêt (SW4) : à décider à l'essai 3 (échauffement).
- **Vitesses (15/12)** : tous les essais envoient les pas en **tx_pulse**. Plafond 8 000 pas/s [H] = 10 mm/s (essai 2 : aucun pas perdu à 21 333 pas/s). Essais 3 et 4 (config.py) : 5 mm/s (recherche de l'origine, passe rapide, défaut), 0,2 mm/s (passe lente qui fixe le 0). 300 mm prennent environ 1 min. **Saccades à 10 mm/s (essai 3, 15/12)** : trou entre deux paquets de pas, corrigé le 15/12 (un paquet d'avance en file, comme les essais 1 et 2) ; vérifié par Julien : aucune saccade jusqu'à 50 mm/s. Plafond gardé à 10 mm/s : un galet d'origine ou de fin ne doit **jamais être dépassé** (arrêt jusqu'à v x 0,1 s plus loin) ; dépassé = défaut E22. Un arrêt sur galet arrive jusqu'à 0,1 s plus tard (0,5 mm à 5 mm/s). La position d'un galet est notée à la lecture (1 000 par s) : 0,005 mm à 5 mm/s.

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

## 3. Essai 1 : sens et vitesse (lanceur, choix 1)
1. `t` (translation, driver 2) ou `r` (rotation, driver 1). Translation : taper la place libre jusqu'au galet le plus proche.
2. **Sens** : 1/4 de tour moteur (ou 90° du mandrin) avec DIR = 0, puis retour. Répondre `e` (éloigné de l'origine) / `r` (rapproché), ou `h` / `a` (horaire / antihoraire vu de l'arrière du moteur).
3. **Vitesses** : Entrée = vitesse proposée suivante (1, 2, 3, 4, 5, 6, 8… mm/s ; 10, 30, 60… tr/min). Aller-retour court (20 mm, ou 2 tours). Répondre `o` propre, `s` saccade / bruit, `d` décroché. `f` = fin.
**Reporter** : `DIR_SENS_POSITIF` (translation : 1, reporté le 15/12), `FREQUENCE_PAS_MAX_SPS` (80 % de la plus haute vitesse propre [H]), `METHODE_IMPULSIONS = "train"` (déjà mis le 14/12 au soir, à confirmer ici). Ensuite seulement, les essais 3 et 4 vont à une vitesse raisonnable. Les essais 3 et 4 (`axes.py`) sont aussi en tx_pulse depuis le 15/12 (`METHODE_IMPULSIONS_AXES = "train"`). Le plafond de 8 000 pas/s vaut aussi pour la rotation : à confirmer ici (la rotation saccadait à 2 133 pas/s le 15/12 avec la rampe de 0,5 s).
Pourquoi `tx_pulse` (saccades du fil Python) : [README.md](README.md).

## 4. Essai 2 : déplacement commandé / mesuré (lanceur, choix 2)
Translation. Simplifié le 15/12 à la demande de Julien. **C'est l'étalonnage de la translation** (pas du filet 2 mm, avance mesurée d'environ 8 mm par tour : vis à plusieurs filets [H] ; memoire/05 B20). **Les galets ne sont pas lus** : rien n'arrête le chariot, vérifier la place avant chaque mouvement, main sur l'AU.
1. Taper le déplacement en mm : `+` = s'éloigner de l'origine, `-` = s'en rapprocher (Entrée = le même que le précédent).
2. Taper la vitesse en mm/s (Entrée = la même). Le chariot bouge aussitôt. Le programme affiche les pas envoyés et la durée.
3. Taper la distance **réelle** mesurée (pied à coulisse, comparateur, réglet). Entrée = pas mesurée. `f` = fin.
   **Mode tours** (diagnostic) : taper `3t` ou `-3t` = 3 tours moteur exacts ; poser un repère sur le coupleur et taper le nombre de tours **comptés**. Ensuite, taper aussi la distance mesurée en mm : le programme en déduit l'**avance par tour** et propose `PAS_VIS_MM`. Essai conseillé : `-5t` à 1 mm/s, mesurer, puis `+5t`.
4. Bilan : écart de chaque mouvement, écart **proportionnel** (avance réelle par tour) et écart **constant** (jeu de la vis, coupleur, démarrage). Jeu à l'inversion : faire `+D` puis `-D` et mesurer le retour.
**Reporter** : `PAS_VIS_MM` si l'écart proportionnel dépasse 0,2 % ; `DEPASSEMENT_APPROCHE_MM` (2 × jeu à l'inversion [H]).

## 5. Essai 3 : origine et course (lanceur, choix 3)
Sans menu : prise d'origine, puis avance jusqu'au galet de fin (mesurer **avant** la place libre après ce galet ; commencer lent), puis nouvelle origine. Code de production (mêmes sécurités).
**Reporter** : `COURSE_NOMINALE_MM`, `POSITION_INTERMEDIAIRE_MM`, `COURSE_MAX_RECHERCHE_MM`. Tant que `COURSE_NOMINALE_MM` est `None`, les translations 2 et 3 sont refusées (E11) : c'est voulu.

## 6. Essai 4 : distances entre les galets (lanceur, choix 4)
Après l'essai 3.
1. Mesurer à la main la place libre après chaque galet (coupe et origine ; 15/12 : environ 10 mm, `SURCOURSE_GALET_MM`).
2. Prise d'origine, puis N allers-retours lents entre les galets (3 par défaut). Le chariot s'arrête sur chaque galet, comme en production.
3. Bilan : origine ↔ intermédiaire ↔ coupe dans les deux sens (moyenne, mini, maxi, dispersion), écart aller / retour de chaque capteur (largeur actionnée ou hystérésis, plus le jeu de la vis), distance d'arrêt après chaque galet.
**Reporter** : `COURSE_NOMINALE_MM`, `POSITION_INTERMEDIAIRE_MM`, `TOLERANCE_INTERMEDIAIRE_MM`, `COURSE_MAX_RECHERCHE_MM`. Durée : 2 × N × course / vitesse (à 5 mm/s, vitesse proposée, environ 2 min par aller-retour sur 270 mm).

## 6 bis. Essai 5 : validation de la translation (lanceur, choix 5)
Les essais 3 et 4 en un seul lancement, sans réglage (15/12). Fermer le programme de Tesnim, puis taper `VALIDATION`.
1. Origine chronométrée (objectif 90 s [H]).
2. 3 allers-retours à 5 mm/s entre le galet d'origine et le galet de **coupe** (ancien « fin », renommé le 15/12).
3. Bilan : course comparée à `COURSE_NOMINALE_MM` (± 0,5 mm [H]), intermédiaire dans les deux sens (galet à roulette : position selon le sens), arrêt après chaque galet au plus `SURCOURSE_GALET_MM` / 2 et galet encore actionné (**origine et coupe jamais dépassés**), origine revue au retour.
4. Origine finale. Durée : environ 8 min.
**Reporter** : les lignes « CONFIG PROPOSÉE » (intermédiaire, tolérance, course si l'écart est en échec).

## 7. Électrovannes : temps réels
Avec `outils/maintenance.py` (programme lancé : `python3 -m vitis_rpi.main --adresse 0.0.0.0` ou sur 192.168.10.2) : ordres 5, 6, 7. Chronométrer la fermeture des mors et la course de la lame ; reporter `TEMPS_MANOEUVRE_MANDRIN_S`, `TEMPS_COUPE_S` si les valeurs de la V3 ne suffisent pas.

## 8. Mise en service
- `python3 -m vitis_rpi.main` : écoute sur 192.168.10.2:5005. Le PC de Tesnim se connecte avec `client_pc/vitis_client.py`.
- Si tout va bien : installer le service (README § Service).
- Commiter `config.py` (Tesnim, depuis le 15/12) avec les valeurs mesurées et la date, pour que le dépôt garde les vrais réglages.

## Ce qui reste « à vérifier » après ces essais
La liste est affichée par `python3 -m vitis_rpi.main --verifier` et écrite dans le journal à chaque démarrage. Hors essais : jeu de la vis (précision 0,1 mm visée), positions de la caméra 1, de la lame et de la caméra 2 dans le repère de la translation (à donner à Tesnim).
