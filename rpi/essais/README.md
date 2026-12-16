# rpi/essais/ : essais sur le banc

Essais de la RPi 5 (machine vision 1). Lancement : `rpi/lancer.py` dans Geany (F5), puis le numéro. Ordre : **0, 1, 2, 3, 4**. Procédure complète : [PROCEDURE_BANC.md](PROCEDURE_BANC.md).
Machine (14/12, `config.py`) : **translation = driver 2, rotation = driver 1**. Les essais déduisent le driver de la fonction : ils ne le demandent jamais.
Résultats : `resultats/`, un rapport texte horodaté par lancement ; les lignes à reporter dans `config.py` sont affichées à la fin (jamais écrites automatiquement).
`--simulation` (ligne de commande seulement) : faux matériel, pour le PC. **Jamais sur la RPi** : chiffres sans valeur.

| Fichier | Rôle | Questions posées |
|---|---|---|
| `essai_00_verification_systeme.py` | le système est-il prêt ? (aucun mouvement) | aucune |
| `essai_01_sens_vitesse.py` | sens de DIR = 0 puis vitesses croissantes, sur un moteur | t / r ; place libre (translation) ; à chaque mouvement : sens, puis o / s / d |
| `essai_02_precision_mm.py` | étalonnage de la translation : déplacement commandé contre mesuré ; galets non lus | à chaque mouvement : distance (+/-, ou en tours : `3t`), vitesse, puis la distance réelle mesurée (ou les tours comptés) |
| `essai_03_origine_course.py` | prise d'origine, course, capteur intermédiaire, distance d'arrêt | confirmations, place après le galet de fin, vitesse |
| `essai_04_distances_capteurs.py` | positions des galets dans les deux sens, plusieurs allers-retours | places libres, vitesse, nombre d'allers-retours |
| `essai_05_validation_translation.py` | essais 3 et 4 en un lancement : origine chronométrée, 3 allers-retours à 5 mm/s, course comparée à config.py, galets jamais dépassés (15/12) | aucun (taper VALIDATION) |
| `essai_06_electrovannes.py` | électrovannes à la main : `m` mandrin, `l` lame, `r N` relais N, `0` tout à 0 ; aucun moteur ; service arrêté avant (`sh service.sh arreter`) (16/12) | commandes au clavier |
| `banc_moteurs.py` | accès direct aux moteurs pour les essais 1 et 2 (pas un essai) | |
| `commun_essais.py` | affichage, saisie, rapport (pas un essai) | |

## Émission des pas : pourquoi `tx_pulse`
Essai du 14/12 (ancien essai 1, partie A, sur la RPi, PUL GPIO 27) :
| Méthode | Résultat |
|---|---|
| fil Python, comme la V3 (`thread_v3`) | n'atteint pas 1324 pas/s (1133) ; gigue jusqu'à 84 µs, écart jusqu'à 2,2 ms entre deux pas : **saccades** |
| Python sans sommeil (`boucle_active`) | régulier (gigue 1 à 4 µs) mais 3 à 39 % trop lent |
| `lgpio.tx_pulse` (cadencé en C par lgpio) | fréquence juste à 0,3 % près jusqu'à 50 000 pas/s |

`tx_pulse` reste « cadencé par logiciel » d'après la doc lgpio : sa régularité n'est pas mesurée (fil de bouclage ou oscilloscope). Les essais 1 et 2 l'utilisent (`banc_moteurs.py`). Pistes si ce n'est pas assez propre : PWM matériel du RP1 (GPIO 12, 13, 18, 19 : changement de broche), PIO du RP1, ou moins de micropas (1600 pas/tr), **à vérifier**.

**Programme (nuit du 14/12)** : `METHODE_IMPULSIONS = "train"` dans `config.py`. `impulsions.py` émet un palier court à la fois (un train `tx_pulse` d'au plus `DUREE_SEGMENT_TRAIN_S` = 0,05 s [H], rampe en escalier à 5 % près). Arrêt : le palier en cours finit, le suivant ne part pas ; le compte de pas reste exact. Rien n'est mis en file : entre deux paliers, le train suivant part avec un retard de l'ordre de 0,2 ms (scrutation de `tx_busy`). **15/12 : ce raccord saccadait à 10 mm/s (essai 3).** Corrigé le 15/12 : un palier d'avance est mis en file lgpio (`tx_pulse` accepte une file, comme `banc_moteurs.emettre_tx_pulse` des essais 1 et 2). Plus de trou ; un arrêt arrive au plus 2 paliers plus tard (0,1 s). À vérifier à l'oreille à l'essai 3.
L'ancien essai 1 (comparaison des méthodes) et l'ancien essai 2 (qui est qui) sont supprimés ; historique git, commit `6819c12`.

## Comptage des pas (essai 2)
Les pas **envoyés** sont exacts (tx_pulse émet le nombre demandé). Pour compter les pas réellement **sortis** : un fil entre PUL de la translation (GPIO 27, broche 13) et une entrée libre (par exemple GPIO 22, broche 15, libre sur le PCB : **à vérifier**), 1 kΩ en série, puis `GPIO_BOUCLAGE = 22` dans `banc_moteurs.py`. Des pas perdus par le moteur (décrochage) ne se comptent pas : ils se voient au retour (le chariot ne revient pas à 0).
