# rpi/ : code de contrôle de la RPi 5

Code Python de la Raspberry Pi 5 de la machine vision 1 : axes, capteurs, électrovannes, bloc de communication avec le PC vision. Responsable : Julien jusqu'au 15/12/2026, puis **Tesnim** (passation : lire d'abord `rpi/GUIDE_TESNIM.md`).

## À lire d'abord
- `rpi/memoire/README.md` (mémoire de la RPi : journal, exigences, avancement, suivi de Tesnim, questions).
- `memoire/11_CONTEXTE_CODE.md` § 6 (répartition RPi / PC, décisions du 09/12/2026).
- `memoire/10_CODE_RPI_PROTOTYPES.md` (brochage, drivers, timings des prototypes V1-V3).
- `memoire/QUESTIONS_POUR_JULIEN.md`, thème 7.

## Règles
- **Une seule version du programme RPi : ce dossier.** La copie `machine/vitis_machine/rpi/` est à supprimer ; rien de la RPi ne se recopie ailleurs.
- Avant chaque mouvement : enregistrer la dernière position connue et la destination (pas de butée mécanique après les fins de course).
- La RPi est **esclave** du PC vision. Le PC mène la séquence ; la RPi exécute des ordres discrets et garde les sécurités locales.
- **Programme (D 14/12/2026)** : le fichier de Tesnim `machine/vitis_machine/protocole/rpi_serveur_julien.py`, **une seule copie dans le dépôt, la sienne** (D 15/12/2026), lue dans son dossier, jamais copiée (on la modifie seulement là). Autour (écrits par Julien) : `vitis_rpi/materiel_tesnim.py` (ses 7 fonctions), `reglages_tesnim.py` (réglages de `config.py` imposés) et `main.py` (lancement, arrêt sûr). Nouvelle version : `rpi/tesnim/README.md`. Lancement : `rpi/service.sh` (systemd). Code remplacé : `rpi/old/`.
- Protocole des ordres : `rpi/PROTOCOLE.md` (référence de l'interface, écrit côté RPi le 10/12/2026 et envoyé à Tesnim) ; le bloc de communication reste séparé du reste du code.
- La RPi n'exécute jamais de code reçu du PC.
- Jamais rotation et translation en même temps. Précision d'abord, vitesse ensuite.
- Aucune valeur inventée : source ou « à vérifier ».
