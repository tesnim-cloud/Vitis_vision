// MainWindow.axaml.cs — le « comportement » de la fenêtre :
//   • reçoit les trames de Python (ClientVision) et met à jour l'image, les cartes et les 2 graphiques ;
//   • envoie à Python les touches appuyées dans la fenêtre ;
//   • graphiques ScottPlot : zoom à la molette, déplacement à la souris, valeur sous la souris.
using System.Globalization;
using System.Text.Json;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Media.Imaging;
using Avalonia.Threading;
using ScottPlot;
using ScottPlot.Avalonia;

namespace VitisIHM;

public partial class MainWindow : Window
{
    private static readonly CultureInfo FR = CultureInfo.GetCultureInfo("fr-FR");   // 12,345 (virgule)

    private readonly ClientVision _client;
    private Trame? _enAttente;              // dernière trame reçue, pas encore affichée
    private int _affichagePrevu;            // 1 = une mise à jour de l'écran est déjà prévue
    private Bitmap? _image;                 // image affichée (libérée quand une nouvelle arrive)
    private int _nImages;                   // pour calculer les images / seconde
    private DateTime _debutFps = DateTime.Now;
    private bool _autoProfil = true, _autoFace = true;   // recadrage automatique (désactivé après un zoom souris)

    // Données des graphiques (gardées pour afficher la valeur sous la souris)
    private double[] _pos = Array.Empty<double>(), _dia = Array.Empty<double>();
    private double[] _lam = Array.Empty<double>(), _larg = Array.Empty<double>();
    private string _u = "mm";

    // Valeurs affichées dans les cartes (créées par le code) : nom de la mesure → TextBlock
    private readonly List<(string titre, List<(string etiquette, Func<Mesures, string> valeur, TextBlock txt)> lignes)> _cartes = new();

    public MainWindow()
    {
        InitializeComponent();
        CreerCartes();
        StyleGraphe(GrapheProfil.Plot, "position dans le rectangle", "diamètre");
        StyleGraphe(GrapheFace.Plot, "position le long de la ligne de coupe", "profondeur");
        GrapheProfil.Refresh();
        GrapheFace.Refresh();

        // souris sur les graphiques : valeur sous le curseur + zoom manuel = plus de recadrage automatique
        GrapheProfil.PointerMoved += (_, e) => Survol(GrapheProfil, e, true);
        GrapheFace.PointerMoved += (_, e) => Survol(GrapheFace, e, false);
        GrapheProfil.PointerWheelChanged += (_, _) => _autoProfil = false;
        GrapheFace.PointerWheelChanged += (_, _) => _autoFace = false;
        GrapheProfil.PointerPressed += (_, _) => _autoProfil = false;
        GrapheFace.PointerPressed += (_, _) => _autoFace = false;
        BtnAutoProfil.Click += (_, _) => { _autoProfil = true; GrapheProfil.Plot.Axes.AutoScale(); GrapheProfil.Refresh(); };
        BtnAutoFace.Click += (_, _) => { _autoFace = true; GrapheFace.Plot.Axes.AutoScale(); GrapheFace.Refresh(); };

        // connexion à Python
        _client = new ClientVision(Program.Hote, Program.Port);
        _client.ConnexionChangee += ok => Dispatcher.UIThread.Post(() => AfficherConnexion(ok));
        _client.TrameRecue += RecevoirTrame;
        Closed += (_, _) => _client.Dispose();
        KeyDown += ToucheAppuyee;

        // boutons de réglage vision (page MAINTENANCE) : chaque bouton envoie sa touche (Tag) à Python, comme le clavier
        foreach (var panneau in new[] { BoutonsCam1, BoutonsCam2, BoutonsVision })
            foreach (var b in panneau.Children.OfType<Button>())
                b.Click += (_, _) => EnvoyerCode(((string?)b.Tag ?? " ")[0]);

        // plein écran sur l'écran tactile (option --plein-ecran, lancée par Python)
        if (Program.PleinEcran) Opened += (_, _) => PleinEcranTactile();

        // pages Accueil / Opérateur / Résultats / Admin + connexion (Pages.cs)
        InitPages();
        InitMachine();                                         // barre machine (Machine.cs)
        InitDetails();                                         // MAINTENANCE : détails de l'oblong cam 1 / cam 2 (Details.cs)
    }

