# -*- coding: utf-8 -*-
"""
simulateur_rpi.py : une fausse Raspberry Pi qui répond comme le protocole v1, pour essayer sans la machine.

    python simulateur_rpi.py              écoute sur 127.0.0.1:5005 (à lancer seul)
    python main.py --simulateur           le lance automatiquement dans le même processus

Ce qui est simulé : HELLO, PING/PONG, ordres 0 à 10, un ordre à la fois (E04), refus avant ACK
(E05, E03, E10, E11, E13, E14), ARRET (E23), liaison perdue (E24), ordre renvoyé (§ 6.3),
événements PROGRESSION toutes les 0,5 s. Les mouvements sont accélérés (pas les vraies vitesses).
Ce n'est PAS le programme de Julien : c'est seulement un banc d'essai pour le programme PC.
"""

import json
import socket
import threading
import time
from datetime import datetime

COURSE_MM = 380.2                      # course simulée
VITESSE_MM_S = 40.0                    # vitesse simulée (bien plus rapide que la vraie machine)
VITESSE_DEG_S = 180.0
PERIODE_PROGRESSION_S = 0.5
DELAI_LIAISON_S = 3.0                  # E24 si rien du PC pendant 3 s


def heure():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class RPiSimulee:
    def __init__(self):
        self.verrou = threading.RLock()
        self.etat = {"mode": "PRET", "puissance": None, "origine_faite": False, "position_mm": 150.0,
                     "position_douteuse": True, "course_mm": None, "angle_deg": 0.0, "mandrin": "desserre",
                     "lame": "haute", "capteurs": {"fdc_origine": False, "fdc_fin": False, "intermediaire": False},
                     "ordre_en_cours": None, "defauts": [], "heure_rpi": heure(), "heure_source": "pc"}
        self.reponses = {}             # (session, id) -> réponse finale enregistrée (§ 6.3)
        self.stop = threading.Event()  # ARRET demandé
        self.envoyer = None            # fonction d'envoi vers le PC connecté
        self.session = None

    def copie_etat(self):
        with self.verrou:
            self.etat["heure_rpi"] = heure()
            return json.loads(json.dumps(self.etat))

    # ------------------------------------------------------------------ réception d'un ordre
    def recevoir_ordre(self, msg):
        i, n, p = msg.get("id"), msg.get("ordre"), msg.get("params") or {}
        cle = (self.session, i)
        if cle in self.reponses:                                      # ordre renvoyé : pas refait
            self.envoyer(self.reponses[cle]); return
        with self.verrou:
            en_cours = self.etat["ordre_en_cours"] is not None
            if en_cours and n not in (0, 8):
                return self.refuser(i, n, "E04", "un ordre est en cours")
            if self.etat["mode"] == "DEFAUT" and n not in (0, 8, 9):
                return self.refuser(i, n, "E14", "défaut à acquitter : " + ", ".join(self.etat["defauts"]))
            if n not in range(11):
                return self.refuser(i, n, "E02", f"ordre {n} inconnu")
            if n == 2:
                if "position_mm" not in p:
                    return self.refuser(i, n, "E03", "position_mm manquant")
                if not self.etat["origine_faite"]:
                    return self.refuser(i, n, "E10", "origine à faire")
                if not 0.0 <= p["position_mm"] <= COURSE_MM:
                    return self.refuser(i, n, "E11", f"position {p['position_mm']} mm hors course (0 à {COURSE_MM} mm)")
            if n == 3:
                if not self.etat["origine_faite"]:
                    return self.refuser(i, n, "E10", "origine à faire")
                cible = self.etat["position_mm"] + p.get("distance_mm", 0.0)
                if not 0.0 <= cible <= COURSE_MM:
                    return self.refuser(i, n, "E11", f"position {cible:.1f} mm hors course (0 à {COURSE_MM} mm)")
            if n == 7 and self.etat["mandrin"] != "serre":
                return self.refuser(i, n, "E13", "coupe demandée mandrin desserré")
            if n == 8:                                                # ARRET : toujours accepté
                self.stop.set()
                self.envoyer({"type": "ACK", "id": i, "ordre": n, "params": {}, "duree_max_s": 1.0})
                self.finir(i, n, {}, time.time()); return
            if n == 0:
                self.envoyer({"type": "ACK", "id": i, "ordre": n, "params": {}, "duree_max_s": 1.0})
                self.finir(i, n, self.copie_etat(), time.time()); return
            p.setdefault("stabilisation_s", 0.1) if n in (2, 3, 4) else None
            self.etat["ordre_en_cours"] = {"id": i, "ordre": n, "debut": heure()}
            self.etat["mode"] = "OCCUPE"
        self.stop.clear()
        self.envoyer({"type": "ACK", "id": i, "ordre": n, "params": p, "duree_max_s": 60.0})
        threading.Thread(target=self.executer, args=(i, n, p), daemon=True).start()

    def refuser(self, i, n, code, texte):
        r = {"type": "ERR", "id": i, "ordre": n, "code": code, "texte": texte, "etat": self.copie_etat()}
        self.reponses[(self.session, i)] = r
        self.envoyer(r)

    def finir(self, i, n, resultat, debut):
        with self.verrou:
            if n != 0 and n != 8:
                self.etat["ordre_en_cours"] = None
                if self.etat["mode"] == "OCCUPE":
                    self.etat["mode"] = "PRET"
        r = {"type": "DONE", "id": i, "ordre": n, "debut": heure(), "fin": heure(),
             "duree_s": round(time.time() - debut, 2), "resultat": resultat, "etat": self.copie_etat()}
        self.reponses[(self.session, i)] = r
        self.envoyer(r)

    def echouer(self, i, n, code, texte):
        with self.verrou:
            self.etat["ordre_en_cours"] = None
            if self.etat["mode"] == "OCCUPE":
                self.etat["mode"] = "PRET"
        self.refuser(i, n, code, texte)

    # ------------------------------------------------------------------ exécution simulée
    def bouger(self, cle, cible, vitesse):
        """Déplace position_mm ou angle_deg vers cible ; False si ARRET."""
        t_prog = time.time()
        while True:
            if self.stop.is_set():
                return False
            with self.verrou:
                v = self.etat[cle]
                pas = vitesse * 0.02
                if abs(cible - v) <= pas:
                    self.etat[cle] = round(cible, 3); return True
                self.etat[cle] = v + pas if cible > v else v - pas
            if time.time() - t_prog >= PERIODE_PROGRESSION_S:
                t_prog = time.time()
                self.envoyer({"type": "EVT", "code": "PROGRESSION", "heure": heure(),
                              "detail": {cle: round(self.etat[cle], 3)}})
            time.sleep(0.02)

    def executer(self, i, n, p):
        debut = time.time()
        ok = True
        if n == 1:
            ok = self.bouger("position_mm", 0.0, VITESSE_MM_S)
            if ok:
                with self.verrou:
                    self.etat.update(origine_faite=True, position_douteuse=False, course_mm=COURSE_MM)
            res = {"position_mm": 0.0, "course_mm": COURSE_MM}
        elif n in (2, 3):
            cible = p["position_mm"] if n == 2 else self.etat["position_mm"] + p["distance_mm"]
            ok = self.bouger("position_mm", cible, VITESSE_MM_S)
            res = {"position_mm": round(cible, 3), "pas": int(cible * 1000)}
        elif n == 4:
            cible = self.etat["angle_deg"] + p["angle_deg"]
            ok = self.bouger("angle_deg", cible, VITESSE_DEG_S)
            res = {"angle_deg": round(cible, 3)}
        elif n in (5, 6):
            time.sleep(0.2)
            with self.verrou:
                self.etat["mandrin"] = "serre" if n == 5 else "desserre"
            res = {"mandrin": self.etat["mandrin"]}
        elif n == 7:
            with self.verrou:
                self.etat["lame"] = "basse"
            time.sleep(0.5)
            with self.verrou:
                self.etat["lame"] = "haute"
            res = {"lame": "haute"}
        elif n == 9:
            with self.verrou:
                self.etat.update(defauts=[], mode="PRET")
            res = {}
        elif n == 10:
            with self.verrou:
                self.etat["angle_deg"] = 0.0
            res = {"angle_deg": 0.0}
        else:
            res = {}
        if not ok:
            return self.echouer(i, n, "E23", "ordre interrompu par l'ordre 8")
        time.sleep(p.get("stabilisation_s", 0.0) if n in (2, 3, 4) else 0.0)
        self.finir(i, n, res, debut)

    def liaison_perdue(self):
        self.stop.set()
        with self.verrou:
            self.etat.update(mode="DEFAUT", ordre_en_cours=None)
            if "E24" not in self.etat["defauts"]:
                self.etat["defauts"].append("E24")


