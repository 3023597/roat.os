using LocalTune.Core.Models;
using Microsoft.Data.Sqlite;

namespace LocalTune.Core.Data;

public sealed class TrackRepository
{
    private readonly Database _db;
    public TrackRepository(Database db) => _db = db;

    public int Count()
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "SELECT COUNT(*) FROM tracks";
        return Convert.ToInt32(cmd.ExecuteScalar());
    }

    /// <summary>Lädt die komplette Bibliothek (inkl. Favoriten-Flag) in den Speicher.</summary>
    public List<Track> LoadAll()
    {
        var list = new List<Track>(Math.Max(1024, Count()));
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = """
            SELECT t.id, t.file_path, t.title, t.artist, t.album, t.genre, t.track_number, t.year,
                   t.duration_sec, t.bit_rate, t.sample_rate, t.added_at, t.last_played, t.playcount,
                   t.folder_id, t.unreadable, (f.track_id IS NOT NULL), t.file_created, t.file_modified
            FROM tracks t LEFT JOIN favorites f ON f.track_id = t.id
            """;
        using var r = cmd.ExecuteReader();
        while (r.Read())
        {
            var t = new Track
            {
                Id = r.GetInt64(0),
                FilePath = r.GetString(1),
                Title = r.Str(2),
                Artist = r.Str(3),
                Album = r.Str(4),
                Genre = r.Str(5),
                TrackNumber = r.Int(6),
                Year = r.Int(7),
                DurationSec = r.Int(8),
                BitRate = r.Int(9),
                SampleRate = r.Int(10),
                AddedAt = DbDate.Parse(r.StrOrNull(11)),
                LastPlayed = DbDate.ParseNullable(r.StrOrNull(12)),
                PlayCount = r.Int(13),
                FolderId = r.IsDBNull(14) ? null : r.GetInt64(14),
                Unreadable = r.Int(15) != 0,
                IsFavorite = r.GetInt32(16) != 0,
                FileCreated = DbDate.ParseNullable(r.StrOrNull(17)),
                FileModified = DbDate.ParseNullable(r.StrOrNull(18))
            };
            t.BuildSearchText();
            list.Add(t);
        }
        return list;
    }

    /// <summary>Alle bekannten Pfade + Duplikat-Schlüssel (Titel+Künstler+Dauer) für den Import.</summary>
    public (HashSet<string> Paths, HashSet<string> DupKeys) LoadKnownKeys()
    {
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var keys = new HashSet<string>(StringComparer.Ordinal);
        using var con = _db.Open();
        using (var cmd = con.CreateCommand())
        {
            cmd.CommandText = "SELECT file_path, title, artist, duration_sec, unreadable FROM tracks";
            using var r = cmd.ExecuteReader();
            while (r.Read())
            {
                paths.Add(r.GetString(0));
                if (r.Int(4) == 0)
                {
                    var key = Services.TrackKeys.DupKey(r.Str(1), r.Str(2), r.Int(3));
                    if (key != null) keys.Add(key);
                }
            }
        }
        // bereits als Duplikat übersprungene Dateien zählen als „bekannt“ und werden nicht erneut gelesen
        using (var cmd = con.CreateCommand())
        {
            cmd.CommandText = "SELECT file_path FROM skipped_files";
            using var r = cmd.ExecuteReader();
            while (r.Read()) paths.Add(r.GetString(0));
        }
        return (paths, keys);
    }

    /// <summary>Merkt sich als Duplikat übersprungene Dateien (nur der Pfad), damit sie nicht jedes Mal neu gelesen werden.</summary>
    public void AddSkipped(IReadOnlyList<string> paths, long? folderId)
    {
        if (paths.Count == 0) return;
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = "INSERT OR IGNORE INTO skipped_files (file_path, folder_id) VALUES ($p, $f)";
        var pp = cmd.Parameters.Add("$p", SqliteType.Text);
        var pf = cmd.Parameters.Add("$f", SqliteType.Integer);
        pf.Value = folderId.HasValue ? folderId.Value : DBNull.Value;
        foreach (var p in paths)
        {
            pp.Value = p;
            cmd.ExecuteNonQuery();
        }
        tx.Commit();
    }

    /// <summary>Fügt Titel in EINER Transaktion ein (alles oder nichts). Setzt die Ids.</summary>
    public void InsertMany(IReadOnlyList<Track> tracks)
    {
        if (tracks.Count == 0) return;
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = """
            INSERT INTO tracks (file_path, title, artist, album, genre, track_number, year, duration_sec,
                                bit_rate, sample_rate, added_at, folder_id, unreadable, file_created, file_modified)
            VALUES ($path, $title, $artist, $album, $genre, $tn, $year, $dur, $br, $sr, $added, $folder, $unr, $fc, $fm)
            ON CONFLICT(file_path) DO UPDATE SET
                title = excluded.title, artist = excluded.artist, album = excluded.album, genre = excluded.genre,
                track_number = excluded.track_number, year = excluded.year, duration_sec = excluded.duration_sec,
                bit_rate = excluded.bit_rate, sample_rate = excluded.sample_rate, unreadable = excluded.unreadable,
                file_created = excluded.file_created, file_modified = excluded.file_modified
            RETURNING id
            """;
        var pPath = cmd.Parameters.Add("$path", SqliteType.Text);
        var pTitle = cmd.Parameters.Add("$title", SqliteType.Text);
        var pArtist = cmd.Parameters.Add("$artist", SqliteType.Text);
        var pAlbum = cmd.Parameters.Add("$album", SqliteType.Text);
        var pGenre = cmd.Parameters.Add("$genre", SqliteType.Text);
        var pTn = cmd.Parameters.Add("$tn", SqliteType.Integer);
        var pYear = cmd.Parameters.Add("$year", SqliteType.Integer);
        var pDur = cmd.Parameters.Add("$dur", SqliteType.Integer);
        var pBr = cmd.Parameters.Add("$br", SqliteType.Integer);
        var pSr = cmd.Parameters.Add("$sr", SqliteType.Integer);
        var pAdded = cmd.Parameters.Add("$added", SqliteType.Text);
        var pFolder = cmd.Parameters.Add("$folder", SqliteType.Integer);
        var pUnr = cmd.Parameters.Add("$unr", SqliteType.Integer);
        var pFc = cmd.Parameters.Add("$fc", SqliteType.Text);
        var pFm = cmd.Parameters.Add("$fm", SqliteType.Text);

        foreach (var t in tracks)
        {
            pPath.Value = t.FilePath;
            pTitle.Value = DbValue.Text(t.Title);
            pArtist.Value = DbValue.Text(t.Artist);
            pAlbum.Value = DbValue.Text(t.Album);
            pGenre.Value = DbValue.Text(t.Genre);
            pTn.Value = DbValue.Number(t.TrackNumber);
            pYear.Value = DbValue.Number(t.Year);
            pDur.Value = t.DurationSec;
            pBr.Value = t.BitRate;
            pSr.Value = t.SampleRate;
            pAdded.Value = DbDate.ToDb(t.AddedAt);
            pFolder.Value = t.FolderId.HasValue ? t.FolderId.Value : DBNull.Value;
            pUnr.Value = t.Unreadable ? 1 : 0;
            pFc.Value = t.FileCreated.HasValue ? DbDate.ToDb(t.FileCreated.Value) : DBNull.Value;
            pFm.Value = t.FileModified.HasValue ? DbDate.ToDb(t.FileModified.Value) : DBNull.Value;
            t.Id = Convert.ToInt64(cmd.ExecuteScalar());
        }
        tx.Commit();
    }

    /// <summary>Trägt Datei-Daten für vorhandene Titel nach (nur Datum, keine Tags). Eine Transaktion.</summary>
    public void UpdateFileDates(IReadOnlyList<(long Id, DateTime? Created, DateTime? Modified)> items)
    {
        if (items.Count == 0) return;
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = "UPDATE tracks SET file_created = $fc, file_modified = $fm WHERE id = $id";
        var pFc = cmd.Parameters.Add("$fc", SqliteType.Text);
        var pFm = cmd.Parameters.Add("$fm", SqliteType.Text);
        var pId = cmd.Parameters.Add("$id", SqliteType.Integer);
        foreach (var it in items)
        {
            pFc.Value = it.Created.HasValue ? DbDate.ToDb(it.Created.Value) : DBNull.Value;
            pFm.Value = it.Modified.HasValue ? DbDate.ToDb(it.Modified.Value) : DBNull.Value;
            pId.Value = it.Id;
            cmd.ExecuteNonQuery();
        }
        tx.Commit();
    }

    public void UpdatePlay(long id, int playCount, DateTime? lastPlayed)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "UPDATE tracks SET playcount = $pc, last_played = $lp WHERE id = $id";
        cmd.Parameters.AddWithValue("$pc", playCount);
        cmd.Parameters.AddWithValue("$lp", lastPlayed.HasValue ? DbDate.ToDb(lastPlayed.Value) : DBNull.Value);
        cmd.Parameters.AddWithValue("$id", id);
        cmd.ExecuteNonQuery();
    }

    public void SetFavorite(long id, bool favorite)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = favorite
            ? "INSERT OR IGNORE INTO favorites (track_id) VALUES ($id)"
            : "DELETE FROM favorites WHERE track_id = $id";
        cmd.Parameters.AddWithValue("$id", id);
        cmd.ExecuteNonQuery();
    }

    public void UpdateTags(Track t)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "UPDATE tracks SET title=$title, artist=$artist, album=$album, genre=$genre, track_number=$tn, year=$year WHERE id=$id";
        cmd.Parameters.AddWithValue("$title", DbValue.Text(t.Title));
        cmd.Parameters.AddWithValue("$artist", DbValue.Text(t.Artist));
        cmd.Parameters.AddWithValue("$album", DbValue.Text(t.Album));
        cmd.Parameters.AddWithValue("$genre", DbValue.Text(t.Genre));
        cmd.Parameters.AddWithValue("$tn", DbValue.Number(t.TrackNumber));
        cmd.Parameters.AddWithValue("$year", DbValue.Number(t.Year));
        cmd.Parameters.AddWithValue("$id", t.Id);
        cmd.ExecuteNonQuery();
    }

    public void Delete(IEnumerable<long> ids)
    {
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = "DELETE FROM tracks WHERE id = $id";
        var p = cmd.Parameters.Add("$id", SqliteType.Integer);
        foreach (var id in ids)
        {
            p.Value = id;
            cmd.ExecuteNonQuery();
        }
        tx.Commit();
    }
}

