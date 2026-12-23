# Défaut : borne de vitesse dans `Service.verifier` (E03 à tort)

Rapport de Julien (RPi) pour Tesnim et sa session Claude. 15/12/2026.
Fichier concerné : `machine/vision_machine_ihm/rpi_serveur_julien.py`, version du commit `98458d9` (empreinte `a040dac7e7e4`, copie côté RPi : `rpi/tesnim/rpi_serveur_julien.py`).
Gravité : **bloquante sur la vraie machine**, contournée côté RPi en attendant.

## 1. Résumé
`verifier()` contrôle `vitesse_mm_s` et `vitesse_deg_s` pour **tous** les ordres, avec la valeur `1` quand l'ordre n'a pas ce paramètre.
Si le plafond réel est inférieur à 1 (cas de la machine : 0,31 mm/s), les ordres sans vitesse sont refusés avec E03.

## 2. Code en cause (lignes 282 à 285)
```python
if not 0 < q.get("vitesse_mm_s", 1) <= VITESSE_MAX_MM_S:
    raise ErreurOrdre("E03", f"vitesse_mm_s hors bornes (0 à {VITESSE_MAX_MM_S})")
if not 0 < q.get("vitesse_deg_s", 1) <= VITESSE_MAX_DEG_S:
    raise ErreurOrdre("E03", f"vitesse_deg_s hors bornes (0 à {VITESSE_MAX_DEG_S})")
```
La valeur par défaut `1` n'est pas une vitesse : c'est un « paramètre absent ». Elle est comparée au plafond comme si elle était une vraie vitesse.

## 3. Pourquoi ça ne se voit pas avec les valeurs du fichier
Le fichier met `VITESSE_MAX_MM_S = 5.0` (à vérifier). 1 ≤ 5, donc tout passe.
Sur la machine, la RPi impose les réglages mesurés de `rpi/vitis_rpi/config.py` :
- 6400 pas/tr, vis au pas de 1,5 mm : 4266,67 pas/mm ;
- fréquence maximale mesurée à l'essai 1 : 1324 pas/s ;
- donc `VITESSE_MAX_MM_S` = 1324 / 4266,67 = **0,31 mm/s**.

Ce chiffre peut encore changer : l'échelle en mm est en cours de vérification (essai du 15/12). Le défaut existe dès que le plafond passe sous 1 mm/s, quelle que soit la valeur exacte.

## 4. Effet sur la machine
| Ordre | Paramètres envoyés | Réponse avec plafond 0,31 mm/s |
|---|---|---|
| 1 origine | aucun | OK (défaut 0,3 mm/s) |
| 2 translation absolue | `position_mm` | OK |
| 4 rotation | `angle_deg` | **E03** « vitesse_mm_s hors bornes » |
| 5 mandrin | aucun | **E03** |
| 6 lame | aucun | **E03** |
| 7 coupe | aucun | **E03** |
| 10 zéro | aucun | **E03** |

Le cycle s'arrête dès la première rotation.
Même défaut possible pour `vitesse_deg_s` si `VITESSE_MAX_DEG_S` passe un jour sous 1 °/s (pas le cas aujourd'hui : environ 74 °/s).

## 5. Reproduction (sans machine)
Depuis `rpi/` (ou en adaptant le chemin vers son fichier) :
```python
import importlib.util
s = importlib.util.spec_from_file_location("t", "tesnim/rpi_serveur_julien.py")
m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
m.VITESSE_MAX_MM_S = 0.31
svc = m.Service.__new__(m.Service)
svc.etat = {"mode": "PRET", "defauts": [], "puissance": True, "origine_faite": True,
            "position_mm": 50.0, "course_mm": 300.0, "mandrin": "serre"}
for n, p in [(4, {"angle_deg": 10}), (5, {}), (6, {}), (7, {}), (10, {}), (1, {}), (2, {"position_mm": 10})]:
    try:
        svc.verifier(n, p); print(n, "OK")
    except m.ErreurOrdre as e:
        print(n, e.args)
```
Résultat obtenu le 15/12/2026 : ordres 4, 5, 6, 7, 10 → `('vitesse_mm_s hors bornes (0 à 0.31)',)` ; ordres 1 et 2 → OK.

## 6. Correction proposée
Ne contrôler une vitesse que si elle existe pour cet ordre :
```python
if "vitesse_mm_s" in q and not 0 < q["vitesse_mm_s"] <= VITESSE_MAX_MM_S:
    raise ErreurOrdre("E03", f"vitesse_mm_s hors bornes (0 à {VITESSE_MAX_MM_S})")
if "vitesse_deg_s" in q and not 0 < q["vitesse_deg_s"] <= VITESSE_MAX_DEG_S:
    raise ErreurOrdre("E03", f"vitesse_deg_s hors bornes (0 à {VITESSE_MAX_DEG_S})")
```
Rien d'autre ne change : les noms des réglages, des fonctions et du protocole restent les mêmes.
Contrôle conseillé : la reproduction du § 5 doit donner OK pour les 7 ordres.

## 7. Ce que fait la RPi en attendant
La RPi ne modifie jamais ce fichier. Elle contourne le défaut dans `rpi/vitis_rpi/reglages_tesnim.py` :
- `VITESSE_MAX_MM_S` et `VITESSE_MAX_DEG_S` sont mis à au moins 1 dans son fichier ;
- la vraie borne (0,31 mm/s) est contrôlée par la RPi, dans `ServiceVitis.verifier`, après son `verifier()`.

Une fois la correction faite, ce contournement reste sans effet et ne gêne pas. Julien pourra le retirer.

## 8. Prise de la nouvelle version côté RPi
Julien copie le fichier corrigé dans `rpi/tesnim/`, lance `python3 -m vitis_rpi.main --verifier` puis les tests (procédure : `rpi/tesnim/README.md`).
Merci de garder les mêmes noms de réglages (`VITESSE_MAX_MM_S`, `DEFAUTS`, etc.) : la RPi refuse de démarrer si un nom manque.

## Autres remarques (non bloquantes, pour une prochaine version)
Liste complète dans `rpi/memoire/RELECTURE_SERVEUR_TESNIM.md`. Par exemple : fichiers ouverts sans `with`, ACK envoyé pour les ordres 0 et 8.
