# ROAT OS – aktueller Stand (11.12.2026)

Übergabe für einen neuen Chat. **Das Repository ist öffentlich** – persönliche Angaben
(Servername, Freigaben, Heimnetz, Geräte, Zugangsdaten) stehen nur im Profil, nie hier.

## Installation auf Roberts PC

| Punkt | Stand |
|---|---|
| Ziel-Laufwerk | eigene SATA-SSD (Samsung 850 EVO 250 GB) – **nicht** mehr die geteilte NVMe wie in der Installationsanleitung |
| Windows 10 | unverändert auf der Kingston-NVMe; Schnellstart aus; Wechsel per Bootmenü bzw. F12 |
| Weg | Weg B: Bazzite (`bazzite-nvidia-open`) installiert → `sudo bootc switch ghcr.io/3023597/roat-os-nvidia:latest` |
| Secure Boot | an, MOK (`universalblue`) eingetragen |
| Signaturprüfung | aktiv (`ostree-image-signed`) |
| ROAT-Einrichtung | mit Profil gelaufen: PIN, Monitore, Heimnetz, DNS, 9 Netzlaufwerke, S:/O: unter `/var/mnt/…`, Hintergrund, Akzentfarbe, Bootmenü 5 s |

## In diesem Durchgang behobene Fehler

| Fehler | Ursache | Korrektur | Commit/Bau |
|---|---|---|---|
| Netzlaufwerke: „Invalid unit suffix type .mount“ | `systemd-escape --suffix=.mount` | Punkt entfernt | f4eaa1c |
| Sound: „Soundgeräte nicht lesbar (pactl)“ | `pactl` fehlte, dann JSON-Abfrage fehlgeschlagen | `pulseaudio-utils` Pflicht; Rückfall auf Textausgabe (`LC_ALL=C`) | f4eaa1c, d686951 |
| Winamp: `wineboot` fehlt / Zeitablauf | Fedora hat kein `wineboot`-Skript; erster Wine-Start dauert | `wine wineboot -i`, bis 15 min, Zeitablauf kein Abbruch | 13ac4b0, d686951 |
| `bootc upgrade`: „signature required, but no signature exists“ | jeder der 3 Pushes eigener Digest, nur der letzte signiert | alle Digests signieren, `latest` im Bau gegenprüfen | a8fca64, 044c420 |
| Sidebar nur auf Hauptbildschirm | fest auf `Screens.Primary` | Rechtsklick → Bildschirm (wählbar, gespeichert) | dec0278 |
| Harte Resets (wie Reset-Knopf) | AMD-Hardware-Watchdog `sp5100_tco` (60 s) aktiv, niemand bedient ihn (im Journal: greenboot `02_watchdog.sh`, Log endet abrupt) | Treiber gesperrt: `/usr/lib/modprobe.d/` + `bootc kargs.d` | d686951 → Bau #23 |

Übergangslösung am PC bis Bau #23: `/etc/modprobe.d/roat-kein-watchdog.conf` (blacklist + install /bin/true).

## Offen / als Nächstes

1. Bau #23 grün → `sudo bootc upgrade` → `systemctl reboot` → `ls /dev/watchdog*` muss leer sein.
2. ROAT-Einrichtung erneut: Sound und Winamp prüfen (bei Fehler steht der Grund jetzt im Protokoll).
3. Sidebar per Rechtsklick → Bildschirm auf den hochkant stehenden Monitor.
4. Drucker einrichten, wenn eingeschaltet (ROAT-Einrichtung).
5. Windows-Uhr: `RealTimeIsUniversal=1` in der Registry (sonst 1 h Versatz nach ROAT OS).
6. Claude-Desktop-App: offiziell nur Ubuntu/Debian (Beta) → per Distrobox einrichten.
7. Steam startet automatisch (Rest aus dem normalen Bazzite) – Autostart prüfen.
8. Abschaltzeit für die HGST-Festplatte (O:) fest ins Image.
9. NVMe-Spiele-SSD einbauen → ROAT-Einrichtung → Spiele-Laufwerk → Spiele-Import von S:/O:.
10. `docs/Installationsanleitung.md` an die eigene SATA-SSD anpassen.

## Nützliche Befehle

```
sudo bootc status                      # laufende/vorgemerkte Version
sudo bootc upgrade && systemctl reboot # Update holen und aktivieren
sudo bootc rollback                    # zurück zur Vorversion
journalctl -b -1 -n 30                 # letzte Zeilen des vorherigen Starts
pactl list short sinks                 # Soundausgaben
```

Bau-Status: GitHub → `roat.os` → Actions → „ROAT OS bauen“. Änderungen zuerst auf `entwicklung`
(Prüfungen laufen ohne Veröffentlichung), danach auf `main` (baut und veröffentlicht).
