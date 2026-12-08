using System.Globalization;
using LocalTune.Core.Models;

namespace LocalTune.Core.Services;

/// <summary>Sortierung der Titelliste (stabil durch Tie-Breaker, kulturabhängiger Textvergleich).</summary>
public static class TrackSorter
{
    public const string PositionKey = "Position";

    private static readonly StringComparer Text = StringComparer.Create(CultureInfo.GetCultureInfo("de-DE"), true);

    public static List<Track> Sort(IEnumerable<Track> source, string key, bool descending)
    {
        var list = new List<Track>(source);
        if (key == PositionKey) return list;
        list.Sort(BuildComparison(key, descending));
        return list;
    }

    public static Comparison<Track> BuildComparison(string key, bool descending)
    {
        Comparison<Track> primary = key switch
        {
            "Title" => (a, b) => Text.Compare(a.Title, b.Title),
            "Artist" => (a, b) => Text.Compare(a.Artist, b.Artist),
            "Album" => (a, b) => Text.Compare(a.Album, b.Album),
            "Genre" => (a, b) => Text.Compare(a.Genre, b.Genre),
            "PlayCount" => (a, b) => a.PlayCount.CompareTo(b.PlayCount),
            "AddedAt" => (a, b) => a.AddedAt.CompareTo(b.AddedAt),
            "IsFavorite" => (a, b) => a.IsFavorite.CompareTo(b.IsFavorite),
            "LastPlayed" => (a, b) => Nullable.Compare(a.LastPlayed, b.LastPlayed),
            "DurationSec" => (a, b) => a.DurationSec.CompareTo(b.DurationSec),
            "FilePath" => (a, b) => Text.Compare(a.FilePath, b.FilePath),
            "FileDate" => (a, b) => Nullable.Compare(a.FileDate, b.FileDate),
            "TrackNumber" => (a, b) => a.TrackNumber.CompareTo(b.TrackNumber),
            _ => (a, b) => Text.Compare(a.Title, b.Title)
        };
        int sign = descending ? -1 : 1;
        return (a, b) =>
        {
            int c = primary(a, b);
            if (c != 0) return c * sign;
            c = Text.Compare(a.Artist, b.Artist);
            if (c != 0) return c;
            c = Text.Compare(a.Album, b.Album);
            if (c != 0) return c;
            c = a.TrackNumber.CompareTo(b.TrackNumber);
            if (c != 0) return c;
            c = Text.Compare(a.Title, b.Title);
            if (c != 0) return c;
            return a.Id.CompareTo(b.Id);
        };
    }
}

/// <summary>Live-Suche über die vorberechneten Suchtexte (Titel, Künstler, Album, Genre, Pfad). Alle Wörter müssen vorkommen.</summary>
public static class TrackSearch
{
    public static string[] Tokenize(string? query)
    {
        if (string.IsNullOrWhiteSpace(query)) return Array.Empty<string>();
        return query.ToLowerInvariant().Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
    }

    public static IReadOnlyList<Track> Filter(IReadOnlyList<Track> source, string? query,
        bool onlyFavorites = false, int minPlayCount = 0)
    {
        var tokens = Tokenize(query);
        if (tokens.Length == 0 && !onlyFavorites && minPlayCount <= 0) return source;

        var result = new List<Track>();
        for (int i = 0; i < source.Count; i++)
        {
            var t = source[i];
            if (onlyFavorites && !t.IsFavorite) continue;
            if (minPlayCount > 0 && t.PlayCount < minPlayCount) continue;
            bool ok = true;
            for (int k = 0; k < tokens.Length; k++)
            {
                if (!t.SearchText.Contains(tokens[k], StringComparison.Ordinal)) { ok = false; break; }
            }
            if (ok) result.Add(t);
        }
        return result;
    }
}

/// <summary>
/// Abspielzähler-Logik:
/// +1 bei >= 50 % der Dauer gespielt (und mind. 5 s), oder beim manuellen Weiterschalten nach > 5 s.
/// Abbruch unter 5 s zählt nicht. Pro Wiedergabe höchstens einmal.
/// </summary>
public sealed class PlayCounter
{
    public const double MinSeconds = 5.0;

    private double _duration;
    private double _played;
    private bool _counted;
    private bool _active;

    public bool IsActive => _active;
    public bool Counted => _counted;
    public double PlayedSeconds => _played;

    public void Start(double durationSec)
    {
        _duration = Math.Max(0, durationSec);
        _played = 0;
        _counted = false;
        _active = true;
    }

    /// <summary>Wird während der Wiedergabe mit der vergangenen Spielzeit aufgerufen. true = jetzt zählen.</summary>
    public bool Advance(double deltaSec)
    {
        if (!_active || _counted || deltaSec <= 0) return false;
        _played += deltaSec;
        if (_duration > 0 && _played >= Math.Max(_duration * 0.5, Math.Min(MinSeconds, _duration)))
        {
            _counted = true;
            return true;
        }
        return false;
    }

    /// <summary>Wiedergabe endet. natural = Titel ist zu Ende gelaufen; sonst manuell übersprungen/gestoppt. true = jetzt zählen.</summary>
    public bool Finish(bool natural)
    {
        if (!_active) return false;
        _active = false;
        if (_counted) return false;
        bool count = natural
            ? _played > MinSeconds || (_duration > 0 && _played >= _duration * 0.5)
            : _played > MinSeconds;
        if (count) _counted = true;
        return count;
    }
}

public enum RepeatMode { Off, One, All }

