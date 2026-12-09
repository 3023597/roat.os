# ROAT OS – Test-Checkliste für echte Hardware

Diese Punkte lassen sich nur am PC selbst prüfen; alles andere wurde beim Bau automatisch getestet
(siehe `Aenderungsprotokoll.md`). Bitte der Reihe nach abhaken. Bei ❌ das Feld „Notiz“ nutzen und
die Notiz mit der Ausgabe des genannten Befehls zurückmelden.

Abkürzungen: **K** = Konsole (Startmenü → Konsole), **E** = ROAT-Einrichtung (Startmenü → ROAT Software).

## A. Start und System

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| A1 | Einschalten mit Secure Boot an | Bootmenü „ROAT OS“ / „Windows Boot Manager“, 5 s, Standard ROAT OS | | |
| A2 | MOK-Bildschirm (nur beim 1. Start) | Enroll MOK mit `universalblue` klappt, danach normaler Start | | |
| A3 | Windows aus dem Bootmenü starten | Windows startet normal (ggf. einmal BitLocker-Schlüssel) | | |
| A4 | K: `bootc status` | Image `ghcr.io/3023597/roat-os-nvidia:latest`, nach 2. Neustart mit Signaturprüfung | | |
| A5 | K: `mokutil --sb-state` | `SecureBoot enabled` | | |
| A6 | K: `nvidia-smi` | RTX 3090 und Treiberversion werden angezeigt | | |
| A7 | Einstellungen → Info | „ROAT OS (Bazzite, Fedora …)“ | | |

## B. Anmeldung, Design, Bedienung

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| B1 | Anmeldebildschirm: PIN eingeben | Anmeldung klappt; Passwort klappt ebenfalls | | |
| B2 | Win+L, dann PIN | Sperrbildschirm entsperrt mit PIN | | |
| B3 | Nach Anmeldung per PIN: Brave/Netzlaufwerk öffnen | Keine Rückfrage nach dem KWallet-Passwort (sonst Notiz) | | |
| B4 | Taskleiste, Startmenü, Uhr mit Datum | wie Windows 10, dunkel, Akzent graublau | | |
| B5 | Win+E, Win+R, Win+I, Win+D, Win+V, Strg+Umschalt+Esc, Druck | Dateimanager, Ausführen, Einstellungen, Desktop, Zwischenablage, Systemmonitor, Bildschirmfoto | | |
| B6 | Fenster an den Rand ziehen, Win+Pfeiltasten | Andocken links/rechts, maximieren | | |
| B7 | Dateimanager | Doppelklick öffnet; links Laufwerke, Netzwerk, S: und O: | | |

## C. Monitore (Profil)

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| C1 | Hauptbildschirm | Auflösung, Bildwiederholrate und Skalierung wie im Profil, Taskleiste hier | | |
| C2 | Weitere Monitore | Drehung, Skalierung und Anordnung wie im Profil, Kanten wie unter Windows | | |
| C3 | Im Profil ausgeschaltete Monitore | aus | | |
| C4 | Steht ein gedrehter Monitor auf dem Kopf? | Falls ja: Notiz – Einstellungen → Anzeige → Ausrichtung umstellen und E → als Profil speichern | | |
| C5 | Spiel im Vollbild auf dem Hauptbildschirm | richtige Auflösung, kein Flackern | | |

## D. Sound

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| D1 | Lautstärke-Symbol → Ausgabegerät | Standard: Xonar DX (Lautsprecher) | | |
| D2 | Kopfhörer (Realtek) und TV-Ton (NVIDIA HDMI) | wählbar und hörbar | | |
| D3 | Mikrofon der Xonar | Pegel bewegt sich in Einstellungen → Audio | | |
| D4 | LocalTune: Titel abspielen, Spektrum | Ton über Xonar, Spektrum bewegt sich | | |
| Bei ❌ | K: `pactl list short sinks` | Ausgabe in die Notiz | | |

## E. Geräte

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| E1 | Drucker EPSON WF-2760: Testseite (Einstellungen → Drucker) | druckt | | |
| E2 | Scanner: Startmenü → Skanpage | Vorschau-Scan klappt | | |
| E3 | Razer Basilisk V3 | Maus funktioniert; K: `openrazer-daemon --version` zeigt Version (DPI-Einstellung per Polychromatic/Razer-Genie optional aus „Programme installieren“) | | |
| E4 | RGB: OpenRGB starten | Mainboard (RGB Fusion) erscheint; Farbe änderbar | | |
| E5 | Xbox-360- und GameSir-Controller | in Steam → Einstellungen → Controller erkannt | | |
| E6 | USB-Stick einstecken | Hinweis mit Öffnen/Auswerfen | | |
| E7 | SD-Karte im Kartenleser | erscheint im Dateimanager | | |
| E8 | Handy per Kabel | Dateiübertragung (Handy auf „Dateiübertragung“ stellen) | | |
| E9 | KDE Connect (Handy-App installieren) | Kopplung im Heimnetz klappt | | |

