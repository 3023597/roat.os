using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using Avalonia.Threading;
using LocalTune.Core.Services;

namespace LocalTune.Services;

/// <summary>
/// Wiedergabe unter Linux mit derselben Schnittstelle wie die NAudio-Fassung unter Windows:
/// FFmpeg dekodiert jede Datei zu 44,1 kHz Stereo (float), dahinter Equalizer und Spektrum aus LocalTune.Core,
/// Ausgabe über PulseAudio (unter ROAT OS: PipeWire). Gapless: der Nachfolger wird vorab geöffnet und ohne
/// Lücke im selben Ausgabestrom fortgesetzt.
/// </summary>
public sealed class AudioPlayer : IDisposable
{
    public const int Rate = 44100;
    public const int Channels = 2;

    private readonly object _lock = new();
    private readonly Thread _thread;
    private readonly AutoResetEvent _wake = new(false);
    private readonly GraphicEqualizer _eq = new(Rate, Channels);
    private PulseOutput? _out;
    private Decoder? _current;
    private Decoder? _next;
    private volatile bool _paused;
    private volatile bool _quit;
    private bool _ended;
    private int _generation;
    private int _eqVersion = -1;
    private long _framesWritten;
    private double _startOffset;
    private float _volume = 0.8f;
    private bool _muted;

    public EqualizerSettings Equalizer { get; } = new();
    public SpectrumAnalyzer Spectrum { get; } = new();

    public event EventHandler? TrackEnded;
    public event EventHandler? AdvancedToNext;
    public event EventHandler<string>? Failed;

    public AudioPlayer()
    {
        _thread = new Thread(Loop) { IsBackground = true, Name = "LocalTune-Audio", Priority = ThreadPriority.AboveNormal };
        _thread.Start();
    }

    public bool HasTrack { get { lock (_lock) return _current != null; } }
    public bool IsPlaying { get { lock (_lock) return _current != null && !_paused && !_ended; } }
    public bool IsPaused { get { lock (_lock) return _current != null && _paused; } }

    public TimeSpan Position
    {
        get
        {
            lock (_lock)
            {
                if (_current == null) return TimeSpan.Zero;
                double latency = _out?.LatencySeconds ?? 0;
                double s = _startOffset + Math.Max(0, _framesWritten / (double)Rate - latency);
                return TimeSpan.FromSeconds(Math.Min(s, _current.DurationSeconds > 0 ? _current.DurationSeconds : s));
            }
        }
    }

    public TimeSpan Duration { get { lock (_lock) return TimeSpan.FromSeconds(_current?.DurationSeconds ?? 0); } }

    public float Volume { get => _volume; set => _volume = Math.Clamp(value, 0f, 1f); }
    public bool Muted { get => _muted; set => _muted = value; }

    public bool Play(string path, TimeSpan? startAt = null)
    {
        Decoder dec;
        try
        {
            dec = new Decoder(path, startAt?.TotalSeconds ?? 0);
        }
        catch (Exception ex)
        {
            Failed?.Invoke(this, ex.Message);
            return false;
        }
        lock (_lock)
        {
            try { _out ??= new PulseOutput("LocalTune"); }
            catch (Exception ex)
            {
                dec.Dispose();
                Failed?.Invoke(this, "Audioausgabe nicht verfügbar: " + ex.Message);
                return false;
            }
            _current?.Dispose();
            _next?.Dispose();
            _next = null;
            _current = dec;
            _startOffset = startAt?.TotalSeconds ?? 0;
            _framesWritten = 0;
            _paused = false;
            _ended = false;
            _generation++;
        }
        Spectrum.Clear();
        _wake.Set();
        return true;
    }

    /// <summary>Bereitet den Nachfolger für nahtlosen Übergang vor (null = löschen). false = nicht verkettbar.</summary>
    public bool PrepareNext(string? path)
    {
        Decoder? dec = null;
        if (path != null)
        {
            try { dec = new Decoder(path, 0); }
            catch (Exception) { dec = null; }
        }
        lock (_lock)
        {
            if (_current == null) { dec?.Dispose(); return false; }
            _next?.Dispose();
            _next = dec;
        }
        return path == null || dec != null;
    }

    public void Pause() { _paused = true; }

    public void Resume() { _paused = false; _wake.Set(); }

    public void Stop()
    {
        lock (_lock)
        {
            _current?.Dispose();
            _next?.Dispose();
            _current = _next = null;
            _generation++;
        }
        Spectrum.Clear();
    }

