using System.Collections.ObjectModel;
using System.Windows.Input;
using LocalTune.Core.Services;
using LocalTune.Helpers;

namespace LocalTune.ViewModels;

public sealed class BandViewModel : ObservableObject
{
    private readonly Action _changed;
    private double _gain;

    public BandViewModel(string label, Action changed)
    {
        Label = label;
        _changed = changed;
    }

    public string Label { get; }

    public double Gain
    {
        get => _gain;
        set
        {
            double v = Math.Clamp(Math.Round(value * 2) / 2, -EqualizerPresets.MaxGainDb, EqualizerPresets.MaxGainDb); // 0,5-dB-Schritte
            if (!Set(ref _gain, v)) return;
            Raise(nameof(GainText));
            _changed();
        }
    }

    public string GainText => _gain > 0 ? $"+{_gain:0.#}" : _gain < 0 ? $"{_gain:0.#}" : "0";

    /// <summary>Setzt den Wert ohne Rückmeldung an den Besitzer (beim Laden eines Presets).</summary>
    internal void SetSilently(double value)
    {
        _gain = value;
        Raise(nameof(Gain));
        Raise(nameof(GainText));
    }
}

public sealed class PresetItem : ObservableObject
{
    private bool _isSelected;
    public PresetItem(string name, ICommand select) { Name = name; SelectCommand = select; }
    public string Name { get; }
    public ICommand SelectCommand { get; }
    public bool IsSelected { get => _isSelected; set => Set(ref _isSelected, value); }
}

/// <summary>Equalizer-Einstellungen (10 Bänder, Presets, An/Aus) und Schalter der Spektrum-Anzeige.</summary>
public sealed class EqualizerViewModel : ObservableObject
{
    private readonly EqualizerSettings _settings;
    private UiSettings? _ui;
    private bool _suppress;
    private bool _enabled = true;
    private bool _visualizerOn = true;
    private bool _panelOpen;
    private string _currentPreset = "Flat";

    public EqualizerViewModel(EqualizerSettings settings)
    {
        _settings = settings;
        for (int b = 0; b < EqualizerPresets.Bands; b++)
            Bands.Add(new BandViewModel(EqualizerPresets.BandLabels[b], OnBandChanged));
        foreach (var name in EqualizerPresets.Names)
        {
            string n = name;
            Presets.Add(new PresetItem(n, new RelayCommand(() => SelectPreset(n))));
        }
        ResetCommand = new RelayCommand(() => SelectPreset("Flat"));
        TogglePanelCommand = new RelayCommand(() => IsPanelOpen = !IsPanelOpen);
        ToggleEnabledCommand = new RelayCommand(() => IsEnabled = !IsEnabled);
        SelectPreset("Flat", save: false);
    }

    public ObservableCollection<BandViewModel> Bands { get; } = new();
    public ObservableCollection<PresetItem> Presets { get; } = new();
    public ICommand ResetCommand { get; }
    public ICommand TogglePanelCommand { get; }
    public ICommand ToggleEnabledCommand { get; }

    public bool IsPanelOpen { get => _panelOpen; set => Set(ref _panelOpen, value); }

    public bool IsEnabled
    {
        get => _enabled;
        set
        {
            if (!Set(ref _enabled, value)) return;
            _settings.Enabled = value;
            if (_ui != null) _ui.EqualizerOn = value;
            Raise(nameof(StatusText));
        }
    }

    public bool VisualizerOn
    {
        get => _visualizerOn;
        set
        {
            if (!Set(ref _visualizerOn, value)) return;
            if (_ui != null) _ui.VisualizerOn = value;
        }
    }

    public string CurrentPreset { get => _currentPreset; private set { if (Set(ref _currentPreset, value)) Raise(nameof(StatusText)); } }

    public string StatusText => IsEnabled ? $"EQ · {CurrentPreset}" : "EQ aus";

    /// <summary>Lädt die gespeicherten Werte und sorgt dafür, dass Änderungen in <paramref name="ui"/> landen.</summary>
    public void Bind(UiSettings ui)
    {
        _ui = null; // beim Laden nicht zurückschreiben
        IsEnabled = ui.EqualizerOn;
        VisualizerOn = ui.VisualizerOn;
        var gains = EqualizerPresets.Sanitize(ui.EqualizerGains);
        if (gains.All(g => g == 0) && EqualizerPresets.Exists(ui.EqualizerPreset)) gains = EqualizerPresets.Get(ui.EqualizerPreset);
        Apply(gains, save: false);
        _ui = ui;
    }

    public void SelectPreset(string name, bool save = true) => Apply(EqualizerPresets.Get(name), save);

    private void Apply(double[] gains, bool save)
    {
        _suppress = true;
        try
        {
            for (int b = 0; b < EqualizerPresets.Bands; b++) Bands[b].SetSilently(gains[b]);
        }
        finally { _suppress = false; }
        Commit(gains, save);
    }

    private void OnBandChanged()
    {
        if (_suppress) return;
        Commit(Bands.Select(b => b.Gain).ToArray(), true);
    }

    private void Commit(double[] gains, bool _)
    {
        _settings.Gains = gains;
        string match = EqualizerPresets.Match(gains);
        CurrentPreset = match;
        foreach (var p in Presets) p.IsSelected = p.Name == match;
        if (_ui != null)
        {
            _ui.EqualizerGains = gains;
            _ui.EqualizerPreset = match;
        }
    }
}
