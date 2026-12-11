using System.Text.Json;
using System.Text.Json.Serialization;

namespace RoatSidebar.Core;

/// <summary>Einstellungen (~/.config/RoatSidebar/config.json) – an die Windows-Fassung angelehnt, ohne Geheimnisse.</summary>
public sealed class SidebarConfig
{
    public int Version { get; set; } = 3;
    public string AccentHex { get; set; } = "#35C9CE";
    public double SidebarWidth { get; set; } = 260;
    public double TileGap { get; set; } = 8;
    /// <summary>„AppBar“ = Platz am Rand reservieren (Fenster maximieren daneben), „Schwebend“ = unter den Fenstern.</summary>
    public string DockMode { get; set; } = "AppBar";
    public string Edge { get; set; } = "Right";
    /// <summary>Bildschirm der Sidebar: leer = Hauptbildschirm, sonst „BreitexHöhe@X,Y“ (physische Pixel).</summary>
    public string Monitor { get; set; } = "";
    public bool Autostart { get; set; }
    public List<WidgetConfig> Widgets { get; set; } = DefaultWidgets();
    public List<string> WeatherLocations { get; set; } = new();
    public List<string> QuickLaunch { get; set; } = new()
        { "org.kde.dolphin.desktop", "com.brave.Browser.desktop", "steam.desktop", "roat-localtune.desktop", "roat-wetter.desktop" };

    public static List<WidgetConfig> DefaultWidgets() => new[] { "weather", "clock", "cpu", "gpu", "ram", "network", "power", "calendar", "audio", "quicklaunch" }
        .Select(id => new WidgetConfig { Id = id, Visible = true }).ToList();

    [JsonIgnore] public static string Directory => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "RoatSidebar");
    [JsonIgnore] public static string FilePath => Path.Combine(Directory, "config.json");

    private static readonly JsonSerializerOptions Options = new() { WriteIndented = true, PropertyNamingPolicy = JsonNamingPolicy.CamelCase, PropertyNameCaseInsensitive = true };

    public static SidebarConfig Load(string? path = null)
    {
        path ??= FilePath;
        try
        {
            if (File.Exists(path))
            {
                var c = JsonSerializer.Deserialize<SidebarConfig>(File.ReadAllText(path), Options) ?? new SidebarConfig();
                c.Normalize();
                return c;
            }
        }
        catch (Exception)
        {
            try { File.Copy(path, path + $".broken-{DateTime.Now:yyyyMMdd-HHmmss}.json", true); } catch (Exception) { }
        }
        return new SidebarConfig();
    }

    public void Normalize()
    {
        SidebarWidth = Math.Clamp(SidebarWidth, 200, 420);
        TileGap = Math.Clamp(TileGap, 0, 24);
        if (!System.Text.RegularExpressions.Regex.IsMatch(AccentHex ?? "", "^#[0-9A-Fa-f]{6}$")) AccentHex = "#35C9CE";
        if (DockMode != "AppBar" && DockMode != "Schwebend") DockMode = "AppBar";
        if (Edge != "Left" && Edge != "Right") Edge = "Right";
        Monitor = (Monitor ?? "").Trim();
        var known = DefaultWidgets().Select(w => w.Id).ToHashSet();
        Widgets = Widgets.Where(w => known.Contains(w.Id)).GroupBy(w => w.Id).Select(g => g.First()).ToList();
        foreach (var w in DefaultWidgets()) if (Widgets.All(x => x.Id != w.Id)) Widgets.Add(new WidgetConfig { Id = w.Id, Visible = false });
        WeatherLocations = WeatherLocations.Where(s => !string.IsNullOrWhiteSpace(s)).Take(4).ToList();
    }

    public void Save(string? path = null)
    {
        path ??= FilePath;
        System.IO.Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var tmp = path + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(this, Options));
        File.Move(tmp, path, true);
    }
}

public sealed class WidgetConfig
{
    public string Id { get; set; } = "";
    public bool Visible { get; set; } = true;
}
