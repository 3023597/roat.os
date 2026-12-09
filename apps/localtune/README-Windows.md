# LocalTune

Lokaler Musikplayer für Windows 10/11 – gebaut für große MP3-Sammlungen (100.000+ Titel), ohne Internet, ohne Cloud, ohne Konto.
Aufbau und Bedienung orientieren sich am klassischen iTunes 12 (Seitenleiste · Titelliste · Wiedergabeleiste), mit hellem und dunklem Design.

## Voraussetzungen

* Windows 10 (22H2) oder neuer, 64 Bit
* [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) (zum Bauen; zum reinen Ausführen genügt die .NET 8 Desktop Runtime)
* Beim ersten Build werden die NuGet-Pakete `NAudio`, `Microsoft.Data.Sqlite` (und für die Tests `xunit`) geladen – danach läuft alles offline.

## Bauen und starten

```bat
dotnet build LocalTune.sln -c Release
dotnet run --project LocalTune -c Release
```

Oder per Skript: `tools\build.bat` (schreibt `tools\build.log`).
Die fertige Anwendung liegt unter `LocalTune\bin\Release\net8.0-windows\LocalTune.exe`.

Optionaler Startparameter: `--db <datei>` startet mit einer anderen Datenbankdatei (z. B. für Tests).

## Erste Schritte

1. **Musikordner hinzufügen**: `Strg+O`, das „＋“ neben **ORDNER** in der Seitenleiste – oder einen Ordner einfach ins Fenster ziehen. Es erscheint ein Fortschrittsbalken (abbrechbar; bei Abbruch bleibt die Bibliothek unverändert).
2. Doppelklick auf einen Titel spielt ihn ab; die Liste wird zur Warteschlange.
3. Das Herz in der letzten Spalte (oder `Strg+H`) markiert Favoriten.
4. Mit **＋** neben **PLAYLISTS** (oder `Strg+N`) eine Playlist anlegen, Titel per Drag & Drop auf eine Playlist in der Seitenleiste ziehen.

Daten liegen unter `%APPDATA%\LocalTune` (`localtune.db` = SQLite-Datenbank, `ui.json` = Fenster-/Spalteneinstellungen). Der Ordner lässt sich in den Einstellungen öffnen.

## Eigene .exe erstellen

`tools\publish.bat` doppelklicken. Ergebnis: **`dist\LocalTune.exe`** (eine einzelne Datei mit Musiksymbol, auf Wunsch mit Desktop-Verknüpfung).

* `tools\publish.bat` – eigenständige .exe (ca. 70–100 MB), läuft auch ohne installiertes .NET.
* `tools\publish.bat klein` – kleine .exe (ca. 5 MB), benötigt das .NET 8 Desktop Runtime.

Die .exe kann an einen beliebigen Ort kopiert werden. Bibliothek und Einstellungen liegen getrennt unter `%APPDATA%\LocalTune`. Das Symbol (`LocalTune\Assets\LocalTune.ico`) kann durch ein eigenes ersetzt werden. Beim ersten Start entpackt sich die .exe kurz in einen temporären Ordner, der erste Start dauert dadurch etwas länger.

## Jahresleiste und Spalte „Datum“

Am rechten Rand der Titelliste steht eine schmale **Jahresleiste** (neuestes Jahr oben). Ein Klick auf ein Jahr – z. B. 2007 – sortiert die Liste nach Dateidatum (neueste zuerst) und **springt** zum ersten Titel aus diesem Jahr; bei gedrückter Maustaste lässt sich über die Jahre ziehen. Das Jahr des obersten sichtbaren Titels ist hervorgehoben, ein Tooltip nennt die Anzahl der Titel pro Jahr. Die Leiste folgt der aktuellen Ansicht (Playlist, Suche, Ordner).

* **Datum** = das **ältere** von „Erstellt“ und „Geändert“ der Datei – so überlebt es Kopieren auf ein anderes Laufwerk besser. Unplausible Werte (vor 1980, Zukunft) werden ignoriert. Die Spalte „Datum“ ist sortierbar, ebenso über „Sortieren nach → Dateidatum“.
* Das Datum kommt aus der Verzeichnisliste, kostet beim Import also keinen zusätzlichen NAS-Zugriff.
* **Bereits importierte Titel** haben zunächst kein Datum: Rechtsklick auf den Ordner → **Änderungen prüfen** trägt es nach, ohne die Titel neu einzulesen. Solange kein Titel ein Datum hat, zeigt die Leiste einen Hinweis.

## Fortschrittsbalken