    // =========================================================================================== PLEIN ÉCRAN
    /// <summary>
    /// Place la fenêtre sur le bon écran puis la met en plein écran.
    /// Écran choisi : --ecran N s'il est donné ; sinon le seul écran, ou s'il y en a plusieurs le 1er
    /// qui n'est PAS l'écran principal (le PC de dev = principal, l'écran tactile = secondaire).
    /// </summary>
    private void PleinEcranTactile()
    {
        var ecrans = Screens.All;                                     // liste des écrans branchés
        for (int i = 0; i < ecrans.Count; i++)                        // affichée dans le terminal : aide pour --ecran
            Console.WriteLine($"Écran {i} : {ecrans[i].Bounds.Width}×{ecrans[i].Bounds.Height}" +
                              $" en ({ecrans[i].Bounds.X},{ecrans[i].Bounds.Y}){(ecrans[i].IsPrimary ? " principal" : "")}");
        Avalonia.Platform.Screen? cible = Program.Ecran >= 0 && Program.Ecran < ecrans.Count ? ecrans[Program.Ecran]
                      : ecrans.Count > 1 ? ecrans.FirstOrDefault(e => !e.IsPrimary) ?? ecrans[0]
                      : ecrans.FirstOrDefault();
        if (cible != null)
            Position = cible.Bounds.Position;                         // fenêtre déplacée sur l'écran choisi
        WindowState = WindowState.FullScreen;                         // puis plein écran (sans bordure ni barre)
    }

    // =========================================================================================== RÉCEPTION
    /// <summary>
    /// Appelé dans le fil réseau. On garde seulement la DERNIÈRE trame et on demande UNE mise à jour de l'écran :
    /// si Python envoie plus vite que l'écran ne dessine, les vieilles trames sont sautées (pas de retard).
    /// </summary>
    private void RecevoirTrame(Trame t)
    {
        var ancienne = Interlocked.Exchange(ref _enAttente, t);
        ancienne?.Json.Dispose();
        if (Interlocked.Exchange(ref _affichagePrevu, 1) == 0)
            Dispatcher.UIThread.Post(Afficher, DispatcherPriority.Background);
    }