## F. Energie

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| F1 | 10 min nichts tun | Bildschirm aus und gesperrt | | |
| F2 | 30 min nichts tun | Energiesparmodus | | |
| F3 | Maus bewegen / Taste drücken | PC wacht auf, PIN-Abfrage (ErP im BIOS muss aus sein) | | |
| F4 | Nach dem Aufwachen | Ton, Netz, Netzlaufwerke funktionieren | | |

## G. Laufwerke und Netz

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| G1 | S: und O: im Dateimanager | lesen und schreiben (Testordner anlegen und löschen) | | |
| G2 | Wenn nur lesbar | Windows-Schnellstart ausschalten (Anleitung Schritt 2.3) | | |
| G3 | Netzlaufwerke D–L unter „Netzwerk“ | öffnen ohne Passwortabfrage, auch nach Neustart | | |
| G4 | Spiele-SSD `ROAT-SPIELE` | in Steam → Speicher als Standard | | |
| G5 | K: `resolvectl status` | DNS 208.67.222.222 | | |

## H. Offline ab Werk und Sicherheit

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| H1 | Nach dem Start ohne Zutun | keine OpenSnitch-Rückfragen außer von Programmen, die du selbst öffnest | | |
| H2 | Steam starten | OpenSnitch fragt einmal → „Immer erlauben“ → Steam funktioniert | | |
| H3 | Brave: brave://settings/shields | Tracker und Werbung **aggressiv** blockieren einstellen (lässt sich nicht vorgeben) | | |
| H4 | Brave Sync einrichten | nur selbst, Sync-Code nie weitergeben | | |
| H5 | ROAT Defender öffnen | alle Bereiche grün oder mit verständlichem Hinweis | | |
| H6 | EICAR-Testdatei: `https://www.eicar.org` → Download | Meldung „Bedrohung gefunden“, Datei in der Quarantäne | | |
| H7 | K: `systemctl status uupd.timer` | nächster Lauf Sonntag 11:00 | | |

## I. ROAT-Programme

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| I1 | Fotoalbum | Bilder vom Netzlaufwerk anzeigen, Vollbild, Zoom | | |
| I2 | HappyView | PIN-Sperre, Playlisten, „Als Hintergrund“ | | |
| I3 | Roberts Wetter | Radar und Vorhersage laden (OpenSnitch einmal erlauben) | | |
| I4 | LocalTune | Musikordner vom Server einlesen, Wiedergabe, Playlisten | | |
| I5 | ROAT's Sidebar | erscheint am Rand des Hauptbildschirms, Fenster überdecken sie nicht | | |
| I6 | ROAT's Sidebar: Wetter, CPU/GPU-Last | Werte aktualisieren sich | | |
| I7 | Spiele-Import | ein kleines Steam-Spiel von S: übernehmen, Steam prüft statt neu zu laden | | |
| I8 | Winamp (Startmenü) | startet über Wine, spielt MP3 | | |
| I9 | TeamViewer | startet (Dienst läuft nur, solange TeamViewer offen ist) | | |
| I10 | OnlyOffice | .docx/.xlsx öffnen und speichern | | |

## J. Spiele (Stichprobe)

| # | Prüfung | Erwartet | ✅/❌ | Notiz |
|---|---|---|---|---|
| J1 | Cyberpunk 2077 | startet, DLSS verfügbar; MangoHud mit Umschalt rechts + F12 | | |
| J2 | Red Dead Redemption 2 | Story startet | | |
| J3 | Ready or Not | Einzelspieler startet | | |
| J4 | Heroic: Epic/GOG anmelden | Bibliothek erscheint | | |
| J5 | Lutris: EA app / Ubisoft Connect / Battle.net | Installation über Lutris-Skript klappt | | |

## Bei Problemen

* Ein Schritt der Einrichtung ist rot → E erneut starten, „Nein“ wählen und nur den Schritt wiederholen,
  oder „Ja“ mit demselben Profil (bereits Erledigtes wird übersprungen).
* Zurück zur letzten funktionierenden Version: im Bootmenü den zweiten ROAT-Eintrag wählen,
  dauerhaft mit `sudo bootc rollback`.
* Protokolle für eine Rückmeldung: `journalctl -b -p warning --no-pager | tail -200`.
