// Pages.cs — les MODES de l'IHM (suite de MainWindow, même classe « partial ») :
//   • ACCUEIL    : 2 gros boutons, OPÉRATEUR et MAINTENANCE (Tesnim 15/12 ; RÉSULTATS n'est plus sur l'accueil) ;
//   • MAINTENANCE = l'ancien ADMIN (même identifiant / mot de passe), nom affiché seulement ;
//   • OPÉRATEUR  : 2 caméras (avant / après coupe), sous chacune d · D · S + catégorie (dessin de Tesnim, 21/12) ;
//   • RÉSULTATS  : tout l'affichage (cartes + graphiques), LECTURE SEULE (aucune touche envoyée à Python) ;
//   • ADMIN = MAINTENANCE : caméra 1 + face prédite + réglages │ machine manuelle + mesures │ caméra 2 + face réelle
//                  + réglages (dessin de Tesnim, 21/12), après identifiant + mot de passe.
// Le retour à l'accueil DÉCONNECTE l'admin.
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Media.Imaging;

namespace VitisIHM;

public enum ModeIhm { Accueil, Operateur, Resultats, Admin }

public partial class MainWindow
{
    // ------------------------------------------------------------------ identifiants ADMIN
    // Le mot de passe n'est PAS écrit en clair : on garde seulement son empreinte SHA-256.
    // Pour le changer : python3 -c "import hashlib;print(hashlib.sha256(b'NOUVEAU').hexdigest())"
    // puis remplacer la valeur ci-dessous et recompiler (dotnet build -c Release).
    private const string AdminUtilisateur = "admin";
    private const string AdminEmpreinte = "ef797c8118f02dfb649607dd5d3f8c7623048c9c063d532cc95c5ed7a898a64f";   // = 12345678

    private ModeIhm _mode = ModeIhm.Accueil;               // page affichée
    private bool Admin => _mode == ModeIhm.Admin;       // true = modifications autorisées
    private Bitmap? _imageOp;                        // image recadrée de la page opérateur
    private string _saisieUtil = "", _saisieMdp = ""; // texte tapé dans la connexion
    private bool _champMdp;                          // false = on tape l'identifiant, true = le mot de passe

    /// <summary>Appelé à la fin du constructeur : branche les boutons des pages et crée le clavier.</summary>
    private void InitPages()
    {
        BtnOperateur.Click += (_, _) => Aller(ModeIhm.Operateur);
        BtnAdmin.Click += (_, _) => OuvrirConnexion();
        BtnAccueil.Click += (_, _) => Aller(ModeIhm.Accueil);         // retour = déconnexion admin
        BtnQuitter.Click += (_, _) => Quitter();                        // coin en haut à droite (accueil + opérateur)
        BtnAnnuler.Click += (_, _) => Connexion.IsVisible = false;
        BtnValider.Click += (_, _) => Valider();
        ChampUtilisateur.Click += (_, _) => { _champMdp = false; MajChamps(); };
        ChampMotDePasse.Click += (_, _) => { _champMdp = true; MajChamps(); };
        CreerClavier();
        Aller(ModeIhm.Accueil);                                        // on démarre toujours sur l'accueil
    }

    // =========================================================================================== NAVIGATION
    /// <summary>Affiche UNE page et règle ce qui est permis.</summary>
    private void Aller(ModeIhm m)
    {
        _mode = m;
        PageAccueil.IsVisible = m == ModeIhm.Accueil;
        PageOperateur.IsVisible = m == ModeIhm.Operateur;
        PageDetail.IsVisible = m is ModeIhm.Resultats or ModeIhm.Admin;    // même page pour Résultats et Admin…
        Connexion.IsVisible = false;
        BtnAccueil.IsVisible = m != ModeIhm.Accueil;
        BtnQuitter.IsVisible = true;
        // dessin de Tesnim : en haut seulement ← ACCUEIL, le titre, QUITTER (les infos techniques : MAINTENANCE seulement)
        TxtSession.IsVisible = PastilleUnite.IsVisible = TxtFps.IsVisible = m == ModeIhm.Admin;                                    // QUITTER : en haut à droite, partout (Tesnim 21/12)
        _quitterArme = DateTime.MinValue;                               // changer de page annule un 1er appui
        BtnQuitter.Content = "QUITTER";
        PastilleCategorie.IsVisible = false;                           // catégorie : seulement sous chaque caméra (Tesnim 15/12)
        PastilleMode.IsVisible = m != ModeIhm.Accueil;
        (TxtMode.Text, PastilleMode.Background) = m switch
        {
            ModeIhm.Operateur => ("OPÉRATEUR", new SolidColorBrush(Color.Parse("#1F3A24"))),   // titre au milieu de la barre
            ModeIhm.Resultats => ("RÉSULTATS · LECTURE SEULE", new SolidColorBrush(Color.Parse("#26313C"))),
            ModeIhm.Admin => ("MAINTENANCE", new SolidColorBrush(Color.Parse("#5A2A2A"))),
            _ => ("", new SolidColorBrush(Color.Parse("#26313C"))),
        };
    }

