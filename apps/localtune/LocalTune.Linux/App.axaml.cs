using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;
using Avalonia.Threading;
using LocalTune.Core.Data;
using LocalTune.Core.Services;
using LocalTune.Services;
using LocalTune.ViewModels;
using LocalTune.Views;

namespace LocalTune;

public partial class App : Application
{
    public static string[] Args { get; set; } = Array.Empty<string>();

    public override void Initialize() => AvaloniaXamlLoader.Load(this);

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            Dispatcher.UIThread.UnhandledException += (_, e) => { Log(e.Exception); e.Handled = true; };
            _ = Task.Run(PlaybackCache.Cleanup);

            // Optional: --db <pfad> startet mit einer anderen Datenbank (z. B. für Tests)
            string dbPath = Database.DefaultFilePath;
            string uiPath = UiSettingsService.DefaultFilePath;
            for (int i = 0; i < Args.Length - 1; i++)
            {
                if (Args[i] == "--db")
                {
                    dbPath = Path.GetFullPath(Args[i + 1]);
                    uiPath = Path.ChangeExtension(dbPath, ".ui.json");
                }
            }

            var db = new Database(dbPath);
            db.Migrate();
            var uiService = new UiSettingsService(uiPath);
            var ui = uiService.Load();
            var vm = new MainViewModel(db, uiService, ui);
            bool dark = vm.LoadThemeSetting();
            ThemeService.Apply(dark);
            vm.IsDark = dark;
            desktop.MainWindow = new MainWindow(vm, ui);
        }
        base.OnFrameworkInitializationCompleted();
    }

    public static void Log(Exception ex)
    {
        try
        {
            var dir = AppPaths.DataDirectory;
            Directory.CreateDirectory(dir);
            File.AppendAllText(Path.Combine(dir, "error.log"), $"[{DateTime.Now:yyyy-MM-dd HH:mm:ss}] {ex}\n\n");
        }
        catch (Exception)
        {
            // Protokollieren darf nie selbst abstürzen
        }
    }
}
