using System.Windows.Input;
using LocalTune.Core.Models;
using LocalTune.Helpers;

namespace LocalTune.ViewModels;

public enum SidebarKind { Header, AllTracks, Folders, Artists, Albums, Genres, Favorites, Playlist, Folder }

public sealed class SidebarItem : ObservableObject
{
    private string _label = "";
    private int _count;

    public SidebarKind Kind { get; init; }
    public string Icon { get; init; } = "";
    public long Id { get; init; }
    public ICommand? AddCommand { get; init; }
    public string? AddToolTip { get; init; }
    /// <summary>Zweiter Knopf in der Kopfzeile (z. B. „Playlist importieren“).</summary>
    public ICommand? ImportCommand { get; init; }
    public string? ImportToolTip { get; init; }
    /// <summary>Pfad (nur Ordner-Einträge).</summary>
    public string? Path { get; init; }

    public string Label { get => _label; set => Set(ref _label, value); }

    /// <summary>Einfügemarkierung beim Umsortieren per Drag &amp; Drop: "", "Above" oder "Below".</summary>
    public string DropMark { get => _dropMark; set => Set(ref _dropMark, value); }
    private string _dropMark = "";

    public int Count
    {
        get => _count;
        set { if (Set(ref _count, value)) Raise(nameof(CountText)); }
    }

    public string CountText => _count > 0 ? _count.ToString("N0") : "";
    public bool IsHeader => Kind == SidebarKind.Header;
    public bool HasAdd => AddCommand != null;
    public bool HasImport => ImportCommand != null;

    public string PersistKey => Kind.ToString();
}

public sealed class BrowseEntry
{
    public string Name { get; init; } = "";
    public string Display { get; init; } = "";
    public int Count { get; init; }
    public bool IsAll { get; init; }
    public string CountText => Count.ToString("N0");
}

public sealed class SortOption
{
    public string Key { get; init; } = "";
    public string Label { get; init; } = "";
    public bool DefaultDescending { get; init; }

    public static readonly SortOption[] All =
    {
        new() { Key = "Title", Label = "Titel" },
        new() { Key = "Artist", Label = "Künstler" },
        new() { Key = "Album", Label = "Album" },
        new() { Key = "Genre", Label = "Genre" },
        new() { Key = "PlayCount", Label = "Abspielungen", DefaultDescending = true },
        new() { Key = "AddedAt", Label = "Hinzugefügt", DefaultDescending = true },
        new() { Key = "IsFavorite", Label = "Favoriten zuerst", DefaultDescending = true },
        new() { Key = "LastPlayed", Label = "Zuletzt gespielt", DefaultDescending = true },
        new() { Key = "DurationSec", Label = "Dauer" },
        new() { Key = "FilePath", Label = "Dateipfad" },
        new() { Key = "FileDate", Label = "Dateidatum", DefaultDescending = true },
        new() { Key = "TrackNumber", Label = "Titelnummer" }
    };

    public static SortOption? Find(string key) => All.FirstOrDefault(o => o.Key == key);
}

/// <summary>Alles, was das ViewModel an Dialogen/UI-Diensten braucht (vom Fenster implementiert).</summary>
public interface IDialogService
{
    bool Confirm(string title, string message, string yes = "Ja", string no = "Abbrechen");
    void Info(string title, string message);
    string? Prompt(string title, string label, string initial = "");
    string? PickFolder(string title, string? initialDirectory = null);
    string? PickOpenFile(string title, string filter);
    string? PickSaveFile(string title, string filter, string defaultFileName);
    bool EditTrack(Track track, bool readOnly);
    bool ShowSettings(SettingsModel model);
    void Toast(string message);
}

public sealed class SettingsModel
{
    public bool ScanWav { get; set; }
    public string DataDirectory { get; set; } = "";
    public string DatabaseFile { get; set; } = "";
    public string Info { get; set; } = "";
}
