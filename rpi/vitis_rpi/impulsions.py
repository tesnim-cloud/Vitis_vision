# -*- coding: utf-8 -*-
"""
impulsions.py : génération des pas d'un moteur. Profils de vitesse (rampes en S),
un fil par mouvement, arrêt au pas suivant, compteur de pas, budget de pas.

Écrit par la tâche N4 (10/12/2026). Logique : rpi/LOGIQUE.md (§ 2, § 5.3, § 5.7, § 7).
Inspiré (sans copie) de Vitis-Optima/indus_V3/libs/moteur.py (profils découpés
dans le temps, échéance comptée depuis le pas réellement émis).

Ce module ne connaît que des numéros de driver, des niveaux de DIR et des
fréquences en pas/s. Les axes (mm, degrés, sens positif, capteurs, origine) sont
dans axes.py.

Principes de sécurité :
  - **Budget de pas** : un mouvement ne fait jamais plus de pas que son budget,
    même si le reste du programme est figé (borne dure, LOGIQUE.md § 7).
  - **Arrêt** : demander_arret() (ou le drapeau d'arrêt commun posé par n'importe
    quel fil) arrête les impulsions au pas suivant, sans rampe (LOGIQUE.md § 5.7).
    Le fil ne dort jamais plus de ATTENTE_MAX_SANS_CONTROLE_S sans regarder le drapeau.
  - **Plafond** : aucune fréquence au-dessus de FREQUENCE_PAS_MAX_SPS (essai 1).
  - Le moteur doit être excité avant lancer() (sinon RuntimeError) : pas de pas
    « dans le vide » qui fausseraient la position comptée.
  - Le fil d'impulsions ne fait aucun I2C (DIR est écrit par l'appelant, avant le
    fil) et aucune écriture sur la carte SD.

Deux méthodes d'émission (config.METHODE_IMPULSIONS), même interface :
  "fil"   : un fil Python écrit PUL pas à pas (V3). Compte exact.
  "train" : trains lgpio.tx_pulse par segments de vitesse constante. Un arrêt au
            milieu d'un segment donne un compte ESTIMÉ (resultat.pas_exacts = False).
Le choix se fait après l'essai 1.

Profil d'un mouvement : `intervalles[k]` = temps (s) entre le pas k et le pas k+1
(k à partir de 0). Le premier pas part MOTEUR_DIR_AVANT_PAS_S après le début du fil.
Profil fermé : `nombre_pas` = len(intervalles) + 1. Profil ouvert : après les
intervalles, `intervalle_suite` jusqu'au budget ou à l'arrêt.
"""

from __future__ import annotations

import math
import sys
import threading
import time
from dataclasses import dataclass, field

from vitis_rpi import config as cfg

# Tolérance des comparaisons de fréquences (arrondis des flottants).
_EPS = 1e-9

# Raisons de fin d'un mouvement.
FIN_BUDGET = "budget"        # tous les pas du budget émis
FIN_ARRET = "arret"          # demander_arret() ou drapeau commun
FIN_ERREUR = "erreur"        # exception dans le fil (GPIO, lgpio)


def preparer_processus() -> None:
    """Bascule du GIL plus fréquente : le fil d'impulsions reprend la main vite
    quand son pas arrive à échéance (V3 l. 478). À appeler une fois (main, essais)."""
    sys.setswitchinterval(cfg.PYTHON_SWITCH_INTERVAL_S)


# ═══════════════════════════════════════════════════════════════════════════
#  HORLOGE (remplaçable par une fausse horloge dans les tests)
# ═══════════════════════════════════════════════════════════════════════════

class Horloge:
    """Temps réel. `attendre_actif` : attente active, pour l'état haut de PUL
    (quelques dizaines de µs, trop court pour sleep)."""

    def maintenant(self) -> float:
        return time.perf_counter()

    def dormir(self, duree_s: float) -> None:
        if duree_s > 0:
            time.sleep(duree_s)

    def attendre_actif(self, duree_s: float) -> None:
        fin = time.perf_counter() + duree_s
        while time.perf_counter() < fin:
            pass


