# -*- coding: utf-8 -*-
"""
essai_02_entrees_sorties.py : identification guidée « qui est qui » (capteurs, relais, drivers).

Faisable par une personne seule (Tesnim, 14/12/2026). Lancement sans argument
(Geany : F5). Option --simulation pour vérifier le déroulé sur un PC.
Le câblage est inconnu (Julien, 14/12) : l'essai ne suppose rien, il balaie toutes
les entrées câblées du PCB, tous les relais et les deux drivers.
Parties, au menu :
  1. Entrées : on actionne chaque galet à la main ; l'essai trouve le bit et le
     type de contact (NO / NF). Idem pour le contact de l'AU s'il est câblé.
     Une identification ratée se refait sans quitter.
  2. Relais : chaque relais est activé 1 s, un par un ; on dit ce qui a bougé.
  3. Drivers : chaque driver fait 1/8 de tour lentement puis revient ; on dit
     quel moteur a tourné. AUCUNE translation longue (pas de butée mécanique).
     Si rien ne tourne : test de maintien (ENA) pour séparer « PUL » et « ENA ».
  5. Entrées en direct : affiche chaque changement d'entrée (nom du bit), pour
     retrouver un capteur inconnu en l'actionnant.
À la fin : les lignes à reporter dans vitis_rpi/config.py (jamais écrites
automatiquement). Arrêt : q + Entrée. Toute sortie remet le PCB en état sûr.
"""

from __future__ import annotations

import sys
import time

import commun_essais as ce

from vitis_rpi import config as cfg
from vitis_rpi.materiel import autre_programme_actif, bit_de, creer_materiel

PORTS = {"A": 0, "B": 1}
RELAIS_CABLES = range(2, 8)              # 0x24 GPA2..GPA7 (V3 l. 151-152)
VITESSE_DRIVER_PAS_S = 200.0             # lent : 1/8 de tour en ~1 à 4 s selon le micropas
LARGEUR_IMPULSION_S = 50e-6              # V3 l. 284-285
ATTENTE_DIR_S = 0.005                    # V3 l. 281


def lire_entrees(m) -> dict[tuple[int, str, int], int]:
    """Niveau de chaque entrée câblée du PCB (ENTREES_CABLEES de config.py)."""
    niveaux = {}
    cache = {}
    for (adresse, port), bits in cfg.ENTREES_CABLEES.items():
        if adresse not in cache:
            cache[adresse] = m.lire_ports(adresse)
        octet = cache[adresse][PORTS[port]]
        for bit in bits:
            niveaux[(adresse, port, bit)] = bit_de(octet, bit)
    return niveaux


def nom_entree(cle) -> str:
    adresse, port, bit = cle
    return f"0x{adresse:02X} GP{port}{bit}"


def identifier_un_contact(m, rapport: ce.Rapport, libelle: str, consigne: str):
    """Repos, puis actionné : renvoie (clé, contact) ou None."""
    ce.info(f"{libelle} : laisser AU REPOS (galet non touché).")
    ce.demander("Entrée quand c'est au repos", "")
    repos = lire_entrees(m)
    ce.info(consigne)
    ce.demander("Entrée en le MAINTENANT actionné", "")
    actionne = lire_entrees(m)
    changes = [c for c in repos if repos[c] != actionne[c]]
    if len(changes) != 1:
        rapport.mesure(False, f"{libelle} : {len(changes)} entrée(s) ont changé "
                              f"({', '.join(nom_entree(c) for c in changes) or 'aucune'}) ; attendu 1")
        return None
    cle = changes[0]
    # Pull-up : repos à 1 puis 0 = contact qui se FERME à l'appui = NO.
    contact = "NO" if repos[cle] == 1 and actionne[cle] == 0 else "NF"
    ce.demander("Relâcher, puis Entrée", "")
    relache = lire_entrees(m)
    if relache[cle] != repos[cle]:
        rapport.mesure(False, f"{libelle} : {nom_entree(cle)} ne revient pas au repos (contact collé ?)")
        return None
    rapport.mesure(True, f"{libelle} : {nom_entree(cle)}, contact {contact} "
                         f"(repos = {repos[cle]}, actionné = {actionne[cle]})")
    return cle, contact


