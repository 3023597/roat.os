# ROAT OS – Installationsanleitung

ROAT OS kommt als zweites System neben Windows 10 auf die 1-TB-NVMe (Dual-Boot).
Windows bleibt vollständig erhalten. Die Anleitung geht von Roberts PC aus (Nvidia RTX, Secure Boot an);
auf anderen PCs gilt dasselbe, nur ohne Profil.

| Was | Wo |
|---|---|
| Image für Nvidia-Grafik (ab GTX 16 / RTX 20) | `ghcr.io/3023597/roat-os-nvidia:latest` |
| Image für AMD- und Intel-Grafik | `ghcr.io/3023597/roat-os:latest` |
| Bau-Status, Fehler, ISO | GitHub → Repository `roat.os` → Reiter **Actions** |

Benötigt: ein USB-Stick mit mindestens 16 GB (wird gelöscht), ein zweiter USB-Stick oder Ordner für die
Profil-Datei `ROAT-Profil-Roberts-PC.zip`, etwa 1 Stunde Zeit.

---

## Schritt 1 – Signaturschlüssel einrichten (einmalig, ca. 10 Minuten)

Damit ROAT OS nur Updates annimmt, die wirklich aus deinem Repository stammen, wird jedes Image signiert.
Den Schlüssel erzeugst nur du. **Der private Schlüssel gehört nirgendwo anders hin als in das GitHub-Secret –
nicht in den Chat, nicht ins Repository, nicht in eine E-Mail.**

1. Unter Windows im Browser die Seite `https://github.com/sigstore/cosign/releases/latest` öffnen und die Datei
   **`cosign-windows-amd64.exe`** herunterladen. In einen neuen Ordner legen, z. B. `C:\cosign`, und in
   `cosign.exe` umbenennen.
2. Im Ordner `C:\cosign` in die Adressleiste des Explorers `cmd` tippen und Enter drücken. Im schwarzen Fenster:

   ```
   cosign generate-key-pair
   ```

   Nach dem Passwort wird zweimal gefragt: **beide Male nur Enter drücken** (kein Passwort – der Bau erwartet
   einen Schlüssel ohne Passwort; geschützt ist er durch das GitHub-Secret).
   Es entstehen `cosign.key` (privat, geheim) und `cosign.pub` (öffentlich).
3. `cosign.key` mit dem Editor öffnen (Rechtsklick → Öffnen mit → Editor) und den **gesamten Inhalt**
   kopieren, inklusive der Zeilen `-----BEGIN …-----` und `-----END …-----`.
4. Auf GitHub: Repository `roat.os` → **Settings** → links **Secrets and variables** → **Actions** →
   **New repository secret**.
   * Name: `SIGNING_SECRET`
   * Secret: den kopierten Inhalt einfügen → **Add secret**.
5. `cosign.key` danach sicher aufbewahren (z. B. Passwort-Manager oder USB-Stick im Schrank) und vom
   Desktop löschen. `cosign.pub` brauchst du nicht hochzuladen – der Bau leitet den öffentlichen Schlüssel
   selbst aus dem Secret ab.
6. Bau neu starten: Reiter **Actions** → links **ROAT OS bauen** → rechts **Run workflow** → **Run workflow**.
   Nach etwa 60–90 Minuten sind beide Varianten grün und signiert (in der Zusammenfassung des Laufs steht
   „signiert“).

> Fehlt das Secret, wird trotzdem gebaut – nur ohne Signatur. Eine Warnung im Lauf weist darauf hin.

### Images öffentlich machen (einmalig)

Damit der PC die Images ohne Anmeldung laden kann, müssen sie öffentlich sein:
GitHub → dein Profil → **Packages** → `roat-os-nvidia` → **Package settings** → ganz unten
**Change visibility** → **Public**. Dasselbe für `roat-os`.
(Wenn dort schon „Public“ steht, ist nichts zu tun.)

---

## Schritt 2 – Windows vorbereiten

1. **Sicherung**: Wichtige Daten von C: sichern. Das Verkleinern ist sicher, aber eine Sicherung ist Pflicht.
2. **BitLocker**: Falls C: mit BitLocker verschlüsselt ist, vorher den Wiederherstellungsschlüssel notieren
   (Systemsteuerung → BitLocker). Änderungen am Bootmenü können einmalig danach fragen.
3. **Schnellstart aus**: Systemsteuerung → Energieoptionen → „Auswählen, was beim Drücken des Netzschalters
   geschehen soll“ → „Einige Einstellungen sind momentan nicht verfügbar“ → Haken bei **Schnellstart
   aktivieren** entfernen → Speichern. Sonst sind S: und O: unter ROAT OS nur lesbar.
4. **C: verkleinern** (Windows behält 650 GB, ROAT OS bekommt den Rest, ca. 300 GB):
   Rechtsklick auf Start → **Datenträgerverwaltung** → Rechtsklick auf **C:** → **Volume verkleinern**.
   Bei „Zu verkleinernder Speicherplatz in MB“ eintragen: *aktuelle Größe in MB* − **665 600**.
   Beispiel: C: hat 896 000 MB → 896 000 − 665 600 = **230 400**. → **Verkleinern**.
   Danach steht hinter C: ein Bereich „Nicht zugeordnet“. **Diesen Bereich nicht formatieren** –
   das macht der Installer.
   *Bietet Windows weniger an:* vorübergehend Ruhezustand ausschalten (`powercfg /h off` in einer
   Administrator-Eingabeaufforderung), neu starten, erneut versuchen; danach `powercfg /h on`.