/// <summary>Wiedergabeliste mit Shuffle und Wiederholen (Aus → Einmal [= aktuellen Titel] → Alle).</summary>
public sealed class PlaybackQueue
{
    private readonly List<Track> _items = new();
    private readonly List<int> _order = new();
    private int _pos = -1;
    private readonly Random _rng;

    public PlaybackQueue(int? seed = null) => _rng = seed.HasValue ? new Random(seed.Value) : new Random();

    public bool Shuffle { get; private set; }
    public RepeatMode Repeat { get; set; } = RepeatMode.Off;
    public int Count => _items.Count;

    public Track? Current => _pos >= 0 && _pos < _order.Count ? _items[_order[_pos]] : null;
    public int CurrentIndex => _pos >= 0 && _pos < _order.Count ? _order[_pos] : -1;

    public void SetQueue(IEnumerable<Track> items, int startIndex, bool shuffle)
    {
        _items.Clear();
        _items.AddRange(items);
        Shuffle = shuffle;
        BuildOrder(startIndex >= 0 && startIndex < _items.Count ? startIndex : -1);
    }

    public void SetShuffle(bool on)
    {
        if (Shuffle == on) return;
        Shuffle = on;
        BuildOrder(CurrentIndex);
    }

    private void BuildOrder(int currentIndex)
    {
        _order.Clear();
        if (_items.Count == 0) { _pos = -1; return; }

        if (!Shuffle)
        {
            for (int i = 0; i < _items.Count; i++) _order.Add(i);
            _pos = currentIndex;
            return;
        }

        var rest = new List<int>(_items.Count);
        for (int i = 0; i < _items.Count; i++) if (i != currentIndex) rest.Add(i);
        for (int i = rest.Count - 1; i > 0; i--)
        {
            int j = _rng.Next(i + 1);
            (rest[i], rest[j]) = (rest[j], rest[i]);
        }
        if (currentIndex >= 0) { _order.Add(currentIndex); _pos = 0; }
        else _pos = -1;
        _order.AddRange(rest);
    }

    /// <summary>Welcher Titel käme als Nächstes? (ohne Zustandsänderung; null = Ende)</summary>
    public Track? PeekNext(bool auto)
    {
        if (_order.Count == 0) return null;
        if (auto && Repeat == RepeatMode.One) return Current;
        int np = _pos + 1;
        if (np >= _order.Count)
        {
            if (Repeat == RepeatMode.All && !Shuffle) np = 0;
            else return null;
        }
        return _items[_order[np]];
    }

    /// <summary>Weiter zum nächsten Titel. auto = automatisch am Titelende. null = Ende der Liste.</summary>
    public Track? Next(bool auto)
    {
        if (_order.Count == 0) return null;
        if (auto && Repeat == RepeatMode.One) return Current;
        int np = _pos + 1;
        if (np >= _order.Count)
        {
            if (Repeat != RepeatMode.All) return null;
            if (Shuffle)
            {
                int last = CurrentIndex;
                BuildOrder(-1);
                if (_order.Count > 1 && _order[0] == last) (_order[0], _order[1]) = (_order[1], _order[0]);
                _pos = 0;
                return Current;
            }
            np = 0;
        }
        _pos = np;
        return Current;
    }

    public Track? Previous()
    {
        if (_order.Count == 0) return null;
        if (_pos > 0) _pos--;
        else if (Repeat == RepeatMode.All) _pos = _order.Count - 1;
        return Current;
    }

    /// <summary>Titel direkt hinter dem aktuellen einfügen.</summary>
    public void InsertNext(Track track)
    {
        _items.Add(track);
        int idx = _items.Count - 1;
        int at = Math.Min(_pos + 1, _order.Count);
        _order.Insert(Math.Max(at, 0), idx);
        if (_pos < 0 && _order.Count == 1) _pos = -1;
    }

    public void Clear()
    {
        _items.Clear();
        _order.Clear();
        _pos = -1;
    }
}

public readonly record struct YearEntry(int Year, int Count);

/// <summary>Jahresleiste: welche Jahre kommen in der aktuellen Liste vor, und wo beginnt ein Jahr?</summary>
public static class YearTimeline
{
    /// <summary>Alle Jahre der Liste mit Anzahl, neuestes Jahr zuerst.</summary>
    public static List<YearEntry> Build(IReadOnlyList<Track> tracks)
    {
        var counts = new Dictionary<int, int>();
        for (int i = 0; i < tracks.Count; i++)
        {
            var d = tracks[i].FileDate;
            if (d.HasValue) counts[d.Value.Year] = counts.GetValueOrDefault(d.Value.Year) + 1;
        }
        return counts.OrderByDescending(kv => kv.Key).Select(kv => new YearEntry(kv.Key, kv.Value)).ToList();
    }

    /// <summary>Index des ersten Titels der Liste aus diesem Jahr; -1, wenn keiner vorkommt.</summary>
    public static int FirstIndexOfYear(IReadOnlyList<Track> tracks, int year)
    {
        for (int i = 0; i < tracks.Count; i++)
            if (tracks[i].FileDate?.Year == year) return i;
        return -1;
    }

    /// <summary>Jahr des Titels an dieser Position (null = kein Datum bekannt oder Position ungültig).</summary>
    public static int? YearAt(IReadOnlyList<Track> tracks, int index) =>
        index >= 0 && index < tracks.Count ? tracks[index].FileDate?.Year : null;

    /// <summary>Wie viele Titel haben noch kein Datum (Hinweis „Änderungen prüfen“)?</summary>
    public static int CountWithoutDate(IReadOnlyList<Track> tracks)
    {
        int n = 0;
        for (int i = 0; i < tracks.Count; i++) if (!tracks[i].FileDate.HasValue) n++;
        return n;
    }
}
