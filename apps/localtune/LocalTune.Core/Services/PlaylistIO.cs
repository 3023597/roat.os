using System.Text;

namespace LocalTune.Core.Services;

public sealed class ParsedPlaylist
{
    public string Name { get; set; } = "";
    /// <summary>Alle Einträge als vollständige Pfade, in Dateireihenfolge.</summary>
    public List<string> Entries { get; } = new();
    /// <summary>Einträge, deren Datei nicht existiert.</summary>
    public List<string> Missing { get; } = new();
    /// <summary>Titel/Künstler je Eintrag (gleiche Reihenfolge wie <see cref="Entries"/>); nur bei iTunes-Exporten gefüllt, sonst null-Einträge.</summary>
    public List<(string? Title, string? Artist)> Info { get; } = new();
    /// <summary>Die Datei war ein iTunes-/Musik-App-Export (Tabelle mit Spalte „Ort“).</summary>
    public bool IsItunesExport { get; set; }
}

public static class PlaylistParser
{
    /// <summary>Liest .m3u / .m3u8 / .txt (ein Pfad pro Zeile, # = Kommentar, relative Pfade relativ zur Playlist-Datei).</summary>
    public static ParsedPlaylist Parse(string playlistFile, Func<string, bool>? exists = null)
    {
        var bytes = File.ReadAllBytes(playlistFile);
        bool forceUtf8 = string.Equals(Path.GetExtension(playlistFile), ".m3u8", StringComparison.OrdinalIgnoreCase);
        var text = DecodeSmart(bytes, forceUtf8);
        var baseDir = Path.GetDirectoryName(Path.GetFullPath(playlistFile)) ?? "";
        return ParseText(text, baseDir, Path.GetFileNameWithoutExtension(playlistFile), exists);
    }

    public static ParsedPlaylist ParseText(string text, string baseDir, string name, Func<string, bool>? exists = null)
    {
        exists ??= File.Exists;
        var result = new ParsedPlaylist { Name = name };
        int colPath = -1, colTitle = -1, colArtist = -1;
        bool first = true;
        foreach (var rawLine in text.Split('\n'))
        {
            var line = rawLine.TrimEnd('\r', '\n').Trim('﻿');
            if (first && line.Trim().Length > 0)
            {
                first = false;
                // iTunes-Export („Playlist als Text exportieren“): tabulatorgetrennte Tabelle, Kopfzeile mit Spalte „Ort“
                if (line.Contains('\t'))
                {
                    var head = line.Split('\t');
                    colPath = IndexOfColumn(head, "Ort", "Location");
                    if (colPath >= 0)
                    {
                        colTitle = IndexOfColumn(head, "Titelname", "Name", "Titel", "Title");
                        colArtist = IndexOfColumn(head, "Künstler", "Artist");
                        result.IsItunesExport = true;
                        continue;
                    }
                }
            }

            string? title = null, artist = null;
            if (result.IsItunesExport)
            {
                var cols = line.Split('\t');
                if (colPath >= cols.Length) continue;
                title = colTitle >= 0 && colTitle < cols.Length ? cols[colTitle].Trim() : null;
                artist = colArtist >= 0 && colArtist < cols.Length ? cols[colArtist].Trim() : null;
                line = cols[colPath];
            }
            line = line.Trim().Trim('"').Trim();
            if (line.Length == 0 || line[0] == '#') continue;

            string path = line;
            if (line.StartsWith("file:", StringComparison.OrdinalIgnoreCase))
            {
                try { path = new Uri(line).LocalPath; }
                catch (UriFormatException) { continue; }
            }

            try
            {
                path = Path.IsPathRooted(path) ? Path.GetFullPath(path) : Path.GetFullPath(Path.Combine(baseDir, path));
            }
            catch (Exception)
            {
                continue; // ungültiger Pfad
            }

            result.Entries.Add(path);
            result.Info.Add((string.IsNullOrWhiteSpace(title) ? null : title, string.IsNullOrWhiteSpace(artist) ? null : artist));
            if (!exists(path)) result.Missing.Add(path);
        }
        return result;
    }

    private static int IndexOfColumn(string[] head, params string[] names)
    {
        foreach (var n in names)
            for (int i = 0; i < head.Length; i++)
                if (string.Equals(head[i].Trim(), n, StringComparison.OrdinalIgnoreCase)) return i;
        return -1;
    }

    private static string DecodeSmart(byte[] bytes, bool forceUtf8)
    {
        if (bytes.Length >= 3 && bytes[0] == 0xEF && bytes[1] == 0xBB && bytes[2] == 0xBF)
            return Encoding.UTF8.GetString(bytes, 3, bytes.Length - 3);
        if (bytes.Length >= 2 && bytes[0] == 0xFF && bytes[1] == 0xFE)
            return Encoding.Unicode.GetString(bytes, 2, bytes.Length - 2);
        if (bytes.Length >= 2 && bytes[0] == 0xFE && bytes[1] == 0xFF)
            return Encoding.BigEndianUnicode.GetString(bytes, 2, bytes.Length - 2);
        if (forceUtf8) return Encoding.UTF8.GetString(bytes);
        try
        {
            return new UTF8Encoding(false, true).GetString(bytes);
        }
        catch (DecoderFallbackException)
        {
            Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
            return Encoding.GetEncoding(1252).GetString(bytes);
        }
    }
}

public enum PlaylistFormat { M3u, Txt }