5. **BIOS** (Gigabyte, beim Start `Entf`): Secure Boot **bleibt an**. Unter „Settings → Platform Power“
   **ErP** auf *Disabled*, damit der PC per Maus/Tastatur aus dem Energiesparmodus aufwacht.
   CSM muss aus sein (Standard bei Secure Boot).

---

## Schritt 3 – Installieren

Es gibt zwei Wege. **Weg B ist der Hauptweg**, weil er immer funktioniert, auch wenn die ISO zu groß wird.

### Weg B (empfohlen): Bazzite installieren und auf ROAT OS umschalten

1. Auf `https://bazzite.gg` → Download: **Desktop**, Grafik **NVIDIA (RTX 20 / GTX 16 und neuer)**,
   Desktop **KDE Plasma** wählen und die ISO laden.
2. ISO mit **Rufus** (`https://rufus.ie`) auf den USB-Stick schreiben: Partitionsschema **GPT**,
   Zielsystem **UEFI**; fragt Rufus nach dem Modus, **DD-Image** wählen.
3. PC vom Stick starten (Gigabyte: beim Start **F12** → USB-Stick mit „UEFI:“ davor).
4. Im Installer:
   * Sprache **Deutsch**, Tastatur **Deutsch**, Zeitzone **Europe/Berlin**.
   * **Installationsziel**: **nur die Kingston-NVMe (1 TB)** anhaken. SanDisk, HGST und die neue Spiele-SSD
     **nicht** anhaken. Speicherkonfiguration **Automatisch** – der Installer nutzt den freien Bereich und
     lässt Windows unangetastet. **Niemals „Speicherplatz freigeben/alles löschen“ wählen.**
   * Verschlüsselung: aus lassen (optional möglich, dann wird bei jedem Start ein Passwort abgefragt).
   * **Benutzer** anlegen (Name z. B. `robert`, Passwort selbst wählen und eingeben – nirgends notieren,
     wo es andere sehen), „Administrator“ anhaken.
   * **Installation starten**, am Ende **Neustart**, Stick abziehen.
5. Secure Boot bestätigen (siehe Schritt 4), dann in Bazzite anmelden. Den Bazzite-Begrüßungsassistenten
   einfach schließen.
6. **Konsole** öffnen (Startmenü → „Konsole“) und eingeben:

   ```
   sudo bootc switch ghcr.io/3023597/roat-os-nvidia:latest
   ```

   Passwort eingeben. Der Download dauert je nach Leitung 10–30 Minuten. Danach:

   ```
   systemctl reboot
   ```

7. Nach dem Neustart läuft ROAT OS. Beim ersten Start stellt sich das System **selbst auf signierte
   Updates um** (ab dem nächsten Neustart prüft es jede Signatur). Prüfen kannst du das mit
   `bootc status` – unter „Image“ steht dann `ghcr.io/3023597/roat-os-nvidia:latest` mit Signaturprüfung.

### Weg A: eigene ROAT-OS-ISO

1. GitHub → **Actions** → links **ROAT-OS-ISO bauen** → **Run workflow** → Variante `roat-os-nvidia` →
   **Run workflow**. Dauer etwa 30–60 Minuten.
2. Im fertigen Lauf unten unter **Artifacts** `roat-os-nvidia-iso` herunterladen (Anmeldung bei GitHub nötig,
   7 Tage verfügbar) und die .zip entpacken.
3. Weiter wie bei Weg B, Punkte 2–5. Das Umschalten (Punkt 6) entfällt – die ISO installiert direkt ROAT OS
   und merkt den Secure-Boot-Schlüssel automatisch vor.

> **Stand Dezember 2026:** Der ISO-Bau scheitert noch am Werkzeug selbst – `bootc-image-builder` kennt für
> Bazzite-basierte Images keine Installer-Definition (Meldung „requested repository not found: for distribution
> bazzite-45“). Der Workflow bleibt im Repository und funktioniert, sobald das Werkzeug Bazzite unterstützt.
> Bis dahin: **Weg B**.

---

## Schritt 4 – Secure Boot: Schlüssel bestätigen (einmalig)

Beim ersten Neustart nach der Installation erscheint ein **blauer Bildschirm „Perform MOK management“**:

1. **Enroll MOK** → **Continue** → **Yes**
2. Passwort: **`universalblue`** (die Tastatur ist hier englisch: das `y` liegt auf der `z`-Taste)
3. **Reboot**

Damit vertraut der PC dem Kernel und dem Nvidia-Treiber von Universal Blue. Verpasst? In der Konsole
`ujust enroll-secure-boot-key` eingeben und neu starten.

---

## Schritt 5 – Erster Start mit dem Profil „Roberts PC“

