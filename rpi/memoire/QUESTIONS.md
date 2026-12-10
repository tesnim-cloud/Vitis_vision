# Questions ouvertes : RPi

Au plus 4, numérotées. Une question réglée part dans `JOURNAL.md` et `EXIGENCES.md` (et `memoire/DECISIONS.md`).
Mis à jour le 10/12/2026.

1. Fins de course en NF (fil coupé = arrêt) plutôt qu'en NO comme la V3 ? *Défaut : NF.* (thème 7 q. 1 de `memoire/QUESTIONS_POUR_JULIEN.md`)
2. Mode manuel sans PC (maintenance par SSH) ? *Défaut : un outil en ligne de commande pour les essais.* (thème 7 q. 2)
3. Essai 1 : quel driver du PCB porte M2 (rotation), lequel M1 ? GPIO 22 libre pour un fil de bouclage, ou oscilloscope disponible ? *Défaut : relever au câblage ; bouclage sur GPIO 22, à vérifier.* (script du 10/12, `rpi/essais/README.md`)
4. Le protocole des ordres de Tesnim n'existe pas encore. Faut-il lui proposer une première liste d'ordres et d'états (ACK / DONE / ERR, état des capteurs) pour gagner du temps ? *Défaut : attendre son protocole ; le bloc de communication reste séparé.* (constat du 10/12)
