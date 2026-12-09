using System.Globalization;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Media;
using LocalTune.Core.Services;

namespace LocalTune.Views;

/// <summary>Schmale Jahresleiste am rechten Rand der Titelliste (wie unter Windows): Klick oder Ziehen springt zum Jahr.</summary>
public sealed class YearTimelineBar : Control
{
    private const double TopPad = 10, BottomPad = 10, MaxSlot = 30, MinLabelHeight = 17;
    private IReadOnlyList<YearEntry> _years = Array.Empty<YearEntry>();
    private int? _current;
    private int _hover = -1;
    private bool _dragging;
    private int _lastRequested = int.MinValue;

    public IBrush LabelBrush { get; set; } = Brushes.Gray;
    public IBrush ActiveBrush { get; set; } = new SolidColorBrush(Color.Parse("#4A9EFF"));
    public IBrush StrongBrush { get; set; } = Brushes.White;
    public IBrush LineBrush { get; set; } = Brushes.DimGray;
    public IBrush HoverBrush { get; set; } = new SolidColorBrush(Color.Parse("#2A2A42"));

    public event EventHandler<int>? YearRequested;
    public bool NoDatesYet { get; set; }

    public YearTimelineBar()
    {
        Cursor = new Cursor(StandardCursorType.Hand);
        Width = 72;
    }

    public void SetYears(IReadOnlyList<YearEntry> years, int? current)
    {
        _years = years;
        _current = current;
        _hover = -1;
        InvalidateVisual();
    }

    public void SetCurrent(int? year)
    {
        if (_current == year) return;
        _current = year;
        InvalidateVisual();
    }

    private double SlotHeight() => _years.Count == 0 ? MaxSlot : Math.Min(MaxSlot, Math.Max(2, (Bounds.Height - TopPad - BottomPad) / _years.Count));

    private int IndexAt(double y) => _years.Count == 0 ? -1 : Math.Clamp((int)Math.Floor((y - TopPad) / SlotHeight()), 0, _years.Count - 1);

    protected override void OnPointerMoved(PointerEventArgs e)
    {
        base.OnPointerMoved(e);
        if (_years.Count == 0) return;
        int i = IndexAt(e.GetPosition(this).Y);
        if (i != _hover)
        {
            _hover = i;
            ToolTip.SetTip(this, i >= 0 ? $"{_years[i].Year} · {_years[i].Count:N0} Titel" : null);
            InvalidateVisual();
        }
        if (_dragging) Request(i);
    }

    protected override void OnPointerExited(PointerEventArgs e)
    {
        base.OnPointerExited(e);
        if (_hover != -1) { _hover = -1; InvalidateVisual(); }
    }

    protected override void OnPointerPressed(PointerPressedEventArgs e)
    {
        base.OnPointerPressed(e);
        if (_years.Count == 0 || !e.GetCurrentPoint(this).Properties.IsLeftButtonPressed) return;
        _dragging = true;
        _lastRequested = int.MinValue;
        e.Pointer.Capture(this);
        Request(IndexAt(e.GetPosition(this).Y));
        e.Handled = true;
    }

    protected override void OnPointerReleased(PointerReleasedEventArgs e)
    {
        base.OnPointerReleased(e);
        if (!_dragging) return;
        _dragging = false;
        e.Pointer.Capture(null);
        e.Handled = true;
    }

    private void Request(int index)
    {
        if (index < 0 || index >= _years.Count) return;
        int year = _years[index].Year;
        if (year == _lastRequested) return;
        _lastRequested = year;
        YearRequested?.Invoke(this, year);
    }

    public override void Render(DrawingContext dc)
    {
        double w = Bounds.Width, h = Bounds.Height;
        if (w < 10 || h < 10) return;
        dc.FillRectangle(Brushes.Transparent, new Rect(0, 0, w, h));
        var face = new Typeface("Selawik");
        double lineX = w - 12;
        if (_years.Count == 0)
        {
            if (NoDatesYet)
            {
                var hint = new FormattedText("Kein Datum\nbekannt", CultureInfo.CurrentUICulture, FlowDirection.LeftToRight, face, 10.5, LabelBrush)
                    { MaxTextWidth = w - 12, TextAlignment = TextAlignment.Center };
                dc.DrawText(hint, new Point(6, TopPad));
            }
            return;
        }
        double slot = SlotHeight();
        int labelEvery = Math.Max(1, (int)Math.Ceiling(MinLabelHeight / slot));
        double lastY = TopPad + (_years.Count - 1) * slot + slot / 2;
        dc.DrawLine(new Pen(LineBrush, 1), new Point(lineX, TopPad + slot / 2), new Point(lineX, lastY));
        for (int i = 0; i < _years.Count; i++)
        {
            double cy = TopPad + i * slot + slot / 2;
            bool isCurrent = _current == _years[i].Year;
            bool isHover = i == _hover;
            bool labelled = i % labelEvery == 0 || isCurrent || isHover;
            if (isHover)
                dc.DrawRectangle(HoverBrush, null, new Rect(2, cy - Math.Min(slot, MinLabelHeight) / 2, w - 4, Math.Min(slot, MinLabelHeight)), 4, 4);
            double r = isCurrent ? 4 : labelled ? 2.5 : 1.5;
            dc.DrawEllipse(isCurrent ? ActiveBrush : LineBrush, null, new Point(lineX, cy), r, r);
            if (!labelled) continue;
            var ft = new FormattedText(_years[i].Year.ToString(CultureInfo.InvariantCulture), CultureInfo.InvariantCulture,
                FlowDirection.LeftToRight, new Typeface(face.FontFamily, FontStyle.Normal, isCurrent ? FontWeight.SemiBold : FontWeight.Normal),
                isCurrent ? 12.5 : 11.5, isCurrent ? ActiveBrush : isHover ? StrongBrush : LabelBrush);
            dc.DrawText(ft, new Point(lineX - 10 - ft.Width, cy - ft.Height / 2));
        }
    }
}
