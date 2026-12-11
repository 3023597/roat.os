using System.Globalization;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.Primitives;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Threading;
using RoatSidebar.Core;

namespace RoatSidebar.Ui;

/// <summary>Die Sidebar: randloses Fenster am Bildschirmrand mit Kacheln im Türkis-Glass-Stil.</summary>
public sealed class SidebarWindow : Window
{
    private SidebarConfig _cfg;
    private readonly SystemSensors _sensors = new();
    private readonly DispatcherTimer _fast = new() { Interval = TimeSpan.FromSeconds(1) };
    private readonly DispatcherTimer _slow = new() { Interval = TimeSpan.FromSeconds(30) };
    private readonly StackPanel _stack = new();
    private readonly Dictionary<string, Action> _updaters = new();
    private FileSystemWatcher? _feedWatcher;
    private IntPtr _xid;
    private static readonly CultureInfo De = CultureInfo.GetCultureInfo("de-DE");

    public SidebarWindow(SidebarConfig cfg)
    {
        _cfg = cfg;
        Farben.SetAccent(cfg.AccentHex);
        Title = "ROAT's Sidebar";
        SystemDecorations = SystemDecorations.None;
        ShowInTaskbar = false;
        CanResize = false;
        Background = Brushes.Transparent;
        TransparencyLevelHint = new[] { WindowTransparencyLevel.Transparent, WindowTransparencyLevel.None };
        FontFamily = Farben.Font;
        Icon = new WindowIcon(Avalonia.Platform.AssetLoader.Open(new Uri("avares://RoatSidebar.Linux/Assets/roat-sidebar.ico")));

        var carrier = new Border
        {
            Background = Farben.Carrier, CornerRadius = new CornerRadius(16), Padding = new Thickness(4),
            Margin = new Thickness(6, 8, 8, 8), Child = new ScrollViewer { Content = _stack, VerticalScrollBarVisibility = ScrollBarVisibility.Hidden },
        };
        Content = carrier;
        ContextMenu = BuildMenu();
        Build();

        _fast.Tick += (_, _) => { foreach (var k in new[] { "cpu", "gpu", "ram", "network" }) if (_updaters.TryGetValue(k, out var u)) u(); };
        _slow.Tick += (_, _) => { foreach (var k in new[] { "weather", "audio", "power", "calendar" }) if (_updaters.TryGetValue(k, out var u)) u(); };
        _fast.Start();
        _slow.Start();
        WatchFeed();
        Opened += (_, _) => Place();
        Screens.Changed += (_, _) => Place();
    }

    // ── Platzierung am Rand ─────────────────────────────────────────────────
    private void Place()
    {
        var screen = ChosenScreen();
        if (screen == null) return;
        var area = screen.WorkingArea;          // physische Pixel
        double scale = screen.Scaling;
        int w = (int)Math.Round(_cfg.SidebarWidth * scale);
        bool right = _cfg.Edge == "Right";
        Width = _cfg.SidebarWidth;
        Height = area.Height / scale;
        Position = new PixelPoint(right ? area.Right - w : area.X, area.Y);
        _xid = TryGetPlatformHandle()?.Handle ?? IntPtr.Zero;
        if (_cfg.DockMode == "AppBar" && _xid != IntPtr.Zero)
        {
            // Struts zählen vom Rand des gesamten Desktops (alle Monitore), nicht vom einzelnen Monitor
            int links = Screens.All.Min(s => s.Bounds.X), rechts = Screens.All.Max(s => s.Bounds.Right);
            // Ein Streifen lässt sich nur am äußeren Rand des Gesamtdesktops reservieren. Liegt der gewählte Rand
            // zwischen zwei Bildschirmen, würde die Reservierung den Nachbarbildschirm überdecken → dann schwebend.
            bool aussen = right ? screen.Bounds.Right >= rechts : screen.Bounds.X <= links;
            if (aussen)
            {
                int fromEdge = right ? rechts - (area.Right - w) : area.X + w - links;
                X11Dock.Reserve(_xid, right, fromEdge, area.Y, area.Bottom - 1);
            }
            else X11Dock.Release(_xid);
        }
        else X11Dock.Release(_xid);
    }

