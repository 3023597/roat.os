using LocalTune.Core.Data;
using LocalTune.Core.Models;
using LocalTune.Core.Services;

namespace LocalTune.Tests;

public class DatabaseTests
{
    [Fact]
    public void Migrate_SetsUserVersion_AndIsIdempotent()
    {
        using var dir = new TempDir();
        var db = new Database(dir.File("m.db"));
        Assert.Equal(0, db.GetUserVersion());
        db.Migrate();
        Assert.Equal(Database.SchemaVersion, db.GetUserVersion());
        db.Migrate();
        Assert.Equal(Database.SchemaVersion, db.GetUserVersion());
    }

    [Fact]
    public void Migrate_FromVersion1_AddsSkippedFilesAndKeepsTracks()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        new TrackRepository(db).InsertMany(new[] { Tracks.Make(1) });
        using (var con = db.Open())
        using (var cmd = con.CreateCommand())
        {
            // Zustand einer älteren Datenbank nachstellen
            cmd.CommandText = "DROP TABLE skipped_files; ALTER TABLE tracks DROP COLUMN file_created; ALTER TABLE tracks DROP COLUMN file_modified; ALTER TABLE playlists DROP COLUMN sort_order; PRAGMA user_version = 1;";
            cmd.ExecuteNonQuery();
        }
        Assert.Equal(1, db.GetUserVersion());
        db.Migrate();
        Assert.Equal(Database.SchemaVersion, db.GetUserVersion());
        var repo = new TrackRepository(db);
        Assert.Equal(1, repo.Count());
        repo.AddSkipped(new[] { @"C:\x\dupe.mp3" }, null);
        Assert.Contains(@"C:\x\dupe.mp3", repo.LoadKnownKeys().Paths);
    }

    [Fact]
    public void Migrate_FromVersion2_AddsFileDateColumns_AndDatesCanBeFilledLater()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var t = Tracks.Make(1);
        repo.InsertMany(new[] { t });
        using (var con = db.Open())
        using (var cmd = con.CreateCommand())
        {
            cmd.CommandText = "ALTER TABLE tracks DROP COLUMN file_created; ALTER TABLE tracks DROP COLUMN file_modified; ALTER TABLE playlists DROP COLUMN sort_order; PRAGMA user_version = 2;";
            cmd.ExecuteNonQuery();
        }
        db.Migrate();
        Assert.Equal(Database.SchemaVersion, db.GetUserVersion());

        var loaded = repo.LoadAll().Single();
        Assert.Null(loaded.FileDate);   // bestehende Titel haben noch kein Datum

        repo.UpdateFileDates(new[] { (loaded.Id, (DateTime?)new DateTime(2012, 6, 1, 10, 0, 0), (DateTime?)new DateTime(2007, 3, 4, 5, 6, 7)) });
        var again = repo.LoadAll().Single();
        Assert.Equal(new DateTime(2007, 3, 4, 5, 6, 7), again.FileDate);
        Assert.Equal(2012, again.FileCreated!.Value.Year);
    }

    [Fact]
    public void Migrate_KeepsExistingData()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        new TrackRepository(db).InsertMany(new[] { Tracks.Make(1) });
        db.Migrate();
        Assert.Equal(1, new TrackRepository(db).Count());
    }

    [Fact]
    public void InsertMany_AssignsIds_AndLoadAllReturnsThem()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var list = Enumerable.Range(1, 50).Select(i => Tracks.Make(i)).ToList();
        foreach (var t in list) t.Id = 0;
        repo.InsertMany(list);

        Assert.All(list, t => Assert.True(t.Id > 0));
        var loaded = repo.LoadAll();
        Assert.Equal(50, loaded.Count);
        var one = loaded.Single(t => t.FilePath == list[7].FilePath);
        Assert.Equal(list[7].Title, one.Title);
        Assert.Equal(list[7].Artist, one.Artist);
        Assert.Equal(list[7].DurationSec, one.DurationSec);
        Assert.Contains(list[7].Title.ToLowerInvariant(), one.SearchText);
    }

    [Fact]
    public void InsertMany_SamePath_DoesNotCreateDuplicateRow()
    {
        using var dir = new TempDir();
        var repo = new TrackRepository(TestDb.Create(dir));
        var a = Tracks.Make(1);
        a.Id = 0;
        repo.InsertMany(new[] { a });
        var b = Tracks.Make(1, title: "Anderer Titel");
        b.Id = 0;
        repo.InsertMany(new[] { b });
        Assert.Equal(1, repo.Count());
    }

    [Fact]
    public void Favorite_IsPersisted_AndCanBeRemoved()
    {
        using var dir = new TempDir();
        var repo = new TrackRepository(TestDb.Create(dir));
        var t = Tracks.Make(1); t.Id = 0;
        repo.InsertMany(new[] { t });

        repo.SetFavorite(t.Id, true);
        Assert.True(repo.LoadAll().Single().IsFavorite);
        repo.SetFavorite(t.Id, true); // idempotent
        Assert.True(repo.LoadAll().Single().IsFavorite);
        repo.SetFavorite(t.Id, false);
        Assert.False(repo.LoadAll().Single().IsFavorite);
    }

    [Fact]
    public void PlayCount_AndLastPlayed_ArePersisted()
    {
        using var dir = new TempDir();
        var repo = new TrackRepository(TestDb.Create(dir));
        var t = Tracks.Make(1); t.Id = 0;
        repo.InsertMany(new[] { t });
        var when = new DateTime(2026, 12, 6, 14, 30, 5);
        repo.UpdatePlay(t.Id, 7, when);
        var loaded = repo.LoadAll().Single();
        Assert.Equal(7, loaded.PlayCount);
        Assert.NotNull(loaded.LastPlayed);
        Assert.Equal(when, loaded.LastPlayed!.Value, TimeSpan.FromSeconds(1));
    }

    [Fact]
    public void UpdateTags_ChangesFields()
    {
        using var dir = new TempDir();
        var repo = new TrackRepository(TestDb.Create(dir));
        var t = Tracks.Make(1); t.Id = 0;
        repo.InsertMany(new[] { t });
        t.Title = "Neu"; t.Artist = "Neuer Künstler"; t.Year = 2020; t.TrackNumber = 9;
        repo.UpdateTags(t);
        var l = repo.LoadAll().Single();
        Assert.Equal("Neu", l.Title);
        Assert.Equal("Neuer Künstler", l.Artist);
        Assert.Equal(2020, l.Year);
        Assert.Equal(9, l.TrackNumber);
    }

    [Fact]
    public void Delete_RemovesTracks_AndTheirPlaylistEntriesAndFavorites()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var pl = new PlaylistRepository(db);
        var list = Enumerable.Range(1, 3).Select(i => { var t = Tracks.Make(i); t.Id = 0; return t; }).ToList();
        repo.InsertMany(list);
        repo.SetFavorite(list[0].Id, true);
        var plId = pl.Create("P");
        pl.SetItems(plId, list.Select(t => t.Id).ToList());

        repo.Delete(new[] { list[0].Id });

        Assert.Equal(2, repo.Count());
        Assert.Equal(2, pl.GetTrackIds(plId).Count);
        Assert.DoesNotContain(list[0].Id, pl.GetTrackIds(plId));
    }

    [Fact]
    public void KnownKeys_ContainPathsAndDupKeys_ButNotUnreadable()
    {
        using var dir = new TempDir();
        var repo = new TrackRepository(TestDb.Create(dir));
        var good = Tracks.Make(1, "Lied", "Band", duration: 180); good.Id = 0;
        var bad = Tracks.Make(2, "Kaputt", "Band", duration: 99); bad.Id = 0; bad.Unreadable = true;
        repo.InsertMany(new[] { good, bad });
        var (paths, keys) = repo.LoadKnownKeys();
        Assert.Contains(good.FilePath, paths);
        Assert.Contains(bad.FilePath, paths);
        Assert.Contains(TrackKeys.DupKey("Lied", "Band", 180)!, keys);
        Assert.DoesNotContain(TrackKeys.DupKey("Kaputt", "Band", 99)!, keys);
    }

    [Fact]
    public void Playlist_KeepsOrder_AllowsDuplicates_AndAppends()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var pl = new PlaylistRepository(db);
        var list = Enumerable.Range(1, 4).Select(i => { var t = Tracks.Make(i); t.Id = 0; return t; }).ToList();
        repo.InsertMany(list);
        var ids = list.Select(t => t.Id).ToList();

        var id = pl.Create("Meine");
        pl.SetItems(id, new[] { ids[2], ids[0], ids[3], ids[0] });
        Assert.Equal(new[] { ids[2], ids[0], ids[3], ids[0] }, pl.GetTrackIds(id));

        pl.AppendItems(id, new[] { ids[1] });
        Assert.Equal(5, pl.GetTrackIds(id).Count);
        Assert.Equal(ids[1], pl.GetTrackIds(id).Last());

        var all = pl.GetAll();
        Assert.Equal("Meine", Assert.Single(all).Name);
        Assert.Equal(5, all[0].TrackCount);
    }

    [Fact]
    public void Playlists_NewOnesGoToTheEnd_AndOrderCanBeChangedAndIsPersisted()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var pl = new PlaylistRepository(db);
        var a = pl.Create("Zebra");
        var b = pl.Create("Apfel");
        var c = pl.Create("Mitte");
        Assert.Equal(new[] { "Zebra", "Apfel", "Mitte" }, pl.GetAll().Select(p => p.Name).ToArray());   // nicht mehr alphabetisch

        pl.SetOrder(new[] { c, a, b });
        Assert.Equal(new[] { "Mitte", "Zebra", "Apfel" }, pl.GetAll().Select(p => p.Name).ToArray());

        var d = pl.Create("Neu");
        Assert.Equal("Neu", pl.GetAll().Last().Name);
        pl.Delete(a);
        Assert.Equal(new[] { "Mitte", "Apfel", "Neu" }, pl.GetAll().Select(p => p.Name).ToArray());
    }

    [Fact]
    public void Migrate_FromVersion3_AddsPlaylistOrder_KeepingTheAlphabeticalOrder()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var pl = new PlaylistRepository(db);
        pl.Create("Zeta"); pl.Create("alpha"); pl.Create("Beta");
        using (var con = db.Open())
        using (var cmd = con.CreateCommand())
        {
            cmd.CommandText = "ALTER TABLE playlists DROP COLUMN sort_order; PRAGMA user_version = 3;";
            cmd.ExecuteNonQuery();
        }
        db.Migrate();
        Assert.Equal(Database.SchemaVersion, db.GetUserVersion());
        Assert.Equal(new[] { "alpha", "Beta", "Zeta" }, pl.GetAll().Select(p => p.Name).ToArray());
    }

    [Fact]
    public void Playlist_RenameAndDelete()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var pl = new PlaylistRepository(db);
        var id = pl.Create("Alt");
        pl.Rename(id, "Neu");
        Assert.Equal("Neu", pl.GetAll().Single().Name);
        pl.Delete(id);
        Assert.Empty(pl.GetAll());
    }

    [Fact]
    public void Playlist_Delete_KeepsTracks()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var pl = new PlaylistRepository(db);
        var t = Tracks.Make(1); t.Id = 0;
        repo.InsertMany(new[] { t });
        var id = pl.Create("P");
        pl.SetItems(id, new[] { t.Id });
        pl.Delete(id);
        Assert.Equal(1, repo.Count());
    }

    [Fact]
    public void Folder_Remove_DeletesItsTracksOnly()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folders = new FolderRepository(db);
        var f1 = folders.Add(@"C:\A");
        var f2 = folders.Add(@"C:\B");
        Assert.Equal(f1, folders.Add(@"C:\A")); // idempotent

        var a = Tracks.Make(1); a.Id = 0; a.FolderId = f1;
        var b = Tracks.Make(2); b.Id = 0; b.FolderId = f2;
        repo.InsertMany(new[] { a, b });

        var removed = folders.Remove(f1);
        Assert.Equal(new[] { a.Id }, removed);
        Assert.Equal(1, repo.Count());
        Assert.Equal(@"C:\B", Assert.Single(folders.GetAll()).Path);
    }

    [Fact]
    public void Settings_RoundTrip()
    {
        using var dir = new TempDir();
        var s = new SettingsRepository(TestDb.Create(dir));
        Assert.Null(s.Get("volume"));
        s.Set("volume", "55");
        s.Set("volume", "60");
        Assert.Equal("60", s.Get("volume"));
        Assert.Equal("60", s.GetAll()["volume"]);
    }

    [Fact]
    public void ForeignKeys_AreEnforced()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var pl = new PlaylistRepository(db);
        var id = pl.Create("P");
        Assert.ThrowsAny<Exception>(() => pl.SetItems(id, new long[] { 999999 }));
    }
}