# ═══════════════════════════════════════════════════════════════════════════
#  PROFILS DE VITESSE  (calculés avant le mouvement : le fil ne lit qu'un tableau)
# ═══════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class Profil:
    """Intervalles entre pas (s). `intervalle_suite` None = profil fermé."""

    intervalles: tuple[float, ...]
    intervalle_suite: float | None = None

    @property
    def ferme(self) -> bool:
        return self.intervalle_suite is None

    @property
    def nombre_pas(self) -> int | None:
        """Nombre de pas d'un profil fermé, None pour un profil ouvert."""
        return len(self.intervalles) + 1 if self.ferme else None

    def intervalle(self, k: int) -> float:
        """Temps entre le pas k et le pas k+1."""
        if k < len(self.intervalles):
            return self.intervalles[k]
        if self.intervalle_suite is None:
            raise IndexError(f"profil fermé de {self.nombre_pas} pas : pas d'intervalle {k}")
        return self.intervalle_suite

    def duree_s(self, nombre_pas: int) -> float:
        """Durée théorique de `nombre_pas` pas, délai DIR compris (pour duree_max_s)."""
        if nombre_pas <= 0:
            return 0.0
        n = nombre_pas - 1
        debut = sum(self.intervalles[:n])
        reste = max(0, n - len(self.intervalles))
        if reste and self.intervalle_suite is None:
            raise ValueError(f"profil fermé de {self.nombre_pas} pas : {nombre_pas} demandés")
        return cfg.MOTEUR_DIR_AVANT_PAS_S + debut + reste * (self.intervalle_suite or 0.0)

    def frequence_max_sps(self) -> float:
        tous = self.intervalles + ((self.intervalle_suite,) if self.intervalle_suite else ())
        return 1.0 / min(tous) if tous else 0.0


def verifier_frequence(nom: str, frequence_sps: float) -> None:
    """ValueError si la fréquence n'est pas dans ]0, FREQUENCE_PAS_MAX_SPS]."""
    if not isinstance(frequence_sps, (int, float)) or isinstance(frequence_sps, bool) \
            or not math.isfinite(frequence_sps) or frequence_sps <= 0:
        raise ValueError(f"{nom} = {frequence_sps!r} pas/s : nombre > 0 attendu")
    if frequence_sps > cfg.FREQUENCE_PAS_MAX_SPS + _EPS:
        raise ValueError(f"{nom} = {frequence_sps:.1f} pas/s > plafond "
                         f"{cfg.FREQUENCE_PAS_MAX_SPS} pas/s (FREQUENCE_PAS_MAX_SPS, essai 1)")


def vitesse_rampe(t: float, duree_s: float, v_depart: float, v_cible: float,
                  en_s: bool | None = None) -> float:
    """Vitesse à l'instant `t` d'une rampe de `duree_s` (demi-cosinus si en S)."""
    if en_s is None:
        en_s = cfg.RAMPES_EN_S
    avancement = 1.0 if duree_s <= 0 else min(max(t / duree_s, 0.0), 1.0)
    if en_s:
        # Pente nulle aux deux bouts : pas de cassure de vitesse (V3 l. 356-360).
        avancement = (1 - math.cos(math.pi * avancement)) / 2
    return v_depart + (v_cible - v_depart) * avancement


def intervalles_rampe(v_depart: float, v_cible: float, duree_s: float,
                      en_s: bool | None = None) -> tuple[float, ...]:
    """Intervalles d'une rampe de montée v_depart → v_cible (pas/s), découpée dans
    le temps : chaque intervalle prend la vitesse de l'instant où il commence.
    Vide si v_cible <= v_depart ou durée nulle (départ direct à v_cible)."""
    if v_cible <= v_depart + _EPS or duree_s <= 0:
        return ()
    intervalles = []
    t = 0.0
    while t < duree_s:
        intervalle = 1.0 / vitesse_rampe(t, duree_s, v_depart, v_cible, en_s)
        intervalles.append(intervalle)
        t += intervalle
    return tuple(intervalles)


def _depart_effectif(v_depart: float, v_cible: float) -> float:
    """Vitesse du premier pas : jamais au-dessus de la cible."""
    return min(v_depart, v_cible)