    private static string ScreenKey(Avalonia.Platform.Screen s) => $"{s.Bounds.Width}x{s.Bounds.Height}@{s.Bounds.X},{s.Bounds.Y}";

    /// <summary>Gewählter Bildschirm; passt die Position nicht mehr, zählt die Größe; sonst der Hauptbildschirm.</summary>
    private Avalonia.Platform.Screen? ChosenScreen()
    {
        var alle = Screens.All;
        if (!string.IsNullOrEmpty(_cfg.Monitor))
        {
            var genau = alle.FirstOrDefault(s => ScreenKey(s) == _cfg.Monitor);
            if (genau != null) return genau;
            var groesse = _cfg.Monitor.Split('@')[0];
            var gleich = alle.Where(s => $"{s.Bounds.Width}x{s.Bounds.Height}" == groesse).ToList();
            if (gleich.Count == 1) return gleich[0];
        }
        return Screens.Primary ?? alle.FirstOrDefault();
    }

    /// <summary>Vor dem ersten Anzeigen als Dock markieren (danach würde der Fenstermanager es nicht mehr beachten).</summary>
    public void PrepareDock()
    {
        if (_cfg.DockMode != "AppBar") return;
        var h = TryGetPlatformHandle()?.Handle ?? IntPtr.Zero;
        if (h != IntPtr.Zero) X11Dock.MarkAsDock(h);
    }

    // ── Kacheln ─────────────────────────────────────────────────────────────
    private void Build()
    {
        _stack.Children.Clear();
        _updaters.Clear();
        _stack.Spacing = _cfg.TileGap;
        foreach (var w in _cfg.Widgets.Where(w => w.Visible))
        {
            Control? tile = w.Id switch
            {
                "weather" => WeatherTile(), "clock" => ClockTile(), "cpu" => CpuTile(), "gpu" => GpuTile(), "ram" => RamTile(),
                "network" => NetworkTile(), "power" => PowerTile(), "calendar" => CalendarTile(), "audio" => AudioTile(),
                "quicklaunch" => QuickLaunchTile(), _ => null,
            };
            if (tile != null) _stack.Children.Add(tile);
        }
        foreach (var u in _updaters.Values) u();
    }

    private static Border Tile(string title, Control content)
    {
        var p = new StackPanel { Spacing = 4 };
        p.Children.Add(new TextBlock { Text = title.ToUpperInvariant(), FontSize = 10.5, FontWeight = FontWeight.SemiBold, Foreground = Farben.TextSecondary, LetterSpacing = 0.6 });
        p.Children.Add(content);
        return new Border
        {
            Background = Farben.Surface, BorderBrush = Farben.SurfaceBorder, BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(12), Padding = new Thickness(12, 10, 12, 11), Child = p,
        };
    }

    private static TextBlock Value(double size = 22) => new() { FontSize = size, Foreground = Farben.TextPrimary, FontWeight = FontWeight.Light };
    private static TextBlock Small(string t = "") => new() { Text = t, FontSize = 11.5, Foreground = Farben.TextSecondary, TextTrimming = TextTrimming.CharacterEllipsis };

    private static ProgressBar Bar() => new()
    {
        Minimum = 0, Maximum = 100, Height = 4, MinHeight = 4, Foreground = Farben.AccentBrush,
        Background = new SolidColorBrush(Color.FromArgb(40, 255, 255, 255)), CornerRadius = new CornerRadius(2),
    };