public static class PlaylistExporter
{
    /// <summary>Trennt vorhandene Dateien von fehlenden (fehlende werden beim Export übersprungen).</summary>
    public static (List<string> Existing, int Missing) Split(IEnumerable<string> paths, Func<string, bool>? exists = null)
    {
        exists ??= File.Exists;
        var ok = new List<string>();
        int missing = 0;
        foreach (var p in paths)
        {
            if (string.IsNullOrWhiteSpace(p)) { missing++; continue; }
            if (exists(p)) ok.Add(p); else missing++;
        }
        return (ok, missing);
    }

    public static string Build(string playlistName, IEnumerable<string> paths, PlaylistFormat format, DateTime? now = null)
    {
        var sb = new StringBuilder();
        if (format == PlaylistFormat.M3u)
        {
            sb.Append("#EXTM3U\r\n");
        }
        else
        {
            sb.Append("# ").Append(playlistName).Append(" – exportiert am ")
              .Append((now ?? DateTime.Now).ToString("dd.MM.yyyy", System.Globalization.CultureInfo.InvariantCulture))
              .Append("\r\n");
        }
        foreach (var p in paths)
        {
            if (string.IsNullOrWhiteSpace(p)) continue;
            sb.Append(p).Append("\r\n");
        }
        return sb.ToString();
    }

    /// <summary>Schreibt UTF-8 ohne BOM.</summary>
    public static void Write(string filePath, string playlistName, IEnumerable<string> paths, PlaylistFormat format, DateTime? now = null)
    {
        File.WriteAllText(filePath, Build(playlistName, paths, format, now), new UTF8Encoding(false));
    }
}

/// <summary>
/// Ordnet Playlist-Einträge den Titeln der Bibliothek zu – auch wenn der Pfad nicht mehr stimmt
/// (z. B. iTunes-Liste mit „H:\__MP3\…“, die Musik liegt inzwischen auf dem NAS): erst exakter Pfad,
/// dann gleicher Dateiname mit den meisten übereinstimmenden Ordnern am Pfadende, zuletzt Titel + Künstler.
/// </summary>
public static class PlaylistMatcher
{
    public readonly record struct Match(Models.Track? Track, bool ByName);

    public static Match[] Resolve(IReadOnlyList<Models.Track> library, ParsedPlaylist playlist, Func<string, Models.Track?> byPath)
    {
        var result = new Match[playlist.Entries.Count];
        Dictionary<string, List<Models.Track>>? byFile = null;
        Dictionary<string, List<Models.Track>>? byTitleArtist = null;

        for (int i = 0; i < result.Length; i++)
        {
            var path = playlist.Entries[i];
            var exact = byPath(path);
            if (exact != null) { result[i] = new Match(exact, false); continue; }

            // 1) gleicher Dateiname, bester Pfad-Endabgleich
            byFile ??= BuildIndex(library, t => FileName(t.FilePath));
            var segs = Segments(path);
            if (segs.Length > 0 && byFile.TryGetValue(segs[^1], out var cands))
            {
                var best = PickBest(cands, segs);
                if (best != null) { result[i] = new Match(best, true); continue; }
            }

            // 2) Titel + Künstler (nur wenn eindeutig)
            var (title, artist) = i < playlist.Info.Count ? playlist.Info[i] : (null, null);
            if (title != null && artist != null)
            {
                byTitleArtist ??= BuildIndex(library, t => Norm(t.Title) + "\u0001" + Norm(t.Artist));
                if (byTitleArtist.TryGetValue(Norm(title) + "\u0001" + Norm(artist), out var l) && l.Count == 1)
                    result[i] = new Match(l[0], true);
            }
        }
        return result;
    }

    private static Models.Track? PickBest(List<Models.Track> cands, string[] segs)
    {
        Models.Track? best = null;
        int bestScore = -1;
        bool tie = false;
        foreach (var c in cands)
        {
            int score = CommonTail(Segments(c.FilePath), segs);
            if (score > bestScore) { best = c; bestScore = score; tie = false; }
            else if (score == bestScore) tie = true;
        }
        // Nur der Dateiname stimmt und es gibt mehrere gleich gute Kandidaten: nicht raten.
        return tie && bestScore <= 1 ? null : best;
    }

    private static int CommonTail(string[] a, string[] b)
    {
        int n = 0;
        while (n < a.Length && n < b.Length && string.Equals(a[^(n + 1)], b[^(n + 1)], StringComparison.OrdinalIgnoreCase)) n++;
        return n;
    }

    private static Dictionary<string, List<Models.Track>> BuildIndex(IReadOnlyList<Models.Track> lib, Func<Models.Track, string> key)
    {
        var d = new Dictionary<string, List<Models.Track>>(StringComparer.OrdinalIgnoreCase);
        foreach (var t in lib)
        {
            var k = key(t);
            if (k.Length == 0 || k == "\u0001") continue;
            if (!d.TryGetValue(k, out var l)) d[k] = l = new List<Models.Track>(1);
            l.Add(t);
        }
        return d;
    }

    // Unabhängig vom Betriebssystem: beide Trennzeichen.
    private static string[] Segments(string path) => path.Split(new[] { '\\', '/' }, StringSplitOptions.RemoveEmptyEntries);
    private static string FileName(string path) { var s = Segments(path); return s.Length == 0 ? "" : s[^1]; }
    private static string Norm(string? s) => (s ?? "").Trim().ToLowerInvariant();
}
