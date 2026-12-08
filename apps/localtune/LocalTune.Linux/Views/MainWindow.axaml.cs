using System.Globalization;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.Primitives;
using Avalonia.Data.Converters;
using Avalonia.Input;
using Avalonia.Interactivity;
using Avalonia.Threading;
using Avalonia.VisualTree;
using LocalTune.Core.Models;
using LocalTune.Core.Services;
using LocalTune.Helpers;
using LocalTune.Services;
using LocalTune.ViewModels;
using Track = LocalTune.Core.Models.Track;

namespace LocalTune.Views;

public static class Konverter
{
    public static readonly IValueConverter Herz = new FuncValueConverter<bool, string>(b => b ? "♥" : "");
    public static readonly IValueConverter Deckkraft = new FuncValueConverter<bool, double>(b => b ? 1.0 : 0.45);
}

public partial class MainWindow : Window
{
    private const string TrackFormat = "LocalTune.Tracks";
    private readonly MainViewModel _vm;
    private readonly UiSettings _ui;
    private readonly DispatcherTimer _requery = new() { Interval = TimeSpan.FromMilliseconds(500) };
    private readonly DispatcherTimer _toastTimer = new() { Interval = TimeSpan.FromMilliseconds(2600) };
    private bool _seeking;
    private int? _jumpPending;
    private bool _jumping;
    private Point _dragStart;
    private bool _dragCandidate;

    // Für den XAML-Vorschauer
    public MainWindow() : this(null!, new UiSettings()) { }

