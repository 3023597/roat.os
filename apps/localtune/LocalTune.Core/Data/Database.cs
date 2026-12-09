using Microsoft.Data.Sqlite;

namespace LocalTune.Core.Data;

public static class AppPaths
{
    public static string DataDirectory =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LocalTune");
}

/// <summary>SQLite-Zugriff + automatische Migration über PRAGMA user_version.</summary>
public sealed class Database
{
    public const int SchemaVersion = 4;

    private readonly string _connectionString;
    public string FilePath { get; }

    public static string DefaultFilePath => Path.Combine(AppPaths.DataDirectory, "localtune.db");

    public Database(string filePath)
    {
        FilePath = filePath;
        var dir = Path.GetDirectoryName(Path.GetFullPath(filePath));
        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = filePath,
            Mode = SqliteOpenMode.ReadWriteCreate,
            Pooling = false
        }.ToString();
    }

    public SqliteConnection Open()
    {
        var con = new SqliteConnection(_connectionString);
        con.Open();
        using var cmd = con.CreateCommand();
        cmd.CommandText = "PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 15000; PRAGMA synchronous = NORMAL;";
        cmd.ExecuteNonQuery();
        return con;
    }

    public int GetUserVersion()
    {
        using var con = Open();
        return GetUserVersion(con);
    }

    private static int GetUserVersion(SqliteConnection con)
    {
        using var cmd = con.CreateCommand();
        cmd.CommandText = "PRAGMA user_version;";
        return Convert.ToInt32(cmd.ExecuteScalar());
    }

    /// <summary>Legt das Schema an bzw. migriert auf die aktuelle Version. Idempotent.</summary>
    public void Migrate()
    {
        using var con = Open();
        using (var wal = con.CreateCommand())
        {
            wal.CommandText = "PRAGMA journal_mode = WAL;";
            wal.ExecuteScalar();
        }

        var version = GetUserVersion(con);
        if (version < 1)
        {
            using var tx = con.BeginTransaction();
            using var cmd = con.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = SchemaV1 + "\nPRAGMA user_version = 1;";
            cmd.ExecuteNonQuery();
            tx.Commit();
        }
        if (version < 2)
        {
            using var tx = con.BeginTransaction();
            using var cmd = con.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = SchemaV2 + "\nPRAGMA user_version = 2;";
            cmd.ExecuteNonQuery();
            tx.Commit();
        }
        if (version < 3)
        {
            using var tx = con.BeginTransaction();
            using var cmd = con.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = SchemaV3 + "\nPRAGMA user_version = 3;";
            cmd.ExecuteNonQuery();
            tx.Commit();
        }
        if (version < 4)
        {
            using var tx = con.BeginTransaction();
            using var cmd = con.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = SchemaV4 + "\nPRAGMA user_version = 4;";
            cmd.ExecuteNonQuery();
            tx.Commit();
        }
    }

    /// <summary>v4: frei wählbare Reihenfolge der Playlisten. Bestehende Playlisten behalten zunächst die alphabetische Reihenfolge.</summary>
    private const string SchemaV4 = """
        ALTER TABLE playlists ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0;
        UPDATE playlists SET sort_order = (
            SELECT COUNT(*) FROM playlists p2
            WHERE p2.name COLLATE NOCASE < playlists.name COLLATE NOCASE
               OR (p2.name COLLATE NOCASE = playlists.name COLLATE NOCASE AND p2.id < playlists.id)) + 1;
        """;

    /// <summary>v3: Datei-Datum (Erstellt/Geändert) für die Jahresleiste. Für bestehende Titel leer, bis „Änderungen prüfen“ sie nachträgt.</summary>
    private const string SchemaV3 = """
        ALTER TABLE tracks ADD COLUMN file_created TEXT;
        ALTER TABLE tracks ADD COLUMN file_modified TEXT;
        """;

    /// <summary>v2: Dateien, die als Duplikat übersprungen wurden. So liest „Änderungen prüfen“ sie nicht jedes Mal
    /// erneut vom (langsamen) Netzlaufwerk. Fällt mit dem Ordner weg, damit ein erneutes Hinzufügen neu entscheidet.</summary>
    private const string SchemaV2 = """
        CREATE TABLE skipped_files (
            file_path TEXT PRIMARY KEY,
            folder_id INTEGER REFERENCES folders(id) ON DELETE CASCADE
        );
        CREATE INDEX idx_skipped_folder ON skipped_files(folder_id);
        """;

    private const string SchemaV1 = """
        CREATE TABLE folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE NOT NULL,
            added_at DATETIME DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT UNIQUE NOT NULL,
            title TEXT, artist TEXT, album TEXT, genre TEXT,
            track_number INTEGER, year INTEGER,
            duration_sec INTEGER, bit_rate INTEGER, sample_rate INTEGER,
            added_at DATETIME DEFAULT (datetime('now','localtime')),
            last_played DATETIME,
            playcount INTEGER DEFAULT 0,
            folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
            unreadable INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX idx_t_title ON tracks(title COLLATE NOCASE);
        CREATE INDEX idx_t_artist ON tracks(artist COLLATE NOCASE);
        CREATE INDEX idx_t_album ON tracks(album COLLATE NOCASE);
        CREATE INDEX idx_t_genre ON tracks(genre COLLATE NOCASE);
        CREATE INDEX idx_t_play ON tracks(playcount);
        CREATE INDEX idx_t_added ON tracks(added_at);
        CREATE INDEX idx_t_folder ON tracks(folder_id);

        CREATE TABLE favorites (
            track_id INTEGER PRIMARY KEY REFERENCES tracks(id) ON DELETE CASCADE,
            added_at DATETIME DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            created_at DATETIME DEFAULT (datetime('now','localtime')),
            source_file TEXT
        );

        CREATE TABLE playlist_items (
            playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
            track_id INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            PRIMARY KEY (playlist_id, position)
        );
        CREATE INDEX idx_pi_track ON playlist_items(track_id);

        CREATE TABLE settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        """;
}