    private void Afficher()
    {
        Interlocked.Exchange(ref _affichagePrevu, 0);
        var t = Interlocked.Exchange(ref _enAttente, null);
        if (t == null) return;
        try
        {
            var r = t.Json.RootElement;
            var m = new Mesures(r.TryGetProperty("mesures", out var me) ? me : default);
            _u = Texte(r, "unite") ?? "mm";

            // --- image caméra (JPEG → image Avalonia)
            if (t.Jpeg is { Length: > 0 })
            {
                using var ms = new MemoryStream(t.Jpeg);
                var nouvelle = new Bitmap(ms);
                ImageCamera.Source = nouvelle;
                _image?.Dispose();
                _image = nouvelle;
                TxtAttente.IsVisible = false;
            }
            bool ok = r.TryGetProperty("ok", out var okv) && okv.ValueKind == JsonValueKind.True;
            TxtMessage.Text = ok ? "" : (Texte(r, "message") ?? "");
            MajOperateur(r, m, ok);                                   // page OPÉRATEUR (Pages.cs)
            MajReglages(r);                                           // page MAINTENANCE : état des réglages vision
            MajMachine(r);                                         // barre machine (Machine.cs)

            // --- barre du haut
            TxtUnite.Text = m.Bool("calibre") == true ? $"mm · {m.Nombre("mm_par_px")?.ToString("0.00000", FR)} mm/px"
                                                      : "PIXELS (pas calibré : touche c dans Python)";
            PastilleUnite.Background = new SolidColorBrush(Avalonia.Media.Color.Parse(m.Bool("calibre") == true ? "#26313C" : "#5A3A16"));
            if (r.TryGetProperty("session", out var s))
            {
                int n = s.TryGetProperty("n", out var nn) && nn.ValueKind == JsonValueKind.Number ? nn.GetInt32() : 0;
                TxtSession.Text = $"Session {Texte(s, "nom")} · {n} mesure{(n > 1 ? "s" : "")} enregistrée{(n > 1 ? "s" : "")}";
            }

            // --- carte « face coupée »
            string u2 = _u == "mm" ? "mm²" : "px²";
            TxtTitreFace.Text = $"FACE PRÉDITE · COUPE {m.Nombre("angle_coupe_deg")?.ToString("0", FR) ?? "—"}°";
            TxtSurface.Text = Fmt(m.Nombre("face_surface"), 2);
            TxtSurfaceUnite.Text = u2;
            TxtGrandD.Text = AvecUnite(m.Nombre("face_grand_D"), 3);
            TxtPetitD.Text = AvecUnite(m.Nombre("face_petit_D"), 3);
            var ecart = m.Nombre("face_ecart_surface_vs_ellipse_pct");
            TxtEcart.Text = ecart == null ? "" :
                $"ellipse « cylindre » : {Fmt(m.Nombre("ellipse_surface"), 2)} {u2}   ·   écart {ecart.Value.ToString("+0.00;-0.00", FR)} %";

            // --- autres cartes
            foreach (var (_, lignes) in _cartes)
                foreach (var (_, valeur, txt) in lignes)
                    txt.Text = valeur(m);

            // --- graphiques
            MajProfil(r);
            MajFace(r);
            MajDetails(r, m);                                         // MAINTENANCE : détails de l'oblong (Details.cs)

            // --- images / seconde
            _nImages++;
            var dt = (DateTime.Now - _debutFps).TotalSeconds;
            if (dt >= 1)
            {
                TxtFps.Text = $"{_nImages / dt:0.0} im/s";
                _nImages = 0;
                _debutFps = DateTime.Now;
            }
        }
        catch (Exception ex)
        {
            TxtMessage.Text = "Erreur d'affichage : " + ex.Message;
        }
        finally
        {
            t.Json.Dispose();
        }
    }

    /// <summary>
    /// MAINTENANCE : sous chaque caméra, l'état de ses réglages (« reglage » du JSON : angle de coupe, sens, périgée,
    /// brut / lissé, expositions des 2 caméras).
    /// </summary>
    private void MajReglages(JsonElement r)
    {
        if (!r.TryGetProperty("reglage", out var g) || g.ValueKind != JsonValueKind.Object) return;
        string N(string nom, string format) => g.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.Number
            ? v.GetDouble().ToString(format, FR) : "—";
        bool B(string nom) => g.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.True;
        TxtReglage1.Text = $"coupe {N("coupe", "0")}° · sens {N("sens", "0")} · périgée {N("angle", "0")}° · "
                         + $"{(B("lisse") ? "LISSÉ" : "BRUT")} · expo {N("expo1_ms", "0.00")} ms";
        TxtReglage2.Text = $"bord {(B("lisse2") ? "LISSÉ" : "BRUT")} · expo {N("expo2_ms", "0.00")} ms";
    }

    private void AfficherConnexion(bool ok)
    {
        PointConnexion.Fill = (IBrush)this.FindResource(ok ? "Vigne" : "Alerte")!;
        PastilleConnexion.Background = new SolidColorBrush(Avalonia.Media.Color.Parse(ok ? "#1F3A24" : "#3A2222"));
        TxtConnexion.Text = ok ? "Python connecté" : "En attente de Python…";
        if (!ok) { TxtFps.Text = ""; TxtAttente.IsVisible = true; }
    }

