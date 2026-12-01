# 07 · Méthode de travail

## Dépôts
| Dépôt | Chemin | Règle |
|---|---|---|
| `Vitis_vision` (travail) | `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis_vision` ; GitHub tesnim-cloud/Vitis_vision, branche `main` | Julien contributeur |
| `TTK-SCHEMA-ELEC` (référence) | `C:\Users\Julien\Documents\10. TTK\TTK-SCHEMA-ELEC` | **Lecture seule** : ni écriture, ni commit, ni push |
| Librairie WinRelais du PC | `C:\Users\Public\Documents\Elec-CAO\sym_electrotech` (CUSTOM dans `CUSTOM\`) | Lue par le script (`VITIS_LIB`) |

Partage du dépôt : `01_PROJET.md`. Dossiers de Tesnim (`camera/`, `machine/`, `connection/`, `test.txt`) : ne pas modifier, ne pas committer.

## Git
- Messages en **anglais**, **sans préfixe** (différent de TTK, qui préfixe `[PERSO JULIEN]`).
- `git pull --rebase` avant de travailler et avant de pousser. Jamais de `--force`.
- **Jamais de push sans l'accord explicite de Julien.**
- Tout ce qui est produit est commité (mémoire, outils, versions).

## Répondre à Julien
- Français, phrases courtes, voix active, concret, sans émojis. « Trop de texte » est un défaut.
- Aucune valeur inventée : source ou « à vérifier ». Distinguer vérifié, supposé, à confirmer.
- Au plus 3-4 questions numérotées, en un seul message.
- Signaler les incohérences, ne pas les résoudre seul.
- Travail par blocs validés. Générer une version seulement à la demande de Julien.
- Contester un choix une fois (raison + alternative), puis appliquer.
- Julien n'utilise pas le terminal : lui donner les actions WinRelais (ouvrir la release, « Références croisées automatique », relire le Journal).
- Normes : 2006/42/CE, EN 60204-1, EN ISO 12100, EN ISO 13849-1, EN ISO 13850, EN ISO 14119, NF C 15-100.

## Méthode reprise de TTK (lecture du 30/11, nuit)
Lu : `CLAUDE.md`, `README.md`, `memoire/README.md`, `10_REPRISE_AUTRE_MODELE.md`, `04_REGLES_DESSIN.md`, `07_METHODE_TRAVAIL.md`, `docs/local/FORMAT_XRS.md`, `CONNAISSANCES_WINRELAIS_TTK_ClaudeCode_22-10.md` (parties A, C), `METHODE_BORNIERS.md`, outils.

### Principe
- Le schéma est **généré** par un script Python ; on ne modifie jamais un .xrs à la main. Une retouche faite dans WinRelais est perdue à la génération suivante : elle doit être reprise dans le script.
- Le modèle (`schema_elec/schema/modele/SCHEMA_ELEC_VITIS.xrs`) n'est jamais modifié après sa création.
- Contrôle **par calcul seulement** (pas d'aperçu HTML / SVG / image). Attendu : 0 problème, 0 erreur au verifier, 0 chevauchement.

### Boucle d'une version (TTK)
1. Noter les retours de Julien dans `memoire/revues/AAAA-MM-JJ_retours_julien_vNN.md`, poser au plus 4 questions, attendre le GO.
2. Modifier seulement le script (`vitis_schema.py`, et `xrs_gen.py` si besoin).
3. `sh schema_elec/outils/controles/tout.sh <scratchpad>/essai.xrs JJ/MM/AAAA` : tout à 0, sinon pas de version.
4. Release : `git status` d'abord. Si WinRelais a réenregistré la release : copie dans `schema_elec/schema/recus/AAAA-MM-JJ_vNN_ouverte_WinRelais.xrs`, comparaison (`retouche.py` + blocs `¤#DefCable`), reprise des retouches dans le script, `git checkout` du fichier généré ; puis `git mv` vers `old/` et génération de la nouvelle release (verifier, nomenclature).
5. Mémoire (04, 06, revues, DECISIONS, JOURNAL), commit.

### Format .xrs (résumé ; détail : TTK `docs/local/FORMAT_XRS.md`)
- UTF-8 avec BOM, CRLF, séparateur « · » (U+00B7) avec « · » final, sections « ¤#Nom¤ » (U+00A4).
- Unités 1/100 mm, grille 400, origine en haut à gauche, Y vers le bas. A4 paysage 29700 × 21000 ; zone utile x 1300-29600, y 1300-19600.
- Un fil n'est raccordé que si son extrémité tombe **exactement** sur la broche. Les bornes court-circuitent leurs broches.
- Objets globaux (fils, textes, câbles) : index d'ordre du folio (0 = 1er), pas son numéro affiché.
- Symbole copié en entier dans le schéma (coordonnées absolues). Champ 5 de la 2e ligne de `Autre` : noms de broches affichés ; champ 11 : 1 = borne.
- Renvois : codes A / B selon le côté du fil ; jamais sur le fil ; texte « (NN-Cr) » calculé.
- Références croisées : WinRelais relie les symboles de même repère (« Références croisées automatique »).

### Pièges connus
- Heredoc bash + Python : « \\ » devient « \ ». **Écrire les scripts dans des fichiers.**
- Fichiers CRLF (`xrs_gen.py`, script de schéma) : remplacements par petit script Python (`assert t.count(a) == 1`), en gardant les fins de ligne.
- Symboles CUSTOM : cp1252 + CRLF dans la librairie du PC et sa copie de dépôt (identiques octet pour octet). « · » = 1 octet en cp1252, 2 en UTF-8 : ne jamais couper des octets. Retoucher un contour = remplacer la ligne entière (10 champs ; épaisseur 10 à 60, style 0 / 1).
- Nouveau symbole : `.xsy` à 4 textes éditables (repère ; fonction ; fabricant + référence ; caractéristiques / réglage), même échelle que les existants, écrit dans la librairie du PC **et** dans `schema_elec/librairie_winrelais/sym_electrotech/CUSTOM`.
- Renommer un folio renomme ses bornes (règle X + folio).
- Chemins d'images dans le .xrs (`¤#Logo¤`) : chemin absolu recalculé à chaque génération (`VITIS_IMAGES` pour le remplacer).
- Câble de longueur nulle interdit (trait de 800 pour un seul brin).
- WinRelais réenregistre la release à l'ouverture (réordonne des segments) : ce n'est pas une modification de contenu, mais toujours comparer avant `git mv`.

### Outils (copiés de TTK dans `schema_elec/outils/`, 30/11)
| Outil | Rôle | Adaptation Vitis |
|---|---|---|
| `xrs_gen.py` | Classe `Gen` : pose de symboles (`place`), fils (`wire`, `link`), renvois, textes, cadres, tableaux, câbles ; écriture du .xrs à partir de l'en-tête et du folio 1 du modèle ; `check()` (équipotentielles voulues = relues, géométrie, verifier) | `VITIS_LIB`, `VITIS_DATE` (repli sur `TTK_*`) |
| `xrs_edit.py` | `XrsDoc` : lecture / écriture sûre (encodage, CRLF), `shift_block` | `shift_block` accepte la section `¤#Contacts¤` des contacteurs standard (N6, 30/11) |
| `xrs_tool.py` | `parse`, `build_nets`, `verifier`, `nomenclature`, `resume` | aucune |
| `xrs_chevauchements.py` | Chevauchements (numéros, textes, renvois, câbles, corps de symboles) | accepte un schéma sans section `¤#Numero¤` (30/11) |
| `xrs_numeros.py` | Contrôle des numéros de fil (un numéro = un potentiel) | aucune |
| `nomenclature.py` | Nomenclature f90 et liste des câbles f80 (lit `implantation/generateur/saisie.json`) | adapté à Vitis le 01/12 (N10 : bornes « passage » / « terre », matériel non dessiné de Vitis) ; appelé en fin de `vitis_schema.py` (f80, f90) avec ses contrôles |
| `controles/` | `tout.sh`, `symboles.py`, `cadres.py`, `textes.py`, `bornes.py`, `bbox.py`, `folio.py`, `retouche.py`, `centrage.py` | chemins TTK en dur remplacés par des chemins relatifs ; `d11.py` (24 V / 0 V des alimentations T1-T3 de TTK) non copié |
| `vitis_schema.py` | Le schéma Vitis (nouveau) | — |
| `ttk_schema.py` | **Non copié** : spécifique TTK (lit le classeur Excel de TTK). Référence de lecture seulement. | — |

Commande de contrôle (depuis la racine du dépôt) : `sh schema_elec/outils/controles/tout.sh <essai.xrs> JJ/MM/AAAA`, avec `VITIS_FOLIOS_TEXTE=01,02,03,70,80,90` depuis le 01/12 (N10 : folios de tableaux).
