// Machine.cs — BARRE MACHINE en bas de la fenêtre (suite de MainWindow, même classe « partial »).
//   • état de la RPi (connectée, PRET / OCCUPE / DEFAUT, position, angle, mandrin, AU) + étape du cycle ;
//   • défauts et dernière erreur en rouge ;
//   • boutons tactiles qui envoient « B NOM [valeur] » à Python (serveur_ihm.py → main.py → rpi_v1.py → RPi).
// Qui voit quoi :
//   ACCUEIL, RÉSULTATS : ARRÊT seulement (lecture seule, mais on peut toujours arrêter la machine) ;
//   OPÉRATEUR          : DÉPART, PAS À PAS, SUIVANT, ARRÊT, ORIGINE, ACQUITTER
//                        + SERRER / DESSERRER / OK (mandrin à la main ; visibles seulement quand le cycle les attend) ;
//   PAS À PAS = le cycle s'arrête après chaque étape confirmée ; SUIVANT = autoriser l'étape suivante ;
//   ADMIN              : tout (+ serrer / desserrer, zéro rotation, ±1 mm, ±10°).
// Python décide quels boutons sont possibles (« boutons_actifs ») : les autres sont grisés. ARRÊT n'est jamais grisé.
// Fait partie de vitis_machine/pc/VitisIHM (copie de classification_diametre/VitisIHM + barre machine).
using System.Globalization;
using System.Text.Json;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;

namespace VitisIHM;

