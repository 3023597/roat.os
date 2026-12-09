using System.Collections.ObjectModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Windows.Input;
using Avalonia.Threading;
using LocalTune.Core.Data;
using LocalTune.Core.Models;
using LocalTune.Core.Services;
using LocalTune.Helpers;

namespace LocalTune.ViewModels;

public sealed class MainViewModel : ObservableObject
{
    private static readonly StringComparer TextComparer = StringComparer.Create(CultureInfo.GetCultureInfo("de-DE"), true);

    private readonly Database _db;
    private readonly TrackRepository _tracks;
    private readonly FolderRepository _folders;
    private readonly PlaylistRepository _playlists;
    private readonly SettingsRepository _settings;
    private readonly LibraryScanner _scanner;
    private readonly DbWriter _writer = new();
    private readonly UiSettingsService _uiService;
    private readonly DispatcherTimer _searchTimer;
    private readonly DispatcherTimer _settingsTimer;
    private readonly Dictionary<string, string?> _pendingSettings = new();

    private List<Track> _all = new();
    private Dictionary<long, Track> _byId = new();
    private Dictionary<string, Track> _byPath = new(StringComparer.OrdinalIgnoreCase);
    private int _favoriteCount;

    private readonly List<SidebarItem> _staticItems = new();
    private readonly List<SidebarItem> _playlistItems = new();
    private readonly List<SidebarItem> _folderItems = new();
    private SidebarItem? _selected;
    private bool _rebuildingSidebar;
    private bool _initializing = true;

    private IReadOnlyList<Track> _trackList = Array.Empty<Track>();
    private string _viewTitle = "Titel";
    private string _viewSubtitle = "";
    private IReadOnlyList<BrowseEntry> _browseEntries = Array.Empty<BrowseEntry>();
    private BrowseEntry? _selectedBrowse;
    private string? _browseName;
    private bool _suppressBrowse;
    private bool _showBrowser;

    private string _searchText = "";
    private bool _onlyFavorites;
    private bool _onlyPopular;
    private string _sortKey;
    private bool _sortDesc;
    private string _userSortKey;
    private bool _userSortDesc;
    private int _refreshVersion;

    private bool _isBusy;
    private double _progressValue;
    private bool _progressIndeterminate;
    private string _progressText = "";
    private string _progressTitle = "";
    private CancellationTokenSource? _cts;

    private bool _isDark;
    private string _statusText = "";
    private bool _scanWav;
    private long _startupMs;

