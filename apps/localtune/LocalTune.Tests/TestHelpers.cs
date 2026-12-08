using System.Text;
using LocalTune.Core.Data;
using LocalTune.Core.Models;

namespace LocalTune.Tests;

/// <summary>Erzeugt synthetische MP3-Dateien (gültige MPEG-1-Layer-3-Frames, 128 kbit/s, 44,1 kHz) mit ID3-Tags.</summary>
public static class Mp3Builder
{
    public const int FrameSize = 417;      // 144 * 128000 / 44100
    public const double FrameSeconds = 1152.0 / 44100.0;

    public static byte[] AudioFrames(int frames)
    {
        var data = new byte[frames * FrameSize];
        for (int i = 0; i < frames; i++)
        {
            int o = i * FrameSize;
            data[o] = 0xFF; data[o + 1] = 0xFB; data[o + 2] = 0x90; data[o + 3] = 0x00;
        }
        return data;
    }

    private static byte[] SyncSafe(int n) =>
        new[] { (byte)((n >> 21) & 0x7F), (byte)((n >> 14) & 0x7F), (byte)((n >> 7) & 0x7F), (byte)(n & 0x7F) };

    private static byte[] BigEndian(int n) =>
        new[] { (byte)(n >> 24), (byte)(n >> 16), (byte)(n >> 8), (byte)n };

    /// <summary>Textframe mit Kodierung 0 = Latin-1, 1 = UTF-16 mit BOM, 3 = UTF-8.</summary>
    public static byte[] TextFrame(int version, string id, string text, byte encoding = 3)
    {
        byte[] body = encoding switch
        {
            0 => Encoding.Latin1.GetBytes(text),
            1 => Encoding.Unicode.GetPreamble().Concat(Encoding.Unicode.GetBytes(text)).ToArray(),
            _ => Encoding.UTF8.GetBytes(text)
        };
        var payload = new byte[] { encoding }.Concat(body).ToArray();
        var frame = new List<byte>();
        frame.AddRange(Encoding.ASCII.GetBytes(id));
        frame.AddRange(version == 4 ? SyncSafe(payload.Length) : BigEndian(payload.Length));
        frame.AddRange(new byte[] { 0, 0 });
        frame.AddRange(payload);
        return frame.ToArray();
    }

    public static byte[] Id3v2(int version, params byte[][] frames)
    {
        int size = frames.Sum(f => f.Length);
        var tag = new List<byte>();
        tag.AddRange(Encoding.ASCII.GetBytes("ID3"));
        tag.AddRange(new byte[] { (byte)version, 0, 0 });
        tag.AddRange(SyncSafe(size));
        foreach (var f in frames) tag.AddRange(f);
        return tag.ToArray();
    }

    public static byte[] Id3v1(string title, string artist, string album, string year, int track, byte genre)
    {
        var tag = new byte[128];
        Encoding.ASCII.GetBytes("TAG").CopyTo(tag, 0);
        void Put(string s, int offset, int max) { var b = Encoding.Latin1.GetBytes(s); Array.Copy(b, 0, tag, offset, Math.Min(b.Length, max)); }
        Put(title, 3, 30); Put(artist, 33, 30); Put(album, 63, 30); Put(year, 93, 4);
        if (track > 0) { tag[125] = 0; tag[126] = (byte)track; }
        tag[127] = genre;
        return tag;
    }

    public static byte[] Build(byte[]? id3v2, int frames, byte[]? id3v1 = null)
    {
        var all = new List<byte>();
        if (id3v2 != null) all.AddRange(id3v2);
        all.AddRange(AudioFrames(frames));
        if (id3v1 != null) all.AddRange(id3v1);
        return all.ToArray();
    }

    /// <summary>Frames für ca. n Sekunden.</summary>
    public static int FramesFor(double seconds) => (int)Math.Ceiling(seconds / FrameSeconds);
}

public sealed class TempDir : IDisposable
{
    public string Path { get; } = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "LocalTuneTests_" + Guid.NewGuid().ToString("N"));

    public TempDir() => Directory.CreateDirectory(Path);

    public string File(string name) => System.IO.Path.Combine(Path, name);

    public string Write(string relative, byte[] bytes)
    {
        var full = File(relative);
        Directory.CreateDirectory(System.IO.Path.GetDirectoryName(full)!);
        System.IO.File.WriteAllBytes(full, bytes);
        return full;
    }

    public void Dispose()
    {
        try { Directory.Delete(Path, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }
}

public static class Tracks
{
    public static Track Make(int i, string? title = null, string? artist = null, string? album = null, string genre = "Rock",
        int plays = 0, bool fav = false, int duration = 200)
    {
        var t = new Track
        {
            Id = i,
            FilePath = $@"C:\Musik\Artist{i % 50}\Album{i % 10}\{i:D5}.mp3",
            Title = title ?? $"Titel {i:D5}",
            Artist = artist ?? $"Artist {i % 50}",
            Album = album ?? $"Album {i % 10}",
            Genre = genre,
            TrackNumber = i % 12 + 1,
            DurationSec = duration,
            PlayCount = plays,
            IsFavorite = fav,
            AddedAt = new DateTime(2024, 1, 1).AddMinutes(i)
        };
        t.BuildSearchText();
        return t;
    }
}

public static class TestDb
{
    public static Database Create(TempDir dir, string name = "test.db")
    {
        var db = new Database(dir.File(name));
        db.Migrate();
        return db;
    }
}