Klick an eine beliebige Stelle des Balkens springt sofort dorthin, ziehen geht auch. Mit dem **Mausrad** über dem Balken spulst du in feinen Schritten: 5 Sekunden pro Rastung, mit gehaltener **Strg**-Taste 1 Sekunde; Hochscrollen spult vor, Runterscrollen zurück.

## Equalizer und Spektrum

In der Player-Leiste (rechts neben der Lautstärke) läuft ein **LED-Spektrum**: Balken aus einzelnen Segmenten (Grautöne, nur bei vollem Ausschlag oben rot) mit kleinen Spitzenmarkern, die kurz halten und dann langsam fallen. Es bewegt sich nur, solange ein Titel spielt, und zeigt das Signal unabhängig vom Lautstärkeregler. Ein **Klick darauf** öffnet den Equalizer:

* **10 Bänder** (32 Hz – 16 kHz), je ±12 dB in 0,5-dB-Schritten; Doppelklick auf einen Regler setzt ihn auf 0 dB.
* **Presets**: Flat, Klassik, Techno, Bass, Bass + Höhen, Rock, Pop, Jazz, Stimme, Höhen. Wird ein Regler verstellt, springt die Anzeige automatisch auf „Benutzerdefiniert“.
* **Equalizer an/aus** und **Animation an/aus** (spart bei Bedarf Rechenleistung). Alle Einstellungen bleiben beim nächsten Start erhalten.
* Der Equalizer wirkt sofort und für alle Titel; eine automatische Vorabsenkung und ein weicher Begrenzer verhindern Übersteuern bei starken Anhebungen.

## Musik auf einem Netzlaufwerk

LocalTune ist darauf ausgelegt, dass die Musik auf einem **NAS/Netzlaufwerk** (z. B. 1 Gbit/s, HDD mit 7200 U/min) liegt, die Bibliothek aber lokal bleibt:

* **Start und Suche** sind unabhängig vom Netzlaufwerk: Die Bibliothek liegt als Datenbank auf der lokalen SSD. Beim Start wird keine einzige Musikdatei angefasst. Ist das Laufwerk gerade offline, startet LocalTune trotzdem.
* **Import**: Die HDD wird mit nur **4 gleichzeitigen Zugriffen** gelesen (lokal: bis zu 16), sonst springt der Lesekopf hin und her. Pro Datei werden nur Anfang und Ende gelesen (Tags), nicht der ganze Titel. Das Tempo hängt stark vom NAS ab (grobe Schätzung: 10–40 Titel/s, also für 100.000 Titel **1–3 Stunden**; die Anzeige nennt das tatsächliche Tempo und die Restzeit). Der Import kann abgebrochen werden und **läuft beim nächsten Mal dort weiter**: Gespeichert wird in Blöcken zu 2.000 Titeln, bereits Gespeichertes wird übersprungen.
* **Aussetzer im Netzwerk**: Jede Datei wird bei einem Fehler bis zu 3-mal versucht. Bleibt sie unerreichbar, wird sie **nicht** als „unlesbar“ importiert, sondern gemeldet; „Änderungen prüfen“ versucht sie später erneut.
* **Duplikate werden nur einmal gelesen**: Eine als Duplikat übersprungene Datei merkt sich LocalTune (nur der Pfad, Tabelle `skipped_files`, Schema v2). „Änderungen prüfen“ liest sie nicht jedes Mal erneut vom NAS. Wer ein Duplikat doch aufnehmen will, entfernt den Ordner aus der Bibliothek und fügt ihn neu hinzu; dann wird neu entschieden.
* **Änderungen prüfen** vergleicht mit der Verzeichnisliste des Ordners (ein Durchlauf) statt jede Datei einzeln abzufragen. Wird der Ordner leer oder gar nicht gefunden, wird **nichts** aus der Bibliothek entfernt.
* **Abspielen**: Der Titel wird am Stück in einen kleinen Zwischenspeicher (`%LOCALAPPDATA%\LocalTune\cache`, ca. 12 Titel, wird beim Start geleert) kopiert und von dort gespielt; der nächste Titel wird vorab kopiert. Dadurch gibt es keine Aussetzer bei Netzwerk-Schwankungen, Vorspulen ist sofort möglich und die HDD wird nur sequenziell gelesen. Der Titelstart dauert dadurch ca. 0,1–0,5 s länger; die Oberfläche bleibt währenddessen bedienbar.
* Ist das Laufwerk nicht erreichbar, meldet LocalTune das („Netzlaufwerk nicht erreichbar“), markiert die Titel **nicht** als fehlend und überspringt nicht 25 Titel hintereinander.
* Empfehlung: Das Laufwerk per **UNC-Pfad** (`\\nas\musik`) oder fest zugeordnetem Laufwerksbuchstaben hinzufügen und die Option „Verbindung bei Anmeldung wiederherstellen“ aktivieren.

