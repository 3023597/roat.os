using System.Diagnostics;

namespace LocalTune.Core.Services;

/// <summary>Biquad-Filter (RBJ-Audio-EQ-Cookbook), transponierte Direktform II.</summary>
public sealed class Biquad
{
    private double _b0 = 1, _b1, _b2, _a1, _a2, _z1, _z2;

    public bool IsNeutral { get; private set; } = true;

    public void SetNeutral()
    {
        _b0 = 1; _b1 = _b2 = _a1 = _a2 = 0;
        IsNeutral = true;
    }

    /// <summary>Glocken-Filter (Peaking EQ): hebt/senkt um <paramref name="gainDb"/> rund um <paramref name="frequency"/>.</summary>
    public void SetPeaking(double sampleRate, double frequency, double q, double gainDb)
    {
        if (Math.Abs(gainDb) < 0.01 || frequency <= 0 || frequency >= sampleRate * 0.49) { SetNeutral(); return; }
        double a = Math.Pow(10, gainDb / 40.0);
        double w0 = 2 * Math.PI * frequency / sampleRate;
        double cos = Math.Cos(w0);
        double alpha = Math.Sin(w0) / (2 * q);
        double a0 = 1 + alpha / a;
        _b0 = (1 + alpha * a) / a0;
        _b1 = -2 * cos / a0;
        _b2 = (1 - alpha * a) / a0;
        _a1 = -2 * cos / a0;
        _a2 = (1 - alpha / a) / a0;
        IsNeutral = false;
    }

    public void Reset() => _z1 = _z2 = 0;

    public float Process(float x)
    {
        double y = _b0 * x + _z1;
        _z1 = _b1 * x - _a1 * y + _z2;
        _z2 = _b2 * x - _a2 * y;
        return (float)y;
    }
}

/// <summary>10-Band-Equalizer für verschachtelte (interleaved) Float-Samples, inkl. Vorverstärkung und weichem Begrenzer.</summary>
public sealed class GraphicEqualizer
{
    public const double Q = 1.2;

    private readonly int _channels;
    private readonly double _sampleRate;
    private readonly Biquad[][] _filters;
    private double _preamp = 1;
    private bool _flat = true;

    public GraphicEqualizer(int sampleRate, int channels)
    {
        _sampleRate = sampleRate;
        _channels = Math.Max(1, channels);
        _filters = new Biquad[_channels][];
        for (int c = 0; c < _channels; c++)
        {
            _filters[c] = new Biquad[EqualizerPresets.Bands];
            for (int b = 0; b < EqualizerPresets.Bands; b++) _filters[c][b] = new Biquad();
        }
    }

    public bool IsFlat => _flat;

    public void SetGains(IReadOnlyList<double> gainsDb)
    {
        var g = EqualizerPresets.Sanitize(gainsDb);
        _flat = g.All(v => Math.Abs(v) < 0.01);
        _preamp = Math.Pow(10, EqualizerPresets.PreampDb(g) / 20.0);
        for (int c = 0; c < _channels; c++)
            for (int b = 0; b < EqualizerPresets.Bands; b++)
                _filters[c][b].SetPeaking(_sampleRate, EqualizerPresets.Frequencies[b], Q, g[b]);
    }

    public void Process(float[] buffer, int offset, int count)
    {
        if (_flat) return;
        int ch = 0;
        for (int i = 0; i < count; i++)
        {
            float x = (float)(buffer[offset + i] * _preamp);
            var f = _filters[ch];
            for (int b = 0; b < f.Length; b++)
                if (!f[b].IsNeutral) x = f[b].Process(x);
            buffer[offset + i] = SoftLimit(x);
            if (++ch == _channels) ch = 0;
        }
    }

    /// <summary>Linear bis 0,9, darüber weich gegen ±1 geführt (kein hartes Übersteuern).</summary>
    public static float SoftLimit(float x)
    {
        const float knee = 0.9f;
        float a = Math.Abs(x);
        if (a <= knee) return x;
        float over = (a - knee) / (1 - knee);
        float y = knee + (1 - knee) * (float)Math.Tanh(over);
        return x < 0 ? -y : y;
    }
}

