# Relecture du fichier de Tesnim contre le protocole v1

Tâche de nuit N2, 14/12/2026 (20:30). Lecture seule : aucun fichier de Tesnim modifié.
- Fichier relu : `rpi/tesnim/rpi_serveur_julien.py` (629 lignes), identique à `machine/vision_machine_ihm/rpi_serveur_julien.py` (contrôlé par `cmp` le 14/12 à 20:35).
- Référence : `rpi/PROTOCOLE.md` (v1, 10/12, précisions du 14/12).
- Client de Tesnim : `machine/vision_machine_ihm/rpi_v1.py` (297 lignes).
- Notre code autour : `rpi/vitis_rpi/materiel_tesnim.py`, `reglages_tesnim.py`, `main.py`.

Méthode : lecture complète, puis essais en simulation sur **son** fichier seul (son `MaterielSimule`, port local, script hors dépôt). Colonne « Vu » : **essai** = reproduit le 14/12 au soir ; **lu** = déduit du code, pas reproduit.
Gravité : **critique** = sécurité, ou RPi bloquée jusqu'au redémarrage ; **important** = mauvais comportement réaliste ; **mineur** = écart sans effet grave.

## 1. Écarts

| N° | Gravité | Ligne(s) | § protocole | Écart et effet | Vu | Contournement sans toucher son fichier |
|---|---|---|---|---|---|---|
| 1 | critique | 537-541, 517 | 4.5 | **Déconnexion propre du PC pendant un mouvement : le mouvement continue jusqu'au bout.** À la fermeture, `_lire` met `hello = False` ; le chien de garde ne surveille que si `hello` est vrai : pas d'E24, pas d'arrêt. Essai : rotation de 720° lancée, PC fermé 0,5 s après : la rotation tourne encore 6 s plus tard, aucun défaut. Seuls les galets protègent la translation. | essai | Sous-classe de son `Serveur` (comme `ServiceVitis`) : après son `_lire`, si un ordre tourne, `stop` + défaut E24. À faire en N3. À lui signaler. |
| 2 | critique | 526-541, 545, 266, 565 | 2, 8 (E01, E03) | **Un message mal formé tue le fil de lecture et bloque la RPi.** Ligne JSON qui n'est pas un objet (`[1]`), `params` qui n'est pas un objet, `id` non hachable : exception non attrapée (seul `OSError` l'est). Le fil meurt sans remettre `client` à `None` : toute nouvelle connexion est refusée. Essai : après `[1]`, la 2e connexion est coupée aussitôt. RPi sourde jusqu'au redémarrage du programme. | essai | Sous-classe de `Serveur` : `_traiter` dans un `try`, réponse `ERR` E01 (ou E03), sans tuer le fil. À faire en N3. À lui signaler. |
| 3 | critique | 401-406, 302 | 5 (ordres 5, 6, 7) | **État du mandrin faux après un ordre 5 ou 6 interrompu** (ARRÊT, E24, E25) : l'électrovanne est commandée, puis l'attente lève E23 avant la mise à jour de l'état. Essai : ordre 6 puis ARRÊT pendant la manœuvre : électrovanne = desserré, état = `serre` ; l'ordre 7 (coupe) est **accepté et fait** mandrin desserré. | essai | `ServiceVitis._mandrin` : état `inconnu` avant de commander, puis son `_mandrin`. La coupe est alors refusée E13 jusqu'à un nouvel ordre 5. À faire en N3. À lui signaler. |
| 4 | important | 497-498, 526 | 2, 4.5 | **Liaison à moitié ouverte (câble débranché, PC figé) : la place du client reste prise.** E24 arrive bien (mouvement arrêté), mais le socket n'a ni délai de lecture ni keepalive : `client` reste occupé tant que TCP ne voit pas la coupure (pas de borne connue côté lecture). La reconnexion du PC est refusée pendant ce temps. Essai : 6 s après E24, `client` toujours pris. | essai | Sous-classe de `Serveur` : délai de lecture sur le socket (`settimeout`, quelques fois `DELAI_LIAISON_S`) ou fermeture du socket à E24. À faire en N3. À lui signaler. |
| 5 | important | 347, 449, 517, 527, 596, 603 | 4.5 | **Durées mesurées sur l'heure murale** (`time.time()`). Un saut d'heure (synchronisation NTP après le démarrage, RPi sans pile d'horloge, à vérifier) fausse le chien de garde : saut en avant = E24 intempestif ; saut en arrière = chien de garde aveugle (liaison perdue non vue). L'E25 (`threading.Timer`) n'est pas touché. | lu | Dans son fichier, `time.time()` ne sert qu'aux durées (les heures passent par `datetime`) : `reglages_tesnim` peut remplacer `module.time` par un objet dont `time()` = `time.monotonic()`. À faire en N3. À lui signaler. |
| 6 | important | 319-328 | CLAUDE.md rpi (règle), 6.6 | **Position enregistrée après l'ordre seulement, et jamais sur ERR** (E20, E23, E24…). Règle de la RPi : dernière position connue **et** destination notées **avant** chaque mouvement. Déjà contourné en partie : `materiel_tesnim` note axe, pas, sens et heure avant chaque train d'impulsions (`mouvement_en_cours.json`). Manquent la position de départ en mm et la destination. | lu | `ServiceVitis._bouger` (ou `_translation_abs`) : écrire position de départ et cible avant d'appeler le sien. À faire en N3. |
| 7 | important | 477, 565-567 | 6.3 | **Réponse rangée sous la session courante, pas sous celle de l'ordre.** PC qui redémarre (nouvelle session) pendant un ordre long : le DONE de l'ancien ordre est rangé sous la nouvelle session. Quand le nouveau programme atteint le même `id` (rpi_v1 recommence à 1), il reçoit l'ancien DONE : **l'ordre n'est pas fait**, le PC le croit fait (translation, coupe). | lu | Sous-classe de `Serveur` : session notée à l'ACK, réponse rangée sous cette session. À faire en N3 si simple. À lui signaler. |
| 8 | important | 383-399 | 5 (ordre 1) | **Origine en une seule passe**, à la vitesse de l'ordre 1, sans approche lente ni confirmation (`config.py` prévoit `VITESSE_ORIGINE_LENTE_MM_S`, recul, confirmation). Répétabilité de l'origine = vitesse × délai de détection (lecture à 1 kHz, 2 lectures). À 0,3 mm/s : moins de 1 µm (0,3 mm/s × 2 ms), sans gravité ; l'écart grandit avec la vitesse après l'essai 1. | lu | **Contourné le 15/12 (16:00)** : `ServiceVitis._origine` (recherche, dégagement + recul, passe lente) et `duree_max` (D Julien 15/12, voir § 4). À lui signaler. |
| 9 | important | 364-366, 295 | 5 (ordres 2, 3) | **Cible sous `JEU_MM` atteinte en descendant : dépassement sous 0** (cible − jeu < 0) → galet d'origine actionné → arrêt et défaut E20. Ex. : depuis 50 mm, ordre 2 à 0,2 mm avec un jeu de 0,5 mm. Son `verifier()` accepte toute cible de 0 à la course. | lu | `ServiceVitis.verifier` : refus E11 (texte clair) si cible < `JEU_MM` et qu'on descend. À faire en N3. À lui signaler (bornes réelles : `JEU_MM` à la course). |
| 10 | important | 222-228, 247-248, 509 | 4.4 | **Défaut répété = EVT DEFAUT à chaque appel.** E22 (deux galets actionnés) envoie un EVT complet 50 fois par seconde tant que la cause dure ; or avec des galets NF, un fil commun coupé donne exactement ce cas. E30 : un EVT par seconde. Le PC est noyé. | lu | `ServiceVitis.defaut` : EVT seulement si le code est nouveau. À faire en N3. À lui signaler. |
| 11 | mineur | 331-332, 353-354 | 8 | **Code d'ERR trompeur** : un mouvement arrêté par E24, E25, E22 ou E12 finit en `ERR E23 « ordre interrompu par l'ordre 8 »`. Le vrai code est dans `etat.defauts`. | lu | Possible dans `ServiceVitis` (lire `defauts` avant de lever). À lui signaler. |
| 12 | important | rpi_v1 87-112 ; serveur 518, 563-564 | 4.5, 10.6 | **Après E24, la liaison reste ouverte mais `hello` est faux** : chaque ordre reçoit E05. `rpi_v1` ne refait pas HELLO tout seul : le PC reste bloqué tant que son programme ne se reconnecte pas. | essai (E05 lu) | Côté PC seulement. **À demander à Tesnim** : sur EVT DEFAUT E24 ou ERR E05, `connecter()` à nouveau (même session), `ETAT`, puis décider. |
| 13 | mineur | 573, 577 | 4.3 | ACK envoyé pour les ordres 0 et 8 (le protocole dit DONE sans ACK). `rpi_v1` accepte les deux cas. | lu | Aucun besoin. **À décider** : écrire dans le protocole « ACK facultatif pour 0 et 8 », ou lui demander de l'enlever. |
| 14 | mineur | 210, 217-218 | 6.6 | `open()` sans `with` (avertissement `ResourceWarning` dans les tests) ; écriture de l'état non atomique : coupure pendant l'écriture = fichier vide, position oubliée au démarrage (elle ne sert qu'au sens de l'origine). | lu + tests | Rien d'urgent : `mouvement_en_cours.json` (écriture atomique) couvre la coupure. À lui signaler. |
| 15 | mineur | 266-304, 585, 597 | 6.2, 8 (E03) | **Nombres non finis et durées sans borne** : `NaN` accepté pour `angle_deg` (essai : ACK avec `duree_max_s: NaN`, JSON invalide pour un lecteur strict, minuteur E25 qui plante, puis E31 et défaut). Durées et `stabilisation_s` sans borne ni signe. | essai | `ServiceVitis.verifier` : nombres finis, durées ≥ 0 et bornées (bornes [H] à noter). À faire en N3. À lui signaler. |
| 16 | mineur | 565-569 | 6.3 | **Ordre renvoyé pendant qu'il tourne : ERR E04 au lieu d'ACK**, rangé comme réponse finale de cet `id` jusqu'au vrai DONE. Le client lève une erreur alors que l'ordre continue. Essai : E04 puis DONE pour le même `id`. `rpi_v1` ne renvoie un `id` que si on le lui demande (`renvoi_id`). | essai | Sous-classe de `Serveur` possible. À lui signaler. |
| 17 | mineur | 568, 614-619 | 6.1 | E04 parasite possible : le fil de l'ordre est encore vivant quelques microsecondes après l'envoi du DONE ; un ordre suivant très rapide peut être refusé. Rare. | lu | Aucun ; le PC peut réessayer une fois sur E04 juste après un DONE. |
| 18 | mineur | 553-555 | 4.1 | `heure_source` passe à `pc` sans régler l'horloge et sans noter l'écart `heure_pc` / `heure_rpi` (« enregistre l'écart dans tous les cas »). `main.py` met déjà `internet` si NTP est synchronisé. | lu | Sous-classe de `Serveur` : noter l'écart au journal sur HELLO. Régler l'horloge demande root : non. |
| 19 | mineur | 465, 478, 573, 591 ; 199, 477 | 1.7 | Journal des ordres sans les ACK ni les EVT (capteurs, défauts). Journal et réponses en mémoire grossissent sans fin : l'IHM envoie un ordre 0 toutes les 0,5 s (en-tête de son fichier, l. 18), avec l'état complet à chaque ligne (taille par jour à vérifier). | lu | Possible par sous-classe (EVT au journal, ordres 0 non gardés). À voir avec Julien. |
| 20 | mineur | 338, 370, 380 | 3 | Pas calculés depuis la position **arrondie à la cible**, pas depuis le compte réel : l'arrondi se cumule sur les ordres relatifs. Ex. rotation 10° à 6400 / 360 pas/° : 177,78 → 178 pas, 0,0125° par ordre, environ 0,3° sur 26 ordres (réduction de la rotation à vérifier). Translation : négligeable. | lu | Possible dans `ServiceVitis` (compte de pas réel). Faible priorité (zéro de rotation par branche, ordre 10). |
| 21 | mineur | 549-551 | 4.1 (E06) | Sur E06, `client.close()` alors qu'un `makefile` est ouvert : la connexion ne se ferme pas vraiment, la lecture continue. | lu | Aucun besoin (un seul client, même version). |
| 22 | mineur | 513-522 | 4.5 | Chien de garde sans `try` : une exception (dans `tout_arreter` ou l'envoi) tue le fil, plus d'E24 ensuite. | lu | Notre `tout_arreter` ne lève pas. À lui signaler. |
| 23 | mineur | 247 | 8 (E22) | E22 « capteur intermédiaire vu au mauvais endroit » pas codé. | lu | Plus tard, si l'intermédiaire sert. |
| 24 | mineur | 413-418 | 5 (ordre 8) | ARRÊT pendant la coupe : la lame remonte tout de suite (§ 5 : électrovannes inchangées). Choix sûr, à garder. | lu | Écrire ce cas dans le protocole. |

## 2. Déjà contournés (14/12, session de jour)
| Écart | Ligne(s) | Où |
|---|---|---|
| Pas de remise en état sûr à l'arrêt (ni signal, ni `finally`) | 622-629 | `main.py` : SIGTERM, SIGINT, SIGHUP, `finally` → `MaterielVitis.fermer()` (relais à 0, moteurs libres). |
| Valeurs non mesurées (1066,67 pas/mm, 4,444 pas/°, course 380 mm, jeu 0,5 mm, vitesses, temps) | 62-80 | `reglages_tesnim.py` : valeurs de `config.py` imposées au lancement. |
| Borne de vitesse : `q.get("vitesse_mm_s", 1)` comparé pour tous les ordres ; plafond < 1 → ordres 4 à 7 et 10 refusés E03 | 282-285 | `reglages_tesnim.py` : borne ≥ 1, vraie borne dans `ServiceVitis.verifier`. |
| Course inconnue : son code borne par `COURSE_MAX_MM` | 294, 397 | `ServiceVitis` : translations refusées E11 tant que `COURSE_NOMINALE_MM` est `None`. |
| Galet du sens de marche pendant un mouvement | 113-116 (contrat) | `materiel_tesnim.impulsions()` : lecture à 1 kHz, arrêt après 2 lectures. |

## 3. Réponses aux points demandés par le plan
- **Qui arrête le moteur sur un galet de fin ?** Son `Service` ne le fait pas lui-même : son fil des capteurs (50 Hz, l. 504-511) n'envoie que des EVT, et n'arrête que sur E22 (deux galets) ou E12 (puissance). L'arrêt est confié à `Materiel.impulsions` (contrat l. 113-116) : fait dans `materiel_tesnim` (1 ms). Après l'arrêt, son `_bouger` met E20 si des pas manquent et qu'un galet est actionné (l. 357).
- **Liaison qui tombe pendant un mouvement** : silence → E24 et arrêt (bien) ; fermeture propre → aucun arrêt (n° 1) ; câble débranché → place du client gardée (n° 4) ; après E24, le PC doit refaire HELLO (n° 12).
- **Position avant chaque mouvement** : non (n° 6), contournée en partie.
- **Ordres concurrents** : un seul fil de lecture, donc jamais deux ordres lancés ensemble ; 0 et 8 passent pendant un ordre (conforme) ; E04 parasite rare (n° 17) ; renvoi pendant l'ordre (n° 16).
- **Exceptions dans les fils** : fil de l'ordre : tout est attrapé (E30, E31) ; fil des capteurs : attrapé (E30) ; fil de lecture : non (n° 2) ; chien de garde : non (n° 22) ; minuteur E25 : plante sur NaN (n° 15).
- **Horloge** : heure murale pour les durées (n° 5) ; heure du PC annoncée sans être prise (n° 18).
- Translation et rotation ensemble : impossible (un ordre à la fois). Code reçu exécuté : jamais (que des nombres).

## 4. Pour la tâche N3 (contournements dans notre code, sans toucher son fichier)
Par ordre de priorité : n° 2, 1, 3, 4, 5, 10, 9, 6, 15, puis 7, 11, 16, 18 si simple. Chaque contournement a son test (essais ci-dessus à reprendre dans `rpi/tests/test_tesnim.py`). Le n° 8 est fait depuis le 15/12 (voir plus bas).

**Fait par N3 (14/12, 21:31-21:41)**, tout dans `vitis_rpi/reglages_tesnim.py` (et `noter_destination` dans `materiel_tesnim.py`), son fichier intact, un test par point (`test_tesnim.Relecture`) :
| N° | Contournement |
|---|---|
| 1 | `ServeurVitis._lire` : liaison fermée pendant un ordre → défaut E24, `stop`, `tout_arreter` |
| 2 | `ServeurVitis._traiter` : message non objet → E01 ; `id` non entier / texte → E03 ; `ordre` non entier → E02 ; `params` non objet → E03 ; toute autre exception → E01, le fil survit |
| 3 | `ServiceVitis._mandrin` : `mandrin = inconnu` avant l'électrovanne |
| 4 | `ServeurVitis._lire` : `settimeout(2 × DELAI_LIAISON_S)` [H] = 6 s, socket fermé à la sortie (le PC envoie PING toutes les 1 s) |
| 5 | `module.time` remplacé : `time()` = `time.monotonic()` |
| 6 | `ServiceVitis` : départ et cible de l'ordre écrits dans `mouvement_en_cours.json` avec chaque train |
| 7 | `ServeurVitis` : session notée au début de `_executer`, réponse déplacée sous cette session |
| 9 | `ServiceVitis.verifier` : cible < position et cible − `JEU_MM` < 0 → E11 |
| 10 | `ServiceVitis.defaut` : EVT seulement pour un code nouveau |
| 11 | `ServiceVitis.executer` : E23 remplacé par le défaut apparu pendant l'ordre (E12, E20, E22, E24, E25). Course possible : défaut posé après l'arrêt → E23 reste |
| 15 | `ServiceVitis.verifier` : nombres finis ; durées 0 à `DUREE_EV_MAX_S` (10 s) ; `stabilisation_s` 0 à 10 s [H] |
| 18 | écart heure RPi − heure PC écrit au journal sur HELLO (horloge non réglée) |
Pas faits : 16 (renvoi pendant l'ordre : rare, PC seulement si `renvoi_id`), 12 (côté PC), 13, 14, 17, 19 à 24 (mineurs ou rien à faire).

**Fait le 15/12 (16:00) : n° 8** (D Julien 15/12, question 1 réglée), dans `reglages_tesnim.py`, son fichier intact, tests `test_tesnim.OrigineEnDeuxPasses` :
| N° | Contournement |
|---|---|
| 8 | `ServiceVitis._origine` : passe de recherche (`VITESSE_ORIGINE_RECHERCHE_MM_S` si position inconnue, sinon vitesse de l'ordre 1 ; sautée si déjà sur le galet) ; dégagement par pas de `RECUL_ORIGINE_MM` jusqu'au relâchement (au plus `DEGAGEMENT_MAX_MM`, sinon E22), puis `RECUL_ORIGINE_MM` ; passe lente `VITESSE_ORIGINE_LENTE_MM_S` sur recul + `TOLERANCE_CONFIRMATION_ORIGINE_MM` ; 0 mm ; sortie du capteur à 1,0 mm comme sa version. E21 si le galet n'est pas vu (recherche ou passe lente). `origine_faite` faux pendant l'ordre. `ServiceVitis.duree_max` (ordre 1) : pire cas des 2 passes × 1,2 + 10 s (sa marge). Contrat : `duree_max`, `_bouger`, `lire_entrees` ajoutés à `FONCTIONS_SERVICE`. |
Son matériel ne s'arrête pas au relâchement d'un galet : d'où le dégagement par pas [H]. À vérifier au banc : répétabilité de l'origine ≤ 0,05 mm.

## 5. Message prêt à envoyer à Tesnim
> Bonjour Tesnim,
> J'ai relu `rpi_serveur_julien.py` contre le protocole v1. Il tourne tel quel sur la RPi : je l'entoure de mon code, sans le modifier. Voici les points à corriger dans ta prochaine version, du plus grave au moins grave. Je les contourne déjà de mon côté.
> 1. Si le PC ferme la liaison pendant un mouvement, le mouvement continue jusqu'au bout. `_lire` met `hello = False`, donc le chien de garde ne voit plus rien. Il faudrait arrêter le mouvement (E24) à la déconnexion.
> 2. Une ligne JSON qui n'est pas un objet (ex. `[1]`), ou des `params` qui ne sont pas un objet, tuent le fil `_lire`. `client` reste pris : plus aucune connexion possible. Il faudrait un `try` autour de `_traiter` et une réponse E01.
> 3. Ordre 5 ou 6 interrompu par ARRÊT : l'électrovanne a changé mais l'état du mandrin non. J'ai pu faire une coupe mandrin desserré. Il faudrait mettre l'état à `inconnu` avant de commander l'électrovanne.
> 4. Câble débranché : E24 arrive, mais le socket reste pris (pas de délai de lecture). Le PC ne peut plus se reconnecter. Un `settimeout` sur le socket client, ou sa fermeture à E24, suffit.
> 5. Les durées utilisent `time.time()`. Un saut d'heure (NTP) peut aveugler le chien de garde. Mieux : `time.monotonic()`.
> 6. Après un redémarrage du PC pendant un ordre, le DONE de l'ancien ordre est rangé sous la nouvelle session. Le nouvel ordre de même `id` n'est alors pas fait. Il faudrait ranger la réponse sous la session de l'ordre.
> 7. Une cible plus basse que `JEU_MM`, atteinte en descendant, passe sous 0 et touche le galet d'origine (E20). Il faudrait refuser ces cibles (E11) ou borner à `JEU_MM`.
> 8. Un défaut qui dure (deux galets actionnés) envoie un EVT DEFAUT 50 fois par seconde. Un seul EVT par nouveau défaut suffit.
> 9. Un mouvement arrêté par E24 ou E25 finit en ERR « E23 interrompu par l'ordre 8 ». Le vrai code serait plus clair.
> 10. `NaN` est accepté comme paramètre (ex. `angle_deg`). Il faudrait refuser les nombres non finis et borner les durées.
> 11. L'origine se fait en une seule passe, à la vitesse de l'ordre 1. À 5 mm/s, l'arrêt varie jusqu'à 0,25 mm après le galet : plus que tes 0,05 mm. Je la fais en 2 passes de mon côté (recherche, recul, passe lente à 0,2 mm/s) ; tu peux garder ta version.
> Côté PC (`rpi_v1.py`) : après E24, la RPi attend un nouveau HELLO et répond E05 à tout. Ton client devrait se reconnecter (même session) sur EVT E24 ou ERR E05, puis lire l'état.
> Petits points : ACK envoyé pour les ordres 0 et 8 (le protocole dit DONE seul ; ton client accepte les deux, je peux changer le protocole) ; `open()` sans `with` l. 210 et 217.
> Merci ! Julien
