# Questions ouvertes : RPi

Au plus 4, numérotées. Une question réglée part dans `JOURNAL.md` et `EXIGENCES.md` (et `memoire/DECISIONS.md`).
Mis à jour le 14/12/2026 à 12:45. Réglées depuis le 10/12 : mode manuel (outil `rpi/outils/maintenance.py`), drivers (driver 1 = M1, driver 2 = M2), protocole (écrit côté RPi, v1 du 10/12), galets câblés (14/12), service (`bebl`, `/home/bebl/Vitis_vision`, normalement).

1. Galets câblés en NO ou en NF ? *Défaut : l'essai 2 le relève ; NF recommandé (fil coupé = arrêt).*
2. Déplacements manuels de l'IHM de Tesnim : ±50 mm et ±90° au plus, d'accord ? *Défaut : d'accord ; la RPi borne de toute façon par la course mesurée.* (`machine/vision_machine_ihm/config.py`)
3. Essai 1 : GPIO 22 libre pour un fil de bouclage, ou oscilloscope disponible ? *Défaut : sans bouclage, mesure au repère visuel.*