    private Control WeatherTile()
    {
        var list = new StackPanel { Spacing = 6 };
        _updaters["weather"] = () =>
        {
            list.Children.Clear();
            var feed = WeatherFeed.Read();
            var wanted = _cfg.WeatherLocations.Count > 0 ? _cfg.WeatherLocations : feed.Take(4).Select(f => f.Name).ToList();
            if (wanted.Count == 0)
            {
                list.Children.Add(Small("Noch keine Daten – Roberts Wetter öffnen."));
                return;
            }
            foreach (var name in wanted.Take(4))
            {
                var e = feed.FirstOrDefault(f => WeatherFeed.NormalizeName(f.Name) == WeatherFeed.NormalizeName(name));
                bool ok = e != null && !e.IsStale(DateTimeOffset.Now) && e.Temp.HasValue;
                var row = new Grid { ColumnDefinitions = new ColumnDefinitions("Auto,*,Auto") };
                row.Children.Add(new TextBlock { Text = ok ? e!.Symbol : "–", FontSize = 24, Width = 34, Foreground = Farben.TextPrimary, VerticalAlignment = VerticalAlignment.Center });
                var mid = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
                mid.Children.Add(new TextBlock { Text = name, FontSize = 12.5, Foreground = Farben.TextPrimary, TextTrimming = TextTrimming.CharacterEllipsis });
                mid.Children.Add(Small(ok ? e!.Text + (e.Wind is double w ? $" · {w:0} km/h {e.WindDirection}" : "") + (e.IsTest ? " · TEST" : "") : "n/v"));
                Grid.SetColumn(mid, 1);
                row.Children.Add(mid);
                var t = new TextBlock { Text = ok ? $"{e!.Temp:0}°" : "n/v", FontSize = 22, Foreground = Farben.TextPrimary, VerticalAlignment = VerticalAlignment.Center };
                Grid.SetColumn(t, 2);
                row.Children.Add(t);
                if (ok && (e!.FeelsLike.HasValue || e.Humidity.HasValue))
                    ToolTip.SetTip(row, $"gefühlt {e.FeelsLike:0} °C · Luftfeuchte {e.Humidity:0} %\nStand {e.Updated?.ToLocalTime():HH:mm}");
                list.Children.Add(row);
            }
        };
        var tile = Tile("Wetter", list);
        tile.Cursor = new Cursor(StandardCursorType.Hand);
        tile.PointerPressed += (_, e) => { if (e.GetCurrentPoint(tile).Properties.IsLeftButtonPressed) Shell.Start("roat-wetter"); };
        return tile;
    }

    private Control ClockTile()
    {
        var p = new StackPanel { Spacing = 6 };
        var face = new ClockFace { Height = Math.Max(140, _cfg.SidebarWidth - 70), HorizontalAlignment = HorizontalAlignment.Stretch };
        var time = new TextBlock { FontSize = 30, FontWeight = FontWeight.Light, Foreground = Farben.TextPrimary, HorizontalAlignment = HorizontalAlignment.Center };
        var date = Small();
        date.HorizontalAlignment = HorizontalAlignment.Center;
        p.Children.Add(face);
        p.Children.Add(time);
        p.Children.Add(date);
        var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        void Upd() { var n = DateTime.Now; time.Text = n.ToString("HH:mm", De); date.Text = n.ToString("dddd, d. MMMM yyyy", De); }
        t.Tick += (_, _) => Upd();
        t.Start();
        Upd();
        return Tile("Uhr", p);
    }

    private Control CpuTile()
    {
        var v = Value();
        var sub = Small(_sensors.CpuName);
        var g = new SparkGraph { Height = 34 };
        var p = new StackPanel { Spacing = 3 };
        p.Children.Add(v);
        p.Children.Add(sub);
        p.Children.Add(g);
        _updaters["cpu"] = () =>
        {
            var (load, temp) = _sensors.Cpu();
            v.Text = $"{load:0} %" + (temp is double t ? $"   {t:0} °C" : "");
            g.Push(load);
        };
        return Tile("Prozessor", p);
    }

