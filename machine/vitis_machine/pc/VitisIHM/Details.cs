// Details.cs — page MAINTENANCE : DÉTAILS DE L'OBLONG dans les zones CAMÉRA 1 et CAMÉRA 2 (Tesnim 22/12/2026)
// (suite de MainWindow, même classe « partial »).
//
//   zone CAMÉRA 1 : OBLONG · CAMÉRA 1 = d1 / d2, longueur × hauteur, arrondis, surface, CENTRE de l'oblong, rapport,
//                   bouts d3 / d4, ANGLE de coupe + sens, ANGLE de périgée, d5, périgée → centre, nœud…
//                   + graphique DIAMÈTRE LE LONG DE LA BRANCHE : diamètre (vert), diamètre de la tige (gris),
//                     limites du nœud = de l'oblong (orange), CENTRE de l'oblong (rouge), périgée (jaune), coupe (cyan).
//   zone CAMÉRA 2 : OBLONG · CAMÉRA 2 = grand D / petit D, rapport, surface réelle / oblong, D équivalent,
//                   ANGLE du grand axe et du petit axe, CENTRE de l'oblong (pixels) et son décalage / centre image
//                   + graphique DIAMÈTRE SELON L'ANGLE : largeur de la face dans chaque direction (pied à coulisse),
//                     avec le petit D (minimum, bleu) et le grand D (violet).
// Les données viennent de Python : clés « mesures », « branche » (serveur_ihm.trame_vision) et « cam2_direct »
// (profil_coupe_0p01mm.py). Ici on AFFICHE seulement.
using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Media;
using ScottPlot;
using ScottPlot.Avalonia;

namespace VitisIHM;

public partial class MainWindow
{
    private static readonly ScottPlot.Color CRouge = ScottPlot.Color.FromHex("#FF5252");
    private static readonly ScottPlot.Color CViolet = ScottPlot.Color.FromHex("#E040FB");
    private static readonly ScottPlot.Color CBleu = ScottPlot.Color.FromHex("#4FA3FF");

    private readonly List<(Func<Mesures, string> valeur, TextBlock txt)> _details1 = new();      // lignes caméra 1
    private readonly List<(Func<JsonElement, string> valeur, TextBlock txt)> _details2 = new();  // lignes caméra 2
    private double[] _brS = Array.Empty<double>(), _brD = Array.Empty<double>();                // graphique branche
    private double[] _c2A = Array.Empty<double>(), _c2L = Array.Empty<double>();                // graphique cam 2
    private DateTime _dernierDetails = DateTime.MinValue;                                         // 3 dessins / s au plus

    /// <summary>Lignes « étiquette → valeur » de la zone CAMÉRA 1 (mesures envoyées par Python).</summary>
    private IEnumerable<(string, Func<Mesures, string>)> LignesCam1() => new (string, Func<Mesures, string>)[]
    {
        ("d1 grand diamètre", m => $"{AvecUnite(m.Nombre("d1_grand_diametre"), 3)} {m.Texte("d1_direction") ?? ""}"),
        ("d2 petit diamètre", m => $"{AvecUnite(m.Nombre("d2_petit_diametre"), 3)} {m.Texte("d2_direction") ?? ""}"),
        ("rapport d1 / d2", m => Rapport(m.Nombre("d1_grand_diametre"), m.Nombre("d2_petit_diametre"))),
        ("longueur × hauteur", m => $"{Fmt(m.Nombre("oblong_longueur"), 3)} × {Fmt(m.Nombre("oblong_hauteur"), 3)} {_u}"),
        ("rayon des arrondis", m => AvecUnite(m.Nombre("oblong_rayon_arrondis"), 3)),
        ("surface de l'oblong", m => $"{Fmt(m.Nombre("oblong_surface"), 2)} {(_u == "mm" ? "mm²" : "px²")}"),
        ("centre de l'oblong", m => $"x {Fmt(m.Nombre("centre_oblong_x_px"), 1)} · y {Fmt(m.Nombre("centre_oblong_y_px"), 1)} px"),
        ("d3 · d4 (bouts)", m => $"{Fmt(m.Nombre("d3_exterieur_entree"), 3)} · {Fmt(m.Nombre("d4_exterieur_autre_bout"), 3)} {_u}"),
        ("angle de coupe (u / i)", m => $"{Fmt(m.Nombre("angle_coupe_deg"), 0)}° · sens {Fmt(m.Nombre("sens_coupe"), 0)}"),
        ("angle de périgée (j / k)", m => $"{Fmt(m.Nombre("angle_perigee_deg"), 0)}°"),
        ("d5 (à la périgée)", m => AvecUnite(m.Nombre("d5_perigee"), 3)),
        ("périgée → centre oblong", m => AvecUnite(m.Nombre("perigee_vers_centre_oblong"), 3)),
        ("périgée dans le nœud", m => OuiNon(m.Bool("perigee_dans_noeud"))),
        ("renflement · longueur nœud", m => $"{Fmt(m.Nombre("renflement_pct"), 1)} % · {AvecUnite(m.Nombre("longueur_noeud"), 2)}"),
        ("tige · pic du nœud", m => $"{Fmt(m.Nombre("diametre_tige"), 3)} · {Fmt(m.Nombre("diametre_pic_noeud"), 3)} {_u}"),
    };

