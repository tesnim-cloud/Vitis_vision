# Questions ouvertes : RPi

Au plus 4, numérotées. Une question réglée part dans `JOURNAL.md` et `EXIGENCES.md` (et `memoire/DECISIONS.md`).
Mis à jour le 10/12/2026.

1. Fins de course en NF (fil coupé = arrêt) plutôt qu'en NO comme la V3 ? *Défaut : NF.* (thème 7 q. 1 de `memoire/QUESTIONS_POUR_JULIEN.md`)
2. Mode manuel sans PC (maintenance par SSH) ? *Défaut : un outil en ligne de commande pour les essais.* (thème 7 q. 2)
3. Le script d'essai de fréquence des impulsions n'est pas dans `rpi/essais/` à 09:21 le 10/12. La tâche de 06:30 a-t-elle tourné ? *Défaut : relancer la tâche ou écrire le script à la demande.* (constat du 10/12)
4. Le protocole des ordres de Tesnim n'existe pas encore. Faut-il lui proposer une première liste d'ordres et d'états (ACK / DONE / ERR, état des capteurs) pour gagner du temps ? *Défaut : attendre son protocole ; le bloc de communication reste séparé.* (constat du 10/12)