    private Control GpuTile()
    {
        var v = Value();
        var sub = Small();
        var bar = Bar();
        var g = new SparkGraph { Height = 34 };
        var p = new StackPanel { Spacing = 3 };
        p.Children.Add(v);
        p.Children.Add(sub);
        p.Children.Add(g);
        p.Children.Add(bar);
        var tile = Tile("Grafikkarte", p);
        _updaters["gpu"] = () =>
        {
            var gpu = _sensors.Gpu();
            if (gpu == null) { v.Text = "n/v"; sub.Text = "keine Sensordaten"; return; }
            v.Text = $"{gpu.Load:0} %" + (gpu.Temp is double t ? $"   {t:0} °C" : "");
            sub.Text = gpu.Name + (gpu.PowerW is double w ? $" · {w:0} W" : "") +
                       (gpu.VramTotal > 0 ? $" · VRAM {gpu.VramUsed / 1073741824.0:0.0}/{gpu.VramTotal / 1073741824.0:0} GB" : "");
            bar.Value = gpu.VramTotal > 0 ? 100.0 * gpu.VramUsed / gpu.VramTotal : 0;
            g.Push(gpu.Load);
        };
        return tile;
    }

    private Control RamTile()
    {
        var v = Value();
        var sub = Small();
        var bar = Bar();
        var p = new StackPanel { Spacing = 4 };
        p.Children.Add(v);
        p.Children.Add(sub);
        p.Children.Add(bar);
        _updaters["ram"] = () =>
        {
            var (used, total) = _sensors.Memory();
            if (total <= 0) { v.Text = "n/v"; return; }
            double pct = 100.0 * used / total;
            v.Text = $"{pct:0} %";
            sub.Text = $"{used / 1073741824.0:0.0} von {total / 1073741824.0:0} GB belegt";
            bar.Value = pct;
        };
        return Tile("Arbeitsspeicher", p);
    }

    private Control NetworkTile()
    {
        var down = Value(16);
        var up = Value(16);
        var g = new SparkGraph { Height = 30, Maximum = 1 };
        var p = new StackPanel { Spacing = 2 };
        p.Children.Add(down);
        p.Children.Add(up);
        p.Children.Add(g);
        double max = 125_000;
        _updaters["network"] = () =>
        {
            var (d, u) = _sensors.Network();
            down.Text = "↓ " + ProcParse.Rate(d);
            up.Text = "↑ " + ProcParse.Rate(u);
            max = Math.Max(max * 0.995, Math.Max(d, 125_000));
            g.Push(d / max);
        };
        return Tile("Netzwerk", p);
    }

    private Control PowerTile()
    {
        var box = new ComboBox { HorizontalAlignment = HorizontalAlignment.Stretch, ItemsSource = new[] { "Energie sparen", "Ausbalanciert", "Höchstleistung" } };
        string[] keys = { "power-saver", "balanced", "performance" };
        bool updating = false;
        box.SelectionChanged += (_, _) => { if (!updating && box.SelectedIndex >= 0) Shell.Start("powerprofilesctl", "set", keys[box.SelectedIndex]); };
        _updaters["power"] = () =>
        {
            var cur = Shell.Run("powerprofilesctl", "get").Trim();
            updating = true;
            box.SelectedIndex = Array.IndexOf(keys, cur);
            updating = false;
            box.IsEnabled = cur.Length > 0;
        };
        return Tile("Energie", box);
    }

