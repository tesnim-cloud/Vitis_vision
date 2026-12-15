// Parametres.cs — panneau PARAMÈTRES de la page MAINTENANCE (suite de MainWindow, même classe « partial »).
//   • Python envoie la liste des réglages dans chaque trame (« parametres » : cle, groupe, nom, unite, aide, valeur,
//     mini, maxi, pas, dec, choix, modifie) ; ici on crée UNE ligne par réglage (la 1re fois), puis on met à jour
//     les valeurs à chaque trame ;
//   • boutons d'une ligne :  « −− » (10 pas)  « − »  [valeur]  « + »  « ++ » (10 pas)  — ou un seul bouton qui passe
//     au CHOIX suivant (gauche / droite, oblong / face…) ;
//   • chaque appui envoie « P cle valeur » à Python : appliqué TOUT DE SUITE (l'opérateur le voit) ;
//   • ENREGISTRER envoie « S » : Python écrit parametres.json, relu à CHAQUE lancement (les valeurs restent) ;
//   • VALEURS D'ORIGINE envoie « D » : les valeurs du code (à ENREGISTRER ensuite pour les garder).
// Une valeur changée mais PAS encore enregistrée est écrite en ORANGE.
using System.Globalization;
using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;

namespace VitisIHM;

public partial class MainWindow
{
    private static readonly CultureInfo INV = CultureInfo.InvariantCulture;   // valeurs envoyées à Python : 12.5

    /// <summary>Une ligne du panneau : le réglage tel que Python l'a décrit + ses contrôles.</summary>
    private sealed class LigneParam
    {
        public string Cle = "";
        public double? Mini, Maxi, Pas;
        public int Dec;
        public List<string>? Choix;          // null = réglage numérique
        public string Valeur = "";           // valeur actuelle (texte, telle que reçue)
        public TextBlock TxtValeur = null!;
        public Button? BtnChoix;
        public TextBlock TxtNom = null!;
    }

    private readonly Dictionary<string, LigneParam> _lignesParam = new();

    /// <summary>Appelé par InitPages : boutons du panneau.</summary>
    private void InitParametres()
    {
        BtnParametres.Click += (_, _) => PanneauParametres.IsVisible = !PanneauParametres.IsVisible;
        BtnFermerParam.Click += (_, _) => PanneauParametres.IsVisible = false;
        BtnEnregistrerParam.Click += (_, _) => { if (Admin) _client.EnvoyerLigne("S"); };
        BtnOrigineParam.Click += (_, _) => { if (Admin) _client.EnvoyerLigne("D"); };
    }

    /// <summary>Met à jour le panneau avec « parametres » de la trame (crée les lignes la 1re fois).</summary>
    private void MajParametres(JsonElement r)
    {
        if (!r.TryGetProperty("parametres", out var p) || p.ValueKind != JsonValueKind.Object) return;
        bool modifie = p.TryGetProperty("modifie", out var mo) && mo.ValueKind == JsonValueKind.True;
        string msg = Texte(p, "message") ?? "";
        TxtEtatParametres.Text = (modifie ? "● changements PAS ENCORE ENREGISTRÉS (orange) — appuyer sur ENREGISTRER"
                                          : $"✔ tout est enregistré ({Texte(p, "fichier")}, relu à chaque lancement)")
                                 + (msg != "" ? "   ·   " + msg : "");
        TxtEtatParametres.Foreground = new SolidColorBrush(Color.Parse(modifie ? "#E07B24" : "#8C98A6"));
        BtnEnregistrerParam.Content = modifie ? "ENREGISTRER ●" : "ENREGISTRER";
        if (!p.TryGetProperty("liste", out var liste) || liste.ValueKind != JsonValueKind.Array) return;

        foreach (var e in liste.EnumerateArray())
        {
            string cle = Texte(e, "cle") ?? "";
            if (cle == "") continue;
            if (!_lignesParam.TryGetValue(cle, out var l))            // 1re fois : on crée la ligne
            {
                l = CreerLigne(e);
                _lignesParam[cle] = l;
            }
            l.Valeur = ValeurTexte(e);
            string aff = l.Choix != null ? l.Valeur : FormatNombre(Nombre(e, "valeur"), l.Dec);
            string unite = Texte(e, "unite") ?? "";
            bool pasEnr = e.TryGetProperty("modifie", out var m) && m.ValueKind == JsonValueKind.True;
            var couleur = new SolidColorBrush(Color.Parse(pasEnr ? "#E07B24" : "#E6EBF0"));
            if (l.BtnChoix != null) { l.BtnChoix.Content = aff; l.BtnChoix.Foreground = couleur; }
            else { l.TxtValeur.Text = unite == "" ? aff : $"{aff} {unite}"; l.TxtValeur.Foreground = couleur; }
            l.TxtNom.Foreground = couleur;
        }
    }

