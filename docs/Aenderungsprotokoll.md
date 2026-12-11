# ROAT OS – Änderungsprotokoll der Bauphase und der 5 Durchläufe

Zeitraum: 8./9. Dezember 2026. Jeder Durchlauf besteht aus **Testen → Analysieren → Bewerten → Verbessern**.
Getestet wurde mit echten Bauläufen auf GitHub Actions (beide Varianten), den automatischen Prüfungen
(Skripte, Konfiguration, Datenschutz-Muster, Python- und .NET-Tests) und dem Rauchtest im fertigen Image
(Dienste, Firewall, Signatur-Richtlinie, Desktop-Einträge und Start aller acht ROAT-Programme unter einem
virtuellen Bildschirm). Was nur am PC selbst prüfbar ist, steht in `Test-Checkliste.md`.

Bewertung in Schulnoten (1 = sehr gut … 6 = ungenügend), bezogen auf den Stand **am Ende** des Durchlaufs vor
den Verbesserungen.

---

## Bauphase (vor den Durchläufen)

Fehler, die beim ersten Zusammenbau auftraten und behoben wurden:

| Problem | Ursache | Lösung |
|---|---|---|
| Workflow ungültig | `hashFiles()` auf Job-Ebene nicht erlaubt | Bedingungen auf Schritt-Ebene |
| `build.sh: Permission denied` | Ausführungsrecht ging im Build-Kontext verloren | Aufruf über `bash` |
| OpenSnitch-Installation bricht ab | `%post`-Skript ruft `systemctl` im Container | Installation ohne Paketskripte, Dienst selbst aktiviert |
| Pakete fehlen in Fedora 45 (`python3-av`, `escpr`, WebEngine-Teile) | Paketumbenennungen | als „optional“ markiert, Python-Wheels als Rückfall |
| TeamViewer lässt sich nicht entpacken | `/opt` zeigt auf Atomic-Systemen nach `/var/opt` | Ziel anlegen, nach `/usr/lib/opt` verschieben, Dienst nur bei Bedarf |
| Einrichtung bot den Zram-Speicher als Spiele-Laufwerk an | zu grober Laufwerksfilter | nur echte Platten ≥ 16 GB, kein Swap, keine Systemplatte |
| ROAT Defender: weißer Textkasten | Qt-Standardstil | transparenter Stil passend zum Glass-Design |
| LocalTune (Avalonia) kompiliert nicht | Namenskonflikt `Track`, Stilregel mit mehreren Typen | Alias, Stil getrennt |
| Monitorname „@@@“ | leerer EDID-Herstellercode | wird übersprungen |
| ROAT's Sidebar kompiliert nicht | eigene Klasse `Theme` kollidiert mit Avalonia | in `Farben` umbenannt |
| LocalTune-Kerntests rot unter Linux | Tests prüfen Windows-Pfade (`C:\Musik\…`) | laufen jetzt auf einem Windows-Runner (143 grün), Linux baut und testet die Sidebar |
| Programmstarter fehlten im Image | `.gitignore` schloss `apps/**/bin/` aus (gedacht für .NET) | Regel auf die .NET-Ordner beschränkt |
| GE-Proton-Download 404 | Archivname/-format geändert | Suche über die Release-API, Prüfsumme weiter verpflichtend |
| OpenRazer nicht installierbar | OBS-Paket verlangt DKMS | Kernelmodul von Bazzite nutzen, nur Dienst + Python-Teil installieren (signiert) |
| Selbstprüfung meldet „Selawik fehlt“ | `grep -q` + `pipefail` → SIGPIPE | Prüfung ohne `-q` |

---

## Durchlauf 1 – Bau und Veröffentlichung

**Testen:** vollständiger Bau beider Varianten mit dem neuen Rauchtest (zunächst nur beobachtend).

**Analysieren:**
* `roat-os`: Bau, Selbstprüfung und Rauchtest vollständig grün (alle Dienste aktiv bzw. maskiert wie geplant,
  Firewall „verweigern“, PIN im PAM-Stapel, alle 8 Programme starten), veröffentlicht als
  `ghcr.io/3023597/roat-os:latest`.
