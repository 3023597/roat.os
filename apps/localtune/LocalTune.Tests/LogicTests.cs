using System.Diagnostics;
using LocalTune.Core.Data;
using LocalTune.Core.Models;
using LocalTune.Core.Services;
using Xunit.Abstractions;

namespace LocalTune.Tests;

public class SortTests
{
    [Fact]
    public void Sort_ByTitle_UsesGermanCulture()
    {
        var list = new[] { Tracks.Make(1, "Zebra"), Tracks.Make(2, "Äpfel"), Tracks.Make(3, "Apfel"), Tracks.Make(4, "Öl") };
        var sorted = TrackSorter.Sort(list, "Title", false).Select(t => t.Title).ToArray();
        Assert.Equal(new[] { "Apfel", "Äpfel", "Öl", "Zebra" }, sorted);
    }

    [Fact]
    public void Sort_Descending_ReversesPrimaryKey()
    {
        var list = new[] { Tracks.Make(1, plays: 3), Tracks.Make(2, plays: 10), Tracks.Make(3, plays: 1) };
        var sorted = TrackSorter.Sort(list, "PlayCount", true).Select(t => t.PlayCount).ToArray();
        Assert.Equal(new[] { 10, 3, 1 }, sorted);
    }

    [Fact]
    public void Sort_IsDeterministic_ForEqualKeys()
    {
        var list = Enumerable.Range(1, 40).Select(i => Tracks.Make(i, artist: "Gleich", album: "Gleich", title: "Gleich")).ToList();
        var a = TrackSorter.Sort(list, "Artist", false).Select(t => t.Id).ToArray();
        list.Reverse();
        var b = TrackSorter.Sort(list, "Artist", false).Select(t => t.Id).ToArray();
        Assert.Equal(a, b);
    }

    [Fact]
    public void Sort_LastPlayed_NullsFirstAscending()
    {
        var a = Tracks.Make(1); a.LastPlayed = null;
        var b = Tracks.Make(2); b.LastPlayed = new DateTime(2026, 1, 1);
        var c = Tracks.Make(3); c.LastPlayed = new DateTime(2025, 1, 1);
        var ids = TrackSorter.Sort(new[] { b, a, c }, "LastPlayed", false).Select(t => t.Id).ToArray();
        Assert.Equal(new long[] { 1, 3, 2 }, ids);
    }

    [Fact]
    public void Sort_PositionKey_KeepsOriginalOrder()
    {
        var list = new[] { Tracks.Make(3), Tracks.Make(1), Tracks.Make(2) };
        Assert.Equal(new long[] { 3, 1, 2 }, TrackSorter.Sort(list, TrackSorter.PositionKey, false).Select(t => t.Id).ToArray());
    }
}

public class SearchTests
{
    private static List<Track> Library() => new()
    {
        Tracks.Make(1, "Bohemian Rhapsody", "Queen", "A Night at the Opera", "Rock"),
        Tracks.Make(2, "Under Pressure", "Queen", "Hot Space", "Rock"),
        Tracks.Make(3, "Thriller", "Michael Jackson", "Thriller", "Pop", plays: 120, fav: true),
        Tracks.Make(4, "Über den Wolken", "Reinhard Mey", "Wie vor Jahr und Tag", "Folk", plays: 5),
    };

    [Fact]
    public void EmptyQuery_ReturnsEverything()
    {
        var lib = Library();
        Assert.Equal(4, TrackSearch.Filter(lib, "").Count);
        Assert.Equal(4, TrackSearch.Filter(lib, "   ").Count);
        Assert.Equal(4, TrackSearch.Filter(lib, null).Count);
    }

    [Fact]
    public void SingleWord_MatchesAnyField_CaseInsensitive()
    {
        var lib = Library();
        Assert.Equal(2, TrackSearch.Filter(lib, "QUEEN").Count);
        Assert.Single(TrackSearch.Filter(lib, "opera"));
        Assert.Single(TrackSearch.Filter(lib, "folk"));
    }

    [Fact]
    public void MultipleWords_AreAnded()
    {
        var lib = Library();
        Assert.Single(TrackSearch.Filter(lib, "queen pressure"));
        Assert.Empty(TrackSearch.Filter(lib, "queen thriller"));
    }

    [Fact]
    public void Umlauts_AreFound()
    {
        Assert.Single(TrackSearch.Filter(Library(), "über"));
    }

