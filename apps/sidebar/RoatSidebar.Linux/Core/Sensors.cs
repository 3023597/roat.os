using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;

namespace RoatSidebar.Core;

/// <summary>Sensoren unter Linux: /proc und /sys (CPU, RAM, Netz, AMD/Intel-GPU), NVML (Nvidia), wpctl (Lautstärke).</summary>
public static class ProcParse
{
    /// <summary>Erste Zeile von /proc/stat → (busy, total) in Ticks.</summary>
    public static (ulong Busy, ulong Total) CpuTimes(string statText)
    {
        var line = statText.Split('\n').FirstOrDefault(l => l.StartsWith("cpu ", StringComparison.Ordinal));
        if (line == null) return (0, 0);
        var v = line.Split(' ', StringSplitOptions.RemoveEmptyEntries).Skip(1).Select(x => ulong.TryParse(x, out var n) ? n : 0).ToArray();
        if (v.Length < 4) return (0, 0);
        ulong idle = v[3] + (v.Length > 4 ? v[4] : 0);       // idle + iowait
        ulong total = 0;
        for (int i = 0; i < Math.Min(v.Length, 8); i++) total += v[i]; // ohne guest (steckt schon in user)
        return (total - idle, total);
    }

    /// <summary>/proc/meminfo → (genutzt, gesamt) in Bytes.</summary>
    public static (long Used, long Total) Memory(string meminfo)
    {
        long Get(string key)
        {
            var l = meminfo.Split('\n').FirstOrDefault(x => x.StartsWith(key + ":", StringComparison.Ordinal));
            if (l == null) return 0;
            var parts = l.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            return parts.Length >= 2 && long.TryParse(parts[1], out var kb) ? kb * 1024 : 0;
        }
        long total = Get("MemTotal"), avail = Get("MemAvailable");
        return (Math.Max(0, total - avail), total);
    }

    /// <summary>/proc/net/dev → Summe (empfangen, gesendet) aller Schnittstellen außer lo und virtuellen Brücken.</summary>
    public static (ulong Rx, ulong Tx) NetBytes(string netdev)
    {
        ulong rx = 0, tx = 0;
        foreach (var raw in netdev.Split('\n').Skip(2))
        {
            int c = raw.IndexOf(':');
            if (c < 0) continue;
            var name = raw[..c].Trim();
            if (name == "lo" || name.StartsWith("virbr") || name.StartsWith("docker") || name.StartsWith("veth") || name.StartsWith("podman")) continue;
            var f = raw[(c + 1)..].Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (f.Length < 9) continue;
            rx += ulong.TryParse(f[0], out var r) ? r : 0;
            tx += ulong.TryParse(f[8], out var t) ? t : 0;
        }
        return (rx, tx);
    }

    /// <summary>Ausgabe von „wpctl get-volume“ → (Lautstärke 0–1.5, stumm).</summary>
    public static (double Volume, bool Muted)? WpctlVolume(string text)
    {
        // „Volume: 0.45“ oder „Volume: 0.45 [MUTED]“
        var t = text.Trim();
        if (!t.StartsWith("Volume:", StringComparison.Ordinal)) return null;
        var parts = t[7..].Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length == 0 || !double.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var v)) return null;
        return (v, t.Contains("[MUTED]", StringComparison.Ordinal));
    }

    public static string Rate(double bytesPerSec)
    {
        double bit = bytesPerSec * 8;
        return bit >= 1e9 ? $"{bit / 1e9:0.0} Gbit/s" : bit >= 1e6 ? $"{bit / 1e6:0.0} Mbit/s" : $"{bit / 1e3:0} kbit/s";
    }
}

public sealed class SystemSensors
{
    private (ulong Busy, ulong Total) _cpuLast;
    private (ulong Rx, ulong Tx) _netLast;
    private long _netTicks;
    private readonly string? _cpuTempFile;
    private readonly string? _amdGpuDir;
    private IntPtr _nvDevice;
    private bool _nvTried;

    public SystemSensors()
    {
        _cpuTempFile = FindHwmonTemp("k10temp", "zenpower", "coretemp");
        _amdGpuDir = Directory.Exists("/sys/class/drm")
            ? Directory.GetDirectories("/sys/class/drm", "card?").Select(d => Path.Combine(d, "device")).FirstOrDefault(d => File.Exists(Path.Combine(d, "gpu_busy_percent")))
            : null;
        CpuName = ReadCpuName();
    }