public partial class MainWindow
{
    // (nom envoyé à Python, texte du bouton, style, valeur, modes où le bouton est visible)
    private static readonly (string nom, string texte, string style, double? valeur, ModeIhm[] modes)[] BoutonsMachine =
    {
        ("DEPART",          "DÉPART",      "vert",  null,  new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        // pendant le cycle (Tesnim 16/12) : visibles SEULEMENT quand le cycle les attend
        ("SERRER_BRANCHE",    "SERRER",    "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("DESSERRER_BRANCHE", "DESSERRER", "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("OK_CYCLE",          "OK ✔",      "vert", null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        // angle (Tesnim 16/12) : rotation AUTO 26 × 10°, puis l'opérateur valide le meilleur angle (ou refait)
        ("ANGLE_OK",          "ANGLE OK ✔",       "vert", null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("REFAIRE_ROTATION",  "REFAIRE ROTATION", "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        // 1re fois : amener le nœud sous la lame, puis LAME ICI (distance caméra → lame enregistrée)
        ("LAME_M10",          "− 10 mm",          "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("LAME_M1",           "− 1 mm",           "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("LAME_P1",           "+ 1 mm",           "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("LAME_P10",          "+ 10 mm",          "",     null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("LAME_ICI",          "LAME ICI ✔",       "vert", null, new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("PAS_A_PAS",       "PAS À PAS",   "",      null,  new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("SUIVANT",         "SUIVANT ▶",   "vert",  null,  new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("ORIGINE",         "ORIGINE",     "",      null,  new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("SERRER",          "SERRER",      "",      null,  new[] { ModeIhm.Admin }),
        ("DESSERRER",       "DESSERRER",   "",      null,  new[] { ModeIhm.Admin }),
        ("ZERO_ROTATION",   "ZÉRO °",      "",      null,  new[] { ModeIhm.Admin }),
        ("JOG_TRANSLATION", "− 10 mm",     "",      -10.0, new[] { ModeIhm.Admin }),
        ("JOG_TRANSLATION", "− 1 mm",      "",      -1.0,  new[] { ModeIhm.Admin }),
        ("JOG_TRANSLATION", "+ 1 mm",      "",      +1.0,  new[] { ModeIhm.Admin }),
        ("JOG_TRANSLATION", "+ 10 mm",     "",      +10.0, new[] { ModeIhm.Admin }),
        // mesure des distances caméra 1 → lame → caméra 2 (Tesnim 16/12), écrites dans reglages_machine.json
        ("REPERE_CAM1",     "REPÈRE CAM 1", "",     null,  new[] { ModeIhm.Admin }),
        ("REPERE_LAME",     "REPÈRE LAME",  "",     null,  new[] { ModeIhm.Admin }),
        ("REPERE_CAM2",     "REPÈRE CAM 2", "",     null,  new[] { ModeIhm.Admin }),
        ("JOG_ROTATION",    "− 10°",       "",      -10.0, new[] { ModeIhm.Admin }),
        ("JOG_ROTATION",    "+ 10°",       "",      +10.0, new[] { ModeIhm.Admin }),
        ("ACQUITTER",       "ACQUITTER",   "",      null,  new[] { ModeIhm.Operateur, ModeIhm.Admin }),
        ("ARRET",           "ARRÊT",       "rouge", null,  new[] { ModeIhm.Accueil, ModeIhm.Operateur, ModeIhm.Resultats, ModeIhm.Admin }),
    };

    private readonly List<(string nom, ModeIhm[] modes, Button bouton)> _btnMachine = new();
    private TextBlock _txtMachineEtat = new(), _txtMachineErreur = new();
    private Border _pastilleMachine = new();

    /// <summary>Construit la barre machine (appelé une fois, à la fin du constructeur).</summary>
    private void InitMachine()
    {
        _txtMachineEtat = new TextBlock { FontSize = 18, FontWeight = FontWeight.SemiBold, Foreground = Brushes.White,
                                          TextWrapping = TextWrapping.Wrap };
        _txtMachineErreur = new TextBlock { FontSize = 15, Foreground = new SolidColorBrush(Avalonia.Media.Color.Parse("#FF8A80")),
                                            TextWrapping = TextWrapping.Wrap };
        _pastilleMachine = new Border { CornerRadius = new CornerRadius(10), Padding = new Thickness(14, 8),
                                        Background = new SolidColorBrush(Avalonia.Media.Color.Parse("#3A2222")),
                                        Child = new StackPanel { Spacing = 2, Children = { _txtMachineEtat, _txtMachineErreur } } };

        var boutons = new WrapPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right,
                                      VerticalAlignment = VerticalAlignment.Center };
        foreach (var (nom, texte, style, valeur, modes) in BoutonsMachine)
        {
            var b = new Button { Content = texte, MinWidth = 120, MinHeight = 56, Margin = new Thickness(4, 2) };
            b.Classes.Add("tactile");
            if (style != "") b.Classes.Add(style);
            string n = nom; double? v = valeur;
            b.Click += (_, _) => BoutonMachine(n, v);
            boutons.Children.Add(b);
            _btnMachine.Add((nom, modes, b));
        }

        var grille = new Grid { ColumnDefinitions = new ColumnDefinitions("*,Auto") };
        grille.Children.Add(_pastilleMachine);
        Grid.SetColumn(boutons, 1);
        grille.Children.Add(boutons);
        BarreMachine.Background = new SolidColorBrush(Avalonia.Media.Color.Parse("#0E1216"));
        BarreMachine.BorderBrush = new SolidColorBrush(Avalonia.Media.Color.Parse("#2A323C"));
        BarreMachine.BorderThickness = new Thickness(0, 1, 0, 0);
        BarreMachine.Padding = new Thickness(12, 8);
        BarreMachine.Child = grille;
        _txtMachineEtat.Text = "MACHINE : en attente de Python…";
    }

    /// <summary>Un appui : envoie « B NOM [valeur] » à Python. ARRÊT part TOUJOURS, quel que soit le mode.</summary>
    private void BoutonMachine(string nom, double? valeur)
    {
        if (nom != "ARRET")
        {
            var autorise = _btnMachine.Any(x => x.nom == nom && x.modes.Contains(_mode));
            if (!autorise) return;                                     // sécurité : bouton pas permis dans ce mode
        }
        string ligne = valeur == null ? $"B {nom}" : $"B {nom} {valeur.Value.ToString(CultureInfo.InvariantCulture)}";
        _client.EnvoyerLigne(ligne);
    }

    /// <summary>Met à jour la barre avec le bloc « machine » de la trame (appelé à chaque trame).</summary>
    private void MajMachine(JsonElement r)
    {
        foreach (var (_, modes, b) in _btnMachine)
            b.IsVisible = modes.Contains(_mode);                       // boutons du mode affiché

        if (!r.TryGetProperty("machine", out var m) || m.ValueKind != JsonValueKind.Object)
        {
            _txtMachineEtat.Text = "MACHINE : non utilisée (lancer avec vision_machine_ihm/main.py)";
            _txtMachineErreur.Text = "";
            foreach (var (_, _, b) in _btnMachine) b.IsEnabled = false;
            return;
        }

        bool connecte = MBool(m, "connecte") == true;
        string mode = MTexte(m, "mode") ?? "?";
        var actifs = new HashSet<string>();
        if (m.TryGetProperty("boutons_actifs", out var ba) && ba.ValueKind == JsonValueKind.Array)
            foreach (var x in ba.EnumerateArray())
                if (x.ValueKind == JsonValueKind.String) actifs.Add(x.GetString()!);
        foreach (var (nom, _, b) in _btnMachine)
            b.IsEnabled = nom == "ARRET" || actifs.Contains(nom);      // ARRÊT jamais grisé
        foreach (var (nom, modes, b) in _btnMachine)                   // boutons d'attente : cachés hors de leur attente
            if (nom is "SERRER_BRANCHE" or "DESSERRER_BRANCHE" or "OK_CYCLE"
                    or "ANGLE_OK" or "REFAIRE_ROTATION"
                    or "LAME_M10" or "LAME_M1" or "LAME_P1" or "LAME_P10" or "LAME_ICI")
                b.IsVisible = modes.Contains(_mode) && actifs.Contains(nom);
        bool pasAPas = MBool(m, "pas_a_pas") == true;                  // texte du bouton = état actuel
        foreach (var (nom, _, b) in _btnMachine)
            if (nom == "PAS_A_PAS") b.Content = pasAPas ? "PAS À PAS : OUI" : "PAS À PAS : NON";

        if (!connecte)
        {
            _txtMachineEtat.Text = "MACHINE : RPi NON CONNECTÉE (câble, adresse 192.168.10.2, programme de Julien ?)";
            _pastilleMachine.Background = new SolidColorBrush(Avalonia.Media.Color.Parse("#3A2222"));
        }
        else
        {
            string puissance = m.TryGetProperty("puissance", out var pu) ? pu.ValueKind switch
            {
                JsonValueKind.True => "AU : puissance OK",
                JsonValueKind.False => "AU : PUISSANCE COUPÉE",
                _ => "AU non surveillé",
            } : "";
            string origine = MBool(m, "origine_faite") == true ? "" : " · ORIGINE À FAIRE";
            _txtMachineEtat.Text =
                $"{mode} · {MTexte(m, "texte") ?? ""}\n" +
                $"position {MNombre(m, "position_mm")} mm · angle {MNombre(m, "angle_deg")}° · " +
                $"mandrin {MTexte(m, "mandrin") ?? "?"} · lame {MTexte(m, "lame") ?? "?"} · {puissance}{origine}" +
                $" · {MNombre(m, "n_branches", 0)} branche(s)";
            if (m.TryGetProperty("detection", out var det) && det.ValueKind == JsonValueKind.Object)
                _txtMachineEtat.Text +=                                // dernier résultat de la détection (caméra 1)
                    $"\nDétection : coupe à {MNombre(det, "position_coupe_mm")} mm · catégorie {MTexte(det, "categorie") ?? "?"}" +
                    $" · grand D {MNombre(det, "grand_D", 3)} · petit D {MNombre(det, "petit_D", 3)} mm · surface {MNombre(det, "surface")} mm²";
            _pastilleMachine.Background = new SolidColorBrush(Avalonia.Media.Color.Parse(mode switch
            {
                "PRET" => "#1F3A24",
                "OCCUPE" => "#1E3550",
                "DEFAUT" => "#5A2A2A",
                _ => "#26313C",
            }));
        }

        var erreurs = new List<string>();
        if (m.TryGetProperty("defauts", out var d) && d.ValueKind == JsonValueKind.Array && d.GetArrayLength() > 0)
            erreurs.Add("DÉFAUT " + string.Join(", ", d.EnumerateArray().Select(x => x.ToString())) + " → corriger puis ACQUITTER");
        if (m.TryGetProperty("erreur", out var e) && e.ValueKind == JsonValueKind.Object)
            erreurs.Add($"{MTexte(e, "code") ?? ""} : {MTexte(e, "texte") ?? ""}");
        _txtMachineErreur.Text = string.Join("   ·   ", erreurs);
        _txtMachineErreur.IsVisible = erreurs.Count > 0;
    }

    // ------------------------------------------------------------------ petits outils JSON (noms propres à ce fichier)
    private static string? MTexte(JsonElement e, string nom) =>
        e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    private static bool? MBool(JsonElement e, string nom)
    {
        if (!e.TryGetProperty(nom, out var v)) return null;            // champ absent
        if (v.ValueKind == JsonValueKind.True) return true;
        if (v.ValueKind == JsonValueKind.False) return false;
        return null;                                                   // null ou autre type
    }

    private static string MNombre(JsonElement e, string nom, int dec = 2) =>
        e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.Number
            ? v.GetDouble().ToString("N" + dec, FR) : "—";
}