    // =========================================================================================== CARTES
    /// <summary>
    /// Définition des cartes de droite : (titre, [(étiquette, comment calculer le texte de la valeur)]).
    /// Pour ajouter une ligne : copier une ligne et changer le nom de la mesure (mêmes noms que les colonnes Excel).
    /// </summary>
    private void CreerCartes()
    {
        var def = new List<(string, List<(string, Func<Mesures, string>)>)>
        {
            ("CAMÉRA 2 · FACE COUPÉE RÉELLE", new()
            {
                ("surface", m => AvecU(m.Nombre("cam2_surface"), 2, m.Texte("cam2_unite") == "px" ? "px²" : "mm²")),
                ("grand diamètre", m => AvecU(m.Nombre("cam2_grand_D"), 3, m.Texte("cam2_unite") ?? "mm")),
                ("petit diamètre", m => AvecU(m.Nombre("cam2_petit_D"), 3, m.Texte("cam2_unite") ?? "mm")),
                ("surface oblong", m => AvecU(m.Nombre("cam2_surface_oblong"), 2, m.Texte("cam2_unite") == "px" ? "px²" : "mm²")),
                ("catégorie caméra 2", m => m.Texte("cam2_categorie") ?? "—"),
                ("catégorie caméra 1 (prédite)", m => m.Texte("cam1_categorie") ?? "—"),
            }),
            ("COMPARAISON CAM 1 / CAM 2 (DERNIÈRE BRANCHE)", new()
            {
                ("branche", m => m.Nombre("cmp_branche") == null ? "—" : Fmt(m.Nombre("cmp_branche"), 0)),
                ("verdict", m => m.Texte("cmp_verdict") ?? "—"),
                ("écart de surface", m => SigneU(m.Nombre("cmp_ecart_surface_pct"), 2, "%")),
                ("écart grand diamètre", m => SigneU(m.Nombre("cmp_ecart_grand_D"), 3, "mm")),
                ("écart petit diamètre", m => SigneU(m.Nombre("cmp_ecart_petit_D"), 3, "mm")),
            }),
            ("ZONE DE COUPE · 0,01 MM", new()
            {
                ("points / longueur", m => $"{Fmt(m.Nombre("zone_nb_points"), 0)} pts · {AvecUnite(m.Nombre("zone_longueur"), 3)}"),
                ("diamètre minimum", m => AvecUnite(m.Nombre("zone_D_min"), 4)),
                ("diamètre moyen", m => AvecUnite(m.Nombre("zone_D_moyen"), 4)),
                ("diamètre maximum", m => AvecUnite(m.Nombre("zone_D_max"), 4)),
                ("variation (max − min)", m => AvecUnite(m.Nombre("zone_variation"), 4)),
                ("écart-type", m => AvecUnite(m.Nombre("zone_ecart_type"), 4)),
                ("pente du diamètre", m => Signe(m.Nombre("zone_pente"), 4) + $" {_u}/{_u}"),
                ("début / fin du rectangle", m => $"{Fmt(m.Nombre("zone_D_debut"), 3)} / {Fmt(m.Nombre("zone_D_fin"), 3)} {_u}"),
                ("points vraiment mesurés", m => $"{Fmt(m.Nombre("zone_pct_points_mesures"), 0)} %"),
            }),
            ("PÉRIGÉE & COUPE", new()
            {
                ("d5 (diamètre à la périgée)", m => AvecUnite(m.Nombre("d5_perigee"), 3)),
                ("angle périgée (j / k)", m => $"{Fmt(m.Nombre("angle_perigee_deg"), 0)}°"),
                ("angle de coupe (u / i)", m => $"{Fmt(m.Nombre("angle_coupe_deg"), 0)}° · sens {Fmt(m.Nombre("sens_coupe"), 0)}"),
                ("périgée → centre oblong", m => AvecUnite(m.Nombre("perigee_vers_centre_oblong"), 3)),
                ("périgée dans le nœud ?", m => OuiNon(m.Bool("perigee_dans_noeud"))),
                ("ellipse grand × petit D", m => $"{Fmt(m.Nombre("ellipse_grand_D"), 3)} × {Fmt(m.Nombre("ellipse_petit_D"), 3)}"),
            }),
            ("OBLONG", new()
            {
                ("d1 (grand diamètre)", m => AvecUnite(m.Nombre("d1_grand_diametre"), 3)),
                ("d2 (petit diamètre)", m => AvecUnite(m.Nombre("d2_petit_diametre"), 3)),
                ("surface", m => $"{Fmt(m.Nombre("oblong_surface"), 2)} {(_u == "mm" ? "mm²" : "px²")}"),
                ("d3 (bout d'entrée)", m => AvecUnite(m.Nombre("d3_exterieur_entree"), 3)),
                ("d4 (autre bout)", m => AvecUnite(m.Nombre("d4_exterieur_autre_bout"), 3)),
            }),
            ("NŒUD", new()
            {
                ("renflement", m => $"{Fmt(m.Nombre("renflement_pct"), 1)} %"),
                ("diamètre de la tige", m => AvecUnite(m.Nombre("diametre_tige"), 3)),
                ("diamètre au pic", m => AvecUnite(m.Nombre("diametre_pic_noeud"), 3)),
                ("longueur du nœud", m => AvecUnite(m.Nombre("longueur_noeud"), 3)),
                ("trouvé par", m => m.Texte("noeud_place_par") ?? "—"),
            }),
            ("QUALITÉ", new()
            {
                ("bords valides", m => $"{Fmt(m.Nombre("bords_valides_pct"), 0)} %"),
                ("bruit des bords", m => $"{Fmt(m.Nombre("bruit_bord_px"), 3)} px"),
                ("anti-vibration", m => m.Texte("anti_vibration") ?? "—"),
                ("appendices ignorés", m => Fmt(m.Nombre("appendices_ignores"), 0)),
                ("temps de calcul", m => $"{Fmt(m.Nombre("temps_calcul_ms"), 0)} ms"),
                ("segmentation", m => m.Texte("methode") ?? "—"),
            }),
        };

        foreach (var (titre, lignes) in def)
        {
            var pile = new StackPanel { Spacing = 5 };
            pile.Children.Add(new TextBlock { Text = titre, Classes = { "titreCarte" } });
            var liste = new List<(string, Func<Mesures, string>, TextBlock)>();
            foreach (var (etiquette, valeur) in lignes)
            {
                var g = new Grid { ColumnDefinitions = new ColumnDefinitions("*,Auto") };
                g.Children.Add(new TextBlock { Text = etiquette, Classes = { "etiquette" } });
                var v = new TextBlock { Text = "—", Classes = { "valeur" } };
                Grid.SetColumn(v, 1);
                g.Children.Add(v);
                pile.Children.Add(g);
                liste.Add((etiquette, valeur, v));
            }
            Cartes.Children.Add(new Border { Classes = { "carte" }, Child = pile });
            _cartes.Add((titre, liste));
        }
    }