    private Control CalendarTile()
    {
        var grid = new UniformGrid { Columns = 8 };
        var head = Small();
        var p = new StackPanel { Spacing = 4 };
        p.Children.Add(head);
        p.Children.Add(grid);
        _updaters["calendar"] = () =>
        {
            var today = DateTime.Today;
            head.Text = today.ToString("MMMM yyyy", De);
            grid.Children.Clear();
            foreach (var d in new[] { "KW", "Mo", "Di", "Mi", "Do", "Fr", "Sa", "So" })
                grid.Children.Add(new TextBlock { Text = d, FontSize = 10, Foreground = Farben.TextSecondary, HorizontalAlignment = HorizontalAlignment.Center });
            var first = new DateTime(today.Year, today.Month, 1);
            int offset = ((int)first.DayOfWeek + 6) % 7;
            var start = first.AddDays(-offset);
            for (int week = 0; week < 6; week++)
            {
                var monday = start.AddDays(week * 7);
                if (week > 3 && monday.Month != today.Month) break;
                grid.Children.Add(new TextBlock { Text = ISOWeek.GetWeekOfYear(monday).ToString(), FontSize = 10, Foreground = Farben.AccentSoft, HorizontalAlignment = HorizontalAlignment.Center });
                for (int i = 0; i < 7; i++)
                {
                    var day = monday.AddDays(i);
                    var tb = new TextBlock
                    {
                        Text = day.Day.ToString(), FontSize = 11.5, HorizontalAlignment = HorizontalAlignment.Center,
                        Foreground = day.Month == today.Month ? Farben.TextPrimary : Farben.TextSecondary,
                        FontWeight = day == today ? FontWeight.Bold : FontWeight.Normal,
                    };
                    grid.Children.Add(day == today
                        ? new Border { Child = tb, Background = Farben.AccentSoft, CornerRadius = new CornerRadius(4) }
                        : tb);
                }
            }
        };
        return Tile("Kalender", p);
    }