public class ScannerTests
{
    private static byte[] Mp3(string title, string artist, double seconds) =>
        Mp3Builder.Build(Mp3Builder.Id3v2(3,
            Mp3Builder.TextFrame(3, "TIT2", title),
            Mp3Builder.TextFrame(3, "TPE1", artist)), Mp3Builder.FramesFor(seconds));

    [Fact]
    public void ScanFolder_ImportsMp3_AndSkipsOtherFiles()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib\Band\Album\01 - Eins.mp3", Mp3("Eins", "Band", 5));
        dir.Write(@"lib\Band\Album\02 - Zwei.mp3", Mp3("Zwei", "Band", 6));
        dir.Write(@"lib\notes.txt", new byte[] { 1, 2, 3 });

        var result = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);

        Assert.Equal(2, result.TotalFound);
        Assert.Equal(2, result.Added);
        Assert.Equal(2, repo.Count());
    }

    [Fact]
    public void SecondScan_AddsNothing_AlreadyKnown()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib\a.mp3", Mp3("A", "X", 5));
        var scanner = new LibraryScanner(repo);
        scanner.ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        var second = scanner.ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(0, second.Added);
        Assert.Equal(1, second.AlreadyKnown);
        Assert.Equal(1, repo.Count());
    }

    [Fact]
    public void SameTitleArtistDuration_InDifferentFiles_IsDuplicate()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib\one\song.mp3", Mp3("Gleich", "Band", 7));
        dir.Write(@"lib\two\kopie.mp3", Mp3("Gleich", "Band", 7));
        dir.Write(@"lib\three\anders.mp3", Mp3("Gleich", "Band", 12));

        var result = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);

        Assert.Equal(1, result.Duplicates);
        Assert.Equal(2, result.Added);
    }

    [Fact]
    public void Duplicate_AgainstExistingLibrary_IsDetected()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib1\a.mp3", Mp3("Lied", "Band", 8));
        dir.Write(@"lib2\b.mp3", Mp3("Lied", "Band", 8));
        var scanner = new LibraryScanner(repo);
        scanner.ScanFolder(dir.File("lib1"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        var r = scanner.ScanFolder(dir.File("lib2"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(1, r.Duplicates);
        Assert.Equal(0, r.Added);
    }

    [Fact]
    public void SkippedDuplicates_AreNotReadAgain_AndForgottenWithTheirFolder()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folders = new FolderRepository(db);
        long f1 = folders.Add(dir.File("lib1"));
        long f2 = folders.Add(dir.File("lib2"));
        dir.Write(@"lib1\titel-a.mp3", Mp3("Lied", "Band", 8));
        dir.Write(@"lib2\titel-b.mp3", Mp3("Lied", "Band", 8));
        var scanner = new LibraryScanner(repo);
        scanner.ScanFolder(dir.File("lib1"), f1, new[] { ".mp3" }, null, CancellationToken.None);

        var first = scanner.ScanFolder(dir.File("lib2"), f2, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(1, first.Duplicates);

        // zweiter Durchlauf: das Duplikat ist bekannt und wird nicht noch einmal gelesen
        var second = scanner.ScanFolder(dir.File("lib2"), f2, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(0, second.Duplicates);
        Assert.Equal(1, second.AlreadyKnown);
        Assert.Equal(0, second.Added);

        // Ordner entfernen vergisst die Merkliste: erneutes Hinzufügen entscheidet neu
        folders.Remove(f2);
        long f2b = folders.Add(dir.File("lib2"));
        var third = scanner.ScanFolder(dir.File("lib2"), f2b, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(1, third.Duplicates);
    }

    [Fact]
    public void ScanFolder_ReadsFileDates_OlderOfCreatedAndModifiedWins_AndPersistsThem()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        long folderId = new FolderRepository(db).Add(dir.File("lib"));
        var file = dir.Write(@"lib\datum.mp3", Mp3("Datum", "Band", 8));
        File.SetLastWriteTimeUtc(file, new DateTime(2007, 5, 1, 12, 0, 0, DateTimeKind.Utc)); // Erstellt = jetzt, Geändert = 2007

        var r = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);

        Assert.Equal(1, r.Added);
        Assert.Equal(2007, r.AddedTracks.Single().FileDate!.Value.Year);
        Assert.True(r.TimesByPath!.ContainsKey(file));
        Assert.Equal(2007, repo.LoadAll().Single().FileDate!.Value.Year);   // aus der Datenbank wiedergelesen
    }

    [Fact]
    public void BrokenMp3_IsImportedAsUnreadable()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib\kaputt.mp3", new byte[300]);
        var r = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(1, r.Unreadable);
        Assert.True(repo.LoadAll().Single().Unreadable);
    }

    [Fact]
    public void Cancelled_Scan_LeavesDatabaseUnchanged()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        for (int i = 0; i < 20; i++) dir.Write($@"lib\{i}.mp3", Mp3("T" + i, "A", 5 + i));
        using var cts = new CancellationTokenSource();
        cts.Cancel();
        var r = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, cts.Token);
        Assert.True(r.Cancelled);
        Assert.Equal(0, repo.Count());
    }

    [Fact]
    public void Batches_DetectDuplicatesAcrossBatchBoundaries_AndKeepEverythingElse()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        for (int i = 0; i < 8; i++) dir.Write($@"lib\{i}.mp3", Mp3("Titel" + i, "Band", 10 + i));
        dir.Write(@"lib\kopie1.mp3", Mp3("Titel0", "Band", 10));   // Duplikat von 0.mp3
        dir.Write(@"lib\kopie2.mp3", Mp3("Titel7", "Band", 17));   // Duplikat von 7.mp3

        var scanner = new LibraryScanner(repo) { BatchSize = 3 };   // 10 Dateien => 4 Blöcke
        var r = scanner.ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);

        Assert.Equal(10, r.TotalFound);
        Assert.Equal(8, r.Added);
        Assert.Equal(2, r.Duplicates);
        Assert.Equal(8, repo.Count());
        Assert.Equal(8, r.AddedTracks.Count(t => t.Id > 0));
    }

    [Fact]
    public void ScanFolder_ReportsAllFoundFiles()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        var a = dir.Write(@"lib\titel-a.mp3", Mp3("A", "X", 5));
        var b = dir.Write(@"lib\sub\titel-b.MP3", Mp3("B", "X", 6));

        var r = new LibraryScanner(repo).ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);

        Assert.NotNull(r.FoundFiles);
        Assert.Contains(a, r.FoundFiles!);
        Assert.Contains(b.ToLowerInvariant(), r.FoundFiles!);   // Vergleich ohne Groß/Klein
    }

    [Fact]
    public void LockedFile_IsSkippedNotImportedAsUnreadable_AndAddedByLaterScan()
    {
        using var dir = new TempDir();
        var db = TestDb.Create(dir);
        var repo = new TrackRepository(db);
        var folderId = new FolderRepository(db).Add(dir.Path);
        dir.Write(@"lib\ok1.mp3", Mp3("Ok1", "X", 5));
        dir.Write(@"lib\ok2.mp3", Mp3("Ok2", "X", 6));
        var locked = dir.Write(@"lib\locked.mp3", Mp3("Locked", "X", 7));
        var scanner = new LibraryScanner(repo);

        LibraryScanner scanner2 = scanner;
        ScanResult first;
        using (new FileStream(locked, FileMode.Open, FileAccess.ReadWrite, FileShare.None))   // wie ein Netzwerk-Aussetzer
        {
            first = scanner2.ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        }

        Assert.Equal(2, first.Added);
        Assert.Equal(1, first.Failed);
        Assert.Equal(0, first.Unreadable);
        Assert.Equal(2, repo.Count());

        var second = scanner.ScanFolder(dir.File("lib"), folderId, new[] { ".mp3" }, null, CancellationToken.None);
        Assert.Equal(1, second.Added);
        Assert.Equal(0, second.Failed);
        Assert.Equal(3, repo.Count());
    }
}

