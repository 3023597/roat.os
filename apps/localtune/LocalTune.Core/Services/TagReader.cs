using System.Text;

namespace LocalTune.Core.Services;

public sealed class TagInfo
{
    public string Title { get; set; } = "";
    public string Artist { get; set; } = "";
    public string Album { get; set; } = "";
    public string Genre { get; set; } = "";
    public int TrackNumber { get; set; }
    public int Year { get; set; }
    public int DurationSec { get; set; }
    /// <summary>kbit/s</summary>
    public int BitRate { get; set; }
    public int SampleRate { get; set; }
    /// <summary>Es wurde ein gültiger MP3-Frame gefunden.</summary>
    public bool AudioValid { get; set; }
    public bool HasId3v2 { get; set; }
    public bool HasId3v1 { get; set; }
}

internal readonly struct Mp3Header
{
    public int Version { get; init; }      // 1 = MPEG-1, 2 = MPEG-2, 25 = MPEG-2.5
    public int Layer { get; init; }        // 1..3
    public int Bitrate { get; init; }      // kbit/s
    public int SampleRate { get; init; }
    public bool HasCrc { get; init; }
    public bool IsMono { get; init; }
    public int FrameLength { get; init; }
    public int SamplesPerFrame { get; init; }

    private static readonly int[] V1L1 = { 0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448 };
    private static readonly int[] V1L2 = { 0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384 };
    private static readonly int[] V1L3 = { 0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320 };
    private static readonly int[] V2L1 = { 0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256 };
    private static readonly int[] V2L23 = { 0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160 };

    public static bool TryParse(byte[] b, int o, out Mp3Header h)
    {
        h = default;
        if (o < 0 || o + 4 > b.Length) return false;
        if (b[o] != 0xFF || (b[o + 1] & 0xE0) != 0xE0) return false;

        int versionBits = (b[o + 1] >> 3) & 3;
        int layerBits = (b[o + 1] >> 1) & 3;
        if (versionBits == 1 || layerBits == 0) return false;

        int version = versionBits == 3 ? 1 : versionBits == 2 ? 2 : 25;
        int layer = layerBits == 3 ? 1 : layerBits == 2 ? 2 : 3;

        int brIdx = b[o + 2] >> 4;
        int srIdx = (b[o + 2] >> 2) & 3;
        if (brIdx == 0 || brIdx == 15 || srIdx == 3) return false;
        int padding = (b[o + 2] >> 1) & 1;

        int[] table = version == 1
            ? (layer == 1 ? V1L1 : layer == 2 ? V1L2 : V1L3)
            : (layer == 1 ? V2L1 : V2L23);
        int bitrate = table[brIdx];

        int sampleRate = version switch
        {
            1 => srIdx switch { 0 => 44100, 1 => 48000, _ => 32000 },
            2 => srIdx switch { 0 => 22050, 1 => 24000, _ => 16000 },
            _ => srIdx switch { 0 => 11025, 1 => 12000, _ => 8000 }
        };

        int frameLength;
        int spf;
        if (layer == 1)
        {
            frameLength = (12 * bitrate * 1000 / sampleRate + padding) * 4;
            spf = 384;
        }
        else if (layer == 2)
        {
            frameLength = 144 * bitrate * 1000 / sampleRate + padding;
            spf = 1152;
        }
        else if (version == 1)
        {
            frameLength = 144 * bitrate * 1000 / sampleRate + padding;
            spf = 1152;
        }
        else
        {
            frameLength = 72 * bitrate * 1000 / sampleRate + padding;
            spf = 576;
        }
        if (frameLength < 4) return false;

        h = new Mp3Header
        {
            Version = version,
            Layer = layer,
            Bitrate = bitrate,
            SampleRate = sampleRate,
            HasCrc = (b[o + 1] & 1) == 0,
            IsMono = (b[o + 3] >> 6) == 3,
            FrameLength = frameLength,
            SamplesPerFrame = spf
        };
        return true;
    }
}

