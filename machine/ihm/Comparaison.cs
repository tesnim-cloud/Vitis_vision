// Comparaison.cs — CAMÉRA 2 et COMPARAISON (suite de MainWindow, même classe « partial ») :
//   • caméra 2 EN DIRECT : image « ce que voit la caméra » + « zoom » avec les 2 OBLONGS (jaune = bois,
//     orange = face entière), dessinée par Python (cam2_oblong.py), sur la page OPÉRATEUR ET la page RÉSULTATS,
//     + catégorie et diamètres de la face réelle ;
//   • carte de comparaison (page OPÉRATEUR) :
//       à gauche  : caméra 1 (son oblong, ou la face prédite : COMPARER_CAM1 côté Python) ;
//       au milieu : verdict  =  (même catégorie, vert) /  ≠  (différente, rouge) /  …  (en attente) ;
//       à droite  : face RÉELLE vue par la caméra 2 (oblong orange) + image de la mesure.
// Catégorie = FORME d1/d2 (1 Rond … 5 Hors norme), la même pour les 2 caméras, mêmes couleurs que la caméra 1.
// Les données viennent de Python (classification.py : clé « comparaison » ; vitis_vision.py : « cam2_direct »,
// « cam2_jpeg », « cam2_id ») ; ici on AFFICHE seulement.
using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Media.Imaging;

namespace VitisIHM;

public partial class MainWindow
{
    // couleurs des catégories : les MÊMES que la catégorie de la caméra 1 (CouleursCat, Pages.cs)
    private int _cmpId = -1;
    private int _cam2Id = -1;                        // n° de la dernière image caméra 2 décodée (« cam2_id »)                         // n° du dernier résultat affiché (l'image n'est rechargée que s'il change)
    private Bitmap? _imageCam2;                      // image de la caméra 2 au moment de la comparaison
    private Bitmap? _imageCam2Direct;                // image caméra 2 en direct (page opérateur + page résultats)

