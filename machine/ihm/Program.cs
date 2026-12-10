// Program.cs — point d'entrée de l'interface C# (VitisIHM).
// Lancement :  dotnet run                → se connecte à Python sur 127.0.0.1:5055
//              dotnet run -- --port 6000 → autre port (le même que IHM_PORT dans le programme Python)
//              dotnet run -- --plein-ecran          → plein écran sur l'écran TACTILE (celui qui n'est pas le principal)
//              dotnet run -- --plein-ecran --ecran 1 → plein écran sur l'écran n° 1
//              --ecran-xy 2432,300 (mis par Python)  → plein écran sur l'écran qui contient ce point
using Avalonia;

namespace VitisIHM;

internal static class Program
{
    public static string Hote = "127.0.0.1";   // adresse du programme Python (127.0.0.1 = ce même PC)
    public static int Port = 5055;             // port TCP (IHM_PORT côté Python)
    public static bool PleinEcran;             // --plein-ecran : IHM en plein écran (écran tactile de la machine)
    public static int Ecran = -1;              // --ecran N : numéro d'écran imposé (-1 = l'écran tactile)
    public static Avalonia.PixelPoint? EcranXY; // --ecran-xy X,Y : l'écran qui contient ce point (choisi par Python, xrandr)

    [STAThread]
    public static void Main(string[] args)
    {
        PleinEcran = args.Contains("--plein-ecran");         // option sans valeur : présente ou non
        for (int i = 0; i < args.Length - 1; i++)            // options de la ligne de commande
        {
            if (args[i] == "--port" && int.TryParse(args[i + 1], out int p)) Port = p;
            if (args[i] == "--hote") Hote = args[i + 1];
            if (args[i] == "--ecran" && int.TryParse(args[i + 1], out int e)) Ecran = e;
            if (args[i] == "--ecran-xy")
            {
                var xy = args[i + 1].Split(',');
                if (xy.Length == 2 && int.TryParse(xy[0], out int x) && int.TryParse(xy[1], out int y))
                    EcranXY = new Avalonia.PixelPoint(x, y);
            }
        }
        BuildAvaloniaApp().StartWithClassicDesktopLifetime(args);   // ouvre la fenêtre principale
    }

    // Configuration d'Avalonia (utilisée aussi par l'aperçu de l'éditeur)
    public static AppBuilder BuildAvaloniaApp()
        => AppBuilder.Configure<App>()
            .UsePlatformDetect()     // X11 / Wayland sous Ubuntu
            .WithInterFont()         // police Inter (propre et lisible)
            .LogToTrace();
}