* `roat-os-nvidia`: Abbruch beim GE-Proton-Download – die GitHub-API drosselt anonyme Abfragen (HTTP 403).
* Unklar war, ob die Images ohne Anmeldung abrufbar sind (Voraussetzung für `bootc switch`).
* Rauchtest war noch nicht verbindlich – ein defektes Image wäre trotzdem veröffentlicht worden.

**Bewerten:** 3 – eine Variante fertig, die zweite scheitert an einer äußeren Abhängigkeit.

**Verbessern:**
* GitHub-Token als Build-Secret (landet nicht im Image) für die Release-API.
* Rauchtest verbindlich: Ohne bestandenen Test wird nichts veröffentlicht.
* Neuer Schritt „Öffentlich abrufbar?“: prüft ohne Anmeldung – Ergebnis: **öffentlich**.
* Signaturstatus („signiert ja/nein“) in der Zusammenfassung jedes Laufs.

---

## Durchlauf 2 – Sicherheit und „offline ab Werk“

**Testen:** Neubau beider Varianten; Durchsicht von PIN-Anmeldung, Firewall-Regeln, Update-Zeitplänen;
Unit-Tests der Systemwerkzeuge.

**Analysieren:**
* **PIN ohne Schutz gegen Durchprobieren:** Die PIN-Prüfung selbst kannte keine Sperre – eine 4-stellige PIN
  hätte sich am Sperrbildschirm beliebig oft probieren lassen.
* **Virensignaturen bei jedem Start:** Der Zeitplan enthielt zusätzlich „3 Minuten nach dem Start“ – das
  widerspricht „einmal pro Woche“ und „offline ab Werk“.
* Firewall-Regeln: nur DNS, Zeit, Systemupdates, Flatpak, Virensignaturen, DHCP und Heimnetz frei; Heimnetz-Regel
  gilt auch für Kernel-Verbindungen (Netzlaufwerke) – in Ordnung.
* Rauchtest im Nvidia-Image: der virtuelle Bildschirm stürzt mit der Nvidia-GLX-Bibliothek ab (nur Testumgebung).

**Bewerten:** 2– – keine offenen Türen nach außen, aber eine echte Schwäche bei der PIN.

**Verbessern:**
* PIN-Sperre: nach 5 Fehlversuchen 1 Minute, danach jeweils doppelt so lange (max. 1 Stunde); das Passwort
  funktioniert immer; richtige PIN setzt den Zähler zurück. 3 neue Tests.
* Virensignaturen beim Start nur noch, wenn keine oder über 7 Tage alte vorhanden sind (Ersteinrichtung),
  sonst wöchentlich. Bei der Durchsicht fiel zusätzlich auf, dass `$` in systemd-Units maskiert werden muss –
  korrigiert und alle Units darauf geprüft.
* Rauchtest wartet auf den virtuellen Bildschirm und weicht ohne GLX aus.

---

## Durchlauf 3 – Programme

**Testen:** neuer Wiedergabe-Selbsttest für LocalTune (FFmpeg → PulseAudio, ohne Oberfläche) in den Prüfungen;
Start aller Programme im Image; Durchsicht der Einrichtung (Monitore, Sound, Drucker, Netzlaufwerke).

**Analysieren:**
* LocalTune-Wiedergabe: Länge 12,0 s erkannt, nach 2,5 s läuft die Position, Pause hält die Position exakt,
  Sprung auf 6 s landet bei 7,4 s nach 1,5 s Weiterspielen → **bestanden**.
* Alle 8 Programme starten im `roat-os`-Image und laufen ohne Absturz.
* **Monitor-Zuordnung hing von der Reihenfolge im Profil ab:** Ein Monitor, der nur über die Anschlussart
  („DP“) gefunden wird, konnte einem später aufgeführten Monitor mit eindeutigem Namen den Anschluss wegnehmen.
* Nvidia-Image ohne GLX (Testumgebung): Roberts Wetter (Web-Ansicht) bricht ab – am echten PC liefert der
  Nvidia-Treiber GLX.

