// Comparaison.cs — FACES et CATÉGORIES sous chaque caméra (suite de MainWindow, même classe « partial »).
// Dessin de Tesnim (21/12/2026) : sous chaque caméra, « diamètre d / diamètre D / surface S » + « catégorie ».
//   • page OPÉRATEUR :
//       sous la caméra 1 : face PRÉDITE (avant la coupe) : d = petit diamètre, D = grand diamètre, S = surface ;
//       sous la caméra 2 : face RÉELLE (après la coupe), mêmes mesures ;
//       ligne en dessous : comparaison des 2 catégories (même / différente) + concordance de la session ;
//   • page MAINTENANCE : face réelle caméra 2 EN DIRECT (Mt2…) + catégorie ; la face prédite est remplie par
//     MainWindow.axaml.cs (TxtSurface…) et sa catégorie ici (MtCadre1…).
// Catégorie = tranche du PETIT diamètre de la face. Les données viennent de Python (classification.py :
// clé « comparaison » du JSON ; profil_coupe_0p01mm.py : clés « cam2_direct » et « cam2_jpeg ») ; ici on AFFICHE.
using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Media.Imaging;

namespace VitisIHM;

public partial class MainWindow
{
    // couleur de chaque catégorie (index = num) : 0 = aucune, 1 trop fin, 2 A, 3 B, 4 C, 5 trop gros
    private static readonly string[] CouleursDiam = { "#26313C", "#8A5A12", "#2E7D32", "#1565C0", "#6A1B9A", "#8A5A12" };
    private Bitmap? _imageCam2Direct;                // image caméra 2 en direct (page opérateur + page maintenance)

