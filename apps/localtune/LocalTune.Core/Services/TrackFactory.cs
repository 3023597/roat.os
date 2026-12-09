using System.Text.RegularExpressions;
using LocalTune.Core.Models;

namespace LocalTune.Core.Services;

public static class TrackKeys
{
    /// <summary>Duplikat-Schlüssel "Titel+Künstler+Dauer"; null wenn nicht aussagekräftig.</summary>
    public static string? DupKey(string? title, string? artist, int durationSec)
    {
        if (string.IsNullOrWhiteSpace(title) || string.IsNullOrWhiteSpace(artist) || durationSec <= 0) return null;
        return string.Concat(title.Trim().ToLowerInvariant(), "\u0001", artist.Trim().ToLowerInvariant(), "\u0001", durationSec.ToString());
    }
}

public static class TrackFactory
{
    private static readonly Regex LeadingNumber = new(@"^\s*(\d{1,3})\s*[-._)]\s*", RegexOptions.Compiled);

    public static Track Create(string path, string? root, long? folderId, TagInfo? info)
    {
        var t = new Track
        {
            FilePath = path,
            FolderId = folderId,
            AddedAt = DateTime.Now,
            Unreadable = info == null || !info.AudioValid
        };
        if (info != null)
        {
            t.Title = info.Title;
            t.Artist = info.Artist;
            t.Album = info.Album;
            t.Genre = info.Genre;
            t.TrackNumber = info.TrackNumber;
            t.Year = info.Year;
            t.DurationSec = info.DurationSec;
            t.BitRate = info.BitRate;
            t.SampleRate = info.SampleRate;
        }
        ApplyFallbacks(t, root);
        t.BuildSearchText();
        return t;
    }

    /// <summary>Fehlende Tags aus Dateiname und Ordnerstruktur (Wurzel/Künstler/Album/Datei) ergänzen.</summary>
    public static void ApplyFallbacks(Track t, string? root)
    {
        string name = Path.GetFileNameWithoutExtension(t.FilePath);
        var m = LeadingNumber.Match(name);
        string strippedName = m.Success ? name[m.Length..].Trim() : name.Trim();

        if (string.IsNullOrWhiteSpace(t.Title)) t.Title = strippedName.Length > 0 ? strippedName : name;
        if (t.TrackNumber == 0 && m.Success && int.TryParse(m.Groups[1].Value, out int n)) t.TrackNumber = n;

        if (!string.IsNullOrEmpty(root))
        {
            var parts = RelativeFolders(root, t.FilePath);
            if (string.IsNullOrWhiteSpace(t.Artist))
            {
                if (parts.Length >= 2) t.Artist = parts[^2];
                else if (parts.Length == 1) t.Artist = parts[0];
            }
            if (string.IsNullOrWhiteSpace(t.Album) && parts.Length >= 2) t.Album = parts[^1];
        }
    }

    public static string[] RelativeFolders(string root, string filePath)
    {
        try
        {
            var dir = Path.GetDirectoryName(filePath);
            if (dir == null) return Array.Empty<string>();
            var rel = Path.GetRelativePath(root, dir);
            if (rel == "." || rel.StartsWith("..", StringComparison.Ordinal) || Path.IsPathRooted(rel))
                return Array.Empty<string>();
            return rel.Split(new[] { Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar },
                StringSplitOptions.RemoveEmptyEntries);
        }
        catch (Exception)
        {
            return Array.Empty<string>();
        }
    }
}
