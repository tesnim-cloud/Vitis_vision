// ClientVision.cs — connexion TCP avec le programme Python (serveur_ihm.py).
//
// Python → C# : trames  « VITS » + longueur JSON (4 octets) + longueur JPEG (4 octets) + JSON + JPEG
// C# → Python : une ligne par touche : « K 115\n »  (115 = code de « s »)
//
// Tout se passe dans un fil (thread) séparé : la fenêtre ne se fige jamais, même si Python est arrêté.
// Si Python n'est pas lancé (ou s'arrête), on réessaie toutes les secondes, tout seul.
using System.Net.Sockets;
using System.Text;
using System.Text.Json;

namespace VitisIHM;

/// <summary>Une trame reçue : les mesures (JSON) et l'image dessinée (JPEG).</summary>
public sealed class Trame
{
    public required JsonDocument Json { get; init; }     // mesures, profil 0,01 mm, face, état…
    public byte[]? Jpeg { get; init; }                   // image caméra avec les dessins (null si absente)
    public DateTime Recue { get; init; } = DateTime.Now;
}

public sealed class ClientVision : IDisposable
{
    private readonly string _hote;
    private readonly int _port;
    private TcpClient? _tcp;
    private NetworkStream? _flux;
    private readonly object _verrou = new();
    private volatile bool _actif = true;

    public event Action<Trame>? TrameRecue;            // appelé (dans le fil réseau) à chaque nouvelle trame
    public event Action<bool>? ConnexionChangee;       // true = connecté à Python, false = déconnecté

    public ClientVision(string hote, int port)
    {
        _hote = hote;
        _port = port;
        new Thread(Boucle) { IsBackground = true, Name = "ClientVision" }.Start();
    }

    /// <summary>Boucle du fil réseau : se connecter, lire les trames, se reconnecter si besoin.</summary>
    private void Boucle()
    {
        while (_actif)
        {
            try
            {
                var tcp = new TcpClient { NoDelay = true, ReceiveBufferSize = 4 << 20 };
                tcp.Connect(_hote, _port);                       // exception si Python n'écoute pas encore
                lock (_verrou) { _tcp = tcp; _flux = tcp.GetStream(); }
                ConnexionChangee?.Invoke(true);
                LireTrames(_flux!);
            }
            catch (Exception) { /* Python absent ou connexion coupée : on réessaie */ }
            Fermer();
            ConnexionChangee?.Invoke(false);
            Thread.Sleep(1000);                                  // nouvel essai dans 1 seconde
        }
    }

    private void LireTrames(NetworkStream flux)
    {
        var entete = new byte[12];
        while (_actif)
        {
            LireExactement(flux, entete, 12);
            if (entete[0] != 'V' || entete[1] != 'I' || entete[2] != 'T' || entete[3] != 'S')
                throw new IOException("Trame invalide (marque VITS absente)");
            int n1 = LireEntier(entete, 4), n2 = LireEntier(entete, 8);
            if (n1 < 0 || n1 > 50_000_000 || n2 < 0 || n2 > 50_000_000)
                throw new IOException("Taille de trame absurde");
            var js = new byte[n1];
            LireExactement(flux, js, n1);
            byte[]? jpeg = null;
            if (n2 > 0) { jpeg = new byte[n2]; LireExactement(flux, jpeg, n2); }
            TrameRecue?.Invoke(new Trame { Json = JsonDocument.Parse(js), Jpeg = jpeg });
        }
    }

    // Entier 32 bits « big-endian » (octet de poids fort en premier), comme struct.pack(">I") en Python
    private static int LireEntier(byte[] b, int i) => (b[i] << 24) | (b[i + 1] << 16) | (b[i + 2] << 8) | b[i + 3];

    // TCP peut couper un message en plusieurs morceaux : on lit jusqu'à avoir exactement n octets
    private static void LireExactement(NetworkStream flux, byte[] tampon, int n)
    {
        int lu = 0;
        while (lu < n)
        {
            int r = flux.Read(tampon, lu, n - lu);
            if (r <= 0) throw new IOException("Connexion fermée par Python");
            lu += r;
        }
    }

    /// <summary>Envoie une touche à Python (code ASCII, ex. 's' = 115). Sans effet si pas connecté.</summary>
    public void EnvoyerTouche(int code)
    {
        lock (_verrou)
        {
            if (_flux == null) return;
            try
            {
                var b = Encoding.ASCII.GetBytes($"K {code}\n");
                _flux.Write(b, 0, b.Length);
            }
            catch (Exception) { /* la boucle réseau se rendra compte de la coupure */ }
        }
    }

    /// <summary>Envoie une ligne de commande à Python (boutons machine : « B DEPART », « B JOG_TRANSLATION 1 »).</summary>
    public void EnvoyerLigne(string ligne)
    {
        lock (_verrou)
        {
            if (_flux == null) return;
            try
            {
                var b = Encoding.UTF8.GetBytes(ligne + "\n");
                _flux.Write(b, 0, b.Length);
            }
            catch (Exception) { /* la boucle réseau se rendra compte de la coupure */ }
        }
    }

    private void Fermer()
    {
        lock (_verrou)
        {
            try { _flux?.Dispose(); } catch { }
            try { _tcp?.Dispose(); } catch { }
            _flux = null;
            _tcp = null;
        }
    }

    public void Dispose()
    {
        _actif = false;
        Fermer();
    }
}