    [Fact]
    public void FavoriteAndPopularFilters_Combine()
    {
        var lib = Library();
        Assert.Single(TrackSearch.Filter(lib, "", onlyFavorites: true));
        Assert.Single(TrackSearch.Filter(lib, "", minPlayCount: 100));
        Assert.Empty(TrackSearch.Filter(lib, "queen", onlyFavorites: true));
    }

    [Fact]
    public void PathIsSearchable()
    {
        Assert.NotEmpty(TrackSearch.Filter(Library(), "artist1"));
    }
}

public class QueueTests
{
    private static List<Track> Items(int n) => Enumerable.Range(1, n).Select(i => Tracks.Make(i)).ToList();

    [Fact]
    public void Sequential_NextAndPrevious()
    {
        var q = new PlaybackQueue(1);
        q.SetQueue(Items(3), 0, false);
        Assert.Equal(1, q.Current!.Id);
        Assert.Equal(2, q.Next(false)!.Id);
        Assert.Equal(3, q.Next(false)!.Id);
        Assert.Null(q.Next(true));          // Ende, Wiederholen aus
        Assert.Equal(2, q.Previous()!.Id);
    }

    [Fact]
    public void RepeatAll_WrapsAround()
    {
        var q = new PlaybackQueue(1) { Repeat = RepeatMode.All };
        q.SetQueue(Items(2), 1, false);
        Assert.Equal(1, q.Next(true)!.Id);
    }

    [Fact]
    public void RepeatOne_RepeatsOnAutoAdvance_ButManualNextMoves()
    {
        var q = new PlaybackQueue(1) { Repeat = RepeatMode.One };
        q.SetQueue(Items(3), 0, false);
        Assert.Equal(1, q.Next(true)!.Id);
        Assert.Equal(2, q.Next(false)!.Id);
    }

    [Fact]
    public void Shuffle_VisitsEveryTrackOnce_AndStartsWithCurrent()
    {
        var q = new PlaybackQueue(7);
        q.SetQueue(Items(30), 5, true);
        Assert.Equal(6, q.Current!.Id);
        var seen = new HashSet<long> { q.Current.Id };
        for (int i = 0; i < 29; i++) Assert.True(seen.Add(q.Next(false)!.Id));
        Assert.Equal(30, seen.Count);
    }

    [Fact]
    public void InsertNext_PlaysNextWithoutLosingCurrent()
    {
        var q = new PlaybackQueue(1);
        q.SetQueue(Items(3), 0, false);
        var extra = Tracks.Make(99);
        q.InsertNext(extra);
        Assert.Equal(1, q.Current!.Id);
        Assert.Equal(99, q.Next(false)!.Id);
    }

    [Fact]
    public void PeekNext_DoesNotMove()
    {
        var q = new PlaybackQueue(1);
        q.SetQueue(Items(3), 0, false);
        Assert.Equal(2, q.PeekNext(true)!.Id);
        Assert.Equal(1, q.Current!.Id);
    }

    [Fact]
    public void ToggleShuffle_KeepsCurrentTrack()
    {
        var q = new PlaybackQueue(3);
        q.SetQueue(Items(10), 4, false);
        q.SetShuffle(true);
        Assert.Equal(5, q.Current!.Id);
        q.SetShuffle(false);
        Assert.Equal(5, q.Current!.Id);
        Assert.Equal(6, q.Next(false)!.Id);
    }
}

/// <summary>Performance-Vorgaben aus der Spezifikation: 100.000 Titel – Start unter 4 s, Suche unter 100 ms.</summary>
public class PerformanceTests
{
    private readonly ITestOutputHelper _out;
    public PerformanceTests(ITestOutputHelper output) => _out = output;