    // =========================================================================================== GRAPHIQUES
    private static readonly ScottPlot.Color CVigne = ScottPlot.Color.FromHex("#7CC36E");
    private static readonly ScottPlot.Color CCyan = ScottPlot.Color.FromHex("#38D1E0");
    private static readonly ScottPlot.Color COrange = ScottPlot.Color.FromHex("#FFA94D");
    private static readonly ScottPlot.Color CJaune = ScottPlot.Color.FromHex("#F2C94C");
    private static readonly ScottPlot.Color CGris = ScottPlot.Color.FromHex("#8C98A6");
    private static readonly ScottPlot.Color CBois = ScottPlot.Color.FromHex("#C8A27A");

    /// <summary>Thème sombre des graphiques (mêmes couleurs que les cartes).</summary>
    private static void StyleGraphe(Plot p, string x, string y)
    {
        p.FigureBackground.Color = ScottPlot.Color.FromHex("#1B2128");
        p.DataBackground.Color = ScottPlot.Color.FromHex("#151A20");
        p.Axes.Color(ScottPlot.Color.FromHex("#8C98A6"));
        p.Grid.MajorLineColor = ScottPlot.Color.FromHex("#2A323C");
        p.Legend.BackgroundColor = ScottPlot.Color.FromHex("#1B2128");
        p.Legend.FontColor = ScottPlot.Color.FromHex("#E6EBF0");
        p.Legend.OutlineColor = ScottPlot.Color.FromHex("#2A323C");
        p.XLabel(x);
        p.YLabel(y);
    }

