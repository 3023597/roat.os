using RoatSidebar.Core;

namespace RoatSidebar.Tests;

public class WeatherFeedTests
{
    private static readonly DateTimeOffset Jetzt = new(2026, 12, 7, 20, 32, 0, TimeSpan.Zero);

    [Fact]
    public void LiestBeispielAusDerDokumentation()
    {
        var json = """[{"name":"Musterstadt Nord","temp":4.0,"icon":"cloud","wind":12,"windDirection":"NW","updated":"2026-12-07T20:30:00Z"}]""";
        var e = Assert.Single(WeatherFeed.Parse(json, Jetzt));
        Assert.Equal(4.0, e.Temp);
        Assert.Equal(WeatherKind.Cloudy, e.Kind);
        Assert.Equal("NW", e.WindDirection);
        Assert.False(e.IsStale(Jetzt));
    }

    [Fact]
    public void VeraltetUndUnplausibelWirdNichtAngezeigt()
    {
        var json = """{"locations":[{"name":"A","temp":"999","updated":"2026-12-07T20:00:00Z"}]}""";
        var e = Assert.Single(WeatherFeed.Parse(json, Jetzt));
        Assert.Null(e.Temp);
        Assert.True(e.IsStale(Jetzt));
    }

    [Theory]
    [InlineData("partly-cloudy-night", WeatherKind.Partly)]
    [InlineData("Regenschauer", WeatherKind.Rain)]
    [InlineData("Gewitter", WeatherKind.Thunder)]
    [InlineData("Schneeregen", WeatherKind.Sleet)]
    [InlineData("klar", WeatherKind.Clear)]
    public void SymbolZuordnung(string icon, WeatherKind kind) => Assert.Equal(kind, WeatherFeed.Classify(icon));

    [Fact]
    public void NamenVergleichTolerant() =>
        Assert.Equal(WeatherFeed.NormalizeName("Musterstadt  Nord"), WeatherFeed.NormalizeName("musterstadt-nord"));

    [Fact]
    public void ZahlenAlsTextMitKomma()
    {
        var e = Assert.Single(WeatherFeed.Parse("""[{"name":"A","temp":"4,3","windDirection":315,"updated":"2026-12-07T20:31:00Z"}]""", Jetzt));
        Assert.Equal(4.3, e.Temp!.Value, 3);
        Assert.Equal("NW", e.WindDirection);
    }
}

public class SensorTests
{
    [Fact]
    public void CpuZeiten()
    {
        var (busy, total) = ProcParse.CpuTimes("cpu  100 0 100 700 100 0 0 0 0 0\ncpu0 1 2 3 4\n");
        Assert.Equal(1000UL, total);
        Assert.Equal(200UL, busy);
    }

    [Fact]
    public void Arbeitsspeicher()
    {
        var (used, total) = ProcParse.Memory("MemTotal:       32768000 kB\nMemFree:  1000 kB\nMemAvailable:   16384000 kB\n");
        Assert.Equal(32768000L * 1024, total);
        Assert.Equal(16384000L * 1024, used);
    }

    [Fact]
    public void NetzOhneLoopback()
    {
        var text = "Inter-|   Receive\n face |bytes\n    lo: 500 1 0 0 0 0 0 0 500 1 0 0 0 0 0 0\n  eno1: 1000 10 0 0 0 0 0 0 2000 20 0 0 0 0 0 0\n";
        Assert.Equal((1000UL, 2000UL), ProcParse.NetBytes(text));
    }

    [Fact]
    public void Lautstaerke()
    {
        Assert.Equal((0.45, true), ProcParse.WpctlVolume("Volume: 0.45 [MUTED]\n"));
        Assert.Null(ProcParse.WpctlVolume("Fehler"));
    }
}

public class ConfigTests
{
    [Fact]
    public void KaputteWerteWerdenKorrigiert()
    {
        var c = new SidebarConfig { SidebarWidth = 5000, AccentHex = "rot", DockMode = "x", WeatherLocations = new() { "a", "b", "c", "d", "e" } };
        c.Normalize();
        Assert.Equal(420, c.SidebarWidth);
        Assert.Equal("#35C9CE", c.AccentHex);
        Assert.Equal("AppBar", c.DockMode);
        Assert.Equal(4, c.WeatherLocations.Count);
        Assert.Equal(10, c.Widgets.Count);
    }

    [Fact]
    public void SpeichernUndLaden()
    {
        var p = Path.Combine(Path.GetTempPath(), $"sb-{Guid.NewGuid():N}.json");
        new SidebarConfig { SidebarWidth = 300, WeatherLocations = new() { "Ort" } }.Save(p);
        var c = SidebarConfig.Load(p);
        Assert.Equal(300, c.SidebarWidth);
        Assert.Equal("Ort", Assert.Single(c.WeatherLocations));
        File.Delete(p);
    }
}
