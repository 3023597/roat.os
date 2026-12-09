using System.Collections.Concurrent;
using System.Text.Json;
using LocalTune.Core.Data;
using LocalTune.Core.Models;
using Microsoft.Data.Sqlite;

namespace LocalTune.Core.Services;

/// <summary>Serielle Hintergrund-Schreibwarteschlange für kleine DB-Updates (Favorit, Zähler …): die UI blockiert nie.</summary>
public sealed class DbWriter : IDisposable
{
    private readonly BlockingCollection<Action> _queue = new();
    private readonly Thread _thread;

    public event Action<Exception>? Error;

    public DbWriter()
    {
        _thread = new Thread(Run) { IsBackground = true, Name = "LocalTune.DbWriter" };
        _thread.Start();
    }

    public void Enqueue(Action action)
    {
        try { if (!_queue.IsAddingCompleted) _queue.Add(action); }
        catch (InvalidOperationException) { /* Warteschlange wird gerade beendet */ }
    }

    private void Run()
    {
        foreach (var action in _queue.GetConsumingEnumerable())
        {
            try { action(); }
            catch (Exception ex) { Error?.Invoke(ex); }
        }
    }

    /// <summary>Wartet, bis alle bisher eingereihten Schreibvorgänge erledigt sind.</summary>
    public void Flush(int timeoutMs = 10000)
    {
        using var done = new ManualResetEventSlim(false);
        Enqueue(() => done.Set());
        done.Wait(timeoutMs);
    }

    public void Dispose()
    {
        _queue.CompleteAdding();
        _thread.Join(5000);
    }
}

public sealed class ColumnState
{
    public double Width { get; set; }
    public int DisplayIndex { get; set; }
    public bool Visible { get; set; } = true;
}

/// <summary>UI-Einstellungen, die als JSON im App-Datenordner liegen (Fenster, Spalten, Sortierung, letzte Ansicht).</summary>
public sealed class UiSettings
{
    public double? WindowLeft { get; set; }
    public double? WindowTop { get; set; }
    public double WindowWidth { get; set; } = 1280;
    public double WindowHeight { get; set; } = 800;
    public bool Maximized { get; set; }
    public double SidebarWidth { get; set; } = 240;
    public Dictionary<string, ColumnState> Columns { get; set; } = new();
    public string SortKey { get; set; } = "Artist";
    public bool SortDescending { get; set; }
    public string LastView { get; set; } = "AllTracks";
    public long LastViewId { get; set; }
    public bool EqualizerOn { get; set; } = true;
    public string EqualizerPreset { get; set; } = "Flat";
    public double[] EqualizerGains { get; set; } = new double[10];
    public bool VisualizerOn { get; set; } = true;
}

public sealed class UiSettingsService
{
    private static readonly JsonSerializerOptions Options = new() { WriteIndented = true };
    private readonly string _path;

    public UiSettingsService(string path) => _path = path;

    public static string DefaultFilePath => Path.Combine(AppPaths.DataDirectory, "ui.json");

    public UiSettings Load()
    {
        try
        {
            if (File.Exists(_path))
                return JsonSerializer.Deserialize<UiSettings>(File.ReadAllText(_path)) ?? new UiSettings();
        }
        catch (Exception)
        {
            // kaputte Datei => Standardwerte
        }
        return new UiSettings();
    }

    public void Save(UiSettings settings)
    {
        var dir = Path.GetDirectoryName(_path);
        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
        var tmp = _path + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(settings, Options));
        File.Move(tmp, _path, overwrite: true);
    }
}

/// <summary>Erzeugt Dummy-Titel für Performance-Tests (Beispieldaten).</summary>
public static class DummyDataGenerator
{
    private static readonly string[] Genres =
    {
        "Rock", "Pop", "Hip-Hop", "Electronic", "Jazz", "Klassik", "Metal", "Punk", "Reggae", "Soul",
        "Blues", "Country", "Folk", "Techno", "House", "Ambient", "Soundtrack", "Schlager", "R&B", "Indie"
    };