public sealed class FolderRepository
{
    private readonly Database _db;
    public FolderRepository(Database db) => _db = db;

    public long Add(string path)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "INSERT INTO folders (path) VALUES ($p) ON CONFLICT(path) DO UPDATE SET path = excluded.path RETURNING id";
        cmd.Parameters.AddWithValue("$p", path);
        return Convert.ToInt64(cmd.ExecuteScalar());
    }

    public List<FolderEntry> GetAll()
    {
        var list = new List<FolderEntry>();
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = """
            SELECT f.id, f.path, f.added_at, (SELECT COUNT(*) FROM tracks t WHERE t.folder_id = f.id)
            FROM folders f ORDER BY f.path COLLATE NOCASE
            """;
        using var r = cmd.ExecuteReader();
        while (r.Read())
        {
            list.Add(new FolderEntry
            {
                Id = r.GetInt64(0),
                Path = r.GetString(1),
                AddedAt = DbDate.Parse(r.StrOrNull(2)),
                TrackCount = r.Int(3)
            });
        }
        return list;
    }

    /// <summary>Entfernt den Ordner und seine Titel aus der Bibliothek (Dateien auf der Platte bleiben). Gibt die entfernten Track-Ids zurück.</summary>
    public List<long> Remove(long folderId)
    {
        var ids = new List<long>();
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using (var sel = con.CreateCommand())
        {
            sel.Transaction = tx;
            sel.CommandText = "SELECT id FROM tracks WHERE folder_id = $f";
            sel.Parameters.AddWithValue("$f", folderId);
            using var r = sel.ExecuteReader();
            while (r.Read()) ids.Add(r.GetInt64(0));
        }
        using (var del = con.CreateCommand())
        {
            del.Transaction = tx;
            del.CommandText = "DELETE FROM tracks WHERE folder_id = $f; DELETE FROM folders WHERE id = $f;";
            del.Parameters.AddWithValue("$f", folderId);
            del.ExecuteNonQuery();
        }
        tx.Commit();
        return ids;
    }
}

