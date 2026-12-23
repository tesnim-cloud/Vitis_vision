// Machine.cs — BARRE MACHINE en bas de la fenêtre + boutons MANUELS de la page MAINTENANCE
// (suite de MainWindow, même classe « partial »). Disposition : dessin de Tesnim du 21/12/2026.
//
//   ┌ état de la RPi + étape du cycle (texte de ce qu'il faut faire) ─────────────────────────────────────────────┐
//   │ DÉPART │ SERRER │ DESSERRER │ ANGLE   │ COUPE │  (boutons du moment)  │ PAS À PAS │ SUIVANT │            │
//   │ ORIGINE│      VALIDER       │ VALIDER │       │  OUI / NON / TERMINÉ  │           │         │   ARRÊT    │
//   └─────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
//   • la MÊME barre sur les pages OPÉRATEUR et MAINTENANCE ; sur l'ACCUEIL : l'état + ARRÊT seulement ;
//   • chaque bouton envoie « B NOM [valeur] » à Python (serveur_ihm.py → main.py → rpi_v1.py → RPi) ;
//   • Python dit quels boutons sont possibles (« boutons_actifs ») : les autres sont grisés ; le bouton que le cycle
//     ATTEND est en vert vif (classe « attendu ») ; ARRÊT n'est jamais grisé ;
//   • SERRER / DESSERRER : pendant le cycle (attente « mandrin ») → SERRER_BRANCHE / DESSERRER_BRANCHE ;
//     hors cycle (machine prête) → SERRER / DESSERRER manuels ;
//   • VALIDER (sous SERRER / DESSERRER) = OK_CYCLE (branche bien tenue) ; ANGLE = lancer l'essai de rotation 26 × 10° ;
//     VALIDER (sous ANGLE) = ANGLE_OK ; COUPE = COUPE_OK (ordre de couper) ;
//   • boutons « du moment » (visibles seulement quand ils servent) : OUI COUPER ICI / NON RETOUR ORIGINE (coupe hors
//     course), TERMINÉ (après l'analyse caméra 2), ACQUITTER (défaut), REPRENDRE / ABANDONNER (après ARRÊT ou un
//     problème : l'étape arrêtée est refaite, sans recommencer la branche — Tesnim 23/12).
// Page MAINTENANCE, colonne du milieu : ±1 / ±10 mm, ±10°, ZÉRO °, REPÈRE CAM 1 / LAME / CAM 2 (PanneauManuel).
using System.Globalization;
using System.Text.Json;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;

namespace VitisIHM;

