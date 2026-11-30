# 03 · Architecture électrique (machine vision 1)

Source : cadrage du 30/11/2026. Repères : proposition [H], voir `02_MATERIEL.md`.

## Vue d'ensemble
```
Rallonge 230 V (W1) -> X10 -> [sectionnement QS1 ?] -> QF1 différentiel 30 mA
   |-> QF2 -> KM1 (pôles) -> G1 48 V -> U1, U2 (DM860H) -> M1, M2      (coupé par l'AU)
   |-> QF3 -> KM1 (pôles) -> G2 24 V -> électrovannes bistables       (coupé par l'AU)
   |-> QF4 -> G3 5 V -> entrée 5 V du PCB -> RPi 5                    (jamais coupé par l'AU)
   |-> QF5 -> XD1 prise RPi (option)                                  (jamais coupé par l'AU)
   |-> QF6 -> XD2 prise PC vision (option)                            (jamais coupé par l'AU)
   |-> circuit AU : phase -> S1 AU (NC) -> bobine KM1 -> neutre
   |-> H1 / H2 voyants 230 V (point de piquage [?])
```

## 230 V
- [D] Arrivée mono par rallonge coupée, borniers de distribution, goulottes.
- [D] Différentiel 30 mA en tête ; type [?].
- [D] Un disjoncteur par prise et par alimentation.
- [?] Sectionnement : fiche de la rallonge ou interrupteur-sectionneur (05).

## Arrêt d'urgence
- [D] Contacteur Schneider déjà acheté (référence à fournir). Commande : phase après le différentiel → AU (NC) → bobine → neutre.
- [D] Pôles du contacteur : coupent seulement la puissance (alimentations 48 V et 24 V). Ni PC, ni RPi, ni prises.
- [D] Pas de relais de sécurité, pas de réarmement, pas d'auto-maintien : le contacteur se referme au déverrouillage de l'AU. Risque consigné dans `05_POINTS_OUVERTS.md`.
- [D] Option si la place le permet : contact auxiliaire du contacteur vers une entrée de la RPi (état de la puissance).
- [?] Coupure en amont (230 V des alimentations, probable) ou en aval (continu).

## 48 V
- [D] Une alimentation 48 V pour 2 × JK-DM860H. Modèle [?].
- [D] DM860H : ENA actif (1) = moteur libre, 0 = moteur excité ; PUL pris en compte sur le front descendant.
- [?] Niveau des entrées PUL / DIR / ENA depuis le PCB (5 V ou 24 V) : à préciser avec l'électronique du PCB.

## 24 V
- [D] Une alimentation 24 V pour les électrovannes bistables (3 ou 4).
- Une électrovanne bistable garde sa position à la coupure du 24 V (05).

## 5 V et RPi
- [D] Option principale : ligne 5 V vers l'entrée 5 V du PCB, qui alimente la RPi 5.
- [D] Option : prise XD1 + bloc USB-C officiel. Choix au montage ; le schéma doit permettre les deux.
- [D] E/S : PCB indus avec MCP23017, sorties relais 5 V ; caméra 1 déclenchée par un relais. À revoir avec Julien.
- Électronique du pupitre et de la RPi : à préciser par Julien, ne pas l'inventer.

## Liaison PC vision
- [D] Mini PC vision hors armoire ; option prise XD2 dans l'armoire.
- Liaison PC ↔ RPi : [?] (pas de switch Ethernet [D]).

## Vision (Tesnim)
Renseigné seulement avec ce que Julien ou Tesnim fournissent. Rien à ce jour.
