# -*- coding: utf-8 -*-
"""
vision.py : la frontière entre le cycle et les algorithmes de vision.

Le cycle n'appelle QUE ces 4 fonctions. Il ne sait rien des caméras ni des pixels.
  mesure_camera1()          -> où est le nœud et le point de coupe, en mm, par rapport à l'axe de la caméra 1
  mesure_rotation(angle)    -> une mesure par angle pendant l'analyse en rotation
  meilleur_angle(mesures)   -> angle (cumulé, en °) où la branche doit être présentée à la lame
  mesure_camera2()          -> oblong de la face coupée : surface, grand et petit diamètre, catégorie

Deux versions :
  VisionSimulee : valeurs inventées, pour essayer le cycle avec le simulateur de RPi ;
  VisionReelle  : à brancher sur les programmes de vision existants (caméra 1 : profil_coupe_0p01mm.py,
                  caméra 2 : programme de l'oblong). Les endroits à brancher sont marqués "A BRANCHER".
"""

import math        # sinus pour la mesure simulée en rotation
import random      # bruit des mesures simulées


class VisionSimulee:
    """Fausses mesures plausibles. Aucune caméra n'est ouverte."""

    def __init__(self):
        self._ecart = random.uniform(-3.0, 3.0)                # écart initial du nœud sous la caméra 1 (mm)

    def mesure_camera1(self):
        ecart = self._ecart
        self._ecart *= 0.1                                     # chaque correction rapproche le nœud du centre
        return {
            "ecart_noeud_mm": round(ecart, 3),                 # >0 : nœud du côté des positions croissantes
            "point_coupe_mm": round(ecart + 4.0, 3),           # point de coupe par rapport à l'axe caméra 1
            "grand_diametre_mm": round(random.uniform(7.0, 9.0), 2),
            "petit_diametre_mm": round(random.uniform(6.0, 7.0), 2),
            "categorie": random.choice(["A", "B", "C"]),
            "image": None,                                     # chemin de l'image annotée (None en simulation)
        }

    def mesure_rotation(self, angle_deg):
        return {"angle_deg": angle_deg,                        # angle cumulé où l'image a été prise
                "score": round(math.sin(math.radians(angle_deg + 30)) + random.uniform(-0.05, 0.05), 3)}

    def meilleur_angle(self, mesures):
        return max(mesures, key=lambda m: m["score"])["angle_deg"]   # angle du meilleur score

    def mesure_camera2(self):
        return {
            "surface_mm2": round(random.uniform(40.0, 60.0), 2),
            "grand_diametre_mm": round(random.uniform(7.0, 9.0), 2),
            "petit_diametre_mm": round(random.uniform(6.0, 7.0), 2),
            "categorie": random.choice(["A", "B", "C"]),
            "image": None,
        }


class VisionReelle:
    """Branchement sur les vrais programmes de vision. Lève NotImplementedError tant que ce n'est pas fait."""

    def __init__(self):
        # A BRANCHER : ouvrir les 2 caméras Basler ici (pypylon) et charger la calibration px -> mm.
        # Exemple attendu : self.cam1 = ouvrir_camera("numero_serie_cam1") ; self.cal1 = charger_calibration(...)
        pass

    def mesure_camera1(self):
        # A BRANCHER : prendre une image caméra 1, appeler profil_coupe_0p01mm.py,
        # renvoyer le même dictionnaire que VisionSimulee.mesure_camera1() (mêmes clés, en mm).
        raise NotImplementedError("mesure_camera1 : brancher profil_coupe_0p01mm.py")

    def mesure_rotation(self, angle_deg):
        # A BRANCHER : image caméra 1 à cet angle -> critère choisi pour le meilleur angle (clé "score").
        raise NotImplementedError("mesure_rotation : brancher le critère d'angle")

    def meilleur_angle(self, mesures):
        return max(mesures, key=lambda m: m["score"])["angle_deg"]   # même règle : plus grand score

    def mesure_camera2(self):
        # A BRANCHER : image caméra 2, segmentation de la face coupée, surface + grand et petit diamètre.
        raise NotImplementedError("mesure_camera2 : brancher le programme de l'oblong")
