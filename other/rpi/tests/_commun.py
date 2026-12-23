# -*- coding: utf-8 -*-
"""Aide commune aux tests unitaires : rend le paquet vitis_rpi importable.

Lancement depuis la racine du dépôt :
    python -m unittest discover -s rpi/tests
Chaque fichier de test commence par `import _commun`.
"""

import sys
from pathlib import Path

RACINE_RPI = Path(__file__).resolve().parent.parent
if str(RACINE_RPI) not in sys.path:
    sys.path.insert(0, str(RACINE_RPI))
