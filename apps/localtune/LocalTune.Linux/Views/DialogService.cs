using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Platform.Storage;
using Avalonia.Threading;
using LocalTune.Core.Models;
using LocalTune.ViewModels;

namespace LocalTune.Views;

/// <summary>
/// Dialoge wie unter Windows. Das ViewModel erwartet synchrone Antworten (bool/string); Avalonia-Dialoge sind
/// asynchron – deshalb läuft während eines Dialogs eine verschachtelte Ereignisschleife, bis er geschlossen ist.
/// </summary>
public sealed class DialogService : IDialogService
{
    private readonly MainWindow _owner;

    public DialogService(MainWindow owner) => _owner = owner;

    private static T Wait<T>(Task<T> task)
    {
        if (!task.IsCompleted)
        {
            using var cts = new CancellationTokenSource();
            task.ContinueWith(_ => cts.Cancel(), TaskScheduler.FromCurrentSynchronizationContext());
            Dispatcher.UIThread.MainLoop(cts.Token);
        }
        return task.GetAwaiter().GetResult();
    }

    private void ShowModal(Window w)
    {
        if (!_owner.IsVisible) { w.Show(); return; }
        Wait(w.ShowDialog<object?>(_owner));
    }

    private static Window CreateWindow(string title, double width) => new()
    {
        Title = title,
        Width = width,
        SizeToContent = SizeToContent.Height,
        CanResize = false,
        WindowStartupLocation = WindowStartupLocation.CenterOwner,
        ShowInTaskbar = false,
    };

    private static TextBlock Label(string text, bool secondary = false, double bottom = 4) => new()
    {
        Text = text,
        TextWrapping = TextWrapping.Wrap,
        Margin = new Thickness(0, 0, 0, bottom),
        Opacity = secondary ? 0.7 : 1,
    };

    private static Button MakeButton(string text, bool primary, bool isCancel, Action click)
    {
        var b = new Button { Content = text, MinWidth = 96, Margin = new Thickness(8, 0, 0, 0), IsCancel = isCancel, IsDefault = primary };
        if (primary) b.Classes.Add("accent");
        b.Click += (_, _) => click();
        return b;
    }

