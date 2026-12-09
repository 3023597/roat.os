using LocalTune.Core.Data;
using LocalTune.Core.Models;

namespace LocalTune.Core.Services;

public sealed record ScanProgress(int Done, int Total, string Phase);

/// <summary>Erstell- und Änderungsdatum einer Datei (Ortszeit), direkt aus der Verzeichnisliste gelesen.</summary>
public readonly record struct FileTimes(DateTime? Created, DateTime? Modified);

public sealed class ScanResult
{
    public List<Track> AddedTracks { get; set; } = new();
    public int TotalFound { get; set; }
    public int AlreadyKnown { get; set; }
    public int Duplicates { get; set; }
    public int Unreadable { get; set; }
    /// <summary>Dateien, die wegen eines (Netzwerk-)Fehlers nicht gelesen werden konnten und NICHT importiert wurden.
    /// Ein späteres „Änderungen prüfen“ versucht sie erneut.</summary>
    public int Failed { get; set; }
    public bool Cancelled { get; set; }
    /// <summary>Alle beim Durchsuchen gefundenen Audiodateien (nur bei ScanFolder gesetzt) – Grundlage für „fehlende Dateien“.</summary>
    public HashSet<string>? FoundFiles { get; set; }
    /// <summary>Datei-Daten aller gefundenen Dateien (nur bei ScanFolder) – damit lassen sich bestehende Titel nachträglich datieren.</summary>
    public Dictionary<string, FileTimes>? TimesByPath { get; set; }
    public List<string> FailedFiles { get; } = new();
    public List<string> UnreadableFiles { get; } = new();
    public List<string> DuplicateFiles { get; } = new();

    public int Added => AddedTracks.Count;
}

/// <summary>
/// Liest Dateien parallel ein (Tags + Dauer), erkennt Duplikate und schreibt das Ergebnis
/// in Blöcken (je eine Transaktion) in die DB. Ein Abbruch oder Absturz verliert so höchstens den
/// laufenden Block; ein erneuter Scan überspringt bereits Gespeichertes (wichtig bei langsamen Netzlaufwerken).
/// Netzlaufwerke werden mit wenigen Threads gelesen, damit die Festplatte nicht zwischen Dateien hin- und herspringt.
/// </summary>
public sealed class LibraryScanner
{
    private readonly TrackRepository _tracks;
    public LibraryScanner(TrackRepository tracks) => _tracks = tracks;

    /// <summary>Anzahl gleichzeitiger Lesezugriffe: Netzlaufwerk/HDD wenige, lokale SSD viele.</summary>
    public static int DegreeOfParallelism(string? pathHint) =>
        StorageInfo.IsNetworkPath(pathHint) ? NetworkParallelism : Math.Clamp(Environment.ProcessorCount - 1, 2, 16);

    public const int NetworkParallelism = 4;

    /// <summary>Titel pro Datenbank-Transaktion.</summary>
    public int BatchSize { get; set; } = 2000;

    public static List<string> EnumerateAudioFiles(string root, IEnumerable<string> extensions, CancellationToken ct = default,
        Action<int>? onFound = null)
    {
        var ext = new HashSet<string>(
            extensions.Select(e => e.StartsWith('.') ? e : "." + e), StringComparer.OrdinalIgnoreCase);
        var options = new EnumerationOptions
        {
            RecurseSubdirectories = true,
            IgnoreInaccessible = true,
            ReturnSpecialDirectories = false,
            AttributesToSkip = FileAttributes.System
        };
        var list = new List<string>();
        foreach (var f in Directory.EnumerateFiles(root, "*", options))
        {
            ct.ThrowIfCancellationRequested();
            if (ext.Contains(Path.GetExtension(f)))
            {
                list.Add(f);
                if (onFound != null && list.Count % 500 == 0) onFound(list.Count);
            }
        }
        onFound?.Invoke(list.Count);
        return list;
    }