public partial class MainWindow
{
    // ------------------------------------------------------------------ boutons de la BARRE (opérateur + maintenance)
    // (texte, colonne, ligne, nombre de colonnes, style, comment choisir le nom envoyé selon les boutons actifs)
    // « cible » renvoie le nom à envoyer à Python, ou null si le bouton n'est pas possible maintenant (grisé).
    private static readonly (string texte, int col, int ligne, int span, string style, Func<HashSet<string>, string?> cible)[] BoutonsCycle =
    {
        ("DÉPART",    0, 0, 1, "vert", a => a.Contains("DEPART") ? "DEPART" : null),
        ("ORIGINE",   0, 1, 1, "",     a => a.Contains("ORIGINE") ? "ORIGINE" : null),
        ("SERRER",    1, 0, 1, "",     a => a.Contains("SERRER_BRANCHE") ? "SERRER_BRANCHE" : a.Contains("SERRER") ? "SERRER" : null),
        ("DESSERRER", 2, 0, 1, "",     a => a.Contains("DESSERRER_BRANCHE") ? "DESSERRER_BRANCHE" : a.Contains("DESSERRER") ? "DESSERRER" : null),
        ("VALIDER ✔", 1, 1, 2, "",     a => a.Contains("OK_CYCLE") ? "OK_CYCLE" : null),        // branche bien tenue
        ("ANGLE",     3, 0, 1, "",     a => a.Contains("ANGLE") ? "ANGLE" : null),              // lance l'essai 26 × 10°
        ("VALIDER ✔", 3, 1, 1, "",     a => a.Contains("ANGLE_OK") ? "ANGLE_OK" : null),        // rotation vue : la suite
        ("COUPE",     4, 0, 1, "",     a => a.Contains("COUPE_OK") ? "COUPE_OK" : null),        // ordre de couper
        ("PAS À PAS", 6, 0, 1, "",     a => a.Contains("PAS_A_PAS") ? "PAS_A_PAS" : null),
        ("SUIVANT ▶", 7, 0, 1, "",     a => a.Contains("SUIVANT") ? "SUIVANT" : null),
    };
    // boutons « du moment » : visibles SEULEMENT quand le cycle les attend (nom envoyé, texte, style)
    private static readonly (string nom, string texte, string style)[] BoutonsMoment =
    {
        ("COUPER_BOUT",   "OUI, COUPER ICI",     "vert"),
        ("ANNULER_COUPE", "NON, RETOUR ORIGINE", ""),
        ("TERMINE",       "TERMINÉ ✔",           "vert"),
        ("ACQUITTER",     "ACQUITTER",           ""),
        // après ARRÊT ou un problème (nœud pas trouvé…) : on corrige, puis on REFAIT l'étape, ou on abandonne (23/12)
        ("REPRENDRE",     "REPRENDRE ▶",         "vert"),
        ("ABANDONNER",    "ABANDONNER (ORIGINE)", ""),
    };
    // boutons MANUELS de la page MAINTENANCE (nom envoyé, texte, valeur)
    private static readonly (string nom, string texte, double? valeur)[] BoutonsManuels =
    {
        ("JOG_TRANSLATION", "− 10 mm", -10.0), ("JOG_TRANSLATION", "+ 10 mm", +10.0),
        ("JOG_TRANSLATION", "− 1 mm",  -1.0),  ("JOG_TRANSLATION", "+ 1 mm",  +1.0),
        ("JOG_ROTATION",    "− 10°",   -10.0), ("JOG_ROTATION",    "+ 10°",   +10.0),
        ("ZERO_ROTATION",   "ZÉRO °",  null),  ("ACQUITTER",       "ACQUITTER", null),
        // mesure des distances caméra 1 → lame → caméra 2 (Tesnim 16/12), écrites dans reglages_machine.json
        ("REPERE_CAM1",     "REPÈRE CAM 1", null), ("REPERE_LAME", "REPÈRE LAME", null),
        ("REPERE_CAM2",     "REPÈRE CAM 2", null),
    };

    // noms permis par page (sécurité : un bouton caché ne peut rien envoyer). ARRÊT : toujours.
    private static readonly HashSet<string> NomsCycle = new()
    {
        "DEPART", "ORIGINE", "SERRER", "DESSERRER", "SERRER_BRANCHE", "DESSERRER_BRANCHE", "OK_CYCLE", "ANGLE",
        "ANGLE_OK", "COUPE_OK", "PAS_A_PAS", "SUIVANT", "COUPER_BOUT", "ANNULER_COUPE", "TERMINE", "ACQUITTER",
        "REPRENDRE", "ABANDONNER",
    };

    private readonly List<(Func<HashSet<string>, string?> cible, int ligne, Button bouton)> _btnCycle = new();
    private readonly List<(string nom, Button bouton)> _btnMoment = new(), _btnManuel = new();
    private HashSet<string> _actifs = new();                 // boutons actifs (dernière trame de Python)
    private Grid _grilleCycle = new();
    private Button _btnArret = new(), _btnPasAPas = new();
    private TextBlock _txtMachineEtat = new(), _txtMachineErreur = new();
    private Border _pastilleMachine = new();

