# -*- coding: utf-8 -*-
"""
parametres.py — LES PARAMÈTRES RÉGLABLES DE LA MACHINE (page MAINTENANCE de l'IHM), ENREGISTRÉS dans parametres.json.

    • chaque paramètre = un réglage de la caméra 1, de la caméra 2 ou des catégories (définis dans vitis_vision.py,
      fonction definir_parametres) : nom affiché, unité, bornes, pas, et 2 fonctions lire() / ecrire() qui
      changent la VRAIE valeur utilisée par la vision ;
    • un changement fait dans l'IHM est appliqué TOUT DE SUITE (l'opérateur le voit à l'image suivante) ;
    • « ENREGISTRER » écrit parametres.json ; au LANCEMENT suivant, ces valeurs sont relues et appliquées :
      elles ne changent plus tant qu'on ne les modifie pas (même si on relance 10 fois) ;
    • « VALEURS D'ORIGINE » remet les valeurs écrites dans le code (puis ENREGISTRER pour les garder).

Commandes reçues de l'IHM (serveur_ihm.py) :  ("P", cle, valeur)  ·  ("S",) enregistrer  ·  ("D",) valeurs d'origine.
"""
import json
import math
import os
import time


class Param:
    """
    Un paramètre réglable.
        cle    : nom unique (dans parametres.json et dans l'IHM) ;  groupe : "cam1", "cam2" ou "cat" ;
        nom    : texte affiché ;  unite : texte affiché après la valeur ;
        mini, maxi, pas : bornes et pas des boutons − / + (paramètre numérique) ;
        choix  : liste de valeurs possibles (paramètre à choix : le bouton passe à la valeur suivante) ;
        lire() : renvoie la valeur actuelle ;  ecrire(v) : applique la valeur à la vision ;
        aide   : une phrase d'explication (affichée sous le nom dans l'IHM).
    """
    def __init__(self, cle, groupe, nom, lire, ecrire, unite="", mini=None, maxi=None, pas=None, choix=None,
                 dec=None, aide=""):
        self.cle, self.groupe, self.nom, self.unite, self.aide = cle, groupe, nom, unite, aide
        self.lire, self.ecrire = lire, ecrire
        self.mini, self.maxi, self.pas, self.choix = mini, maxi, pas, choix
        self.dec = dec if dec is not None else (0 if pas is None or float(pas).is_integer() else
                                                max(0, -int(math.floor(math.log10(float(pas))))))

    def valide(self, v):
        """Valeur reçue → valeur permise (bornée, arrondie au pas ; ou un des choix). None si impossible."""
        if self.choix is not None:
            for c in self.choix:                                     # comparaison en texte : "1" == 1, "gauche"…
                if str(c) == str(v):
                    return c
            return None
        try:
            x = float(str(v).replace(",", "."))
        except ValueError:
            return None
        if not math.isfinite(x):
            return None
        if self.pas:
            x = round(round(x / self.pas) * self.pas, 6)              # sur la grille du pas (pas d'erreurs de virgule)
        if self.mini is not None:
            x = max(self.mini, x)
        if self.maxi is not None:
            x = min(self.maxi, x)
        return int(x) if (self.pas and float(self.pas).is_integer() and float(x).is_integer()) else x


class Parametres:
    """Tous les paramètres + le fichier parametres.json (lecture au lancement, écriture sur ENREGISTRER)."""

    def __init__(self, fichier, liste):
        self.fichier, self.liste = fichier, list(liste)
        self.par_cle = {p.cle: p for p in self.liste}
        self.origine = {p.cle: p.lire() for p in self.liste}         # valeurs du CODE (bouton « valeurs d'origine »)
        self.enregistre = dict(self.origine)                          # valeurs du fichier (ou du code s'il n'existe pas)
        self.message = ""
        if os.path.exists(fichier):                                   # valeurs ENREGISTRÉES → appliquées tout de suite
            try:
                d = json.load(open(fichier, encoding="utf-8")).get("valeurs", {})
                n = 0
                for cle, v in d.items():
                    if cle in self.par_cle and self.regler(cle, v, dire=False):
                        n += 1
                self.enregistre = {p.cle: p.lire() for p in self.liste}
                print(f"Paramètres : {n} valeur(s) relue(s) dans {os.path.basename(fichier)}")
            except (OSError, ValueError) as e:
                print("!! parametres.json illisible (valeurs du code utilisées) :", e)
        else:
            print(f"Paramètres : valeurs du code ({os.path.basename(fichier)} sera créé au 1er ENREGISTRER)")

    def regler(self, cle, v, dire=True):
        """Applique une valeur (tout de suite). Renvoie True si elle a été acceptée."""
        p = self.par_cle.get(cle)
        if p is None:
            return False
        x = p.valide(v)
        if x is None:
            return False
        try:
            p.ecrire(x)
        except Exception as e:                                        # un réglage raté n'arrête jamais la machine
            self.message = f"{p.nom} : réglage impossible ({e})"
            return False
        if dire:
            self.message = f"{p.nom} = {x} {p.unite} (pas encore enregistré)".strip()
            print("Paramètre :", self.message)
        return True

    def enregistrer(self):
        """Écrit TOUTES les valeurs actuelles dans parametres.json (relu au prochain lancement)."""
        vals = {p.cle: p.lire() for p in self.liste}
        tmp = self.fichier + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:                  # fichier temporaire puis renommage :
            json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "valeurs": vals}, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.fichier)                                 # jamais de fichier à moitié écrit
        self.enregistre = vals
        self.message = f"ENREGISTRÉ ({time.strftime('%H:%M:%S')}) : gardé au prochain lancement"
        print("Paramètres enregistrés →", self.fichier)

    def valeurs_origine(self):
        """Remet les valeurs du code (à ENREGISTRER ensuite pour les garder)."""
        for cle, v in self.origine.items():
            self.regler(cle, v, dire=False)
        self.message = "Valeurs d'origine remises (pas encore enregistré)"

    def traiter(self, cmd):
        """Une commande de l'IHM : ("P", cle, valeur), ("S",) ou ("D",)."""
        if not cmd:
            return
        if cmd[0] == "P" and len(cmd) == 3:
            if not self.regler(cmd[1], cmd[2]):
                self.message = self.message or f"valeur refusée : {cmd[1]} = {cmd[2]}"
        elif cmd[0] == "S":
            try:
                self.enregistrer()
            except OSError as e:
                self.message = f"ENREGISTREMENT RATÉ : {e}"
        elif cmd[0] == "D":
            self.valeurs_origine()

    def etat_ihm(self):
        """Pour l'IHM (clé « parametres ») : la liste avec les valeurs actuelles + ce qui n'est pas enregistré."""
        liste, modifie = [], False
        for p in self.liste:
            v = p.lire()
            pas_enr = v != self.enregistre.get(p.cle)
            modifie |= pas_enr
            liste.append({"cle": p.cle, "groupe": p.groupe, "nom": p.nom, "unite": p.unite, "aide": p.aide,
                          "valeur": v, "mini": p.mini, "maxi": p.maxi, "pas": p.pas, "dec": p.dec,
                          "choix": p.choix, "modifie": pas_enr})
        return {"liste": liste, "modifie": modifie, "message": self.message,
                "fichier": os.path.basename(self.fichier)}