**Bewerten:** 2 – Programme funktionieren, eine Schwachstelle in der Einrichtung.

**Verbessern:**
* Monitore werden erst alle über den Modellnamen, dann die übrigen über die Anschlussart zugeordnet.
  2 neue Tests, darunter die vollständige `kscreen-doctor`-Befehlsfolge für ein 3-Monitor-Profil
  (4K-TV Hauptbildschirm, Hochkant-Monitor gedreht und versetzt, dritter Monitor aus).

---

## Durchlauf 4 – Installation und Einrichtung

**Testen:** echter Lauf des ISO-Workflows; Profil „Roberts PC“ gegen den Profil-Lader und die Prüfregeln des
Einrichtungs-Helfers; Rauchtest des Nvidia-Images mit Software-Zeichnung.

**Analysieren:**
* **ISO:** Der Bau scheitert im Werkzeug selbst: `bootc-image-builder` hat keine Installer-Definition für
  Bazzite („requested repository not found: for distribution bazzite-45“). Das ist kein Fehler im
  ROAT-Repository; das Werkzeug wurde im Juni 2026 außerdem in ein Nachfolgeprojekt überführt.
* Profil: lädt fehlerfrei (Monitore 2 aktiv/1 aus, Xonar, WF-2760, 9 Freigaben, Heimnetz, DNS, S:/O:,
  Spiele-SSD, Hintergrund, Winamp, Bootmenü); alle Freigabe- und Laufwerksnamen bestehen die Prüfregeln.
* Installationsanleitung: Weg B (Bazzite + `bootc switch`) ist vollständig und gegen die Bazzite-Doku geprüft
  (`ujust enroll-secure-boot-key`, `ujust regenerate-grub`, MOK-Passwort).

**Bewerten:** 2– – Installation über Weg B steht, die eigene ISO ist derzeit nicht möglich.

**Verbessern:**
* ISO-Workflow vorbereitet (Anmeldung, btrfs, lesbare Ausgabe) und der Stand in Workflow und Anleitung
  dokumentiert; **Weg B ist der Hauptweg**, wie im Briefing für diesen Fall vorgesehen.
* Rauchtest ohne GLX zeichnet die Web-Ansicht in Software.

---

## Durchlauf 5 – Gesamtbau und Abnahme

**Testen:** Neubau beider Varianten mit allen Verbesserungen aus Durchlauf 1–4; alle Prüfungen (statisch,
Python 27 Tests, .NET inkl. 143 LocalTune-Kerntests unter Windows und Wiedergabe-Selbsttest); Rauchtest;
Durchsicht der Lieferdokumente und des ganzen Repositorys auf persönliche Daten.

**Analysieren:**
* **Beide Varianten grün und veröffentlicht** (`roat-os-nvidia` und `roat-os`, je `latest` und Datums-Tag),
  ohne Anmeldung abrufbar. Rauchtest beider Images bestanden – im Nvidia-Image jetzt auch Roberts Wetter.
  GE-Proton 11-17 und der OpenRazer-Dienst sind in beiden Images.
* Größe: `/usr` 16 GB (`roat-os`) bzw. 18 GB (`roat-os-nvidia`, Treiber). Updates laden nur geänderte Teile.
* **Datenschutz-Fund:** Die Prüfregeln in `tests/statisch.py` enthielten selbst Teile der Wohnadresse
  (als Suchmuster), und zwei Tests nutzten die echten Monitor-Positionen als Beispiel. Sonst keine
  persönlichen Daten (kein Servername mit Freigaben, keine IP-Adressen, keine Passwörter, keine Schlüssel).
* Signatur: Images sind noch unsigniert, weil das Secret `SIGNING_SECRET` noch fehlt (Roberts Schritt 1).

**Bewerten:** 1– – alles Prüfbare grün; Abzug für die fehlende ISO (Werkzeug) und den Datenschutz-Fund.

**Verbessern:**
* Adresse und Monitor-Modelle aus den Prüfregeln entfernt, Beispiel-Positionen in den Tests verfremdet,
  Test-Checkliste im Repository allgemein gehalten (Roberts Fassung nur in der Lieferung).