    /// <summary>Construit la barre machine et les boutons manuels (appelé une fois, à la fin du constructeur).</summary>
    private void InitMachine()
    {
        // --- état de la machine (1re ligne de la barre) : ce que fait le cycle / ce qu'il faut faire
        _txtMachineEtat = new TextBlock { FontSize = 18, FontWeight = FontWeight.SemiBold, Foreground = Brushes.White,
                                          TextWrapping = TextWrapping.Wrap };
        _txtMachineErreur = new TextBlock { FontSize = 15, Foreground = new SolidColorBrush(Avalonia.Media.Color.Parse("#FF8A80")),
                                            TextWrapping = TextWrapping.Wrap };
        _pastilleMachine = new Border { CornerRadius = new CornerRadius(10), Padding = new Thickness(14, 6),
                                        Margin = new Thickness(4, 0, 4, 8),
                                        Background = new SolidColorBrush(Avalonia.Media.Color.Parse("#3A2222")),
                                        Child = new StackPanel { Spacing = 2, Children = { _txtMachineEtat, _txtMachineErreur } } };

        // --- grille des boutons : 8 colonnes de boutons + ARRÊT (2 lignes de haut) à droite
        _grilleCycle = new Grid
        {
            ColumnDefinitions = new ColumnDefinitions("*,*,*,*,*,2*,*,*,1.3*"),   // col 5 = boutons du moment (plus large)
            RowDefinitions = new RowDefinitions("Auto,Auto"),
        };
        foreach (var (texte, col, ligne, span, style, cible) in BoutonsCycle)
        {
            var b = NouveauBouton(texte, style, 60);
            var c = cible;
            b.Click += (_, _) => { var nom = c(_actifs); if (nom != null) BoutonMachine(nom, null); };
            Grid.SetColumn(b, col); Grid.SetRow(b, ligne); Grid.SetColumnSpan(b, span);
            b.Margin = new Thickness(4, 3);
            _grilleCycle.Children.Add(b);
            _btnCycle.Add((cible, ligne, b));
            if (texte == "PAS À PAS") _btnPasAPas = b;
        }
        var moment = new WrapPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Center,
                                     VerticalAlignment = VerticalAlignment.Center };
        foreach (var (nom, texte, style) in BoutonsMoment)
        {
            var b = NouveauBouton(texte, style, 60);
            b.MinWidth = 170; b.Margin = new Thickness(4, 3); b.IsVisible = false;
            string n = nom;
            b.Click += (_, _) => BoutonMachine(n, null);
            moment.Children.Add(b);
            _btnMoment.Add((nom, b));
        }
        Grid.SetColumn(moment, 5); Grid.SetRowSpan(moment, 2);
        _grilleCycle.Children.Add(moment);
        _btnArret = NouveauBouton("ARRÊT", "rouge", 126);              // ARRÊT : gros, à droite, jamais grisé
        _btnArret.FontSize = 22; _btnArret.Margin = new Thickness(8, 3, 4, 3);
        _btnArret.Click += (_, _) => BoutonMachine("ARRET", null);
        Grid.SetColumn(_btnArret, 8); Grid.SetRowSpan(_btnArret, 2);
        _grilleCycle.Children.Add(_btnArret);

        var pile = new StackPanel { Children = { _pastilleMachine, _grilleCycle } };
        BarreMachine.Background = new SolidColorBrush(Avalonia.Media.Color.Parse("#0E1216"));
        BarreMachine.BorderBrush = new SolidColorBrush(Avalonia.Media.Color.Parse("#2A323C"));
        BarreMachine.BorderThickness = new Thickness(0, 1, 0, 0);
        BarreMachine.Padding = new Thickness(10, 8);
        BarreMachine.Child = pile;
        _txtMachineEtat.Text = "MACHINE : en attente de Python…";

