# IHM Python (Tkinter) — copie `vitis_machine_python` (Tesnim, 22/12/2026)

Cette copie fait tout en **Python** : la vision, le cycle machine ET l'écran tactile.
Le dossier d'origine `vitis_machine` (avec l'IHM C# / Avalonia) n'est **pas modifié**.

## Une seule chose à installer (une fois, sur le mini PC)
```bash
sudo apt install python3-tk
```
(OpenCV et numpy sont déjà là pour la vision. Pas de dotnet, pas de compilation.)

## Lancer
Comme avant, depuis **cette** copie :
```bash
cd ~/Desktop/vitis/Vitis_vision/machine/vitis_machine_python/pc
./lancer_vitis.sh            # 2 caméras + IHM Python + RPi
./lancer_vitis.sh --fenetre  # IHM en fenêtre (pas en plein écran)
```
La vision lance `ihm_python/vitis_ihm.py` toute seule (`serveur_ihm.lancer_ihm`).
À la main (pour tester l'écran seul) : `python3 ihm_python/vitis_ihm.py --port 5055`.

## Ce qui est pareil que l'IHM C#
- même liaison avec la vision (TCP 5055, trames `VITS` + JSON + JPEG ; lignes `K code` et `B NOM`) ;
- mêmes pages (dessin du 21/12) : ACCUEIL · OPÉRATEUR · MAINTENANCE (admin / 12345678, clavier à l'écran) ;
- même barre du bas : DÉPART SERRER DESSERRER ANGLE COUPE … PAS À PAS SUIVANT · ORIGINE VALIDER VALIDER · ARRÊT ;
  le bouton que le cycle attend est en vert vif ; en MAINTENANCE la barre est rouge ;
- MAINTENANCE : réglages vision caméra 1 et 2, mouvements manuels, REPÈRE, ENREGISTRER, MOYENNE, graphique 0,01 mm,
  forme de la face, toutes les mesures ;
- QUITTER : 2 appuis en 3 s → ARRÊT machine, la vision s'arrête, l'écran se ferme.

## Où changer quoi (`vitis_ihm.py`)
- couleurs, police : en haut du fichier (`FOND`, `BOUTON`, `POLICE`…) ;
- mot de passe : `ADMIN_EMPREINTE` (SHA-256, voir le commentaire) ;
- boutons de la barre du bas : `BOUTONS_CYCLE` ; boutons manuels : `BOUTONS_MANUELS` ;
- cartes de mesures : `_def_cartes()`.
