# Questions pour Julien

Questions de la nuit du 30/11/2026 (règle de nuit : pas de question en direct). Au plus 3-4 par thème, numérotées.
Pour chaque question : lecture prise par défaut cette nuit. Réponses à reporter dans le fichier du thème, `DECISIONS.md` et `JOURNAL_ECHANGES.md`.

## Thème 1 : dépôt et organisation
Réglé le 30/11 au soir : `schema_elec/` validé ; CLAUDE.md à la racine et dans chaque dossier ; Tesnim prévenue ; push final autorisé.
1. CLAUDE.md dans les dossiers de Tesnim (`camera/`, `machine/`, `connection/`) : à proposer à Tesnim, ou à elle de les écrire ? *Défaut : aucun (règle « ne pas modifier » ; N4, nuit n° 2).*

## Thème 2 : données à fournir (Julien les envoie le 01/12 ; la nuit n° 2 dessine sans, choix [H] simples)
1. Liste du matériel déjà acheté, avec marques et références exactes (contacteur Schneider, différentiel, disjoncteurs, alimentations, voyants, AU, borniers, électrovannes).
2. Dimensions de la plaque de montage du RS PRO 775-5338.
3. Logo Vitis Optima (fichier image) et nom du client pour la page de garde.
4. Électronique du pupitre et de la RPi (PCB, MCP23017, relais, entrées, niveau des signaux vers les DM860H).

## Thème 3 : choix électriques non tranchés
1. Voyants H1 / H2 : présence tension (après le différentiel) ou puissance active (après le contacteur) ? *Défaut v1 (N5) : présence tension, après un disjoncteur QF7 « commande et voyants ».*
2. Contacteur : coupe le 230 V en amont des alimentations 48 V / 24 V (probable) ou le continu en aval ? *Défaut v1 (N5) : amont, 2 pôles L + N entre QF1 et QF2 / QF3.*
3. Sectionnement : fiche de la rallonge ou interrupteur-sectionneur ? *Défaut v1 (N5) : la fiche sectionne, pas de QS1.*
4. AU : sur le pupitre ou sur la porte ? *Défaut v1 (N5) : pupitre +P1.* Autres choix par défaut (différentiel type A, NEMA 24, DM860H dedans, signaux 5 V, alimentation 5 V dédiée, Ethernet direct, 0 V flottants) : `DECISIONS.md` (N5), à valider en bloc ?

## Thème 4 : schéma
1. Plan des folios proposé dans `04_REGLES_DESSIN.md` [H] : validé tel quel ? Je garde les numéros internes = numéros affichés (pas de table `NUMFOL` comme sur TTK).
2. Repères proposés dans `02_MATERIEL.md` [H] (QF1 différentiel, KM1 contacteur, G1 / G2 / G3 alimentations, U1 / U2 drivers, YV1 à YV4 électrovannes, K1 RPi) : d'accord ? Sur TTK les alimentations étaient T1 à T3 ; ici G (IEC 81346-2, source d'énergie).
3. (N11) Couleurs : j'ai mis les signaux PUL / DIR / ENA, le contact aux. KM1 et le 5 V de la RPi en bleu foncé (commande CC, IEC 60204-1, comme TTK), avec le type « Commande 24VDC » / « 0V ». Créer un type de fil « 5 V » dans WinRelais, ou garder ces types ? *Défaut : garder (seule la couleur compte).*
4. (N11) G1 (48 V) et G3 (5 V) utilisent le symbole standard « Alim 230ac_24dc » : broches nommées « 24V » / « 0V » (le plan de bornier écrit « -G3:24V » pour le + 5 V). Remplacé par le symbole de la vraie alimentation dès la référence connue (05 A6) ? *Défaut : oui ; en attendant, noms masqués sur G1 / G3.*

## Thème 5 : contexte des prototypes (nuit n° 2, N1 ; détail : `09_HISTORIQUE_PROTOTYPES.md`)
1. La machine sert-elle au greffage de la vigne (poste fille = greffon, poste mère = porte-greffe) ? Le mot n'est pas écrit dans `Vitis-Optima`. *Défaut : lecture [H] notée dans 09, rien de plus.*
2. Les prototypes V2 / V3 avaient des EV à 1 bobine (relais à 0 = mandrin ouvert, état sûr). La machine vision passe aux bistables : voulu, sachant qu'à l'AU l'organe reste en place ? *Défaut : bistables, comme décidé le 30/11.*
3. (N2) Le PCB Clean and Protech des prototypes a 8 relais (6 sur MCP 0x24 + 2 en GPIO 16 / 20). 4 EV bistables prennent 8 relais, la caméra 1 un de plus. Même PCB sur la machine vision, ou un autre ? *Défaut : rien supposé ; voir `10_CODE_RPI_PROTOTYPES.md`.*

## Thème 7 : code de contrôle RPi 5 (09/12 ; détail : `11_CONTEXTE_CODE.md` § 6)
Réglé le 09/12 : répartition (PC maître, RPi exécutant), protocole écrit par Tesnim, rotation (260°, angle inconnu, raccord tournant), contact aux. AU, aucun voyant, pas de mouvement simultané. Restent :
Réglé le 09/12 (soir) : PCB Clean and Protech, EV des prototypes en 24 V CC, pas de relais caméra, vis de pas 1,5 mm, précision 0,1 mm visée, protocole de Tesnim en parallèle.
1. EV « les mêmes » : 1 bobine comme V2 / V3 (relais à 0 = mandrin ouvert, lame haute) ?
2. Translation : type des 3 capteurs (galet NO comme la V3 ?) ; le capteur intermédiaire sert-il d'origine ? Vis trapézoïdale ou à billes (jeu) ? Rotation : réducteur ? précision en degrés ?
3. Livrables au 10/01/2027 : code RPi en service, document d'interface pour Tesnim, faux matériel pour essais sur PC ? Le protocole de Tesnim arrive quand ? En attendant, je fixe la liste des ordres et des états de la RPi pour qu'elle s'en serve ?
4. Essais : quand un banc (PCB + drivers + moteurs) ou la machine est-il disponible ? Mode manuel sans PC (maintenance par SSH) ?

## Thème 6 : code RPi, liaison RPi ↔ PC, vision (nuit n° 2, N3 ; détail : `11_CONTEXTE_CODE.md`)
1. Liaison RPi ↔ PC vision : câble Ethernet direct + TCP (esquissé par Tesnim dans `rotation.py`), ou autre ? *Défaut : rien au schéma (RPi et PC hors armoire).*
2. Caméra : déclenchée par un relais du PCB (entrée matérielle de la Basler) ou par logiciel depuis le PC (comme le code actuel de Tesnim) ? *Défaut : relais gardé comme décidé, à confirmer avec Tesnim.*
3. Rétro-éclairage de la vision : alimenté et commandé depuis l'armoire ? *Défaut : non dessiné.*
4. Une ou deux caméras sur la machine vision 1 ? *Défaut : une (« caméra 1 »).*