    [Fact]
    public void Library_100k_LoadsUnder4Seconds_AndSearchUnder100ms()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir, "perf.db");
        DummyDataGenerator.Generate(db, 100_000);
        var repo = new TrackRepository(db);
        Assert.Equal(100_000, repo.Count());

        var sw = Stopwatch.StartNew();
        var all = repo.LoadAll();
        var sorted = TrackSorter.Sort(all, "Artist", false);
        sw.Stop();
        _out.WriteLine($"Laden + Sortieren (100k): {sw.ElapsedMilliseconds} ms");
        Assert.Equal(100_000, sorted.Count);
        Assert.True(sw.ElapsedMilliseconds < 4000, $"Laden dauerte {sw.ElapsedMilliseconds} ms");

        // Suche: mehrere Anfragen, Median zählt (erster Lauf = JIT-Aufwärmen)
        var times = new List<double>();
        foreach (var q in new[] { "rock", "artist 12", "titel 0999", "zzzz", "album 7 pop", "a" })
        {
            var s = Stopwatch.StartNew();
            var res = TrackSearch.Filter(sorted, q);
            s.Stop();
            times.Add(s.Elapsed.TotalMilliseconds);
            _out.WriteLine($"Suche '{q}': {res.Count} Treffer in {s.Elapsed.TotalMilliseconds:0.0} ms");
        }
        Assert.True(times.Max() < 100, $"langsamste Suche: {times.Max():0.0} ms");
    }

    [Fact]
    public void Sorting_100k_ByEveryColumn_IsFast()
    {
        var list = Enumerable.Range(1, 100_000).Select(i => Tracks.Make(i, plays: i % 97)).ToList();
        foreach (var key in new[] { "Title", "Artist", "Album", "Genre", "PlayCount", "AddedAt", "DurationSec", "TrackNumber" })
        {
            var sw = Stopwatch.StartNew();
            TrackSorter.Sort(list, key, false);
            sw.Stop();
            _out.WriteLine($"Sortieren nach {key}: {sw.ElapsedMilliseconds} ms");
            Assert.True(sw.ElapsedMilliseconds < 2500, $"{key}: {sw.ElapsedMilliseconds} ms");
        }
    }
}

public class EqualizerPresetTests
{
    [Fact]
    public void AllPresets_Have10Bands_WithinRange()
    {
        foreach (var name in EqualizerPresets.Names)
        {
            var g = EqualizerPresets.Get(name);
            Assert.Equal(EqualizerPresets.Bands, g.Length);
            Assert.All(g, v => Assert.InRange(v, -EqualizerPresets.MaxGainDb, EqualizerPresets.MaxGainDb));
        }
    }

    [Fact]
    public void Flat_IsAllZero_AndHasNoPreamp()
    {
        var g = EqualizerPresets.Get("Flat");
        Assert.All(g, v => Assert.Equal(0, v));
        Assert.Equal(0, EqualizerPresets.PreampDb(g));
    }

    [Fact]
    public void Match_FindsPreset_OrCustom()
    {
        Assert.Equal("Bass", EqualizerPresets.Match(EqualizerPresets.Get("Bass")));
        var g = EqualizerPresets.Get("Bass");
        g[3] += 1;
        Assert.Equal(EqualizerPresets.CustomName, EqualizerPresets.Match(g));
    }

    [Fact]
    public void Sanitize_ClampsAndPads()
    {
        var g = EqualizerPresets.Sanitize(new double[] { 50, -50, double.NaN });
        Assert.Equal(10, g.Length);
        Assert.Equal(12, g[0]);
        Assert.Equal(-12, g[1]);
        Assert.Equal(0, g[2]);
        Assert.Equal(10, EqualizerPresets.Sanitize(null).Length);
    }

    [Fact]
    public void Preamp_ReducesLevel_WhenBoosting()
    {
        Assert.True(EqualizerPresets.PreampDb(EqualizerPresets.Get("Bass")) < 0);
        Assert.Equal(0, EqualizerPresets.PreampDb(new double[] { -3, -3 }));
    }

    [Fact]
    public void UnknownPreset_GivesFlat() =>
        Assert.All(EqualizerPresets.Get("gibt es nicht"), v => Assert.Equal(0, v));
}

public class AudioDspTests
{
    private static float[] Sine(double freq, int count, int channels = 1, double amp = 0.1)
    {
        var buf = new float[count * channels];
        for (int i = 0; i < count; i++)
            for (int c = 0; c < channels; c++)
                buf[i * channels + c] = (float)(amp * Math.Sin(2 * Math.PI * freq * i / 44100.0));
        return buf;
    }

    private static double RmsDb(float[] buf, int from, double amp)
    {
        double sum = 0;
        for (int i = from; i < buf.Length; i++) sum += buf[i] * buf[i];
        double rms = Math.Sqrt(sum / (buf.Length - from));
        return 20 * Math.Log10(rms / (amp / Math.Sqrt(2)));
    }

