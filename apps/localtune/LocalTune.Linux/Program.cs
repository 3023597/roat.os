using Avalonia;

namespace LocalTune;

internal static class Program
{
    [STAThread]
    public static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--selbsttest-wiedergabe")
            return Selbsttest.Wiedergabe(args[1]);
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

/// <summary>Prüfung ohne Oberfläche (für die automatischen Tests): Datei dekodieren und über PulseAudio/PipeWire
/// ausgeben, Pause, Sprung und Fortsetzen prüfen.</summary>
internal static class Selbsttest
{
    public static int Wiedergabe(string datei)
    {
        string? fehler = null;
        using var player = new LocalTune.Services.AudioPlayer();
        player.Failed += (_, m) => fehler = m;
        if (!player.Play(datei)) { Console.Error.WriteLine("Start fehlgeschlagen: " + fehler); return 2; }
        Console.WriteLine($"Länge: {player.Duration.TotalSeconds:0.0} s");
        Thread.Sleep(2500);
        var p1 = player.Position;
        player.Pause();
        Thread.Sleep(700);
        var p2 = player.Position;
        Thread.Sleep(700);
        var p3 = player.Position;
        player.Seek(TimeSpan.FromSeconds(6));
        player.Resume();
        Thread.Sleep(1500);
        var p4 = player.Position;
        Console.WriteLine($"Position nach 2,5 s: {p1.TotalSeconds:0.00} | Pause: {p2.TotalSeconds:0.00} → {p3.TotalSeconds:0.00} | nach Sprung auf 6 s: {p4.TotalSeconds:0.00}");
        player.Stop();
        bool ok = fehler == null
                  && p1.TotalSeconds > 1.0
                  && Math.Abs(p3.TotalSeconds - p2.TotalSeconds) < 0.25
                  && p4.TotalSeconds >= 6.5 && p4.TotalSeconds < 9.0;
        Console.WriteLine(ok ? "Wiedergabe-Selbsttest bestanden." : "Wiedergabe-Selbsttest FEHLGESCHLAGEN " + (fehler ?? ""));
        return ok ? 0 : 1;
    }
}
