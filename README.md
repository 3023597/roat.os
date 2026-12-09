# ROAT OS

Eigenes System-Image auf Basis von [Bazzite](https://bazzite.gg): bedient sich wie Windows 10,
ist schlank, **offline ab Werk** und bringt die ROAT-Programme mit. Gebaut wird automatisch mit
GitHub Actions – wöchentlich auf aktuellem Bazzite und bei jeder Änderung.

| Image | Basis | für |
|---|---|---|
| `ghcr.io/3023597/roat-os-nvidia` | `bazzite-nvidia-open` | Nvidia ab GTX 16 / RTX 20 |
| `ghcr.io/3023597/roat-os` | `bazzite` | AMD- und Intel-Grafik |

## Was drin ist

* **Bedienung wie Windows 10:** Taskleiste unten, Startmenü mit Suche, Fensterknöpfe rechts,
  Andocken am Rand, Win+E/L/D/R/I/V, Strg+Umschalt+Esc, Druck-Taste, dunkles Design mit Akzent `#4A5459`,
  Schrift Selawik, Anmeldung und Sperrbildschirm per PIN.
* **Offline ab Werk:** OpenSnitch verweigert jede ausgehende Verbindung, außer einer festen Liste
  (Systemupdates, Flathub, ClamAV-Signaturen, Zeit, DNS, Heimnetz). Alles andere fragt beim ersten Mal nach.
  Keine Zählung, keine Telemetrie, keine Verbindungsprüfung, kein Standortdienst, kein Launcher im Autostart.
* **ROAT Defender:** ClamAV mit Echtzeitprüfung des Downloads-Ordners, Wochen-Scan und Quarantäne;
  Oberfläche ist Sentinel für Linux.
* **Updates einmal pro Woche** (System, Flatpaks, Virensignaturen); Systemupdates werden erst beim
  Neustart aktiv, `bootc rollback` holt die Vorversion zurück. Nur signierte ROAT-Images werden angenommen.
* **Programme:** Brave, Firefox, Thunderbird, VLC, OnlyOffice, TeamViewer, Ark, Steam, Heroic, Lutris,
  GE-Proton, MangoHud – und unter „ROAT Software“: Fotoalbum, HappyView, Roberts Wetter, ROAT Defender,
  LocalTune, ROAT's Sidebar, Einrichtung, Spiele-Import.
* **Einrichtungsassistent** beim ersten Start: Profil laden oder kurz durchklicken (Monitore,
  Netzlaufwerke, Spiele-Laufwerk). Persönliche Einstellungen liegen nur im Profil, nie in diesem Repository.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `Containerfile`, `build_files/` | Bau des Images (Schritte 10–90) |
| `system_files/` | Dateien, die 1:1 ins System kommen |
| `apps/` | ROAT-Programme (Linux-Versionen) und Assistenten |
| `.github/workflows/` | Bau, Prüfungen, Installations-ISO |
| `tests/` | Prüfungen (Skripte, Konfiguration, Datenschutz, Programme) |

## Dokumentation

| Datei | Inhalt |
|---|---|
| [`docs/Installationsanleitung.md`](docs/Installationsanleitung.md) | Signaturschlüssel, Windows vorbereiten, Installation (Weg B: Bazzite + `bootc switch`), Secure Boot, erster Start |
| [`docs/Test-Checkliste.md`](docs/Test-Checkliste.md) | was nur am echten PC prüfbar ist |
| [`docs/Spiele-Kompatibilitaetsliste.md`](docs/Spiele-Kompatibilitaetsliste.md) | läuft / mit Einschränkungen / nur Windows |
| [`docs/Aenderungsprotokoll.md`](docs/Aenderungsprotokoll.md) | Bauphase und die 5 Prüf-Durchläufe |

Kurzform für einen PC mit Bazzite (Nvidia ab RTX 20):

```
sudo bootc switch ghcr.io/3023597/roat-os-nvidia:latest
systemctl reboot
```

Lizenzhinweise: Bau-Skripte und Konfiguration nach der Universal-Blue-Vorlage (Apache-2.0).
Die Programme unter `apps/` sind private Software ihres Autors; Drittkomponenten siehe `apps/*/LIZENZEN.md`.
