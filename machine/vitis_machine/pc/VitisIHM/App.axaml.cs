// App.axaml.cs — démarre l'application et ouvre la fenêtre principale.
using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;

namespace VitisIHM;

public partial class App : Application
{
    public override void Initialize() => AvaloniaXamlLoader.Load(this);   // lit App.axaml (thème, styles)

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime bureau)
            bureau.MainWindow = new MainWindow();                         // la fenêtre principale
        base.OnFrameworkInitializationCompleted();
    }
}
