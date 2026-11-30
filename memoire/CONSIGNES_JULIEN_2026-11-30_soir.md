# Consignes de Julien, 30/11/2026 vers 17:50 (message dicté, avant de partir)

Résumé fidèle, point par point (le message était dicté ; les fautes de dictée sont corrigées : « schéma LEC » = schéma élec, « Chez Mail » = schema_elec, « Testnim » = Tesnim, « Cartouche CK » = cartouche, « WinRelay » = WinRelais, « seals commit » = commits locaux).

## Nouvelle tâche : contexte des anciennes machines
- Récupérer le contexte du dépôt des anciens prototypes : https://github.com/JulienBEBL/Vitis-Optima (clone local : `C:\Users\Julien\Documents\9. Vitis Optima\Code\Vitis-Optima`, **lecture seule**).
- But : comprendre le client, les attendus, de quoi on traite, avoir du recul sur ce qui a été fait. Avant : protos ; maintenant : des machines.
- Ce dépôt contient du code Raspberry Pi, pas de vision (avant, tout était manuel).
- Le dépôt `Vitis_vision` sert à la machine vision, et potentiellement à une machine de tri plus tard. Le schéma élec est pour la machine vision (et de tri).
- Ajouter à la mémoire du contexte pour : le code de contrôle sur la RPi, la communication RPi ↔ PC vision, le code vision que Tesnim va créer.

## Retours sur le travail de la nuit
- Mémoire : « parfait ». Ce qui vient de TTK : bien, s'en inspirer (outils, création des folios). Dépôt TTK aussi sur GitHub : https://github.com/JulienBEBL/TTK-SCHEMA-ELEC.
- Dossier `schema_elec/` : validé.
- `CLAUDE.md` : oui, et **un CLAUDE.md dans chaque dossier** pour bien comprendre de quoi on parle.
- Tesnim est prévenue.
- Matériel (références) : Julien l'enverra demain. Il faut faire sans. « Le reste, essaie de trouver tout seul. Le but : quelque chose de simple, de propre, mais de simple. »
- Cartouche : l'adresse à Paris est **normale** : c'est l'adresse de l'entreprise (boîte postale). Le lieu d'exécution (où l'on travaille) est **Trappes**. Les deux sont à séparer.
- WinRelais : Julien ne sait pas ce qu'il verra, il regardera demain. **C'est à l'assistant de faire les contrôles**, de comparer avec les versions de TTK pour trouver les erreurs, de faire ses tests seul. « Très attention. »

## Organisation des tâches
- Gérer seul : modifier, créer, supprimer les tâches planifiées.
- Environ 12 tâches, **une par heure**.
- Toujours **Opus 5.5, effort Medium**.
- Chaque tâche connaît sa position : ce qu'elle doit faire, ce que les autres ont fait. Un fichier de suivi commun : ce qui reste, ce qui est validé ou non, les erreurs. **Les tâches ne doivent jamais se bloquer entre elles.**
- Commits locaux petit à petit : Julien doit pouvoir lire le raisonnement demain.
- **Push final autorisé** (demain matin), avec les accès donnés.
