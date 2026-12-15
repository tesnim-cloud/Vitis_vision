# Questions ouvertes : RPi

Au plus 4, numérotées. Une question réglée part dans `JOURNAL.md` et `EXIGENCES.md` (et `memoire/DECISIONS.md`).
Mis à jour le 15/12/2026 à 06:30 (tâche de nuit N6). Réglée depuis le 14/12 : galets câblés en NF [C 14/12 17:00]. Défauts gardés sans question : déplacements manuels de l'IHM ±50 mm et ±90° ; essai 2 sans fil de bouclage ; ACK des ordres 0 et 8 laissé tel quel (`RAPPORT_2026-12-15.md` § 6).

1. Origine : le fichier de Tesnim la fait en une seule passe (relecture, écart n° 8). On ajoute chez nous passe rapide, recul, passe lente (`ServiceVitis._origine`), ou on attend sa prochaine version ? *Défaut : on attend ; à 1,65 mm/s (8 mm par tour [H]) l'écart est d'au plus 0,083 mm en « train ».*
2. Essais 3 et 4 : on les laisse en « fil » (galet au pas près, mais saccades dès ~1100 pas/s), ou on les passe en « train » avec une approche lente ? *Défaut : « fil ».*
3. Schéma v2 : la prise du PC vision est-elle coupée par l'AU elle aussi ? *Défaut dessiné : non (`memoire/05` B16).*
4. Schéma v2 : M1 = rotation et M2 = translation, comme leurs drivers ? *Défaut dessiné : oui, l'inverse de la v1 (`memoire/05` B17).*
