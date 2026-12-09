using System.Globalization;
using System.Text.Json;

namespace RoatSidebar.Core;

public enum WeatherKind { Unknown, Clear, Partly, Cloudy, Fog, Drizzle, Rain, Snow, Sleet, Thunder, Wind }

public sealed record WeatherEntry(string Name, double? Temp, WeatherKind Kind, bool IsDay, double? Wind, string? WindDirection,
    DateTimeOffset? Updated, double? FeelsLike, double? Humidity, string? Description, bool IsTest)
{
    public bool IsStale(DateTimeOffset now) => Updated is not { } u || now - u > TimeSpan.FromMinutes(5);

    public string Symbol => Kind switch
    {
        WeatherKind.Clear => IsDay ? "☀" : "☾",
        WeatherKind.Partly => IsDay ? "⛅" : "☁",
        WeatherKind.Cloudy => "☁",
        WeatherKind.Fog => "🌫",
        WeatherKind.Drizzle => "🌦",
        WeatherKind.Rain => "🌧",
        WeatherKind.Snow => "🌨",
        WeatherKind.Sleet => "🌨",
        WeatherKind.Thunder => "⛈",
        WeatherKind.Wind => "💨",
        _ => "–",
    };

    public string Text => !string.IsNullOrWhiteSpace(Description) ? Description! : Kind switch
    {
        WeatherKind.Clear => IsDay ? "Sonnig" : "Klar",
        WeatherKind.Partly => "Heiter bis wolkig",
        WeatherKind.Cloudy => "Bewölkt",
        WeatherKind.Fog => "Nebel",
        WeatherKind.Drizzle => "Nieselregen",
        WeatherKind.Rain => "Regen",
        WeatherKind.Snow => "Schnee",
        WeatherKind.Sleet => "Schneeregen",
        WeatherKind.Thunder => "Gewitter",
        WeatherKind.Wind => "Windig",
        _ => "",
    };
}