def partie_entrees(m, rapport: ce.Rapport) -> None:
    ce.etape("1. ENTRÉES : identification des galets")
    ce.info("Aucun moteur ne tourne pendant cette partie.")
    trouves = {}
    for nom, libelle, consigne in (
            (cfg.CAPTEUR_ORIGINE, "Galet d'ORIGINE", "Actionner à la main le galet côté ORIGINE (le 0 de la course)."),
            (cfg.CAPTEUR_FIN, "Galet de FIN", "Actionner à la main le galet à l'AUTRE bout de la course."),
            (cfg.CAPTEUR_INTERMEDIAIRE, "Capteur INTERMÉDIAIRE", "Actionner à la main le capteur du milieu.")):
        while True:
            res = identifier_un_contact(m, rapport, libelle, consigne)
            if res and any(res[0] == c for c, _ in trouves.values()):
                deja = next(n for n, (c, _) in trouves.items() if c == res[0])
                rapport.mesure(False, f"{libelle} : même entrée que {deja} ({nom_entree(res[0])})")
                res = None
            if res:
                trouves[nom] = res
                break
            ce.info("Pistes : fil débranché, galet pas assez enfoncé, deux galets touchés à la fois.")
            if not ce.oui_non(f"Refaire l'identification : {libelle} ?", "o"):
                break
    if len(trouves) == 3 and len({c for c, _ in trouves.values()}) == 3:
        lignes = ", ".join(f'{n!r}: {{"mcp": 0x{c[0]:02X}, "port": "{c[1]}", "bit": {c[2]}, "contact": "{k}"}}'
                           for n, (c, k) in trouves.items())
        rapport.proposer_config(f"CAPTEURS_TRANSLATION = {{{lignes}}}")
    elif trouves:
        rapport.mesure(False, "identification incomplète ou deux capteurs sur la même entrée : refaire")
    if ce.oui_non("Le contact auxiliaire de l'AU (KM1) est-il câblé ?"):
        ce.info("Puissance PRÉSENTE (AU déverrouillé) au départ. L'appui sur l'AU sert d'« actionné ».")
        res = identifier_un_contact(m, rapport, "Contact de l'AU", "Appuyer sur l'AU (puissance coupée).")
        if res:
            (adr, port, bit), contact = res
            # « Actionné » = AU appuyé = KM1 retombé. KM1_CONTACT décrit le contact quand KM1 est collé.
            km1 = "NF" if contact == "NO" else "NO"
            rapport.proposer_config("KM1_CONTACT_PRESENT = True")
            rapport.proposer_config(f'KM1_ENTREE = {{"mcp": 0x{adr:02X}, "port": "{port}", "bit": {bit}}}')
            rapport.proposer_config(f'KM1_CONTACT = "{km1}"   # vu par essai_02 : à relire')
    else:
        rapport.mesure(None, "contact de l'AU non câblé : la RPi ne verra pas l'AU")


def partie_relais(m, rapport: ce.Rapport) -> None:
    ce.etape("2. RELAIS : identification des électrovannes")
    ce.info("DANGER : la LAME peut descendre. Mains et objets HORS de la zone de coupe.")
    ce.info("Air comprimé branché et 24 V présent (AU déverrouillé), sinon rien ne bougera.")
    if not ce.taper_mot("Zone dégagée ?", "RELAIS"):
        rapport.mesure(None, "partie relais non faite")
        return
    trouves = {}
    doublon = False
    for bit in RELAIS_CABLES:
        if not ce.oui_non(f"Activer le relais 0x24 GPA{bit} pendant 1 s ?", "o"):
            continue
        while True:
            m.ecrire_relais(bit, 1)
            time.sleep(1.0)
            m.ecrire_relais(bit, 0)
            r = ce.demander("Qu'est-ce qui a bougé ? m = mandrin, c = coupe (lame), r = rien, a = autre, "
                            "? = pas vu, refaire").lower()
            if r != "?":
                break
        texte = {"m": "MANDRIN", "c": "COUPE", "r": "rien", "a": "autre"}.get(r, r)
        rapport.mesure(None, f"relais GPA{bit} : {texte}")
        ev = {"m": cfg.EV_MANDRIN, "c": cfg.EV_COUPE}.get(r)
        if ev and ev in trouves:
            rapport.mesure(False, f"{ev} déjà vu sur GPA{trouves[ev]} : deux relais pour la même EV ?")
            doublon = True
        elif ev:
            trouves[ev] = bit
    if not trouves:
        ce.info("Rien n'a bougé : air comprimé ? 24 V (AU déverrouillé, KM1 collé) ? "
                "LED du relais allumée ? EV sur les relais GPIO 16 / 20 (non gérés) ?")
    if len(trouves) == 2 and not doublon:
        rapport.proposer_config(f"EV_BIT = {{{cfg.EV_MANDRIN!r}: {trouves[cfg.EV_MANDRIN]}, "
                                f"{cfg.EV_COUPE!r}: {trouves[cfg.EV_COUPE]}}}")
        if ce.oui_non("Relais activé = mandrin SERRÉ et lame BASSE (comme la V3) ?", "o"):
            rapport.mesure(True, "sens des EV comme la V3 (bit 1 = serré / lame basse)")
        else:
            rapport.mesure(False, "sens des EV inversé : à signaler à Julien (le code suppose bit 0 = sûr)")
    else:
        rapport.mesure(False, "mandrin et coupe pas tous les deux trouvés")


