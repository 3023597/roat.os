using LocalTune.Core.Services;

namespace LocalTune.Tests;

public class TagReaderTests
{
    private static TagInfo ReadBytes(byte[] data)
    {
        using var ms = new MemoryStream(data);
        return TagReader.Read(ms);
    }

    [Theory]
    [InlineData(3)]
    [InlineData(4)]
    public void Id3v2_TextFrames_AreRead(int version)
    {
        var tag = Mp3Builder.Id3v2(version,
            Mp3Builder.TextFrame(version, "TIT2", "Über den Wolken"),
            Mp3Builder.TextFrame(version, "TPE1", "Reinhard Mey"),
            Mp3Builder.TextFrame(version, "TALB", "Wie vor Jahr und Tag"),
            Mp3Builder.TextFrame(version, "TRCK", "7/12"),
            Mp3Builder.TextFrame(version, "TCON", "Folk"),
            Mp3Builder.TextFrame(version, version == 4 ? "TDRC" : "TYER", "1974"));
        var info = ReadBytes(Mp3Builder.Build(tag, Mp3Builder.FramesFor(10)));

        Assert.True(info.AudioValid);
        Assert.True(info.HasId3v2);
        Assert.Equal("Über den Wolken", info.Title);
        Assert.Equal("Reinhard Mey", info.Artist);
        Assert.Equal("Wie vor Jahr und Tag", info.Album);
        Assert.Equal(7, info.TrackNumber);
        Assert.Equal("Folk", info.Genre);
        Assert.Equal(1974, info.Year);
        Assert.InRange(info.DurationSec, 9, 11);
        Assert.Equal(128, info.BitRate);
        Assert.Equal(44100, info.SampleRate);
    }

    [Theory]
    [InlineData((byte)0)]
    [InlineData((byte)1)]
    [InlineData((byte)3)]
    public void Id3v2_TextEncodings_AreDecoded(byte encoding)
    {
        var text = encoding == 0 ? "Käse & Müsli" : "Käse & Müsli – 日本";
        var tag = Mp3Builder.Id3v2(3, Mp3Builder.TextFrame(3, "TIT2", text, encoding));
        var info = ReadBytes(Mp3Builder.Build(tag, Mp3Builder.FramesFor(3)));
        Assert.Equal(text, info.Title);
    }

    [Fact]
    public void Id3v1_Only_IsRead()
    {
        var v1 = Mp3Builder.Id3v1("Alter Titel", "Alte Band", "Altes Album", "1999", 5, 17);
        var info = ReadBytes(Mp3Builder.Build(null, Mp3Builder.FramesFor(6), v1));

        Assert.True(info.AudioValid);
        Assert.True(info.HasId3v1);
        Assert.False(info.HasId3v2);
        Assert.Equal("Alter Titel", info.Title);
        Assert.Equal("Alte Band", info.Artist);
        Assert.Equal("Altes Album", info.Album);
        Assert.Equal(1999, info.Year);
        Assert.Equal(5, info.TrackNumber);
        Assert.Equal("Rock", info.Genre); // ID3v1-Genre 17
    }

    [Fact]
    public void Id3v2_WinsOver_Id3v1_ButV1FillsNothingWrong()
    {
        var v2 = Mp3Builder.Id3v2(3, Mp3Builder.TextFrame(3, "TIT2", "Neu"));
        var v1 = Mp3Builder.Id3v1("Alt", "Alter Künstler", "", "", 0, 255);
        var info = ReadBytes(Mp3Builder.Build(v2, Mp3Builder.FramesFor(4), v1));
        Assert.Equal("Neu", info.Title);
    }

    [Fact]
    public void NoTags_ButValidAudio_IsValid()
    {
        var info = ReadBytes(Mp3Builder.Build(null, Mp3Builder.FramesFor(5)));
        Assert.True(info.AudioValid);
        Assert.Equal("", info.Title);
        Assert.InRange(info.DurationSec, 4, 6);
    }

