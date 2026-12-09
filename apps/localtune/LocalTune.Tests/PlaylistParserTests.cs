using System.Text;
using LocalTune.Core.Models;
using LocalTune.Core.Services;

namespace LocalTune.Tests;

public class PlaylistParserTests
{
    private static readonly Func<string, bool> AllExist = _ => true;

    [Fact]
    public void M3u_ExtendedHeader_AndComments_AreSkipped()
    {
        const string text = "#EXTM3U\r\n#EXTINF:123,Band - Song\r\nC:\\Musik\\a.mp3\r\n\r\n# Kommentar\r\nC:\\Musik\\b.mp3\r\n";
        var p = PlaylistParser.ParseText(text, @"C:\Playlists", "Test", AllExist);
        Assert.Equal(new[] { @"C:\Musik\a.mp3", @"C:\Musik\b.mp3" }, p.Entries);
        Assert.Empty(p.Missing);
        Assert.Equal("Test", p.Name);
    }

    [Fact]
    public void Txt_OnePathPerLine_WithLfOnly()
    {
        const string text = "# Meine Liste – exportiert am 01.01.2026\nC:\\Musik\\a.mp3\nC:\\Musik\\b.mp3\n";
        var p = PlaylistParser.ParseText(text, @"C:\", "Liste", AllExist);
        Assert.Equal(2, p.Entries.Count);
    }

    [Fact]
    public void RelativePaths_AreResolvedAgainstPlaylistFolder()
    {
        var p = PlaylistParser.ParseText("..\\Musik\\a.mp3\nb.mp3\n", @"C:\Playlists\Sub", "Rel", AllExist);
        Assert.Equal(@"C:\Playlists\Musik\a.mp3", p.Entries[0]);
        Assert.Equal(@"C:\Playlists\Sub\b.mp3", p.Entries[1]);
    }

    [Fact]
    public void MissingFiles_AreReportedSeparately()
    {
        var p = PlaylistParser.ParseText("C:\\da.mp3\nC:\\weg.mp3\n", @"C:\", "M", path => path.EndsWith("da.mp3"));
        Assert.Equal(2, p.Entries.Count);   // Entries = alle Zeilen, Missing = die fehlenden davon
        Assert.Single(p.Missing);
        Assert.EndsWith("weg.mp3", p.Missing[0]);
    }

    [Fact]
    public void File_Utf8WithBom_AndUmlauts()
    {
        using var dir = new TempDir();
        var path = dir.File("Äpfel.m3u8");
        File.WriteAllText(path, "#EXTM3U\nC:\\Musik\\Müller – Größe.mp3\n", new UTF8Encoding(true));
        var p = PlaylistParser.Parse(path, AllExist);
        Assert.Equal("Äpfel", p.Name);
        Assert.Equal(@"C:\Musik\Müller – Größe.mp3", Assert.Single(p.Entries));
    }

    [Fact]
    public void File_AnsiEncodedM3u_IsDecodedLeniently()
    {
        using var dir = new TempDir();
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
        var path = dir.File("alt.m3u");
        File.WriteAllBytes(path, Encoding.GetEncoding(1252).GetBytes("C:\\Musik\\Böhse Onkelz.mp3\r\n"));
        var p = PlaylistParser.Parse(path, AllExist);
        Assert.Equal(@"C:\Musik\Böhse Onkelz.mp3", Assert.Single(p.Entries));
    }

    [Fact]
    public void Empty_File_GivesNoEntries()
    {
        var p = PlaylistParser.ParseText("", @"C:\", "leer", AllExist);
        Assert.Empty(p.Entries);
    }
}

public class PlaylistExporterTests
{
    private static readonly string[] Paths = { @"C:\Musik\a.mp3", @"C:\Musik\ö.mp3" };

    [Fact]
    public void M3u_StartsWithExtM3u_AndUsesCrLf()
    {
        var text = PlaylistExporter.Build("X", Paths, PlaylistFormat.M3u);
        Assert.StartsWith("#EXTM3U\r\n", text);
        Assert.Contains("C:\\Musik\\a.mp3\r\n", text);
    }

    [Fact]
    public void Txt_HasCommentHeader_WithDate()
    {
        var text = PlaylistExporter.Build("Meine Liste", Paths, PlaylistFormat.Txt, new DateTime(2026, 12, 6));
        Assert.StartsWith("# Meine Liste – exportiert am 06.12.2026\r\n", text);
    }

    [Fact]
    public void Write_UsesUtf8WithoutBom()
    {
        using var dir = new TempDir();
        var file = dir.File("x.m3u");
        PlaylistExporter.Write(file, "X", Paths, PlaylistFormat.M3u);
        var bytes = File.ReadAllBytes(file);
        Assert.NotEqual(0xEF, bytes[0]);
        Assert.Equal((byte)'#', bytes[0]);
    }

    [Fact]
    public void RoundTrip_ExportThenParse_GivesSamePaths()
    {
        foreach (var format in new[] { PlaylistFormat.M3u, PlaylistFormat.Txt })
        {
            using var dir = new TempDir();
            var file = dir.File(format == PlaylistFormat.M3u ? "r.m3u" : "r.txt");
            PlaylistExporter.Write(file, "R", Paths, format);
            var parsed = PlaylistParser.Parse(file, _ => true);
            Assert.Equal(Paths, parsed.Entries);
        }
    }

    [Fact]
    public void Split_CountsMissing()
    {
        var (existing, missing) = PlaylistExporter.Split(new[] { "a", "b", "", "c" }, p => p != "b");
        Assert.Equal(new[] { "a", "c" }, existing);
        Assert.Equal(2, missing);
    }

    private const string ItunesHead = "Titelname\tKünstler\tAlbum\tOrt\r\n";

    [Fact]
    public void ItunesExport_ReadsPathFromColumnOrt_AndKeepsTitleAndArtist()
    {
        var text = ItunesHead +
            "Allein Allein\tPolarkreis 18\tCharts\tH:\\__MP3\\JANUAR09\\002-allein.mp3\r\n" +
            "Numb\tLinkin Park\tMeteora\tH:\\__MP3\\FEBRUAR04\\Linkin Park - Numb.MP3\r\n\r\n";
        var p = PlaylistParser.ParseText(text, @"C:\", "iTunes", _ => false);
        Assert.True(p.IsItunesExport);
        Assert.Equal(new[] { @"H:\__MP3\JANUAR09\002-allein.mp3", @"H:\__MP3\FEBRUAR04\Linkin Park - Numb.MP3" }, p.Entries);
        Assert.Equal(("Allein Allein", "Polarkreis 18"), p.Info[0]);
        Assert.Equal(2, p.Missing.Count);
    }

    [Fact]
    public void ItunesExport_Utf16WithBom_IsReadFromFile()
    {
        var dir = Path.Combine(Path.GetTempPath(), "lt_" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            var file = Path.Combine(dir, "Meine Lieblingstitel.txt");
            File.WriteAllText(file, ItunesHead + "Männer\tGrönemeier\tBochum\tH:\\__MP3\\POP\\Männer.mp3\r\n", System.Text.Encoding.Unicode);
            var p = PlaylistParser.Parse(file);
            Assert.Single(p.Entries);
            Assert.Equal(@"H:\__MP3\POP\Männer.mp3", p.Entries[0]);
        }
        finally { Directory.Delete(dir, true); }
    }

    private static Track Lib(int id, string path, string title = "x", string artist = "y")
    {
        var t = Tracks.Make(id, title, artist);
        t.FilePath = path;
        return t;
    }

    [Fact]
    public void Matcher_FindsTrackOnNewDrive_ByFileNameAndFolderTail()
    {
        var library = new[]
        {
            Lib(1, @"\\nas\musik\Monatliche einzeldownloads\JANUAR09\002-allein.mp3"),
            Lib(2, @"\\nas\musik\Anderes\002-allein.mp3"),
        };
        var p = PlaylistParser.ParseText("Titelname\tOrt\r\nA\tH:\\__MP3\\Monatliche einzeldownloads\\JANUAR09\\002-allein.mp3\r\n", @"C:\", "x", _ => false);
        var m = PlaylistMatcher.Resolve(library, p, _ => null);
        Assert.Equal(1, m[0].Track!.Id);
        Assert.True(m[0].ByName);
    }

    [Fact]
    public void Matcher_ExactPathWins_AndAmbiguousFileNameIsNotGuessed()
    {
        var library = new[] { Lib(1, @"D:\a\song.mp3"), Lib(2, @"D:\b\song.mp3") };
        var p = PlaylistParser.ParseText("D:\\a\\song.mp3\nH:\\c\\song.mp3\n", @"C:\", "x", _ => false);
        var m = PlaylistMatcher.Resolve(library, p, path => library.FirstOrDefault(t => t.FilePath == path));
        Assert.Equal(1, m[0].Track!.Id);
        Assert.False(m[0].ByName);
        Assert.Null(m[1].Track);          // zwei gleich gute Kandidaten: nicht raten
    }

    [Fact]
    public void Matcher_FallsBackToTitleAndArtist_WhenFileNameDiffers()
    {
        var library = new[] { Lib(1, @"D:\neu\umbenannt.mp3", "Numb", "Linkin Park") };
        var p = PlaylistParser.ParseText("Titelname\tKünstler\tOrt\r\nNumb\tLinkin Park\tH:\\alt\\Linkin Park - Numb.MP3\r\n", @"C:\", "x", _ => false);
        var m = PlaylistMatcher.Resolve(library, p, _ => null);
        Assert.Equal(1, m[0].Track!.Id);
    }
}