1. Profil-Datei `ROAT-Profil-Roberts-PC.zip` auf einen USB-Stick legen (nicht entpacken) und einstecken.
2. Nach der Anmeldung startet die **ROAT-Einrichtung** von selbst. Frage „Profil laden?“ → **Ja** →
   die .zip auswählen. Die Zusammenfassung zeigt, was eingerichtet wird.
3. Unterwegs fragt der Assistent:
   * **Zugangsdaten für die Netzlaufwerke** (Benutzer und Passwort des Servers) – werden nur auf diesem PC in
     einer geschützten Datei gespeichert.
   * **Spiele-Laufwerk**: die neue SSD auswählen. Ist sie leer, wird sie nach ausdrücklicher Bestätigung
     (Eingabe `FORMATIEREN`) als `ROAT-SPIELE` eingerichtet. Steam, Heroic und Lutris bekommen sie als
     Standard-Bibliothek.
   * **PIN** für Anmeldung und Sperrbildschirm (mindestens 4 Ziffern). Das Passwort funktioniert weiterhin.
4. **Anwenden** – das Protokoll zeigt jeden Schritt grün oder rot. Rote Schritte kannst du später einzeln
   wiederholen: Startmenü → **ROAT Software** → **ROAT-Einrichtung**.
5. Einmal abmelden und wieder anmelden (oder neu starten), damit Monitore, Bootmenü und Netzlaufwerke
   vollständig greifen.

Ohne Profil („Nein“): Monitore bestätigen, Netzlaufwerke optional eintragen, Spiele-Laufwerk wählen –
das Heimnetz für die Firewall übernimmt ROAT OS automatisch aus dem aktuellen Netzwerk. Am Ende kann der
Assistent alles als neue Profil-Datei speichern.

---

## Schritt 6 – Bootmenü

Das Profil stellt ein: Standard **ROAT OS**, Wartezeit **5 Sekunden**, „Windows Boot Manager“ als zweiter
Eintrag. Ändern: ROAT-Einrichtung → Extras → Bootmenü.
Fehlt Windows im Menü: einmalig beim Start **F12** und „Windows Boot Manager“ wählen und in ROAT OS in der
Konsole `ujust regenerate-grub` ausführen.

---

## Schritt 7 – Spiele

* **Steam, Heroic, Lutris** starten erst, wenn du sie öffnest. Beim ersten Start fragt die Firewall
  (OpenSnitch), ob das Programm ins Internet darf → **Erlauben**, Dauer **Immer**.
* **Spiele von S: und O: übernehmen**: Startmenü → ROAT Software → **Spiele-Import**. Spiele anhaken →
  sie werden auf die Linux-SSD kopiert; Steam prüft danach nur die Dateien, statt neu herunterzuladen.
* **Leistungsanzeige** statt MSI Afterburner/RTSS: MangoHud, im Spiel mit **Umschalt rechts + F12**
  ein- und ausblenden.
* Welche Spiele laufen: siehe `Spiele-Kompatibilitaetsliste.md`. EA SPORTS FC, Game Pass und Flight Simulator
  (Microsoft-Store-Version) bleiben unter Windows.

---

## Alltag

* **Updates**: einmal pro Woche (Sonntag 11 Uhr oder beim nächsten Einschalten) – System, Programme
  und Virensignaturen. Ein Systemupdate wird erst **nach dem nächsten Neustart** aktiv.
* **Zurück zur Vorversion**: Im Bootmenü steht die vorherige Version als zweiter ROAT-Eintrag. Dauerhaft:
  `sudo bootc rollback` und neu starten.
* **Programme nachinstallieren**: Startmenü → **Programme installieren** (Flathub). Nichts per
  `rpm-ostree install` hinzufügen – alles Feste gehört ins Image (Repository).
* **ROAT Defender**: Startmenü → ROAT Software → ROAT Defender. Downloads werden sofort geprüft,
  einmal pro Woche der persönliche Ordner. Funde landen in der Quarantäne.
* **Internet**: Ab Werk geht nichts ins Netz außer Updates, Virensignaturen und Uhrzeit. Jedes Programm
  fragt beim ersten Mal; Entscheidungen lassen sich im OpenSnitch-Fenster (Symbol im Systembereich) ändern.
* **Brave Sync, Konten, Passwörter**: nur selbst im jeweiligen Programm eingeben.

## Wenn ein Bau fehlschlägt

GitHub schickt dir eine E-Mail („Run failed“). Im Reiter **Actions** zeigt der rote Lauf, welcher Schritt
gescheitert ist. Dein PC merkt davon nichts: Er bekommt einfach kein neues Update, bis wieder ein Bau
erfolgreich war. Meist ist es ein vorübergehendes Problem bei Bazzite oder Fedora – der nächste
wöchentliche Bau (samstags) oder ein manuelles **Run workflow** behebt es.

## ROAT OS wieder entfernen

Windows starten → Datenträgerverwaltung → die ROAT-Partitionen auf der NVMe löschen und C: erweitern.
Den Booteintrag entfernt `bcdedit /enum firmware` bzw. das BIOS-Bootmenü. Windows selbst bleibt unberührt.