public sealed class PlaylistRepository
{
    private readonly Database _db;
    public PlaylistRepository(Database db) => _db = db;

    public long Create(string name, string? description = null, string? sourceFile = null)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "INSERT INTO playlists (name, description, source_file, sort_order) VALUES ($n, $d, $s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM playlists)) RETURNING id";
        cmd.Parameters.AddWithValue("$n", name);
        cmd.Parameters.AddWithValue("$d", (object?)description ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$s", (object?)sourceFile ?? DBNull.Value);
        return Convert.ToInt64(cmd.ExecuteScalar());
    }

    public void Rename(long id, string name)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "UPDATE playlists SET name = $n WHERE id = $id";
        cmd.Parameters.AddWithValue("$n", name);
        cmd.Parameters.AddWithValue("$id", id);
        cmd.ExecuteNonQuery();
    }

    public void Delete(long id)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "DELETE FROM playlists WHERE id = $id";
        cmd.Parameters.AddWithValue("$id", id);
        cmd.ExecuteNonQuery();
    }

    /// <summary>Speichert die Reihenfolge der Playlisten (Reihenfolge der übergebenen IDs).</summary>
    public void SetOrder(IReadOnlyList<long> playlistIdsInOrder)
    {
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using var cmd = con.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = "UPDATE playlists SET sort_order = $o WHERE id = $id";
        var po = cmd.Parameters.Add("$o", SqliteType.Integer);
        var pi = cmd.Parameters.Add("$id", SqliteType.Integer);
        for (int i = 0; i < playlistIdsInOrder.Count; i++)
        {
            po.Value = i + 1;
            pi.Value = playlistIdsInOrder[i];
            cmd.ExecuteNonQuery();
        }
        tx.Commit();
    }

    public List<Playlist> GetAll()
    {
        var list = new List<Playlist>();
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = """
            SELECT p.id, p.name, p.description, p.created_at, p.source_file,
                   (SELECT COUNT(*) FROM playlist_items i WHERE i.playlist_id = p.id)
            FROM playlists p ORDER BY p.sort_order, p.id
            """;
        using var r = cmd.ExecuteReader();
        while (r.Read())
        {
            list.Add(new Playlist
            {
                Id = r.GetInt64(0),
                Name = r.GetString(1),
                Description = r.StrOrNull(2),
                CreatedAt = DbDate.Parse(r.StrOrNull(3)),
                SourceFile = r.StrOrNull(4),
                TrackCount = r.Int(5)
            });
        }
        return list;
    }

    public List<long> GetTrackIds(long playlistId)
    {
        var ids = new List<long>();
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "SELECT track_id FROM playlist_items WHERE playlist_id = $p ORDER BY position";
        cmd.Parameters.AddWithValue("$p", playlistId);
        using var r = cmd.ExecuteReader();
        while (r.Read()) ids.Add(r.GetInt64(0));
        return ids;
    }

    /// <summary>Ersetzt den Inhalt (und damit die Reihenfolge) der Playlist komplett.</summary>
    public void SetItems(long playlistId, IReadOnlyList<long> trackIds)
    {
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        using (var del = con.CreateCommand())
        {
            del.Transaction = tx;
            del.CommandText = "DELETE FROM playlist_items WHERE playlist_id = $p";
            del.Parameters.AddWithValue("$p", playlistId);
            del.ExecuteNonQuery();
        }
        using (var ins = con.CreateCommand())
        {
            ins.Transaction = tx;
            ins.CommandText = "INSERT INTO playlist_items (playlist_id, track_id, position) VALUES ($p, $t, $pos)";
            var pp = ins.Parameters.Add("$p", SqliteType.Integer);
            var pt = ins.Parameters.Add("$t", SqliteType.Integer);
            var ppos = ins.Parameters.Add("$pos", SqliteType.Integer);
            pp.Value = playlistId;
            for (int i = 0; i < trackIds.Count; i++)
            {
                pt.Value = trackIds[i];
                ppos.Value = i;
                ins.ExecuteNonQuery();
            }
        }
        tx.Commit();
    }

    public void AppendItems(long playlistId, IReadOnlyList<long> trackIds)
    {
        if (trackIds.Count == 0) return;
        using var con = _db.Open();
        using var tx = con.BeginTransaction();
        int next;
        using (var max = con.CreateCommand())
        {
            max.Transaction = tx;
            max.CommandText = "SELECT COALESCE(MAX(position), -1) + 1 FROM playlist_items WHERE playlist_id = $p";
            max.Parameters.AddWithValue("$p", playlistId);
            next = Convert.ToInt32(max.ExecuteScalar());
        }
        using (var ins = con.CreateCommand())
        {
            ins.Transaction = tx;
            ins.CommandText = "INSERT INTO playlist_items (playlist_id, track_id, position) VALUES ($p, $t, $pos)";
            var pp = ins.Parameters.Add("$p", SqliteType.Integer);
            var pt = ins.Parameters.Add("$t", SqliteType.Integer);
            var ppos = ins.Parameters.Add("$pos", SqliteType.Integer);
            pp.Value = playlistId;
            foreach (var id in trackIds)
            {
                pt.Value = id;
                ppos.Value = next++;
                ins.ExecuteNonQuery();
            }
        }
        tx.Commit();
    }
}

public sealed class SettingsRepository
{
    private readonly Database _db;
    public SettingsRepository(Database db) => _db = db;

    public string? Get(string key)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "SELECT value FROM settings WHERE key = $k";
        cmd.Parameters.AddWithValue("$k", key);
        var v = cmd.ExecuteScalar();
        return v == null || v is DBNull ? null : Convert.ToString(v);
    }

    public void Set(string key, string? value)
    {
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "INSERT INTO settings (key, value) VALUES ($k, $v) ON CONFLICT(key) DO UPDATE SET value = excluded.value";
        cmd.Parameters.AddWithValue("$k", key);
        cmd.Parameters.AddWithValue("$v", (object?)value ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }

    /// <summary>Liest alle Einstellungen auf einmal (schneller Start).</summary>
    public Dictionary<string, string?> GetAll()
    {
        var d = new Dictionary<string, string?>();
        using var con = _db.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "SELECT key, value FROM settings";
        using var r = cmd.ExecuteReader();
        while (r.Read()) d[r.GetString(0)] = r.StrOrNull(1);
        return d;
    }
}
