using System.Diagnostics;
using System.IO;
using System.Windows.Input;
using Avalonia.Media.Imaging;
using Avalonia.Threading;
using LocalTune.Core.Models;
using LocalTune.Core.Services;
using LocalTune.Helpers;
using LocalTune.Services;

namespace LocalTune.ViewModels;

public sealed class PlayerViewModel : ObservableObject, IDisposable
{
    private readonly AudioPlayer _player = new();
    private readonly PlaybackQueue _queue = new();
    private readonly PlayCounter _counter = new();
    private readonly DispatcherTimer _timer;
    private readonly DispatcherTimer _sleepTimer = new() { Interval = TimeSpan.FromSeconds(1) };
    private readonly Stopwatch _clock = Stopwatch.StartNew();
    private double _lastTick;
    private DateTime _sleepAt;
    private TimeSpan? _resumeAt;
    private int _coverVersion;
    private Track? _coverOwner;

    private Track? _current;
    private bool _isPlaying;
    private double _positionSeconds;
    private double _durationSeconds;
    private double _volume = 80;
    private bool _isMuted;
    private bool _shuffle;
    private RepeatMode _repeat = RepeatMode.Off;
    private Bitmap? _cover;
    private string _sleepText = "";

    /// <summary>Ein Titel soll +1 Abspielung bekommen.</summary>
    public event Action<Track>? PlayCounted;
    public event Action<Track?>? CurrentTrackChanged;
    public event Action<string>? Message;