    private void MajProfil(JsonElement r)
    {
        var p = GrapheProfil.Plot;
        p.Clear();
        StyleGraphe(p, $"position dans le rectangle ({_u})", $"diamètre ({_u})");
        if (!r.TryGetProperty("profil", out var pr)) { _pos = _dia = Array.Empty<double>(); GrapheProfil.Refresh(); return; }
        _pos = Tableau(pr, "pos");
        _dia = Tableau(pr, "D");
        var etat = Tableau(pr, "etat");
        if (_pos.Length == 0) { GrapheProfil.Refresh(); return; }

        // tendance (droite des moindres carrés) en pointillés
        var (a, b) = Droite(_pos, _dia);
        if (!double.IsNaN(a))
        {
            var td = p.Add.Line(_pos[0], a + b * _pos[0], _pos[^1], a + b * _pos[^1]);
            td.Color = CGris;
            td.LinePattern = LinePattern.Dashed;
            td.LegendText = "tendance";
        }
        // profil (vert) : un point tous les 0,01 mm
        var sc = p.Add.Scatter(_pos, _dia);
        sc.Color = CVigne;
        sc.LineWidth = 2;
        sc.MarkerSize = 0;
        sc.LegendText = "diamètre (0,01 mm)";
        // points non mesurés (pont / interpolés) en orange
        var xi = new List<double>(); var yi = new List<double>();
        for (int i = 0; i < _pos.Length; i++)
            if (i < etat.Length && etat[i] != 0) { xi.Add(_pos[i]); yi.Add(_dia[i]); }
        if (xi.Count > 0)
        {
            var mk = p.Add.ScatterPoints(xi.ToArray(), yi.ToArray());
            mk.Color = COrange;
            mk.MarkerSize = 4;
            mk.LegendText = "pont / interpolé";
        }
        // périgée (ligne verticale jaune)
        if (pr.TryGetProperty("pos_perigee", out var pg) && pg.ValueKind == JsonValueKind.Number)
        {
            var vl = p.Add.VerticalLine(pg.GetDouble());
            vl.Color = CJaune;
            vl.LineWidth = 2;
            vl.LegendText = "périgée";
        }
        p.ShowLegend(Alignment.UpperRight);
        if (_autoProfil) p.Axes.AutoScale();
        GrapheProfil.Refresh();
    }