/// <summary>
/// Liest den Wetter-Feed von Roberts Wetter (~/.local/share/RoatSidebar/weather/feed.json) nach den Regeln der
/// Windows-Fassung (docs/WETTER_FEED.md): höchstens 4 Orte, veraltete oder unplausible Werte → „n/v“, nie Ersatzwerte.
/// </summary>
public static class WeatherFeed
{
    public static string FilePath => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "RoatSidebar", "weather", "feed.json");

    public static string NormalizeName(string s) =>
        string.Join(' ', s.Replace('-', ' ').Split(' ', StringSplitOptions.RemoveEmptyEntries)).ToLowerInvariant();

    public static List<WeatherEntry> Read(string? path = null)
    {
        path ??= FilePath;
        for (int versuch = 0; versuch < 3; versuch++)
        {
            try
            {
                var info = new FileInfo(path);
                if (!info.Exists || info.Length > 1_000_000) return new();
                return Parse(File.ReadAllText(path), new DateTimeOffset(info.LastWriteTimeUtc, TimeSpan.Zero));
            }
            catch (IOException) { Thread.Sleep(200); }
            catch (Exception) { return new(); }
        }
        return new();
    }

    public static List<WeatherEntry> Parse(string json, DateTimeOffset fileTime)
    {
        var result = new List<WeatherEntry>();
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        if (root.ValueKind == JsonValueKind.Object && TryGet(root, "locations", out var locs)) root = locs;
        if (root.ValueKind != JsonValueKind.Array) return result;
        foreach (var o in root.EnumerateArray())
        {
            if (o.ValueKind != JsonValueKind.Object) continue;
            var name = Str(o, "name");
            if (string.IsNullOrWhiteSpace(name)) continue;
            double? temp = Num(o, "temp");
            if (temp is < -80 or > 70) temp = null;
            double? wind = Num(o, "wind");
            if (wind is < 0 or > 400) wind = null;
            var icon = Str(o, "icon") ?? "";
            bool isDay = !(icon.Contains("night", StringComparison.OrdinalIgnoreCase) || icon.Contains("nacht", StringComparison.OrdinalIgnoreCase)
                           || icon.Contains("moon", StringComparison.OrdinalIgnoreCase) || icon.Contains("mond", StringComparison.OrdinalIgnoreCase));
            if (TryGet(o, "isDay", out var d) && d.ValueKind is JsonValueKind.True or JsonValueKind.False) isDay = d.GetBoolean();
            DateTimeOffset? updated = DateTimeOffset.TryParse(Str(o, "updated"), CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var u) ? u : fileTime;
            string? dir = TryGet(o, "windDirection", out var wd) ? Direction(wd) : null;
            result.Add(new WeatherEntry(name.Trim(), temp, Classify(icon), isDay, wind, dir, updated, Num(o, "feelsLike"), Num(o, "humidity"),
                Str(o, "description"), string.Equals(Str(o, "source"), "TEST", StringComparison.OrdinalIgnoreCase)));
        }
        return result;
    }

    public static WeatherKind Classify(string icon)
    {
        var s = icon.ToLowerInvariant();
        bool Has(params string[] w) => w.Any(s.Contains);
        if (Has("thunder", "storm", "gewitter")) return WeatherKind.Thunder;
        if (Has("sleet", "hail", "schneeregen", "graupel", "hagel")) return WeatherKind.Sleet;
        if (Has("snow", "schnee")) return WeatherKind.Snow;
        if (Has("drizzle", "niesel")) return WeatherKind.Drizzle;
        if (Has("rain", "shower", "regen", "schauer")) return WeatherKind.Rain;
        if (Has("fog", "mist", "haze", "nebel", "dunst")) return WeatherKind.Fog;
        if (Has("partly", "few", "scattered", "heiter", "wechselnd", "leicht bewölkt")) return WeatherKind.Partly;
        if (Has("cloud", "overcast", "bewölkt", "bedeckt", "wolkig")) return WeatherKind.Cloudy;
        if (Has("wind", "sturm", "böig")) return WeatherKind.Wind;
        if (Has("clear", "sun", "sonnig", "klar", "night", "nacht", "moon", "mond")) return WeatherKind.Clear;
        return WeatherKind.Unknown;
    }

    private static readonly string[] Dirs8 = { "N", "NO", "O", "SO", "S", "SW", "W", "NW" };

    public static string? Direction(JsonElement e)
    {
        double? deg = e.ValueKind == JsonValueKind.Number ? e.GetDouble()
            : double.TryParse(e.GetString()?.Replace(',', '.'), NumberStyles.Float, CultureInfo.InvariantCulture, out var g) ? g : null;
        if (deg is double dg) return Dirs8[(int)Math.Round(((dg % 360) + 360) % 360 / 45.0) % 8];
        var s = (e.GetString() ?? "").Trim().ToUpperInvariant().Replace("E", "O");
        string[] dirs16 = { "N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW" };
        int i = Array.IndexOf(dirs16, s);
        return i < 0 ? null : Dirs8[(int)Math.Round(i / 2.0) % 8];
    }

    private static bool TryGet(JsonElement o, string name, out JsonElement value)
    {
        foreach (var p in o.EnumerateObject())
            if (string.Equals(p.Name, name, StringComparison.OrdinalIgnoreCase)) { value = p.Value; return true; }
        value = default;
        return false;
    }

    private static string? Str(JsonElement o, string name) => TryGet(o, name, out var v) ? v.ValueKind == JsonValueKind.String ? v.GetString() : v.ToString() : null;

    private static double? Num(JsonElement o, string name)
    {
        if (!TryGet(o, name, out var v)) return null;
        if (v.ValueKind == JsonValueKind.Number) return v.GetDouble();
        if (v.ValueKind == JsonValueKind.String && double.TryParse(v.GetString()?.Replace(',', '.'), NumberStyles.Float, CultureInfo.InvariantCulture, out var d)) return d;
        return null;
    }
}