public class StorageInfoTests
{
    [Theory]
    [InlineData(@"\\nas\musik\a.mp3", true)]
    [InlineData(@"\\?\UNC\nas\musik\a.mp3", true)]
    [InlineData(@"\\?\C:\musik\a.mp3", false)]
    [InlineData(@"C:\musik\a.mp3", false)]
    [InlineData("", false)]
    public void IsNetworkPath_RecognizesUncAndLocal(string path, bool expected) =>
        Assert.Equal(expected, StorageInfo.IsNetworkPath(path));

    [Fact]
    public void IsNetworkPath_Null_IsFalse() => Assert.False(StorageInfo.IsNetworkPath(null));

    [Fact]
    public void NetworkPaths_UseFewParallelReads_LocalUsesMore()
    {
        Assert.Equal(LibraryScanner.NetworkParallelism, LibraryScanner.DegreeOfParallelism(@"\\nas\musik"));
        Assert.True(LibraryScanner.DegreeOfParallelism(System.IO.Path.GetTempPath()) >= 2);
    }

    [Fact]
    public void DirectoryExists_WithTimeout_Works()
    {
        using var dir = new TempDir();
        Assert.True(StorageInfo.DirectoryExists(dir.Path, 3000));
        Assert.False(StorageInfo.DirectoryExists(dir.File("gibt-es-nicht"), 3000));
    }
}
