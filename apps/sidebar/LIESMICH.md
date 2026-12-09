# ROAT's Sidebar für Linux

Linux-Fassung der Windows-Sidebar (WPF) mit Avalonia, im gleichen Türkis-Glass-Stil.
Kacheln: Wetter (aus dem Feed von Roberts Wetter), Uhr, Prozessor, Grafikkarte, Arbeitsspeicher, Netzwerk,
Energie, Kalender, Lautstärke, Schnellstart. Rechtsklick auf die Sidebar öffnet die Einstellungen.

| Windows | Linux |
|---|---|
| AppBar (Platz reservieren) | X11-Dock mit `_NET_WM_STRUT_PARTIAL` (über XWayland) |
| `%APPDATA%\RoatSidebar\config.json` | `~/.config/RoatSidebar/config.json` |
| `%APPDATA%\RoatSidebar\weather\feed.json` | `~/.local/share/RoatSidebar/weather/feed.json` |
| Sensoren über WMI/PDH/NVML | `/proc`, `/sys/class/hwmon`, NVML (`libnvidia-ml.so.1`) |
| CoreAudio | PipeWire (`wpctl`) |
| Energiesparpläne | `powerprofilesctl` |
| Autostart über Run-Schlüssel | `~/.config/autostart/roat-sidebar.desktop` |

Noch nicht übernommen: Google-Kalender, Chronograph-Zifferblätter, Theme-Editor, ETW-Netzwerkanzeige je Prozess.