/// <summary>
/// Eigener, schneller ID3v1/v2.2/v2.3/v2.4-Parser + MP3-Header-Analyse (Dauer, Bitrate, Samplerate).
/// Liest pro Datei nur wenige KB (kein Einlesen von Cover-Bildern).
/// </summary>
public static class TagReader
{
    private static readonly Encoding Cp1252 = CreateCp1252();

    private static Encoding CreateCp1252()
    {
        try
        {
            Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
            return Encoding.GetEncoding(1252);
        }
        catch
        {
            return Encoding.Latin1;
        }
    }

    public static TagInfo ReadFile(string path)
    {
        // 64-KB-Puffer: auf Netzlaufwerken genügt so meist EIN Zugriff für Kopf-Tags + Xing-Header
        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read,
            FileShare.ReadWrite | FileShare.Delete, 64 * 1024, FileOptions.RandomAccess);
        if (string.Equals(Path.GetExtension(path), ".wav", StringComparison.OrdinalIgnoreCase))
            return ReadWav(fs);
        return Read(fs);
    }

    /// <summary>Minimaler WAV-Header-Parser (PCM): Dauer, Bitrate, Samplerate.</summary>
    public static TagInfo ReadWav(Stream s)
    {
        var info = new TagInfo();
        try
        {
            s.Position = 0;
            var head = new byte[12];
            if (ReadFully(s, head, 12) != 12 || head[0] != 'R' || head[1] != 'I' || head[2] != 'F' || head[3] != 'F'
                || head[8] != 'W' || head[9] != 'A' || head[10] != 'V' || head[11] != 'E') return info;

            long byteRate = 0, dataSize = 0;
            int sampleRate = 0;
            var ch = new byte[8];
            while (ReadFully(s, ch, 8) == 8)
            {
                long size = ch[4] | ((long)ch[5] << 8) | ((long)ch[6] << 16) | ((long)ch[7] << 24);
                string id = Encoding.ASCII.GetString(ch, 0, 4);
                if (id == "fmt " && size >= 16)
                {
                    var fmt = new byte[16];
                    if (ReadFully(s, fmt, 16) != 16) break;
                    sampleRate = fmt[4] | (fmt[5] << 8) | (fmt[6] << 16) | (fmt[7] << 24);
                    byteRate = fmt[8] | ((long)fmt[9] << 8) | ((long)fmt[10] << 16) | ((long)fmt[11] << 24);
                    s.Seek(size - 16 + (size & 1), SeekOrigin.Current);
                }
                else if (id == "data")
                {
                    dataSize = Math.Min(size, s.Length - s.Position);
                    break;
                }
                else
                {
                    s.Seek(size + (size & 1), SeekOrigin.Current);
                }
            }
            if (byteRate > 0 && dataSize > 0)
            {
                info.DurationSec = (int)Math.Round(dataSize / (double)byteRate);
                info.BitRate = (int)(byteRate * 8 / 1000);
                info.SampleRate = sampleRate;
                info.AudioValid = true;
            }
        }
        catch (Exception)
        {
            info.AudioValid = false;
        }
        return info;
    }

    public static TagInfo Read(Stream s)
    {
        var info = new TagInfo();
        long length = s.Length;
        long audioStart = 0;

        s.Position = 0;
        var header = new byte[10];
        if (ReadFully(s, header, 10) == 10 && IsId3v2Header(header))
        {
            int major = header[3];
            int size = DecodeSyncSafe(header, 6);
            bool footer = major == 4 && (header[5] & 0x10) != 0;
            audioStart = 10L + size + (footer ? 10 : 0);
            info.HasId3v2 = true;
            try
            {
                ForEachFrame(s, header, size,
                    id => id is "TIT2" or "TPE1" or "TALB" or "TCON" or "TRCK" or "TYER" or "TDRC",
                    8192,
                    (id, data) =>
                    {
                        ApplyTextFrame(info, id, DecodeText(data));
                        return info.Title.Length > 0 && info.Artist.Length > 0 && info.Album.Length > 0
                               && info.Genre.Length > 0 && info.TrackNumber > 0 && info.Year > 0;
                    });
            }
            catch (Exception)
            {
                // defekter Tag: Rest der Datei trotzdem auswerten
            }
        }
        if (audioStart > length) audioStart = length;

        long audioEnd = length;
        if (length - audioStart >= 128)
        {
            s.Position = length - 128;
            var v1 = new byte[128];
            if (ReadFully(s, v1, 128) == 128 && v1[0] == 'T' && v1[1] == 'A' && v1[2] == 'G')
            {
                info.HasId3v1 = true;
                audioEnd -= 128;
                ApplyId3v1(info, v1);
            }
        }

        try
        {
            ReadAudio(s, audioStart, audioEnd, info);
        }
        catch (Exception)
        {
            info.AudioValid = false;
        }
        return info;
    }

    /// <summary>Liest das erste eingebettete Cover (APIC) oder null.</summary>
    public static byte[]? ReadCover(string path)
    {
        try
        {
            using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 4096, FileOptions.RandomAccess);
            var header = new byte[10];
            if (ReadFully(fs, header, 10) != 10 || !IsId3v2Header(header)) return null;
            int size = DecodeSyncSafe(header, 6);
            int major = header[3];
            byte[]? result = null;
            ForEachFrame(fs, header, size, id => id == "APIC", 16 * 1024 * 1024, (id, data) =>
            {
                result = ExtractPicture(data, major);
                return result != null;
            });
            return result;
        }
        catch (Exception)
        {
            return null;
        }
    }

    // ------------------------------------------------------------------ ID3v2

    private static bool IsId3v2Header(byte[] h) =>
        h[0] == 'I' && h[1] == 'D' && h[2] == '3' && h[3] >= 2 && h[3] <= 4 && IsSyncSafe(h, 6);

    private static bool IsSyncSafe(byte[] b, int o) =>
        (b[o] & 0x80) == 0 && (b[o + 1] & 0x80) == 0 && (b[o + 2] & 0x80) == 0 && (b[o + 3] & 0x80) == 0;

    private static int DecodeSyncSafe(byte[] b, int o) =>
        (b[o] << 21) | (b[o + 1] << 14) | (b[o + 2] << 7) | b[o + 3];

    private static int BigEndian32(byte[] b, int o) =>
        (b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3];

    private static string MapV22(string id) => id switch
    {
        "TT2" => "TIT2",
        "TP1" => "TPE1",
        "TAL" => "TALB",
        "TCO" => "TCON",
        "TRK" => "TRCK",
        "TYE" => "TYER",
        "PIC" => "APIC",
        _ => id
    };

    private static void ForEachFrame(Stream s, byte[] header, int tagSize, Func<string, bool> wants,
        int maxBytes, Func<string, byte[], bool> onFrame)
    {
        int major = header[3];
        byte flags = header[5];
        long end = Math.Min(10L + tagSize, s.Length);
        bool tagUnsync = (flags & 0x80) != 0 && major < 4;

        s.Position = 10;
        if ((flags & 0x40) != 0 && major >= 3)
        {
            var ext = new byte[4];
            if (ReadFully(s, ext, 4) < 4) return;
            long extSize = major == 4 ? DecodeSyncSafe(ext, 0) - 4 : BigEndian32(ext, 0);
            if (extSize < 0) return;
            s.Seek(extSize, SeekOrigin.Current);
        }

        int headerLength = major == 2 ? 6 : 10;
        var fh = new byte[10];
        while (s.Position + headerLength <= end)
        {
            if (ReadFully(s, fh, headerLength) < headerLength) return;
            if (fh[0] == 0) return; // Padding

            string rawId = major == 2 ? Encoding.ASCII.GetString(fh, 0, 3) : Encoding.ASCII.GetString(fh, 0, 4);
            int size = major switch
            {
                2 => (fh[3] << 16) | (fh[4] << 8) | fh[5],
                3 => BigEndian32(fh, 4),
                _ => DecodeSyncSafe(fh, 4)
            };
            if (size < 0 || s.Position + size > end) return;

            string id = major == 2 ? MapV22(rawId) : rawId;
            if (size == 0 || size > maxBytes || !wants(id))
            {
                s.Seek(size, SeekOrigin.Current);
                continue;
            }

            byte fl = major >= 3 ? fh[9] : (byte)0;
            bool unsync = tagUnsync;
            bool unusable = false;
            int skip = 0;
            if (major == 3)
            {
                if ((fl & 0xC0) != 0) unusable = true;   // komprimiert / verschlüsselt
                if ((fl & 0x20) != 0) skip += 1;         // Gruppen-Byte
            }
            else if (major == 4)
            {
                if ((fl & 0x0C) != 0) unusable = true;
                if ((fl & 0x40) != 0) skip += 1;
                if ((fl & 0x01) != 0) skip += 4;
                if ((fl & 0x02) != 0) unsync = true;
            }

            var data = new byte[size];
            if (ReadFully(s, data, size) < size) return;
            if (unusable || skip >= size) continue;
            if (skip > 0) data = data[skip..];
            if (unsync) data = Deunsync(data);
            if (onFrame(id, data)) return;
        }
    }

    private static byte[] Deunsync(byte[] data)
    {
        var result = new List<byte>(data.Length);
        for (int i = 0; i < data.Length; i++)
        {
            result.Add(data[i]);
            if (data[i] == 0xFF && i + 1 < data.Length && data[i + 1] == 0x00) i++;
        }
        return result.ToArray();
    }

    private static string DecodeText(byte[] d)
    {
        if (d.Length < 1) return "";
        var span = d.AsSpan(1);
        string s = d[0] switch
        {
            0 => Cp1252.GetString(span),
            1 => DecodeUtf16WithBom(span),
            2 => Encoding.BigEndianUnicode.GetString(span),
            3 => Encoding.UTF8.GetString(StripUtf8Bom(span)),
            _ => Cp1252.GetString(span)
        };
        return CleanText(s);
    }

    private static string DecodeUtf16WithBom(ReadOnlySpan<byte> span)
    {
        if (span.Length >= 2 && span[0] == 0xFF && span[1] == 0xFE) return Encoding.Unicode.GetString(span[2..]);
        if (span.Length >= 2 && span[0] == 0xFE && span[1] == 0xFF) return Encoding.BigEndianUnicode.GetString(span[2..]);
        return Encoding.Unicode.GetString(span);
    }

    private static ReadOnlySpan<byte> StripUtf8Bom(ReadOnlySpan<byte> span) =>
        span.Length >= 3 && span[0] == 0xEF && span[1] == 0xBB && span[2] == 0xBF ? span[3..] : span;

    private static string CleanText(string s)
    {
        s = s.Replace("﻿", "");
        if (s.IndexOf('\0') < 0) return s.Trim();
        var parts = s.Split('\0', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        return string.Join("; ", parts);
    }

    private static void ApplyTextFrame(TagInfo info, string id, string text)
    {
        if (text.Length == 0) return;
        switch (id)
        {
            case "TIT2": if (info.Title.Length == 0) info.Title = text; break;
            case "TPE1": if (info.Artist.Length == 0) info.Artist = text; break;
            case "TALB": if (info.Album.Length == 0) info.Album = text; break;
            case "TCON": if (info.Genre.Length == 0) info.Genre = ParseGenre(text); break;
            case "TRCK": if (info.TrackNumber == 0) info.TrackNumber = ParseLeadingInt(text); break;
            case "TYER":
            case "TDRC": if (info.Year == 0) info.Year = ParseYear(text); break;
        }
    }

    public static string ParseGenre(string raw)
    {
        raw = raw.Trim();
        if (raw.Length == 0) return "";
        if (raw[0] == '(')
        {
            int close = raw.IndexOf(')');
            if (close > 1 && int.TryParse(raw.AsSpan(1, close - 1), out int code))
            {
                var rest = raw[(close + 1)..].Trim();
                if (rest.Length > 0) return rest;
                return GenreTable.Lookup(code);
            }
        }
        if (int.TryParse(raw, out int numeric)) return GenreTable.Lookup(numeric);
        return raw;
    }

    public static int ParseLeadingInt(string text)
    {
        int i = 0;
        while (i < text.Length && char.IsDigit(text[i])) i++;
        return i > 0 && int.TryParse(text.AsSpan(0, i), out int n) ? n : 0;
    }

    public static int ParseYear(string text)
    {
        text = text.Trim();
        return text.Length >= 4 && int.TryParse(text.AsSpan(0, 4), out int y) && y is > 0 and < 3000 ? y : 0;
    }

    private static byte[]? ExtractPicture(byte[] d, int major)
    {
        try
        {
            if (d.Length < 8) return null;
            byte enc = d[0];
            int pos = 1;
            if (major == 2) pos += 3; // Bildformat "JPG"/"PNG"
            else
            {
                while (pos < d.Length && d[pos] != 0) pos++; // MIME
                pos++;
            }
            pos++; // Bildtyp
            // Beschreibung überspringen (je nach Kodierung 1 oder 2 Null-Bytes)
            if (enc == 1 || enc == 2)
            {
                while (pos + 1 < d.Length && !(d[pos] == 0 && d[pos + 1] == 0)) pos += 2;
                pos += 2;
            }
            else
            {
                while (pos < d.Length && d[pos] != 0) pos++;
                pos++;
            }
            if (pos >= d.Length) return null;
            return d[pos..];
        }
        catch (Exception)
        {
            return null;
        }
    }

    // ------------------------------------------------------------------ ID3v1

    private static void ApplyId3v1(TagInfo info, byte[] v)
    {
        string Field(int off, int len) => Cp1252.GetString(v, off, len).Trim('\0', ' ').Trim();
        if (info.Title.Length == 0) info.Title = Field(3, 30);
        if (info.Artist.Length == 0) info.Artist = Field(33, 30);
        if (info.Album.Length == 0) info.Album = Field(63, 30);
        if (info.Year == 0) info.Year = ParseYear(Field(93, 4));
        if (info.TrackNumber == 0 && v[125] == 0 && v[126] != 0) info.TrackNumber = v[126];
        if (info.Genre.Length == 0 && v[127] != 255) info.Genre = GenreTable.Lookup(v[127]);
    }

    // ------------------------------------------------------------------ Audio

    private static void ReadAudio(Stream s, long audioStart, long audioEnd, TagInfo info)
    {
        if (audioStart >= audioEnd) return;
        const int ScanLimit = 64 * 1024;
        s.Position = audioStart;
        var buf = new byte[(int)Math.Min(ScanLimit + 4096L, audioEnd - audioStart)];
        int read = ReadFully(s, buf, buf.Length);

        for (int i = 0; i + 4 <= read && i <= ScanLimit; i++)
        {
            if (buf[i] != 0xFF || (buf[i + 1] & 0xE0) != 0xE0) continue;
            if (!Mp3Header.TryParse(buf, i, out var h)) continue;

            int next = i + h.FrameLength;
            if (next + 4 <= read)
            {
                if (!Mp3Header.TryParse(buf, next, out var h2) || h2.Version != h.Version
                    || h2.Layer != h.Layer || h2.SampleRate != h.SampleRate) continue;
            }

            long totalFrames = 0, totalBytes = 0;
            int sideInfo = h.Version == 1 ? (h.IsMono ? 17 : 32) : (h.IsMono ? 9 : 17);
            int xing = i + 4 + (h.HasCrc ? 2 : 0) + sideInfo;
            if (xing + 12 <= read && (IsTag(buf, xing, "Xing") || IsTag(buf, xing, "Info")))
            {
                long f = BE32u(buf, xing + 4);
                int p = xing + 8;
                if ((f & 1) != 0) { totalFrames = BE32u(buf, p); p += 4; }
                if ((f & 2) != 0 && p + 4 <= read) totalBytes = BE32u(buf, p);
            }
            else
            {
                int vbri = i + 4 + 32;
                if (vbri + 18 <= read && IsTag(buf, vbri, "VBRI"))
                {
                    totalBytes = BE32u(buf, vbri + 10);
                    totalFrames = BE32u(buf, vbri + 14);
                }
            }

            long audioBytes = Math.Max(0, audioEnd - (audioStart + i));
            double seconds;
            int kbps;
            if (totalFrames > 0)
            {
                seconds = totalFrames * (double)h.SamplesPerFrame / h.SampleRate;
                long bytes = totalBytes > 0 ? totalBytes : audioBytes;
                kbps = seconds > 0 ? (int)Math.Round(bytes * 8.0 / seconds / 1000.0) : h.Bitrate;
            }
            else
            {
                kbps = h.Bitrate;
                seconds = audioBytes * 8.0 / (h.Bitrate * 1000.0);
            }

            info.SampleRate = h.SampleRate;
            info.BitRate = kbps;
            info.DurationSec = (int)Math.Round(seconds);
            info.AudioValid = true;
            return;
        }
    }

    private static bool IsTag(byte[] b, int o, string tag)
    {
        if (o + tag.Length > b.Length) return false;
        for (int i = 0; i < tag.Length; i++) if (b[o + i] != tag[i]) return false;
        return true;
    }

    private static long BE32u(byte[] b, int o) =>
        ((long)b[o] << 24) | ((long)b[o + 1] << 16) | ((long)b[o + 2] << 8) | b[o + 3];

    private static int ReadFully(Stream s, byte[] buffer, int count)
    {
        int total = 0;
        while (total < count)
        {
            int n = s.Read(buffer, total, count - total);
            if (n <= 0) break;
            total += n;
        }
        return total;
    }
}

