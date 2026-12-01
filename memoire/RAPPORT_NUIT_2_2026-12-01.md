# Rapport de la nuit n° 2 (30/11 au 01/12/2026)

Suivi détaillé, tâche par tâche : `SUIVI_NUIT_2026-11-30.md`.

## Fait (12 tâches sur 12)
- Contexte des prototypes : `09_HISTORIQUE_PROTOTYPES.md` (client, principe, V1-V3), `10_CODE_RPI_PROTOTYPES.md` (brochage MCP23017 / GPIO, DM860H, timings), `11_CONTEXTE_CODE.md` (contrôle RPi, liaison RPi ↔ PC en options non tranchées, entrées de la vision). 01, 02, 03, 05 complétés.
- Un `CLAUDE.md` court dans chaque dossier de Julien ; CLAUDE.md racine à jour. Aucun dans les dossiers de Tesnim.
- Choix par défaut simples pour B1-B10 et B14-B15 (05) ; spécification v1 des folios (04).
- Folios dessinés : 10 (arrivée, différentiel, pôles KM1, disjoncteurs), 11 (5 V, prises en option, voyants), 12 (AU, bobine KM1, contact aux. en option), 20 (48 V, U1 / U2 DM860H, M1 / M2), 21 (24 V électrovannes), 22 (5 V RPi). Générés : 70 (borniers), 80 (câbles), 90 (nomenclature). Sommaire et synoptique à jour.
- Contrôle croisé avec TTK v46 (N11) : 3 erreurs corrigées (couleur des fils de commande CC, repère de la bobine KM1, date du cartouche).
- **Brouillon v1** : `schema_elec\schema\generes\brouillon\VITIS_2026-12-01_v1.xrs` + `_verification.md`. 12 folios, 58 symboles, 181 fils, 18 renvois, 36 bornes, 9 câbles. `tout.sh` : 0 problème, 0 erreur au verifier, chevauchements 0, cadres 0, textes 0, bornes 0, CUSTOM 0.
  - 25 attentions au verifier, voulues : 24 fils en attente (côté PCB de la RPi, arrivée, blindages côté moteur) + KM1 sur 3 éléments (comme TTK).

## Partiel ou bloqué
- **f60 (E/S de la RPi) non dessiné** : électronique du PCB inconnue (tensions des relais, des EV, entrées des drivers). Bloqué par ta liste (thème 2.4).
- Références : rien inventé. Tout est « à vérifier » / « à définir » sauf les DM860H et le coffret RS PRO 775-5338.
- Implantation (plaque) : non faite, dimensions inconnues.
- Aucune tâche interrompue ou reportée à rattraper (N12).

## Choix [H] pris cette nuit
Tous dans `DECISIONS.md` (sections N4 à N11), réversibles. Les principaux :
- Différentiel 30 mA type A en tête ; la fiche sectionne (pas de QS1) ; contacteur KM1 bipolaire en amont des alimentations 48 V / 24 V.
- Voyants H1 / H2 « présence tension » derrière un disjoncteur QF7 ; AU S1 sur le pupitre +P1.
- Alimentations G1 48 V, G2 24 V (électrovannes), G3 5 V (RPi), symbole standard en attendant les références.
- N à gauche partout ; borne .11 = 0 V, .12 = + ; fils de commande CC en bleu foncé, 48 V et phases moteurs en noir.
- Nouveau symbole générique `CUSTOM\Moteur_pas-a-pas_bipolaire_generique.xsy` (dépôt **et** librairie du PC, identiques).

## Questions
`QUESTIONS_POUR_JULIEN.md` : 6 thèmes, 20 questions. Les plus urgentes : liste du matériel (thème 2.1), électronique du PCB (2.4), validation en bloc des choix électriques (thème 3).

## À ouvrir dans WinRelais
1. `schema_elec\schema\generes\brouillon\VITIS_2026-12-01_v1.xrs`.
2. Lancer « Références croisées automatique » (KM1 : pôles f10, bobine et contact f12), puis lire le Journal.
3. Regarder dans l'ordre : f10, f11, f12 (puissance et AU), f20 (moteurs), f21, f22, puis f70, f80, f90.
4. WinRelais réenregistre le fichier à l'ouverture : normal, je comparerai avant toute suite.

## Contrôles de fin (N12)
- Dépôt TTK : `git status` vide. Dépôt des prototypes `Vitis-Optima` : `git status` vide.
- Fichiers de Tesnim (`camera/`, `machine/`, `connection/`, `test.txt`) : aucune différence depuis `73ae75c`.
- Push : `git pull --rebase` (déjà à jour), puis `git push origin main` réussi le 01/12 vers 05:45 (`73ae75c..f8f8c26`, nuits n° 1 et n° 2), sans `--force`. Ce dernier commit (résultat du push) est poussé à part.

