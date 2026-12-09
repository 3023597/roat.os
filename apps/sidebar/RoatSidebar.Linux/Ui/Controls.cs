using Avalonia;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Threading;

namespace RoatSidebar.Ui;

/// <summary>Farben und Schriften wie in der Windows-Fassung (Tokens.xaml, Theme „ROAT Classic Turquoise“).</summary>
public static class Farben
{
    public static Color Accent = Color.Parse("#35C9CE");
    public static IBrush AccentBrush => new SolidColorBrush(Accent);
    public static readonly IBrush AccentSoft = new SolidColorBrush(Color.Parse("#258F9A"));
    public static readonly IBrush Surface = new SolidColorBrush(Color.Parse("#C207131C"));
    public static readonly IBrush SurfaceBorder = new SolidColorBrush(Color.Parse("#BF245B68"));
    public static readonly IBrush TextPrimary = new SolidColorBrush(Color.Parse("#E7F5F7"));
    public static readonly IBrush TextSecondary = new SolidColorBrush(Color.Parse("#91ADB5"));
    public static readonly IBrush Carrier = new SolidColorBrush(Color.Parse("#7A04090D"));
    public static readonly FontFamily Font = new("Selawik, Segoe UI, Noto Sans, sans-serif");
    public static readonly FontFamily Classic = new("Georgia, DejaVu Serif, serif");

    public static void SetAccent(string hex)
    {
        if (Color.TryParse(hex, out var c)) Accent = c;
    }
}

/// <summary>Kleine Verlaufsgrafik (letzte 60 Werte) wie „SparkGraph“ unter Windows.</summary>
public sealed class SparkGraph : Control
{
    private readonly Queue<double> _values = new();
    public double Maximum { get; set; } = 100;
    public int Capacity { get; set; } = 60;

    public void Push(double v)
    {
        _values.Enqueue(v);
        while (_values.Count > Capacity) _values.Dequeue();
        InvalidateVisual();
    }

    public override void Render(DrawingContext dc)
    {
        double w = Bounds.Width, h = Bounds.Height;
        if (w < 4 || h < 4 || _values.Count < 2) return;
        var pts = _values.ToArray();
        double step = w / (Capacity - 1);
        double x0 = w - (pts.Length - 1) * step;
        var geo = new StreamGeometry();
        using (var g = geo.Open())
        {
            g.BeginFigure(new Point(x0, h), true);
            for (int i = 0; i < pts.Length; i++)
                g.LineTo(new Point(x0 + i * step, h - Math.Clamp(pts[i] / Maximum, 0, 1) * (h - 2)));
            g.LineTo(new Point(w, h));
            g.EndFigure(true);
        }
        var fill = new LinearGradientBrush
        {
            StartPoint = new RelativePoint(0, 0, RelativeUnit.Relative), EndPoint = new RelativePoint(0, 1, RelativeUnit.Relative),
            GradientStops = { new GradientStop(Color.FromArgb(110, Farben.Accent.R, Farben.Accent.G, Farben.Accent.B), 0), new GradientStop(Color.FromArgb(10, Farben.Accent.R, Farben.Accent.G, Farben.Accent.B), 1) }
        };
        dc.DrawGeometry(fill, new Pen(Farben.AccentBrush, 1.4), geo);
    }
}

/// <summary>Analoge Uhr im klassischen Stil (Ziffernblatt, Minutenstriche, römische Ziffern, Sekundenzeiger im Akzent).</summary>
public sealed class ClockFace : Control
{
    private static readonly string[] Roman = { "XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI" };
    private readonly DispatcherTimer _timer = new() { Interval = TimeSpan.FromMilliseconds(250) };
    private int _lastSecond = -1;

    public ClockFace()
    {
        _timer.Tick += (_, _) =>
        {
            var s = DateTime.Now.Second;
            if (s != _lastSecond) { _lastSecond = s; InvalidateVisual(); }
        };
        AttachedToVisualTree += (_, _) => _timer.Start();
        DetachedFromVisualTree += (_, _) => _timer.Stop();
    }

    public override void Render(DrawingContext dc)
    {
        double size = Math.Min(Bounds.Width, Bounds.Height);
        if (size < 20) return;
        var c = new Point(Bounds.Width / 2, Bounds.Height / 2);
        double r = size / 2 - 2;
        var face = new RadialGradientBrush
        {
            GradientStops = { new GradientStop(Color.Parse("#20313A"), 0), new GradientStop(Color.Parse("#0A141A"), 1) }
        };
        dc.DrawEllipse(face, new Pen(Farben.SurfaceBorder, 2), c, r, r);
        dc.DrawEllipse(null, new Pen(new SolidColorBrush(Color.FromArgb(90, Farben.Accent.R, Farben.Accent.G, Farben.Accent.B)), 1), c, r - 4, r - 4);
        for (int i = 0; i < 60; i++)
        {
            double a = i * Math.PI / 30;
            bool hour = i % 5 == 0;
            double r1 = r - (hour ? 12 : 8), r2 = r - 5;
            dc.DrawLine(new Pen(hour ? Farben.TextPrimary : Farben.TextSecondary, hour ? 2 : 1),
                new Point(c.X + r1 * Math.Sin(a), c.Y - r1 * Math.Cos(a)), new Point(c.X + r2 * Math.Sin(a), c.Y - r2 * Math.Cos(a)));
        }
        if (r > 60)
        {
            for (int i = 0; i < 12; i++)
            {
                double a = i * Math.PI / 6, rr = r - 26;
                var ft = new FormattedText(Roman[i], System.Globalization.CultureInfo.InvariantCulture, FlowDirection.LeftToRight,
                    new Typeface(Farben.Classic), Math.Max(8, r / 8.5), Farben.TextSecondary);
                dc.DrawText(ft, new Point(c.X + rr * Math.Sin(a) - ft.Width / 2, c.Y - rr * Math.Cos(a) - ft.Height / 2));
            }
        }
        var now = DateTime.Now;
        void Hand(double angle, double length, double width, IBrush brush, double tail = 0)
        {
            var dir = new Vector(Math.Sin(angle), -Math.Cos(angle));
            dc.DrawLine(new Pen(brush, width, lineCap: PenLineCap.Round), c - dir * tail, c + dir * length);
        }
        Hand((now.Hour % 12 + now.Minute / 60.0) * Math.PI / 6, r * 0.5, 4.5, Farben.TextPrimary);
        Hand((now.Minute + now.Second / 60.0) * Math.PI / 30, r * 0.74, 3, Farben.TextPrimary);
        Hand(now.Second * Math.PI / 30, r * 0.82, 1.4, Farben.AccentBrush, r * 0.16);
        dc.DrawEllipse(Farben.AccentBrush, null, c, 4, 4);
    }
}
