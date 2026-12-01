# 06 · En cours

## Version actuelle
- Aucune release.
- Brouillon **v1** (01/12, nuit n° 2, N12, non demandé par Julien) : `schema_elec/schema/generes/brouillon/VITIS_2026-12-01_v1.xrs` + `_verification.md`.
  - 12 folios : 01, 02, 03, 10, 11, 12, 20, 21, 22, 70, 80, 90 ; 58 symboles, 181 fils, 18 renvois, 36 bornes, 9 câbles. f60 absent (PCB inconnu).
  - Contrôles (`tout.sh`, 01/12/2026) : 0 problème, 0 erreur au verifier (25 attentions voulues : 24 fils en attente + KM1 sur 3 éléments ; 9 infos), 0 chevauchement, cadres 0, textes 0, bornes 0, CUSTOM 0. Identique à l'essai de N11 corrigé.
  - Rapport : `RAPPORT_NUIT_2_2026-12-01.md`.
- Brouillon **v0** (30/11, nuit, non demandé par Julien) : `schema_elec/schema/generes/brouillon/VITIS_2026-11-30_v0.xrs` + `_verification.md`.
  - 3 folios : 01 garde (titre, alimentation 230 V mono, -QF1 30 mA, cadre du logo Vitis vide, logo BEBL), 02 sommaire (généré), 03 synoptique par lieu (réseau, armoire +A1, hors armoire, machine +M, pupitre +P1 ; blocs sans référence).
  - Aucun symbole : tous les folios électriques attendent des références (05, A1 à A8) ou des choix (05, B1 à B10).
  - Contrôles (`tout.sh`) : 0 problème, 0 erreur au verifier (1 info : pas de numéros de fil), 0 chevauchement, cadres 0, textes 0, bornes 0, symboles CUSTOM 0.

## Travail en cours
- Nuit n° 2, N12 (01/12, 05:30) : brouillon v1 généré (contrôles à 0) ; rapport du matin ; contrôle final (TTK, prototypes, fichiers de Tesnim intacts) ; push de la nuit n° 1 et n° 2. Rien à rattraper. Reste : retours de Julien sur la v1 et le matériel.
- Nuit n° 2, N11 (01/12, 04:30) : contrôle croisé ; 3 corrections dans le script (types de fil de commande CC en bleu foncé, repère de la bobine KM1, date « Dessiné le » du cartouche). `tout.sh` à 0. Détail : section « Contrôle N11 » de `SUIVI_NUIT_2026-11-30.md`. Reste : v1 (N12).
- Nuit n° 2, N10 (01/12, 03:30) : f70 (plans de bornier), f80 (liste des câbles), f90 (nomenclature) générés en fin de `vitis_schema.py` ; `saisie.json` remplie depuis le schéma (types, références, longueurs, rails « à définir ») ; `nomenclature.py` adapté à Vitis ; sommaire et synoptique à jour. Essai : 12 folios ; `tout.sh` à 0 (`VITIS_FOLIOS_TEXTE=01,02,03,70,80,90`). Nomenclature : 38 lignes, 20 appareils, 36 bornes (32 passage, 4 terre), 9 câbles ; tout reste « à vérifier » sauf U1 / U2 (JK-DM860H) et le coffret. Reste : contrôle croisé (N11), v1 (N12).
- Nuit n° 2, N9 (01/12, 02:30) : f21 (G2 24 V, X21.11-12, W7) et f22 (G3 5 V, X22.11-12, W8) dessinés ; f60 non dessiné (brochage non sûr). Essai : 9 folios, 58 symboles, 181 fils, 18 renvois ; `tout.sh` à 0. 25 attentions au verifier : 24 fils en attente (dont 2 sur f21, 2 sur f22, côté PCB) et KM1 sur 3 éléments ; 6 infos (pas de numéros de fil ; broches 24V / 0V doubles sur G1 ; 2e paire libre sur G2, G3). Tous les départs du f10 / f11 ont leur renvoi. Restent f70, f80, f90 (N10).
- Nuit n° 2, N8 (01/12, 01:30) : f20 dessiné (G1 48 V, U1 / U2, M1 / M2, bornes X20.11-46, câbles W3-W6). Essai : 7 folios, 52 symboles, 163 fils, 12 renvois ; `tout.sh` à 0. 25 attentions au verifier : 24 fils en attente (dont f20 : 12 signaux côté PCB, 2 blindages côté moteur) et KM1 sur 3 éléments. 1 info : G1 a 2 broches « 24V » et 2 « 0V » (symbole standard). Restent f21, f22 (N9).
- Nuit n° 2, N7 (01/12, 00:30) : f12 dessiné (AU S1 sur +P1, bobine KM1, contact aux. KM1 en option vers la RPi). Essai : 6 folios, 25 symboles, 84 fils, 7 renvois ; `tout.sh` à 0. 13 attentions au verifier : 12 fils en attente (arrivée, départs vers f20-f22, terre du pupitre, côté PCB du contact aux.) et KM1 sur 3 éléments (références croisées, comme TTK). Restent f20, f21, f22 (N8, N9).
- Nuit n° 2, N6 (30/11, 23:30) : f10 et f11 dessinés dans `vitis_schema.py` (pas de nouvelle version générée). Essai : 5 folios, 17 symboles, 65 fils, 4 renvois ; `tout.sh` à 0 (0 problème, 0 erreur au verifier, 0 chevauchement, cadres 0, textes 0, bornes 0, CUSTOM 0). 11 « fils en attente » au verifier : arrivée (3, normal) et départs vers f12, f20, f21, f22 (8, renvois posés par N7 à N9 via `ARRIVEE`).
- Attente des réponses de Julien : `QUESTIONS_POUR_JULIEN.md`.
- Ensuite (section 10 du prompt) : validation du plan des folios (`04_REGLES_DESSIN.md`), puis v1 quand Julien la demande.
- À faire avant la v1 : créer les symboles manquants (02), compléter `schema_elec/implantation/generateur/saisie.json` (types de bornes, câbles, rails : matériel), adapter le générateur d'implantation.