        // --- boutons MANUELS (page MAINTENANCE, colonne du milieu)
        foreach (var (nom, texte, valeur) in BoutonsManuels)
        {
            var b = NouveauBouton(texte, "", 54);
            b.Width = 170; b.Margin = new Thickness(3);
            string n = nom; double? v = valeur;
            b.Click += (_, _) => BoutonMachine(n, v);
            PanneauManuel.Children.Add(b);
            _btnManuel.Add((nom, b));
        }
    }

    private static Button NouveauBouton(string texte, string style, double hauteur)
    {
        var b = new Button { Content = texte, MinHeight = hauteur };
        b.Classes.Add("tactile");
        if (style != "") b.Classes.Add(style);
        return b;
    }

    /// <summary>Un appui : envoie « B NOM [valeur] » à Python. ARRÊT part TOUJOURS, quel que soit le mode.</summary>
    private void BoutonMachine(string nom, double? valeur)
    {
        if (nom != "ARRET")
        {
            bool autorise = _mode switch                                // sécurité : bouton permis sur cette page ?
            {
                ModeIhm.Operateur => NomsCycle.Contains(nom),
                ModeIhm.Admin => NomsCycle.Contains(nom) || _btnManuel.Any(x => x.nom == nom),
                _ => false,
            };
            if (!autorise) return;
        }
        string ligne = valeur == null ? $"B {nom}" : $"B {nom} {valeur.Value.ToString(CultureInfo.InvariantCulture)}";
        _client.EnvoyerLigne(ligne);
    }

    /// <summary>Met à jour la barre avec le bloc « machine » de la trame (appelé à chaque trame).</summary>
    private void MajMachine(JsonElement r)
    {
        bool pageCycle = _mode is ModeIhm.Operateur or ModeIhm.Admin;   // barre complète : opérateur + maintenance

        if (!r.TryGetProperty("machine", out var m) || m.ValueKind != JsonValueKind.Object)
        {
            _txtMachineEtat.Text = "MACHINE : non utilisée (lancer avec lancer_vitis.sh / main.py)";
            _txtMachineErreur.Text = "";
            _actifs = new HashSet<string>();
            MajBoutons(pageCycle, false);
            return;
        }

        bool connecte = MBool(m, "connecte") == true;
        string mode = MTexte(m, "mode") ?? "?";
        _actifs = new HashSet<string>();
        if (m.TryGetProperty("boutons_actifs", out var ba) && ba.ValueKind == JsonValueKind.Array)
            foreach (var x in ba.EnumerateArray())
                if (x.ValueKind == JsonValueKind.String) _actifs.Add(x.GetString()!);
        MajBoutons(pageCycle, MBool(m, "pas_a_pas") == true);

        if (!connecte)
        {
            _txtMachineEtat.Text = "MACHINE : RPi NON CONNECTÉE (câble, adresse 192.168.10.2, service vitis-rpi ?)";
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
            if (_mode == ModeIhm.Admin && m.TryGetProperty("detection", out var det) && det.ValueKind == JsonValueKind.Object)
                _txtMachineEtat.Text +=                                // MAINTENANCE : dernier résultat de la détection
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

    /// <summary>Visible / grisé / « attendu » pour chaque bouton, selon la page et les boutons actifs.</summary>
    private void MajBoutons(bool pageCycle, bool pasAPas)
    {
        // noms que le cycle ATTEND maintenant (attente opérateur + SUIVANT du pas à pas) → bouton en vert vif
        var attendus = new HashSet<string>(_actifs.Where(n => n is "SERRER_BRANCHE" or "DESSERRER_BRANCHE" or "OK_CYCLE"
                                                             or "ANGLE" or "ANGLE_OK" or "COUPE_OK" or "SUIVANT"));
        bool maint = _mode == ModeIhm.Admin;
        foreach (var (cible, ligne, b) in _btnCycle)
        {
            string? nom = cible(_actifs);
            // dessin de Tesnim : en MAINTENANCE une seule rangée (DÉPART … SUIVANT, en rouge) ; ORIGINE / VALIDER
            // n'y apparaissent que quand le cycle les attend. En OPÉRATEUR : les 2 rangées, toujours.
            b.IsVisible = pageCycle && (!maint || ligne == 0 || nom != null);
            b.IsEnabled = nom != null;
            b.Classes.Set("rouge", maint);
            b.Classes.Set("attendu", nom != null && attendus.Contains(nom));
        }
        _btnPasAPas.Content = pasAPas ? "PAS À PAS : OUI" : "PAS À PAS : NON";  // texte = état actuel
        foreach (var (nom, b) in _btnMoment)                           // boutons du moment : seulement quand ils servent
            b.IsVisible = pageCycle && _actifs.Contains(nom);
        foreach (var (nom, b) in _btnManuel)                           // MAINTENANCE : grisés si pas possibles
            b.IsEnabled = _actifs.Contains(nom);
        _btnArret.IsEnabled = true;                                    // ARRÊT : jamais grisé, sur toutes les pages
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