    // =========================================================================================== QUITTER
    private DateTime _quitterArme = DateTime.MinValue;      // heure du 1er appui sur QUITTER

    /// <summary>
    /// QUITTER : 1er appui = « APPUYER ENCORE » (écran tactile : pas d'arrêt par erreur) ; 2e appui en moins de 3 s =
    /// ARRÊT machine (au cas où un cycle tourne), puis « q » à Python (vision + liaison RPi fermées), puis fermeture de l'IHM.
    /// </summary>
    private void Quitter()
    {
        if ((DateTime.Now - _quitterArme).TotalSeconds > 3)
        {
            _quitterArme = DateTime.Now;                                // 1er appui : on arme
            BtnQuitter.Content = "APPUYER ENCORE";
            Avalonia.Threading.DispatcherTimer.RunOnce(() =>           // pas de 2e appui en 3 s : on désarme
            {
                if ((DateTime.Now - _quitterArme).TotalSeconds >= 3) BtnQuitter.Content = "QUITTER";
            }, TimeSpan.FromSeconds(3.1));
            return;
        }
        BtnQuitter.Content = "ARRÊT…";
        try { _client.EnvoyerLigne("B ARRET"); } catch { }             // la machine s'arrête d'abord
        try { _client.EnvoyerTouche('q'); } catch { }                   // Python s'arrête (comme la touche q)
        Avalonia.Threading.DispatcherTimer.RunOnce(() => Close(), TimeSpan.FromSeconds(1));   // puis la fenêtre se ferme
    }

    // =========================================================================================== CONNEXION ADMIN
    private void OuvrirConnexion()
    {
        _saisieUtil = ""; _saisieMdp = ""; _champMdp = false;       // champs vides à chaque ouverture
        TxtErreurConnexion.Text = "";
        MajChamps();
        Connexion.IsVisible = true;
    }

