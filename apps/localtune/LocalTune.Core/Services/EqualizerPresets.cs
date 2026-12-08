namespace LocalTune.Core.Services;

/// <summary>10-Band-Equalizer: Bandmitten und Presets (Verstärkung in dB, je Band ±12 dB).</summary>
public static class EqualizerPresets
{
    public const int Bands = 10;
    public const double MaxGainDb = 12;
    public const string CustomName = "Benutzerdefiniert";

    public static readonly double[] Frequencies = { 32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000 };

    public static readonly string[] BandLabels = { "32", "64", "125", "250", "500", "1k", "2k", "4k", "8k", "16k" };

    private static readonly (string Name, double[] Gains)[] Items =
    {
        ("Flat",         new double[] {  0,  0,  0,  0,  0,  0,  0,  0,  0,  0 }),
        ("Klassik",      new double[] {  0,  0,  0,  0,  0,  0, -3, -3, -3, -5 }),
        ("Techno",       new double[] {  6,  4,  0, -4, -3,  0,  6,  7,  7,  6 }),
        ("Bass",         new double[] {  8,  7,  5,  3,  1,  0,  0,  0,  0,  0 }),
        ("Bass + Höhen", new double[] {  6,  5,  3,  0, -2, -1,  0,  3,  5,  6 }),
        ("Rock",         new double[] {  5,  4,  2,  0, -1, -1,  1,  3,  4,  5 }),
        ("Pop",          new double[] { -1,  2,  4,  4,  2,  0, -1, -1, -1, -1 }),
        ("Jazz",         new double[] {  3,  2,  1,  2, -2, -2,  0,  1,  2,  3 }),
        ("Stimme",       new double[] { -3, -3, -2,  1,  4,  4,  3,  1,  0, -1 }),
        ("Höhen",        new double[] {  0,  0,  0,  0,  0,  2,  4,  6,  8,  9 }),
    };

    public static IReadOnlyList<string> Names => Items.Select(i => i.Name).ToList();

    public static double[] Get(string name)
    {
        foreach (var i in Items)
            if (string.Equals(i.Name, name, StringComparison.OrdinalIgnoreCase)) return (double[])i.Gains.Clone();
        return new double[Bands];
    }

    public static bool Exists(string name) => Items.Any(i => string.Equals(i.Name, name, StringComparison.OrdinalIgnoreCase));

    /// <summary>Name des passenden Presets oder <see cref="CustomName"/>.</summary>
    public static string Match(IReadOnlyList<double> gains)
    {
        foreach (var i in Items)
        {
            bool same = gains.Count == Bands;
            for (int b = 0; same && b < Bands; b++) same = Math.Abs(gains[b] - i.Gains[b]) < 0.05;
            if (same) return i.Name;
        }
        return CustomName;
    }

    public static double[] Sanitize(IReadOnlyList<double>? gains)
    {
        var result = new double[Bands];
        if (gains == null) return result;
        for (int b = 0; b < Bands && b < gains.Count; b++)
            result[b] = double.IsFinite(gains[b]) ? Math.Clamp(gains[b], -MaxGainDb, MaxGainDb) : 0;
        return result;
    }

    /// <summary>Vorverstärkung (negativ), damit Anhebungen nicht übersteuern: Hälfte der größten Anhebung.</summary>
    public static double PreampDb(IReadOnlyList<double> gains)
    {
        double max = 0;
        foreach (var g in gains) max = Math.Max(max, g);
        return -max * 0.6;
    }
}