def tourner(m, driver: int, pas: int, niveau_dir: int, arret_s: float) -> None:
    m.ecrire_dir(driver, niveau_dir)
    time.sleep(ATTENTE_DIR_S)
    for _ in range(pas):
        m.ecrire_pul(driver, 1)
        time.sleep(LARGEUR_IMPULSION_S)
        m.ecrire_pul(driver, 0)            # pas pris sur le front descendant
        time.sleep(arret_s)


def test_maintien(m, driver: int, rapport: ce.Rapport) -> None:
    """Moteur qui ne tourne pas : ENA seul (maintien) pour séparer une panne de PUL / DIR
    d'une panne d'ENA, du 48 V ou du câble moteur."""
    if not ce.oui_non(f"Test de maintien du driver {driver} (ENA seul, aucun pas) ?", "o"):
        return
    m.liberer_tous()
    ce.info("Moteurs LIBRES : essayer de tourner les arbres à la main (doux).")
    ce.demander("Entrée pour EXCITER le driver", "")
    m.ecrire_ena(driver, excite=True)
    r = ce.demander("Un moteur est-il devenu DUR à tourner ? t = translation, r = rotation, n = aucun").lower()
    m.liberer_tous()
    if r in ("t", "r"):
        rapport.mesure(None, f"driver {driver} : ENA agit sur la {'TRANSLATION' if r == 't' else 'ROTATION'} "
                             "mais pas de pas : câble PUL / DIR, ou micropas très fin ?")
    else:
        rapport.mesure(False, f"driver {driver} : aucun maintien : 48 V (AU, KM1, QF), câble moteur, "
                              "ENA, LED du driver (rouge = défaut) ?")


def entrees_en_direct(m, duree_s: float) -> None:
    """Affiche chaque changement d'entrée, avec le nom du bit (capteur inconnu à retrouver)."""
    ce.info(f"Pendant {duree_s:g} s : actionner les capteurs un par un. Chaque changement s'affiche.")
    precedent = lire_entrees(m)
    ce.info("Repos : " + " ".join(f"{nom_entree(c)}={v}" for c, v in precedent.items()))
    fin = time.monotonic() + duree_s
    while time.monotonic() < fin:
        niveaux = lire_entrees(m)
        for c, v in niveaux.items():
            if v != precedent[c]:
                ce.info(f"{time.strftime('%H:%M:%S')}  {nom_entree(c)} : {precedent[c]} -> {v}")
        precedent = niveaux
        time.sleep(0.05)
    ce.info("Fin de l'affichage.")


