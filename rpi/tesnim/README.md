# rpi/tesnim/ : le programme de Tesnim, copie exacte

`rpi_serveur_julien.py` : écrit par Tesnim d'après le protocole v1 et les demandes de Julien. **Pris tel quel (D 14/12/2026), jamais modifié ici.** Il contient le réseau (TCP, HELLO, PING, chien de garde) et le service d'ordres (0 à 10, vérifications, défauts). Sa classe `Materiel` est remplie par `vitis_rpi/materiel_tesnim.py` ; ses réglages sont remplacés au lancement par ceux de `config.py` (`vitis_rpi/reglages_tesnim.py`).

| Version | Source | Empreinte SHA-256 | Copiée le |
|---|---|---|---|
| 1 | `machine/vision_machine_ihm/rpi_serveur_julien.py`, commit `98458d9` | `a040dac7e7e4` | 14/12/2026 |
| 2 | même fichier, commit `eaa0141` (identique à `machine/vitis_machine/protocole/rpi_serveur_julien.py`) : borne de vitesse corrigée (`RAPPORT_DEFAUT_VITESSE_TESNIM.md`). Notre contournement (borne ≥ 1 et vraie borne dans `ServiceVitis`) devient inutile ; gardé, il ne gêne pas | `ddebcec16d6b` | 15/12/2026 |

## Prendre une nouvelle version de Tesnim
1. `git pull --rebase`.
2. Copier `machine/vision_machine_ihm/rpi_serveur_julien.py` ici, sans rien changer (depuis le 15/12, Tesnim tient aussi `machine/vitis_machine/protocole/rpi_serveur_julien.py` : vérifier que les deux sont identiques, `cmp`).
3. `python3 -m vitis_rpi.main --verifier` : « compatible », sinon le message dit quel nom a changé (adapter `reglages_tesnim.py` ou `materiel_tesnim.py`, jamais son fichier). Contrat contrôlé : ses réglages, les 7 fonctions de `Materiel`, les fonctions de `Service` et `Serveur` entourées par nos sous-classes (`FONCTIONS_SERVICE`, `FONCTIONS_SERVEUR`), `import time`.
3 bis. Relire `memoire/RELECTURE_SERVEUR_TESNIM.md` : un écart corrigé chez elle rend notre contournement inutile (le garder s'il ne gêne pas ; le retirer sinon, avec son test).
4. Tests : `python -m unittest discover -s rpi/tests` (le test `test_copie_et_source` signale une copie en retard).
5. Ajouter une ligne au tableau ci-dessus, commit.