    /// <summary>Vérifie identifiant + mot de passe (comparaison des empreintes SHA-256).</summary>
    private void Valider()
    {
        string empreinte = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(_saisieMdp))).ToLowerInvariant();
        if (_saisieUtil == AdminUtilisateur && empreinte == AdminEmpreinte)
            Aller(ModeIhm.Admin);                                        // bon : page complète + boutons
        else
        {
            TxtErreurConnexion.Text = "Identifiant ou mot de passe incorrect";
            _saisieMdp = ""; _champMdp = true;                        // on efface seulement le mot de passe
            MajChamps();
        }
    }

    /// <summary>Ajoute / efface un caractère dans le champ actif (clavier à l'écran OU clavier physique).</summary>
    private void Taper(string touche)
    {
        ref string champ = ref (_champMdp ? ref _saisieMdp : ref _saisieUtil);
        if (touche == "⌫") { if (champ.Length > 0) champ = champ[..^1]; }   // effacer le dernier caractère
        else if (champ.Length < 32) champ += touche;                         // 32 caractères maximum
        TxtErreurConnexion.Text = "";
        MajChamps();
    }

    /// <summary>Affiche le texte tapé (mot de passe en points) et souligne le champ actif.</summary>
    private void MajChamps()
    {
        TxtUtilisateur.Text = _saisieUtil;
        TxtMotDePasse.Text = new string('•', _saisieMdp.Length);
        var actif = new SolidColorBrush(Color.Parse("#7CC36E"));
        var inactif = new SolidColorBrush(Color.Parse("#2A323C"));
        ChampUtilisateur.BorderBrush = _champMdp ? inactif : actif;
        ChampMotDePasse.BorderBrush = _champMdp ? actif : inactif;
    }

    /// <summary>Clavier AZERTY à l'écran (la machine n'a pas de clavier physique).</summary>
    private void CreerClavier()
    {
        string[] lignes = { "1234567890", "azertyuiop", "qsdfghjklm", "wxcvbn⌫" };
        foreach (var l in lignes)
        {
            var rangee = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6, HorizontalAlignment = HorizontalAlignment.Center };
            foreach (char c in l)
            {
                string t = c.ToString();
                var b = new Button { Content = t.ToUpperInvariant(), Width = c == '⌫' ? 150 : 84 };
                b.Classes.Add("touche");
                b.Click += (_, _) => Taper(t);
                rangee.Children.Add(b);
            }
            Clavier.Children.Add(rangee);
        }
    }

    /// <summary>Clavier physique pendant la connexion (PC de développement). Renvoie true si la touche est utilisée.</summary>
    private bool ToucheConnexion(KeyEventArgs e)
    {
        if (!Connexion.IsVisible) return false;
        if (e.Key == Key.Enter) Valider();
        else if (e.Key == Key.Escape) Connexion.IsVisible = false;
        else if (e.Key == Key.Back) Taper("⌫");
        else if (e.Key == Key.Tab) { _champMdp = !_champMdp; MajChamps(); }
        else if (e.Key >= Key.A && e.Key <= Key.Z) Taper(((char)('a' + (e.Key - Key.A))).ToString());
        else if (e.Key >= Key.D0 && e.Key <= Key.D9) Taper(((char)('0' + (e.Key - Key.D0))).ToString());
        else if (e.Key >= Key.NumPad0 && e.Key <= Key.NumPad9) Taper(((char)('0' + (e.Key - Key.NumPad0))).ToString());
        e.Handled = true;
        return true;
    }

    // =========================================================================================== PAGE OPÉRATEUR
    /// <summary>Met à jour la page opérateur avec la trame reçue (appelé par Afficher()).</summary>
    private void MajOperateur(JsonElement r, Mesures m, bool ok)
    {
        bool mm = _u == "mm";
        OpMessage.Text = !ok ? (Texte(r, "message") ?? "")
                       : !mm ? "Caméra pas calibrée : valeurs en PIXELS (calibrer en MAINTENANCE)" : "";

        MajCategorie(r);                                             // catégorie de l'oblong (page + en-tête)
        MajComparaison(r);                                           // catégorie de DIAMÈTRE cam 1 / cam 2 (Comparaison.cs)

        // image recadrée sur la coupe, envoyée par Python en texte (base64) dans le JSON
        string? b64 = Texte(r, "operateur_jpeg");
        if (!string.IsNullOrEmpty(b64))
        {
            using var ms = new MemoryStream(Convert.FromBase64String(b64));
            var nouvelle = new Bitmap(ms);
            ImageOperateur.Source = nouvelle;
            _imageOp?.Dispose();                                     // libère l'ancienne image
            _imageOp = nouvelle;
            TxtAttenteOp.IsVisible = false;
        }
    }

    // =========================================================================================== CATÉGORIE
    // couleur de chaque catégorie : 1 vert → 5 rouge (index 0 = pas de catégorie)
    private static readonly string[] CouleursCat = { "#26313C", "#2E7D32", "#689F38", "#C9A227", "#E07B24", "#C62828" };

    /// <summary>Catégorie de l'oblong (« categorie » dans le JSON : {num, nom, rapport} ou null) + compteur.</summary>
    private void MajCategorie(JsonElement r)
    {
        int num = 0; string nom = ""; double rapport = double.NaN;
        if (r.TryGetProperty("categorie", out var c) && c.ValueKind == JsonValueKind.Object)
        {
            if (c.TryGetProperty("num", out var n) && n.ValueKind == JsonValueKind.Number) num = n.GetInt32();
            nom = Texte(c, "nom") ?? "";
            if (c.TryGetProperty("rapport", out var q) && q.ValueKind == JsonValueKind.Number) rapport = q.GetDouble();
        }
        num = Math.Clamp(num, 0, 5);
        var fond = new SolidColorBrush(Color.Parse(CouleursCat[num]));
        PastilleCategorie.Background = fond;
        TxtCategorieEntete.Text = num > 0 ? $"CATÉGORIE {num} · {nom.ToUpperInvariant()}" : "CATÉGORIE —";

        // compteur de l'enregistrement automatique (« registre » : {n, deja, stable, stab})
        if (r.TryGetProperty("registre", out var g) && g.ValueKind == JsonValueKind.Object)
        {
            int nb = g.TryGetProperty("n", out var v) && v.ValueKind == JsonValueKind.Number ? v.GetInt32() : 0;
            bool deja = g.TryGetProperty("deja", out var d) && d.ValueKind == JsonValueKind.True;
            bool stable = g.TryGetProperty("stable", out var st) && st.ValueKind == JsonValueKind.True;
            string etat = num == 0 ? "en attente d'une branche"
                        : deja ? "✔ branche enregistrée — retirer la branche"
                        : stable ? "enregistrement…" : $"stabilisation {Texte(g, "stab")}";
            OpRegistre.Text = $"Branches enregistrées : {nb}   ·   {etat}";
        }
    }
}
