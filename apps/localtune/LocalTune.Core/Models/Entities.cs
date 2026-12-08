namespace LocalTune.Core.Models;

public sealed class Playlist
{
    public long Id { get; set; }
    public string Name { get; set; } = "";
    public string? Description { get; set; }
    public DateTime CreatedAt { get; set; }
    public string? SourceFile { get; set; }
    public int TrackCount { get; set; }
}

public sealed class FolderEntry
{
    public long Id { get; set; }
    public string Path { get; set; } = "";
    public DateTime AddedAt { get; set; }
    public int TrackCount { get; set; }
}
