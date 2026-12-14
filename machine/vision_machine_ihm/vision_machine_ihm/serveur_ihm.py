# -*- coding: utf-8 -*-
"""
serveur_ihm.py : la passerelle entre l'IHM C# (écran tactile) et le programme Python.

L'IHM ne parle JAMAIS à la RPi : elle envoie des appuis de boutons ici, et reçoit ce qu'elle doit afficher.
Liaison : TCP local 127.0.0.1:5010, un objet JSON par ligne (même format que le protocole RPi).

IHM -> Python :
  {"type": "BOUTON", "nom": "DEPART"}                 nom = DEPART, ARRET, ORIGINE, SERRER, DESSERRER,
  {"type": "BOUTON", "nom": "JOG_TRANSLATION", "valeur": 1.0}        ZERO_ROTATION, ACQUITTER,
  {"type": "BOUTON", "nom": "JOG_ROTATION", "valeur": -10.0}         JOG_TRANSLATION (mm), JOG_ROTATION (°)
  {"type": "DEMANDE_ETAT"}                            renvoie tout l'état d'un coup

Python -> IHM :
  {"type": "ETAT_RPI", "etat": {...}, "connecte": true}   état § 7 du protocole, à chaque changement
  {"type": "BOUTONS", "actifs": ["DEPART", ...]}            boutons à rendre cliquables (les autres grisés)
  {"type": "CYCLE", "etape": "rotation", "texte": "..."}    écran Production
  {"type": "RESULTAT", ...}                                 écran Résultats (caméra 1, caméra 2, catégories)
  {"type": "ERREUR", "source": "RPi", "code": "E11", "texte": "..."}   écran Défauts
  {"type": "EVT", ...}                                      événements RPi relayés tels quels
"""

import json                       # messages JSON par ligne
import queue                      # file des messages à envoyer à l'IHM
import socket                     # serveur TCP local
import threading                  # fils d'écoute, de lecture, d'envoi et des commandes manuelles

import config                     # port IHM, positions, bornes des déplacements manuels
from client_rpi import ErreurRPi, ErreurLiaison

TOUS_LES_BOUTONS = ["DEPART", "ARRET", "ORIGINE", "SERRER", "DESSERRER", "ZERO_ROTATION",
                    "ACQUITTER", "JOG_TRANSLATION", "JOG_ROTATION"]


