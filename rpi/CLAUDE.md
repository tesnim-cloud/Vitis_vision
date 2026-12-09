# rpi/ : code de contrôle de la RPi 5

Code Python de la Raspberry Pi 5 de la machine vision 1 : axes, capteurs, électrovannes, bloc de communication avec le PC vision. Responsable : Julien.

## À lire d'abord
- `memoire/11_CONTEXTE_CODE.md` § 6 (répartition RPi / PC, décisions du 09/12/2026).
- `memoire/10_CODE_RPI_PROTOTYPES.md` (brochage, drivers, timings des prototypes V1-V3).
- `memoire/QUESTIONS_POUR_JULIEN.md`, thème 7.

## Règles
- La RPi est **esclave** du PC vision. Le PC mène la séquence ; la RPi exécute des ordres discrets et garde les sécurités locales.
- Le protocole des ordres est écrit par Tesnim : le bloc de communication reste séparé du reste du code.
- La RPi n'exécute jamais de code reçu du PC.
- Jamais rotation et translation en même temps. Précision d'abord, vitesse ensuite.
- Aucune valeur inventée : source ou « à vérifier ».
- Tout ce qui concerne la RPi va dans ce dossier ; rien dans les dossiers de Tesnim.
