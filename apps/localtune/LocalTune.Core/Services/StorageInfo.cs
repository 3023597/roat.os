using System.Collections.Concurrent;

namespace LocalTune.Core.Services;

/// <summary>
/// Hilfen für Netzlaufwerke: Erkennung (UNC / zugeordnetes Laufwerk), Erreichbarkeits-Prüfung mit
/// Zeitlimit (ein getrenntes Laufwerk darf die Oberfläche nie minutenlang blockieren).
/// </summary>
public static class StorageInfo
{
    private static readonly ConcurrentDictionary<string, bool> NetworkRoots = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>true bei UNC-Pfaden (\\server\share) und zugeordneten Netzlaufwerken (Z:).</summary>
    public static bool IsNetworkPath(string? path)
    {
        if (string.IsNullOrWhiteSpace(path)) return false;
        if (path.StartsWith(@"\\?\", StringComparison.Ordinal))
        {
            // \\?\C:\...  ist lokal, \\?\UNC\server\share ist Netzwerk
            return path.StartsWith(@"\\?\UNC\", StringComparison.OrdinalIgnoreCase);
        }
        if (path.StartsWith(@"\\", StringComparison.Ordinal) || path.StartsWith("//", StringComparison.Ordinal)) return true;

        if (OperatingSystem.IsLinux()) return LinuxMounts.IsNetwork(path);

        string root;
        try { root = Path.GetPathRoot(path) ?? ""; }
        catch (ArgumentException) { return false; }
        if (root.Length == 0) return false;

        return NetworkRoots.GetOrAdd(root, r =>
        {
            try { return new DriveInfo(r).DriveType == DriveType.Network; }
            catch (Exception) { return false; }
        });
    }

    /// <summary>Führt eine Dateisystem-Abfrage mit Zeitlimit aus. Bei Zeitüberschreitung: false.</summary>
    public static bool Probe(Func<bool> check, int timeoutMs = 8000)
    {
        var t = Task.Run(check);
        try { return t.Wait(timeoutMs) && t.Result; }
        catch (AggregateException) { return false; }
    }

    public static bool DirectoryExists(string path, int timeoutMs = 8000) =>
        Probe(() => Directory.Exists(path), timeoutMs);

    /// <summary>Ist die Wurzel (Laufwerk/Freigabe) des Pfads erreichbar?</summary>
    public static bool RootAvailable(string path, int timeoutMs = 8000)
    {
        if (OperatingSystem.IsLinux())
        {
            // ROAT OS: Wurzel ist der Einhängepunkt (z. B. /var/mnt/netz/server/d), nicht „/“
            var mount = LinuxMounts.MountPointOf(path);
            return mount == "/" || Probe(() => Directory.Exists(mount), timeoutMs);
        }
        string root;
        try { root = Path.GetPathRoot(path) ?? ""; }
        catch (ArgumentException) { return false; }
        if (root.Length == 0) return true;
        return Probe(() => Directory.Exists(root), timeoutMs);
    }
}

/// <summary>
/// ROAT OS (Linux): Einhängepunkte aus /proc/self/mountinfo. Netzwerk = SMB/NFS/FUSE-Netzdateisysteme oder
/// ein ROAT-Netzlaufwerk unter /var/mnt/netz (dort steht vor dem ersten Zugriff noch „autofs“).
/// </summary>
public static class LinuxMounts
{
    private static readonly HashSet<string> NetworkTypes = new(StringComparer.Ordinal)
        { "cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "fuse.gvfsd-fuse", "fuse.rclone", "9p" };

    public static string MountInfoFile { get; set; } = "/proc/self/mountinfo";

    private static (string Mount, string Type) Find(string path)
    {
        string full;
        try { full = Path.GetFullPath(path); }
        catch (Exception) { return ("/", ""); }
        string best = "/", type = "";
        try
        {
            foreach (var line in File.ReadLines(MountInfoFile))
            {
                var parts = line.Split(' ');
                int sep = Array.IndexOf(parts, "-");
                if (parts.Length < 5 || sep < 0 || sep + 1 >= parts.Length) continue;
                var mp = parts[4].Replace("\\040", " ");
                bool inside = full == mp || full.StartsWith(mp.TrimEnd('/') + "/", StringComparison.Ordinal);
                if (inside && mp.Length >= best.Length) { best = mp; type = parts[sep + 1]; }
            }
        }
        catch (Exception) { /* kein /proc – dann lokal */ }
        return (best, type);
    }

    public static bool IsNetwork(string path)
    {
        if (path.StartsWith("/var/mnt/netz/", StringComparison.Ordinal)) return true;
        return NetworkTypes.Contains(Find(path).Type);
    }

    public static string MountPointOf(string path) => Find(path).Mount;
}