    public void Seek(TimeSpan position)
    {
        lock (_lock)
        {
            if (_current == null) return;
            var path = _current.Path;
            double dur = _current.DurationSeconds;
            _current.Dispose();
            try { _current = new Decoder(path, Math.Max(0, position.TotalSeconds), dur); }
            catch (Exception ex) { _current = null; Post(() => Failed?.Invoke(this, ex.Message)); return; }
            _startOffset = position.TotalSeconds;
            _framesWritten = 0;
            _ended = false;
            _generation++;
        }
        _wake.Set();
    }

    private void Loop()
    {
        var buffer = new float[2048 * Channels];
        int lastGen = -1;
        while (!_quit)
        {
            Decoder? dec;
            int gen;
            PulseOutput? output;
            lock (_lock)
            {
                dec = _paused || _ended ? null : _current;
                gen = _generation;
                output = _out;
            }
            if (gen != lastGen)
            {
                // Sprung, Stopp oder neuer Titel: alten Puffer im Ausgabegerät verwerfen (nur hier, im Audio-Thread)
                try { output?.Flush(); } catch (Exception) { }
                lastGen = gen;
            }
            if (dec == null) { _wake.WaitOne(60); continue; }

            int n;
            try { n = dec.Read(buffer); }
            catch (Exception) { n = -1; }

            lock (_lock)
            {
                if (gen != _generation) continue; // während des Lesens gesprungen/gestoppt
                if (n <= 0)
                {
                    if (_next != null)
                    {
                        _current?.Dispose();
                        _current = _next;
                        _next = null;
                        _startOffset = 0;
                        _framesWritten = 0;
                        Post(() => AdvancedToNext?.Invoke(this, EventArgs.Empty));
                    }
                    else
                    {
                        _ended = true;
                        Post(() => TrackEnded?.Invoke(this, EventArgs.Empty));
                    }
                    continue;
                }
            }

            int v = Equalizer.Version;
            if (v != _eqVersion) { _eqVersion = v; _eq.SetGains(Equalizer.Gains); }
            if (Equalizer.Enabled) _eq.Process(buffer, 0, n);
            Spectrum.Push(buffer, 0, n, Channels, Rate);
            float vol = _muted ? 0f : _volume;
            if (vol != 1f) for (int i = 0; i < n; i++) buffer[i] *= vol;

            try { _out?.Write(buffer, n); }
            catch (Exception ex) { Post(() => Failed?.Invoke(this, ex.Message)); _paused = true; continue; }
            lock (_lock) if (gen == _generation) _framesWritten += n / Channels;
        }
    }

    private static void Post(Action a) => Dispatcher.UIThread.Post(a);

    public void Dispose()
    {
        _quit = true;
        _wake.Set();
        _thread.Join(500);
        lock (_lock)
        {
            _current?.Dispose();
            _next?.Dispose();
            _out?.Dispose();
            _current = _next = null;
            _out = null;
        }
    }

    /// <summary>FFmpeg als Dekoder (alle Formate, die FFmpeg kennt), Ausgabe float32 little-endian Stereo 44,1 kHz.</summary>
    private sealed class Decoder : IDisposable
    {
        private readonly Process _proc;
        private readonly Stream _stream;
        private readonly byte[] _bytes = new byte[2048 * Channels * 4];
        private int _carry;

        public string Path { get; }
        public double DurationSeconds { get; }

