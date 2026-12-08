using Avalonia;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Threading;
using LocalTune.Core.Services;

namespace LocalTune.Views;

/// <summary>
/// LED-Spektrumanzeige wie unter Windows: Balken aus Segmenten (Grautöne, nur oben Richtung Rot),
/// Spitzenmarker halten kurz und fallen langsam. Läuft nur, solange Audio fließt oder die Balken auslaufen.
/// </summary>
public sealed class SpectrumView : Control
{
    public static readonly StyledProperty<SpectrumAnalyzer?> AnalyzerProperty =
        AvaloniaProperty.Register<SpectrumView, SpectrumAnalyzer?>(nameof(Analyzer));
    public static readonly StyledProperty<bool> ActiveProperty =
        AvaloniaProperty.Register<SpectrumView, bool>(nameof(Active), true);

    private const double SegmentHeight = 3, SegmentGap = 1.5, Pad = 6, BarGap = 2;
    private static readonly IBrush Bg = new SolidColorBrush(Color.FromRgb(0x0C, 0x0C, 0x0D));
    private static readonly IPen BorderPen = new Pen(new SolidColorBrush(Color.FromRgb(0x34, 0x34, 0x37)), 1);
    private static readonly IBrush OffBrush = new SolidColorBrush(Color.FromRgb(0x1A, 0x1A, 0x1C));
    private static readonly IBrush PeakBrush = new SolidColorBrush(Color.FromRgb(0xE6, 0xE6, 0xE8));
    private static readonly IBrush BaselineBrush = new SolidColorBrush(Color.FromRgb(0x4A, 0x4A, 0x4E));

    private readonly DispatcherTimer _timer = new(DispatcherPriority.Render) { Interval = TimeSpan.FromMilliseconds(33) };
    private BarSmoother _smoother = new(22);
    private float[] _levels = new float[22];
    private long _lastTicks;
    private IBrush[] _segmentBrushes = Array.Empty<IBrush>();

    public SpectrumView()
    {
        _timer.Tick += (_, _) => Tick();
        AttachedToVisualTree += (_, _) => { _lastTicks = System.Diagnostics.Stopwatch.GetTimestamp(); _timer.Start(); };
        DetachedFromVisualTree += (_, _) => _timer.Stop();
    }

    public SpectrumAnalyzer? Analyzer { get => GetValue(AnalyzerProperty); set => SetValue(AnalyzerProperty, value); }
    public bool Active { get => GetValue(ActiveProperty); set => SetValue(ActiveProperty, value); }

    private void Tick()
    {
        long now = System.Diagnostics.Stopwatch.GetTimestamp();
        double dt = Math.Clamp((now - _lastTicks) / (double)System.Diagnostics.Stopwatch.Frequency, 0.001, 0.2);
        _lastTicks = now;
        bool live = false;
        if (Active && IsEffectivelyVisible && Analyzer != null) live = Analyzer.GetLevels(_levels);
        else Array.Clear(_levels);
        if (!live && _smoother.IsSettled) return;
        _smoother.Update(_levels, dt);
        InvalidateVisual();
    }

    public override void Render(DrawingContext dc)
    {
        double w = Bounds.Width, h = Bounds.Height;
        if (w < 10 || h < 10) return;
        dc.DrawRectangle(Bg, BorderPen, new Rect(0.5, 0.5, w - 1, h - 1), 4, 4);
        int bars = _smoother.Count;
        int segs = Math.Max(3, (int)((h - 2 * Pad - 4) / (SegmentHeight + SegmentGap)));
        double barW = Math.Max(2, (w - 2 * Pad - BarGap * (bars - 1)) / bars);
        if (_segmentBrushes.Length != segs)
        {
            _segmentBrushes = new IBrush[segs];
            for (int s = 0; s < segs; s++) _segmentBrushes[s] = new SolidColorBrush(SegmentColor(segs <= 1 ? 0 : (double)s / (segs - 1)));
        }
        double bottom = h - Pad - 3;
        for (double x = Pad; x < w - Pad; x += 4) dc.FillRectangle(BaselineBrush, new Rect(x, h - Pad, 2, 1.5));
        var values = _smoother.Values;
        var peaks = _smoother.Peaks;
        for (int b = 0; b < bars; b++)
        {
            double x = Pad + b * (barW + BarGap);
            int lit = (int)Math.Round(values[b] * segs);
            int peakSeg = (int)Math.Round(peaks[b] * segs) - 1;
            for (int s = 0; s < segs; s++)
            {
                double y = bottom - (s + 1) * (SegmentHeight + SegmentGap) + SegmentGap;
                var brush = s < lit ? _segmentBrushes[s] : (s == peakSeg && peakSeg >= lit ? PeakBrush : OffBrush);
                dc.FillRectangle(brush, new Rect(x, y, barW, SegmentHeight));
            }
        }
    }

    private static Color SegmentColor(double t)
    {
        (double at, Color c)[] stops =
        {
            (0.00, Color.FromRgb(0x4E, 0x4E, 0x53)), (0.60, Color.FromRgb(0x9A, 0x9A, 0xA0)),
            (0.82, Color.FromRgb(0xD2, 0xD2, 0xD6)), (0.92, Color.FromRgb(0xD9, 0x8A, 0x80)),
            (1.00, Color.FromRgb(0xE5, 0x39, 0x35)),
        };
        for (int i = 1; i < stops.Length; i++)
        {
            if (t <= stops[i].at)
            {
                double k = (t - stops[i - 1].at) / (stops[i].at - stops[i - 1].at);
                var a = stops[i - 1].c; var b = stops[i].c;
                return Color.FromRgb((byte)(a.R + (b.R - a.R) * k), (byte)(a.G + (b.G - a.G) * k), (byte)(a.B + (b.B - a.B) * k));
            }
        }
        return stops[^1].c;
    }
}
