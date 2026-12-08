"""ROAT-Einrichtungsassistent (erster Start, jederzeit über das Startmenü erneut aufrufbar).

Ablauf:  Willkommen → „Profil laden?“
  Ja   → Profil wählen → PIN → Server-Zugangsdaten → Anwenden
  Nein → Monitore → Netzlaufwerke (optional) → Spiele-Laufwerk → PIN → Anwenden → als Profil speichern
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon, QIntValidator
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPushButton, QSpinBox, QStackedWidget, QTableWidget, QVBoxLayout,
                               QWidget)

from roat_einrichtung import profil as PR
from roat_einrichtung import schritte as S

STIL = """
QWidget { font-family: Selawik, "Segoe UI", sans-serif; font-size: 11pt; }
QLabel#Titel { font-size: 20pt; font-weight: 600; }
QLabel#Unter { color: palette(placeholder-text); }
QPushButton#Haupt { padding: 8px 22px; font-weight: 600; }
QFrame#Karte { border: 1px solid palette(mid); border-radius: 8px; padding: 6px; }
"""


def titel(text: str, unter: str = "") -> QWidget:
    w = QWidget()
    z = QVBoxLayout(w)
    z.setContentsMargins(0, 0, 0, 8)
    t = QLabel(text)
    t.setObjectName("Titel")
    z.addWidget(t)
    if unter:
        u = QLabel(unter)
        u.setObjectName("Unter")
        u.setWordWrap(True)
        z.addWidget(u)
    return w


class Seite(QWidget):
    def __init__(self, ueberschrift: str, unter: str = "") -> None:
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(36, 28, 36, 12)
        self.lay.addWidget(titel(ueberschrift, unter))

    def gueltig(self) -> str | None:
        """None = weiter möglich, sonst Hinweistext."""
        return None


class Arbeiter(QObject):
    zeile = Signal(bool, str)
    fertig = Signal()

    def __init__(self, schritte: list) -> None:
        super().__init__()
        self.schritte = schritte

    def lauf(self) -> None:
        for name, funktion in self.schritte:
            try:
                ok, text = funktion()
            except Exception as e:  # noqa: BLE001 – ein Schritt darf die anderen nicht stoppen
                ok, text = False, f"{name}: {type(e).__name__}: {e}"
            self.zeile.emit(ok, text)
        self.fertig.emit()


class Assistent(QMainWindow):
    def __init__(self, startseite: str = "") -> None:
        super().__init__()
        self.setWindowTitle("ROAT OS einrichten")
        self.setWindowIcon(QIcon.fromTheme("roat-einrichtung"))
        self.resize(980, 720)
        self.profil: PR.Profil | None = None
        self.mit_profil = False
        self.stapel = QStackedWidget()
        mitte = QWidget()
        z = QVBoxLayout(mitte)
        z.setContentsMargins(0, 0, 0, 0)
        z.addWidget(self.stapel, 1)
        leiste = QFrame()
        lz = QHBoxLayout(leiste)
        lz.setContentsMargins(36, 10, 36, 18)
        self.zurueck = QPushButton("Zurück")
        self.weiter = QPushButton("Weiter")
        self.weiter.setObjectName("Haupt")
        self.zurueck.clicked.connect(self._zurueck)
        self.weiter.clicked.connect(self._weiter)
        lz.addWidget(QLabel("ROAT OS"))
        lz.addStretch(1)
        lz.addWidget(self.zurueck)
        lz.addWidget(self.weiter)
        z.addWidget(leiste)
        self.setCentralWidget(mitte)

        self.s_willkommen = self._seite_willkommen()
        self.s_profil = self._seite_profil()
        self.s_monitore = self._seite_monitore()
        self.s_netz = self._seite_netz()
        self.s_spiele = self._seite_spiele()
        self.s_pin = self._seite_pin()
        self.s_zugang = self._seite_zugang()
        self.s_extras = self._seite_extras()
        self.s_anwenden = self._seite_anwenden()
        for s in (self.s_willkommen, self.s_profil, self.s_monitore, self.s_netz, self.s_spiele, self.s_pin,
                  self.s_zugang, self.s_extras, self.s_anwenden):
            self.stapel.addWidget(s)
        self.verlauf: list[QWidget] = []
        if startseite == "pin":
            self._zeige(self.s_pin)
            self.nur_pin = True
        else:
            self.nur_pin = False
            self._zeige(self.s_willkommen)

    # ── Seiten ──────────────────────────────────────────────────────────────
    def _seite_willkommen(self) -> Seite:
        s = Seite("Willkommen bei ROAT OS", "In wenigen Schritten richtest du deinen PC ein. Alles lässt sich später "
                                            "über Startmenü → ROAT Software → ROAT-Einrichtung erneut aufrufen.")
        frage = QLabel("Profil laden?")
        frage.setObjectName("Titel")
        s.lay.addSpacing(30)
        s.lay.addWidget(frage)
        erklaer = QLabel("Ein Profil ist eine kleine Datei mit deinen Einstellungen (Monitore, Sound, Drucker, "
                         "Netzlaufwerke, Spiele-Laufwerke, Hintergrund). Sie liegt z. B. auf einem USB-Stick oder "
                         "einem Netzlaufwerk.")
        erklaer.setWordWrap(True)
        s.lay.addWidget(erklaer)
        z = QHBoxLayout()
        ja = QPushButton("Ja – Profil-Datei auswählen")
        nein = QPushButton("Nein – kurz durchklicken")
        for k in (ja, nein):
            k.setObjectName("Haupt")
            k.setMinimumHeight(54)
            z.addWidget(k)
        ja.clicked.connect(lambda: self._entscheidung(True))
        nein.clicked.connect(lambda: self._entscheidung(False))
        s.lay.addLayout(z)
        s.lay.addStretch(1)
        return s

    def _seite_profil(self) -> Seite:
        s = Seite("Profil auswählen", "Wähle die Datei „ROAT-Profil-….zip“ (oder eine profil.json).")
        z = QHBoxLayout()
        self.profil_pfad = QLineEdit()
        self.profil_pfad.setReadOnly(True)
        waehlen = QPushButton("Datei wählen …")
        waehlen.clicked.connect(self._profil_waehlen)
        z.addWidget(self.profil_pfad, 1)
        z.addWidget(waehlen)
        s.lay.addLayout(z)
        self.profil_inhalt = QListWidget()
        s.lay.addWidget(QLabel("Inhalt des Profils:"))
        s.lay.addWidget(self.profil_inhalt, 1)
        s.gueltig = lambda: None if self.profil else "Bitte zuerst eine Profil-Datei auswählen."
        return s

    def _seite_monitore(self) -> Seite:
        s = Seite("Monitore", "ROAT OS hat deine Bildschirme erkannt und nutzt jeweils die beste Auflösung und "
                              "Bildwiederholrate. Die Skalierung richtet sich nach der Pixeldichte "
                              "(z. B. 100 % bei Full HD, 115–150 % bei 4K).")
        self.mon_liste = QListWidget()
        s.lay.addWidget(self.mon_liste, 1)
        anpassen = QPushButton("Anordnung, Skalierung oder Drehung anpassen …")
        anpassen.clicked.connect(lambda: subprocess.Popen(["kcmshell6", "kcm_kscreen"]))
        s.lay.addWidget(anpassen, 0, Qt.AlignmentFlag.AlignLeft)
        return s

    def _seite_netz(self) -> Seite:
        s = Seite("Netzlaufwerke (optional)", "Freigaben eines anderen PCs oder NAS im Heimnetz. Sie erscheinen im "
                                              "Dateimanager mit dem Namen, den du hier vergibst. Leer lassen = überspringen.")
        f = QFormLayout()
        self.server = QLineEdit()
        self.server.setPlaceholderText("Name oder Adresse des Servers, z. B. NAS")
        f.addRow("Server:", self.server)
        s.lay.addLayout(f)
        self.freigaben = QTableWidget(6, 2)
        self.freigaben.setHorizontalHeaderLabels(["Name im Dateimanager", "Freigabe auf dem Server"])
        self.freigaben.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        s.lay.addWidget(self.freigaben, 1)
        hinweis = QLabel("Das Heimnetz wird für die Firewall automatisch aus dem aktuellen Netzwerk übernommen.")
        hinweis.setObjectName("Unter")
        s.lay.addWidget(hinweis)
        return s

    def _seite_spiele(self) -> Seite:
        s = Seite("Laufwerk für Linux-Spiele", "Steam, Heroic und Lutris installieren Spiele dorthin. Am besten eine "
                                              "eigene SSD (ext4). Windows-Laufwerke werden nicht verändert.")
        self.spiele_wahl = QComboBox()
        s.lay.addWidget(self.spiele_wahl)
        neu_laden = QPushButton("Liste aktualisieren")
        neu_laden.clicked.connect(self._spiele_laden)
        s.lay.addWidget(neu_laden, 0, Qt.AlignmentFlag.AlignLeft)
        self.spiele_hinweis = QLabel("")
        self.spiele_hinweis.setWordWrap(True)
        s.lay.addWidget(self.spiele_hinweis)
        s.lay.addStretch(1)
        self.spiele_wahl.currentIndexChanged.connect(self._spiele_hinweis)
        return s

    def _seite_pin(self) -> Seite:
        s = Seite("Anmelde-PIN", "Statt des Passworts meldest du dich mit einer PIN aus 4 bis 12 Ziffern an – auch am "
                                 "Sperrbildschirm. Für Systemänderungen bleibt dein Passwort nötig.")
        f = QFormLayout()
        self.pin1, self.pin2 = QLineEdit(), QLineEdit()
        for p in (self.pin1, self.pin2):
            p.setEchoMode(QLineEdit.EchoMode.Password)
            p.setValidator(QIntValidator(0, 2_000_000_000))
            p.setMaxLength(12)
        f.addRow("PIN:", self.pin1)
        f.addRow("Wiederholen:", self.pin2)
        s.lay.addLayout(f)
        self.pin_status = QLabel("")
        self.pin_status.setObjectName("Unter")
        s.lay.addWidget(self.pin_status)
        self.pin_ueberspringen = QCheckBox("Keine PIN – weiter nur mit Passwort anmelden")
        s.lay.addWidget(self.pin_ueberspringen)
        s.lay.addStretch(1)

        def gueltig():
            if self.pin_ueberspringen.isChecked() or (S.pin_vorhanden() and not self.pin1.text()):
                return None
            a, b = self.pin1.text(), self.pin2.text()
            if not (a.isdigit() and 4 <= len(a) <= 12):
                return "Die PIN muss aus 4 bis 12 Ziffern bestehen."
            if a != b:
                return "Die beiden PINs stimmen nicht überein."
            return None
        s.gueltig = gueltig
        return s

    def _seite_zugang(self) -> Seite:
        s = Seite("Zugangsdaten für die Netzlaufwerke", "Die Daten werden nur auf diesem PC in einer geschützten Datei "
                                                        "gespeichert (nur für das System lesbar).")
        f = QFormLayout()
        self.zg_benutzer, self.zg_passwort = QLineEdit(), QLineEdit()
        self.zg_passwort.setEchoMode(QLineEdit.EchoMode.Password)
        self.zg_benutzer.setPlaceholderText("Benutzername auf dem Server")
        f.addRow("Benutzer:", self.zg_benutzer)
        f.addRow("Passwort:", self.zg_passwort)
        s.lay.addLayout(f)
        self.zg_hinweis = QLabel("Leer lassen, wenn die Zugangsdaten schon gespeichert sind.")
        self.zg_hinweis.setObjectName("Unter")
        s.lay.addWidget(self.zg_hinweis)
        s.lay.addStretch(1)
        return s

    def _seite_extras(self) -> Seite:
        s = Seite("Fast fertig", "Noch ein paar Kleinigkeiten.")
        f = QFormLayout()
        self.ex_boot = QCheckBox("Bootmenü einrichten (Auswahl ROAT OS / Windows 10)")
        self.ex_boot.setChecked(True)
        self.ex_boot_standard = QComboBox()
        self.ex_boot_standard.addItems(["ROAT OS", "Windows 10"])
        self.ex_boot_zeit = QSpinBox()
        self.ex_boot_zeit.setRange(1, 30)
        self.ex_boot_zeit.setValue(5)
        self.ex_boot_zeit.setSuffix(" Sekunden")
        f.addRow(self.ex_boot)
        f.addRow("Startet automatisch:", self.ex_boot_standard)
        f.addRow("Wartezeit:", self.ex_boot_zeit)
        self.ex_winamp = QLineEdit()
        self.ex_winamp.setPlaceholderText("optional: Winamp-Installer (winamp281_full.exe)")
        wa = QPushButton("…")
        wa.clicked.connect(lambda: self.ex_winamp.setText(
            QFileDialog.getOpenFileName(self, "Winamp-Installer", str(Path.home()), "Programme (*.exe)")[0]))
        z = QHBoxLayout()
        z.addWidget(self.ex_winamp, 1)
        z.addWidget(wa)
        f.addRow("Winamp:", z)
        s.lay.addLayout(f)
        akz = QLabel("Akzentfarbe: dunkles Grau #4A5459 – aus deinem Windows übernommen.")
        s.lay.addWidget(akz)
        farbe_z = QHBoxLayout()
        self.ex_farbe = QLineEdit("#4A5459")
        self.ex_farbe.setMaximumWidth(120)
        muster = QLabel()
        muster.setFixedSize(60, 28)
        muster.setStyleSheet("background:#4A5459; border-radius:4px;")
        self.ex_farbe.textChanged.connect(lambda t: muster.setStyleSheet(f"background:{t}; border-radius:4px;"))
        farbe_z.addWidget(self.ex_farbe)
        farbe_z.addWidget(muster)
        farbe_z.addStretch(1)
        s.lay.addLayout(farbe_z)
        brave = QLabel("Brave-Sync mit deinem Windows-Brave: Brave öffnen → Einstellungen → Sync → „Ich habe einen "
                       "Synchronisierungscode“ und den Code eingeben (er steht nie in einer ROAT-Datei).")
        brave.setWordWrap(True)
        brave.setObjectName("Unter")
        s.lay.addWidget(brave)
        s.lay.addStretch(1)
        return s

    def _seite_anwenden(self) -> Seite:
        s = Seite("Einrichten", "Die Schritte laufen nacheinander. Bei Systemänderungen fragt ROAT OS einmal nach deinem "
                                "Passwort.")
        self.protokoll = QListWidget()
        s.lay.addWidget(self.protokoll, 1)
        self.speichern_knopf = QPushButton("Diese Einstellungen als Profil-Datei speichern …")
        self.speichern_knopf.clicked.connect(self._als_profil_speichern)
        self.speichern_knopf.hide()
        s.lay.addWidget(self.speichern_knopf, 0, Qt.AlignmentFlag.AlignLeft)
        return s

    # ── Navigation ──────────────────────────────────────────────────────────
    def _reihenfolge(self) -> list[QWidget]:
        if self.nur_pin:
            return [self.s_pin, self.s_anwenden]
        if self.mit_profil:
            r = [self.s_willkommen, self.s_profil, self.s_pin]
            if self.profil and (self.profil.daten.get("netzlaufwerke") or {}).get("freigaben"):
                r.append(self.s_zugang)
            return r + [self.s_extras, self.s_anwenden]
        r = [self.s_willkommen, self.s_monitore, self.s_netz, self.s_spiele, self.s_pin]
        if self.server.text().strip():
            r.append(self.s_zugang)
        return r + [self.s_extras, self.s_anwenden]

    def _zeige(self, seite: QWidget) -> None:
        self.stapel.setCurrentWidget(seite)
        r = self._reihenfolge()
        self.zurueck.setVisible(seite not in (self.s_willkommen, self.s_anwenden) and not (self.nur_pin and seite is self.s_pin))
        self.weiter.setVisible(seite is not self.s_willkommen)
        self.weiter.setText("Einrichten" if r.index(seite) == len(r) - 2 else
                            ("Schließen" if seite is self.s_anwenden else "Weiter"))
        if seite is self.s_monitore:
            self._monitore_laden()
        if seite is self.s_spiele:
            self._spiele_laden()
        if seite is self.s_pin:
            self.pin_status.setText("Es ist bereits eine PIN eingerichtet – leer lassen, um sie zu behalten."
                                    if S.pin_vorhanden() else "")
        if seite is self.s_zugang and self.profil:
            nl = self.profil.daten.get("netzlaufwerke") or {}
            self.zg_hinweis.setText(f"Server „{nl.get('server')}“. Leer lassen, wenn die Zugangsdaten schon gespeichert sind.")
        if seite is self.s_extras and self.profil:
            b = self.profil.daten.get("bootmenue") or {}
            self.ex_boot_standard.setCurrentIndex(1 if b.get("standard") == "windows" else 0)
            self.ex_boot_zeit.setValue(int(b.get("wartezeit", 5)))
            self.ex_farbe.setText(self.profil.daten.get("akzent", "#4A5459"))
            if self.profil.datei("winamp"):
                self.ex_winamp.setText(str(self.profil.datei("winamp")))

    def _entscheidung(self, ja: bool) -> None:
        self.mit_profil = ja
        self._zeige(self.s_profil if ja else self.s_monitore)

    def _weiter(self) -> None:
        seite = self.stapel.currentWidget()
        if seite is self.s_anwenden:
            if not getattr(self, "_laeuft", False):
                self.close()
            return
        fehler = seite.gueltig() if isinstance(seite, Seite) else None
        if fehler:
            QMessageBox.information(self, "Hinweis", fehler)
            return
        r = self._reihenfolge()
        nxt = r[r.index(seite) + 1]
        self._zeige(nxt)
        if nxt is self.s_anwenden:
            self._anwenden()

    def _zurueck(self) -> None:
        r = self._reihenfolge()
        i = r.index(self.stapel.currentWidget())
        if i > 0:
            self._zeige(r[i - 1])

    # ── Daten laden ─────────────────────────────────────────────────────────
    def _profil_waehlen(self) -> None:
        pfad, _ = QFileDialog.getOpenFileName(self, "Profil-Datei wählen", str(Path.home()),
                                              "ROAT-Profil (*.zip profil.json)")
        if not pfad:
            return
        try:
            if self.profil:
                self.profil.schliessen()
            self.profil = PR.laden(pfad)
        except (PR.ProfilFehler, ValueError, OSError) as e:
            self.profil = None
            QMessageBox.warning(self, "Profil nicht lesbar", str(e))
            return
        self.profil_pfad.setText(pfad)
        self.profil_inhalt.clear()
        self.profil_inhalt.addItem(f"Profil: {self.profil.name}")
        for z in self.profil.zusammenfassung():
            self.profil_inhalt.addItem("• " + z)

    def _monitore_laden(self) -> None:
        self.mon_liste.clear()
        for m in S.monitore_erkennen():
            self.mon_liste.addItem(f"{m['name'] or 'Unbekannter Bildschirm'}  –  Anschluss {m['anschluss']}")
        if not self.mon_liste.count():
            self.mon_liste.addItem("Keine Angaben verfügbar – die Anzeige-Einstellungen zeigen alle Bildschirme.")

    def _spiele_laden(self) -> None:
        self.spiele_wahl.clear()
        self.spiele_wahl.addItem("Später festlegen", None)
        for k in S.spiele_kandidaten():
            self.spiele_wahl.addItem(k["text"], k)
        if self.spiele_wahl.count() > 1:
            self.spiele_wahl.setCurrentIndex(1)

    def _spiele_hinweis(self) -> None:
        k = self.spiele_wahl.currentData()
        self.spiele_hinweis.setText("⚠ Diese Platte wird formatiert (ext4, Name „ROAT-SPIELE“). Alles darauf geht verloren."
                                    if k and k.get("art") == "leer" else "")

    # ── Anwenden ────────────────────────────────────────────────────────────
    def _plan(self) -> list:
        plan = []
        pin = self.pin1.text()
        if pin and not self.pin_ueberspringen.isChecked():
            plan.append(("PIN", lambda: S.pin_setzen(pin)))
        if self.nur_pin:
            return plan
        d = self.profil.daten if (self.mit_profil and self.profil) else {}
        if d.get("monitore"):
            plan.append(("Monitore", lambda: S.monitore_anwenden(d["monitore"])))
        if (d.get("sound") or {}).get("standard"):
            plan.append(("Sound", lambda: S.standard_ausgabe(d["sound"]["standard"])))
        if d.get("drucker"):
            plan.append(("Drucker", lambda: S.drucker_einrichten(d["drucker"]["suche"],
                                                                 d["drucker"].get("name", "Drucker"))))
        netz = d.get("netz") or {}
        plan.append(("Heimnetz", lambda: self._helfer_text({"aktion": "heimnetz", "netze": netz.get("heimnetz", [])})))
        if netz.get("dns"):
            plan.append(("DNS", lambda: self._helfer_text({"aktion": "dns", "server": netz["dns"]})))
        nl = d.get("netzlaufwerke") or {}
        if not d and self.server.text().strip():
            freigaben = []
            for r in range(self.freigaben.rowCount()):
                name, fg = self.freigaben.item(r, 0), self.freigaben.item(r, 1)
                if name and fg and name.text().strip() and fg.text().strip():
                    freigaben.append({"name": name.text().strip(), "freigabe": fg.text().strip()})
            nl = {"server": self.server.text().strip(), "freigaben": freigaben}
            self._netz_neu = nl
        if nl.get("freigaben"):
            ben, pw = self.zg_benutzer.text().strip(), self.zg_passwort.text()
            plan.append(("Netzlaufwerke", lambda: S.netzlaufwerke(nl["server"], nl["freigaben"], ben, pw)))
        for lw in d.get("laufwerke") or []:
            plan.append((lw.get("anzeigename", "Laufwerk"), lambda lw=lw: self._windows_laufwerk(lw)))
        plan.append(("Spiele-Laufwerk", lambda: self._spiele_laufwerk(d.get("spiele_ssd"))))
        if self.profil and self.profil.datei("hintergrund"):
            plan.append(("Hintergrund", lambda: S.hintergrund(self.profil.datei("hintergrund"))))
        farbe = self.ex_farbe.text().strip()
        if farbe:
            plan.append(("Akzentfarbe", lambda: S.akzentfarbe(farbe)))
        winamp = self.ex_winamp.text().strip()
        if winamp and Path(winamp).is_file():
            plan.append(("Winamp", lambda: S.winamp_installieren(Path(winamp))))
        if self.ex_boot.isChecked():
            std = "windows" if self.ex_boot_standard.currentIndex() == 1 else "roat"
            plan.append(("Bootmenü", lambda: self._helfer_text({"aktion": "bootmenue", "standard": std,
                                                                "wartezeit": self.ex_boot_zeit.value()})))
        return plan

    @staticmethod
    def _helfer_text(auftrag: dict):
        ok, antwort = S.helfer(auftrag)
        return ok, "; ".join(antwort.get("meldungen", [])) or auftrag["aktion"]

    def _windows_laufwerk(self, lw: dict):
        d = S.laufwerk_nach_bezeichnung(lw.get("bezeichnung", ""))
        if not d:
            return False, f"{lw.get('anzeigename')}: Laufwerk „{lw.get('bezeichnung')}“ nicht gefunden."
        ok, text, pfad = S.laufwerk_einbinden(d["uuid"], lw.get("name", "Laufwerk"))
        if ok:
            S.orte_hinzufuegen([(lw.get("anzeigename", lw.get("name")), pfad, "drive-harddisk")])
        return ok, text

    def _spiele_laufwerk(self, vorgabe: dict | None):
        k = None
        if vorgabe:
            d = S.laufwerk_nach_bezeichnung(vorgabe.get("bezeichnung", "ROAT-SPIELE"))
            if d:
                k = {"art": "partition", "uuid": d["uuid"], "label": d.get("label")}
        if k is None:
            k = self.spiele_wahl.currentData()
        if not k:
            return True, "Spiele-Laufwerk: später festlegen (ROAT-Einrichtung erneut starten)."
        if k["art"] == "leer":
            ok, antwort = S.helfer({"aktion": "laufwerk-formatieren", "geraet": k["geraet"], "bezeichnung": "ROAT-SPIELE",
                                    "bestaetigung": "FORMATIEREN"})
            if not ok:
                return False, "; ".join(antwort.get("meldungen", []))
            k = {"art": "partition", "uuid": antwort["uuid"]}
        ok, text, pfad = S.laufwerk_einbinden(k["uuid"], "Spiele", besitzer=True)
        if not ok:
            return False, text
        ordner = Path(pfad)
        S.orte_hinzufuegen([("Linux-Spiele", str(ordner), "folder-games")])
        ok1, t1 = S.steam_bibliothek_eintragen(ordner / "SteamLibrary")
        ok2, t2 = S.heroic_lutris_pfad(ordner)
        return ok1 and ok2, f"{text} · {t1} · {t2}"

    def _anwenden(self) -> None:
        if not self.nur_pin and self.spiele_wahl.currentData() and self.spiele_wahl.currentData().get("art") == "leer" \
                and not self.mit_profil:
            if QMessageBox.warning(self, "Formatieren bestätigen",
                                   f"{self.spiele_wahl.currentText()}\n\nDiese Platte wird gelöscht und neu formatiert. "
                                   "Fortfahren?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                   ) != QMessageBox.StandardButton.Yes:
                self._zeige(self.s_spiele)
                return
        self._laeuft = True
        self.weiter.setEnabled(False)
        self.protokoll.clear()
        plan = self._plan()
        self.faden = QThread(self)
        self.arbeiter = Arbeiter(plan)
        self.arbeiter.moveToThread(self.faden)
        self.faden.started.connect(self.arbeiter.lauf)
        self.arbeiter.zeile.connect(lambda ok, t: self.protokoll.addItem(QListWidgetItem(("✔  " if ok else "✖  ") + t)))
        self.arbeiter.fertig.connect(self._fertig)
        self.faden.start()

    def _fertig(self) -> None:
        self.faden.quit()
        self._laeuft = False
        self.weiter.setEnabled(True)
        self.weiter.setText("Schließen")
        if not self.nur_pin:
            S.fertig_markieren()
        if not self.mit_profil and not self.nur_pin:
            self.speichern_knopf.show()
        self.protokoll.addItem("Fertig. Einige Einstellungen (Monitore, Sound) greifen sofort, Netzlaufwerke beim "
                               "ersten Öffnen.")

    def _als_profil_speichern(self) -> None:
        pfad, _ = QFileDialog.getSaveFileName(self, "Profil speichern", str(Path.home() / "ROAT-Profil-Mein-PC.zip"),
                                              "ROAT-Profil (*.zip)")
        if not pfad:
            return
        daten = {"name": Path(pfad).stem.replace("ROAT-Profil-", ""), "monitore": [], "netz": {"heimnetz": []}}
        if getattr(self, "_netz_neu", None) and self._netz_neu.get("freigaben"):
            daten["netzlaufwerke"] = self._netz_neu
        daten["bootmenue"] = {"standard": "windows" if self.ex_boot_standard.currentIndex() == 1 else "roat",
                              "wartezeit": self.ex_boot_zeit.value()}
        daten["akzent"] = self.ex_farbe.text().strip() or "#4A5459"
        try:
            ziel = PR.speichern(daten, pfad)
            QMessageBox.information(self, "Gespeichert", f"Profil gespeichert:\n{ziel}\n\nKeine Passwörter oder PINs enthalten.")
        except (PR.ProfilFehler, OSError, ValueError) as e:
            QMessageBox.warning(self, "Nicht gespeichert", str(e))


def main() -> int:
    args = sys.argv[1:]
    if "--erststart" in args:
        S.benutzer_vorgaben()
        if S.ist_fertig():
            return 0
    app = QApplication(sys.argv)
    app.setApplicationName("ROAT-Einrichtung")
    app.setDesktopFileName("roat-einrichtung")
    app.setFont(QFont("Selawik", 10))
    app.setStyleSheet(STIL)
    start = args[args.index("--seite") + 1] if "--seite" in args and args.index("--seite") + 1 < len(args) else ""
    w = Assistent(start)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
