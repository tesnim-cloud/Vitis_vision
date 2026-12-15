# rpi/memoire/ : mémoire de la partie RPi

Mémoire propre au code de contrôle de la Raspberry Pi 5 (machine vision 1). Responsable : Julien.
Elle complète `memoire/` (projet entier) sans la recopier : on renvoie vers `memoire/` plutôt que de dupliquer.
Créée le 10/12/2026 par une tâche planifiée (Claude Code, sans Julien). Décision : `memoire/DECISIONS.md`, 09/12/2026 (soir).

## Ordre de lecture
| Fichier | Contenu |
|---|---|
| [JOURNAL.md](JOURNAL.md) | Échanges avec Julien sur la RPi, le plus récent en haut |
| [EXIGENCES.md](EXIGENCES.md) | Ce que le code RPi doit faire, avec statut et source |
| [AVANCEMENT.md](AVANCEMENT.md) | Fait / en cours / à faire / bloqué pour `rpi/`, daté |
| [SUIVI_TESNIM.md](SUIVI_TESNIM.md) | Avancement de Tesnim vu depuis la RPi (lecture seule) |
| [QUESTIONS.md](QUESTIONS.md) | Questions ouvertes de la RPi (au plus 4) |
| [OPTIMISATION_SYSTEME.md](OPTIMISATION_SYSTEME.md) | Services et réglages de l'OS à désactiver (candidats, relevé, questions) |

Puis, dans `memoire/` : `11_CONTEXTE_CODE.md` § 6 (cadrage du 09/12), `10_CODE_RPI_PROTOTYPES.md` (brochage, drivers, timings), `05_POINTS_OUVERTS.md` (B11, C13 à C19, D1).

## Statuts
[D] décision de Julien ; [C] confirmé (document, fournisseur, essai) ; [H] hypothèse de l'assistant ; [?] ouvert.

## Règle de mise à jour
- Chaque échange avec Julien sur la RPi : un paragraphe en haut de `JOURNAL.md`, même pour une simple question.
- Une décision : dans `EXIGENCES.md` (ou le fichier du thème) **et** dans `memoire/DECISIONS.md`. Une ligne aussi dans `memoire/JOURNAL_ECHANGES.md`.
- `AVANCEMENT.md` : mis à jour à chaque étape (date en tête du tableau).
- `SUIVI_TESNIM.md` : relu après chaque `git pull` ; on ne modifie rien chez Tesnim.
- Aucune valeur inventée : source citée, ou « à vérifier ».
- Règle n° 1 : code, scripts et essais dans `rpi/` seulement ; rien dans `camera/`, `machine/`, `connection/`, `vitis_ihm/`.
