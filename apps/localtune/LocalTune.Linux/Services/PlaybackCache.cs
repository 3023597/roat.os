using System.Collections.Concurrent;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using LocalTune.Core.Services;

namespace LocalTune.Services;

public enum LocalizeStatus { Ready, NotFound, Unreachable }

public readonly record struct LocalizeResult(LocalizeStatus Status, string? Path);

/// <summary>
/// Spielt Titel von Netzlaufwerken über eine lokale Kopie ab: Die Datei wird am Stück (sequenziell, große Blöcke)
/// in einen kleinen Zwischenspeicher kopiert und von dort dekodiert. Das schont die HDD am anderen Ende
/// (keine Sprünge durch kleine Decoder-Lesezugriffe), verhindert Aussetzer bei Netzwerk-Schwankungen
/// und macht Vorspulen sofort. Lokale Dateien werden direkt gespielt.
/// </summary>
public static class PlaybackCache
{
    private const int KeepFiles = 12;                 // Zwischenspeicher: ca. 12 Titel (~100 MB)
    private const long MaxCopyBytes = 500L * 1024 * 1024; // größere Dateien direkt streamen
    private static readonly ConcurrentDictionary<string, object> Locks = new();

    public static string CacheDir { get; } =
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LocalTune", "cache");

    public static bool IsRemote(string path) => StorageInfo.IsNetworkPath(path);

    /// <summary>Beim Programmstart: Reste früherer Läufe löschen.</summary>
    public static void Cleanup()
    {
        try
        {
            if (!Directory.Exists(CacheDir)) return;
            foreach (var f in Directory.EnumerateFiles(CacheDir))
            {
                try { File.Delete(f); } catch (Exception) { /* von einer anderen Instanz belegt */ }
            }
        }
        catch (Exception) { }
    }

    /// <summary>Stellt eine lokal abspielbare Kopie bereit. Blockierend – nur in einem Hintergrund-Task aufrufen.</summary>
    public static LocalizeResult Localize(string source)
    {
        try
        {
            var fi = new FileInfo(source);
            if (!fi.Exists)
                return StorageInfo.RootAvailable(source)
                    ? new LocalizeResult(LocalizeStatus.NotFound, null)
                    : new LocalizeResult(LocalizeStatus.Unreachable, null);

            if (fi.Length > MaxCopyBytes) return new LocalizeResult(LocalizeStatus.Ready, source);

            Directory.CreateDirectory(CacheDir);
            string dest = Path.Combine(CacheDir, Hash($"{source}|{fi.Length}|{fi.LastWriteTimeUtc.Ticks}") + fi.Extension.ToLowerInvariant());
            var gate = Locks.GetOrAdd(dest, _ => new object());
            lock (gate)
            {
                if (File.Exists(dest))
                {
                    try { File.SetLastWriteTimeUtc(dest, DateTime.UtcNow); } catch (Exception) { }
                    return new LocalizeResult(LocalizeStatus.Ready, dest);
                }

                string tmp = dest + ".part";
                const int block = 1024 * 1024;
                using (var src = new FileStream(source, FileMode.Open, FileAccess.Read,
                           FileShare.ReadWrite | FileShare.Delete, block, FileOptions.SequentialScan))
                using (var dst = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None, block))
                {
                    src.CopyTo(dst, block);
                }
                File.Move(tmp, dest, overwrite: true);
            }
            Evict();
            return new LocalizeResult(LocalizeStatus.Ready, dest);
        }
        catch (FileNotFoundException) { return new LocalizeResult(LocalizeStatus.NotFound, null); }
        catch (DirectoryNotFoundException)
        {
            return StorageInfo.RootAvailable(source)
                ? new LocalizeResult(LocalizeStatus.NotFound, null)
                : new LocalizeResult(LocalizeStatus.Unreachable, null);
        }
        catch (Exception) // IOException (Netzwerk getrennt, Zeitüberschreitung), fehlende Rechte …
        {
            return new LocalizeResult(LocalizeStatus.Unreachable, null);
        }
    }

    private static void Evict()
    {
        try
        {
            var files = new DirectoryInfo(CacheDir).EnumerateFiles()
                .OrderByDescending(f => f.LastWriteTimeUtc).ToList();
            foreach (var f in files.Skip(KeepFiles))
            {
                try { f.Delete(); } catch (Exception) { /* gerade in Benutzung */ }
            }
        }
        catch (Exception) { }
    }

    private static string Hash(string text)
    {
        var bytes = SHA1.HashData(Encoding.UTF8.GetBytes(text));
        return Convert.ToHexString(bytes, 0, 10);
    }
}
