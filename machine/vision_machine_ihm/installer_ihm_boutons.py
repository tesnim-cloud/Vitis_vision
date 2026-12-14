# -*- coding: utf-8 -*-
"""
installer_ihm_boutons.py : crée l'IHM AVEC LES BOUTONS MACHINE, sans toucher à l'IHM d'origine.

    python3 installer_ihm_boutons.py

Ce qu'il fait :
  1. COPIE  ../classification_diametre/VitisIHM  ->  ./VitisIHM   (sans bin/ ni obj/ ; l'original reste INTACT) ;
  2. dans la COPIE seulement : ajoute la barre machine (ihm_boutons/Machine.cs) et 3 petits branchements :
       MainWindow.axaml     : une 3e ligne en bas de la fenêtre pour la barre (Border « BarreMachine ») ;
       MainWindow.axaml.cs  : InitMachine() au démarrage, MajMachine(r) à chaque trame ;
       ClientVision.cs      : EnvoyerLigne("B NOM valeur") pour envoyer les boutons à Python ;
  3. compile la copie : dotnet build -c Release.
À relancer si vous modifiez l'IHM d'origine (la copie est refaite à partir d'elle).
Ensuite main.py lance tout seul cette copie (serveur_ihm.py la préfère quand elle existe).
"""

import os            # chemins
import re            # remplacements dans les fichiers C#
import shutil        # copie du dossier
import subprocess    # dotnet build
import sys           # sortie en cas d'erreur

ICI = os.path.dirname(os.path.abspath(__file__))                                   # vision_machine_ihm/
SOURCE = os.path.normpath(os.path.join(ICI, "..", "classification_diametre", "VitisIHM"))   # IHM d'origine (LUE)
COPIE = os.path.join(ICI, "VitisIHM")                                              # IHM avec boutons (ÉCRITE)
MACHINE_CS = os.path.join(ICI, "ihm_boutons", "Machine.cs")


def lire(p):
    with open(p, encoding="utf-8-sig", newline="") as f:                           # garde les fins de ligne d'origine
        return f.read()


def ecrire(p, texte):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(texte)


def remplacer_une_fois(texte, ancien, nouveau, fichier):
    """Remplace exactement UNE occurrence ; s'arrête avec un message clair si le repère n'est pas trouvé."""
    n = texte.count(ancien)
    if n != 1:
        sys.exit(f"!! {fichier} : repère « {ancien.strip()[:60]} » trouvé {n} fois (il faut 1). Rien n'est compilé.\n"
                 f"   L'IHM d'origine a peut-être changé : envoyez ce message à Claude.")
    return texte.replace(ancien, nouveau)


def ligne_apres(texte, repere, nouvelle, fichier):
    """Ajoute « nouvelle » sur une ligne À PART, juste après la ligne qui contient le repère (une seule fois)."""
    remplacer_une_fois(texte, repere, repere, fichier)                    # vérifie : exactement 1 repère
    i = texte.index(repere)
    fin = texte.find("\n", i)                                          # fin de cette ligne
    nl = "\r\n" if texte[fin - 1:fin] == "\r" else "\n"                  # garde CRLF ou LF comme le fichier
    return texte[:fin + 1] + nouvelle + nl + texte[fin + 1:]


def main():
    if not os.path.isfile(os.path.join(SOURCE, "VitisIHM.csproj")):
        sys.exit(f"!! IHM d'origine introuvable : {SOURCE}")
    if not os.path.isfile(MACHINE_CS):
        sys.exit(f"!! Fichier manquant : {MACHINE_CS}")

    # 1. copie propre (on refait la copie à chaque fois, l'original n'est jamais écrit)
    if os.path.isdir(COPIE):
        shutil.rmtree(COPIE)
    shutil.copytree(SOURCE, COPIE, ignore=shutil.ignore_patterns("bin", "obj"))
    print(f"Copie : {SOURCE}\n     -> {COPIE}")

    # 2a. MainWindow.axaml : 3e ligne (Auto) + la barre en bas
    p = os.path.join(COPIE, "MainWindow.axaml")
    t = lire(p)
    racine = '<Grid RowDefinitions="Auto,*">'                       # la grille RACINE = la 1re après <Window
    i = t.find(racine, t.find("<Window"))
    if t.find("<Window") < 0 or i < 0:
        sys.exit("!! MainWindow.axaml : grille racine introuvable")
    t = t[:i] + '<Grid RowDefinitions="Auto,*,Auto">' + t[i + len(racine):]
    fin = re.search(r"</Grid>\s*</Window>\s*$", t)
    if not fin:
        sys.exit("!! MainWindow.axaml : fin « </Grid></Window> » introuvable")
    barre = ('  <!-- BARRE MACHINE (ajoutée par installer_ihm_boutons.py, remplie par Machine.cs) -->\n'
             '    <Border x:Name="BarreMachine" Grid.Row="2"/>\n  ')
    t = t[:fin.start()] + barre + t[fin.start():]
    t = t.replace('Title="Vitis Optima — Vision caméra 1"', 'Title="Vitis Optima — Vision + machine"')
    ecrire(p, t)

    # 2b. MainWindow.axaml.cs : branchements
    p = os.path.join(COPIE, "MainWindow.axaml.cs")
    t = lire(p)
    t = ligne_apres(t, "InitPages();", "        InitMachine();                                         // barre machine (Machine.cs)", "MainWindow.axaml.cs")
    t = ligne_apres(t, "MajOperateur(r, m, ok);", "            MajMachine(r);                                         // barre machine (Machine.cs)", "MainWindow.axaml.cs")
    ecrire(p, t)

    # 2c. ClientVision.cs : envoyer une ligne « B NOM valeur »
    p = os.path.join(COPIE, "ClientVision.cs")
    t = lire(p)
    methode = '''    /// <summary>Envoie une ligne de commande à Python (boutons machine : « B DEPART », « B JOG_TRANSLATION 1 »).</summary>
    public void EnvoyerLigne(string ligne)
    {
        lock (_verrou)
        {
            if (_flux == null) return;
            try
            {
                var b = Encoding.UTF8.GetBytes(ligne + "\\n");
                _flux.Write(b, 0, b.Length);
            }
            catch (Exception) { /* la boucle réseau se rendra compte de la coupure */ }
        }
    }

    private void Fermer()'''
    t = remplacer_une_fois(t, "    private void Fermer()", methode, "ClientVision.cs")
    ecrire(p, t)

    # 2d. la barre elle-même
    shutil.copy(MACHINE_CS, os.path.join(COPIE, "Machine.cs"))
    print("Barre machine ajoutée à la copie (MainWindow.axaml, MainWindow.axaml.cs, ClientVision.cs, Machine.cs)")

    # 3. compilation
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        print("!! dotnet introuvable : compiler à la main :  cd VitisIHM && dotnet build -c Release")
        return
    print("Compilation (dotnet build -c Release)…")
    r = subprocess.run([dotnet, "build", "-c", "Release"], cwd=COPIE)
    if r.returncode == 0:
        print("\nOK : IHM avec boutons prête. Lancer :  python3 main.py 41968012 --cam2 42057811")
    else:
        print("\n!! Erreur de compilation : copiez les lignes « error CS… » ou « error AVLN… » à Claude.")


if __name__ == "__main__":
    main()