    /// <summary>Lignes « étiquette → valeur » de la zone CAMÉRA 2 (« cam2_direct »).</summary>
    private IEnumerable<(string, Func<JsonElement, string>)> LignesCam2() => new (string, Func<JsonElement, string>)[]
    {
        ("grand D", d => AvecU(Nombre(d, "G"), 3, U2(d))),
        ("petit D", d => AvecU(Nombre(d, "P"), 3, U2(d))),
        ("rapport grand / petit", d => Fmt(Nombre(d, "rapport"), 3)),
        ("grand · petit D (pixels)", d => $"{Fmt(Nombre(d, "G_px"), 1)} · {Fmt(Nombre(d, "P_px"), 1)} px"),
        ("surface réelle", d => AvecU(Nombre(d, "S"), 2, U2(d) == "px" ? "px²" : "mm²")),
        ("surface de l'oblong", d => AvecU(Nombre(d, "S_oblong"), 2, U2(d) == "px" ? "px²" : "mm²")),
        ("réelle / oblong", d => Nombre(d, "S") is double s && Nombre(d, "S_oblong") is double so && so > 0
                                   ? $"{(100.0 * s / so).ToString("0.0", FR)} %" : "—"),
        ("D équivalent (disque)", d => AvecU(Nombre(d, "D_eq"), 3, U2(d))),
        ("angle du grand axe", d => Nombre(d, "angle_G") is double a ? $"{a.ToString("0.0", FR)}°" : "—"),
        ("angle du petit axe", d => Nombre(d, "angle_P") is double a ? $"{a.ToString("0.0", FR)}°" : "—"),
        ("centre de l'oblong", d => Paire(d, "centre_px", 1, "px")),
        ("décalage / centre image", d => Paire(d, "decalage", 3, U2(d))),
    };

    /// <summary>Crée les lignes de détails et prépare les 2 graphiques (appelé une fois, dans le constructeur).</summary>
    private void InitDetails()
    {
        foreach (var (etiq, f) in LignesCam1()) _details1.Add((f, AjouterLigne(DetailsCam1, etiq)));
        foreach (var (etiq, f) in LignesCam2()) _details2.Add((f, AjouterLigne(DetailsCam2, etiq)));
        StyleGraphe(GrapheBranche.Plot, "position le long de la branche", "diamètre");
        StyleGraphe(GrapheCam2.Plot, "direction (°)", "diamètre");
        GrapheBranche.Refresh();
        GrapheCam2.Refresh();
        GrapheBranche.PointerMoved += (_, e) => SurvolDetails(GrapheBranche, e, _brS, _brD, TxtSurvolBranche, "x", "D");
        GrapheCam2.PointerMoved += (_, e) => SurvolDetails(GrapheCam2, e, _c2A, _c2L, TxtSurvolCam2, "angle", "D");
    }

