# rpi/old/ : code remplacé (14/12/2026)

Décision de Julien (14/12) : le programme de la RPi est le fichier de Tesnim (`rpi/tesnim/`). Ce qui faisait la même chose côté Julien est rangé ici, sans suppression, pour mémoire. Ces fichiers ne sont plus importés ni testés (les imports `vitis_rpi.*` qu'ils contiennent ne marchent plus d'ici).

| Fichier | Ce qu'il faisait | Remplacé par |
|---|---|---|
| `vitis_rpi/executeur.py`, `actionneurs.py` | service d'ordres 0 à 10, EV, entrées (nuits N1-N8) | `Service` du fichier de Tesnim |
| `vitis_rpi/serveur.py` | transport TCP | `Serveur` du fichier de Tesnim |
| `vitis_rpi/main.py` | ancien programme principal (exécuteur + serveur) | `vitis_rpi/main.py` (fichier de Tesnim) |
| `client_pc/simulateur_rpi.py`, `exemple_cycle.py` | ancien simulateur, exemple de cycle | `python -m vitis_rpi.main --simulation` ; le cycle est chez Tesnim |
| `tests/test_executeur.py`, `test_serveur.py`, `test_actionneurs.py`, `test_revue_n10.py`, `test_main.py` | tests des fichiers ci-dessus | `tests/test_tesnim.py` |

Restés en service : `materiel.py`, `impulsions.py`, `axes.py`, `base.py` (essais 3 et 4), `simulation.py`, `journal.py`, `securite.py`, `client_pc/vitis_client.py` (maintenance).
