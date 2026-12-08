using Avalonia;

namespace LocalTune;

internal static class Program
{
    [STAThread]
    public static int Main(string[] args)
    {
        App.Args = args;
        try
        {
            return BuildAvaloniaApp().StartWithClassicDesktopLifetime(args);
        }
        catch (Exception ex)
        {
            App.Log(ex);
            Console.Error.WriteLine("LocalTune konnte nicht gestartet werden: " + ex.Message);
            return 1;
        }
    }

    public static AppBuilder BuildAvaloniaApp() => AppBuilder.Configure<App>()
        .UsePlatformDetect()
        .With(new X11PlatformOptions { WmClass = "LocalTune" })
        .LogToTrace();
}