## Funktionen

| Bereich | Umfang |
|---|---|
| Bibliothek | Ordner-Import (rekursiv, parallel), ID3v1 / v2.3 / v2.4, Dauer und Bitrate (CBR, VBR mit Xing/Info/VBRI), Fallback auf Dateiname/Ordnerstruktur *Künstler/Album/Titel*, Ordner werden gespeichert, „Änderungen prüfen“ und „Aus Bibliothek entfernen“ (Dateien auf der Platte bleiben unangetastet) |
| Duplikate | Gleicher Pfad **oder** gleiche Kombination aus Titel + Künstler + Dauer wird nicht doppelt importiert; der Import meldet, wie viele übersprungen wurden |
| Wiedergabe | Lückenlos (gapless), Play/Pause, Zurück/Weiter, ±10 s, Lautstärke + Stumm, Shuffle, Wiederholen (Aus / Alle / Einmal), Sleep-Timer, Medientasten, Cover-Anzeige |
| Zähler | +1 bei ≥ 50 % gespielt oder beim manuellen Weiterschalten nach > 5 s; unter 5 s zählt nichts; pro Wiedergabe höchstens einmal |
| Favoriten | Herz-Spalte, `Strg+H`, eigene Ansicht, Filter-Chip |
| Playlists | Anlegen (neue stehen am Ende), umbenennen, löschen, **Reihenfolge in der Seitenleiste per Drag & Drop ändern** (Einfügemarke zeigt die Position; alternativ Rechtsklick → „Nach oben/unten schieben“; wird gespeichert), Titel per Drag & Drop hinzufügen, Reihenfolge per Drag & Drop ändern, Titel entfernen (`Entf`) |
| Import/Export | `.m3u`, `.m3u8`, `.txt` (ein Pfad pro Zeile, `#` = Kommentar, relative Pfade relativ zur Playlist-Datei). Vor Import **und** Export erscheint ein Bestätigungsdialog mit Anzahl gefundener/fehlender Dateien. **iTunes-Export** („Playlist als Text exportieren“, Tabelle mit Spalte *Ort*) wird erkannt; stimmt der alte Pfad (z. B. `H:\__MP3\…`) nicht mehr, werden die Titel über Dateiname und Ordnerendung in der Bibliothek gefunden (zuletzt über Titel + Künstler). Dafür muss der Musikordner bereits in LocalTune eingelesen sein. Bei mehreren gleich guten Treffern wird nicht geraten |
| Suche | Live-Suche mit 200 ms Verzögerung über Titel, Künstler, Album, Genre und Pfad; mehrere Wörter = alle müssen vorkommen |
| Sortierung | Titel, Künstler, Album, Genre, Dauer, Abspielungen, Hinzugefügt, Zuletzt gespielt, Favorit, Titelnummer, Pfad – per Spaltenkopf oder Menü; Spalten ein-/ausblenden (Rechtsklick auf den Kopf), verschieben, Breite merken |
| Design | Hell/Dunkel (`Strg+D`) mit 300 ms Überblendung, Auswahl wird gespeichert |

### Tastenkürzel

| Taste | Aktion | Taste | Aktion |
|---|---|---|---|
| `Leertaste` | Wiedergabe/Pause | `Strg+F` | Suche fokussieren |
| `Enter` | Auswahl abspielen | `Esc` | Suche leeren |
| `Strg+H` | Favorit umschalten | `Strg+N` | Neue Playlist |
| `Strg+D` | Hell/Dunkel | `Strg+O` | Ordner hinzufügen |
| `Strg+I` | Playlist importieren (auch: Knopf neben **PLAYLISTEN** oder die .m3u-Datei ins Fenster ziehen) | `Strg+S` | Aktuelle Liste exportieren |
| `Entf` | Aus Playlist entfernen | Medientasten | Play/Pause, Weiter, Zurück, Stopp |

## Hinweise und bekannte Eigenheiten

