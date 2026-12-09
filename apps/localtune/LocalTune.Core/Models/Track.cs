using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace LocalTune.Core.Models;

/// <summary>Ein Titel der Bibliothek. Wird komplett im Speicher gehalten (100k+ Titel sind unkritisch).</summary>
public sealed class Track : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler? PropertyChanged;

    private bool Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return false;
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
        return true;
    }

    private string _title = "";
    private string _artist = "";
    private string _album = "";
    private string _genre = "";
    private int _trackNumber;
    private int _year;
    private int _playCount;
    private DateTime? _lastPlayed;
    private bool _isFavorite;
    private bool _isMissing;
    private bool _isPlaying;

    public long Id { get; set; }
    public string FilePath { get; set; } = "";
    public string Title { get => _title; set { if (Set(ref _title, value)) { PropertyChangedRaise(nameof(FileName)); } } }
    public string Artist { get => _artist; set => Set(ref _artist, value); }
    public string Album { get => _album; set => Set(ref _album, value); }
    public string Genre { get => _genre; set => Set(ref _genre, value); }
    public int TrackNumber { get => _trackNumber; set { if (Set(ref _trackNumber, value)) PropertyChangedRaise(nameof(TrackNumberText)); } }
    public int Year { get => _year; set => Set(ref _year, value); }
    public int DurationSec { get; set; }
    public int BitRate { get; set; }
    public int SampleRate { get; set; }
    public DateTime AddedAt { get; set; } = DateTime.Now;

    private DateTime? _fileCreated;
    private DateTime? _fileModified;
    /// <summary>Erstelldatum der Datei auf dem Laufwerk (kann nach dem Kopieren das Kopierdatum sein).</summary>
    public DateTime? FileCreated { get => _fileCreated; set { _fileCreated = value; RefreshFileDate(); } }
    /// <summary>Änderungsdatum der Datei (bleibt beim Kopieren meist das ursprüngliche).</summary>
    public DateTime? FileModified { get => _fileModified; set { _fileModified = value; RefreshFileDate(); } }
    /// <summary>Das ältere der beiden Dateidaten – Grundlage für die Jahresleiste. null = noch nicht ermittelt.</summary>
    public DateTime? FileDate { get; private set; }
    public string DateText => FileDate.HasValue ? FileDate.Value.ToString("dd.MM.yyyy", System.Globalization.CultureInfo.InvariantCulture) : "";

    private void RefreshFileDate()
    {
        FileDate = FileDates.Pick(_fileCreated, _fileModified);
        PropertyChangedRaise(nameof(FileDate));
        PropertyChangedRaise(nameof(DateText));
    }
    public long? FolderId { get; set; }
    /// <summary>Datei war beim Import nicht als MP3 lesbar ("Unlesbar").</summary>
    public bool Unreadable { get; set; }

    public DateTime? LastPlayed { get => _lastPlayed; set => Set(ref _lastPlayed, value); }
    public int PlayCount { get => _playCount; set => Set(ref _playCount, value); }
    public bool IsFavorite { get => _isFavorite; set => Set(ref _isFavorite, value); }
    /// <summary>Datei wurde beim Abspielen nicht gefunden (Zeile wird grau).</summary>
    public bool IsMissing { get => _isMissing; set => Set(ref _isMissing, value); }
    public bool IsPlaying { get => _isPlaying; set => Set(ref _isPlaying, value); }

    /// <summary>Vorberechneter Kleinbuchstaben-Suchtext (Titel, Künstler, Album, Genre, Pfad).</summary>
    public string SearchText { get; private set; } = "";

    /// <summary>Kompletter Ordnerpfad der Datei (Anzeige als Tooltip).</summary>
    public string FolderPath => Path.GetDirectoryName(FilePath) ?? "";

    /// <summary>Gekürzter Ordnerpfad für die Tabelle: nur die letzten beiden Ordner, davor "...".</summary>
    public string FolderShort => PathDisplay.ShortFolder(FolderPath);

    public string TrackNumberText => TrackNumber > 0 ? TrackNumber.ToString() : "";
    public string FileName => Path.GetFileName(FilePath);

    public string DurationText
    {
        get
        {
            var ts = TimeSpan.FromSeconds(Math.Max(0, DurationSec));
            return ts.TotalHours >= 1
                ? $"{(int)ts.TotalHours}:{ts.Minutes:00}:{ts.Seconds:00}"
                : $"{ts.Minutes}:{ts.Seconds:00}";
        }
    }

    public void BuildSearchText()
    {
        SearchText = string.Concat(Title, "\n", Artist, "\n", Album, "\n", Genre, "\n", FilePath).ToLowerInvariant();
    }

    private void PropertyChangedRaise(string name) => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));

    public override string ToString() => $"{Artist} - {Title}";
}

public static class PathDisplay
{
    /// <summary>
    /// Kürzt einen Ordnerpfad auf die letzten <paramref name="keep"/> Ordner; alles davor wird durch "..." ersetzt
    /// (z. B. C:\Musik\Rock\Band\Album → ...\Band\Album). Kurze Pfade bleiben unverändert.
    /// </summary>
    public static string ShortFolder(string? dir, int keep = 2)
    {
        if (string.IsNullOrEmpty(dir)) return "";
        var parts = dir.Split(new[] { '\\', '/' }, StringSplitOptions.RemoveEmptyEntries);
        if (keep < 1 || parts.Length <= keep) return dir;
        return "...\\" + string.Join("\\", parts[^keep..]);
    }
}

public static class FileDates
{
    /// <summary>Unsinnige Daten (z. B. 1601/1970 = „unbekannt“, oder in der Zukunft) werden ignoriert.</summary>
    public static bool IsPlausible(DateTime d) => d.Year >= 1980 && d <= DateTime.Now.AddDays(2);

    /// <summary>Das ältere der plausiblen Daten; null, wenn keines brauchbar ist.</summary>
    public static DateTime? Pick(DateTime? created, DateTime? modified)
    {
        bool c = created.HasValue && IsPlausible(created.Value);
        bool m = modified.HasValue && IsPlausible(modified.Value);
        if (c && m) return created!.Value < modified!.Value ? created : modified;
        if (c) return created;
        if (m) return modified;
        return null;
    }

    /// <summary>UTC-Zeit der Verzeichnisliste in Ortszeit umrechnen; unbrauchbare Werte → null.</summary>
    public static DateTime? FromUtc(DateTime utc)
    {
        if (utc.Year < 1980) return null;
        return DateTime.SpecifyKind(utc, DateTimeKind.Utc).ToLocalTime();
    }
}