    [Fact]
    public void Garbage_IsNotValidAudio()
    {
        var rnd = new Random(1);
        var data = new byte[20000];
        rnd.NextBytes(data);
        for (int i = 0; i < data.Length; i++) if (data[i] == 0xFF) data[i] = 0x10; // keine Sync-Bytes
        Assert.False(ReadBytes(data).AudioValid);
    }

    [Fact]
    public void EmptyFile_IsNotValidAudio()
    {
        Assert.False(ReadBytes(Array.Empty<byte>()).AudioValid);
    }

    [Fact]
    public void BrokenId3v2Size_DoesNotThrow()
    {
        var tag = Mp3Builder.Id3v2(3, Mp3Builder.TextFrame(3, "TIT2", "Test"));
        var data = Mp3Builder.Build(tag, Mp3Builder.FramesFor(2));
        // Tag-Größe auf Unsinn setzen
        data[6] = 0x7F; data[7] = 0x7F; data[8] = 0x7F; data[9] = 0x7F;
        var ex = Record.Exception(() => ReadBytes(data));
        Assert.Null(ex);
    }

    [Fact]
    public void ReadFile_ReadsFromDisk()
    {
        using var dir = new TempDir();
        var tag = Mp3Builder.Id3v2(4, Mp3Builder.TextFrame(4, "TIT2", "Datei-Test"), Mp3Builder.TextFrame(4, "TPE1", "Band"));
        var path = dir.Write("a.mp3", Mp3Builder.Build(tag, Mp3Builder.FramesFor(8)));
        var info = TagReader.ReadFile(path);
        Assert.True(info.AudioValid);
        Assert.Equal("Datei-Test", info.Title);
        Assert.Equal("Band", info.Artist);
    }

    [Theory]
    [InlineData("(17)", "Rock")]
    [InlineData("17", "Rock")]
    [InlineData("Jazz", "Jazz")]
    [InlineData("", "")]
    public void ParseGenre_Works(string raw, string expected)
    {
        Assert.Equal(expected, TagReader.ParseGenre(raw));
    }

    [Theory]
    [InlineData("7/12", 7)]
    [InlineData("03", 3)]
    [InlineData("", 0)]
    [InlineData("abc", 0)]
    public void ParseLeadingInt_Works(string text, int expected)
    {
        Assert.Equal(expected, TagReader.ParseLeadingInt(text));
    }

    [Theory]
    [InlineData("1974", 1974)]
    [InlineData("2001-05-04", 2001)]
    [InlineData("", 0)]
    public void ParseYear_Works(string text, int expected)
    {
        Assert.Equal(expected, TagReader.ParseYear(text));
    }
}

public class TrackFactoryTests
{
    [Fact]
    public void FallbackFromFolderStructure_ArtistAlbumTitle()
    {
        using var dir = new TempDir();
        var file = dir.Write(@"Musik\Die Ärzte\Jazz ist anders\03 - Schrei nach Liebe.mp3", Mp3Builder.Build(null, 20));
        var info = TagReader.ReadFile(file);
        var t = TrackFactory.Create(file, System.IO.Path.Combine(dir.Path, "Musik"), 1, info);
        Assert.Equal("Die Ärzte", t.Artist);
        Assert.Equal("Jazz ist anders", t.Album);
        Assert.Equal("Schrei nach Liebe", t.Title);
        Assert.Equal(3, t.TrackNumber);
    }

    [Fact]
    public void InvalidFile_IsMarkedUnreadable()
    {
        var t = TrackFactory.Create(@"C:\x\kaputt.mp3", @"C:\x", 1, null);
        Assert.True(t.Unreadable);
        Assert.Equal("kaputt", t.Title);
    }

    [Fact]
    public void DupKey_IgnoresCaseAndNeedsAllParts()
    {
        Assert.Equal(TrackKeys.DupKey("Song", "Band", 200), TrackKeys.DupKey(" song ", "BAND", 200));
        Assert.Null(TrackKeys.DupKey("", "Band", 200));
        Assert.Null(TrackKeys.DupKey("Song", "Band", 0));
        Assert.NotEqual(TrackKeys.DupKey("Song", "Band", 200), TrackKeys.DupKey("Song", "Band", 201));
    }
}