    [Theory]
    [InlineData(1000, 6)]
    [InlineData(125, -8)]
    [InlineData(8000, 10)]
    public void Equalizer_AppliesBandGain_AtCenterFrequency(double freq, double gainDb)
    {
        var eq = new GraphicEqualizer(44100, 1);
        var gains = new double[EqualizerPresets.Bands];
        gains[Array.IndexOf(EqualizerPresets.Frequencies, freq)] = gainDb;
        eq.SetGains(gains);
        var buf = Sine(freq, 44100);
        eq.Process(buf, 0, buf.Length);
        Assert.Equal(gainDb + EqualizerPresets.PreampDb(gains), RmsDb(buf, 20000, 0.1), 0.2);
    }

    [Fact]
    public void Equalizer_Flat_LeavesSamplesUntouched()
    {
        var eq = new GraphicEqualizer(44100, 2);
        eq.SetGains(new double[EqualizerPresets.Bands]);
        var buf = Sine(440, 1000, 2);
        var copy = (float[])buf.Clone();
        eq.Process(buf, 0, buf.Length);
        Assert.Equal(copy, buf);
        Assert.True(eq.IsFlat);
    }

    [Fact]
    public void Equalizer_Stereo_ProcessesChannelsIndependently()
    {
        var eq = new GraphicEqualizer(44100, 2);
        var gains = new double[EqualizerPresets.Bands];
        gains[5] = 6;
        eq.SetGains(gains);
        var buf = new float[2 * 44100];
        for (int i = 0; i < 44100; i++) buf[2 * i] = (float)(0.1 * Math.Sin(2 * Math.PI * 1000 * i / 44100.0)); // rechts bleibt still
        eq.Process(buf, 0, buf.Length);
        for (int i = 20000; i < 44100; i++) Assert.Equal(0f, buf[2 * i + 1]);
    }

    [Fact]
    public void SoftLimit_NeverExceedsOne_AndKeepsQuietSignals()
    {
        Assert.Equal(0.5f, GraphicEqualizer.SoftLimit(0.5f));
        Assert.True(GraphicEqualizer.SoftLimit(5f) <= 1f);
        Assert.True(GraphicEqualizer.SoftLimit(-5f) >= -1f);
    }

    [Fact]
    public void Spectrum_PeaksInTheBandOfTheSine()
    {
        var an = new SpectrumAnalyzer();
        long n = 0;
        for (int c = 0; c < 20; c++)
        {
            var chunk = new float[2 * 4410];
            for (int i = 0; i < 4410; i++, n++)
                chunk[2 * i] = chunk[2 * i + 1] = (float)(0.3 * Math.Sin(2 * Math.PI * 1000 * n / 44100.0));
            an.Push(chunk, 0, chunk.Length, 2, 44100);
        }
        var levels = new float[24];
        Assert.True(an.GetLevels(levels));
        int best = Array.IndexOf(levels, levels.Max());
        double f0 = 40 * Math.Pow(16000.0 / 40, best / 24.0), f1 = 40 * Math.Pow(16000.0 / 40, (best + 1) / 24.0);
        Assert.InRange(1000, f0 - 1, f1 + 1);
        Assert.True(levels[best] > 0.5f);
        Assert.True(levels[2] < 0.05f); // tiefe Bänder bleiben still
    }

    [Fact]
    public void Spectrum_WithoutAudio_IsInactiveAndZero()
    {
        var an = new SpectrumAnalyzer();
        var levels = new float[8];
        Assert.False(an.GetLevels(levels));
        Assert.All(levels, v => Assert.Equal(0f, v));
    }

    [Fact]
    public void BarSmoother_RisesInstantly_FallsGradually_AndSettles()
    {
        var sm = new BarSmoother(2);
        sm.Update(new float[] { 1f, 0.4f }, 0.033);
        Assert.Equal(1f, sm.Values[0]);
        sm.Update(new float[2], 0.1);
        Assert.InRange(sm.Values[0], 0.5f, 0.99f);   // fällt, aber nicht sofort
        Assert.Equal(1f, sm.Peaks[0]);               // Spitze wird gehalten
        for (int i = 0; i < 200; i++) sm.Update(new float[2], 0.033);
        Assert.True(sm.IsSettled);
    }
}