    private void MajFace(JsonElement r)
    {
        var p = GrapheFace.Plot;
        p.Clear();
        StyleGraphe(p, $"position le long de la ligne de coupe ({_u}, 0 = milieu)", $"profondeur ({_u})");
        if (!r.TryGetProperty("face", out var fa)) { _lam = _larg = Array.Empty<double>(); GrapheFace.Refresh(); return; }
        _lam = Tableau(fa, "lam");
        _larg = Tableau(fa, "larg");
        var ell = Tableau(fa, "ellipse");
        if (_lam.Length == 0) { GrapheFace.Refresh(); return; }

        // face réelle : surface remplie entre −largeur/2 et +largeur/2 (vue de face de la coupe)
        var haut = _larg.Select(v => 0.5 * v).ToArray();
        var bas = _larg.Select(v => -0.5 * v).ToArray();
        // contour fermé : bord du haut de gauche à droite, puis bord du bas de droite à gauche
        var px = _lam.Concat(_lam.Reverse()).ToArray();
        var py = haut.Concat(bas.Reverse()).ToArray();
        var face = p.Add.Polygon(px, py);
        face.FillColor = CBois.WithAlpha(0.75);
        face.LineColor = ScottPlot.Color.FromHex("#8D5B3A");
        face.LegendText = "face réelle";
        // ellipse (modèle « cylindre ») en pointillés, seulement là où elle existe
        var xe = new List<double>(); var ye = new List<double>();
        for (int i = 0; i < _lam.Length && i < ell.Length; i++)
            if (ell[i] > 0) { xe.Add(_lam[i]); ye.Add(0.5 * ell[i]); }
        if (xe.Count > 1)
        {
            foreach (var signe in new[] { 1.0, -1.0 })
            {
                var e = p.Add.Scatter(xe.ToArray(), ye.Select(v => signe * v).ToArray());
                e.Color = CCyan;
                e.LineWidth = 1.5f;
                e.MarkerSize = 0;
                e.LinePattern = LinePattern.Dashed;
                if (signe > 0) e.LegendText = "ellipse « cylindre »";
            }
        }
        p.ShowLegend(Alignment.UpperRight);
        if (_autoFace) MemeEchelle(p, _lam, _larg);   // mêmes unités en x et y : la VRAIE forme de la face
        GrapheFace.Refresh();
    }

    /// <summary>
    /// Cadre le graphique de la face avec la MÊME échelle en x et en y (1 mm horizontal = 1 mm vertical à l'écran),
    /// sinon une face presque ronde paraîtrait écrasée. On prend la taille du graphique à l'écran
    /// (moins ≈ 60 px pour les graduations) et on agrandit le côté qui en a besoin.
    /// </summary>
    private void MemeEchelle(Plot p, double[] xs, double[] larg)
    {
        var vx = xs.Where(v => !double.IsNaN(v)).ToArray();
        var vy = larg.Where(v => !double.IsNaN(v)).ToArray();
        if (vx.Length == 0 || vy.Length == 0) { p.Axes.AutoScale(); return; }
        double x0 = vx.Min(), x1 = vx.Max(), demiH = 0.5 * vy.Max() * 1.15;
        double cx = 0.5 * (x0 + x1), demiL = 0.5 * (x1 - x0) * 1.05;
        double wPx = Math.Max(50, GrapheFace.Bounds.Width - 70), hPx = Math.Max(50, GrapheFace.Bounds.Height - 60);
        double parPx = Math.Max(2 * demiL / wPx, 2 * demiH / hPx);    // unités par pixel (la plus grande des deux)
        demiL = 0.5 * parPx * wPx;
        demiH = 0.5 * parPx * hPx;
        p.Axes.SetLimits(cx - demiL, cx + demiL, -demiH, demiH);
    }

    /// <summary>Valeur sous la souris (point le plus proche de la courbe), écrite au-dessus du graphique.</summary>
    private void Survol(AvaPlot graphe, PointerEventArgs e, bool profil)
    {
        var pt = e.GetPosition(graphe);
        float echelle = (float)(VisualRoot?.RenderScaling ?? 1.0);
        var c = graphe.Plot.GetCoordinates(new Pixel((float)pt.X * echelle, (float)pt.Y * echelle));
        var xs = profil ? _pos : _lam;
        var ys = profil ? _dia : _larg;
        if (xs.Length == 0) return;
        int k = 0;
        double best = double.MaxValue;
        for (int i = 0; i < xs.Length; i++)
        {
            double d = Math.Abs(xs[i] - c.X);
            if (d < best) { best = d; k = i; }
        }
        if (profil)
            TxtSurvolProfil.Text = $"x = {xs[k].ToString("0.00", FR)} {_u} → D = {ys[k].ToString("0.0000", FR)} {_u}";
        else
            TxtSurvolFace.Text = $"x = {xs[k].ToString("0.00", FR)} {_u} → largeur = {ys[k].ToString("0.000", FR)} {_u}";
    }