    /// <summary>Met à jour les 2 cases « d · D · S + catégorie » (appelé par MajOperateur, Pages.cs).</summary>
    private void MajComparaison(JsonElement r)
    {
        MajCam2Direct(r);                                        // image + face réelle caméra 2 en direct
        if (!r.TryGetProperty("comparaison", out var c) || c.ValueKind != JsonValueKind.Object)
            return;                                              // trame sans comparaison (image ratée) : on garde l'affichage

        string etat = Texte(c, "etat") ?? "attente_cam1";
        bool cam2Presente = Vrai(c, "cam2_presente");
        bool calibre1 = Vrai(c, "calibre1"), calibre2 = Vrai(c, "calibre2");
        string u1 = calibre1 ? "mm" : "px", u2 = calibre2 ? "mm" : "px";
        Obj(c, "dernier", out var dernier);
        Obj(r, "cam2_direct", out var direct2);
        bool direct2Ok = Vrai(direct2, "ok");                    // la caméra 2 mesure une face en ce moment

        // ---------- CAMÉRA 1 (face prédite) : branche en cours, sinon dernière branche, sinon en direct
        JsonElement face1 = default; string t1 = "FACE PRÉDITE (CAMÉRA 1)";
        if (etat == "attente_cam2" && Obj(c, "attente", out var att) && Obj(att, "cam1", out face1))
            t1 = $"FACE PRÉDITE · BRANCHE {Entier(att, "n")}";
        else if (etat == "fait" && Obj(dernier, "cam1", out face1))
            t1 = $"FACE PRÉDITE · BRANCHE {Entier(dernier, "n")}";
        else Obj(c, "direct", out face1);
        CmpTitre1.Text = t1;
        Face(face1, Texte(dernier, "unite1") ?? u1, Op1d, Op1D, Op1S, CmpCadre1, CmpCode1, CmpNom1);
        JsonElement direct1 = default;                           // MAINTENANCE : catégorie de la face prédite EN DIRECT
        Obj(c, "direct", out direct1);
        Categorie(direct1, MtCadre1, MtCode1, MtNom1);

        // ---------- CAMÉRA 2 (face réelle) : résultat de la dernière comparaison, sinon la mesure en direct
        if (etat == "fait" && Obj(dernier, "cam2", out var face2))
            Face(face2, Texte(dernier, "unite2") ?? u2, Op2d, Op2D, Op2S, CmpCadre2, CmpCode2, CmpNom2);
        else if (direct2Ok)
            Face(direct2, Texte(direct2, "unite") ?? u2, Op2d, Op2D, Op2S, CmpCadre2, CmpCode2, CmpNom2);
        else
            Face(default, u2, Op2d, Op2D, Op2S, CmpCadre2, CmpCode2, CmpNom2);

        // ---------- ligne de comparaison (sous les 2 cases)
        int n = Entier(c, "n"), ident = Entier(c, "identiques");
        string concordance = n > 0 ? $"   ·   concordance {ident} / {n} ({100.0 * ident / n:0} %)" : "";
        string info;
        if (etat == "attente_cam2")
            info = !cam2Presente ? "Caméra 2 absente : lancer avec l'option --cam2 (voir LISEZMOI)"
                 : (Texte(c, "message_cam2") is { Length: > 0 } msg2 ? msg2 : "En attente de la face coupée (caméra 2)…");
        else if (etat == "fait" && dernier.ValueKind == JsonValueKind.Object)
        {
            if (!dernier.TryGetProperty("identique", out var id) || id.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                info = "Pas de comparaison des catégories";
            else if (id.ValueKind == JsonValueKind.True)
                info = "✔ MÊME CATÉGORIE caméra 1 / caméra 2";
            else
            {
                int ecl = Entier(dernier, "ecart_classes");
                info = $"✖ CATÉGORIE DIFFÉRENTE ({ecl:+0;-0} classe{(Math.Abs(ecl) > 1 ? "s" : "")})";
            }
            double? eS = Nombre(dernier, "ecart_S_pct"), eG = Nombre(dernier, "ecart_G"), eP = Nombre(dernier, "ecart_P");
            if (eS != null || eG != null || eP != null)
                info += $"   ·   écart cam 2 − cam 1 : S {SigneU(eS, 1, "%")} · D {SigneU(eG, 3, "mm")} · d {SigneU(eP, 3, "mm")}";
            if (Vrai(dernier, "limite")) info += "   ·   d près d'une limite : catégorie fragile";
        }
        else info = "En attente d'une branche";
        if (!calibre1 || (cam2Presente && !calibre2))            // calibration manquante : pas de catégorie en mm
            info = (!calibre1 ? "Caméra 1 pas calibrée. " : "")
                 + (cam2Presente && !calibre2 ? "Caméra 2 pas calibrée (touche v, disque étalon vu de face). " : "")
                 + "Catégories impossibles (valeurs en pixels).";
        CmpInfo.Text = info + concordance;
    }

    /// <summary>
    /// CAMÉRA 2 EN DIRECT : image (« cam2_jpeg » : contour vert, oblong jaune, grand D violet, petit D bleu ; image
    /// brute si l'analyse caméra 2 est arrêtée) + face réelle (« cam2_direct ») sur la page MAINTENANCE.
    /// </summary>
    private void MajCam2Direct(JsonElement r)
    {
        if (Obj(r, "cam2_direct", out var d))
        {
            string attente = "En attente de la caméra 2…";
            if (!Vrai(d, "presente"))                            // pas de caméra 2 ouverte par Python
                attente = "Caméra 2 absente : lancer avec l'option --cam2 (voir LISEZMOI)";
            string u = Texte(d, "unite") ?? "mm";
            if (Vrai(d, "ok"))
            {
                Mt2S.Text = $"S {AvecU(Nombre(d, "S"), 2, u == "px" ? "px²" : "mm²")}";
                Mt2D.Text = $"D {AvecU(Nombre(d, "G"), 3, u)}";
                Mt2d.Text = $"d {AvecU(Nombre(d, "P"), 3, u)}";
                TxtCam2Detail.Text = Texte(d, "msg") ?? "";             // avertissement éventuel (ex. image trop claire)
            }
            else
            {
                Mt2S.Text = "S —"; Mt2D.Text = "D —"; Mt2d.Text = "d —";
                TxtCam2Detail.Text = Texte(d, "msg") is { Length: > 0 } msg ? msg : "analyse caméra 2 arrêtée (après la coupe seulement)";
            }
            Categorie(d, MtCadre2, MtCode2, MtNom2);
            TxtAttenteCam2.Text = attente;
            TxtAttenteCam2Detail.Text = attente;
            if (!Vrai(d, "presente")) { TxtAttenteCam2.IsVisible = true; TxtAttenteCam2Detail.IsVisible = true; }
        }
        string? b64 = Texte(r, "cam2_jpeg");
        if (!string.IsNullOrEmpty(b64))
        {
            using var ms = new MemoryStream(Convert.FromBase64String(b64));
            var nouvelle = new Bitmap(ms);
            ImageCam2Direct.Source = nouvelle;                   // page OPÉRATEUR (à droite de la caméra 1)
            ImageCam2Detail.Source = nouvelle;                   // page MAINTENANCE (colonne de droite)
            _imageCam2Direct?.Dispose();                         // libère l'ancienne image
            _imageCam2Direct = nouvelle;
            TxtAttenteCam2.IsVisible = false;
            TxtAttenteCam2Detail.IsVisible = false;
        }
    }

    /// <summary>Remplit « diamètre d / diamètre D / surface S » + la catégorie avec une face {S, G, P, cat}.</summary>
    private void Face(JsonElement face, string u, TextBlock d, TextBlock D, TextBlock S, Border cadre, TextBlock code, TextBlock nom)
    {
        bool ok = face.ValueKind == JsonValueKind.Object;
        d.Text = $"diamètre d : {(ok ? AvecU(Nombre(face, "P"), 3, u) : "—")}";       // petit diamètre
        D.Text = $"diamètre D : {(ok ? AvecU(Nombre(face, "G"), 3, u) : "—")}";       // grand diamètre
        S.Text = $"surface S : {(ok ? AvecU(Nombre(face, "S"), 2, u == "px" ? "px²" : "mm²") : "—")}";
        Categorie(face, cadre, code, nom);
    }

    /// <summary>Case CATÉGORIE : gros code (A, B, C…), nom de la tranche, couleur ; « — » s'il n'y en a pas.</summary>
    private static void Categorie(JsonElement face, Border cadre, TextBlock code, TextBlock nom)
    {
        if (face.ValueKind == JsonValueKind.Object && Obj(face, "cat", out var cat))
        {
            int num = Math.Clamp(Entier(cat, "num"), 0, CouleursDiam.Length - 1);
            cadre.Background = new SolidColorBrush(Color.Parse(CouleursDiam[num]));
            code.Text = Texte(cat, "code") ?? "—";
            nom.Text = (Texte(cat, "nom") ?? "") + (Vrai(cat, "limite") ? "\nprès d'une limite" : "");
        }
        else
        {
            cadre.Background = new SolidColorBrush(Color.Parse(CouleursDiam[0]));
            code.Text = "—";
            nom.Text = "";
        }
    }

    // ------------------------------------------------------------------ petites aides
    /// <summary>Nombre + unité (« — » si absent).</summary>
    private string AvecU(double? v, int dec, string u) => v == null ? "—" : $"{Fmt(v, dec)} {u}";

    /// <summary>Nombre signé + unité (« — » si absent).</summary>
    private string SigneU(double? v, int dec, string u) => v == null ? "—" : $"{Signe(v, dec)} {u}";

    private static bool Obj(JsonElement e, string nom, out JsonElement v)
    {
        v = default;
        return e.ValueKind == JsonValueKind.Object && e.TryGetProperty(nom, out v) && v.ValueKind == JsonValueKind.Object;
    }

    private static bool Vrai(JsonElement e, string nom) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.True;

    private static int Entier(JsonElement e, string nom) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.Number
            ? (int)Math.Round(v.GetDouble()) : 0;

    private static double? Nombre(JsonElement e, string nom) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(nom, out var v) && v.ValueKind == JsonValueKind.Number
            ? v.GetDouble() : null;
}