        public Decoder(string path, double startSeconds, double knownDuration = 0)
        {
            if (!File.Exists(path)) throw new FileNotFoundException("Datei nicht gefunden", path);
            Path = path;
            DurationSeconds = knownDuration > 0 ? knownDuration : ProbeDuration(path);
            var psi = new ProcessStartInfo("ffmpeg")
            {
                RedirectStandardOutput = true,
                RedirectStandardError = false,
                RedirectStandardInput = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            foreach (var a in new[] { "-hide_banner", "-loglevel", "error", "-nostdin" }) psi.ArgumentList.Add(a);
            if (startSeconds > 0) { psi.ArgumentList.Add("-ss"); psi.ArgumentList.Add(startSeconds.ToString("0.###", CultureInfo.InvariantCulture)); }
            foreach (var a in new[] { "-i", path, "-vn", "-map", "0:a:0", "-f", "f32le", "-ac", "2", "-ar", Rate.ToString(CultureInfo.InvariantCulture), "pipe:1" })
                psi.ArgumentList.Add(a);
            _proc = Process.Start(psi) ?? throw new InvalidOperationException("FFmpeg ließ sich nicht starten");
            _stream = _proc.StandardOutput.BaseStream;
        }

        /// <summary>Liest bis zu buffer.Length Samples; 0 = Ende.</summary>
        public int Read(float[] buffer)
        {
            int want = buffer.Length * 4;
            int got = _carry;
            while (got < want)
            {
                int r = _stream.Read(_bytes, got, want - got);
                if (r <= 0) break;
                got += r;
                if (got % 4 == 0 && got >= 4096) break; // nicht unnötig lange blockieren
            }
            int samples = got / 4;
            Buffer.BlockCopy(_bytes, 0, buffer, 0, samples * 4);
            _carry = got - samples * 4;
            if (_carry > 0) Buffer.BlockCopy(_bytes, samples * 4, _bytes, 0, _carry);
            return samples;
        }

        private static double ProbeDuration(string path)
        {
            try
            {
                var psi = new ProcessStartInfo("ffprobe") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
                foreach (var a in new[] { "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path })
                    psi.ArgumentList.Add(a);
                using var p = Process.Start(psi);
                if (p == null) return 0;
                var text = p.StandardOutput.ReadToEnd();
                p.WaitForExit(5000);
                return double.TryParse(text.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out var d) ? d : 0;
            }
            catch (Exception) { return 0; }
        }

        public void Dispose()
        {
            try { if (!_proc.HasExited) _proc.Kill(); } catch (Exception) { }
            try { _stream.Dispose(); } catch (Exception) { }
            _proc.Dispose();
        }
    }
}

/// <summary>Schlanke PulseAudio-Ausgabe über libpulse-simple (unter PipeWire über pipewire-pulse).</summary>
internal sealed class PulseOutput : IDisposable
{
    private const string Lib = "libpulse-simple.so.0";
    private const int PA_STREAM_PLAYBACK = 1;
    private const int PA_SAMPLE_FLOAT32LE = 5;

    [StructLayout(LayoutKind.Sequential)]
    private struct SampleSpec { public int Format; public uint Rate; public byte Channels; }

    [StructLayout(LayoutKind.Sequential)]
    private struct BufferAttr { public uint MaxLength, TLength, PreBuf, MinReq, FragSize; }

    [DllImport(Lib)]
    private static extern IntPtr pa_simple_new([MarshalAs(UnmanagedType.LPUTF8Str)] string? server,
        [MarshalAs(UnmanagedType.LPUTF8Str)] string name, int dir, [MarshalAs(UnmanagedType.LPUTF8Str)] string? dev,
        [MarshalAs(UnmanagedType.LPUTF8Str)] string streamName, ref SampleSpec ss, IntPtr map, ref BufferAttr attr, out int error);

    [DllImport(Lib)] private static extern unsafe int pa_simple_write(IntPtr s, float* data, UIntPtr bytes, out int error);
    [DllImport(Lib)] private static extern int pa_simple_flush(IntPtr s, out int error);
    [DllImport(Lib)] private static extern ulong pa_simple_get_latency(IntPtr s, out int error);
    [DllImport(Lib)] private static extern void pa_simple_free(IntPtr s);

    private IntPtr _handle;
    private readonly object _lock = new();

    public PulseOutput(string appName)
    {
        var ss = new SampleSpec { Format = PA_SAMPLE_FLOAT32LE, Rate = AudioPlayer.Rate, Channels = AudioPlayer.Channels };
        uint bytesPerSec = AudioPlayer.Rate * AudioPlayer.Channels * 4;
        var attr = new BufferAttr { MaxLength = uint.MaxValue, TLength = bytesPerSec * 15 / 100, PreBuf = uint.MaxValue, MinReq = uint.MaxValue, FragSize = uint.MaxValue };
        _handle = pa_simple_new(null, appName, PA_STREAM_PLAYBACK, null, "Musik", ref ss, IntPtr.Zero, ref attr, out int err);
        if (_handle == IntPtr.Zero) throw new InvalidOperationException($"PulseAudio-Fehler {err}");
    }

    public double LatencySeconds
    {
        get
        {
            lock (_lock) return _handle == IntPtr.Zero ? 0 : pa_simple_get_latency(_handle, out _) / 1_000_000.0;
        }
    }

    public unsafe void Write(float[] data, int samples)
    {
        if (_handle == IntPtr.Zero) return;
        fixed (float* p = data)
        {
            if (pa_simple_write(_handle, p, (UIntPtr)(samples * 4), out int err) < 0)
                throw new IOException($"Audioausgabe unterbrochen (PulseAudio-Fehler {err})");
        }
    }

    public void Flush()
    {
        lock (_lock) if (_handle != IntPtr.Zero) pa_simple_flush(_handle, out _);
    }

    public void Dispose()
    {
        lock (_lock)
        {
            if (_handle != IntPtr.Zero) pa_simple_free(_handle);
            _handle = IntPtr.Zero;
        }
    }
}