    /// <summary>Ajoute une ligne « étiquette (gris) … valeur (blanc) » à une grille de 2 colonnes ; renvoie la valeur.</summary>
    private static TextBlock AjouterLigne(Grid g, string etiquette)
    {
        int i = g.RowDefinitions.Count;
        g.RowDefinitions.Add(new RowDefinition(GridLength.Auto));
        var e = new TextBlock { Text = etiquette, FontSize = 12, Foreground = new SolidColorBrush(Avalonia.Media.Color.Parse("#8C98A6")),
                                Margin = new Avalonia.Thickness(0, 1, 8, 1) };
        var v = new TextBlock { Text = "—", FontSize = 12, FontWeight = Avalonia.Media.FontWeight.SemiBold,
                                Foreground = new SolidColorBrush(Avalonia.Media.Color.Parse("#E6EBF0")),
                                HorizontalAlignment = Avalonia.Layout.HorizontalAlignment.Right, Margin = new Avalonia.Thickness(0, 1) };
        Grid.SetRow(e, i); Grid.SetRow(v, i); Grid.SetColumn(v, 1);
        g.Children.Add(e); g.Children.Add(v);
        return v;
    }

    /// <summary>Met à jour les détails et les 2 graphiques (appelé à chaque trame ; graphiques 3 fois / s au plus).</summary>
    private void MajDetails(JsonElement r, Mesures m)
    {
        if (_mode != ModeIhm.Admin) return;                            // seulement si la page MAINTENANCE est affichée
        foreach (var (f, txt) in _details1) txt.Text = f(m);
        bool d2ok = r.TryGetProperty("cam2_direct", out var d2) && d2.ValueKind == JsonValueKind.Object && Vrai(d2, "ok");
        foreach (var (f, txt) in _details2) txt.Text = d2ok ? f(d2) : "—";
        if ((DateTime.Now - _dernierDetails).TotalSeconds < 0.33) return;
        _dernierDetails = DateTime.Now;
        MajGrapheBranche(r);
        MajGrapheCam2(d2ok ? d2 : default);
    }

    /// <summary>Diamètre le long de TOUTE la branche + nœud, centre de l'oblong, périgée, coupe.</summary>
    private void MajGrapheBranche(JsonElement r)
    {
        var p = GrapheBranche.Plot;
        p.Clear();
        StyleGraphe(p, $"position depuis le bout gauche ({_u})", $"diamètre ({_u})");
        if (!r.TryGetProperty("branche", out var b) || b.ValueKind != JsonValueKind.Object)
        {
            _brS = _brD = Array.Empty<double>();
            GrapheBranche.Refresh();
            return;
        }
        _brS = Tableau(b, "s");
        _brD = Tableau(b, "D");
        if (_brS.Length == 0) { GrapheBranche.Refresh(); return; }
        Verticale(p, Nombre(b, "noeud_g"), COrange, "limites nœud / oblong");   // nœud = oblong : 2 lignes orange
        Verticale(p, Nombre(b, "noeud_d"), COrange, "");
        if (Nombre(b, "D_tige") is double dt)                          // diamètre de la tige (hors nœud), pointillés
            Horizontale(p, _brS, dt, CGris, "tige");
        var sc = p.Add.Scatter(_brS, _brD);                            // diamètre le long de la branche
        sc.Color = CVigne; sc.LineWidth = 2; sc.MarkerSize = 0; sc.LegendText = "diamètre";
        Verticale(p, Nombre(b, "centre"), CRouge, "centre oblong");
        Verticale(p, Nombre(b, "perigee"), CJaune, "périgée");
        Verticale(p, Nombre(b, "coupe"), CCyan, "coupe");
        p.ShowLegend(Alignment.UpperLeft);
        p.Axes.AutoScale();
        GrapheBranche.Refresh();
    }