def partie_drivers(m, rapport: ce.Rapport) -> None:
    ce.etape("3. DRIVERS : quel driver porte quel moteur")
    ce.info("Chaque driver fait 1/8 de tour LENTEMENT puis revient. Sur la translation,")
    ce.info("cela fait moins d'un millimètre : placer quand même le chariot loin des deux galets.")
    ce.info("48 V présent (AU déverrouillé). Mains hors des parties mobiles.")
    if not ce.taper_mot("Chariot loin des galets et zone dégagée ?", "MOTEUR"):
        rapport.mesure(None, "partie drivers non faite")
        return
    ce.info(f"Réglage attendu des deux DM860H (14/12) : {cfg.PAS_PAR_TOUR[cfg.AXE_TRANSLATION]} pas/tr, 4,86 A.")
    trouves = {}
    for driver in sorted(cfg.DRIVERS_PCB):
        pas_tour = int(ce.nombre(f"Driver {driver} : pas par tour réglés par les DIP SW5-SW8",
                                 float(max(cfg.PAS_PAR_TOUR.values())), 200, 51200))
        pas = max(1, pas_tour // 8)
        if not ce.oui_non(f"Faire tourner le driver {driver} de 1/8 de tour ({pas} pas) ?", "o"):
            continue
        while True:
            m.ecrire_ena(driver, excite=True)
            time.sleep(0.05)
            tourner(m, driver, pas, 0, 1.0 / VITESSE_DRIVER_PAS_S)
            time.sleep(0.3)
            tourner(m, driver, pas, 1, 1.0 / VITESSE_DRIVER_PAS_S)   # retour
            r = ce.demander("Quel moteur a tourné ? t = translation, r = rotation, n = aucun, "
                            "? = pas vu, refaire").lower()
            if r != "?":
                break
        texte = {"t": "TRANSLATION", "r": "ROTATION", "n": "aucun"}.get(r, r)
        rapport.mesure(None if r in ("t", "r") else False, f"driver {driver} : {texte}")
        if r == "n":
            test_maintien(m, driver, rapport)
        axe = {"t": cfg.AXE_TRANSLATION, "r": cfg.AXE_ROTATION}.get(r)
        if axe and axe in trouves:
            rapport.mesure(False, f"{axe} déjà porté par le driver {trouves[axe]} : réponse à revoir")
        elif axe:
            trouves[axe] = driver
        m.liberer_tous()
    m.liberer_tous()
    if len(trouves) == 2 and trouves[cfg.AXE_TRANSLATION] != trouves[cfg.AXE_ROTATION]:
        rapport.proposer_config(f"DRIVER_DE_L_AXE = {{AXE_TRANSLATION: {trouves[cfg.AXE_TRANSLATION]}, "
                                f"AXE_ROTATION: {trouves[cfg.AXE_ROTATION]}}}")
    elif trouves:
        rapport.mesure(False, "attribution des drivers incomplète")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    simulation = "--simulation" in argv
    ce.installer_signaux()
    ce.titre("ESSAI 2 : QUI EST QUI (capteurs, relais, drivers)"
             + ("  (SIMULATION)" if simulation else ""))
    if not simulation:
        occupe = autre_programme_actif()
        if occupe:
            ce.info(f"NON LANCÉ : {occupe}")
            ce.attendre_fin_fenetre()
            return 3
    rapport = ce.Rapport("essai_02", simulation)
    m = creer_materiel(simulation)
    code = 0
    try:
        m.ouvrir()
        ce.info("PCB configuré : relais à 0, moteurs libres.")
        while True:
            choix = ce.menu("Menu", [("1", "Entrées (galets, contact de l'AU)"), ("2", "Relais (électrovannes)"),
                                     ("3", "Drivers (moteurs)"), ("4", "Tout, dans l'ordre"),
                                     ("5", "Entrées en direct (retrouver un capteur inconnu)")])
            if choix in ("1", "4"):
                partie_entrees(m, rapport)
            if choix in ("2", "4"):
                partie_relais(m, rapport)
            if choix in ("3", "4"):
                partie_drivers(m, rapport)
            if choix == "5":
                entrees_en_direct(m, ce.nombre("Durée de l'affichage (s)", 30, 5, 600))
    except ce.Quitter:
        ce.info("Fin demandée.")
    except KeyboardInterrupt as e:
        ce.info(f"ARRÊT ({e.__class__.__name__}).")
    except OSError as e:
        rapport.mesure(False, f"erreur matérielle : {e}")
        code = 1
    finally:
        if m.fermer():
            ce.info("État sûr : relais à 0, moteurs libres.")
        else:
            ce.info("ATTENTION : état sûr non confirmé. Appuyer sur l'AU.")
            code = 1
    rapport.conclure()
    ce.attendre_fin_fenetre()
    return code


if __name__ == "__main__":
    sys.exit(main())