* README mit Dokumentations-Übersicht und Kurzanleitung.
* Abschließender Kontrollbau beider Varianten mit diesem Stand.

> Hinweis: Die entfernten Suchmuster stehen noch in älteren Versionen (Git-Verlauf) des öffentlichen
> Repositorys. Auf Wunsch lässt sich der Verlauf bereinigen (erfordert ein erzwungenes Überschreiben).

## Korrekturen nach der ersten Installation (11.12.2026)

Gefunden beim ersten echten Lauf der ROAT-Einrichtung auf Roberts PC:

| Fehler in der Einrichtung | Ursache | Korrektur |
|---|---|---|
| Netzlaufwerke: „Invalid unit suffix type .mount“ | `systemd-escape --suffix` bekam `.mount` mit Punkt | Punkt wird entfernt (`einrichtung-helfer`) |
| „Soundgeräte nicht lesbar (pactl)“ | `pactl` fehlte im Image | `pulseaudio-utils` ist Pflichtpaket |
| Winamp: „wineboot“ nicht gefunden | Fedora liefert kein eigenes `wineboot`-Skript (Wine selbst ist im Image) | Einrichtung ruft `wine wineboot -i` auf; Bau und Rauchtest brechen ab, wenn Wine oder `pactl` fehlen |
| `bootc upgrade`: „A signature was required, but no signature exists“ | Jeder der drei Pushes (`latest`, `latest.DATUM`, `DATUM`) bekam einen eigenen Digest; signiert wurde nur der letzte, `latest` blieb unsigniert | Alle Digests werden signiert; der Bau prüft danach die Signatur von `latest` wie ein PC |
| Harter Reset ca. 1 Minute nach dem ersten Start eines Updates | Greenboot schaltet beim Gesundheitstest den AMD-Hardware-Watchdog (SP5100 TCO, 60 s) scharf; danach bedient ihn niemand → Mainboard-Reset | Treiber `sp5100_tco` gesperrt (modprobe.d und Kernel-Parameter über `bootc kargs.d`) |

## Bekannte Abweichungen vom Briefing

| Punkt | Stand | Grund |
|---|---|---|
| Basis der Nvidia-Variante | `bazzite-nvidia-open` | Für RTX 20 und neuer empfiehlt Nvidia die offenen Kernelmodule; `bazzite-nvidia` (geschlossen) ist für ältere Karten gedacht. |
| Eigene Installations-ISO | derzeit nicht baubar | Werkzeug unterstützt Bazzite-Images noch nicht (Durchlauf 4) → Weg B. |
| Signatur | bis zum Eintragen von `SIGNING_SECRET` unsigniert | Den Schlüssel trägt nur Robert ein (Anleitung Schritt 1); danach stellt sich jeder PC selbst auf signierte Updates um. |
| Anmeldung per PIN und KWallet | Brave/Netzlaufwerke können nach einer PIN-Anmeldung einmal nach dem Wallet-Passwort fragen | KWallet wird nur mit dem Passwort automatisch entsperrt (Checkliste B3). |
| ROAT's Sidebar | Kalender lokal, ohne Google-Kalender, Chronograph-Zifferblätter, Theme-Editor und Netzwerkanzeige je Prozess | Diese Teile hängen an Windows-Schnittstellen; Rest wie unter Windows. Platzreservierung am Rand über X11/XWayland (Checkliste I5). |
| MSI Afterburner + RTSS | MangoHud | gibt es nicht für Linux. |
| Razer-DPI/Tasten | OpenRazer-Dienst im Image; Oberfläche (Polychromatic) optional aus „Programme installieren“ | Oberfläche nicht als RPM für Fedora 45 verfügbar. |
| Brave „Shields aggressiv“ | einmal selbst einstellen | lässt sich per Richtlinie nicht vorgeben (Checkliste H3). |
| Größe | Image ca. 16 GB (Bazzite selbst ~13 GB) | Wine, TeamViewer, .NET-Laufzeit, GE-Proton. Updates laden nur geänderte Teile. |