    /// <summary>Met à jour la caméra 2 et la carte de comparaison (appelé par MajOperateur, Pages.cs).</summary>
    private void MajComparaison(JsonElement r)
    {
        MajCam2Direct(r);                                        // image caméra 2 en direct (les 2 pages)
        if (!r.TryGetProperty("comparaison", out var c) || c.ValueKind != JsonValueKind.Object)
            return;                                              // trame sans comparaison (image ratée) : on garde l'affichage

        string etat = Texte(c, "etat") ?? "attente_cam1";
        bool cam2Presente = Vrai(c, "cam2_presente");
        bool calibre1 = Vrai(c, "calibre1"), calibre2 = Vrai(c, "calibre2");
        string u1 = calibre1 ? "mm" : "px", u2 = calibre2 ? "mm" : "px";
        Obj(c, "dernier", out var dernier);

        // --- concordance (compteur de la session)
        int n = Entier(c, "n"), ident = Entier(c, "identiques");
        CmpConcordance.Text = n > 0 ? $"concordance {ident} / {n}  ({100.0 * ident / n:0} %)" : "";

        if (etat == "attente_cam2" && Obj(c, "attente", out var att))      // branche vue par la cam 1, pas encore la cam 2
        {
            CmpTitre1.Text = $"CAMÉRA 1 · BRANCHE {Entier(att, "n")}";
            Carte(att, "cam1", u1, CmpCadre1, CmpCode1, CmpD1, CmpNom1);
            Carte(default, "", u2, CmpCadre2, CmpCode2, CmpD2, CmpNom2, "…", "en attente");
            Verdict("…", cam2Presente ? "ATTENTE CAMÉRA 2" : "PAS DE CAMÉRA 2", "#26313C");
            string msg2 = Texte(c, "message_cam2") ?? "";
            CmpInfo.Text = !cam2Presente ? "Caméra 2 absente : lancer avec l'option --cam2 (voir LISEZMOI)"
                         : msg2 != "" ? msg2 : "La face coupée arrive devant la caméra 2…";
        }
        else if (etat == "fait" && dernier.ValueKind == JsonValueKind.Object)   // dernière comparaison terminée
        {
            CmpTitre1.Text = $"CAMÉRA 1 · BRANCHE {Entier(dernier, "n")}";
            Carte(dernier, "cam1", Texte(dernier, "unite1") ?? u1, CmpCadre1, CmpCode1, CmpD1, CmpNom1);
            Carte(dernier, "cam2", Texte(dernier, "unite2") ?? u2, CmpCadre2, CmpCode2, CmpD2, CmpNom2, "—",
                  Vrai(dernier, "cam2_vue") ? "pas de catégorie" : "pas vue par la caméra 2");
            if (!dernier.TryGetProperty("identique", out var id) || id.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                Verdict("?", "PAS DE COMPARAISON", "#26313C");
            else if (id.ValueKind == JsonValueKind.True)
                Verdict("=", "MÊME CATÉGORIE", "#2E7D32");
            else
            {
                int ecl = Entier(dernier, "ecart_classes");
                Verdict("≠", $"DIFFÉRENTE\n{ecl:+0;-0} classe{(Math.Abs(ecl) > 1 ? "s" : "")}", "#C62828");
            }
            var lignes = new List<string>();
            double? eS = Nombre(dernier, "ecart_S_pct"), eG = Nombre(dernier, "ecart_G"), eP = Nombre(dernier, "ecart_P");
            if (eS != null || eG != null || eP != null)
                lignes.Add($"écart caméra 2 − caméra 1 :  surface {SigneU(eS, 1, "%")}  ·  grand D {SigneU(eG, 3, "mm")}"
                         + $"  ·  petit D {SigneU(eP, 3, "mm")}");
            double? eR = Nombre(dernier, "ecart_rapport");
            if (eR != null) lignes.Insert(0, $"écart d1/d2 (caméra 2 − caméra 1) : {Signe(eR, 3)}");
            if (Vrai(dernier, "limite")) lignes.Add("d1/d2 près d'une limite : catégorie fragile");
            CmpInfo.Text = string.Join("   ·   ", lignes);
        }
        else                                                     // aucune branche encore : face prédite en direct
        {
            CmpTitre1.Text = "CAMÉRA 1 · EN DIRECT";
            Carte(c, "direct", u1, CmpCadre1, CmpCode1, CmpD1, CmpNom1, "—", "pas de face prédite");
            Carte(default, "", u2, CmpCadre2, CmpCode2, CmpD2, CmpNom2);
            Verdict("…", "EN ATTENTE D'UNE BRANCHE", "#26313C");
            CmpInfo.Text = "";
        }

        // --- calibration manquante : la catégorie de FORME marche quand même (rapport sans unité), pas les écarts en mm
        if (!calibre1 || (cam2Presente && !calibre2))
            CmpInfo.Text = (CmpInfo.Text == "" ? "" : CmpInfo.Text + "   ·   ")
                         + (!calibre1 ? "caméra 1 pas calibrée (touche c) " : "")
                         + (cam2Presente && !calibre2 ? "caméra 2 pas calibrée (touche v, disque étalon vu de face) " : "")
                         + ": valeurs en px, pas d'écart en mm (la catégorie d1/d2 marche quand même)";

        // --- image de la caméra 2 au moment de la mesure : rechargée seulement quand un nouveau résultat arrive
        int nId = Entier(c, "id");
        string? b64 = Texte(c, "image_cam2");
        if (nId != _cmpId && !string.IsNullOrEmpty(b64))
        {
            using var ms = new MemoryStream(Convert.FromBase64String(b64));
            var nouvelle = new Bitmap(ms);
            CmpImage2.Source = nouvelle;
            _imageCam2?.Dispose();                               // libère l'ancienne image
            _imageCam2 = nouvelle;
            CmpAttenteImage.IsVisible = false;
        }
        _cmpId = nId;
    }

    /// <summary>
    /// CAMÉRA 2 EN DIRECT : image (« cam2_jpeg » : contour vert, oblong jaune, grand D violet, petit D bleu)
    /// + mesures de la face réelle (« cam2_direct »), sur la page OPÉRATEUR et sur la page RÉSULTATS.
    /// </summary>
    private void MajCam2Direct(JsonElement r)
    {
        if (Obj(r, "cam2_direct", out var d))
        {
            string texte, attente = "En attente de la caméra 2…";
            if (!Vrai(d, "presente"))                            // pas de caméra 2 ouverte par Python
            {
                texte = "";
                attente = "Caméra 2 absente : lancer avec l'option --cam2 (voir LISEZMOI)";
            }
            else if (Vrai(d, "ok"))
            {
                // ex. « cat. 4 Très allongé · d1/d2 2,04 · 313,6 × 153,7 px »  (oblong orange = face entière)
                string u = Texte(d, "unite") ?? "mm";
                string cat = Obj(d, "cat", out var c)
                    ? $"cat. {Texte(c, "code")} {Texte(c, "nom")} · d1/d2 {Fmt(Nombre(c, "rapport"), 2)} · " : "";
                texte = $"{cat}{Fmt(Nombre(d, "G"), 1)} × {AvecU(Nombre(d, "P"), 1, u)}"
                      + (Texte(d, "source") == "jaune" ? " (bois : écorce non mesurée)" : "");
            }
            else texte = Texte(d, "msg") ?? "";
            string cal = Texte(d, "calibration") ?? "";
            if (cal != "") texte = cal;                          // calibration caméra 2 en cours (touche v)
            TxtCam2Direct.Text = texte;
            MajCategorie2(d);                                    // page OPÉRATEUR : grosse carte catégorie caméra 2
            TxtCam2Detail.Text = texte;
            TxtAttenteCam2.Text = attente;
            TxtAttenteCam2Detail.Text = attente;
            if (!Vrai(d, "presente")) { TxtAttenteCam2.IsVisible = true; TxtAttenteCam2Detail.IsVisible = true; }
        }
        // image « ce que voit la caméra » + « zoom » : présente dans chaque trame, décodée seulement si elle a changé
        int id = Entier(r, "cam2_id");
        string? b64 = Texte(r, "cam2_jpeg");
        if (!string.IsNullOrEmpty(b64) && id != _cam2Id)
        {
            _cam2Id = id;
            using var ms = new MemoryStream(Convert.FromBase64String(b64));
            var nouvelle = new Bitmap(ms);
            ImageCam2Direct.Source = nouvelle;                   // page OPÉRATEUR (à droite de la caméra 1)
            ImageCam2Detail.Source = nouvelle;                   // page RÉSULTATS (à droite de la caméra 1)
            _imageCam2Direct?.Dispose();                         // libère l'ancienne image
            _imageCam2Direct = nouvelle;
            TxtAttenteCam2.IsVisible = false;
            TxtAttenteCam2Detail.IsVisible = false;
        }
    }

    /// <summary>
    /// Remplit un cadre avec la face parent[cle] = {S, G, P, rapport, cat:{num, code, nom, rapport, limite}} :
    /// gros numéro de catégorie (couleur de la catégorie, comme la caméra 1), rapport d1/d2, nom, G × P et surface.
    /// </summary>
    private void Carte(JsonElement parent, string cle, string u, Border cadre, TextBlock code, TextBlock d, TextBlock nom,
                       string codeVide = "—", string texteVide = "")
    {
        if (parent.ValueKind == JsonValueKind.Object && Obj(parent, cle, out var face))
        {
            bool aCat = Obj(face, "cat", out var cat);
            int num = aCat ? Math.Clamp(Entier(cat, "num"), 0, CouleursCat.Length - 1) : 0;
            cadre.Background = new SolidColorBrush(Color.Parse(CouleursCat[num]));
            code.Text = aCat ? (Texte(cat, "code") ?? "—") : codeVide;
            d.Text = aCat ? $"{Texte(cat, "nom")}  ·  d1/d2 {Fmt(Nombre(cat, "rapport"), 2)}" : "";
            nom.Text = $"{Fmt(Nombre(face, "G"), u == "px" ? 1 : 3)} × {AvecU(Nombre(face, "P"), u == "px" ? 1 : 3, u)}"
                     + $"  ·  S {AvecU(Nombre(face, "S"), u == "px" ? 0 : 2, u == "px" ? "px²" : "mm²")}"
                     + (aCat && Vrai(cat, "limite") ? "\nprès d'une limite" : "");
        }
        else
        {
            cadre.Background = new SolidColorBrush(Color.Parse(CouleursCat[0]));
            code.Text = codeVide;
            d.Text = "";
            nom.Text = texteVide;
        }
    }

    /// <summary>
    /// Page OPÉRATEUR : catégorie de la CAMÉRA 2 (oblong orange : même table, mêmes couleurs que la caméra 1)
    /// + surface, grand D, petit D de la face RÉELLE (colonne « RÉELLE (cam 2) »).
    /// </summary>
    private void MajCategorie2(JsonElement d)
    {
        JsonElement cat = default;
        bool aCat = Vrai(d, "ok") && Obj(d, "cat", out cat);
        int num = aCat ? Math.Clamp(Entier(cat, "num"), 0, CouleursCat.Length - 1) : 0;
        CadreCategorie2.Background = new SolidColorBrush(Color.Parse(CouleursCat[num]));
        OpCat2Num.Text = num > 0 ? num.ToString() : "—";
        OpCat2Nom.Text = num > 0 ? (Texte(cat, "nom") ?? "") : (Vrai(d, "presente") ? "pas de face" : "pas de caméra 2");
        OpCat2Rapport.Text = num > 0 ? $"forme d1/d2 = {Fmt(Nombre(cat, "rapport"), 2)}"
                                       + (Texte(d, "source") == "jaune" ? "  (bois : écorce non vue)" : "") : "";
        string u = Texte(d, "unite") ?? "px";
        int dec = u == "px" ? 1 : 3;
        OpSurface2.Text = Vrai(d, "ok") ? Fmt(Nombre(d, "S"), u == "px" ? 0 : 2) : "—";
        OpGrandD2.Text = Vrai(d, "ok") ? AvecU(Nombre(d, "G"), dec, u) : "—";
        OpPetitD2.Text = Vrai(d, "ok") ? AvecU(Nombre(d, "P"), dec, u) : "—";
    }

    /// <summary>Case du milieu : signe (= ≠ … ?), texte et couleur.</summary>
    private void Verdict(string signe, string texte, string couleur)
    {
        CmpSigne.Text = signe;
        CmpTexte.Text = texte;
        CmpVerdict.Background = new SolidColorBrush(Color.Parse(couleur));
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