    // =========================================================================================== CLAVIER
    /// <summary>Les touches appuyées dans la fenêtre C# sont envoyées à Python (comme dans la fenêtre OpenCV).</summary>
    private void ToucheAppuyee(object? sender, KeyEventArgs e)
    {
        if (ToucheConnexion(e)) return;                               // fenêtre de connexion ouverte : on tape dedans
        if (!Admin) return;                                           // hors ADMIN : aucune touche envoyée à Python
        int code = e.Key switch
        {
            >= Key.A and <= Key.Z => 'a' + (e.Key - Key.A),            // lettres → minuscules
            Key.Add or Key.OemPlus => '+',
            Key.Subtract or Key.OemMinus => '-',
            _ => -1,
        };
        if (code < 0) return;
        EnvoyerCode(code);
        e.Handled = true;
    }

    /// <summary>Envoie une touche à Python (clavier OU bouton tactile).</summary>
    private void EnvoyerCode(int code)
    {
        if (!Admin) return;                                           // sécurité : modifications réservées à l'ADMIN
        if (code == 'q')
            TxtMessage.Text = "q envoyé : Python va s'arrêter (la session est fermée)";
        _client.EnvoyerTouche(code);
    }

    // =========================================================================================== OUTILS
    private string Fmt(double? v, int dec) =>
        v == null || double.IsNaN(v.Value) ? "—" : v.Value.ToString("N" + dec, FR);
    private string AvecUnite(double? v, int dec) => v == null ? "—" : $"{Fmt(v, dec)} {_u}";
    private string Signe(double? v, int dec) =>
        v == null ? "—" : v.Value.ToString("+0." + new string('0', dec) + ";-0." + new string('0', dec), FR);
    private static string OuiNon(bool? b) => b == null ? "—" : (b.Value ? "OUI (augmenter l'angle, k)" : "non");

    private static string? Texte(JsonElement e, string nom) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.String
            ? v.GetString() : null;

    /// <summary>Tableau JSON → double[] (les « null » deviennent NaN).</summary>
    private static double[] Tableau(JsonElement parent, string nom)
    {
        if (!parent.TryGetProperty(nom, out var a) || a.ValueKind != JsonValueKind.Array) return Array.Empty<double>();
        var r = new double[a.GetArrayLength()];
        int i = 0;
        foreach (var v in a.EnumerateArray())
            r[i++] = v.ValueKind == JsonValueKind.Number ? v.GetDouble() : double.NaN;
        return r;
    }

    /// <summary>Droite des moindres carrés y = a + b·x (en ignorant les NaN).</summary>
    private static (double a, double b) Droite(double[] x, double[] y)
    {
        double n = 0, sx = 0, sy = 0, sxx = 0, sxy = 0;
        for (int i = 0; i < x.Length; i++)
        {
            if (double.IsNaN(x[i]) || double.IsNaN(y[i])) continue;
            n++; sx += x[i]; sy += y[i]; sxx += x[i] * x[i]; sxy += x[i] * y[i];
        }
        double det = n * sxx - sx * sx;
        if (n < 3 || Math.Abs(det) < 1e-12) return (double.NaN, double.NaN);
        double b = (n * sxy - sx * sy) / det;
        return ((sy - b * sx) / n, b);
    }
}

/// <summary>Accès simple aux mesures envoyées par Python (mêmes noms que les colonnes du fichier Excel).</summary>
public readonly struct Mesures
{
    private readonly JsonElement _e;
    public Mesures(JsonElement e) => _e = e;

    private bool Lire(string nom, out JsonElement v)
    {
        v = default;
        return _e.ValueKind == JsonValueKind.Object && _e.TryGetProperty(nom, out v);
    }

    public double? Nombre(string nom) =>
        Lire(nom, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    public bool? Bool(string nom) =>
        Lire(nom, out var v) ? v.ValueKind switch { JsonValueKind.True => true, JsonValueKind.False => false, _ => null } : null;

    public string? Texte(string nom) =>
        Lire(nom, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
}