/// <summary>
/// Spektrum für die Anzeige: Der Wiedergabestrom schreibt Samples in einen Ringpuffer, die Oberfläche holt
/// ~30-mal pro Sekunde per FFT die Pegel einiger logarithmisch verteilter Frequenzbänder (0..1).
/// </summary>
public sealed class SpectrumAnalyzer
{
    public const int FftSize = 4096;
    private const int RingSize = 16384;
    private const int Mask = RingSize - 1;

    private readonly float[] _ring = new float[RingSize];
    private readonly double[] _window = new double[FftSize];
    private readonly double[] _re = new double[FftSize];
    private readonly double[] _im = new double[FftSize];
    private readonly int[] _rev = new int[FftSize];
    private long _written;
    private long _lastPushTicks;
    private int _sampleRate = 44100;

    public SpectrumAnalyzer()
    {
        for (int i = 0; i < FftSize; i++)
            _window[i] = 0.5 - 0.5 * Math.Cos(2 * Math.PI * i / (FftSize - 1)); // Hann
        int bits = (int)Math.Log2(FftSize);
        for (int i = 0; i < FftSize; i++)
        {
            int r = 0;
            for (int b = 0; b < bits; b++) if ((i & (1 << b)) != 0) r |= 1 << (bits - 1 - b);
            _rev[i] = r;
        }
    }

    /// <summary>Wird vom Audio-Thread aufgerufen.</summary>
    public void Push(float[] interleaved, int offset, int count, int channels, int sampleRate)
    {
        if (count <= 0 || channels <= 0) return;
        _sampleRate = sampleRate;
        long w = Volatile.Read(ref _written);
        for (int i = 0; i + channels <= count; i += channels)
        {
            float sum = 0;
            for (int c = 0; c < channels; c++) sum += interleaved[offset + i + c];
            _ring[(int)(w & Mask)] = sum / channels;
            w++;
        }
        Volatile.Write(ref _written, w);
        Volatile.Write(ref _lastPushTicks, Stopwatch.GetTimestamp());
    }

    /// <summary>Läuft gerade Audio durch (letzte Samples jünger als ~150 ms)?</summary>
    public bool IsActive =>
        Stopwatch.GetTimestamp() - Volatile.Read(ref _lastPushTicks) < Stopwatch.Frequency * 0.15 && Volatile.Read(ref _written) > 0;

    public void Clear()
    {
        Volatile.Write(ref _lastPushTicks, 0);
    }

    /// <summary>
    /// Füllt <paramref name="levels"/> (Anzahl = Anzahl Balken) mit Pegeln 0..1. false = keine Wiedergabe (alles 0).
    /// <paramref name="latencySec"/>: Die Ausgabe hinkt dem Lesen hinterher; das Bild wird entsprechend verzögert.
    /// </summary>
    public bool GetLevels(float[] levels, double latencySec = 0.2)
    {
        Array.Clear(levels);
        if (!IsActive) return false;
        int sr = _sampleRate;
        long end = Volatile.Read(ref _written) - (long)(sr * latencySec);
        if (end < FftSize) return false;

        for (int i = 0; i < FftSize; i++)
        {
            _re[i] = _ring[(int)((end - FftSize + i) & Mask)] * _window[i];
            _im[i] = 0;
        }
        Fft(_re, _im);

        int bands = levels.Length;
        double fMin = 40, fMax = Math.Min(16000, sr * 0.45);
        double ratio = fMax / fMin;
        double binHz = (double)sr / FftSize;
        double norm = 1.0 / (FftSize * 0.25); // Vollaussteuerung (Sinus) => 1,0
        for (int b = 0; b < bands; b++)
        {
            double f0 = fMin * Math.Pow(ratio, (double)b / bands);
            double f1 = fMin * Math.Pow(ratio, (double)(b + 1) / bands);
            int lo = Math.Max(1, (int)Math.Floor(f0 / binHz));
            int hi = Math.Max(lo + 1, (int)Math.Ceiling(f1 / binHz));
            hi = Math.Min(hi, FftSize / 2);
            double peak = 0;
            for (int k = lo; k < hi; k++)
            {
                double m = Math.Sqrt(_re[k] * _re[k] + _im[k] * _im[k]) * norm;
                if (m > peak) peak = m;
            }
            double center = Math.Sqrt(f0 * f1);
            double db = 20 * Math.Log10(peak + 1e-9) + 3.0 * Math.Log2(center / 700.0); // +3 dB/Oktave: Höhen sind sonst kaum sichtbar
            levels[b] = (float)Math.Clamp((db + 62) / 52, 0, 1);
        }
        return true;
    }