public static class GenreTable
{
    private static readonly string[] Names = (
        "Blues,Classic Rock,Country,Dance,Disco,Funk,Grunge,Hip-Hop,Jazz,Metal,New Age,Oldies,Other,Pop,R&B,Rap,Reggae,Rock,Techno,Industrial," +
        "Alternative,Ska,Death Metal,Pranks,Soundtrack,Euro-Techno,Ambient,Trip-Hop,Vocal,Jazz+Funk,Fusion,Trance,Classical,Instrumental,Acid,House,Game,Sound Clip,Gospel,Noise," +
        "Alternative Rock,Bass,Soul,Punk,Space,Meditative,Instrumental Pop,Instrumental Rock,Ethnic,Gothic,Darkwave,Techno-Industrial,Electronic,Pop-Folk,Eurodance,Dream,Southern Rock,Comedy,Cult,Gangsta," +
        "Top 40,Christian Rap,Pop/Funk,Jungle,Native American,Cabaret,New Wave,Psychedelic,Rave,Showtunes,Trailer,Lo-Fi,Tribal,Acid Punk,Acid Jazz,Polka,Retro,Musical,Rock & Roll,Hard Rock," +
        "Folk,Folk-Rock,National Folk,Swing,Fast Fusion,Bebop,Latin,Revival,Celtic,Bluegrass,Avantgarde,Gothic Rock,Progressive Rock,Psychedelic Rock,Symphonic Rock,Slow Rock,Big Band,Chorus,Easy Listening,Acoustic," +
        "Humour,Speech,Chanson,Opera,Chamber Music,Sonata,Symphony,Booty Bass,Primus,Porn Groove,Satire,Slow Jam,Club,Tango,Samba,Folklore,Ballad,Power Ballad,Rhythmic Soul,Freestyle," +
        "Duet,Punk Rock,Drum Solo,A capella,Euro-House,Dance Hall").Split(',');

    public static string Lookup(int code) => code >= 0 && code < Names.Length ? Names[code] : "";
}