    public MainViewModel(Database db, UiSettingsService uiService, UiSettings ui)
    {
        _db = db;
        _uiService = uiService;
        Ui = ui;
        _tracks = new TrackRepository(db);
        _folders = new FolderRepository(db);
        _playlists = new PlaylistRepository(db);
        _settings = new SettingsRepository(db);
        _scanner = new LibraryScanner(_tracks);
        _writer.Error += ex => Dispatcher.UIThread.InvokeAsync(() => Dialogs?.Toast("Datenbankfehler: " + ex.Message));

        _userSortKey = SortOption.Find(ui.SortKey) != null ? ui.SortKey : "Artist";
        _userSortDesc = ui.SortDescending;
        _sortKey = _userSortKey;
        _sortDesc = _userSortDesc;

        Player = new PlayerViewModel();
        Player.Equalizer.Bind(ui);
        Player.PlayCounted += OnPlayCounted;
        Player.Message += m => Dialogs?.Toast(m);
        Player.CurrentTrackChanged += t => QueueSetting("last_track_id", t?.Id.ToString());
        Player.PropertyChanged += (_, e) =>
        {
            switch (e.PropertyName)
            {
                case nameof(PlayerViewModel.Volume): QueueSetting("volume", Player.Volume.ToString("0.#", CultureInfo.InvariantCulture)); break;
                case nameof(PlayerViewModel.IsMuted): QueueSetting("muted", Player.IsMuted ? "1" : "0"); break;
                case nameof(PlayerViewModel.Shuffle): QueueSetting("shuffle", Player.Shuffle ? "1" : "0"); break;
                case nameof(PlayerViewModel.Repeat): QueueSetting("repeat", ((int)Player.Repeat).ToString()); break;
            }
        };

        _searchTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) };
        _searchTimer.Tick += (_, _) => { _searchTimer.Stop(); _ = RefreshViewAsync(true); };
        _settingsTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(700) };
        _settingsTimer.Tick += (_, _) => { _settingsTimer.Stop(); FlushPendingSettings(); };

        AddFolderCommand = new RelayCommand(() => Fire(AddFolderInteractiveAsync));
        NewPlaylistCommand = new RelayCommand(() => NewPlaylist());
        ImportPlaylistCommand = new RelayCommand(() => Fire(() => ImportPlaylistAsync()));
        ExportCurrentCommand = new RelayCommand(ExportCurrent);
        ToggleThemeCommand = new RelayCommand(() => ThemeChangeRequested?.Invoke(!IsDark));
        OpenSettingsCommand = new RelayCommand(OpenSettings);
        CancelImportCommand = new RelayCommand(() => _cts?.Cancel());
        ClearSearchCommand = new RelayCommand(() => SearchText = "");
        PlayAllCommand = new RelayCommand(() => { if (_trackList.Count > 0) Player.PlayQueue(_trackList, 0); });

        BuildStaticSidebar();
        RebuildSidebar();
        _selected = _staticItems[0];
    }

    public IDialogService Dialogs { get; set; } = null!;
    public UiSettings Ui { get; }
    public PlayerViewModel Player { get; }

    /// <summary>Das Fenster führt den Theme-Wechsel (mit Überblendung) aus und ruft danach CommitTheme.</summary>
    public event Action<bool>? ThemeChangeRequested;

    public ObservableCollection<SidebarItem> SidebarItems { get; } = new();

    public ICommand AddFolderCommand { get; }
    public ICommand NewPlaylistCommand { get; }
    public ICommand ImportPlaylistCommand { get; }
    public ICommand ExportCurrentCommand { get; }
    public ICommand ToggleThemeCommand { get; }
    public ICommand OpenSettingsCommand { get; }
    public ICommand CancelImportCommand { get; }
    public ICommand ClearSearchCommand { get; }
    public ICommand PlayAllCommand { get; }

    // ------------------------------------------------------------ Eigenschaften

    public SidebarItem? SelectedSidebarItem
    {
        get => _selected;
        set
        {
            if (_rebuildingSidebar || value == null || value.IsHeader) return;
            if (!Set(ref _selected, value)) return;
            _browseName = null;
            ApplyKindSortDefaults();
            RaiseViewProps();
            if (!_initializing) _ = RefreshViewAsync(true);
        }
    }

    public IReadOnlyList<Track> Tracks { get => _trackList; private set => Set(ref _trackList, value); }
    public string ViewTitle { get => _viewTitle; private set => Set(ref _viewTitle, value); }
    public string ViewSubtitle { get => _viewSubtitle; private set => Set(ref _viewSubtitle, value); }

    public bool ShowBrowser { get => _showBrowser; private set => Set(ref _showBrowser, value); }
    public IReadOnlyList<BrowseEntry> BrowseEntries { get => _browseEntries; private set => Set(ref _browseEntries, value); }

    public BrowseEntry? SelectedBrowseEntry
    {
        get => _selectedBrowse;
        set
        {
            if (_suppressBrowse) return;
            if (!Set(ref _selectedBrowse, value)) return;
            _browseName = value == null || value.IsAll ? null : value.Name;
            if (!_initializing) _ = RefreshViewAsync(false);
        }
    }

    public string SearchText
    {
        get => _searchText;
        set
        {
            if (!Set(ref _searchText, value ?? "")) return;
            _searchTimer.Stop();
            _searchTimer.Start();
            Raise(nameof(CanReorder));
        }
    }

    public bool OnlyFavorites
    {
        get => _onlyFavorites;
        set { if (Set(ref _onlyFavorites, value)) { Raise(nameof(CanReorder)); _ = RefreshViewAsync(true); } }
    }

    public bool OnlyPopular
    {
        get => _onlyPopular;
        set { if (Set(ref _onlyPopular, value)) { Raise(nameof(CanReorder)); _ = RefreshViewAsync(true); } }
    }

    public string SortKey => _sortKey;
    public bool SortDescending => _sortDesc;

    public string SortLabel
    {
        get
        {
            if (_sortKey == TrackSorter.PositionKey) return "Reihenfolge: Playlist";
            var o = SortOption.Find(_sortKey);
            return $"Sortieren: {o?.Label ?? _sortKey} {(_sortDesc ? "▼" : "▲")}";
        }
    }

    public bool IsPlaylistView => _selected?.Kind == SidebarKind.Playlist;

    /// <summary>Playlist-Reihenfolge per Drag &amp; Drop ändern nur ohne Sortierung/Suche/Filter.</summary>
    public bool CanReorder => IsPlaylistView && _sortKey == TrackSorter.PositionKey
                              && string.IsNullOrWhiteSpace(_searchText) && !_onlyFavorites && !_onlyPopular;

    public bool IsBusy { get => _isBusy; private set => Set(ref _isBusy, value); }
    public double ProgressValue { get => _progressValue; private set => Set(ref _progressValue, value); }
    public bool ProgressIndeterminate { get => _progressIndeterminate; private set => Set(ref _progressIndeterminate, value); }
    public string ProgressText { get => _progressText; private set => Set(ref _progressText, value); }
    public string ProgressTitle { get => _progressTitle; private set => Set(ref _progressTitle, value); }

    public bool IsDark
    {
        get => _isDark;
        set { if (Set(ref _isDark, value)) Raise(nameof(ThemeGlyph)); }
    }

    /// <summary>Mond im hellen Modus (wechselt zu dunkel), Sonne im dunklen Modus.</summary>
    public string ThemeGlyph => _isDark ? "☀" : "☾";

    public string StatusText { get => _statusText; private set => Set(ref _statusText, value); }
    public IEnumerable<SidebarItem> PlaylistItems => _playlistItems;
    public int TotalTrackCount => _all.Count;

    private void RaiseViewProps()
    {
        Raise(nameof(IsPlaylistView));
        Raise(nameof(CanReorder));
        Raise(nameof(SortLabel));
        Raise(nameof(SortKey));
        Raise(nameof(SortDescending));
    }

    // ------------------------------------------------------------ Start

    public bool LoadThemeSetting()
    {
        try { return _settings.Get("theme") == "dark"; }
        catch (Exception) { return false; }
    }

    public void CommitTheme(bool dark)
    {
        IsDark = dark;
        QueueSetting("theme", dark ? "dark" : "light");
    }

    public async Task InitializeAsync()
    {
        var sw = Stopwatch.StartNew();
        var loaded = await Task.Run(() =>
        {
            var tracks = _tracks.LoadAll();
            var byId = new Dictionary<long, Track>(tracks.Count);
            var byPath = new Dictionary<string, Track>(tracks.Count, StringComparer.OrdinalIgnoreCase);
            foreach (var t in tracks) { byId[t.Id] = t; byPath[t.FilePath] = t; }
            return (Tracks: tracks, ById: byId, ByPath: byPath, Folders: _folders.GetAll(),
                    Playlists: _playlists.GetAll(), Settings: _settings.GetAll());
        });

        _all = loaded.Tracks;
        _byId = loaded.ById;
        _byPath = loaded.ByPath;
        _favoriteCount = _all.Count(t => t.IsFavorite);

        ApplySettings(loaded.Settings);
        BuildDynamicSidebar(loaded.Folders, loaded.Playlists);
        RecountSidebar();
        RebuildSidebar();

        // zuletzt geöffnete Ansicht wiederherstellen
        var last = SidebarItems.FirstOrDefault(i => !i.IsHeader && i.PersistKey == Ui.LastView && (i.Kind is not (SidebarKind.Playlist or SidebarKind.Folder) || i.Id == Ui.LastViewId))
                   ?? _staticItems[0];
        _selected = last;
        Raise(nameof(SelectedSidebarItem));
        ApplyKindSortDefaults();
        RaiseViewProps();

        await RefreshViewAsync(true);
        _initializing = false;

        RestoreLastTrack(loaded.Settings);

        sw.Stop();
        _startupMs = sw.ElapsedMilliseconds;
        StatusText = $"{_all.Count:N0} Titel · bereit in {_startupMs / 1000.0:0.0} s";
        Debug.WriteLine($"[LocalTune] bereit nach {_startupMs} ms ({_all.Count} Titel)");
    }

    private void ApplySettings(Dictionary<string, string?> s)
    {
        string? Get(string k) => s.TryGetValue(k, out var v) ? v : null;
        if (double.TryParse(Get("volume"), NumberStyles.Float, CultureInfo.InvariantCulture, out var vol)) Player.Volume = vol;
        Player.IsMuted = Get("muted") == "1";
        Player.Shuffle = Get("shuffle") == "1";
        if (int.TryParse(Get("repeat"), out var rep) && rep is >= 0 and <= 2) Player.Repeat = (RepeatMode)rep;
        _scanWav = Get("scan_wav") == "1";
    }

    private void RestoreLastTrack(Dictionary<string, string?> s)
    {
        if (!s.TryGetValue("last_track_id", out var idText) || !long.TryParse(idText, out var id)) return;
        if (!_byId.TryGetValue(id, out var track)) return;
        double pos = 0;
        if (s.TryGetValue("last_position_sec", out var ps)) double.TryParse(ps, NumberStyles.Float, CultureInfo.InvariantCulture, out pos);
        IReadOnlyList<Track> list = _trackList.Any(t => ReferenceEquals(t, track)) ? _trackList : _all;
        Player.Restore(list, track, pos);
    }

    // ------------------------------------------------------------ Sidebar

    private void BuildStaticSidebar()
    {
        _staticItems.Clear();
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.AllTracks, Icon = "♫", Label = "Titel" });
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.Folders, Icon = "📂", Label = "Ordner" });
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.Artists, Icon = "🎤", Label = "Künstler" });
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.Albums, Icon = "💿", Label = "Alben" });
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.Genres, Icon = "🏷", Label = "Genre" });
        _staticItems.Add(new SidebarItem { Kind = SidebarKind.Favorites, Icon = "❤", Label = "Favoriten" });
    }

    private void BuildDynamicSidebar(IEnumerable<FolderEntry> folders, IEnumerable<Playlist> playlists)
    {
        _playlistItems.Clear();
        foreach (var p in playlists) _playlistItems.Add(MakePlaylistItem(p));
        _folderItems.Clear();
        foreach (var f in folders) _folderItems.Add(MakeFolderItem(f));
    }

    private static SidebarItem MakePlaylistItem(Playlist p) =>
        new() { Kind = SidebarKind.Playlist, Id = p.Id, Icon = "📋", Label = p.Name, Count = p.TrackCount };

    private static SidebarItem MakeFolderItem(FolderEntry f)
    {
        var trimmed = f.Path.TrimEnd('\\', '/');
        var name = Path.GetFileName(trimmed);
        return new SidebarItem
        {
            Kind = SidebarKind.Folder, Id = f.Id, Icon = "📁",
            Label = string.IsNullOrEmpty(name) ? f.Path : name, Path = f.Path, Count = f.TrackCount
        };
    }

    private void RebuildSidebar()
    {
        var keep = _selected;
        _rebuildingSidebar = true;
        SidebarItems.Clear();
        SidebarItems.Add(new SidebarItem { Kind = SidebarKind.Header, Label = "SAMMLUNGEN" });
        foreach (var i in _staticItems) SidebarItems.Add(i);
        SidebarItems.Add(new SidebarItem { Kind = SidebarKind.Header, Label = "PLAYLISTEN", AddCommand = NewPlaylistCommand, AddToolTip = "Neue Playlist (Strg+N)",
            ImportCommand = ImportPlaylistCommand, ImportToolTip = "Playlist importieren (.m3u, .m3u8, .txt) (Strg+I)" });
        foreach (var i in _playlistItems) SidebarItems.Add(i);
        SidebarItems.Add(new SidebarItem { Kind = SidebarKind.Header, Label = "ORDNER", AddCommand = AddFolderCommand, AddToolTip = "Ordner hinzufügen (Strg+O)" });
        foreach (var i in _folderItems) SidebarItems.Add(i);
        _rebuildingSidebar = false;
        _selected = keep;
        Raise(nameof(SelectedSidebarItem));
    }

    private void RecountSidebar()
    {
        _staticItems[0].Count = _all.Count;
        _staticItems[5].Count = _favoriteCount;
        var perFolder = new Dictionary<long, int>();
        foreach (var t in _all)
            if (t.FolderId is long f) perFolder[f] = perFolder.TryGetValue(f, out var c) ? c + 1 : 1;
        foreach (var fi in _folderItems) fi.Count = perFolder.TryGetValue(fi.Id, out var c) ? c : 0;
    }

    private void ApplyKindSortDefaults()
    {
        var kind = _selected?.Kind;
        if (kind == SidebarKind.Playlist) { _sortKey = TrackSorter.PositionKey; _sortDesc = false; }
        else if (kind == SidebarKind.Folders) { _sortKey = "FilePath"; _sortDesc = false; }
        else { _sortKey = _userSortKey; _sortDesc = _userSortDesc; }
    }

    // ------------------------------------------------------------ Ansicht

    public void SetSort(string key, bool? descending = null)
    {
        ApplySort(key, descending);
        _ = RefreshViewAsync(false);
    }

    private void ApplySort(string key, bool? descending)
    {
        bool desc;
        if (descending.HasValue) desc = descending.Value;
        else if (_sortKey == key) desc = !_sortDesc;
        else desc = SortOption.Find(key)?.DefaultDescending ?? false;

        _sortKey = key;
        _sortDesc = desc;
        if (key != TrackSorter.PositionKey && _selected?.Kind is not (SidebarKind.Playlist or SidebarKind.Folders))
        {
            _userSortKey = key;
            _userSortDesc = desc;
        }
        RaiseViewProps();
    }

    /// <summary>
    /// Sprung der Jahresleiste: sortiert (falls nötig) nach Dateidatum, neueste zuerst, und liefert die Position des
    /// ersten Titels dieses Jahres in der aktuellen Liste (-1 = kommt in dieser Ansicht nicht vor).
    /// </summary>
    public async Task<int> JumpToYearAsync(int year)
    {
        if (_sortKey != "FileDate")
        {
            ApplySort("FileDate", true);
            await RefreshViewAsync(false);
        }
        return YearTimeline.FirstIndexOfYear(_trackList, year);
    }

    private sealed record ViewRequest(SidebarKind Kind, long Id, string? BrowseName, string Search, bool OnlyFav,
        int MinPlays, string SortKey, bool Desc, bool RecomputeBrowse, List<Track> All, Dictionary<long, Track> ById);

    private sealed class ViewResult
    {
        public List<Track> Tracks { get; init; } = new();
        public List<BrowseEntry>? Entries { get; init; }
        public long TotalSeconds { get; init; }
    }

    public async Task RefreshViewAsync(bool recomputeBrowse)
    {
        int version = ++_refreshVersion;
        var sel = _selected;
        if (sel == null) return;

        bool isBrowse = sel.Kind is SidebarKind.Artists or SidebarKind.Albums or SidebarKind.Genres;
        ShowBrowser = isBrowse;
        var request = new ViewRequest(sel.Kind, sel.Id, _browseName, _searchText, _onlyFavorites,
            _onlyPopular ? 101 : 0, _sortKey, _sortDesc, recomputeBrowse && isBrowse, _all, _byId);

        ViewResult result;
        try
        {
            result = await Task.Run(() => BuildView(request));
        }
        catch (Exception ex)
        {
            Dialogs?.Toast("Ansicht konnte nicht aufgebaut werden: " + ex.Message);
            return;
        }
        if (version != _refreshVersion) return; // inzwischen veraltet

        Tracks = result.Tracks;
        ViewTitle = sel.Kind == SidebarKind.Playlist || sel.Kind == SidebarKind.Folder ? sel.Label : ViewTitleFor(sel.Kind);
        ViewSubtitle = $"{result.Tracks.Count:N0} Titel · {FormatTotal(result.TotalSeconds)}";

        if (result.Entries != null)
        {
            _suppressBrowse = true;
            BrowseEntries = result.Entries;
            _selectedBrowse = result.Entries.FirstOrDefault(e => !e.IsAll && e.Name == _browseName) ?? result.Entries.FirstOrDefault();
            _browseName = _selectedBrowse is { IsAll: false } sb ? sb.Name : null;
            Raise(nameof(SelectedBrowseEntry));
            _suppressBrowse = false;
        }
        Raise(nameof(CanReorder));
    }

    private ViewResult BuildView(ViewRequest r)
    {
        IReadOnlyList<Track> source;
        switch (r.Kind)
        {
            case SidebarKind.Favorites:
                source = r.All.Where(t => t.IsFavorite).ToList();
                break;
            case SidebarKind.Folder:
                source = r.All.Where(t => t.FolderId == r.Id).ToList();
                break;
            case SidebarKind.Playlist:
                {
                    _writer.Flush();
                    var ids = _playlists.GetTrackIds(r.Id);
                    var list = new List<Track>(ids.Count);
                    foreach (var id in ids) if (r.ById.TryGetValue(id, out var t)) list.Add(t);
                    source = list;
                    break;
                }
            default:
                source = r.All;
                break;
        }

        var filtered = TrackSearch.Filter(source, r.Search, r.OnlyFav, r.MinPlays);

        List<BrowseEntry>? entries = null;
        if (r.Kind is SidebarKind.Artists or SidebarKind.Albums or SidebarKind.Genres)
        {
            Func<Track, string> keyOf = r.Kind switch
            {
                SidebarKind.Artists => t => t.Artist,
                SidebarKind.Albums => t => t.Album,
                _ => t => t.Genre
            };
            if (r.RecomputeBrowse) entries = BuildBrowseEntries(filtered, keyOf, r.Kind);
            if (!string.IsNullOrEmpty(r.BrowseName))
            {
                string name = r.BrowseName;
                filtered = filtered.Where(t => string.Equals(NormalizeName(keyOf(t)), name, StringComparison.OrdinalIgnoreCase)).ToList();
            }
        }

        var sorted = r.SortKey == TrackSorter.PositionKey ? new List<Track>(filtered) : TrackSorter.Sort(filtered, r.SortKey, r.Desc);
        long total = 0;
        foreach (var t in sorted) total += t.DurationSec;
        return new ViewResult { Tracks = sorted, Entries = entries, TotalSeconds = total };
    }

    private const string Unknown = "(Unbekannt)";
    private static string NormalizeName(string s) => string.IsNullOrWhiteSpace(s) ? Unknown : s.Trim();

    private static List<BrowseEntry> BuildBrowseEntries(IReadOnlyList<Track> tracks, Func<Track, string> keyOf, SidebarKind kind)
    {
        var counts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        foreach (var t in tracks)
        {
            var k = NormalizeName(keyOf(t));
            counts[k] = counts.TryGetValue(k, out var c) ? c + 1 : 1;
        }
        string plural = kind == SidebarKind.Artists ? "Künstler" : kind == SidebarKind.Albums ? "Alben" : "Genres";
        var list = new List<BrowseEntry>(counts.Count + 1)
        {
            new() { Name = "", Display = $"Alle {plural} ({counts.Count:N0})", Count = tracks.Count, IsAll = true }
        };
        foreach (var kv in counts.OrderBy(k => k.Key, TextComparer))
            list.Add(new BrowseEntry { Name = kv.Key, Display = kv.Key, Count = kv.Value });
        return list;
    }

    private static string ViewTitleFor(SidebarKind kind) => kind switch
    {
        SidebarKind.AllTracks => "Titel",
        SidebarKind.Folders => "Ordner",
        SidebarKind.Artists => "Künstler",
        SidebarKind.Albums => "Alben",
        SidebarKind.Genres => "Genre",
        SidebarKind.Favorites => "Favoriten",
        _ => "LocalTune"
    };

    private static string FormatTotal(long seconds)
    {
        var ts = TimeSpan.FromSeconds(seconds);
        if (ts.TotalDays >= 1) return $"{(int)ts.TotalDays} Tage {ts.Hours} Std.";
        if (ts.TotalHours >= 1) return $"{(int)ts.TotalHours} Std. {ts.Minutes} Min.";
        return $"{ts.Minutes} Min.";
    }

    // ------------------------------------------------------------ Wiedergabe

    public void PlayTrackAt(int index)
    {
        if (index < 0 || index >= _trackList.Count) return;
        Player.PlayQueue(_trackList, index);
    }

    public void PlaySelection(IReadOnlyList<Track> selected)
    {
        if (selected.Count == 0) return;
        if (selected.Count == 1)
        {
            // Einzelner Titel: ab hier in der aktuellen Ansicht weiterspielen
            for (int i = 0; i < _trackList.Count; i++)
                if (ReferenceEquals(_trackList[i], selected[0])) { Player.PlayQueue(_trackList, i); return; }
        }
        Player.PlayQueue(selected.ToList(), 0);
    }

    public void PlayFrom(Track track)
    {
        for (int i = 0; i < _trackList.Count; i++)
            if (ReferenceEquals(_trackList[i], track)) { Player.PlayQueue(_trackList, i); return; }
    }

    public void PlayPauseOrStart()
    {
        Player.EnsureQueue(_trackList.Count > 0 ? _trackList : _all);
        Player.PlayPause();
    }

    private void OnPlayCounted(Track t)
    {
        t.PlayCount++;
        t.LastPlayed = DateTime.Now;
        long id = t.Id;
        int pc = t.PlayCount;
        DateTime? lp = t.LastPlayed;
        _writer.Enqueue(() => _tracks.UpdatePlay(id, pc, lp));
    }

    // ------------------------------------------------------------ Favoriten

    public void ToggleFavorite(Track t) => SetFavorite(new[] { t }, !t.IsFavorite);

    public void ToggleFavorites(IReadOnlyList<Track> selected)
    {
        if (selected.Count == 0) return;
        SetFavorite(selected, !selected.All(t => t.IsFavorite));
    }

    private void SetFavorite(IEnumerable<Track> tracks, bool favorite)
    {
        int delta = 0;
        var ids = new List<long>();
        foreach (var t in tracks)
        {
            if (t.IsFavorite == favorite) continue;
            t.IsFavorite = favorite;
            ids.Add(t.Id);
            delta += favorite ? 1 : -1;
        }
        if (ids.Count == 0) return;
        _writer.Enqueue(() => { foreach (var id in ids) _tracks.SetFavorite(id, favorite); });
        _favoriteCount += delta;
        _staticItems[5].Count = _favoriteCount;
        if (_selected?.Kind == SidebarKind.Favorites || _onlyFavorites) _ = RefreshViewAsync(false);
    }

    // ------------------------------------------------------------ Ordner / Import

    private IEnumerable<string> Extensions => _scanWav ? new[] { ".mp3", ".wav" } : new[] { ".mp3" };

    private async Task AddFolderInteractiveAsync()
    {
        var path = Dialogs.PickFolder("Ordner mit Musik hinzufügen");
        if (path == null) return;
        await AddFolderAsync(path);
    }

    public async Task AddFolderAsync(string path)
    {
        if (IsBusy) return;
        long folderId = await Task.Run(() => _folders.Add(path));
        var result = await RunScanAsync("Ordner wird eingelesen", (progress, ct) => _scanner.ScanFolder(path, folderId, Extensions, progress, ct));
        if (result == null) return;

        if (!_folderItems.Any(f => f.Id == folderId))
        {
            _folderItems.Add(MakeFolderItem(new FolderEntry { Id = folderId, Path = path }));
            _folderItems.Sort((a, b) => TextComparer.Compare(a.Label, b.Label));
        }
        MergeIntoLibrary(result.AddedTracks);
        RecountSidebar();
        RebuildSidebar();
        await RefreshViewAsync(true);
        ReportScan(result, Path.GetFileName(path.TrimEnd('\\', '/')));
    }

    public Task AddSubfolderAsync(SidebarItem folder)
    {
        var path = Dialogs.PickFolder("Unterordner hinzufügen", folder.Path);
        return path == null ? Task.CompletedTask : AddFolderAsync(path);
    }

    public async Task CheckFolderAsync(SidebarItem folder)
    {
        if (IsBusy || folder.Path == null) return;
        string folderPath = folder.Path;

        // Mit Zeitlimit prüfen: ein getrenntes Netzlaufwerk darf die Oberfläche nicht einfrieren
        bool exists = await Task.Run(() => StorageInfo.DirectoryExists(folderPath));
        if (!exists)
        {
            Dialogs.Info("Änderungen prüfen",
                $"Der Ordner ist nicht erreichbar:\n{folderPath}\n\nIst das Netzlaufwerk verbunden? Es wurde nichts verändert.");
            return;
        }
        long folderId = folder.Id;
        var result = await RunScanAsync("Änderungen werden geprüft", (progress, ct) => _scanner.ScanFolder(folderPath, folderId, Extensions, progress, ct));
        if (result == null) return;
        MergeIntoLibrary(result.AddedTracks);
        RecountSidebar();
        int dated = await BackfillFileDatesAsync(folderId, result);
        await RefreshViewAsync(true);
        if (dated > 0) Dialogs.Toast($"Dateidatum für {dated:N0} Titel nachgetragen");
        if (result.Cancelled || result.FoundFiles == null) { ReportScan(result, folder.Label); return; }

        // Fehlende Dateien aus der Verzeichnisliste ableiten (EIN Durchlauf) – nicht 100.000-mal File.Exists über das Netzwerk
        var found = result.FoundFiles;
        var folderTracks = _all.Where(t => t.FolderId == folderId).ToList();
        var missing = folderTracks.Where(t => !found.Contains(t.FilePath)).ToList();

        if (found.Count == 0 && folderTracks.Count > 0)
        {
            Dialogs.Info("Änderungen prüfen",
                "Im Ordner wurden keine Musikdateien gefunden – möglicherweise ist das Laufwerk gerade nicht vollständig erreichbar.\n\nEs wurde nichts entfernt.");
            return;
        }

        if (missing.Count > 0 &&
            Dialogs.Confirm("Änderungen prüfen",
                $"{result.Added:N0} neue Titel gefunden.\n{missing.Count:N0} Dateien existieren nicht mehr im Ordner.\n\nDiese Einträge aus der Bibliothek entfernen?",
                "Entfernen", "Behalten"))
        {
            RemoveTracksFromLibrary(missing);
            await Task.Run(() => _tracks.Delete(missing.Select(t => t.Id).ToList()));
            RecountSidebar();
            await RefreshViewAsync(true);
            Dialogs.Toast($"{missing.Count:N0} Einträge entfernt");
        }
        else if (missing.Count == 0)
        {
            if (result.Failed > 0) ReportScan(result, folder.Label);
            else Dialogs.Toast(result.Added > 0 ? $"{result.Added:N0} neue Titel hinzugefügt" : "Keine Änderungen gefunden");
        }
    }

    /// <summary>Trägt für bereits bekannte Titel des Ordners das Datei-Datum nach – aus der Verzeichnisliste, ohne Tags neu zu lesen.</summary>
    private async Task<int> BackfillFileDatesAsync(long folderId, ScanResult result)
    {
        var times = result.TimesByPath;
        if (times == null || result.Cancelled) return 0;

        static bool Same(DateTime? a, DateTime? b) =>
            a.HasValue == b.HasValue && (!a.HasValue || Math.Abs((a.Value - b!.Value).TotalSeconds) < 1);

        var updates = new List<(long Id, DateTime? Created, DateTime? Modified)>();
        foreach (var t in _all)
        {
            if (t.FolderId != folderId || !times.TryGetValue(t.FilePath, out var ft)) continue;
            if (Same(t.FileCreated, ft.Created) && Same(t.FileModified, ft.Modified)) continue;
            t.FileCreated = ft.Created;
            t.FileModified = ft.Modified;
            updates.Add((t.Id, ft.Created, ft.Modified));
        }
        if (updates.Count > 0) await Task.Run(() => _tracks.UpdateFileDates(updates));
        return updates.Count;
    }

    public async Task RemoveFolderAsync(SidebarItem folder)
    {
        if (!Dialogs.Confirm("Aus Bibliothek entfernen",
                $"„{folder.Label}“ ({folder.Count:N0} Titel) aus der Bibliothek entfernen?\n\nDie Dateien bleiben auf der Festplatte erhalten.",
                "Entfernen", "Abbrechen")) return;

        var ids = await Task.Run(() => _folders.Remove(folder.Id));
        var set = ids.ToHashSet();
        RemoveTracksFromLibrary(_all.Where(t => set.Contains(t.Id)).ToList());
        _folderItems.RemoveAll(f => f.Id == folder.Id);
        if (_selected == folder) _selected = _staticItems[0];
        ApplyKindSortDefaults();
        RecountSidebar();
        RebuildSidebar();
        RefreshPlaylistCounts();
        await RefreshViewAsync(true);
        Dialogs.Toast("Ordner aus der Bibliothek entfernt");
    }

    private void MergeIntoLibrary(IReadOnlyCollection<Track> added)
    {
        if (added.Count == 0) return;
        var list = new List<Track>(_all.Count + added.Count);
        list.AddRange(_all);
        foreach (var t in added)
        {
            list.Add(t);
            _byId[t.Id] = t;
            _byPath[t.FilePath] = t;
            if (t.IsFavorite) _favoriteCount++;
        }
        _all = list;
        Raise(nameof(TotalTrackCount));
    }

    private void RemoveTracksFromLibrary(IReadOnlyCollection<Track> removed)
    {
        if (removed.Count == 0) return;
        var set = new HashSet<Track>(removed);
        if (Player.CurrentTrack != null && set.Contains(Player.CurrentTrack)) Player.Stop();
        _all = _all.Where(t => !set.Contains(t)).ToList();
        foreach (var t in removed)
        {
            _byId.Remove(t.Id);
            _byPath.Remove(t.FilePath);
            if (t.IsFavorite) _favoriteCount--;
        }
        Raise(nameof(TotalTrackCount));
    }

    private async Task<ScanResult?> RunScanAsync(string title, Func<IProgress<ScanProgress>, CancellationToken, ScanResult> work)
    {
        IsBusy = true;
        ProgressTitle = title;
        ProgressText = "Starte …";
        ProgressValue = 0;
        ProgressIndeterminate = true;
        _cts = new CancellationTokenSource();
        var ct = _cts.Token;
        var clock = Stopwatch.StartNew();
        var progress = new Progress<ScanProgress>(p =>
        {
            ProgressIndeterminate = p.Total == 0;
            ProgressValue = p.Total > 0 ? p.Done * 100.0 / p.Total : 0;
            ProgressText = p.Phase switch
            {
                "Einlesen" => $"{p.Done:N0} / {p.Total:N0} eingelesen{EtaText(clock.Elapsed, p.Done, p.Total)}",
                "Speichern" => $"{p.Done:N0} / {p.Total:N0} – speichere in die Bibliothek …",
                _ => p.Done > 0 ? $"Suche Musikdateien … {p.Done:N0} gefunden" : "Suche Musikdateien …"
            };
        });
        try
        {
            var result = await Task.Run(() => work(progress, ct));
            if (result.Cancelled)
            {
                if (result.Added == 0)
                {
                    Dialogs.Toast("Abgebrochen – es wurde nichts gespeichert");
                    return null;
                }
                return result; // bereits gespeicherte Blöcke bleiben erhalten
            }
            return result;
        }
        catch (Exception ex)
        {
            Dialogs.Info("Fehler beim Einlesen", ex.Message);
            return null;
        }
        finally
        {
            IsBusy = false;
            _cts?.Dispose();
            _cts = null;
        }
    }

    private static string EtaText(TimeSpan elapsed, int done, int total)
    {
        if (done < 200 || elapsed.TotalSeconds < 5 || total <= done) return " …";
        var left = TimeSpan.FromSeconds(elapsed.TotalSeconds / done * (total - done));
        double perSec = done / elapsed.TotalSeconds;
        string eta = left.TotalHours >= 1 ? $"{(int)left.TotalHours} Std. {left.Minutes} Min." :
                     left.TotalMinutes >= 1 ? $"{(int)Math.Ceiling(left.TotalMinutes)} Min." : $"{(int)left.TotalSeconds} Sek.";
        return $"  ({perSec:0} Titel/s, noch ca. {eta})";
    }

    private void ReportScan(ScanResult r, string what)
    {
        if (r.Cancelled)
        {
            Dialogs.Toast($"Abgebrochen – {r.Added:N0} Titel wurden bereits gespeichert");
            return;
        }
        if (r.Duplicates == 0 && r.Unreadable == 0 && r.Failed == 0)
        {
            Dialogs.Toast(r.Added > 0
                ? $"✓ {r.Added:N0} Titel hinzugefügt ({r.AlreadyKnown:N0} bereits vorhanden)"
                : $"Keine neuen Titel in „{what}“");
            return;
        }
        var lines = new List<string> { $"{r.Added:N0} neue Titel hinzugefügt." };
        if (r.AlreadyKnown > 0) lines.Add($"{r.AlreadyKnown:N0} Dateien waren bereits in der Bibliothek.");
        if (r.Duplicates > 0) lines.Add($"⚠ {r.Duplicates:N0} Duplikate (gleicher Titel + Künstler + Dauer) wurden übersprungen.");
        if (r.Unreadable > 0)
            lines.Add($"⚠ {r.Unreadable:N0} Dateien waren nicht lesbar und sind als „Unlesbar“ (grau) markiert.");
        if (r.Failed > 0)
            lines.Add($"⚠ {r.Failed:N0} Dateien waren nicht erreichbar (Netzwerk?) und wurden NICHT importiert. „Änderungen prüfen“ im Ordner versucht sie erneut.");
        Dialogs.Info("Import abgeschlossen", string.Join("\n", lines));
    }

    // ------------------------------------------------------------ Playlisten

    public void NewPlaylist()
    {
        var name = Dialogs.Prompt("Neue Playlist", "Name der Playlist:", "Neue Playlist");
        if (string.IsNullOrWhiteSpace(name)) return;
        CreatePlaylistItem(name.Trim(), null, select: true);
    }

    private SidebarItem CreatePlaylistItem(string name, string? sourceFile, bool select)
    {
        long id = _playlists.Create(name, null, sourceFile);
        var item = MakePlaylistItem(new Playlist { Id = id, Name = name });
        _playlistItems.Add(item);   // neue Playlisten stehen am Ende; die Reihenfolge bestimmt der Nutzer
        RebuildSidebar();
        if (select) SelectedSidebarItem = item;
        return item;
    }

    public void RenamePlaylist(SidebarItem item)
    {
        var name = Dialogs.Prompt("Playlist umbenennen", "Neuer Name:", item.Label);
        if (string.IsNullOrWhiteSpace(name) || name.Trim() == item.Label) return;
        name = name.Trim();
        _playlists.Rename(item.Id, name);
        item.Label = name;
        if (_selected == item) ViewTitle = name;
    }

    /// <summary>Position der Playlist unter den Playlisten (-1 = unbekannt).</summary>
    public int PlaylistIndexOf(SidebarItem item) => _playlistItems.IndexOf(item);

    /// <summary>
    /// Verschiebt eine Playlist vor die Einfügeposition <paramref name="insertBefore"/> (0 = ganz nach oben, Anzahl = ans Ende),
    /// gezählt in der Liste vor dem Verschieben. Liefert false, wenn sich dadurch nichts ändert.
    /// </summary>
    public bool MovePlaylist(SidebarItem item, int insertBefore)
    {
        int old = _playlistItems.IndexOf(item);
        if (old < 0) return false;
        insertBefore = Math.Clamp(insertBefore, 0, _playlistItems.Count);
        int target = insertBefore > old ? insertBefore - 1 : insertBefore;
        if (target == old) return false;
        _playlistItems.RemoveAt(old);
        _playlistItems.Insert(target, item);
        RebuildSidebar();
        var ids = _playlistItems.Select(p => p.Id).ToList();
        _ = Task.Run(() => _playlists.SetOrder(ids));
        return true;
    }

    public bool CanMovePlaylist(SidebarItem item, int delta)
    {
        int i = _playlistItems.IndexOf(item);
        return i >= 0 && i + delta >= 0 && i + delta < _playlistItems.Count;
    }

    /// <summary>Eine Position nach oben (delta = -1) bzw. unten (+1).</summary>
    public void MovePlaylistBy(SidebarItem item, int delta)
    {
        int i = _playlistItems.IndexOf(item);
        if (i < 0 || !CanMovePlaylist(item, delta)) return;
        MovePlaylist(item, delta < 0 ? i - 1 : i + 2);
    }

    public async Task DeletePlaylistAsync(SidebarItem item)
    {
        if (!Dialogs.Confirm("Playlist löschen", $"Playlist „{item.Label}“ wirklich löschen?\n(Die Titel bleiben in der Bibliothek.)", "Löschen", "Abbrechen")) return;
        await Task.Run(() => _playlists.Delete(item.Id));
        _playlistItems.Remove(item);
        if (_selected == item) { _selected = _staticItems[0]; ApplyKindSortDefaults(); }
        RebuildSidebar();
        RaiseViewProps();
        await RefreshViewAsync(true);
    }

    public void PlayPlaylist(SidebarItem item)
    {
        if (_selected == item && _trackList.Count > 0) { Player.PlayQueue(_trackList, 0); return; }
        _writer.Flush();
        var tracks = _playlists.GetTrackIds(item.Id).Select(id => _byId.TryGetValue(id, out var t) ? t : null).Where(t => t != null).Cast<Track>().ToList();
        if (tracks.Count > 0) Player.PlayQueue(tracks, 0);
    }

    public void AddToPlaylist(SidebarItem playlist, IReadOnlyCollection<Track> tracks)
    {
        if (playlist.Kind != SidebarKind.Playlist || tracks.Count == 0) return;
        var ids = tracks.Select(t => t.Id).ToList();
        long pid = playlist.Id;
        _writer.Enqueue(() => _playlists.AppendItems(pid, ids));
        playlist.Count += ids.Count;
        Dialogs.Toast($"✓ {ids.Count:N0} Titel zu „{playlist.Label}“ hinzugefügt");
        if (_selected == playlist) _ = RefreshViewAsync(false);
    }

    /// <summary>Neue Playlist aus Auswahl (Kontextmenü "Zu Playlist → Neue Playlist …").</summary>
    public void AddToNewPlaylist(IReadOnlyCollection<Track> tracks)
    {
        var name = Dialogs.Prompt("Neue Playlist", "Name der Playlist:", "Neue Playlist");
        if (string.IsNullOrWhiteSpace(name)) return;
        var item = CreatePlaylistItem(name.Trim(), null, select: false);
        AddToPlaylist(item, tracks);
    }

    public void RemoveFromPlaylist(IReadOnlyList<int> indices)
    {
        if (!IsPlaylistView || _selected == null || indices.Count == 0) return;
        if (!CanReorder) { Dialogs.Toast("Zum Entfernen zuerst Suche/Filter/Sortierung zurücksetzen"); return; }
        var remove = new HashSet<int>(indices);
        var remaining = new List<Track>(_trackList.Count);
        for (int i = 0; i < _trackList.Count; i++) if (!remove.Contains(i)) remaining.Add(_trackList[i]);
        PersistPlaylistOrder(_selected, remaining);
        Tracks = remaining;
        _selected.Count = remaining.Count;
        ViewSubtitle = $"{remaining.Count:N0} Titel · {FormatTotal(remaining.Sum(t => (long)t.DurationSec))}";
    }

    public IReadOnlyList<Track>? MoveInPlaylist(IReadOnlyList<int> indices, int target)
    {
        if (!CanReorder || _selected == null || indices.Count == 0) return null;
        var sorted = indices.Distinct().OrderBy(i => i).ToList();
        var list = _trackList;
        var moving = sorted.Select(i => list[i]).ToList();
        var set = new HashSet<int>(sorted);
        var remaining = new List<Track>(list.Count);
        for (int i = 0; i < list.Count; i++) if (!set.Contains(i)) remaining.Add(list[i]);
        int insertAt = Math.Clamp(target - sorted.Count(i => i < target), 0, remaining.Count);
        remaining.InsertRange(insertAt, moving);
        PersistPlaylistOrder(_selected, remaining);
        Tracks = remaining;
        return moving;
    }

    private void PersistPlaylistOrder(SidebarItem playlist, List<Track> ordered)
    {
        var ids = ordered.Select(t => t.Id).ToList();
        long pid = playlist.Id;
        _writer.Enqueue(() => _playlists.SetItems(pid, ids));
    }

    private void RefreshPlaylistCounts()
    {
        try
        {
            var counts = _playlists.GetAll().ToDictionary(p => p.Id, p => p.TrackCount);
            foreach (var pi in _playlistItems) if (counts.TryGetValue(pi.Id, out var c)) pi.Count = c;
        }
        catch (Exception) { /* nur Anzeige */ }
    }

    private string UniquePlaylistName(string name)
    {
        var existing = _playlistItems.Select(p => p.Label).ToHashSet(StringComparer.OrdinalIgnoreCase);
        if (!existing.Contains(name)) return name;
        for (int i = 2; ; i++)
        {
            var candidate = $"{name} ({i})";
            if (!existing.Contains(candidate)) return candidate;
        }
    }

    // ------------------------------------------------------------ Playlist Import/Export

    /// <summary>Importiert eine Playlist-Datei (.m3u/.m3u8/.txt). Ohne Angabe fragt ein Dateidialog nach der Datei.</summary>
    public async Task ImportPlaylistAsync(string? file = null)
    {
        if (IsBusy)
        {
            Dialogs.Toast("Bitte kurz warten – es läuft gerade ein Import oder eine Prüfung.");
            return;
        }
        file ??= Dialogs.PickOpenFile("Playlist importieren", "Playlisten (*.m3u;*.m3u8;*.txt)|*.m3u;*.m3u8;*.txt|Alle Dateien (*.*)|*.*");
        if (file == null) return;

        ParsedPlaylist parsed;
        try { parsed = await Task.Run(() => PlaylistParser.Parse(file)); }
        catch (Exception ex) { Dialogs.Info("Import fehlgeschlagen", ex.Message); return; }

        if (parsed.Entries.Count == 0)
        {
            Dialogs.Info("Playlist importieren", "In der Datei wurden keine Titel gefunden.");
            return;
        }
        // Einträge der Bibliothek zuordnen – auch wenn der Pfad nicht mehr stimmt (alter Laufwerksbuchstabe, Musik jetzt auf dem NAS)
        var matches = PlaylistMatcher.Resolve(_all, parsed, p => _byPath.TryGetValue(p, out var t) ? t : null);
        var missingSet = new HashSet<string>(parsed.Missing, StringComparer.OrdinalIgnoreCase);
        int total = parsed.Entries.Count;
        int missing = 0, byName = 0;
        for (int i = 0; i < total; i++)
        {
            if (matches[i].Track != null) { if (matches[i].ByName) byName++; }
            else if (missingSet.Contains(parsed.Entries[i])) missing++;
        }
        int found = total - missing;
        if (found == 0)
        {
            Dialogs.Info("Playlist importieren",
                $"Keine der {total:N0} Dateien aus der Playlist wurde gefunden.\n\nBeispiel:\n{parsed.Missing[0]}\n\n" +
                (parsed.IsItunesExport
                    ? "Auch über den Dateinamen ließ sich in der Bibliothek nichts zuordnen. Ist der Musikordner (z. B. auf dem NAS) schon in LocalTune eingelesen? Dann zuerst den Ordner hinzufügen und die Playlist danach erneut importieren."
                    : "Prüfe, ob Laufwerksbuchstabe bzw. Netzwerkpfad stimmen und das Netzlaufwerk verbunden ist."));
            return;
        }
        string extra = byName > 0 ? $"\n{byName:N0} davon wurden über den Dateinamen in deiner Bibliothek zugeordnet (alter Pfad stimmt nicht mehr)." : "";
        if (!Dialogs.Confirm("Playlist importieren", $"{found:N0} Titel gefunden, {missing:N0} nicht verfügbar.{extra}\nImportieren?", "Importieren", "Abbrechen")) return;

        // Dateien, die auf der Platte liegen, aber noch nicht in der Bibliothek sind, aufnehmen
        var newPaths = new List<string>();
        for (int i = 0; i < total; i++)
            if (matches[i].Track == null && !missingSet.Contains(parsed.Entries[i])) newPaths.Add(parsed.Entries[i]);
        newPaths = newPaths.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        if (newPaths.Count > 0)
        {
            var scan = await RunScanAsync("Neue Titel werden aufgenommen", (progress, ct) => _scanner.ScanFiles(newPaths, null, null, progress, ct));
            if (scan == null) return;
            MergeIntoLibrary(scan.AddedTracks);
            RecountSidebar();
        }

        var ids = new List<long>(total);
        for (int i = 0; i < total; i++)
        {
            var t = matches[i].Track;
            if (t == null) _byPath.TryGetValue(parsed.Entries[i], out t);
            if (t != null) ids.Add(t.Id);
        }

        var name = UniquePlaylistName(string.IsNullOrWhiteSpace(parsed.Name) ? "Importierte Playlist" : parsed.Name);
        long pid = await Task.Run(() =>
        {
            var id = _playlists.Create(name, null, file);
            _playlists.SetItems(id, ids);
            return id;
        });
        var item = MakePlaylistItem(new Playlist { Id = pid, Name = name, TrackCount = ids.Count });
        _playlistItems.Add(item);
        RebuildSidebar();
        SelectedSidebarItem = item;
        Dialogs.Toast($"✓ Playlist „{name}“ importiert ({ids.Count:N0} Titel)");
    }

    public void ExportCurrent()
    {
        if (_selected?.Kind == SidebarKind.Playlist) ExportPlaylist(_selected);
        else if (_trackList.Count > 0) _ = ExportTracksAsync(ViewTitle, _trackList);
    }

    public void ExportPlaylist(SidebarItem item)
    {
        _writer.Flush();
        var tracks = _playlists.GetTrackIds(item.Id)
            .Select(id => _byId.TryGetValue(id, out var t) ? t : null).Where(t => t != null).Cast<Track>().ToList();
        _ = ExportTracksAsync(item.Label, tracks);
    }

    private async Task ExportTracksAsync(string name, IReadOnlyList<Track> tracks)
    {
        if (tracks.Count == 0) { Dialogs.Info("Exportieren", "Die Liste ist leer."); return; }
        string safe = string.Concat(name.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c)).Replace(' ', '_').ToLowerInvariant();
        var file = Dialogs.PickSaveFile("Playlist exportieren",
            "M3U-Playlist (*.m3u)|*.m3u|M3U8-Playlist (UTF-8) (*.m3u8)|*.m3u8|Textdatei (*.txt)|*.txt", safe);
        if (file == null) return;

        var paths = tracks.Select(t => t.FilePath).ToList();
        var (existing, missing) = await Task.Run(() => PlaylistExporter.Split(paths)); // viele File.Exists – nicht auf dem UI-Thread
        string msg = $"Playlist „{name}“ ({tracks.Count:N0} Titel) wird als ‚{Path.GetFileName(file)}‘ gespeichert.";
        if (missing > 0) msg += $"\n{missing:N0} Titel wurden nicht gefunden und werden übersprungen.";
        if (!Dialogs.Confirm("Playlist exportieren", msg, "Ja", "Abbrechen")) return;

        try
        {
            var format = string.Equals(Path.GetExtension(file), ".txt", StringComparison.OrdinalIgnoreCase) ? PlaylistFormat.Txt : PlaylistFormat.M3u;
            PlaylistExporter.Write(file, name, existing, format);
            Dialogs.Toast("✓ Playlist gespeichert");
        }
        catch (Exception ex)
        {
            Dialogs.Info("Speichern fehlgeschlagen", ex.Message);
        }
    }

    // ------------------------------------------------------------ Sonstiges

    public void ShowInExplorer(Track t)
    {
        try
        {
            if (File.Exists(t.FilePath))
                Process.Start(new ProcessStartInfo("dolphin") { ArgumentList = { "--select", t.FilePath }, UseShellExecute = false });
            else
            {
                var dir = Path.GetDirectoryName(t.FilePath);
                if (dir != null && Directory.Exists(dir)) Process.Start(new ProcessStartInfo("xdg-open") { ArgumentList = { dir }, UseShellExecute = false });
                else Dialogs.Toast("Datei nicht gefunden");
            }
        }
        catch (Exception ex) { Dialogs.Toast(ex.Message); }
    }

    public void EditTrack(Track t, bool readOnly)
    {
        if (!Dialogs.EditTrack(t, readOnly) || readOnly) return;
        t.BuildSearchText();
        _writer.Enqueue(() => _tracks.UpdateTags(t));
        _ = RefreshViewAsync(false);
    }

    private void OpenSettings()
    {
        var model = new SettingsModel
        {
            ScanWav = _scanWav,
            DataDirectory = AppPaths.DataDirectory,
            DatabaseFile = _db.FilePath,
            Info = $"{_all.Count:N0} Titel in der Bibliothek · Start bis „bereit“: {_startupMs / 1000.0:0.0} s"
        };
        if (!Dialogs.ShowSettings(model)) return;
        _scanWav = model.ScanWav;
        QueueSetting("scan_wav", _scanWav ? "1" : "0");
    }

    private async void Fire(Func<Task> action)
    {
        try { await action(); }
        catch (Exception ex) { Dialogs?.Info("Fehler", ex.Message); }
    }

    // ------------------------------------------------------------ Einstellungen speichern

    private void QueueSetting(string key, string? value)
    {
        if (_initializing && key is "volume" or "muted" or "shuffle" or "repeat") return; // Ladevorgang nicht zurückschreiben
        _pendingSettings[key] = value;
        _settingsTimer.Stop();
        _settingsTimer.Start();
    }

    private void FlushPendingSettings()
    {
        if (_pendingSettings.Count == 0) return;
        var copy = _pendingSettings.ToList();
        _pendingSettings.Clear();
        _writer.Enqueue(() => { foreach (var kv in copy) _settings.Set(kv.Key, kv.Value); });
    }

    /// <summary>Beim Schließen: Zustand sichern (Fenster/Spalten wurden vom Fenster in Ui eingetragen).</summary>
    public void SaveSession()
    {
        try
        {
            Ui.SortKey = _userSortKey;
            Ui.SortDescending = _userSortDesc;
            if (_selected != null)
            {
                Ui.LastView = _selected.PersistKey;
                Ui.LastViewId = _selected.Id;
            }
            _uiService.Save(Ui);

            _pendingSettings["last_track_id"] = Player.CurrentTrack?.Id.ToString();
            _pendingSettings["last_position_sec"] = Player.PositionSeconds.ToString("0.#", CultureInfo.InvariantCulture);
            _settingsTimer.Stop();
            FlushPendingSettings();
            _writer.Flush();
        }
        catch (Exception)
        {
            // Beim Beenden keine Fehlerdialoge
        }
    }

    public void Shutdown()
    {
        Player.Dispose();
        _writer.Dispose();
    }
}
