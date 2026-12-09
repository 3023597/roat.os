using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Themes.Fluent;
using RoatSidebar.Core;
using RoatSidebar.Ui;

namespace RoatSidebar;

public sealed class App : Application
{
    public override void Initialize()
    {
        RequestedThemeVariant = Avalonia.Styling.ThemeVariant.Dark;
        Styles.Add(new FluentTheme());
    }

    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            var cfg = SidebarConfig.Load();
            var w = new SidebarWindow(cfg);
            w.PrepareDock();   // vor dem ersten Anzeigen, sonst ignoriert der Fenstermanager den Dock-Typ
            desktop.MainWindow = w;
            desktop.ShutdownMode = ShutdownMode.OnMainWindowClose;
        }
        base.OnFrameworkInitializationCompleted();
    }
}

internal static class Program
{
    private const string LockName = "Global\\ROAT-Sidebar-Linux";

    [STAThread]
    public static int Main(string[] args)
    {
        if (args.Contains("--exit"))
        {
            foreach (var p in System.Diagnostics.Process.GetProcessesByName("RoatSidebar.Linux"))
                if (p.Id != Environment.ProcessId) p.Kill();
            return 0;
        }
        using var einzel = new Mutex(true, LockName + Environment.UserName, out bool erste);
        if (!erste) return 0; // läuft schon
        return AppBuilder.Configure<App>()
            .UsePlatformDetect()
            .With(new X11PlatformOptions { WmClass = "roat-sidebar" })
            .LogToTrace()
            .StartWithClassicDesktopLifetime(args);
    }
}