    public string CpuName { get; }

    private static string ReadCpuName()
    {
        try
        {
            var l = File.ReadLines("/proc/cpuinfo").FirstOrDefault(x => x.StartsWith("model name"));
            return l?.Split(':', 2)[1].Trim().Replace("8-Core Processor", "").Trim() ?? "Prozessor";
        }
        catch (Exception) { return "Prozessor"; }
    }

    private static string? FindHwmonTemp(params string[] names)
    {
        try
        {
            foreach (var d in Directory.GetDirectories("/sys/class/hwmon"))
            {
                var n = File.Exists(Path.Combine(d, "name")) ? File.ReadAllText(Path.Combine(d, "name")).Trim() : "";
                if (names.Contains(n) && File.Exists(Path.Combine(d, "temp1_input"))) return Path.Combine(d, "temp1_input");
            }
        }
        catch (Exception) { }
        return null;
    }

    private static double? ReadMilli(string? file)
    {
        try { return file != null && double.TryParse(File.ReadAllText(file).Trim(), out var v) ? v / 1000.0 : null; }
        catch (Exception) { return null; }
    }

    public (double Load, double? Temp) Cpu()
    {
        try
        {
            var now = ProcParse.CpuTimes(File.ReadAllText("/proc/stat"));
            double load = 0;
            if (_cpuLast.Total > 0 && now.Total > _cpuLast.Total)
                load = 100.0 * (now.Busy - _cpuLast.Busy) / (now.Total - _cpuLast.Total);
            _cpuLast = now;
            return (Math.Clamp(load, 0, 100), ReadMilli(_cpuTempFile));
        }
        catch (Exception) { return (0, null); }
    }

    public (long Used, long Total) Memory()
    {
        try { return ProcParse.Memory(File.ReadAllText("/proc/meminfo")); }
        catch (Exception) { return (0, 0); }
    }

    public (double DownBps, double UpBps) Network()
    {
        try
        {
            var now = ProcParse.NetBytes(File.ReadAllText("/proc/net/dev"));
            long t = Stopwatch.GetTimestamp();
            double dt = _netTicks == 0 ? 0 : (t - _netTicks) / (double)Stopwatch.Frequency;
            (double, double) r = dt > 0 && now.Rx >= _netLast.Rx && now.Tx >= _netLast.Tx
                ? ((now.Rx - _netLast.Rx) / dt, (now.Tx - _netLast.Tx) / dt) : (0, 0);
            _netLast = now;
            _netTicks = t;
            return r;
        }
        catch (Exception) { return (0, 0); }
    }

    public sealed record GpuInfo(string Name, double Load, double? Temp, long VramUsed, long VramTotal, double? PowerW);

    public GpuInfo? Gpu()
    {
        var nv = NvidiaGpu();
        if (nv != null) return nv;
        if (_amdGpuDir == null) return null;
        try
        {
            double load = double.Parse(File.ReadAllText(Path.Combine(_amdGpuDir, "gpu_busy_percent")).Trim(), CultureInfo.InvariantCulture);
            long used = long.TryParse(SafeRead(Path.Combine(_amdGpuDir, "mem_info_vram_used")), out var u) ? u : 0;
            long total = long.TryParse(SafeRead(Path.Combine(_amdGpuDir, "mem_info_vram_total")), out var tt) ? tt : 0;
            var hw = Directory.Exists(Path.Combine(_amdGpuDir, "hwmon")) ? Directory.GetDirectories(Path.Combine(_amdGpuDir, "hwmon")).FirstOrDefault() : null;
            return new GpuInfo("Grafikkarte", load, ReadMilli(hw == null ? null : Path.Combine(hw, "temp1_input")), used, total, null);
        }
        catch (Exception) { return null; }
    }

    private static string SafeRead(string f) { try { return File.ReadAllText(f).Trim(); } catch (Exception) { return ""; } }