def profil_ferme(nombre_pas: int, v_cible: float, v_depart: float, duree_rampe_s: float,
                 en_s: bool | None = None) -> Profil:
    """Profil de `nombre_pas` pas exactement : montée, palier, descente miroir.

    Trajet trop court pour deux rampes complètes : chacune est tronquée à la moitié
    du trajet (la vitesse de pointe baisse d'autant, comme en V3)."""
    if not isinstance(nombre_pas, int) or isinstance(nombre_pas, bool) or nombre_pas <= 0:
        raise ValueError(f"nombre_pas = {nombre_pas!r} : entier > 0 attendu")
    verifier_frequence("v_cible", v_cible)
    verifier_frequence("v_depart", v_depart)
    v0 = _depart_effectif(v_depart, v_cible)
    montee = intervalles_rampe(v0, v_cible, duree_rampe_s, en_s)
    n = nombre_pas - 1                       # nombre d'intervalles
    longueur = min(len(montee), n // 2)
    palier = n - 2 * longueur
    # Rampe tronquée : le palier reste à la vitesse atteinte (pas de saut à v_cible).
    intervalle_palier = montee[longueur] if longueur < len(montee) else 1.0 / v_cible
    return Profil(montee[:longueur] + (intervalle_palier,) * palier
                  + tuple(reversed(montee[:longueur])))


def profil_ouvert(v_cible: float, v_depart: float, duree_rampe_s: float,
                  en_s: bool | None = None) -> Profil:
    """Montée puis vitesse constante, jusqu'au budget ou à l'arrêt (recherche d'un
    capteur). Arrêt sans rampe (LOGIQUE.md § 5.7)."""
    verifier_frequence("v_cible", v_cible)
    verifier_frequence("v_depart", v_depart)
    v0 = _depart_effectif(v_depart, v_cible)
    return Profil(intervalles_rampe(v0, v_cible, duree_rampe_s, en_s), 1.0 / v_cible)


def profil_avec_ralenti(pas_avant_ralenti: int, v_rapide: float, v_lente: float,
                        v_depart: float, duree_rampe_s: float,
                        en_s: bool | None = None) -> Profil:
    """Passe rapide de la prise d'origine (LOGIQUE.md § 5.2, étape 4) : montée à
    `v_rapide`, palier, descente vers `v_lente` terminée au pas `pas_avant_ralenti`,
    puis `v_lente` jusqu'au capteur (ou au budget).

    Trajet trop court : la vitesse rapide baisse de 15 % en 15 % (V3) ; à défaut,
    tout le trajet à `v_lente`."""
    verifier_frequence("v_rapide", v_rapide)
    verifier_frequence("v_lente", v_lente)
    verifier_frequence("v_depart", v_depart)
    if v_lente > v_rapide + _EPS:
        raise ValueError("v_lente doit être <= v_rapide")
    lente = 1.0 / v_lente
    n = max(0, int(pas_avant_ralenti))
    v = v_rapide
    while v > v_lente + _EPS:
        montee = intervalles_rampe(_depart_effectif(v_depart, v), v, duree_rampe_s, en_s)
        descente = tuple(reversed(intervalles_rampe(v_lente, v, duree_rampe_s, en_s)))
        palier = n - len(montee) - len(descente)
        if palier >= 0:
            return Profil(montee + (1.0 / v,) * palier + descente, lente)
        v *= 0.85
    return profil_ouvert(v_lente, v_depart, duree_rampe_s, en_s)


# ── Raccourcis par axe (réglages de config.py) ────────────────────────────

def _reglages_axe(axe: str) -> tuple[float, float]:
    """(fréquence de départ en pas/s, durée de rampe en s) de l'axe."""
    if axe == cfg.AXE_TRANSLATION:
        return cfg.VITESSE_TRANSLATION_DEMARRAGE_MM_S * cfg.pas_par_mm(), cfg.DUREE_RAMPE_TRANSLATION_S
    if axe == cfg.AXE_ROTATION:
        return cfg.VITESSE_ROTATION_DEMARRAGE_DEG_S * cfg.pas_par_degre(), cfg.DUREE_RAMPE_ROTATION_S
    raise ValueError(f"axe {axe!r} inconnu (attendu {cfg.AXES})")


def profil_ferme_axe(axe: str, nombre_pas: int, v_cible_sps: float) -> Profil:
    v_depart, duree = _reglages_axe(axe)
    return profil_ferme(nombre_pas, v_cible_sps, v_depart, duree)


def profil_ouvert_axe(axe: str, v_cible_sps: float) -> Profil:
    v_depart, duree = _reglages_axe(axe)
    return profil_ouvert(v_cible_sps, v_depart, duree)


def profil_avec_ralenti_axe(axe: str, pas_avant_ralenti: int, v_rapide_sps: float,
                            v_lente_sps: float) -> Profil:
    v_depart, duree = _reglages_axe(axe)
    return profil_avec_ralenti(pas_avant_ralenti, v_rapide_sps, v_lente_sps, v_depart, duree)


# ═══════════════════════════════════════════════════════════════════════════
#  RÉSULTAT D'UN MOUVEMENT
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class Resultat:
    """Bilan d'un mouvement, lu par axes.py une fois le fil terminé."""

    pas: int                     # pas émis (compte exact si pas_exacts)
    budget: int
    raison: str                  # FIN_BUDGET, FIN_ARRET, FIN_ERREUR
    duree_s: float
    retard_max_s: float          # plus grand retard d'un pas sur son échéance
    pas_exacts: bool = True      # False : arrêt au milieu d'un train (méthode "train")
    erreur: BaseException | None = None
    niveau_dir: int = 0
    methode: str = "fil"
    details: dict = field(default_factory=dict)

    @property
    def complet(self) -> bool:
        return self.raison == FIN_BUDGET and self.pas == self.budget


# ═══════════════════════════════════════════════════════════════════════════
#  GÉNÉRATEUR D'IMPULSIONS (un par driver)
# ═══════════════════════════════════════════════════════════════════════════

class GenerateurImpulsions:
    """Pas d'un driver. Un mouvement à la fois, chacun dans son fil.

    `arret_commun` : drapeau d'arrêt partagé (ARRET, défaut, fin de course, chien
    de garde). Posé par n'importe quel fil, il arrête TOUS les générateurs au pas
    suivant. L'appelant le remet à zéro avant un nouvel ordre (exécuteur).
    """

    def __init__(self, materiel, driver: int, arret_commun: threading.Event | None = None,
                 methode: str | None = None, horloge: Horloge | None = None) -> None:
        materiel.driver(driver)                      # ValueError si non câblé
        self.materiel = materiel
        self.driver = driver
        self.arret_commun = arret_commun if arret_commun is not None else threading.Event()
        self.methode = methode or cfg.METHODE_IMPULSIONS
        if self.methode not in ("fil", "train"):
            raise ValueError(f"méthode {self.methode!r} : \"fil\" ou \"train\"")
        self.horloge = horloge or Horloge()
        self._arret = threading.Event()
        self._verrou = threading.Lock()
        self._fil: threading.Thread | None = None
        self._pas = 0
        self._budget = 0
        self._niveau_dir = 0
        self._retard_max_s = 0.0
        self._pas_exacts = True
        self._erreur: BaseException | None = None
        self._debut = 0.0
        self._fin: float | None = None
        self.resultat: Resultat | None = None

    # ── Lecture (n'importe quel fil)
    @property
    def pas(self) -> int:
        """Pas émis depuis le début du mouvement en cours (ou du dernier)."""
        with self._verrou:
            return self._pas

    @property
    def en_marche(self) -> bool:
        return self._fil is not None and self._fil.is_alive()

    def arret_demande(self) -> bool:
        return self._arret.is_set() or self.arret_commun.is_set()

    # ── Commande (exécuteur, axes.py)
    def lancer(self, niveau_dir: int, profil: Profil, budget: int | None = None) -> None:
        """Écrit DIR puis lance le fil d'impulsions. Ne bloque pas.

        `budget` : nombre maximal de pas (borne dure). Profil fermé : par défaut
        son nombre de pas, jamais plus. Profil ouvert : obligatoire.
        Lève ValueError (paramètres), RuntimeError (déjà en marche, moteur libre,
        arrêt commun posé), OSError (I2C de DIR).
        """
        if self.en_marche:
            raise RuntimeError(f"driver {self.driver} : un mouvement est déjà en cours")
        if niveau_dir not in (0, 1):
            raise ValueError(f"niveau_dir = {niveau_dir!r} : 0 ou 1")
        if not isinstance(profil, Profil):
            raise ValueError("profil : objet Profil attendu")
        if profil.ferme:
            budget = profil.nombre_pas if budget is None else budget
            if budget > profil.nombre_pas:
                raise ValueError(f"budget {budget} > {profil.nombre_pas} pas du profil fermé")
        elif budget is None:
            raise ValueError("profil ouvert : budget de pas obligatoire")
        if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
            raise ValueError(f"budget = {budget!r} : entier > 0 attendu")
        # Plafond et largeur d'impulsion, vérifiés sur tout le profil utilisé.
        if profil.frequence_max_sps() > cfg.FREQUENCE_PAS_MAX_SPS + _EPS:
            raise ValueError(f"profil à {profil.frequence_max_sps():.1f} pas/s > plafond "
                             f"{cfg.FREQUENCE_PAS_MAX_SPS} pas/s")
        if self.arret_commun.is_set():
            raise RuntimeError("drapeau d'arrêt posé : le remettre à zéro avant un nouveau mouvement")
        if not self.materiel.est_excite(self.driver):
            raise RuntimeError(f"driver {self.driver} libre (ENA) : l'exciter avant le mouvement")

        self.materiel.ecrire_dir(self.driver, niveau_dir)   # I2C, ici, jamais dans le fil
        self._arret.clear()
        with self._verrou:
            self._pas = 0
        self._budget = budget
        self._niveau_dir = niveau_dir
        self._retard_max_s = 0.0
        self._pas_exacts = True
        self._erreur = None
        self._fin = None
        self.resultat = None
        self._debut = self.horloge.maintenant()
        cible = self._boucle_fil if self.methode == "fil" else self._boucle_train
        self._fil = threading.Thread(target=self._executer, args=(cible, profil, budget),
                                     name=f"impulsions_driver{self.driver}", daemon=True)
        self._fil.start()

    def demander_arret(self) -> None:
        """Arrêt au pas suivant, sans rampe. Ne bloque pas."""
        self._arret.set()

    def attendre_fin(self, delai_s: float | None = None) -> bool:
        """True si le fil est terminé (ou n'a jamais tourné)."""
        if self._fil is not None:
            self._fil.join(delai_s)
        return not self.en_marche

    def arreter(self, delai_s: float | None = None) -> bool:
        """Arrêt et attente (≤ ARRET_THREAD_MAX_S). Si le fil ne s'arrête pas :
        PUL forcé à 0 et train coupé depuis ce fil, renvoie False (défaut E31)."""
        self.demander_arret()
        if self.attendre_fin(cfg.ARRET_THREAD_MAX_S if delai_s is None else delai_s):
            return True
        self._forcer_pul_bas()
        return False

    def executer(self, niveau_dir: int, profil: Profil, budget: int | None = None,
                 delai_s: float | None = None) -> Resultat:
        """lancer() puis attente de la fin (essais, tests). `delai_s` None : durée
        du profil × DUREE_MAX_FACTEUR + DUREE_MAX_MARGE_S, puis arrêt."""
        self.lancer(niveau_dir, profil, budget)
        if delai_s is None:
            delai_s = profil.duree_s(self._budget) * cfg.DUREE_MAX_FACTEUR + cfg.DUREE_MAX_MARGE_S
        if not self.attendre_fin(delai_s):
            self.arreter()
        return self.resultat or self._bilan(FIN_ERREUR)

    # ── Côté fil d'impulsions
    def _executer(self, boucle, profil: Profil, budget: int) -> None:
        raison = FIN_ERREUR
        try:
            raison = boucle(profil, budget)
        except BaseException as erreur:              # noqa: BLE001 : remonté par le résultat
            self._erreur = erreur
            self._forcer_pul_bas()
        finally:
            self._fin = self.horloge.maintenant()
            self.resultat = self._bilan(raison)

    def _bilan(self, raison: str) -> Resultat:
        fin = self._fin if self._fin is not None else self.horloge.maintenant()
        return Resultat(pas=self.pas, budget=self._budget, raison=raison,
                        duree_s=fin - self._debut, retard_max_s=self._retard_max_s,
                        pas_exacts=self._pas_exacts, erreur=self._erreur,
                        niveau_dir=self._niveau_dir, methode=self.methode)

    def _forcer_pul_bas(self) -> None:
        for action in (lambda: self.materiel.arreter_train(self.driver),
                       lambda: self.materiel.ecrire_pul(self.driver, 0)):
            try:
                action()
            except Exception:                        # noqa: BLE001 : au mieux
                pass

    def _dormir_jusqu_a(self, echeance: float) -> bool:
        """Dort jusqu'à l'échéance par tranches courtes ; False si arrêt demandé."""
        h = self.horloge
        while True:
            if self.arret_demande():
                return False
            reste = echeance - h.maintenant()
            if reste <= 0:
                return True
            h.dormir(min(reste, cfg.ATTENTE_MAX_SANS_CONTROLE_S))

    def _boucle_fil(self, profil: Profil, budget: int) -> str:
        """Méthode « fil » : un pas = PUL haut, attente active, PUL bas (le front
        descendant fait le pas, fiche DM860H)."""
        h, m, d = self.horloge, self.materiel, self.driver
        largeur_s = cfg.MOTEUR_LARGEUR_IMPULSION_US * 1e-6
        echeance = h.maintenant() + cfg.MOTEUR_DIR_AVANT_PAS_S   # DIR stable avant le 1er front
        k = 0
        while k < budget:
            if not self._dormir_jusqu_a(echeance):
                return FIN_ARRET
            retard = h.maintenant() - echeance
            if retard > self._retard_max_s:
                self._retard_max_s = retard
            m.ecrire_pul(d, 1)
            h.attendre_actif(largeur_s)
            m.ecrire_pul(d, 0)
            t_pas = h.maintenant()
            k += 1
            with self._verrou:
                self._pas = k
            if k < budget:
                # Échéance comptée depuis le pas RÉELLEMENT émis : un retard ralentit
                # le moteur, il ne provoque jamais de rafale (V3).
                echeance = t_pas + profil.intervalle(k - 1)
        return FIN_BUDGET

    @staticmethod
    def _periode_us(profil: Profil, k: int) -> int:
        """Période (µs) de l'impulsion du pas k : intervalle jusqu'au pas suivant.
        Dernier pas d'un profil fermé : même période que le précédent."""
        if profil.ferme and k >= len(profil.intervalles):
            k = len(profil.intervalles) - 1
            if k < 0:
                return max(1, round(1e6 / cfg.FREQUENCE_PAS_MAX_SPS))
        return max(1, round(profil.intervalle(k) * 1e6))

    def _segments(self, profil: Profil, budget: int):
        """Découpe les pas en trains (période en µs, nombre) de vitesse constante,
        chacun d'au plus DUREE_SEGMENT_TRAIN_S."""
        k = 0
        while k < budget:
            periode = self._periode_us(profil, k)
            nombre = 1
            while (k + nombre < budget and self._periode_us(profil, k + nombre) == periode
                   and (nombre + 1) * periode * 1e-6 <= cfg.DUREE_SEGMENT_TRAIN_S):
                nombre += 1
            yield periode, nombre
            k += nombre

    def _boucle_train(self, profil: Profil, budget: int) -> str:
        """Méthode « train » : lgpio.tx_pulse par segments. Arrêt au milieu d'un
        train : pas estimés d'après le temps écoulé (pas_exacts = False)."""
        h, m, d = self.horloge, self.materiel, self.driver
        haut_us = cfg.MOTEUR_LARGEUR_IMPULSION_US
        if not self._dormir_jusqu_a(h.maintenant() + cfg.MOTEUR_DIR_AVANT_PAS_S):
            return FIN_ARRET
        fait = 0
        for intervalle_us, nombre in self._segments(profil, budget):
            if self.arret_demande():
                return FIN_ARRET
            bas_us = max(1, intervalle_us - haut_us)
            debut = h.maintenant()
            m.emettre_train(d, haut_us, bas_us, nombre)
            while m.train_en_cours(d):
                if self.arret_demande():
                    m.arreter_train(d)
                    ecoule = h.maintenant() - debut
                    estime = min(nombre, int(ecoule / (intervalle_us * 1e-6)))
                    self._pas_exacts = False
                    with self._verrou:
                        self._pas = fait + estime
                    return FIN_ARRET
                h.dormir(min(0.001, cfg.ATTENTE_MAX_SANS_CONTROLE_S))
            fait += nombre
            with self._verrou:
                self._pas = fait
        return FIN_BUDGET