    private static StackPanel ButtonRow(params Button[] buttons)
    {
        var p = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 18, 0, 0) };
        foreach (var b in buttons) p.Children.Add(b);
        return p;
    }

    public bool Confirm(string title, string message, string yes = "Ja", string no = "Abbrechen")
    {
        bool result = false;
        var w = CreateWindow(title, 460);
        var panel = new StackPanel { Margin = new Thickness(24, 22, 24, 20) };
        panel.Children.Add(new TextBlock { Text = title, FontSize = 17, FontWeight = FontWeight.SemiBold, Margin = new Thickness(0, 0, 0, 10) });
        panel.Children.Add(Label(message));
        panel.Children.Add(ButtonRow(MakeButton(no, false, true, () => w.Close()), MakeButton(yes, true, false, () => { result = true; w.Close(); })));
        w.Content = panel;
        ShowModal(w);
        return result;
    }

    public void Info(string title, string message)
    {
        var w = CreateWindow(title, 460);
        var panel = new StackPanel { Margin = new Thickness(24, 22, 24, 20) };
        panel.Children.Add(new TextBlock { Text = title, FontSize = 17, FontWeight = FontWeight.SemiBold, Margin = new Thickness(0, 0, 0, 10) });
        panel.Children.Add(Label(message));
        panel.Children.Add(ButtonRow(MakeButton("OK", true, true, () => w.Close())));
        w.Content = panel;
        ShowModal(w);
    }

    public string? Prompt(string title, string label, string initial = "")
    {
        string? result = null;
        var w = CreateWindow(title, 440);
        var panel = new StackPanel { Margin = new Thickness(24, 22, 24, 20) };
        panel.Children.Add(new TextBlock { Text = title, FontSize = 17, FontWeight = FontWeight.SemiBold, Margin = new Thickness(0, 0, 0, 10) });
        panel.Children.Add(Label(label, true));
        var box = new TextBox { Text = initial };
        box.AttachedToVisualTree += (_, _) => { box.Focus(); box.SelectAll(); };
        panel.Children.Add(box);
        void Ok() { var t = box.Text?.Trim() ?? ""; if (t.Length == 0) return; result = t; w.Close(); }
        box.KeyDown += (_, e) => { if (e.Key == Key.Enter) Ok(); };
        panel.Children.Add(ButtonRow(MakeButton("Abbrechen", false, true, () => w.Close()), MakeButton("OK", true, false, Ok)));
        w.Content = panel;
        ShowModal(w);
        return result;
    }

    public void Toast(string message) => _owner.ShowToast(message);

    // ── Datei- und Ordnerdialoge ────────────────────────────────────────────
    private static List<FilePickerFileType> ParseFilter(string filter)
    {
        // Windows-Schreibweise „Name|*.a;*.b|Name2|*.*“ in Avalonia-Dateitypen umsetzen
        var list = new List<FilePickerFileType>();
        var parts = filter.Split('|');
        for (int i = 0; i + 1 < parts.Length; i += 2)
            list.Add(new FilePickerFileType(parts[i]) { Patterns = parts[i + 1].Split(';', StringSplitOptions.RemoveEmptyEntries) });
        return list;
    }

    public string? PickFolder(string title, string? initialDirectory = null)
    {
        var sp = _owner.StorageProvider;
        IStorageFolder? start = null;
        if (initialDirectory != null && Directory.Exists(initialDirectory)) start = Wait(sp.TryGetFolderFromPathAsync(initialDirectory));
        var r = Wait(sp.OpenFolderPickerAsync(new FolderPickerOpenOptions { Title = title, AllowMultiple = false, SuggestedStartLocation = start }));
        return r.Count > 0 ? r[0].TryGetLocalPath() : null;
    }

    public string? PickOpenFile(string title, string filter)
    {
        var r = Wait(_owner.StorageProvider.OpenFilePickerAsync(new FilePickerOpenOptions { Title = title, AllowMultiple = false, FileTypeFilter = ParseFilter(filter) }));
        return r.Count > 0 ? r[0].TryGetLocalPath() : null;
    }

    public string? PickSaveFile(string title, string filter, string defaultFileName)
    {
        var r = Wait(_owner.StorageProvider.SaveFilePickerAsync(new FilePickerSaveOptions
        {
            Title = title, SuggestedFileName = defaultFileName, FileTypeChoices = ParseFilter(filter), ShowOverwritePrompt = true
        }));
        return r?.TryGetLocalPath();
    }

    // ── Titel-Details / Tags ────────────────────────────────────────────────
    public bool EditTrack(Track track, bool readOnly)
    {
        bool saved = false;
        var w = CreateWindow(readOnly ? "Details" : "Tag bearbeiten", 560);
        var panel = new StackPanel { Margin = new Thickness(24, 22, 24, 20) };
        var grid = new Grid { ColumnDefinitions = new ColumnDefinitions("130,*") };
        int row = 0;
        TextBox AddField(string label, string value, bool editable)
        {
            grid.RowDefinitions.Add(new RowDefinition(GridLength.Auto));
            var l = Label(label, true, 8);
            l.VerticalAlignment = VerticalAlignment.Center;
            Grid.SetRow(l, row);
            grid.Children.Add(l);
            var box = new TextBox { Text = value, IsReadOnly = !editable, Margin = new Thickness(0, 0, 0, 8) };
            Grid.SetRow(box, row);
            Grid.SetColumn(box, 1);
            grid.Children.Add(box);
            row++;
            return box;
        }
        bool edit = !readOnly;
        var title = AddField("Titel", track.Title, edit);
        var artist = AddField("Künstler", track.Artist, edit);
        var album = AddField("Album", track.Album, edit);
        var genre = AddField("Genre", track.Genre, edit);
        var number = AddField("Titelnummer", track.TrackNumber > 0 ? track.TrackNumber.ToString() : "", edit);
        var year = AddField("Jahr", track.Year > 0 ? track.Year.ToString() : "", edit);
        AddField("Dauer", track.DurationText, false);
        AddField("Bitrate", track.BitRate > 0 ? $"{track.BitRate} kbit/s" : "–", false);
        AddField("Abtastrate", track.SampleRate > 0 ? $"{track.SampleRate} Hz" : "–", false);
        AddField("Abspielungen", track.PlayCount.ToString(), false);
        AddField("Zuletzt gespielt", track.LastPlayed?.ToString("dd.MM.yyyy HH:mm") ?? "–", false);
        AddField("Hinzugefügt", track.AddedAt.ToString("dd.MM.yyyy HH:mm"), false);
        AddField("Datei", track.FilePath, false);
        panel.Children.Add(grid);
        if (!readOnly)
            panel.Children.Add(Label("Hinweis: Änderungen gelten nur für die LocalTune-Bibliothek, die MP3-Datei selbst bleibt unverändert.", true));
        void Save()
        {
            var t = title.Text?.Trim() ?? "";
            if (t.Length == 0) return;
            track.Title = t;
            track.Artist = artist.Text?.Trim() ?? "";
            track.Album = album.Text?.Trim() ?? "";
            track.Genre = genre.Text?.Trim() ?? "";
            track.TrackNumber = int.TryParse(number.Text?.Trim(), out var n) && n > 0 ? n : 0;
            track.Year = int.TryParse(year.Text?.Trim(), out var y) && y > 0 ? y : 0;
            saved = true;
            w.Close();
        }
        panel.Children.Add(readOnly
            ? ButtonRow(MakeButton("Schließen", true, true, () => w.Close()))
            : ButtonRow(MakeButton("Abbrechen", false, true, () => w.Close()), MakeButton("Speichern", true, false, Save)));
        w.Content = new ScrollViewer { Content = panel, MaxHeight = 900 };
        ShowModal(w);
        return saved;
    }

    public bool ShowSettings(SettingsModel model)
    {
        bool saved = false;
        var w = CreateWindow("Einstellungen", 540);
        var panel = new StackPanel { Margin = new Thickness(24, 22, 24, 20) };
        panel.Children.Add(new TextBlock { Text = "Einstellungen", FontSize = 18, FontWeight = FontWeight.SemiBold, Margin = new Thickness(0, 0, 0, 14) });
        var wav = new CheckBox { Content = "Auch .wav-Dateien beim Import berücksichtigen", IsChecked = model.ScanWav, Margin = new Thickness(0, 0, 0, 14) };
        panel.Children.Add(wav);
        panel.Children.Add(Label("Daten-Ordner", true));
        panel.Children.Add(Label(model.DataDirectory, false, 8));
        panel.Children.Add(Label("Datenbank", true));
        panel.Children.Add(Label(model.DatabaseFile, false, 8));
        panel.Children.Add(Label(model.Info, true));
        var open = MakeButton("Daten-Ordner öffnen", false, false, () =>
        {
            try { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("xdg-open") { ArgumentList = { model.DataDirectory } }); }
            catch (Exception) { /* nicht kritisch */ }
        });
        open.Margin = new Thickness(0, 14, 0, 0);
        open.HorizontalAlignment = HorizontalAlignment.Left;
        panel.Children.Add(open);
        panel.Children.Add(ButtonRow(MakeButton("Abbrechen", false, true, () => w.Close()),
            MakeButton("OK", true, false, () => { model.ScanWav = wav.IsChecked == true; saved = true; w.Close(); })));
        w.Content = panel;
        ShowModal(w);
        return saved;
    }
}
