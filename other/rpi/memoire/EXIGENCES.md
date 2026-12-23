# Exigences du code RPi

Ce que le code de la RPi 5 doit faire. Une ligne = une exigence, avec statut et source.
Sources : `D` = `memoire/DECISIONS.md` (date), `11` = `memoire/11_CONTEXTE_CODE.md` § 6, `05` = `memoire/05_POINTS_OUVERTS.md`.
Mise à jour : 10/12/2026.

## Rôle et liaison
| # | Exigence | Statut | Source |
|---|---|---|---|
| E1 | La RPi est esclave du PC vision ; le PC mène la séquence du cycle. | [D] | D 09/12 ; 11 |
| E2 | Liaison par câble Ethernet direct, TCP. Adressage en usage chez Tesnim : PC 192.168.10.1, RPi 192.168.10.2, port 5005, une ligne par message (essais, pas une décision). | [D] Ethernet ; [C] valeurs d'essai | D 09/12 ; `connection/test_msg/` |
| E3 | Protocole des ordres écrit par Tesnim ; le bloc de communication du code RPi reste séparé du reste. | [D] | D 09/12 |
| E4 | Ordres discrets acquittés : ACK à la réception, puis DONE ou ERR à la fin. | [D] | D 09/12 (répartition validée) ; 11 |
| E5 | Pas de commande en flux continu, sauf marche par à-coups avec chien de garde. | [D] | D 09/12 (proposition validée) |
| E6 | La RPi n'exécute jamais de code reçu du PC. | [D] | D 09/12 ; 05 C16 |
| E7 | La RPi remonte au PC les défauts et l'état de chaque capteur. | [D] | D 09/12 |

## Sécurités locales
| # | Exigence | Statut | Source |
|---|---|---|---|
| E8 | Refuser un ordre interdit : hors course, coupe mandrin ouvert, puissance absente, axe non référencé. | [D] | 11 (frontière validée) |
| E9 | Perte de liaison : arrêt des axes. Délai : à vérifier. | [D] principe ; [?] délai | 11 |
| E10 | Jamais rotation et translation en même temps. | [D] | D 09/12 |
| E11 | Contact auxiliaire de KM1 (AU) sur une entrée : la RPi sait si la puissance 48 V / 24 V est coupée. L'AU coupe seulement la puissance ; la RPi reste alimentée. | [D] | D 09/12 |
| E12 | Après un AU : acquittement avant tout mouvement, nouvelle prise d'origine de M1. | [H] | 11 ; 05 D1 |
| E13 | Fins de course : arrêt immédiat. Limites logicielles en plus. Distance d'arrêt à mesurer. | [H] | D 09/12 (soir) ; 05 C18 |

## Axes
| # | Exigence | Statut | Source |
|---|---|---|---|
| E14 | 2 drivers DM860T (StepperOnline ; « DM860H » avant le 15/12). M1 translation, M2 rotation, M2 monté sur le chariot. | [D] | D 09/12 |
| E15 | M1 : vis trapézoïdale, pas du filet 2 mm (D 15/12 ; 1,5 mm avant) ; avance mesurée d'environ 8 mm par tour (vis à plusieurs filets [H], 15/12). Course : à définir. Jeu à mesurer ; approche toujours dans le même sens. | [D] vis ; [H] approche | D 09/12 ; 05 C17 |
| E16 | M2 : rotation infinie dans les deux sens, sans capteur, sans réducteur ; raccord tournant pneumatique. Pas d'angle absolu nécessaire (analyse sur 260°, angle d'insertion inconnu). | [D] | D 09/12 |
| E17 | Précision d'abord (0,1 mm visé sur M1), vitesse ensuite. Fréquence maximale des impulsions sur RPi 5 : à mesurer. | [D] ; [?] fréquence | D 09/12 ; 05 C17 |

## Entrées et sorties
| # | Exigence | Statut | Source |
|---|---|---|---|
| E18 | 3 capteurs de translation à galet : 2 fins de course, 1 intermédiaire (usage à définir). | [D] | D 09/12 |
| E19 | Fins de course en NF (fil coupé = actionné = arrêt). | [H] proposé | D 09/12 ; question 1 |
| E19b | Galets d'origine et de fin **jamais dépassés** : moteur arrêté, le galet doit encore être actionné, sinon défaut E22 (`axes._galet_depasse`). Seul l'intermédiaire se traverse (position vue selon le sens d'arrivée, galets à roulette). | [D] | D Julien 15/12 |
| E20 | 2 EV à 1 bobine, 24 V CC : coupe, mandrin. Relais à 0 = mandrin ouvert, lame haute. | [D] | D 09/12 |
| E21 | Aucun voyant ; pas de relais caméra. | [D] | D 09/12 |
| E22 | Brochage de départ : PCB Clean and Protech des prototypes. | [D] PCB ; [?] brochage final | D 09/12 ; `memoire/10` |

## Position et repères
| # | Exigence | Statut | Source |
|---|---|---|---|
| E23 | Avant chaque mouvement : enregistrer la dernière position connue et la destination. Au démarrage : relire cet état. | [D] | D 09/12 (soir) |
| E24 | Pas de butée mécanique après les fins de course : un dépassement peut casser la machine. | [D] | D 09/12 (soir) ; 05 C18 |
| E25 | L'état enregistré est une indication : il choisit le sens et la vitesse de la prise d'origine, qui reste obligatoire. Écriture atomique (fichier temporaire, fsync, renommage). | [H] | D 09/12 (soir) |
| E26 | Repères fixes du bâti : lame, caméra 1, capteurs min / max. Cotes à relever. Report caméra ↔ translation : Tesnim. | [D] ; [?] cotes | D 09/12 (soir) ; 05 C19 |

## Exploitation et livrables
| # | Exigence | Statut | Source |
|---|---|---|---|
| E27 | La RPi garde ses informations et ses journaux. | [D] | D 09/12 (soir) |
| E28 | Service lancé au démarrage (systemd, comme la V3), remise en sécurité à l'arrêt. | [D] lancement ; [H] systemd | D 09/12 ; `memoire/10` |
| E29 | Livrables au 10/01/2027 : code RPi en service ; document des ordres et états de la RPi pour Tesnim ; faux matériel pour essais sur PC. | [D] | D 09/12 |
