using Avalonia;
using Avalonia.Media.Imaging;
using Avalonia.Styling;
using LocalTune.Core.Services;

namespace LocalTune.Services;

/// <summary>Hell/Dunkel wie unter Windows – unter Avalonia über die Themenvariante (Farben in App.axaml).</summary>
public static class ThemeService
{
    public static bool IsDark { get; private set; }

    public static void Apply(bool dark)
    {
        if (Application.Current != null) Application.Current.RequestedThemeVariant = dark ? ThemeVariant.Dark : ThemeVariant.Light;
        IsDark = dark;
    }
}

public static class CoverLoader
{
    /// <summary>Lädt das eingebettete Cover erst bei Bedarf und skaliert es klein (160 px).</summary>
    public static Task<Bitmap?> LoadAsync(string filePath) => Task.Run<Bitmap?>(() =>
    {
        try
        {
            var bytes = TagReader.ReadCover(filePath);
            if (bytes == null || bytes.Length == 0) return null;
            using var ms = new MemoryStream(bytes);
            return Bitmap.DecodeToWidth(ms, 160);
        }
        catch (Exception)
        {
            return null;
        }
    });
}