    /// <summary>
    /// Wie <see cref="EnumerateAudioFiles"/>, liefert aber zusätzlich Erstell- und Änderungsdatum. Beides steckt schon
    /// in der Verzeichnisliste – auf einem Netzlaufwerk entsteht dadurch KEIN zusätzlicher Zugriff pro Datei.
    /// </summary>
    public static List<(string Path, FileTimes Times)> EnumerateAudioFilesWithTimes(string root, IEnumerable<string> extensions,
        CancellationToken ct = default, Action<int>? onFound = null)
    {
        var ext = new HashSet<string>(
            extensions.Select(e => e.StartsWith('.') ? e : "." + e), StringComparer.OrdinalIgnoreCase);
        var options = new EnumerationOptions
        {
            RecurseSubdirectories = true,
            IgnoreInaccessible = true,
            ReturnSpecialDirectories = false,
            AttributesToSkip = FileAttributes.System
        };
        var enumerable = new System.IO.Enumeration.FileSystemEnumerable<(string Path, FileTimes Times)>(
            root,
            (ref System.IO.Enumeration.FileSystemEntry e) => (
                e.ToSpecifiedFullPath(),
                new FileTimes(FileDates.FromUtc(e.CreationTimeUtc.UtcDateTime), FileDates.FromUtc(e.LastWriteTimeUtc.UtcDateTime))),
            options)
        {
            ShouldIncludePredicate = (ref System.IO.Enumeration.FileSystemEntry e) =>
                !e.IsDirectory && ext.Contains(System.IO.Path.GetExtension(e.FileName).ToString())
        };

        var list = new List<(string Path, FileTimes Times)>();
        foreach (var item in enumerable)
        {
            ct.ThrowIfCancellationRequested();
            list.Add(item);
            if (onFound != null && list.Count % 500 == 0) onFound(list.Count);
        }
        onFound?.Invoke(list.Count);
        return list;
    }

    public ScanResult ScanFolder(string root, long folderId, IEnumerable<string> extensions,
        IProgress<ScanProgress>? progress, CancellationToken ct)
    {
        List<(string Path, FileTimes Times)> found;
        try
        {
            progress?.Report(new ScanProgress(0, 0, "Suche Dateien"));
            found = EnumerateAudioFilesWithTimes(root, extensions, ct,
                n => progress?.Report(new ScanProgress(n, 0, "Suche Dateien")));
        }
        catch (OperationCanceledException)
        {
            return new ScanResult { Cancelled = true };
        }
        var times = new Dictionary<string, FileTimes>(found.Count, StringComparer.OrdinalIgnoreCase);
        var files = new List<string>(found.Count);
        foreach (var (path, t) in found) { files.Add(path); times[path] = t; }

        var result = ScanFiles(files, root, folderId, progress, ct, times);
        result.FoundFiles = new HashSet<string>(files, StringComparer.OrdinalIgnoreCase);
        result.TimesByPath = times;
        return result;
    }