    // ── NVML (libnvidia-ml.so.1, kommt mit dem Nvidia-Treiber) ──
    [StructLayout(LayoutKind.Sequential)] private struct NvUtil { public uint Gpu, Memory; }
    [StructLayout(LayoutKind.Sequential)] private struct NvMem { public ulong Total, Free, Used; }
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlInit_v2();
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetHandleByIndex_v2(uint index, out IntPtr device);
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetUtilizationRates(IntPtr device, out NvUtil util);
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetTemperature(IntPtr device, int sensor, out uint temp);
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetMemoryInfo(IntPtr device, out NvMem mem);
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetPowerUsage(IntPtr device, out uint milliwatts);
    [DllImport("libnvidia-ml.so.1")] private static extern int nvmlDeviceGetName(IntPtr device, byte[] name, uint length);

    private string _nvName = "Nvidia";

    private GpuInfo? NvidiaGpu()
    {
        try
        {
            if (!_nvTried)
            {
                _nvTried = true;
                if (nvmlInit_v2() != 0 || nvmlDeviceGetHandleByIndex_v2(0, out _nvDevice) != 0) _nvDevice = IntPtr.Zero;
                else
                {
                    var buf = new byte[96];
                    if (nvmlDeviceGetName(_nvDevice, buf, (uint)buf.Length) == 0)
                        _nvName = System.Text.Encoding.ASCII.GetString(buf).TrimEnd('\0').Replace("NVIDIA GeForce ", "");
                }
            }
            if (_nvDevice == IntPtr.Zero) return null;
            nvmlDeviceGetUtilizationRates(_nvDevice, out var u);
            double? temp = nvmlDeviceGetTemperature(_nvDevice, 0, out var t) == 0 ? t : null;
            nvmlDeviceGetMemoryInfo(_nvDevice, out var m);
            double? power = nvmlDeviceGetPowerUsage(_nvDevice, out var mw) == 0 ? mw / 1000.0 : null;
            return new GpuInfo(_nvName, u.Gpu, temp, (long)m.Used, (long)m.Total, power);
        }
        catch (Exception) { _nvDevice = IntPtr.Zero; return null; }
    }
}

/// <summary>Kleine Hilfen für Programme, die die Sidebar aufruft (wpctl, powerprofilesctl, Startmenü-Einträge).</summary>
public static class Shell
{
    public static string Run(string file, params string[] args)
    {
        try
        {
            var psi = new ProcessStartInfo(file) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
            foreach (var a in args) psi.ArgumentList.Add(a);
            using var p = Process.Start(psi);
            if (p == null) return "";
            var o = p.StandardOutput.ReadToEnd();
            p.WaitForExit(3000);
            return o;
        }
        catch (Exception) { return ""; }
    }

    public static void Start(string file, params string[] args)
    {
        try
        {
            var psi = new ProcessStartInfo(file) { UseShellExecute = false };
            foreach (var a in args) psi.ArgumentList.Add(a);
            Process.Start(psi)?.Dispose();
        }
        catch (Exception) { }
    }

    public sealed record DesktopApp(string Id, string Name, string Icon, string Exec);

    /// <summary>Startmenü-Eintrag lesen (Systemordner, Flatpak, Benutzer).</summary>
    public static DesktopApp? FindDesktop(string id)
    {
        var dirs = new[]
        {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "applications"),
            "/var/lib/flatpak/exports/share/applications", "/usr/local/share/applications", "/usr/share/applications",
        };
        foreach (var d in dirs)
        {
            var f = Path.Combine(d, id);
            if (!File.Exists(f)) continue;
            string name = id, icon = "", exec = "";
            bool inEntry = false;
            foreach (var l in File.ReadLines(f))
            {
                if (l.StartsWith('[')) { inEntry = l.Trim() == "[Desktop Entry]"; continue; }
                if (!inEntry) continue;
                if (l.StartsWith("Name=") && name == id) name = l[5..];
                else if (l.StartsWith("Name[de]=")) name = l[9..];
                else if (l.StartsWith("Icon=")) icon = l[5..];
                else if (l.StartsWith("Exec=") && exec == "") exec = l[5..];
            }
            return new DesktopApp(id, name, icon, exec);
        }
        return null;
    }

    /// <summary>Startet einen Startmenü-Eintrag über KDE (kioclient), sonst gtk-launch.</summary>
    public static void Launch(string desktopId)
    {
        if (File.Exists("/usr/bin/kioclient")) Start("kioclient", "exec", desktopId);
        else Start("gtk-launch", desktopId);
    }
}
