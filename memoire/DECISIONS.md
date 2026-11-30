# Décisions datées

Statuts : [D] décision de Julien, [C] confirmé, [H] hypothèse de l'assistant, [?] ouvert. La plus récente en haut.

## 30/11/2026, nuit n° 2 : tâche N4
- [H] CLAUDE.md seulement dans `memoire/` et les dossiers de Julien ; aucun dans `camera/`, `machine/`, `connection/` (dossiers de Tesnim). Question 1, thème 1.

## 30/11/2026 soir : retours de Julien (`CONSIGNES_JULIEN_2026-11-30_soir.md`)
- [D] `schema_elec/` validé ; un `CLAUDE.md` dans chaque dossier ; Tesnim prévenue.
- [D] Cartouche : adresse de l'entreprise à Paris (boîte postale), lieu d'exécution à Trappes ; on les sépare. Le modèle n'est pas modifié.
- [D] Ajouter à la mémoire le contexte des prototypes (dépôt `Vitis-Optima`) : client, attendus, code RPi ; contexte pour le code RPi, la liaison RPi ↔ PC vision et la vision de Tesnim.
- [D] Le dépôt `Vitis_vision` sert la machine vision, peut-être une machine de tri plus tard.
- [D] Dessiner sans les références (envoyées le 01/12) : simple et propre. L'assistant fait seul ses contrôles, en comparant à TTK.
- [D] Nuit n° 2 : 12 tâches planifiées, une par heure, Opus 5.5 effort Medium, fichier de suivi commun, aucune tâche ne bloque les autres ; commits petit à petit ; push final autorisé.

## 30/11/2026 (nuit) : travail autonome de l'assistant, sans Julien
- [H] Dossier du schéma nommé `schema_elec/` (« schema elec » de Julien). Question 1.1.
- [H] Exécution de la nuit dans la session courante, tâches enchaînées ; une tâche planifiée unique le 01/12 à 06:30 sert de filet (reprend le plan si une tâche est restée en route).
- [H] Numéros de folio internes = numéros affichés dans `vitis_schema.py` (pas de table `NUMFOL`).
- [H] Repères proposés (02_MATERIEL) ; alimentations en G1 à G3.
- [H] Brouillon v0 rangé dans `schema_elec/schema/generes/brouillon/`, pas dans `release/` : aucune version demandée par Julien.
- [H] Brouillon v0 limité à garde, sommaire, synoptique : aucun folio électrique n'a son matériel entièrement connu (même U1 / U2, sûrs, dépendent de G1, des moteurs et du PCB).
- [H] `saisie.json` Vitis vide ; celle de TTK gardée comme exemple (`saisie_TTK_exemple.json`).
- [H] Garde : pas de ligne « Client » tant que le client n'est pas connu ; cadre du logo Vitis vide ; logo BEBL repris de TTK.
- [H] `CLAUDE.md` racine créé et commité en local (à relire par Julien avant push).
- [H] Modèle Vitis : copie du modèle TTK, seul le titre du folio de garde change ; logo vide ; adresse société inchangée (C4 de 05).

## 30/11/2026 : cadrage de la machine vision 1 (chat Claude)
Source : `PROMPT_INITIAL_2026-11-30.md`.
- [D] Schéma de la machine vision 1 sous WinRelais 2.6 Expert, généré à 100 % par script Python, méthode TTK (folios par dizaine, bornes X + folio + « . » + n°, fils FFNN, couleurs IEC 60204-1, cartouche BEBL, release / old, contrôle par calcul, pas de note encadrée, pas d'aperçu image).
- [D] Modèle : copie du modèle TTK ; seuls titre, client et logo changent.
- [D] Périmètre : machine 1 seulement ; armoire, pupitre, borniers, câbles, nomenclature, implantation.
- [D] Coffret RS PRO 775-5338 (acier, IP66, 600 × 400 × 210, porte opaque). Hors armoire : RPi 5, mini PC vision, électrovannes. Pas de switch Ethernet, pas de colonne lumineuse.
- [D] DM860H dans l'armoire si la place le permet.
- [D] Arrivée 230 V mono par rallonge coupée ; différentiel 30 mA en tête ; un disjoncteur par prise et par alimentation.
- [D] Alimentations 48 V (2 × DM860H) et 24 V (EV bistables, 3 ou 4) ; ligne 5 V vers le PCB de la RPi (option principale) ; 2 prises en option (RPi, PC vision) ; choix au montage.
- [D] AU : contacteur Schneider déjà acheté, phase → AU (NC) → bobine → neutre ; pôles sur la puissance seule (48 V, 24 V). Pas de relais de sécurité, pas de réarmement, pas d'auto-maintien. Option : contact auxiliaire vers la RPi.
- [D] Un voyant intérieur et un voyant de porte, en 230 V. Voyants pilotés par la RPi sur le pupitre.
- [D] 2 moteurs pas-à-pas (translation, rotation du mandrin), 2 × JK-DM860H en 48 V ; ENA 1 = moteur libre ; PUL sur front descendant.
- [D] PCB indus avec MCP23017, sorties relais 5 V (caméra 1 sur un relais).
- [D] `memoire/` de tout le projet à la racine du dépôt de Tesnim (accord de Tesnim) ; `CLAUDE.md` racine.
- [D] Git : commits en anglais sans préfixe ; jamais de push sans accord de Julien ; ne pas toucher aux fichiers de Tesnim ni au dépôt TTK.