def servir_un_client(rpi, client):
    verrou_envoi = threading.Lock()
    vivant = {"dernier": time.time(), "ouvert": True, "hello": False}

    def envoyer(msg):
        with verrou_envoi:
            if vivant["ouvert"]:
                try:
                    client.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
                except OSError:
                    vivant["ouvert"] = False

    rpi.envoyer = envoyer

    def chien_de_garde():                                          # E24 si plus rien du PC pendant 3 s
        while vivant["ouvert"]:
            if vivant["hello"] and time.time() - vivant["dernier"] > DELAI_LIAISON_S:
                rpi.liaison_perdue()
                envoyer({"type": "EVT", "code": "DEFAUT", "heure": heure(),
                         "detail": {"code": "E24", "texte": "plus de message du PC depuis 3 s"},
                         "etat": rpi.copie_etat()})
                vivant["hello"] = False
            time.sleep(0.2)

    threading.Thread(target=chien_de_garde, daemon=True).start()
    try:
        for ligne in client.makefile("r", encoding="utf-8", newline="\n"):
            vivant["dernier"] = time.time()
            try:
                msg = json.loads(ligne)
            except json.JSONDecodeError:
                envoyer({"type": "ERR", "id": None, "code": "E01", "texte": "JSON invalide"}); continue
            t = msg.get("type")
            if t == "HELLO":
                if msg.get("version") != 1:
                    envoyer({"type": "ERR", "id": None, "code": "E06", "texte": "version différente"}); break
                rpi.session = msg.get("session")
                vivant["hello"] = True
                envoyer({"type": "HELLO", "version": 1, "heure_rpi": heure(), "etat": rpi.copie_etat()})
            elif t == "PING":
                envoyer({"type": "PONG", "heure_rpi": heure()})
            elif t == "ORDRE":
                if not vivant["hello"] and rpi.session is None:
                    envoyer({"type": "ERR", "id": msg.get("id"), "code": "E05", "texte": "HELLO d'abord"}); continue
                rpi.recevoir_ordre(msg)
    except OSError:
        pass
    vivant["ouvert"] = False
    client.close()


def ecouter(ip, port):
    rpi = RPiSimulee()                                             # l'état survit aux reconnexions, comme la vraie
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((ip, port))
    srv.listen(1)
    while True:
        client, _ = srv.accept()
        servir_un_client(rpi, client)                              # un seul client à la fois


def demarrer_en_fond(ip="127.0.0.1", port=5005):
    threading.Thread(target=ecouter, args=(ip, port), name="simulateur-rpi", daemon=True).start()
    time.sleep(0.2)                                                # laisse le serveur s'ouvrir


if __name__ == "__main__":
    print("RPi simulée sur 127.0.0.1:5005 (Ctrl+C pour quitter)")
    ecouter("127.0.0.1", 5005)