* **„Einmal“** (Wiederholen) wiederholt den **aktuellen Titel** einmal bzw. dauerhaft bis zum Umschalten – wie „Titel wiederholen“ im klassischen iTunes.
* **Tags bearbeiten** ändert nur die Bibliothek (Datenbank), **nicht** die MP3-Datei. Deine Dateien werden von LocalTune nie verändert.
* `.m3u`-Dateien werden als **UTF-8 ohne BOM** geschrieben; beim Einlesen werden UTF-8 und Windows-1252 automatisch erkannt.
* Optional kann in den Einstellungen `.wav` zusätzlich importiert werden (Dauer/Abtastrate werden gelesen, Tags nicht).
* Nicht lesbare MP3-Dateien werden trotzdem aufgenommen (Titel = Dateiname, ausgegraut), damit nichts „verschwindet“. Fehlende Dateien werden beim Abspielen grau markiert; die Wiedergabe springt zum nächsten Titel.
* Keine Internetzugriffe, keine Telemetrie, keine Online-Metadaten. (Zugriffe auf **dein eigenes** Netzlaufwerk sind davon natürlich ausgenommen.)

## Technik

```
LocalTune.sln
├─ LocalTune.Core     net8.0           Logik ohne UI: Datenbank, Tag-Parser, Scanner, Playlists, Sortierung, Suche, Zähler, Warteschlange
├─ LocalTune          net8.0-windows   WPF-Oberfläche (MVVM), NAudio-Wiedergabe
├─ LocalTune.Tests    net8.0           xUnit-Tests
└─ LocalTune.Tools    net8.0           Konsolenprogramm: Dummy-Daten und Benchmark
```

* **Speicher/Datenbank**: SQLite (`Microsoft.Data.Sqlite`), WAL-Modus, Schema-Versionierung über `PRAGMA user_version` (automatische Migration beim Start). Die komplette Bibliothek wird beim Start einmal geladen und im Speicher gehalten; Suche und Sortierung laufen im Hintergrund auf vorberechneten Suchtexten, Schreibzugriffe (Favorit, Zähler, Einstellungen) über eine serielle Warteschlange.
* **Import**: Dateien werden parallel eingelesen (pro Datei nur wenige KB), das Speichern erfolgt in **einer** Transaktion – Abbruch oder Fehler hinterlässt keine halbe Bibliothek.
* **Oberfläche**: virtualisiertes DataGrid (Row-Recycling), nur die sichtbaren Zeilen werden erzeugt.
* **Wiedergabe**: NAudio `WaveOutEvent` mit eigener Kette, die den nächsten Titel nahtlos anhängt.
* **Eigener Parser** für ID3 und MP3-Frames; keine externe Tag-Bibliothek.

### Performance-Ziele (100.000 Titel)

| Messung | Ziel |
|---|---|
| Start bis Liste sichtbar | < 4 s |
| Live-Suche | < 100 ms |

Prüfen:

```bat
tools\seed.bat          rem erzeugt tools\dummy100k.db (100.000 Dummy-Titel) und misst Laden/Suche -> tools\seed.log
tools\run-dummy.bat     rem startet LocalTune mit dieser Datenbank (nach build.bat)
```

Die Dummy-Datenbank ist völlig getrennt von deiner echten Bibliothek.

## Tests

```bat
dotnet test LocalTune.Tests -c Release
```

oder `tools\test.bat` (schreibt `tools\test.log`). Abgedeckt sind u. a.

* **TagReader**: ID3v1, ID3v2.3/2.4, Zeichenkodierungen (Latin-1, UTF-16, UTF-8), defekte Tags, Dauer/Bitrate, Dateinamen-Fallback
* **Playlist-Parser/Export**: m3u (mit/ohne `#EXTM3U`), txt, relative Pfade, fehlende Dateien, BOM/ANSI, Round-Trip
* **PlayCounter**: 50-%-Regel, 5-Sekunden-Grenze, kein Doppelzählen
* **Datenbank**: Migration, Favoriten, Zähler, Playlists (Reihenfolge, Duplikate, Kaskaden), Ordner entfernen, Duplikaterkennung beim Scan (auch über Block-Grenzen), Abbruch
* **Netzlaufwerk-Logik**: UNC-Erkennung, gesperrte/unerreichbare Dateien werden übersprungen statt als „unlesbar“ importiert
* **Sortierung, Suche, Warteschlange** (Shuffle/Wiederholen) sowie **Performance-Tests mit 100.000 Titeln**

## Fehlersuche

* *Start schlägt fehl / Fenster erscheint nicht*: `%APPDATA%\LocalTune\error.log` ansehen (falls vorhanden) und `dotnet --info` prüfen – es wird das .NET 8 SDK/Runtime benötigt.
* *Kein Ton*: Standard-Ausgabegerät in Windows prüfen; LocalTune nutzt das Standardgerät.
* *Symbole zeigen Kästchen*: benötigt die Schrift „Segoe MDL2 Assets“ (Windows 10/11 enthalten).