    private Control AudioTile()
    {
        var name = Small();
        var slider = new Slider { Minimum = 0, Maximum = 100 };
        var mute = new ToggleButton { Content = "🔇", Padding = new Thickness(6, 2) };
        var row = new Grid { ColumnDefinitions = new ColumnDefinitions("*,Auto") };
        row.Children.Add(slider);
        Grid.SetColumn(mute, 1);
        row.Children.Add(mute);
        bool updating = false;
        slider.PropertyChanged += (_, e) =>
        {
            if (e.Property == RangeBase.ValueProperty && !updating)
                Shell.Start("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", (slider.Value / 100.0).ToString("0.00", CultureInfo.InvariantCulture));
        };
        mute.IsCheckedChanged += (_, _) => { if (!updating) Shell.Start("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", mute.IsChecked == true ? "1" : "0"); };
        _updaters["audio"] = () =>
        {
            var v = ProcParse.WpctlVolume(Shell.Run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"));
            var info = Shell.Run("wpctl", "inspect", "@DEFAULT_AUDIO_SINK@");
            var desc = info.Split('\n').FirstOrDefault(l => l.Contains("node.description"))?.Split('"').ElementAtOrDefault(1);
            updating = true;
            if (v is { } x) { slider.Value = Math.Round(x.Volume * 100); mute.IsChecked = x.Muted; }
            name.Text = desc ?? "Standard-Ausgabe";
            updating = false;
        };
        var p = new StackPanel { Spacing = 4 };
        p.Children.Add(name);
        p.Children.Add(row);
        return Tile("Lautstärke", p);
    }

    private Control QuickLaunchTile()
    {
        var wrap = new WrapPanel();
        foreach (var id in _cfg.QuickLaunch)
        {
            var app = Shell.FindDesktop(id);
            if (app == null) continue;
            var b = new Button
            {
                Content = new TextBlock { Text = app.Name, FontSize = 11, TextTrimming = TextTrimming.CharacterEllipsis, MaxWidth = 100 },
                Margin = new Thickness(0, 0, 6, 6), Padding = new Thickness(8, 4),
                Background = new SolidColorBrush(Color.FromArgb(40, Farben.Accent.R, Farben.Accent.G, Farben.Accent.B)), Foreground = Farben.TextPrimary,
            };
            ToolTip.SetTip(b, app.Name);
            b.Click += (_, _) => Shell.Launch(app.Id);
            wrap.Children.Add(b);
        }
        return Tile("Schnellstart", wrap);
    }

    // ── Wetter-Feed sofort neu lesen, wenn Roberts Wetter schreibt ───────────
    private void WatchFeed()
    {
        try
        {
            var dir = Path.GetDirectoryName(WeatherFeed.FilePath)!;
            Directory.CreateDirectory(dir);
            _feedWatcher = new FileSystemWatcher(dir, "feed.json") { NotifyFilter = NotifyFilters.LastWrite | NotifyFilters.FileName, EnableRaisingEvents = true };
            void Neu(object? s, FileSystemEventArgs e) => Dispatcher.UIThread.Post(() => { if (_updaters.TryGetValue("weather", out var u)) u(); });
            _feedWatcher.Changed += Neu;
            _feedWatcher.Created += Neu;
            _feedWatcher.Renamed += (s, e) => Neu(s, e);
        }
        catch (Exception) { }
    }

    // ── Menü (Rechtsklick) ──────────────────────────────────────────────────
    private ContextMenu BuildMenu()
    {
        var menu = new ContextMenu();
        menu.Opening += (_, _) =>
        {
            menu.Items.Clear();
            var kacheln = new MenuItem { Header = "Kacheln" };
            var namen = new Dictionary<string, string>
            {
                ["weather"] = "Wetter", ["clock"] = "Uhr", ["cpu"] = "Prozessor", ["gpu"] = "Grafikkarte", ["ram"] = "Arbeitsspeicher",
                ["network"] = "Netzwerk", ["power"] = "Energie", ["calendar"] = "Kalender", ["audio"] = "Lautstärke", ["quicklaunch"] = "Schnellstart",
            };
            foreach (var w in _cfg.Widgets)
            {
                var item = new MenuItem { Header = namen.GetValueOrDefault(w.Id, w.Id), ToggleType = MenuItemToggleType.CheckBox, IsChecked = w.Visible };
                item.Click += (_, _) => { w.Visible = !w.Visible; Save(); Build(); };
                kacheln.Items.Add(item);
            }
            menu.Items.Add(kacheln);
            var breite = new MenuItem { Header = "Breite" };
            foreach (var (t, v) in new[] { ("Schmal", 220.0), ("Normal", 260.0), ("Breit", 320.0) })
            {
                var item = new MenuItem { Header = t, ToggleType = MenuItemToggleType.Radio, IsChecked = Math.Abs(_cfg.SidebarWidth - v) < 1 };
                item.Click += (_, _) => { _cfg.SidebarWidth = v; Save(); Build(); Place(); };
                breite.Items.Add(item);
            }
            menu.Items.Add(breite);
            var bildschirm = new MenuItem { Header = "Bildschirm" };
            var haupt = new MenuItem { Header = "Hauptbildschirm", ToggleType = MenuItemToggleType.Radio, IsChecked = string.IsNullOrEmpty(_cfg.Monitor) };
            haupt.Click += (_, _) => { _cfg.Monitor = ""; Save(); Place(); };
            bildschirm.Items.Add(haupt);
            var aktuell = ChosenScreen();
            int nr = 1;
            foreach (var s in Screens.All.OrderBy(s => s.Bounds.X).ThenBy(s => s.Bounds.Y))
            {
                var key = ScreenKey(s);
                string art = s.Bounds.Height > s.Bounds.Width ? "hochkant" : "quer";
                string text = $"Bildschirm {nr++}: {s.Bounds.Width} × {s.Bounds.Height}, {art}" + (s.IsPrimary ? " (Haupt)" : "");
                var item = new MenuItem { Header = text, ToggleType = MenuItemToggleType.Radio,
                    IsChecked = !string.IsNullOrEmpty(_cfg.Monitor) && aktuell != null && ScreenKey(aktuell) == key };
                item.Click += (_, _) => { _cfg.Monitor = key; Save(); Place(); };
                bildschirm.Items.Add(item);
            }
            menu.Items.Add(bildschirm);
            var rand = new MenuItem { Header = _cfg.Edge == "Right" ? "An den linken Rand" : "An den rechten Rand" };
            rand.Click += (_, _) => { _cfg.Edge = _cfg.Edge == "Right" ? "Left" : "Right"; Save(); Place(); };
            menu.Items.Add(rand);
            var dock = new MenuItem { Header = "Platz am Rand reservieren (andocken)", ToggleType = MenuItemToggleType.CheckBox, IsChecked = _cfg.DockMode == "AppBar" };
            dock.Click += (_, _) => { _cfg.DockMode = _cfg.DockMode == "AppBar" ? "Schwebend" : "AppBar"; Save(); Place(); };
            menu.Items.Add(dock);
            var auto = new MenuItem { Header = "Mit ROAT OS starten", ToggleType = MenuItemToggleType.CheckBox, IsChecked = Autostart.IsOn };
            auto.Click += (_, _) => { Autostart.Set(!Autostart.IsOn); _cfg.Autostart = Autostart.IsOn; Save(); };
            menu.Items.Add(auto);
            var orte = new MenuItem { Header = "Wetterorte …" };
            orte.Click += (_, _) => EditList("Wetterorte (höchstens 4, wie in Roberts Wetter)", _cfg.WeatherLocations, l => { _cfg.WeatherLocations = l; });
            menu.Items.Add(orte);
            var schnell = new MenuItem { Header = "Schnellstart-Programme …" };
            schnell.Click += (_, _) => EditList("Startmenü-Einträge (.desktop-Namen), einer pro Zeile", _cfg.QuickLaunch, l => { _cfg.QuickLaunch = l; });
            menu.Items.Add(schnell);
            menu.Items.Add(new Separator());
            var ende = new MenuItem { Header = "Sidebar beenden" };
            ende.Click += (_, _) => Close();
            menu.Items.Add(ende);
        };
        return menu;
    }

    private void EditList(string title, List<string> values, Action<List<string>> apply)
    {
        var box = new TextBox { AcceptsReturn = true, Text = string.Join("\n", values), Height = 160, Width = 380 };
        var ok = new Button { Content = "Übernehmen", HorizontalAlignment = HorizontalAlignment.Right };
        var w = new Window
        {
            Title = title, SizeToContent = SizeToContent.WidthAndHeight, WindowStartupLocation = WindowStartupLocation.CenterScreen,
            Content = new StackPanel { Margin = new Thickness(16), Spacing = 10, Children = { new TextBlock { Text = title }, box, ok } },
        };
        ok.Click += (_, _) =>
        {
            apply((box.Text ?? "").Split('\n').Select(s => s.Trim()).Where(s => s.Length > 0).ToList());
            Save();
            Build();
            w.Close();
        };
        w.Show();
    }

    private void Save()
    {
        _cfg.Normalize();
        try { _cfg.Save(); } catch (Exception) { }
    }

    protected override void OnClosed(EventArgs e)
    {
        X11Dock.Release(_xid);
        base.OnClosed(e);
    }
}

/// <summary>Autostart über ~/.config/autostart (entspricht dem Run-Schlüssel unter Windows).</summary>
public static class Autostart
{
    private static string File_ => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "autostart", "roat-sidebar.desktop");
    public static bool IsOn => File.Exists(File_);

    public static void Set(bool on)
    {
        try
        {
            if (on)
            {
                Directory.CreateDirectory(Path.GetDirectoryName(File_)!);
                File.WriteAllText(File_, "[Desktop Entry]\nType=Application\nName=ROAT's Sidebar\nExec=roat-sidebar --silent\nIcon=roat-sidebar\nX-KDE-autostart-phase=2\n");
            }
            else File.Delete(File_);
        }
        catch (Exception) { }
    }
}