    public PlayerViewModel()
    {
        Equalizer = new EqualizerViewModel(_player.Equalizer);
        _timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) };
        _timer.Tick += OnTick;
        _timer.Start();
        _sleepTimer.Tick += OnSleepTick;

        _player.TrackEnded += (_, _) => OnTrackEnded();
        _player.AdvancedToNext += (_, _) => OnAdvanced();
        _player.Failed += (_, msg) => OnFailed(msg);

        PlayPauseCommand = new RelayCommand(PlayPause);
        NextCommand = new RelayCommand(Next);
        PreviousCommand = new RelayCommand(Previous);
        SeekBackCommand = new RelayCommand(() => SeekTo(PositionSeconds - 10));
        SeekForwardCommand = new RelayCommand(() => SeekTo(PositionSeconds + 10));
        ToggleMuteCommand = new RelayCommand(() => IsMuted = !IsMuted);
        ToggleShuffleCommand = new RelayCommand(() => Shuffle = !Shuffle);
        CycleRepeatCommand = new RelayCommand(() =>
            Repeat = Repeat == RepeatMode.Off ? RepeatMode.One : Repeat == RepeatMode.One ? RepeatMode.All : RepeatMode.Off);

        _player.Volume = (float)(_volume / 100.0);
    }

    public EqualizerViewModel Equalizer { get; }
    public SpectrumAnalyzer Spectrum => _player.Spectrum;

    public ICommand PlayPauseCommand { get; }
    public ICommand NextCommand { get; }
    public ICommand PreviousCommand { get; }
    public ICommand SeekBackCommand { get; }
    public ICommand SeekForwardCommand { get; }
    public ICommand ToggleMuteCommand { get; }
    public ICommand ToggleShuffleCommand { get; }
    public ICommand CycleRepeatCommand { get; }

    public Track? CurrentTrack => _current;
    public bool HasTrack => _current != null;

    /// <summary>Während der Nutzer den Fortschrittsbalken zieht, wird die Anzeige nicht überschrieben.</summary>
    public bool IsSeeking { get; set; }

    public bool IsPlaying
    {
        get => _isPlaying;
        private set { if (Set(ref _isPlaying, value)) { Raise(nameof(PlayGlyph)); } }
    }

    public string PlayGlyph => IsPlaying ? "⏸" : "▶";

    public double PositionSeconds
    {
        get => _positionSeconds;
        set { if (Set(ref _positionSeconds, value)) Raise(nameof(PositionText)); }
    }

    public double DurationSeconds
    {
        get => _durationSeconds;
        private set { if (Set(ref _durationSeconds, value)) { Raise(nameof(DurationText)); Raise(nameof(SliderMaximum)); } }
    }

    public double SliderMaximum => Math.Max(1, _durationSeconds);
    public string PositionText => FormatTime(_positionSeconds);
    public string DurationText => FormatTime(_durationSeconds);

    public double Volume
    {
        get => _volume;
        set
        {
            if (!Set(ref _volume, Math.Clamp(value, 0, 100))) return;
            _player.Volume = (float)(_volume / 100.0);
            if (_volume > 0 && _isMuted) IsMuted = false;
            Raise(nameof(VolumeGlyph));
        }
    }

    public bool IsMuted
    {
        get => _isMuted;
        set
        {
            if (!Set(ref _isMuted, value)) return;
            _player.Muted = value;
            Raise(nameof(VolumeGlyph));
        }
    }

    public string VolumeGlyph => _isMuted || _volume <= 0 ? "🔇" : "🔊";

    public bool Shuffle
    {
        get => _shuffle;
        set
        {
            if (!Set(ref _shuffle, value)) return;
            _queue.SetShuffle(value);
            PrepareGapless();
        }
    }

    public RepeatMode Repeat
    {
        get => _repeat;
        set
        {
            if (!Set(ref _repeat, value)) return;
            _queue.Repeat = value;
            Raise(nameof(RepeatGlyph));
            Raise(nameof(RepeatActive));
            Raise(nameof(RepeatToolTip));
            PrepareGapless();
        }
    }

    public string RepeatGlyph => _repeat == RepeatMode.One ? "🔂" : "🔁";
    public bool RepeatActive => _repeat != RepeatMode.Off;
    public string RepeatToolTip => _repeat switch
    {
        RepeatMode.One => "Wiederholen: aktuellen Titel (Einmal)",
        RepeatMode.All => "Wiederholen: alle",
        _ => "Wiederholen: aus"
    };

    public string TitleLine => _current == null ? "LocalTune" : _current.Title;
    public string ArtistLine => _current == null ? "" :
        string.Join(" – ", new[] { _current.Artist, _current.Album }.Where(s => !string.IsNullOrWhiteSpace(s)));

    /// <summary>"Titel – Künstler" (Anzeige in der Wiedergabeleiste).</summary>
    public string NowPlayingText => _current == null
        ? "Kein Titel"
        : string.IsNullOrWhiteSpace(_current.Artist) ? _current.Title : $"{_current.Title} – {_current.Artist}";

    public Bitmap? Cover { get => _cover; private set => Set(ref _cover, value); }
    public string SleepText { get => _sleepText; private set => Set(ref _sleepText, value); }
    public bool HasSleepTimer => _sleepTimer.IsEnabled;

    public int QueueCount => _queue.Count;

    // ------------------------------------------------------------ Steuerung

    /// <summary>Startet die Wiedergabe der Liste ab Position index (Doppelklick, "Von hier abspielen").</summary>
    public void PlayQueue(IReadOnlyList<Track> list, int index)
    {
        if (index < 0 || index >= list.Count) return;
        FinishCounter(natural: false);
        _resumeAt = null;
        _queue.SetQueue(list, index, _shuffle);
        StartCurrent(auto: false);
    }

    /// <summary>Setzt die Liste ohne zu spielen (Programmstart: letzter Titel + Position).</summary>
    public void Restore(IReadOnlyList<Track> list, Track track, double positionSec)
    {
        int idx = -1;
        for (int i = 0; i < list.Count; i++) if (ReferenceEquals(list[i], track)) { idx = i; break; }
        if (idx < 0) return;
        _queue.SetQueue(list, idx, _shuffle);
        SetCurrent(track);
        DurationSeconds = track.DurationSec;
        PositionSeconds = Math.Clamp(positionSec, 0, Math.Max(0, track.DurationSec - 1));
        _resumeAt = TimeSpan.FromSeconds(PositionSeconds);
    }

    /// <summary>Wiedergabeliste vorbereiten, falls noch nichts gewählt ist (Play-Taste ohne Auswahl).</summary>
    public void EnsureQueue(IReadOnlyList<Track> list)
    {
        if (_queue.Count == 0 && list.Count > 0) _queue.SetQueue(list, 0, _shuffle);
    }

    public void InsertNext(Track track)
    {
        _queue.InsertNext(track);
        PrepareGapless();
    }

    public void PlayPause()
    {
        if (_player.IsPlaying)
        {
            _player.Pause();
            IsPlaying = false;
            return;
        }
        if (_player.IsPaused)
        {
            _player.Resume();
            IsPlaying = true;
            _lastTick = _clock.Elapsed.TotalSeconds;
            return;
        }
        if (_queue.Current == null && _queue.Count > 0) _queue.Next(false);
        if (_queue.Current != null) StartCurrent(auto: false, startAt: _resumeAt);
    }

    public void Stop()
    {
        FinishCounter(natural: false);
        _startVersion++; _prepVersion++;
        _player.Stop();
        IsPlaying = false;
        PositionSeconds = 0;
        _resumeAt = null;
    }

    public void Next()
    {
        if (_queue.Count == 0) return;
        FinishCounter(natural: false);
        var next = _queue.Next(auto: false);
        if (next == null) { StopAtEnd(); return; }
        StartCurrent(auto: false);
    }

    public void Previous()
    {
        if (_queue.Count == 0) return;
        if (_player.HasTrack && PositionSeconds > 3)
        {
            SeekTo(0);
            return;
        }
        FinishCounter(natural: false);
        _queue.Previous();
        StartCurrent(auto: false);
    }

    public void SeekTo(double seconds)
    {
        seconds = Math.Clamp(seconds, 0, Math.Max(0, DurationSeconds));
        if (_player.HasTrack) _player.Seek(TimeSpan.FromSeconds(seconds));
        else _resumeAt = TimeSpan.FromSeconds(seconds);
        PositionSeconds = seconds;
    }

    public void SetSleepTimer(int minutes)
    {
        if (minutes <= 0)
        {
            _sleepTimer.Stop();
            SleepText = "";
            Raise(nameof(HasSleepTimer));
            return;
        }
        _sleepAt = DateTime.Now.AddMinutes(minutes);
        _sleepTimer.Start();
        OnSleepTick(null, EventArgs.Empty);
        Raise(nameof(HasSleepTimer));
    }

    private void OnSleepTick(object? sender, EventArgs e)
    {
        var left = _sleepAt - DateTime.Now;
        if (left <= TimeSpan.Zero)
        {
            _sleepTimer.Stop();
            SleepText = "";
            Raise(nameof(HasSleepTimer));
            if (_player.IsPlaying) PlayPause();
            Message?.Invoke("Sleep-Timer: Wiedergabe pausiert");
            return;
        }
        SleepText = $"Sleep in {Math.Ceiling(left.TotalMinutes):0} Min.";
    }

    // ------------------------------------------------------------ intern

    private int _startVersion;
    private int _prepVersion;

    private void StartCurrent(bool auto, TimeSpan? startAt = null, int attempt = 0)
    {
        var track = _queue.Current;
        if (track == null) { StopAtEnd(); return; }

        bool remote = PlaybackCache.IsRemote(track.FilePath);
        // Netzlaufwerk: Das Cover kommt erst aus der lokalen Kopie, damit die HDD nicht gleichzeitig kopiert und Tags liest
        SetCurrent(track, deferCover: remote);
        DurationSeconds = track.DurationSec;
        PositionSeconds = startAt?.TotalSeconds ?? 0;
        int version = ++_startVersion;
        ++_prepVersion;

        if (remote)
        {
            // Netzlaufwerk: Datei im Hintergrund lokal bereitstellen, Oberfläche bleibt bedienbar
            _player.Stop();
            _ = StartRemoteAsync(track, auto, startAt, attempt, version);
            return;
        }

        if (!File.Exists(track.FilePath))
        {
            ReportMissing(track, auto, attempt);
            return;
        }
        BeginPlayback(track, track.FilePath, startAt, auto, attempt);
    }

    private async Task StartRemoteAsync(Track track, bool auto, TimeSpan? startAt, int attempt, int version)
    {
        LocalizeResult local;
        try { local = await Task.Run(() => PlaybackCache.Localize(track.FilePath)); }
        catch (Exception ex)
        {
            if (version == _startVersion) { Message?.Invoke("Wiedergabe nicht möglich: " + ex.Message); IsPlaying = false; }
            return;
        }
        if (version != _startVersion) return; // inzwischen anderer Titel / Stop

        switch (local.Status)
        {
            case LocalizeStatus.Ready:
                BeginPlayback(track, local.Path!, startAt, auto, attempt);
                break;
            case LocalizeStatus.NotFound:
                ReportMissing(track, auto, attempt);
                break;
            default:
                Message?.Invoke("Netzlaufwerk nicht erreichbar – ist es verbunden?");
                _player.Stop();
                IsPlaying = false;
                break;
        }
    }

    private void ReportMissing(Track track, bool auto, int attempt)
    {
        track.IsMissing = true;
        Message?.Invoke($"Datei nicht gefunden: {Path.GetFileName(track.FilePath)}");
        SkipOrStop(auto, attempt);
    }

    private void BeginPlayback(Track track, string playPath, TimeSpan? startAt, bool auto = false, int attempt = 0)
    {
        if (!_player.Play(playPath, startAt))
        {
            // Das Failed-Ereignis hat Meldung und Markierung schon erledigt. Läuft die Liste von selbst weiter,
            // wird die defekte Datei übersprungen, statt die Wiedergabe anzuhalten.
            if (auto) SkipOrStop(true, attempt);
            return;
        }

        track.IsMissing = false;
        _resumeAt = null;
        if (playPath != track.FilePath) LoadCover(track, playPath);
        _counter.Start(track.DurationSec);
        var reported = _player.Duration.TotalSeconds;
        if (reported > 0) DurationSeconds = reported;
        IsPlaying = true;
        _lastTick = _clock.Elapsed.TotalSeconds;
        PrepareGapless();
    }

    private void SkipOrStop(bool auto, int attempt)
    {
        if (auto && attempt < 25)
        {
            var next = _queue.Next(auto: true);
            if (next != null && !ReferenceEquals(next, _queue.Current)) { StartCurrent(true, null, attempt + 1); return; }
        }
        _player.Stop();
        IsPlaying = false;
    }


    private void OnFailed(string message)
    {
        var track = _current;
        if (track != null) track.IsMissing = true;
        Message?.Invoke("Wiedergabe nicht möglich: " + message);
        _player.Stop();
        IsPlaying = false;
    }

    private void PrepareGapless()
    {
        if (!_player.HasTrack) return;
        var next = _queue.PeekNext(auto: true);
        int version = ++_prepVersion;
        if (next == null) { _player.PrepareNext(null); return; }

        if (PlaybackCache.IsRemote(next.FilePath))
        {
            _ = PrepareRemoteAsync(next, version); // Vorab-Kopie im Hintergrund, kein Warten auf der Oberfläche
            return;
        }
        _player.PrepareNext(File.Exists(next.FilePath) ? next.FilePath : null);
    }

    private async Task PrepareRemoteAsync(Track next, int version)
    {
        LocalizeResult local;
        try { local = await Task.Run(() => PlaybackCache.Localize(next.FilePath)); }
        catch (Exception) { return; } // Vorab-Kopie ist nur eine Optimierung; beim Titelende wird normal gestartet
        if (version != _prepVersion || !_player.HasTrack) return;
        _player.PrepareNext(local.Status == LocalizeStatus.Ready ? local.Path : null);
    }

    private void OnAdvanced()
    {
        // Nahtlos auf den vorbereiteten Titel gewechselt
        if (_current != null && _counter.Finish(natural: true)) PlayCounted?.Invoke(_current);
        var next = _queue.Next(auto: true);
        if (next == null) { StopAtEnd(); return; }
        SetCurrent(next);
        next.IsMissing = false;
        _counter.Start(next.DurationSec);
        DurationSeconds = _player.Duration.TotalSeconds > 0 ? _player.Duration.TotalSeconds : next.DurationSec;
        PositionSeconds = 0;
        _lastTick = _clock.Elapsed.TotalSeconds;
        PrepareGapless();
    }

    private void OnTrackEnded()
    {
        if (_current != null && _counter.Finish(natural: true)) PlayCounted?.Invoke(_current);
        var next = _queue.Next(auto: true);
        if (next == null) { StopAtEnd(); return; }
        StartCurrent(auto: true);
    }

    private void StopAtEnd()
    {
        _startVersion++; _prepVersion++;
        _player.Stop();
        IsPlaying = false;
        PositionSeconds = 0;
    }

    private void FinishCounter(bool natural)
    {
        if (_current != null && _counter.Finish(natural)) PlayCounted?.Invoke(_current);
    }

    private void SetCurrent(Track? track, bool deferCover = false)
    {
        if (ReferenceEquals(_current, track)) { Raise(nameof(NowPlayingText)); return; }
        if (_current != null) _current.IsPlaying = false;
        _current = track;
        if (track != null) track.IsPlaying = true;
        Raise(nameof(CurrentTrack));
        Raise(nameof(HasTrack));
        Raise(nameof(TitleLine));
        Raise(nameof(ArtistLine));
        Raise(nameof(NowPlayingText));
        CurrentTrackChanged?.Invoke(track);
        if (deferCover)
        {
            ++_coverVersion;
            if (!ReferenceEquals(_coverOwner, track)) { Cover = null; _coverOwner = null; }
            return;
        }
        LoadCover(track, track?.FilePath);
    }

    private async void LoadCover(Track? track, string? path)
    {
        int version = ++_coverVersion;
        if (!ReferenceEquals(_coverOwner, track)) Cover = null; // gleicher Titel (z. B. erneut abgespielt): altes Bild bis zum Neuladen behalten
        if (track == null || path == null) { _coverOwner = null; return; }
        if (PlaybackCache.IsRemote(path))
        {
            // nie direkt vom Netzlaufwerk lesen: lokale Kopie nutzen (liegt meist schon im Zwischenspeicher)
            var local = await Task.Run(() => PlaybackCache.Localize(path));
            if (version != _coverVersion) return;
            if (local.Status != LocalizeStatus.Ready || local.Path == null) { Cover = null; _coverOwner = track; return; }
            path = local.Path;
        }
        var img = await CoverLoader.LoadAsync(path);
        if (version != _coverVersion) return;
        Cover = img;
        _coverOwner = track;
    }

    private void OnTick(object? sender, EventArgs e)
    {
        double now = _clock.Elapsed.TotalSeconds;
        double dt = now - _lastTick;
        _lastTick = now;
        if (dt > 1.0) dt = 0.25;
        if (!_player.IsPlaying) return;

        if (_current != null && _counter.Advance(dt)) PlayCounted?.Invoke(_current);
        if (!IsSeeking) PositionSeconds = _player.Position.TotalSeconds;
        var dur = _player.Duration.TotalSeconds;
        if (dur > 0 && Math.Abs(dur - _durationSeconds) > 1) DurationSeconds = dur;
    }

    private static string FormatTime(double seconds)
    {
        var ts = TimeSpan.FromSeconds(Math.Max(0, seconds));
        return ts.TotalHours >= 1 ? $"{(int)ts.TotalHours}:{ts.Minutes:00}:{ts.Seconds:00}" : $"{ts.Minutes:00}:{ts.Seconds:00}";
    }

    public void Dispose()
    {
        _timer.Stop();
        _sleepTimer.Stop();
        _player.Dispose();
    }
}
