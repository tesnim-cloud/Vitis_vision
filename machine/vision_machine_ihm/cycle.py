# -*- coding: utf-8 -*-
"""
cycle.py : le cycle d'une branche, dans SON PROPRE FIL (jamais celui de l'IHM ni des caméras).

Le cycle est écrit comme une suite d'étapes lisibles. Chaque appel au client RPi est bloquant :
il revient quand la RPi a répondu DONE (branche immobile) ou lève ErreurRPi / ErreurLiaison.

Ordres envoyés (protocole v1 § 5) :
  [1 ORIGINE si pas faite] -> 5 SERRER -> 10 ZERO_ROTATION -> 2 vers caméra 1 -> 3 corrections
  -> 4 x N analyse en rotation -> 4 meilleur angle -> 2 vers la lame -> 7 COUPE
  -> 2 vers caméra 2 -> 2 vers chargement -> 6 DESSERRER
"""

import threading                                   # le cycle tourne dans un fil à part
import time                                        # durée du cycle

import config                                      # positions, pas de rotation, tolérances
from client_rpi import ErreurRPi, ErreurLiaison    # erreurs qui arrêtent le cycle


class CycleArrete(Exception):
    """L'opérateur a appuyé sur ARRÊT entre deux ordres."""


class Cycle:
    def __init__(self, rpi, vision, publier):
        self.rpi = rpi                             # ClientRPi (seule liaison vers la RPi)
        self.vision = vision                       # VisionSimulee ou VisionReelle
        self.publier = publier                     # publier(type, donnees) -> envoyé à l'IHM
        self._fil = None                           # fil du cycle en cours
        self._stop = threading.Event()             # levé par ARRÊT
        self.etape = "attente"                     # nom de l'étape affichée sur l'écran Production
        self.nb_branches = 0                       # compteur de la session

    # ------------------------------------------------------------------ commande
    def en_cours(self):
        return self._fil is not None and self._fil.is_alive()

    def demarrer(self):
        """Lance une branche. Renvoie False si un cycle tourne déjà."""
        if self.en_cours():
            return False
        self._stop.clear()
        self._fil = threading.Thread(target=self._executer, name="cycle", daemon=True)
        self._fil.start()
        return True

    def arreter(self):
        """Demande l'arrêt : l'ordre en cours est stoppé par l'ordre 8 (envoyé par le serveur IHM)."""
        self._stop.set()

    # ------------------------------------------------------------------ déroulement
    def _etape(self, nom, texte):
        """Change d'étape, prévient l'IHM, et s'arrête si ARRÊT a été demandé."""
        if self._stop.is_set():
            raise CycleArrete()
        self.etape = nom
        self.publier("CYCLE", {"etape": nom, "texte": texte})

    def _executer(self):
        debut = time.monotonic()
        try:
            resultat = self._une_branche()                         # tout le cycle
            self.nb_branches += 1
            resultat["duree_s"] = round(time.monotonic() - debut, 1)
            resultat["nb_branches"] = self.nb_branches
            self.publier("RESULTAT", resultat)                     # écran Résultats
            self.etape = "attente"
            self.publier("CYCLE", {"etape": "fin", "texte": "Branche terminée"})
        except CycleArrete:
            self.etape = "arrete"
            self.publier("CYCLE", {"etape": "arrete", "texte": "Cycle arrêté par l'opérateur"})
        except ErreurRPi as e:                                     # refus ou échec côté RPi
            if e.code == "E23":                                    # E23 = ordre interrompu par ARRÊT (ordre 8)
                self.etape = "arrete"
                self.publier("CYCLE", {"etape": "arrete", "texte": "Cycle arrêté par l'opérateur"})
                return
            self.etape = "erreur"
            self.publier("ERREUR", {"source": "RPi", "code": e.code, "texte": e.texte})
            self.publier("CYCLE", {"etape": "erreur", "texte": f"Cycle interrompu ({e.code})"})
        except ErreurLiaison as e:                                 # câble, RPi éteinte, délai dépassé
            self.etape = "erreur"
            self.publier("ERREUR", {"source": "liaison", "code": "LIAISON", "texte": str(e)})
            self.publier("CYCLE", {"etape": "erreur", "texte": "Liaison RPi perdue"})
        except Exception as e:                                     # erreur de vision ou de programme
            self.etape = "erreur"
            self.publier("ERREUR", {"source": "PC", "code": "PC", "texte": f"{type(e).__name__} : {e}"})
            self.publier("CYCLE", {"etape": "erreur", "texte": "Erreur du programme PC"})

    def _une_branche(self):
        rpi, vision = self.rpi, self.vision

        # 0. Origine : obligatoire avant toute translation absolue (§ 6.6)
        if not rpi.etat.get("origine_faite", False):
            self._etape("origine", "Prise d'origine")
            rpi.origine()

        # 1. Serrer la branche posée par l'opérateur
        self._etape("serrage", "Serrage du mandrin")
        rpi.mandrin_serrer()

        # 2. Angle de départ = 0 (pas d'angle absolu, § 9)
        rpi.zero_rotation()

        # 3. Amener le nœud sous la caméra 1, puis corriger avec la vision
        self._etape("camera1", "Placement sous la caméra 1")
        position = rpi.translation_abs(config.POS_CAMERA1_MM,
                                       stabilisation_s=config.STABILISATION_S)["position_mm"]
        mesure1 = vision.mesure_camera1()
        for _ in range(config.NB_MAX_CORRECTIONS):
            ecart = mesure1["ecart_noeud_mm"]
            if abs(ecart) <= config.TOLERANCE_CENTRAGE_MM:
                break                                              # nœud centré
            self._etape("centrage", f"Correction de {ecart:+.2f} mm")
            # [BANC] signe à vérifier : on suppose qu'avancer de +d déplace la branche de +d dans l'image
            position = rpi.translation_rel(-ecart, stabilisation_s=config.STABILISATION_S)["position_mm"]
            mesure1 = vision.mesure_camera1()

        # 4. Analyse en rotation : une image à 0°, puis une après chaque pas (images après DONE)
        self._etape("rotation", "Analyse en rotation")
        mesures = [vision.mesure_rotation(0.0)]
        angle = 0.0
        for i in range(config.NB_PAS_ROTATION):
            self._etape("rotation", f"Rotation {i + 1}/{config.NB_PAS_ROTATION}")
            angle = rpi.rotation_rel(config.PAS_ROTATION_DEG,
                                     stabilisation_s=config.STABILISATION_S)["angle_deg"]
            mesures.append(vision.mesure_rotation(angle))

        # 5. Présenter le meilleur angle à la lame
        meilleur = vision.meilleur_angle(mesures)
        self._etape("meilleur_angle", f"Meilleur angle : {meilleur:.0f}°")
        if abs(meilleur - angle) > 1e-6:
            rpi.rotation_rel(meilleur - angle, stabilisation_s=config.STABILISATION_S)

        # 6. Aller à la lame : le point de coupe (mesuré caméra 1) passe de l'axe caméra 1 à la lame
        # [BANC] signes à vérifier avec DECALAGE_CAM1_LAME_MM mesuré au banc
        pos_coupe = position - mesure1["point_coupe_mm"] + config.DECALAGE_CAM1_LAME_MM
        self._etape("vers_lame", f"Vers la lame ({pos_coupe:.2f} mm)")
        rpi.translation_abs(pos_coupe, stabilisation_s=config.STABILISATION_S)

        # 7. Coupe (la RPi refuse si le mandrin n'est pas serré : E13)
        self._etape("coupe", "Coupe")
        rpi.coupe()

        # 8. Face coupée devant la caméra 2
        self._etape("camera2", "Mesure de la face coupée")
        rpi.translation_abs(pos_coupe + config.DECALAGE_LAME_CAM2_MM,
                            stabilisation_s=config.STABILISATION_S)
        mesure2 = vision.mesure_camera2()

        # 9. Retour au chargement et libération
        self._etape("retour", "Retour au chargement")
        rpi.translation_abs(config.POS_CHARGEMENT_MM)
        rpi.mandrin_desserrer()

        return {                                                   # envoyé à l'écran Résultats
            "camera1": mesure1,
            "camera2": mesure2,
            "categorie1": mesure1.get("categorie"),
            "categorie2": mesure2.get("categorie"),
            "meme_categorie": mesure1.get("categorie") == mesure2.get("categorie"),
            "meilleur_angle_deg": meilleur,
            "position_coupe_mm": round(pos_coupe, 3),
        }