    public MainWindow(MainViewModel vm, UiSettings ui)
    {
        InitializeComponent();
        _vm = vm;
        _ui = ui;
        if (vm == null) return;
        DataContext = vm;
        vm.Dialogs = new DialogService(this);
        vm.ThemeChangeRequested += dark => { ThemeService.Apply(dark); _vm.CommitTheme(dark); };
        vm.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName is nameof(MainViewModel.Tracks) or nameof(MainViewModel.SortKey) or nameof(MainViewModel.SortDescending))
                UpdateTimeline();
        };
        vm.Player.PropertyChanged += (_, e) =>
        {
            if (e.PropertyName == nameof(PlayerViewModel.PositionSeconds) && !_seeking) SeekSlider.Value = vm.Player.PositionSeconds;
        };

        _requery.Tick += (_, _) => RelayCommand.RequeryAll();
        _requery.Start();
        _toastTimer.Tick += (_, _) => { _toastTimer.Stop(); ToastBorder.IsVisible = false; };

        // Springen per Klick/Ziehen in der Fortschrittsleiste
        SeekSlider.AddHandler(PointerPressedEvent, (_, _) => { _seeking = true; vm.Player.IsSeeking = true; }, RoutingStrategies.Tunnel, true);
        SeekSlider.AddHandler(PointerReleasedEvent, (_, _) => EndSeek(), RoutingStrategies.Tunnel, true);
        SeekSlider.AddHandler(PointerCaptureLostEvent, (_, _) => { if (_seeking) EndSeek(); }, RoutingStrategies.Bubble, true);
        SeekSlider.PointerWheelChanged += (_, e) =>
        {
            double step = e.KeyModifiers.HasFlag(KeyModifiers.Control) ? 1 : 5;
            vm.Player.SeekTo(Math.Clamp(vm.Player.PositionSeconds + (e.Delta.Y > 0 ? step : -step), 0, vm.Player.SliderMaximum));
            e.Handled = true;
        };

        SpectrumHost.PointerPressed += (_, _) => vm.Player.Equalizer.IsPanelOpen = !vm.Player.Equalizer.IsPanelOpen;
        SortButton.Click += (_, _) => ShowSortMenu();
        YearBar.YearRequested += YearBar_YearRequested;

        TrackGrid.DoubleTapped += (_, e) =>
        {
            if (e.Source is Visual v && v.FindAncestorOfType<DataGridColumnHeader>() != null) return;
            if (TrackGrid.SelectedIndex >= 0) vm.PlayTrackAt(TrackGrid.SelectedIndex);
        };
        TrackGrid.Sorting += (_, e) =>
        {
            e.Handled = true;
            if (e.Column.Tag is string key) vm.SetSort(key);
        };
        TrackGrid.KeyDown += TrackGrid_KeyDown;
        TrackGrid.ContextMenu = new ContextMenu();
        TrackGrid.ContextMenu.Opening += (s, _) => FillTrackMenu((ContextMenu)s!);
        TrackGrid.AddHandler(PointerPressedEvent, TrackGrid_PointerPressed, RoutingStrategies.Tunnel);
        TrackGrid.AddHandler(PointerMovedEvent, TrackGrid_PointerMoved, RoutingStrategies.Tunnel);
        TrackGrid.AddHandler(PointerReleasedEvent, (_, _) => _dragCandidate = false, RoutingStrategies.Tunnel);

        SidebarList.ContextMenu = new ContextMenu();
        SidebarList.ContextMenu.Opening += (s, _) => FillSidebarMenu((ContextMenu)s!);
        SidebarList.AddHandler(DragDrop.DragOverEvent, Sidebar_DragOver);
        SidebarList.AddHandler(DragDrop.DropEvent, Sidebar_Drop);

        KeyDown += Window_KeyDown;
        ApplyWindowPlacement();
        Opened += async (_, _) =>
        {
            ContentRoot.ColumnDefinitions[0].Width = new GridLength(Math.Clamp(_ui.SidebarWidth, 180, 420));
            RestoreColumns();
            await _vm.InitializeAsync();
            UpdateTimeline();
        };
        Closing += (_, _) => OnClosingWindow();
    }

    // ── Fenster ─────────────────────────────────────────────────────────────
    private void ApplyWindowPlacement()
    {
        Width = Math.Max(MinWidth, _ui.WindowWidth);
        Height = Math.Max(MinHeight, _ui.WindowHeight);
        if (_ui.WindowLeft.HasValue && _ui.WindowTop.HasValue)
        {
            WindowStartupLocation = WindowStartupLocation.Manual;
            Position = new PixelPoint((int)_ui.WindowLeft.Value, (int)_ui.WindowTop.Value);
        }
        else WindowStartupLocation = WindowStartupLocation.CenterScreen;
        if (_ui.Maximized) WindowState = WindowState.Maximized;
    }

    private void OnClosingWindow()
    {
        if (WindowState == WindowState.Normal)
        {
            _ui.WindowLeft = Position.X;
            _ui.WindowTop = Position.Y;
            _ui.WindowWidth = Width;
            _ui.WindowHeight = Height;
        }
        _ui.Maximized = WindowState == WindowState.Maximized;
        _ui.SidebarWidth = SidebarList.Bounds.Width;
        SaveColumns();
        _vm.SaveSession();
        _vm.Shutdown();
    }

    private void RestoreColumns()
    {
        foreach (var c in TrackGrid.Columns)
        {
            if (c.Tag is not string key || !_ui.Columns.TryGetValue(key, out var st)) continue;
            if (st.Width > 20) c.Width = new DataGridLength(st.Width);
            c.IsVisible = st.Visible;
        }
    }

    private void SaveColumns()
    {
        foreach (var c in TrackGrid.Columns)
            if (c.Tag is string key)
                _ui.Columns[key] = new ColumnState { Width = c.ActualWidth, DisplayIndex = c.DisplayIndex, Visible = c.IsVisible };
    }

    public void ShowToast(string message)
    {
        ToastText.Text = message;
        ToastBorder.IsVisible = true;
        _toastTimer.Stop();
        _toastTimer.Start();
    }

    // ── Wiedergabe ──────────────────────────────────────────────────────────
    private void EndSeek()
    {
        if (!_seeking) return;
        _seeking = false;
        _vm.Player.IsSeeking = false;
        _vm.Player.SeekTo(SeekSlider.Value);
    }

    private IReadOnlyList<Track> SelectedTracks() =>
        TrackGrid.SelectedItems.OfType<Track>().ToList();

    private IReadOnlyList<int> SelectedIndices()
    {
        var list = _vm.Tracks;
        var set = new HashSet<Track>(SelectedTracks());
        var result = new List<int>();
        for (int i = 0; i < list.Count; i++) if (set.Contains(list[i])) result.Add(i);
        return result;
    }

    private void Window_KeyDown(object? sender, KeyEventArgs e)
    {
        bool inText = FocusManager?.GetFocusedElement() is TextBox;
        if (e.KeyModifiers == KeyModifiers.Control)
        {
            switch (e.Key)
            {
                case Key.F: SearchBox.Focus(); SearchBox.SelectAll(); e.Handled = true; return;
                case Key.H when !inText: _vm.ToggleFavorites(SelectedTracks()); e.Handled = true; return;
                case Key.N: _vm.NewPlaylist(); e.Handled = true; return;
                case Key.O: _vm.AddFolderCommand.Execute(null); e.Handled = true; return;
                case Key.Right: _vm.Player.Next(); e.Handled = true; return;
                case Key.Left: _vm.Player.Previous(); e.Handled = true; return;
            }
        }
        switch (e.Key)
        {
            case Key.Space when !inText && e.KeyModifiers == KeyModifiers.None:
            case Key.MediaPlayPause:
                _vm.PlayPauseOrStart(); e.Handled = true; return;
            case Key.MediaNextTrack: _vm.Player.Next(); e.Handled = true; return;
            case Key.MediaPreviousTrack: _vm.Player.Previous(); e.Handled = true; return;
            case Key.MediaStop: _vm.Player.Stop(); e.Handled = true; return;
            case Key.Escape when inText: _vm.SearchText = ""; TrackGrid.Focus(); e.Handled = true; return;
        }
    }

    private void TrackGrid_KeyDown(object? sender, KeyEventArgs e)
    {
        if (e.Key == Key.Enter && TrackGrid.SelectedIndex >= 0)
        {
            _vm.PlaySelection(SelectedTracks());
            e.Handled = true;
        }
        else if (e.Key == Key.Delete && _vm.IsPlaylistView)
        {
            _vm.RemoveFromPlaylist(SelectedIndices());
            e.Handled = true;
        }
    }

    // ── Kontextmenüs ────────────────────────────────────────────────────────
    private static MenuItem Item(string header, Action click, bool enabled = true)
    {
        var m = new MenuItem { Header = header, IsEnabled = enabled };
        m.Click += (_, _) => click();
        return m;
    }

    private void FillTrackMenu(ContextMenu menu)
    {
        menu.Items.Clear();
        var sel = SelectedTracks();
        if (sel.Count == 0) return;
        var first = sel[0];
        menu.Items.Add(Item("Abspielen", () => _vm.PlaySelection(sel)));
        menu.Items.Add(Item("Als Nächstes spielen", () => { foreach (var t in sel.Reverse()) _vm.Player.InsertNext(t); }));
        var add = new MenuItem { Header = "Zur Playlist hinzufügen" };
        foreach (var p in _vm.PlaylistItems) add.Items.Add(Item(p.Label, () => _vm.AddToPlaylist(p, sel.ToList())));
        add.Items.Add(new Separator());
        add.Items.Add(Item("Neue Playlist …", () => _vm.AddToNewPlaylist(sel.ToList())));
        menu.Items.Add(add);
        menu.Items.Add(Item(first.IsFavorite ? "Favorit entfernen (Strg+H)" : "Als Favorit markieren (Strg+H)", () => _vm.ToggleFavorites(sel)));
        if (_vm.IsPlaylistView) menu.Items.Add(Item("Aus Playlist entfernen (Entf)", () => _vm.RemoveFromPlaylist(SelectedIndices())));
        menu.Items.Add(new Separator());
        menu.Items.Add(Item("Im Dateimanager zeigen", () => _vm.ShowInExplorer(first)));
        menu.Items.Add(Item("Tag bearbeiten …", () => _vm.EditTrack(first, false), sel.Count == 1));
        menu.Items.Add(Item("Details …", () => _vm.EditTrack(first, true), sel.Count == 1));
    }

    private void FillSidebarMenu(ContextMenu menu)
    {
        menu.Items.Clear();
        if (SidebarList.SelectedItem is not SidebarItem item) return;
        switch (item.Kind)
        {
            case SidebarKind.Playlist:
                menu.Items.Add(Item("Abspielen", () => _vm.PlayPlaylist(item)));
                menu.Items.Add(Item("Umbenennen …", () => _vm.RenamePlaylist(item)));
                menu.Items.Add(Item("Nach oben", () => _vm.MovePlaylistBy(item, -1), _vm.CanMovePlaylist(item, -1)));
                menu.Items.Add(Item("Nach unten", () => _vm.MovePlaylistBy(item, 1), _vm.CanMovePlaylist(item, 1)));
                menu.Items.Add(Item("Exportieren …", () => _vm.ExportPlaylist(item)));
                menu.Items.Add(new Separator());
                menu.Items.Add(Item("Löschen …", () => _ = _vm.DeletePlaylistAsync(item)));
                break;
            case SidebarKind.Folder:
                menu.Items.Add(Item("Änderungen prüfen", () => _ = _vm.CheckFolderAsync(item)));
                menu.Items.Add(Item("Unterordner hinzufügen …", () => _ = _vm.AddSubfolderAsync(item)));
                menu.Items.Add(new Separator());
                menu.Items.Add(Item("Aus der Bibliothek entfernen …", () => _ = _vm.RemoveFolderAsync(item)));
                break;
        }
    }

    private void ShowSortMenu()
    {
        var menu = new ContextMenu();
        foreach (var o in SortOption.All)
            menu.Items.Add(Item((_vm.SortKey == o.Key ? (_vm.SortDescending ? "▼ " : "▲ ") : "    ") + o.Label, () => _vm.SetSort(o.Key)));
        SortButton.ContextMenu = menu;
        menu.Open(SortButton);
    }

    // ── Ziehen auf eine Playlist ────────────────────────────────────────────
    private void TrackGrid_PointerPressed(object? sender, PointerPressedEventArgs e)
    {
        if (!e.GetCurrentPoint(TrackGrid).Properties.IsLeftButtonPressed) return;
        _dragStart = e.GetPosition(TrackGrid);
        _dragCandidate = (e.Source as Visual)?.FindAncestorOfType<DataGridRow>() != null;
    }

    private async void TrackGrid_PointerMoved(object? sender, PointerEventArgs e)
    {
        if (!_dragCandidate) return;
        var p = e.GetPosition(TrackGrid);
        if (Math.Abs(p.X - _dragStart.X) < 6 && Math.Abs(p.Y - _dragStart.Y) < 6) return;
        _dragCandidate = false;
        var sel = SelectedTracks();
        if (sel.Count == 0) return;
        var data = new DataObject();
        data.Set(TrackFormat, sel.Select(t => t.Id).ToArray());
        await DragDrop.DoDragDrop(e, data, DragDropEffects.Copy);
    }

    private static SidebarItem? ItemUnder(DragEventArgs e) =>
        (e.Source as Visual)?.FindAncestorOfType<ListBoxItem>(true)?.DataContext as SidebarItem;

    private void Sidebar_DragOver(object? sender, DragEventArgs e)
    {
        e.DragEffects = e.Data.Contains(TrackFormat) && ItemUnder(e) is { Kind: SidebarKind.Playlist } ? DragDropEffects.Copy : DragDropEffects.None;
    }

    private void Sidebar_Drop(object? sender, DragEventArgs e)
    {
        if (ItemUnder(e) is not { Kind: SidebarKind.Playlist } target || e.Data.Get(TrackFormat) is not long[] ids) return;
        var byId = _vm.Tracks.Where(t => ids.Contains(t.Id)).ToList();
        _vm.AddToPlaylist(target, byId);
    }

    // ── Jahresleiste ────────────────────────────────────────────────────────
    private void UpdateTimeline()
    {
        var list = _vm.Tracks;
        var years = YearTimeline.Build(list);
        bool byDate = _vm.SortKey == "FileDate";
        if (byDate && !_vm.SortDescending) years.Reverse();
        YearBar.NoDatesYet = years.Count == 0 && list.Count > 0;
        ToolTip.SetTip(YearBar, YearBar.NoDatesYet
            ? "Für diese Titel ist noch kein Dateidatum gespeichert.\nRechtsklick auf einen Ordner → „Änderungen prüfen“ trägt es nach."
            : null);
        YearBar.SetYears(years, null);
        YearBarHost.IsVisible = years.Count > 0 || YearBar.NoDatesYet;
    }

    private async void YearBar_YearRequested(object? sender, int year)
    {
        _jumpPending = year;
        if (_jumping) return;
        _jumping = true;
        try
        {
            while (_jumpPending is int target)
            {
                _jumpPending = null;
                int index = await _vm.JumpToYearAsync(target);
                if (index < 0) { _vm.Dialogs.Toast($"Keine Titel aus {target.ToString(CultureInfo.InvariantCulture)} in dieser Ansicht"); continue; }
                var list = _vm.Tracks;
                if (index < list.Count)
                {
                    TrackGrid.ScrollIntoView(list[Math.Min(list.Count - 1, index + 20)], null);
                    TrackGrid.ScrollIntoView(list[index], null);
                    TrackGrid.SelectedIndex = index;
                }
                YearBar.SetCurrent(target);
            }
        }
        finally { _jumping = false; }
    }
}