## Commits (nuit n° 2, du plus ancien au plus récent)
Les commits de la nuit n° 1 (`df9aad9` à `6e9ff47`) partent dans le même push.
- `52f29ba` Record Julien's evening feedback and night 2 tracking file
- `2d6d884` Mark night 2 task N1 in progress
- `f32c8d7` Add prototype history (09) and complete client and machines in 01
- `5a1cb63` Close night 2 task N1: tracking, journal, questions, index
- `53fd3c6` Fix N1 end time in night 2 tracking
- `f591fb4` Mark night 2 task N2 in progress
- `cfae8c9` Add prototype RPi code notes (10): pinout, drivers, timings, service
- `d05aa2a` Add facts observed in prototype code to 02 and 03, index 10
- `fcb8045` Close night 2 task N2: tracking, journal, question
- `df57b7f` Mark night 2 task N3 in progress
- `bdc26ab` Add code context notes (11): RPi control, RPi-PC link options, vision inputs
- `9b15e04` Add RPi code, RPi-PC link and vision context to architecture (03)
- `b8fe250` Report prototype and vision gaps to open points (05)
- `55e21cb` Close night 2 task N3: tracking, journal, questions, index
- `53ec451` Mark night 2 task N4 in progress
- `c3a9747` Add short CLAUDE.md to memoire and schema_elec folders
- `7c8c4ef` Update root CLAUDE.md: repo purpose, links to notes 09-11, folder CLAUDE.md
- `39e75d9` Close night 2 task N4: tracking, journal, decision, question
- `185dbe0` Fix N4 end time in night 2 tracking
- `29915a2` Mark night 2 task N5 in progress
- `189cd5b` Record default choices for open points B1-B10 and new B14
- `55c78d2` Add v1 specification of folios 10-12 and 20-22; add QF7 to equipment list
- `415519c` Close night 2 task N5: tracking, journal, questions
- `7c6c2e4` Mark night 2 task N6 in progress
- `ec18567` Accept the Contacts section of standard contactor symbols when shifting a block
- `0f20776` Draw folio 10 (incoming supply, RCD, contactor poles, 48 V and 24 V breakers) and folio 11 (5 V breaker, optional sockets, control and indicator lamps)
- `b818876` Close night 2 task N6: tracking, decisions, journal, current work
- `e0d7d6b` Mark night 2 task N7 in progress
- `e1b746f` Draw folio 12: emergency stop S1 on the desk, KM1 coil, optional KM1 auxiliary contact to the RPi
- `5b54a6a` Close night 2 task N7: tracking, decisions, journal, current work; reset N8 and N9 wrongly marked done
- `00d73e8` Mark night 2 task N8 in progress
- `ec3693d` Add generic bipolar stepper motor symbol (copy of the 34IP65-85 without manufacturer, reference or wire colours)
- `b36d80d` Draw folio 20: 48 V supply G1, drivers U1 / U2 (JK-DM860H), motors M1 / M2 through X20.11-25 and W3 / W4, step signals through X20.31-46 and W5 / W6 to the RPi
- `d19e906` Close night 2 task N8: tracking, decisions, journal, current work, open point B15 (cable shields)
- `5fae0ca` Mark night 2 task N9 in progress
- `92318cc` Draw folios 21 and 22: 24 V supply G2 and 5 V supply G3, terminals X21.11-12 / X22.11-12 (0 V left, + right), cables W7 / W8 to the RPi PCB, wires left open on the PCB side
- `fd6240d` Close night 2 task N9: tracking, decisions, journal, current work, drawing spec note for folios 21 and 22
- `31689ed` Mark night 2 task N10 in progress
- `bb7a924` Fill Vitis saisie.json from the drawn folios: 36 terminals in groups by cable, earth terminals, cables W1 to W9 (types, references, lengths, rails left to define)
- `f5e17da` Adapt nomenclature.py to Vitis: terminals by symbol (feed-through or earth, references to check), Vitis material not drawn (cabinet, K1, YV1 to YV4, accessories), no junction box
- `ce19cc6` Generate folios 70 (terminal plans read back from the written file), 80 (cable list) and 90 (bill of materials); synoptic up to date (G3, S1 on +P1, W2 link)
- `e7637a7` Close night 2 task N10: tracking, decisions, journal, current work, method and implantation notes
- `4bf3303` Check texts of table folios 70, 80, 90 by default in tout.sh
- `68437d9` Start night 2 task N11: status in progress
- `2741ec5` Align the repere of slave symbols to the left (KM1 coil repere was centred by its library symbol)
- `395cb97` Use dark blue control wire types for driver signals, KM1 auxiliary contact and the RPi 5 V (black stays for 48 V power and motor phases)
- `04a2db6` Write the Vitis creation date (30/11/2026) in the title block instead of the TTK template date
- `c1d6341` Close night 2 task N11: cross-check report, questions, journal and current work
- `c217d65` Fix N11 tracking line time and question list spacing
- `9993198` Mark night 2 task N12 in progress
- `c3faa4a` Generate draft v1 (12 folios, all controls at 0) with its verifier report
- + le commit de clôture de N12 (ce rapport, suivi, journal).