    public static void Generate(Database db, int count, int seed = 42)
    {
        var rng = new Random(seed);
        var now = DateTime.Now;
        int artists = Math.Max(10, count / 20);

        using var con = db.Open();
        using var tx = con.BeginTransaction();

        long folderId;
        using (var f = con.CreateCommand())
        {
            f.Transaction = tx;
            f.CommandText = "INSERT INTO folders (path) VALUES ($p) ON CONFLICT(path) DO UPDATE SET path = excluded.path RETURNING id";
            f.Parameters.AddWithValue("$p", @"C:\Musik\Dummy");
            folderId = Convert.ToInt64(f.ExecuteScalar());
        }

        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = """
            INSERT OR IGNORE INTO tracks (file_path, title, artist, album, genre, track_number, year, duration_sec,
                                          bit_rate, sample_rate, added_at, last_played, playcount, folder_id)
            VALUES ($path, $title, $artist, $album, $genre, $tn, $year, $dur, 320, 44100, $added, $lp, $pc, $folder)
            RETURNING id
            """;
        var pPath = cmd.Parameters.Add("$path", SqliteType.Text);
        var pTitle = cmd.Parameters.Add("$title", SqliteType.Text);
        var pArtist = cmd.Parameters.Add("$artist", SqliteType.Text);
        var pAlbum = cmd.Parameters.Add("$album", SqliteType.Text);
        var pGenre = cmd.Parameters.Add("$genre", SqliteType.Text);
        var pTn = cmd.Parameters.Add("$tn", SqliteType.Integer);
        var pYear = cmd.Parameters.Add("$year", SqliteType.Integer);
        var pDur = cmd.Parameters.Add("$dur", SqliteType.Integer);
        var pAdded = cmd.Parameters.Add("$added", SqliteType.Text);
        var pLp = cmd.Parameters.Add("$lp", SqliteType.Text);
        var pPc = cmd.Parameters.Add("$pc", SqliteType.Integer);
        var pFolder = cmd.Parameters.Add("$folder", SqliteType.Integer);
        pFolder.Value = folderId;

        using var fav = con.CreateCommand();
        fav.Transaction = tx;
        fav.CommandText = "INSERT OR IGNORE INTO favorites (track_id) VALUES ($id)";
        var pFav = fav.Parameters.Add("$id", SqliteType.Integer);

        for (int i = 0; i < count; i++)
        {
            int a = rng.Next(artists);
            int album = rng.Next(1, 9);
            int tn = rng.Next(1, 15);
            pPath.Value = $@"C:\Musik\Dummy\Künstler {a:00000}\Album {album:00}\{tn:00} - Titel {i:000000}.mp3";
            pTitle.Value = $"Titel {i:000000} {(i % 7 == 0 ? "ÄÖÜ" : "")}".Trim();
            pArtist.Value = $"Künstler {a:00000}";
            pAlbum.Value = $"Album {album:00} von {a:00000}";
            pGenre.Value = Genres[a % Genres.Length];
            pTn.Value = tn;
            pYear.Value = 1970 + rng.Next(55);
            pDur.Value = 90 + rng.Next(420);
            pAdded.Value = DbDate.ToDb(now.AddDays(-rng.Next(1100)).AddMinutes(-rng.Next(1440)));
            int plays = rng.Next(10) < 4 ? 0 : rng.Next(1, 160);
            pPc.Value = plays;
            pLp.Value = plays > 0 ? DbDate.ToDb(now.AddDays(-rng.Next(400))) : DBNull.Value;
            var id = cmd.ExecuteScalar();
            if (id != null && rng.Next(1000) < 12)
            {
                pFav.Value = Convert.ToInt64(id);
                fav.ExecuteNonQuery();
            }
        }
        tx.Commit();
    }
}