    public ScanResult ScanFiles(IReadOnlyList<string> files, string? root, long? folderId,
        IProgress<ScanProgress>? progress, CancellationToken ct, IReadOnlyDictionary<string, FileTimes>? times = null)
    {
        var result = new ScanResult { TotalFound = files.Count };
        var known = _tracks.LoadKnownKeys();

        var seenPaths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var fresh = new List<string>(files.Count);
        foreach (var f in files)
        {
            if (known.Paths.Contains(f) || !seenPaths.Add(f)) { result.AlreadyKnown++; continue; }
            fresh.Add(f);
        }

        var seenKeys = new HashSet<string>(StringComparer.Ordinal);
        var added = new List<Track>();
        int done = 0;
        int degree = DegreeOfParallelism(root ?? files.FirstOrDefault());
        var po = new ParallelOptions { CancellationToken = ct, MaxDegreeOfParallelism = degree };
        int batch = Math.Max(1, BatchSize);

        progress?.Report(new ScanProgress(0, fresh.Count, "Einlesen"));
        for (int start = 0; start < fresh.Count; start += batch)
        {
            int count = Math.Min(batch, fresh.Count - start);
            var infos = new TagInfo?[count];
            var failed = new bool[count];
            try
            {
                Parallel.For(0, count, po, i =>
                {
                    infos[i] = ReadWithRetry(fresh[start + i], ct, out failed[i]);
                    int d = Interlocked.Increment(ref done);
                    if (d % 100 == 0 || d == fresh.Count)
                        progress?.Report(new ScanProgress(d, fresh.Count, "Einlesen"));
                });
            }
            catch (OperationCanceledException)
            {
                result.Cancelled = true;
                result.AddedTracks = added;
                return result;
            }

            var toInsert = new List<Track>(count);
            var skipped = new List<string>();
            for (int i = 0; i < count; i++)
            {
                string file = fresh[start + i];
                if (failed[i])
                {
                    result.Failed++;
                    if (result.FailedFiles.Count < 200) result.FailedFiles.Add(file);
                    continue;
                }
                var info = infos[i];
                string? key = info is { AudioValid: true } ? TrackKeys.DupKey(info.Title, info.Artist, info.DurationSec) : null;
                if (key != null && (known.DupKeys.Contains(key) || !seenKeys.Add(key)))
                {
                    result.Duplicates++;
                    if (result.DuplicateFiles.Count < 200) result.DuplicateFiles.Add(file);
                    skipped.Add(file);
                    continue;
                }
                var track = TrackFactory.Create(file, root, folderId, info);
                ApplyTimes(track, file, times);
                if (track.Unreadable)
                {
                    result.Unreadable++;
                    if (result.UnreadableFiles.Count < 200) result.UnreadableFiles.Add(file);
                }
                toInsert.Add(track);
            }

            if (ct.IsCancellationRequested)
            {
                result.Cancelled = true;
                result.AddedTracks = added;
                return result;
            }

            if (skipped.Count > 0) _tracks.AddSkipped(skipped, folderId);
            if (toInsert.Count > 0)
            {
                progress?.Report(new ScanProgress(done, fresh.Count, "Speichern"));
                _tracks.InsertMany(toInsert); // pro Block eine Transaktion
                added.AddRange(toInsert);
            }
        }

        result.AddedTracks = added;
        return result;
    }

    private static void ApplyTimes(Track track, string file, IReadOnlyDictionary<string, FileTimes>? times)
    {
        if (times != null && times.TryGetValue(file, out var ft))
        {
            track.FileCreated = ft.Created;
            track.FileModified = ft.Modified;
            return;
        }
        try
        {
            var fi = new FileInfo(file); // nur bei einzeln übergebenen Dateien (z. B. Playlist-Import)
            track.FileCreated = FileDates.FromUtc(fi.CreationTimeUtc);
            track.FileModified = FileDates.FromUtc(fi.LastWriteTimeUtc);
        }
        catch (Exception) { /* Datum ist nur Zusatz */ }
    }

    /// <summary>
    /// Liest die Tags; bei vorübergehenden E/A-Fehlern (Netzwerk-Aussetzer, Datei gerade gesperrt) bis zu 3 Versuche.
    /// Bleibt der Fehler, wird <paramref name="failed"/> gesetzt: die Datei wird NICHT als „unlesbar“ importiert,
    /// damit ein späteres „Änderungen prüfen“ sie erneut versucht.
    /// </summary>
    private static TagInfo? ReadWithRetry(string path, CancellationToken ct, out bool failed)
    {
        failed = false;
        for (int attempt = 0; attempt < 3; attempt++)
        {
            try
            {
                return TagReader.ReadFile(path);
            }
            catch (FileNotFoundException) { return null; }
            catch (DirectoryNotFoundException) { return null; }
            catch (UnauthorizedAccessException) { return null; }
            catch (IOException)
            {
                if (attempt < 2 && !ct.IsCancellationRequested) Thread.Sleep(300 * (attempt + 1));
            }
            catch (Exception) { return null; } // defekte Datei => „unlesbar“
        }
        failed = true;
        return null;
    }
}