    private void Fft(double[] re, double[] im)
    {
        int n = FftSize;
        for (int i = 0; i < n; i++)
        {
            int j = _rev[i];
            if (j > i)
            {
                (re[i], re[j]) = (re[j], re[i]);
                (im[i], im[j]) = (im[j], im[i]);
            }
        }
        for (int len = 2; len <= n; len <<= 1)
        {
            double ang = -2 * Math.PI / len;
            double wr = Math.Cos(ang), wi = Math.Sin(ang);
            for (int i = 0; i < n; i += len)
            {
                double cr = 1, ci = 0;
                for (int k = 0; k < len / 2; k++)
                {
                    int u = i + k, v = i + k + len / 2;
                    double tr = re[v] * cr - im[v] * ci;
                    double ti = re[v] * ci + im[v] * cr;
                    re[v] = re[u] - tr; im[v] = im[u] - ti;
                    re[u] += tr; im[u] += ti;
                    double ncr = cr * wr - ci * wi;
                    ci = cr * wi + ci * wr;
                    cr = ncr;
                }
            }
        }
    }
}

/// <summary>Balkenzustand für die LED-Anzeige: schneller Anstieg, weiches Abfallen, kurz haltende Spitzenmarker.</summary>
public sealed class BarSmoother
{
    private readonly float[] _values;
    private readonly float[] _peaks;
    private readonly float[] _hold;

    public BarSmoother(int bars)
    {
        _values = new float[bars];
        _peaks = new float[bars];
        _hold = new float[bars];
    }

    public int Count => _values.Length;
    public IReadOnlyList<float> Values => _values;
    public IReadOnlyList<float> Peaks => _peaks;

    /// <summary>Balken fallen bei Pause in ca. 0,8 s auf 0; Spitzen halten 0,45 s und sinken dann in ca. 1,6 s.</summary>
    public void Update(float[] targets, double dt)
    {
        float fall = (float)(dt * 1.25);
        float peakFall = (float)(dt * 0.6);
        for (int i = 0; i < _values.Length; i++)
        {
            float t = i < targets.Length ? targets[i] : 0;
            _values[i] = t >= _values[i] ? t : Math.Max(t, _values[i] - fall);
            if (_values[i] >= _peaks[i]) { _peaks[i] = _values[i]; _hold[i] = 0.45f; }
            else if (_hold[i] > 0) _hold[i] -= (float)dt;
            else _peaks[i] = Math.Max(_values[i], _peaks[i] - peakFall);
        }
    }

    /// <summary>true, wenn alles auf 0 ausgelaufen ist (dann muss nicht mehr gezeichnet werden).</summary>
    public bool IsSettled
    {
        get
        {
            for (int i = 0; i < _values.Length; i++)
                if (_values[i] > 0.001f || _peaks[i] > 0.001f) return false;
            return true;
        }
    }
}

/// <summary>Gemeinsame Equalizer-Einstellung (Oberfläche schreibt, Audio-Thread liest).</summary>
public sealed class EqualizerSettings
{
    private readonly object _lock = new();
    private double[] _gains = new double[EqualizerPresets.Bands];
    private int _version;

    public volatile bool Enabled = true;

    public int Version => Volatile.Read(ref _version);

    public double[] Gains
    {
        get { lock (_lock) return (double[])_gains.Clone(); }
        set
        {
            lock (_lock) _gains = EqualizerPresets.Sanitize(value);
            Interlocked.Increment(ref _version);
        }
    }
}
