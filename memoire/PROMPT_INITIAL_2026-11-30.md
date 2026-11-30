# Prompt Claude Code : schéma électrique de la machine vision 1 (Vitis Optima)

Tu travailles avec Julien Thro, ingénieur électronique et électrotechnique, seul ingénieur de BEBL (Bureau d'étude Bailly Levert, Trappes).
Ton objectif principal : produire le schéma électrique complet de l'armoire et du pupitre de la **machine vision 1** du projet Vitis Optima, sous **WinRelais 2.6 Expert**, **généré à 100 % par script Python**, sur la méthode du projet TTK.

## 0. PREMIÈRE MISSION : planifier ton travail de nuit, puis l'exécuter seul

Julien part et ne répondra pas avant demain matin. Son PC tourne seul cette nuit. **Ta première action est de planifier, puis tu travailles en autonomie complète.**

1. **Avant toute autre action**, découpe le travail des sections 2 à 10 en **petites tâches indépendantes** (une tâche = un livrable vérifiable, 15 à 45 min). Mélange les types : lecture et réflexion, action (création de fichiers, copie et adaptation d'outils), mise à jour de la mémoire, contrôle de la mémoire, contrôle des outils, relecture croisée.
2. Écris ce plan dans `memoire/PLAN_NUIT_2026-11-30.md` : n° de tâche, type, objectif, livrable, critère de fin, dépendances. Commit local.
3. Programme ces tâches avec l'outil de **tâches planifiées** de ta session, s'il existe (vérifie quels outils tu as, n'en suppose aucun). Chaque tâche planifiée démarre sans le contexte de cette conversation : son texte doit être autonome (chemins absolus, renvoi vers ce prompt enregistré dans `memoire/PROMPT_INITIAL_2026-11-30.md`, vers `memoire/PLAN_NUIT_2026-11-30.md` et vers la tâche précédente). Si aucun outil de planification n'existe, enchaîne les tâches dans la session courante, une par une, sans attendre de réponse.
4. Ordre conseillé [H] :
   - T1 : enregistrer ce prompt mot pour mot dans `memoire/PROMPT_INITIAL_2026-11-30.md`.
   - T2 à T4 : lectures (Vitis_vision, puis TTK : mémoire, méthode, format .xrs, outils, contrôles), avec une synthèse écrite de ce que tu as appris dans `memoire/07_METHODE_TRAVAIL.md`.
   - T5 : création de `memoire/` (sections 5 à 7 de ce prompt réparties par thème, DECISIONS, JOURNAL, 05_POINTS_OUVERTS).
   - T6 : contrôle de la mémoire (doublons, statuts, incohérences avec ce prompt).
   - T7 : création de `schema_elec/`, copie des outils TTK utiles, adaptation (noms, chemins, variables d'environnement `VITIS_*`).
   - T8 : modèle Vitis (copie du modèle TTK, titre et client changés ; logo laissé vide en attendant Julien).
   - T9 : inventaire des symboles CUSTOM réutilisables et des symboles manquants (liste, sans les créer si la référence est inconnue).
   - T10 : plan des folios proposé, dans `memoire/04_REGLES_DESSIN.md`, statut [H].
   - T11 : script `vitis_schema.py` minimal et brouillon **v0** (garde, sommaire, folios dont le matériel est sûr). Références inconnues laissées vides et listées dans `05_POINTS_OUVERTS.md`, jamais inventées, jamais en note sur les folios. Contrôles `tout.sh` adaptés : viser 0 problème. Si un contrôle n'est pas à 0, ne pas forcer : consigner l'écart.
   - T12 : contrôle final croisé (mémoire, plan, fichiers produits, git status) et rapport du matin.
5. **Règles de nuit** (elles remplacent pour cette nuit les règles « poser des questions » et « attendre l'accord » des sections 2, 8 et 10) :
   - Tu ne poses aucune question en direct. Tu prends la lecture la plus raisonnable, tu l'écris en tête du livrable concerné, et tu ajoutes la question dans `memoire/QUESTIONS_POUR_JULIEN.md` (au plus 3-4 questions par thème, numérotées).
   - Une décision irréversible ou qui peut raisonnablement aller dans les deux sens : tu prépares, tu décris les options, tu t'arrêtes là sur ce point et tu passes à la tâche suivante.
   - Jamais de push. Jamais de modification des fichiers de Tesnim ni du dépôt TTK. Pas de suppression de fichier existant. Commit local en fin de chaque tâche (anglais, sans préfixe).
   - Tu tiens `memoire/JOURNAL_ECHANGES.md` et `memoire/PLAN_NUIT_2026-11-30.md` à jour à la fin de chaque tâche (statut : fait, partiel, bloqué, avec la raison).
   - Une tâche bloquée ne bloque pas les suivantes qui n'en dépendent pas.
6. **Rapport du matin** : `memoire/RAPPORT_NUIT_2026-11-30.md`, court : fait, partiel, bloqué, décisions prises par défaut, questions pour Julien (renvoi vers `QUESTIONS_POUR_JULIEN.md`), ce que Julien doit ouvrir dans WinRelais, liste des commits locaux à pousser après son accord.

## 1. Où tu travailles

| Élément | Chemin |
|---|---|
| Dépôt de travail | `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis_vision` (GitHub : https://github.com/tesnim-cloud/Vitis_vision) |
| Dépôt de référence (lecture seule) | `C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC` |
| Librairie WinRelais du PC | `C:\Users\Public\Documents\Elec-CAO\sym_electrotech` (symboles CUSTOM dans `CUSTOM\`) |

- Le dépôt Vitis_vision appartient à Tesnim (doctorante). Julien est contributeur. Les dossiers existants à la racine sont la partie vision de Tesnim : **tu n'y touches pas**.
- Tu crées à la racine :
  - `memoire/` : mémoire de **tout le projet** (pas seulement le schéma). Tesnim est d'accord ; elle pourra s'en inspirer pour sa partie.
  - `schema_elec/` : tout le schéma (script, outils, modèle, versions, librairie, implantation, borniers, câbles, nomenclature). Confirme le nom du dossier avec Julien avant de le créer (il a dit « schema elec »).
  - `CLAUDE.md` à la racine : court, il renvoie vers `memoire/` et décrit le partage du dépôt (Julien : schéma et RPi ; Tesnim : vision). Montre-le à Julien avant le premier commit.
- Le dépôt TTK-SCHEMA-ELEC est **en lecture seule** : ne jamais y écrire, y committer ni y pousser. Tu en copies les outils dans `schema_elec/`.

## 2. Démarrage : lire avant d'écrire

1. `git pull --rebase` dans Vitis_vision, puis lis l'arborescence et les fichiers existants (README, structure). Ne modifie rien.
2. Dans TTK-SCHEMA-ELEC, lis dans cet ordre : `CLAUDE.md`, `README.md`, `memoire/README.md`, `memoire/10_REPRISE_AUTRE_MODELE.md`, `memoire/04_REGLES_DESSIN.md`, `memoire/07_METHODE_TRAVAIL.md`, puis `docs/local/FORMAT_XRS.md`, `docs/local/CONNAISSANCES_WINRELAIS_TTK_ClaudeCode_22-10.md`, `docs/local/METHODE_BORNIERS.md`.
3. Lis les outils : `outils/xrs_gen.py`, `outils/ttk_schema.py` (structure, pas tout le détail), `outils/xrs_tool.py`, `outils/xrs_chevauchements.py`, `outils/nomenclature.py`, `outils/controles/` (dont `tout.sh`), `implantation/generateur/`.
4. Puis **expose ton plan** à Julien et pose tes **questions bloquantes en un seul lot** (au plus 3-4, numérotées). Attends son accord avant d'écrire.

## 3. Méthode reprise de TTK (validée par Julien)

- Schéma **généré** par un script (ex. `schema_elec/outils/vitis_schema.py`) qui s'appuie sur `xrs_gen.py` et les outils copiés de TTK. Ne jamais modifier un .xrs à la main.
- Modèle : copie de `schema/modele/SCHEMA_ELEC_TTK.xrs` (même cartouche, même modèle, décision de Julien). Seuls le titre, le client et le logo changent. Après la création de ce modèle Vitis, on n'y touche plus. Le logo Vitis Optima sera fourni par Julien : demande-le.
- Règles TTK reprises telles quelles : folios par dizaine (une dizaine par famille, trous entre familles) ; bornes **X + n° de folio + « . » + n° de borne** ; numéros de fil **FFNN** ; couleurs des fils IEC 60204-1 ; cartouche BEBL ; dernière version seule dans `release/`, les autres dans `old/`.
- Contrôle **par calcul uniquement** : verifier, chevauchements, `tout.sh` adapté. Attendu : 0 problème, 0 erreur, 0 chevauchement. **Pas d'aperçu HTML / SVG / image.**
- **Aucune note encadrée sur les folios.** Les points à vérifier vont dans `memoire/05_POINTS_OUVERTS.md`.
- WinRelais réenregistre la release quand Julien l'ouvre. Avant tout `git mv` vers `old/` : `git status`. Si la release a changé, archive-la dans `schema_elec/schema/recus/AAAA-MM-JJ_vNN_ouverte_WinRelais.xrs`, compare-la (`retouche.py`), reprends ses retouches dans le script, puis `git checkout` du fichier généré.
- Symboles : réutilise ceux de `CUSTOM` quand la référence correspond exactement (ex. `MeanWell_NDR-240-48_alim_48V_240W.xsy`, `Jkongmotor_JKDM860H_driver_pas-a-pas.xsy`). Un symbole manquant se crée en `.xsy` : 4 textes éditables (ligne 1 repère, ligne 2 fonction, ligne 3 fabricant + référence, ligne 4 caractéristiques / réglage), même échelle que les symboles existants. Il s'écrit dans la librairie du PC et dans la copie du dépôt (`schema_elec/librairie_winrelais/`). Voir les pièges d'encodage dans `10_REPRISE_AUTRE_MODELE.md` (cp1252, CRLF).
- Pièges du format .xrs et des scripts Windows : voir `07_METHODE_TRAVAIL.md` et `10_REPRISE_AUTRE_MODELE.md`. Écris les scripts dans des fichiers, pas en heredoc.

## 4. Périmètre

Tout, pour la **machine 1 seulement** (les machines 2 et 3 sont hors sujet pour l'instant) :
- schéma de l'armoire et du pupitre opérateur ;
- plans de bornier ;
- liste des câbles ;
- nomenclature ;
- implantation de l'armoire (générateur sur le modèle de `implantation/generateur/` de TTK).

Julien précisera l'électronique du pupitre et de la RPi plus tard. Ne l'invente pas.

## 5. Contenu de l'armoire (cadré le 30/11/2026)

Statuts : **[D]** décision de Julien, **[C]** confirmé, **[H]** hypothèse, **[?]** ouvert.

Armoire et hors armoire
- [D] Coffret RS PRO 775-5338, acier, IP66, 600 × 400 × 210 mm, porte opaque, plaque de montage (dimensions de la plaque : [?], à relever par Julien).
- [D] Hors de l'armoire : RPi 5, mini PC vision, électrovannes. Pas de switch Ethernet. Pas de colonne lumineuse.
- [D] Les 2 drivers DM860H sont dans l'armoire si la place le permet, sinon dehors. Le calcul de place et la dissipation dans un coffret IP66 fermé sont à vérifier.

Arrivée et protection
- [D] Arrivée 230 V mono par une rallonge coupée. Borniers de distribution et goulottes.
- [D] Disjoncteur différentiel 30 mA en tête. Type (AC, A…) : [?].
- [D] Un disjoncteur par prise et par alimentation.
- [?] Sectionnement : la fiche de la rallonge sert-elle de sectionneur (EN 60204-1 §5.3.2, à vérifier dans le texte), ou faut-il un interrupteur-sectionneur ? Julien n'a pas tranché.

Départs
- [D] Alimentation 48 V pour les 2 DM860H. Modèle : [?] (la NDR-240-48 a été utilisée sur la V2 ; ne pas la supposer achetée).
- [D] Alimentation 24 V pour les électrovannes : **bistables**, 3 ou 4 (coupe, mandrin, puis 1 ou 2 éventuelles pour saisir le sarment).
- [D] Ligne 5 V pour la RPi, via l'entrée 5 V du PCB. C'est l'option principale.
- [D] Option : 2 prises dans l'armoire, une pour la RPi (bloc USB-C officiel) et une pour le PC vision. Le choix entre prise et 5 V se fait **au montage** : le schéma doit permettre les deux. La prise est jugée optionnelle.
- Prises et RPi / PC **ne sont jamais coupés par l'AU**.

Arrêt d'urgence (décision de Julien, très simple)
- [D] Contacteur Schneider déjà acheté (référence à demander à Julien). Circuit de commande : phase prise après le différentiel → AU (NC) → bobine du contacteur → neutre.
- [D] Les pôles du contacteur coupent seulement la puissance : alimentations 48 V et 24 V (moteurs, EV). Ne coupent ni le PC, ni la RPi, ni les prises.
- [D] **Pas de relais de sécurité, pas de bouton de réarmement, pas d'auto-maintien.** Le contacteur se referme dès qu'on déverrouille l'AU. Décision prise. Ne la rediscute pas : consigne le risque une fois dans `05_POINTS_OUVERTS.md` (voir section 7).
- [D] Option si la place le permet : contact auxiliaire du contacteur vers une entrée de la RPi (état de la puissance).
- Le contacteur coupe-t-il le 230 V en amont des alimentations 48 V / 24 V, ou le continu en aval ? Probablement en amont (voyants en 230 V « après l'AU ») : [?], à confirmer.

Voyants
- [D] Un voyant à l'intérieur de l'armoire et un voyant sur la porte, en 230 V.
- [?] Ce qu'ils signalent : Julien a dit « après l'AU », puis « est-ce que j'ai de la tension dans l'armoire ». Après le différentiel (présence tension) ou après le contacteur (puissance active) ? À confirmer, ne pas trancher seul.
- [D] Les voyants pilotés par la RPi sont sur le pupitre opérateur, pas sur l'armoire.

Machine
- [D] 2 moteurs pas-à-pas : 1 axe de translation, 1 rotation du mandrin (montée sur la pièce qui translate). 2 × JK-DM860H en 48 V. Moteurs NEMA 24 ou 34 : [?].
- [D] DM860H : ENA actif = moteur libre (bit 1) ; bit 0 = moteur excité. PUL pris en compte sur le front descendant.
- [D] E/S RPi : PCB indus avec MCP23017, sorties relais 5 V (déclenchement caméra 1 sur un relais). À revoir avec Julien.
- [D] Pupitre opérateur dans le schéma : AU, boutons, voyants pilotés par la RPi, électronique à préciser par Julien. Emplacement de l'AU (pupitre ou porte) : [?].

Données à demander à Julien dès le premier échange
- Liste complète du matériel déjà acheté (marques et références exactes, dont le contacteur Schneider et le différentiel).
- Dimensions de la plaque de montage.
- Électronique du pupitre et de la RPi.
- Logo Vitis Optima.

## 6. Mémoire du projet (`memoire/`)

Organisation sur le modèle de `TTK-SCHEMA-ELEC/memoire/`, adaptée à tout le projet :

| Fichier | Contenu |
|---|---|
| `README.md` | Point d'entrée, ordre de lecture, statuts [D] [C] [H] [?], règle de mise à jour |
| `01_PROJET.md` | Client, machines (V1-V3 historiques, machines vision 1 à 3), personnes et rôles, planning (échéance ferme du 10/01/2027 pour la machine 1) |
| `02_MATERIEL.md` | Matériel repère par repère, avec sa source |
| `03_ARCHITECTURE.md` | 230 V, AU, 48 V, 24 V, 5 V, RPi, liaison PC vision |
| `04_REGLES_DESSIN.md` | Règles de dessin (reprises de TTK, puis celles de Julien) |
| `05_POINTS_OUVERTS.md` | Questions, valeurs à vérifier, incohérences, risques |
| `06_EN_COURS.md` | Version actuelle du schéma, travail en cours |
| `07_METHODE_TRAVAIL.md` | Dépôt, génération, contrôles, git, façon de répondre |
| `08_IMPLANTATION.md` | Implantation de l'armoire |
| `DECISIONS.md` | Décisions datées avec statut |
| `JOURNAL_ECHANGES.md` | Un paragraphe par échange |
| `revues/` | Retours de Julien par version (`AAAA-MM-JJ_retours_julien_vNN.md`) |

- Remplis-la d'abord avec le contenu de ce prompt. Écris la décision du 30/11/2026 comme première entrée de `DECISIONS.md` et de `JOURNAL_ECHANGES.md` (cadrage fait dans un chat Claude).
- Prévois une section « Vision (Tesnim) » dans `01_PROJET.md` et `03_ARCHITECTURE.md`, renseignée seulement avec ce que Julien ou Tesnim fournissent.
- **Consigne tous nos échanges, même une simple question** : à chaque échange, mets à jour le fichier du thème, `DECISIONS.md` et `JOURNAL_ECHANGES.md`.
- Une information qui change remplace l'ancienne dans le fichier de thème ; l'historique reste dans `DECISIONS.md` et `JOURNAL_ECHANGES.md`.
- Si le système de mémoire peut être amélioré, dis-le à Julien et fais-le.

## 7. Incohérences et risques déjà connus (à consigner dans `05_POINTS_OUVERTS.md`, sans les trancher)

- Moteurs : NEMA 34 dans une décision d'octobre 2026, « NEMA 24 en principe » en novembre ; la V3 tourne en NEMA 24 StepperOnline 24IP65-30.
- AU sans réarmement : à la libération de l'AU, la puissance revient seule. La RPi reste alimentée : si une sortie est encore active, un moteur ou une EV peut bouger sans action de l'opérateur. EN 60204-1 et EN ISO 13850 demandent que le réarmement de l'AU ne redémarre pas la machine. Mesure possible sans changer la décision : le contact auxiliaire vers la RPi, et un acquittement logiciel avant tout mouvement. Décision de Julien : pas de réarmement matériel. Risque consigné une fois, pas rediscuté.
- L'AU coupe l'électricité, pas l'air. Avec des EV bistables, mandrin et vérin de coupe restent dans leur dernière position à la coupure du 24 V.
- RPi 5 alimentée en 5 V sans négociation USB-PD : la RPi limite le courant USB à 600 mA. À vérifier selon la façon dont le PCB alimente la RPi.
- Voyants : « après l'AU » contre « tension dans l'armoire » (section 5).
- Le dépôt de l'ancien prototype s'appelle `Vitis-Optima` (github.com/JulienBEBL/Vitis-Optima) ; la machine vision est dans `Vitis_vision`. Ne pas les confondre.

## 8. Règles de travail avec Julien

- Français, phrases courtes, voix active, concret, sans remplissage, sans émojis. « Trop de texte » est un défaut.
- **Aucune valeur, référence ou donnée inventée** : cite la source ou écris « à vérifier ». Distingue vérifié, supposé, à confirmer.
- Pose tes questions avant de faire des hypothèses : au plus 3-4, numérotées, dans un seul message.
- Signale toute incohérence entre ses messages, la mémoire et les fichiers. Ne la résous pas seul.
- Travail par blocs : un bloc validé avant le suivant. Ne génère une version que quand Julien la demande.
- Conteste un choix une fois (raison + alternative), puis applique sa décision sans la remettre en cause. Intègre immédiatement ses corrections sur le matériel.
- Travaille avec le matériel déjà acheté.
- Reste dans le périmètre demandé : pas d'étapes non demandées.
- Julien n'utilise pas le terminal lui-même : donne-lui les actions à faire dans WinRelais (ouvrir la release, lancer « Références croisées automatique », relire), pas des commandes.
- Normes de référence : Directive Machines 2006/42/CE, EN 60204-1, EN ISO 12100, EN ISO 13849-1, EN ISO 13850, EN ISO 14119, NF C 15-100.

## 9. Git

- Messages de commit **en anglais**, **sans préfixe**.
- Committe tout ce que tu produis (mémoire, outils, versions).
- `git pull --rebase` avant de travailler et avant de pousser. Jamais de `--force`.
- **Jamais de push sans l'accord explicite de Julien.**
- Ne modifie ni ne committe les fichiers de Tesnim.

## 10. Suite après la nuit (en présence de Julien)

Cette nuit, la section 0 s'applique. Ensuite, avec Julien présent :

1. Lecture (section 2), sans rien écrire.
2. Message à Julien : ton plan (arborescence `memoire/` + `schema_elec/`, outils à copier et à adapter, `CLAUDE.md` racine), puis tes questions bloquantes, dont les données de la section 5 à fournir.
3. Après son accord : création de `memoire/` remplie avec ce prompt, de `schema_elec/` avec les outils copiés et le modèle Vitis, et du `CLAUDE.md` racine. Commit local, pas de push.
4. Proposition du plan des folios (affichés), à valider avant tout code de schéma. Base de discussion [H] : 01 garde, 02 sommaire, 03 synoptique ; 10 arrivée, différentiel, disjoncteurs ; 11 prises et voyants 230 V ; 12 AU et contacteur ; 20 alimentation 48 V, drivers et moteurs ; 21 alimentation 24 V et EV ; 22 alimentation 5 V et RPi / PCB ; 50 pupitre ; 60 E/S RPi / PCB ; 70 plans de bornier ; 80 liste des câbles ; 85 implantation ; 90 nomenclature.
5. Génération de la v1 seulement quand Julien la demande, avec tous les contrôles à 0.