class ServeurIHM:
    def __init__(self, rpi, journal=print):
        self.rpi = rpi                                     # ClientRPi partagé (une seule connexion RPi)
        self.cycle = None                                  # renseigné par main.py après création du cycle
        self.journal = journal                             # fonction d'écriture du journal
        self._sortie = queue.Queue()                       # messages vers l'IHM
        self._client = None                                # socket de l'IHM connectée
        self._verrou_client = threading.Lock()
        self._manuel = threading.Lock()                    # une seule commande manuelle à la fois
        self.rpi.abonner(self._sur_etat_rpi)               # chaque nouvel état RPi part vers l'IHM

    # ------------------------------------------------------------------ démarrage
    def demarrer(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((config.IHM_IP, config.IHM_PORT))         # local uniquement : rien n'arrive du réseau
        srv.listen(1)
        threading.Thread(target=self._boucle_accepter, args=(srv,), name="ihm-accept", daemon=True).start()
        threading.Thread(target=self._boucle_envoi, name="ihm-envoi", daemon=True).start()
        self.journal(f"Serveur IHM : écoute sur {config.IHM_IP}:{config.IHM_PORT}")

    def _boucle_accepter(self, srv):
        while True:
            client, adresse = srv.accept()                 # une IHM se connecte
            with self._verrou_client:
                if self._client is not None:               # IHM relancée : l'ancienne connexion est remplacée
                    try:
                        self._client.close()
                    except OSError:
                        pass
                self._client = client
            self.journal(f"IHM connectée depuis {adresse}")
            threading.Thread(target=self._boucle_lecture, args=(client,), name="ihm-lecture",
                             daemon=True).start()
            self._tout_envoyer()                           # l'IHM affiche l'état réel dès sa connexion

    # ------------------------------------------------------------------ envoi vers l'IHM
    def publier(self, type_msg, donnees=None):
        """Appelé par le cycle et par ce module : met un message dans la file d'envoi."""
        msg = {"type": type_msg}
        msg.update(donnees or {})
        self._sortie.put(msg)
        if type_msg == "CYCLE":                            # un changement d'étape change les boutons actifs
            self._sortie.put({"type": "BOUTONS", "actifs": self.boutons_actifs()})

    def _boucle_envoi(self):
        while True:
            msg = self._sortie.get()                       # attend le prochain message
            ligne = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
            with self._verrou_client:
                client = self._client
            if client is None:
                continue                                   # pas d'IHM : le message est perdu (l'état sera renvoyé à la connexion)
            try:
                client.sendall(ligne)
            except OSError:
                with self._verrou_client:
                    if self._client is client:
                        self._client = None                # IHM partie : le programme continue (PING RPi inchangés)

    def _tout_envoyer(self):
        self._sortie.put({"type": "ETAT_RPI", "etat": self.rpi.etat, "connecte": self.rpi.connecte})
        self._sortie.put({"type": "BOUTONS", "actifs": self.boutons_actifs()})
        if self.cycle is not None:
            self._sortie.put({"type": "CYCLE", "etape": self.cycle.etape, "texte": ""})

    def _sur_etat_rpi(self, etat, msg):
        """Appelé par le fil de lecture RPi : ne doit jamais bloquer."""
        if msg.get("type") == "EVT":
            self._sortie.put(msg)                          # relaie l'événement brut (PROGRESSION, CAPTEUR...)
            if msg.get("code") in ("DEFAUT", "PUISSANCE"):
                d = msg.get("detail", {})
                self._sortie.put({"type": "ERREUR", "source": "RPi",
                                  "code": d.get("code", msg["code"]), "texte": d.get("texte", str(d))})
        self._sortie.put({"type": "ETAT_RPI", "etat": etat, "connecte": self.rpi.connecte})
        self._sortie.put({"type": "BOUTONS", "actifs": self.boutons_actifs()})

    # ------------------------------------------------------------------ boutons
    def boutons_actifs(self):
        """Règles de l'IHM : quels boutons sont cliquables maintenant."""
        if not self.rpi.connecte:
            return []                                      # RPi absente : tout est grisé
        e = self.rpi.etat
        mode = e.get("mode")
        cycle = self.cycle is not None and self.cycle.en_cours()
        actifs = ["ARRET"]                                 # ARRÊT est toujours actif
        if mode == "DEFAUT":
            return actifs + ["ACQUITTER"]
        if cycle or mode != "PRET":
            return actifs                                  # pendant un cycle : seulement ARRÊT
        actifs += ["ORIGINE", "SERRER", "DESSERRER", "ZERO_ROTATION", "JOG_ROTATION"]
        if e.get("origine_faite"):
            actifs += ["DEPART", "JOG_TRANSLATION"]
        return actifs

    def _boucle_lecture(self, client):
        fichier = client.makefile("r", encoding="utf-8", newline="\n")
        try:
            for ligne in fichier:
                try:
                    msg = json.loads(ligne)
                except json.JSONDecodeError:
                    continue
                if msg.get("type") == "BOUTON":
                    self._bouton(msg.get("nom"), msg.get("valeur"))
                elif msg.get("type") == "DEMANDE_ETAT":
                    self._tout_envoyer()
        except OSError:
            pass
        self.journal("IHM déconnectée")

    def _bouton(self, nom, valeur):
        self.journal(f"IHM : bouton {nom} {'' if valeur is None else valeur}")
        if nom == "ARRET":                                 # priorité absolue, même pendant un ordre (§ 6.1)
            if self.cycle is not None:
                self.cycle.arreter()
            threading.Thread(target=self._executer, args=(self.rpi.arret, "ARRET"), daemon=True).start()
            return
        if nom not in self.boutons_actifs():
            self.publier("ERREUR", {"source": "IHM", "code": "BOUTON",
                                    "texte": f"{nom} n'est pas possible maintenant"})
            return
        if nom == "DEPART":
            self.cycle.demarrer()
            return
        actions = {                                        # bouton -> fonction du client RPi
            "ORIGINE": self._origine,
            "SERRER": self.rpi.mandrin_serrer,
            "DESSERRER": self.rpi.mandrin_desserrer,
            "ZERO_ROTATION": self.rpi.zero_rotation,
            "ACQUITTER": self.rpi.acquitter,
            "JOG_TRANSLATION": lambda: self.rpi.translation_rel(self._borner(valeur, config.JOG_MAX_MM)),
            "JOG_ROTATION": lambda: self.rpi.rotation_rel(self._borner(valeur, config.JOG_MAX_DEG)),
        }
        if nom in actions:
            threading.Thread(target=self._manuel_unique, args=(actions[nom], nom), daemon=True).start()

    def _origine(self):
        self.rpi.origine()                                 # ordre 1
        self.rpi.translation_abs(config.POS_CHARGEMENT_MM) # puis position de chargement, prête pour une branche

    @staticmethod
    def _borner(valeur, maxi):
        v = float(valeur or 0.0)
        return max(-maxi, min(maxi, v))                    # jamais plus que le pas manuel autorisé

    def _manuel_unique(self, action, nom):
        if not self._manuel.acquire(blocking=False):       # une commande manuelle déjà en cours
            self.publier("ERREUR", {"source": "IHM", "code": "OCCUPE", "texte": "Commande en cours, patientez"})
            return
        try:
            self._executer(action, nom)
        finally:
            self._manuel.release()

    def _executer(self, action, nom):
        try:
            action()
        except ErreurRPi as e:
            self.publier("ERREUR", {"source": "RPi", "code": e.code, "texte": e.texte})
        except ErreurLiaison as e:
            self.publier("ERREUR", {"source": "liaison", "code": "LIAISON", "texte": str(e)})
        self._sortie.put({"type": "BOUTONS", "actifs": self.boutons_actifs()})