public class PathDisplayTests
{
    [Theory]
    [InlineData(@"C:\Musik\Rock\Band\Album", @"...\Band\Album")]
    [InlineData(@"\\nas\musik\Rock\Band\Album", @"...\Band\Album")]
    [InlineData(@"C:\Musik\Band\Album", @"...\Band\Album")]
    [InlineData(@"C:\Band\Album", @"...\Band\Album")]
    [InlineData(@"C:\Musik", @"C:\Musik")]
    [InlineData(@"\\nas\musik", @"\\nas\musik")]
    [InlineData(@"C:\", @"C:\")]
    [InlineData("", "")]
    public void ShortFolder_KeepsLastTwoFolders(string dir, string expected)
        => Assert.Equal(expected, PathDisplay.ShortFolder(dir));

    [Fact]
    public void ShortFolder_Null_IsEmpty() => Assert.Equal("", PathDisplay.ShortFolder(null));

    [Fact]
    public void ShortFolder_KeepOne_ShowsOnlyLastFolder()
        => Assert.Equal(@"...\Album", PathDisplay.ShortFolder(@"C:\Musik\Band\Album", 1));

    [Fact]
    public void Track_ShowsShortAndFullFolder()
    {
        var t = new Track { FilePath = @"D:\Musik\Rock\Band\Album\01 - Lied.mp3" };
        Assert.Equal(@"D:\Musik\Rock\Band\Album", t.FolderPath);
        Assert.Equal(@"...\Band\Album", t.FolderShort);
    }
}

public class YearTimelineTests
{
    private static Track T(int id, DateTime? created, DateTime? modified)
    {
        var t = Tracks.Make(id);
        t.FileCreated = created;
        t.FileModified = modified;
        return t;
    }

    [Fact]
    public void FileDate_IsTheOlderOfCreatedAndModified()
    {
        var t = T(1, new DateTime(2021, 3, 1), new DateTime(2007, 5, 2));
        Assert.Equal(new DateTime(2007, 5, 2), t.FileDate);
        Assert.Equal("02.05.2007", t.DateText);
    }

    [Fact]
    public void FileDate_IgnoresImplausibleValues_AndIsNullWithoutAny()
    {
        Assert.Equal(2010, T(1, new DateTime(1601, 1, 1), new DateTime(2010, 1, 1)).FileDate!.Value.Year);
        Assert.Null(T(2, null, null).FileDate);
        Assert.Equal("", T(2, null, null).DateText);
        Assert.Null(T(3, DateTime.Now.AddYears(5), null).FileDate);   // Zukunft = unbrauchbar
        Assert.Null(FileDates.FromUtc(new DateTime(1601, 1, 1)));      // „unbekannt“ aus dem Dateisystem
    }

    [Fact]
    public void Build_ListsYearsNewestFirst_WithCounts()
    {
        var list = new[]
        {
            T(1, null, new DateTime(2007, 1, 1)), T(2, null, new DateTime(2019, 6, 1)),
            T(3, null, new DateTime(2007, 12, 1)), T(4, null, null)
        };
        var years = YearTimeline.Build(list);
        Assert.Equal(new[] { 2019, 2007 }, years.Select(y => y.Year).ToArray());
        Assert.Equal(new[] { 1, 2 }, years.Select(y => y.Count).ToArray());
        Assert.Equal(1, YearTimeline.CountWithoutDate(list));
    }

    [Fact]
    public void FirstIndexOfYear_And_YearAt_WorkOnTheCurrentOrder()
    {
        var list = new[]
        {
            T(1, null, new DateTime(2019, 6, 1)), T(2, null, new DateTime(2019, 2, 1)),
            T(3, null, new DateTime(2007, 12, 1)), T(4, null, new DateTime(2007, 1, 1))
        };
        Assert.Equal(0, YearTimeline.FirstIndexOfYear(list, 2019));
        Assert.Equal(2, YearTimeline.FirstIndexOfYear(list, 2007));
        Assert.Equal(-1, YearTimeline.FirstIndexOfYear(list, 1999));
        Assert.Equal(2007, YearTimeline.YearAt(list, 3));
        Assert.Null(YearTimeline.YearAt(list, 99));
    }

    [Fact]
    public void Sort_ByFileDate_PutsUndatedFirstAscending_AndNewestFirstDescending()
    {
        var list = new[]
        {
            T(1, null, new DateTime(2019, 6, 1)), T(2, null, null), T(3, null, new DateTime(2007, 1, 1))
        };
        Assert.Equal(new long[] { 2, 3, 1 }, TrackSorter.Sort(list, "FileDate", false).Select(t => t.Id).ToArray());
        Assert.Equal(new long[] { 1, 3, 2 }, TrackSorter.Sort(list, "FileDate", true).Select(t => t.Id).ToArray());
    }
}