    /// <summary>Crée la ligne d'un réglage dans la bonne colonne (caméra 1, caméra 2, catégories).</summary>
    private LigneParam CreerLigne(JsonElement e)
    {
        var l = new LigneParam
        {
            Cle = Texte(e, "cle") ?? "",
            Mini = Nombre(e, "mini"), Maxi = Nombre(e, "maxi"), Pas = Nombre(e, "pas"),
            Dec = Entier(e, "dec"),
        };
        if (e.TryGetProperty("choix", out var ch) && ch.ValueKind == JsonValueKind.Array)
            l.Choix = ch.EnumerateArray().Select(x => x.ValueKind == JsonValueKind.String ? x.GetString()! : x.GetRawText()).ToList();

        // gauche : nom + aide ; droite : boutons et valeur
        var grille = new Grid { ColumnDefinitions = new ColumnDefinitions("*,Auto") };
        l.TxtNom = new TextBlock { Text = Texte(e, "nom") ?? l.Cle, FontSize = 16, FontWeight = FontWeight.SemiBold, TextWrapping = TextWrapping.Wrap };
        var aide = new TextBlock { Text = Texte(e, "aide") ?? "", FontSize = 12, TextWrapping = TextWrapping.Wrap,
                                   Foreground = new SolidColorBrush(Color.Parse("#8C98A6")) };
        var gauche = new StackPanel { VerticalAlignment = VerticalAlignment.Center, Margin = new Avalonia.Thickness(0, 0, 8, 0) };
        gauche.Children.Add(l.TxtNom);
        gauche.Children.Add(aide);
        grille.Children.Add(gauche);

        var droite = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 4, VerticalAlignment = VerticalAlignment.Center };
        Grid.SetColumn(droite, 1);
        if (l.Choix != null)                                         // réglage à CHOIX : 1 bouton = choix suivant
        {
            l.BtnChoix = BoutonParam("", 150, () => ChoixSuivant(l));
            droite.Children.Add(l.BtnChoix);
        }
        else                                                         // réglage NUMÉRIQUE : −− − valeur + ++
        {
            l.TxtValeur = new TextBlock { FontSize = 18, FontWeight = FontWeight.Bold, MinWidth = 120,
                                          TextAlignment = TextAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
            droite.Children.Add(BoutonParam("−−", 52, () => Pas(l, -10)));
            droite.Children.Add(BoutonParam("−", 52, () => Pas(l, -1)));
            droite.Children.Add(l.TxtValeur);
            droite.Children.Add(BoutonParam("+", 52, () => Pas(l, +1)));
            droite.Children.Add(BoutonParam("++", 52, () => Pas(l, +10)));
        }
        grille.Children.Add(droite);
        var cadre = new Border { Child = grille, Padding = new Avalonia.Thickness(8, 6), CornerRadius = new Avalonia.CornerRadius(8),
                                 Background = new SolidColorBrush(Color.Parse("#151A20")) };
        (Texte(e, "groupe") switch { "cam2" => ParamCam2, "cat" => ParamCat, _ => ParamCam1 }).Children.Add(cadre);
        return l;
    }

    /// <summary>Bouton tactile du panneau (clic dès l'appui du doigt, comme les autres boutons).</summary>
    private static Button BoutonParam(string texte, double largeur, Action action)
    {
        var b = new Button { Content = texte, MinWidth = largeur, MinHeight = 52, FontSize = 18, FontWeight = FontWeight.Bold,
                             ClickMode = ClickMode.Press, HorizontalContentAlignment = HorizontalAlignment.Center,
                             VerticalContentAlignment = VerticalAlignment.Center, CornerRadius = new Avalonia.CornerRadius(8),
                             Background = new SolidColorBrush(Color.Parse("#26313C")) };
        b.Click += (_, _) => action();
        return b;
    }

    /// <summary>« − » / « + » : valeur ± n pas (bornée), envoyée à Python. L'affichage suit à la trame suivante.</summary>
    private void Pas(LigneParam l, int n)
    {
        if (!Admin || l.Pas is not double pas) return;
        if (!double.TryParse(l.Valeur, NumberStyles.Float, INV, out double v)) return;
        double x = Math.Round((v + n * pas) / pas) * pas;            // sur la grille du pas
        if (l.Mini is double a) x = Math.Max(a, x);
        if (l.Maxi is double b) x = Math.Min(b, x);
        l.Valeur = x.ToString("0.######", INV);                       // affiché tout de suite au prochain appui rapide
        _client.EnvoyerLigne($"P {l.Cle} {l.Valeur}");
    }

    /// <summary>Réglage à choix : passe au choix suivant (gauche → droite → gauche…).</summary>
    private void ChoixSuivant(LigneParam l)
    {
        if (!Admin || l.Choix is not { Count: > 0 } c) return;
        int i = c.IndexOf(l.Valeur);
        l.Valeur = c[(i + 1) % c.Count];
        _client.EnvoyerLigne($"P {l.Cle} {l.Valeur}");
    }

    /// <summary>Valeur reçue → texte (nombre en notation invariante « 12.5 », ou texte du choix).</summary>
    private static string ValeurTexte(JsonElement e)
    {
        if (!e.TryGetProperty("valeur", out var v)) return "";
        return v.ValueKind switch
        {
            JsonValueKind.String => v.GetString() ?? "",
            JsonValueKind.Number => v.GetDouble().ToString("0.######", INV),
            _ => v.GetRawText(),
        };
    }

    private string FormatNombre(double? v, int dec) => v == null ? "—" : v.Value.ToString("N" + Math.Clamp(dec, 0, 6), FR);
}