    /// <summary>Caméra 2 : diamètre de la face dans chaque direction (0–180°), petit D (bleu), grand D (violet).</summary>
    private void MajGrapheCam2(JsonElement d)
    {
        var p = GrapheCam2.Plot;
        p.Clear();
        string u = d.ValueKind == JsonValueKind.Object ? U2(d) : _u;
        StyleGraphe(p, "direction dans l'image (°, 0 = horizontale)", $"diamètre ({u})");
        if (d.ValueKind != JsonValueKind.Object) { _c2A = _c2L = Array.Empty<double>(); GrapheCam2.Refresh(); return; }
        _c2A = Tableau(d, "larg_angle");
        _c2L = Tableau(d, "larg");
        if (_c2A.Length == 0) { GrapheCam2.Refresh(); return; }
        var sc = p.Add.Scatter(_c2A, _c2L);
        sc.Color = CVigne; sc.LineWidth = 2; sc.MarkerSize = 0; sc.LegendText = "diamètre (pied à coulisse)";
        if (Nombre(d, "angle_P") is double ap && Nombre(d, "P") is double pp)   // petit D = minimum
        {
            Verticale(p, ap, CBleu, $"petit D {pp.ToString("0.000", FR)}");
            Horizontale(p, new[] { 0.0, 180.0 }, pp, CBleu, "");
        }
        if (Nombre(d, "angle_G") is double ag && Nombre(d, "G") is double gg)   // grand D (axe perpendiculaire)
            Verticale(p, ag, CViolet, $"grand D {gg.ToString("0.000", FR)}");
        p.ShowLegend(Alignment.UpperRight);
        var yv = _c2L.Where(v => !double.IsNaN(v)).ToArray();          // x : 0 → 180° ; y : données + 8 %
        if (yv.Length > 0)
        {
            double y0 = yv.Min(), y1 = yv.Max(), m = Math.Max(0.08 * (y1 - y0), 1e-3);
            p.Axes.SetLimits(0, 180, y0 - m, y1 + m);
        }
        GrapheCam2.Refresh();
    }

    /// <summary>Ligne verticale de couleur (position x), avec sa légende (rien si x absent).</summary>
    private static void Verticale(Plot p, double? x, ScottPlot.Color c, string texte)
    {
        if (x == null || double.IsNaN(x.Value)) return;
        var v = p.Add.VerticalLine(x.Value);
        v.Color = c; v.LineWidth = 2;
        if (texte != "") v.LegendText = texte;
    }

    /// <summary>Ligne horizontale en pointillés à la hauteur y, sur toute la largeur des x donnés.</summary>
    private static void Horizontale(Plot p, double[] xs, double y, ScottPlot.Color c, string texte)
    {
        var xv = xs.Where(v => !double.IsNaN(v)).ToArray();
        if (xv.Length == 0) return;
        var h = p.Add.Scatter(new[] { xv.Min(), xv.Max() }, new[] { y, y });
        h.Color = c; h.LineWidth = 1; h.MarkerSize = 0; h.LinePattern = LinePattern.Dashed;
        if (texte != "") h.LegendText = texte;
    }

    /// <summary>Valeur sous la souris (point le plus proche en x), écrite au-dessus du graphique.</summary>
    private void SurvolDetails(AvaPlot graphe, PointerEventArgs e, double[] xs, double[] ys, TextBlock txt, string nx, string ny)
    {
        if (xs.Length == 0) return;
        var pt = e.GetPosition(graphe);
        float echelle = (float)(VisualRoot?.RenderScaling ?? 1.0);
        var c = graphe.Plot.GetCoordinates(new Pixel((float)pt.X * echelle, (float)pt.Y * echelle));
        int k = 0; double best = double.MaxValue;
        for (int i = 0; i < xs.Length; i++)
        {
            double dd = Math.Abs(xs[i] - c.X);
            if (dd < best) { best = dd; k = i; }
        }
        txt.Text = $"{nx} = {xs[k].ToString("0.0", FR)} → {ny} = {ys[k].ToString("0.000", FR)}";
    }

    // ------------------------------------------------------------------ petites aides
    private string Rapport(double? a, double? b) => a is double x && b is double y && y > 0 ? (x / y).ToString("0.000", FR) : "—";
    private static string U2(JsonElement d) => Texte(d, "unite") ?? "mm";

    /// <summary>Paire [x, y] du JSON → « x 12,3 · y 45,6 unité ».</summary>
    private string Paire(JsonElement d, string nom, int dec, string u)
    {
        var t = Tableau(d, nom);
        return t.Length == 2 ? $"x {Fmt(t[0], dec)} · y {Fmt(t[1], dec)} {u}" : "—";
    }
}
