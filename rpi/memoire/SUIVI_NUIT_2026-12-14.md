# Suivi de la nuit du 14 au 15/12/2026

Une ligne par tâche, mise à jour par la tâche elle-même. Plan : `PLAN_NUIT_2026-12-14.md`.
États : à faire, en cours, fait, partiel (reste : …), bloqué (raison : …).

| N° | Heure prévue | Tâche | État | Début | Fin | Commit | Notes |
|---|---|---|---|---|---|---|---|
| N1 | 20:00 | Commit du travail du jour | fait | 20:01 | 20:05 | 2ae5a80 | 226 tests OK (235 s). Code du jour déjà commité par la session de jour (fe1c6c4, efa0d99) ; commit N1 = mémoire (DECISIONS, JOURNAL_ECHANGES, AVANCEMENT, JOURNAL) + consigne, plan, suivi. Ce suivi (ligne N1) reste à commiter par N2. |
| N2 | 20:30 | Relecture du fichier de Tesnim | fait | 20:31 | 20:55 | (ce commit, voir log) | `RELECTURE_SERVEUR_TESNIM.md` : 24 écarts (3 critiques, 8 importants, 13 mineurs), 7 reproduits en simulation sur son fichier seul. Message pour Tesnim en fin de fichier. 226 tests OK. |
| N3 | 21:30 | Architecture autour du fichier de Tesnim | à faire | | | | |
| N4 | 23:30 | tx_pulse dans le programme | à faire | | | | |
| N5 | 01:00 | Schéma v2 | à faire | | | | |
| N6 | 06:30 | Mémoire, rapport du matin | à faire | | | | |

## Choix [H]
- N2 : gravité « critique » = sécurité ou RPi bloquée jusqu'au redémarrage. Essais faits sur le seul fichier de Tesnim (son `MaterielSimule`), script hors dépôt (scratchpad), pour ne rien ajouter qui ne soit demandé.

## Questions pour Julien
1. (N2, écart n° 8) Origine en une seule passe chez Tesnim (pas d'approche lente ni de confirmation). On ajoute 2 passes dans `ServiceVitis._origine`, ou on attend sa prochaine version ?
2. (N2, écart n° 13) ACK envoyé pour les ordres 0 et 8 : on écrit « ACK facultatif » dans le protocole, ou on lui demande de l'enlever ?

## Notes
- N1 (20:01) : aucune session de jour active (derniers fichiers modifiés à 17:59), pas de verrou. Rien de `schema_elec/` ni des dossiers de Tesnim dans le commit.
- N1, pour N2 : les tests montrent des `ResourceWarning` dans `rpi/tesnim/rpi_serveur_julien.py` l. 210 et 217 (`open()` sans `with` sur `etat_tesnim.json` : fichier non fermé). Effet probable mineur ; à mettre dans la relecture.
- N2 (20:31) : aucune session de jour active (seul ce suivi non commité), pas de verrou. `rpi/tesnim/rpi_serveur_julien.py` identique à celui de `machine/` (cmp).
- N2, pour N3 : contournements à coder sans toucher son fichier (sous-classes de son `Serveur` et de son `Service`, comme `ServiceVitis`), par priorité : n° 2 (message mal formé tue la lecture), 1 (déconnexion propre = mouvement qui continue), 3 (état du mandrin faux après ARRÊT → coupe acceptée mandrin desserré), 4 (socket gardé si câble débranché), 5 (`time.time()` → monotone), 10, 9, 6, 15. Détail et lignes : `RELECTURE_SERVEUR_TESNIM.md` § 1 et § 4.
