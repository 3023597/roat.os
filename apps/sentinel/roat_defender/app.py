"""ROAT Defender – Oberfläche (Sentinel für Linux) im Glass-Stil von Sentinel.

Links die Ampeln je Bereich mit Einzelprüfung, rechts Befunde mit Vorschlag und Knopf zum Beheben,
dazu die Reiter Quarantäne und Blockierte Verbindungen. Es wird nichts ohne Bestätigung geändert.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, Property, QObject, QPropertyAnimation, QRectF, Qt, QThread, QTimer,
                            Signal)
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QRadialGradient, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QFrame, QGraphicsDropShadowEffect,
                               QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget)

from roat_defender import pruefungen as P

ASSETS = Path(__file__).resolve().parent / "assets"
VERSION = "2.0.0 (Linux)"
FARBEN = {"grey": "#6b7280", "running": "#6c63ff", "green": "#22c55e", "yellow": "#eab308", "red": "#ef4444"}
TON = {"kritisch": "critical", "warnung": "warning", "info": "info", "ok": "safe"}
TEXT = {"kritisch": "Kritisch", "warnung": "Warnung", "info": "Hinweis", "ok": "In Ordnung"}


def schatten(w: QWidget) -> None:
    e = QGraphicsDropShadowEffect(w)
    e.setBlurRadius(24)
    e.setOffset(0, 4)
    e.setColor(QColor(0, 0, 0, 77))
    w.setGraphicsEffect(e)


def pille(text: str, ton: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("Pill")
    lbl.setProperty("tone", ton)
    return lbl


def neu_polieren(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


class Hintergrund(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Root")
        self._bild = QPixmap(str(ASSETS / "background.png"))
        self._cache = None

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        r = self.rect()
        if self._bild.isNull():
            p.fillRect(r, QColor("#0a0e27"))
            return
        if self._cache is None or self._cache.size() != r.size():
            s = self._bild.scaled(r.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                  Qt.TransformationMode.SmoothTransformation)
            self._cache = s.copy((s.width() - r.width()) // 2, (s.height() - r.height()) // 2, r.width(), r.height())
        p.drawPixmap(0, 0, self._cache)


class Ampel(QWidget):
    """Ampelkreis wie in Sentinel; „running“ pulsiert."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(22, 22)
        self._zustand, self._puls = "grey", 1.0
        self._anim = QPropertyAnimation(self, b"puls", self)
        self._anim.setDuration(900)
        self._anim.setStartValue(0.35)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.setLoopCount(-1)

    def _get(self) -> float:
        return self._puls

    def _set(self, v: float) -> None:
        self._puls = v
        self.update()

    puls = Property(float, _get, _set)

    def setze(self, zustand: str) -> None:
        self._zustand = zustand if zustand in FARBEN else "grey"
        self._anim.start() if self._zustand == "running" else self._anim.stop()
        if self._zustand != "running":
            self._puls = 1.0
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        farbe = QColor(FARBEN[self._zustand])
        if self._zustand != "grey":
            schein = QRadialGradient(11, 11, 11)
            g = QColor(farbe)
            g.setAlpha(int(110 * self._puls))
            schein.setColorAt(0.45, g)
            g.setAlpha(0)
            schein.setColorAt(1.0, g)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(schein)
            p.drawEllipse(QRectF(0, 0, 22, 22))
        koerper = QRadialGradient(9, 8, 10)
        c = QColor(farbe)
        if self._zustand == "running":
            c.setAlphaF(0.5 + 0.5 * self._puls)
        koerper.setColorAt(0.0, c.lighter(150))
        koerper.setColorAt(1.0, c)
        p.setBrush(koerper)
        p.setPen(QColor(255, 255, 255, 60))
        p.drawEllipse(QRectF(3, 3, 16, 16))


class BereichZeile(QFrame):
    geklickt = Signal(str)
    pruefen = Signal(str)

    def __init__(self, schluessel: str, symbol: str, name: str) -> None:
        super().__init__()
        self.schluessel = schluessel
        self.setObjectName("CategoryRow")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        z = QHBoxLayout(self)
        z.setContentsMargins(10, 8, 6, 8)
        sym = QLabel(symbol)
        sym.setObjectName("RowIcon")
        text = QVBoxLayout()
        text.setSpacing(0)
        t = QLabel(name)
        t.setObjectName("RowTitle")
        self.unter = QLabel("noch nicht geprüft")
        self.unter.setObjectName("RowSub")
        text.addWidget(t)
        text.addWidget(self.unter)
        self.ampel = Ampel()
        knopf = QToolButton()
        knopf.setObjectName("RowScanButton")
        knopf.setText("▶")
        knopf.setToolTip(f"Nur „{name}“ prüfen")
        knopf.setFixedSize(28, 28)
        knopf.clicked.connect(lambda: self.pruefen.emit(self.schluessel))
        z.addWidget(sym)
        z.addLayout(text, 1)
        z.addWidget(self.ampel)
        z.addWidget(knopf)

    def mousePressEvent(self, _e) -> None:  # noqa: N802
        self.geklickt.emit(self.schluessel)

    def auswaehlen(self, an: bool) -> None:
        self.setProperty("selected", an)
        neu_polieren(self)

    def ergebnis(self, befunde: list[P.Befund] | None, laeuft: bool = False) -> None:
        if laeuft:
            self.ampel.setze("running")
            self.unter.setText("wird geprüft …")
            return
        self.ampel.setze(P.ampel(befunde))
        if befunde is None:
            return
        k = sum(b.schwere == "kritisch" for b in befunde)
        w = sum(b.schwere == "warnung" for b in befunde)
        self.unter.setText(f"{k} kritisch · {w} Warnung(en)" if k or w else "alles in Ordnung")


class Arbeiter(QObject):
    fertig = Signal(str, list)

    def __init__(self, kategorien: list[str]) -> None:
        super().__init__()
        self.kategorien = kategorien

    def lauf(self) -> None:
        for k in self.kategorien:
            self.fertig.emit(k, P.alle([k])[k])


class Fenster(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ROAT Defender – Sentinel für Linux")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 720)
        self.ergebnisse: dict[str, list[P.Befund] | None] = {k: None for k, _, _ in P.KATEGORIEN}
        self.aktuell = P.KATEGORIEN[0][0]
        self._faeden: list[QThread] = []

        wurzel = Hintergrund()
        self.setCentralWidget(wurzel)
        aussen = QVBoxLayout(wurzel)
        aussen.setContentsMargins(18, 16, 18, 0)
        aussen.setSpacing(12)
        aussen.addWidget(self._kopf())

        koerper = QHBoxLayout()
        koerper.setSpacing(14)
        koerper.addWidget(self._links(), 0)
        koerper.addWidget(self._rechts(), 1)
        aussen.addLayout(koerper, 1)
        aussen.addWidget(self._statuszeile())

        QShortcut(QKeySequence("F5"), self, activated=self.alle_pruefen)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, activated=self.bericht_kopieren)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.bericht_speichern)
        QTimer.singleShot(200, self.alle_pruefen)

    # ── Aufbau ──────────────────────────────────────────────────────────────
    def _kopf(self) -> QFrame:
        f = QFrame()
        f.setObjectName("GlassPanel")
        schatten(f)
        z = QHBoxLayout(f)
        z.setContentsMargins(18, 12, 18, 12)
        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "sentinel_256.png")).scaled(
            44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        titel = QVBoxLayout()
        titel.setSpacing(0)
        t = QLabel("ROAT Defender")
        t.setObjectName("AppTitle")
        u = QLabel("Sentinel für Linux · Virenschutz, Firewall, Privatsphäre, Updates")
        u.setObjectName("AppSubtitle")
        titel.addWidget(t)
        titel.addWidget(u)
        z.addWidget(logo)
        z.addLayout(titel, 1)
        self.zaehler = {s: pille("0", TON[s]) for s in ("kritisch", "warnung", "info")}
        for s, p in self.zaehler.items():
            p.setToolTip(TEXT[s])
            z.addWidget(p)
        return f

    def _links(self) -> QFrame:
        f = QFrame()
        f.setObjectName("GlassPanel")
        f.setFixedWidth(330)
        schatten(f)
        z = QVBoxLayout(f)
        z.setContentsMargins(12, 14, 12, 14)
        z.setSpacing(4)
        k = QLabel("BEREICHE")
        k.setObjectName("SectionTitle")
        z.addWidget(k)
        self.zeilen: dict[str, BereichZeile] = {}
        for schluessel, symbol, name in P.KATEGORIEN:
            zeile = BereichZeile(schluessel, symbol, name)
            zeile.geklickt.connect(self.zeige)
            zeile.pruefen.connect(lambda s: self.starte([s]))
            self.zeilen[schluessel] = zeile
            z.addWidget(zeile)
        z.addSpacing(10)
        self.knopf_alle = QPushButton("Alles prüfen  (F5)")
        self.knopf_alle.setObjectName("PrimaryButton")
        self.knopf_alle.clicked.connect(self.alle_pruefen)
        z.addWidget(self.knopf_alle)
        scan = QPushButton("Ordner auf Viren prüfen …")
        scan.clicked.connect(self.ordner_scannen)
        z.addWidget(scan)
        sig = QPushButton("Virensignaturen aktualisieren")
        sig.clicked.connect(lambda: self.ausfuehren(["pkexec", "systemctl", "start", "roat-freshclam.service"],
                                                    "Virensignaturen aktualisieren"))
        z.addWidget(sig)
        fw = QPushButton("Firewall-Fenster öffnen")
        fw.clicked.connect(lambda: subprocess.Popen(["opensnitch-ui"]))
        z.addWidget(fw)
        z.addStretch(1)
        hinweis = QLabel("Sentinel ändert nichts ohne deine Bestätigung.\nSystemänderungen fragen nach dem Passwort.")
        hinweis.setObjectName("RowSub")
        hinweis.setWordWrap(True)
        z.addWidget(hinweis)
        return f

    def _rechts(self) -> QFrame:
        f = QFrame()
        f.setObjectName("GlassPanel")
        schatten(f)
        z = QVBoxLayout(f)
        z.setContentsMargins(12, 12, 12, 12)
        self.reiter = QTabWidget()
        z.addWidget(self.reiter)

        # Befunde
        seite = QWidget()
        sz = QVBoxLayout(seite)
        teiler = QSplitter(Qt.Orientation.Vertical)
        self.tabelle = self._tabelle(["Schwere", "Befund", "Betrifft"])
        self.tabelle.itemSelectionChanged.connect(self._auswahl)
        teiler.addWidget(self.tabelle)
        detail = QFrame()
        detail.setObjectName("GlassInset")
        dz = QVBoxLayout(detail)
        self.d_titel = QLabel("")
        self.d_titel.setObjectName("DetailTitle")
        self.d_titel.setWordWrap(True)
        self.d_text = QTextEdit()
        self.d_text.setReadOnly(True)
        self.d_text.setFrameShape(QFrame.Shape.NoFrame)
        self.d_text.setStyleSheet("QTextEdit { background: transparent; color: #e8e8f0; font-size: 10pt; }")
        self.d_knopf = QPushButton("")
        self.d_knopf.setObjectName("RunButton")
        self.d_knopf.clicked.connect(self._aktion)
        self.d_knopf.hide()
        dz.addWidget(self.d_titel)
        dz.addWidget(self.d_text, 1)
        dz.addWidget(self.d_knopf, 0, Qt.AlignmentFlag.AlignLeft)
        teiler.addWidget(detail)
        teiler.setSizes([420, 260])
        sz.addWidget(teiler)
        self.reiter.addTab(seite, "Befunde")

        # Quarantäne
        q = QWidget()
        qz = QVBoxLayout(q)
        self.q_tabelle = self._tabelle(["Zeit", "Fund", "Ursprünglicher Ort", "Status"])
        qz.addWidget(self.q_tabelle)
        knoepfe = QHBoxLayout()
        wieder = QPushButton("Wiederherstellen …")
        wieder.clicked.connect(lambda: self._quarantaene("wiederherstellen"))
        weg = QPushButton("Endgültig löschen …")
        weg.setObjectName("DangerButton")
        weg.clicked.connect(lambda: self._quarantaene("loeschen"))
        knoepfe.addWidget(wieder)
        knoepfe.addWidget(weg)
        knoepfe.addStretch(1)
        qz.addLayout(knoepfe)
        self.reiter.addTab(q, "Quarantäne")

        # Blockierte Verbindungen
        bl = QWidget()
        bz = QVBoxLayout(bl)
        self.b_hinweis = QLabel("")
        self.b_hinweis.setObjectName("CardMessage")
        self.b_hinweis.setWordWrap(True)
        bz.addWidget(self.b_hinweis)
        self.b_tabelle = self._tabelle(["Zeit", "Programm", "Ziel", "Port", "Regel"])
        bz.addWidget(self.b_tabelle)
        self.reiter.addTab(bl, "Blockierte Verbindungen")
        self.reiter.currentChanged.connect(lambda _i: self._nebenreiter_laden())
        return f

    def _tabelle(self, spalten: list[str]) -> QTableWidget:
        t = QTableWidget(0, len(spalten))
        t.setHorizontalHeaderLabels(spalten)
        t.verticalHeader().setVisible(False)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        return t

    def _statuszeile(self) -> QFrame:
        f = QFrame()
        f.setObjectName("StatusBar")
        z = QHBoxLayout(f)
        z.setContentsMargins(12, 4, 12, 4)
        self.status = QLabel("Bereit")
        z.addWidget(self.status, 1)
        z.addWidget(QLabel(f"ROAT Defender {VERSION}"))
        return f

    # ── Prüfen ──────────────────────────────────────────────────────────────
    def alle_pruefen(self) -> None:
        self.starte([k for k, _, _ in P.KATEGORIEN])

    def starte(self, kategorien: list[str]) -> None:
        for k in kategorien:
            self.zeilen[k].ergebnis(None, laeuft=True)
        self.knopf_alle.setEnabled(False)
        self.status.setText("Prüfe …")
        faden = QThread(self)
        arbeiter = Arbeiter(kategorien)
        arbeiter.moveToThread(faden)
        faden.started.connect(arbeiter.lauf)
        arbeiter.fertig.connect(self._ergebnis)
        faden.finished.connect(lambda: self._faeden.remove(faden) if faden in self._faeden else None)
        rest = set(kategorien)

        def eins(k, _b):
            rest.discard(k)
            if not rest:
                faden.quit()
                self.knopf_alle.setEnabled(True)
                self.status.setText("Prüfung abgeschlossen")
        arbeiter.fertig.connect(eins)
        faden._arbeiter = arbeiter  # Referenz halten
        self._faeden.append(faden)
        faden.start()

    def _ergebnis(self, k: str, befunde: list) -> None:
        self.ergebnisse[k] = befunde
        self.zeilen[k].ergebnis(befunde)
        alle = [b for v in self.ergebnisse.values() if v for b in v]
        for s, p in self.zaehler.items():
            p.setText(f"{sum(b.schwere == s for b in alle)} {TEXT[s]}")
        if k == self.aktuell:
            self.zeige(k)

    def zeige(self, k: str) -> None:
        self.aktuell = k
        for s, z in self.zeilen.items():
            z.auswaehlen(s == k)
        self.reiter.setCurrentIndex(0)
        befunde = sorted(self.ergebnisse.get(k) or [], key=lambda b: P.SCHWERE_ORDNUNG.get(b.schwere, 9))
        self.tabelle.setRowCount(0)
        for b in befunde:
            r = self.tabelle.rowCount()
            self.tabelle.insertRow(r)
            s = QTableWidgetItem(TEXT.get(b.schwere, b.schwere))
            s.setForeground(QColor({"kritisch": "#fecaca", "warnung": "#fde68a", "info": "#bfdbfe",
                                    "ok": "#bbf7d0"}.get(b.schwere, "#e8e8f0")))
            s.setData(Qt.ItemDataRole.UserRole, b)
            self.tabelle.setItem(r, 0, s)
            self.tabelle.setItem(r, 1, QTableWidgetItem(b.titel))
            self.tabelle.setItem(r, 2, QTableWidgetItem(b.betroffen or b.beschreibung.splitlines()[0][:80]
                                                        if b.beschreibung else b.betroffen))
        if befunde:
            self.tabelle.selectRow(0)
        else:
            self.d_titel.setText("")
            self.d_text.clear()
            self.d_knopf.hide()

    def _gewaehlt(self) -> P.Befund | None:
        zeilen = self.tabelle.selectionModel().selectedRows()
        if not zeilen:
            return None
        return self.tabelle.item(zeilen[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def _auswahl(self) -> None:
        b = self._gewaehlt()
        if not b:
            return
        self.d_titel.setText(f"{TEXT.get(b.schwere)} – {b.titel}")
        html = "<p>" + "<br>".join(x for x in b.beschreibung.splitlines()) + "</p>"
        if b.vorschlag:
            html += f"<p><b>Vorschlag:</b> {b.vorschlag}</p>"
        if b.aktion:
            html += f"<p style='color:#a5a3c9'>Befehl: <code>{' '.join(b.aktion)}</code></p>"
        self.d_text.setHtml(html)
        self.d_knopf.setVisible(bool(b.aktion))
        self.d_knopf.setText(b.aktion_text or "Ausführen")

    def _aktion(self) -> None:
        b = self._gewaehlt()
        if b and b.aktion:
            self.ausfuehren(b.aktion, b.aktion_text or b.titel)

    def ausfuehren(self, befehl: list[str], was: str) -> None:
        if QMessageBox.question(self, "Bestätigen",
                                f"„{was}“ ausführen?\n\n{' '.join(befehl)}"
                                + ("\n\nDas System fragt nach deinem Passwort." if befehl[0] == "pkexec" else "")
                                ) != QMessageBox.StandardButton.Yes:
            return
        if befehl == ["opensnitch-ui"] or befehl[0] == "roat-einrichtung":
            subprocess.Popen(befehl)
            return
        self.status.setText(f"{was} …")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            r = subprocess.run(befehl, capture_output=True, text=True, timeout=1800)
            ok, text = r.returncode == 0, (r.stdout + r.stderr).strip()
        except (OSError, subprocess.SubprocessError) as e:
            ok, text = False, str(e)
        finally:
            QApplication.restoreOverrideCursor()
        self.status.setText(f"{was}: {'erledigt' if ok else 'fehlgeschlagen'}")
        if not ok:
            QMessageBox.warning(self, "Nicht erledigt", text[:1500] or "Abgebrochen.")
        self.starte([self.aktuell])

    def ordner_scannen(self) -> None:
        ordner = QFileDialog.getExistingDirectory(self, "Ordner auf Viren prüfen", str(Path.home()))
        if not ordner:
            return
        self.status.setText(f"Prüfe {ordner} auf Viren … (kann dauern)")
        proc = subprocess.Popen(["roat-defender", "scan", ordner], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
        timer = QTimer(self)

        def pruefen():
            if proc.poll() is None:
                return
            timer.stop()
            out = proc.stdout.read() if proc.stdout else ""
            try:
                n = json.loads(out.strip().splitlines()[-1]).get("funde", 0)
            except (ValueError, IndexError):
                n = None
            if n == 0:
                QMessageBox.information(self, "Prüfung abgeschlossen", f"{ordner}\n\nKeine Bedrohungen gefunden.")
            elif n:
                QMessageBox.warning(self, "Bedrohungen gefunden",
                                    f"{n} Datei(en) wurden in die Quarantäne verschoben.")
            else:
                QMessageBox.warning(self, "Prüfung fehlgeschlagen", (proc.stderr.read() if proc.stderr else "")[:1000])
            self.status.setText("Bereit")
            self.starte(["virenschutz"])
        timer.timeout.connect(pruefen)
        timer.start(1000)

    # ── Quarantäne und blockierte Verbindungen ──────────────────────────────
    def _nebenreiter_laden(self) -> None:
        i = self.reiter.currentIndex()
        if i == 1:
            s = P.defender_status()
            liste = list(reversed(s.get("quarantaene", [])))
            self.q_tabelle.setRowCount(0)
            for q in liste:
                r = self.q_tabelle.rowCount()
                self.q_tabelle.insertRow(r)
                for c, wert in enumerate((q.get("zeit", "")[:16].replace("T", " "), q.get("fund", ""),
                                          q.get("datei", ""), q.get("status", ""))):
                    item = QTableWidgetItem(wert)
                    item.setData(Qt.ItemDataRole.UserRole, q.get("id"))
                    self.q_tabelle.setItem(r, c, item)
        elif i == 2:
            liste = P.blockierte_verbindungen(2000)
            if P.opensnitch_db() is None:
                self.b_hinweis.setText("Die Firewall speichert Ereignisse noch nicht in einer Datei. Das stellt ROAT OS "
                                       "bei der nächsten Anmeldung ein; bis dahin zeigt das Firewall-Fenster die Liste.")
                self.b_hinweis.setProperty("tone", "caution")
            else:
                self.b_hinweis.setText(f"{len(liste)} blockierte Verbindungen (nur lokal protokolliert, nichts wird "
                                       "gesendet). Freigeben: Firewall-Fenster → Regeln.")
                self.b_hinweis.setProperty("tone", "safe")
            neu_polieren(self.b_hinweis)
            self.b_tabelle.setRowCount(0)
            for v in liste:
                r = self.b_tabelle.rowCount()
                self.b_tabelle.insertRow(r)
                for c, wert in enumerate((v["zeit"][:19], v["programm"], v["ziel"], str(v["port"]), v["regel"])):
                    self.b_tabelle.setItem(r, c, QTableWidgetItem(wert))

    def _quarantaene(self, was: str) -> None:
        zeilen = self.q_tabelle.selectionModel().selectedRows()
        if not zeilen:
            return
        qid = self.q_tabelle.item(zeilen[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        datei = self.q_tabelle.item(zeilen[0].row(), 2).text()
        frage = (f"„{datei}“ endgültig löschen?\nDas lässt sich nicht rückgängig machen." if was == "loeschen" else
                 f"„{datei}“ wiederherstellen?\n\nNur tun, wenn du sicher bist, dass die Datei harmlos ist "
                 "(Fehlalarm). Die Echtzeitprüfung meldet sie sonst erneut.")
        if QMessageBox.question(self, "Quarantäne", frage) != QMessageBox.StandardButton.Yes:
            return
        r = subprocess.run(["roat-defender", was, qid], capture_output=True, text=True)
        QMessageBox.information(self, "Quarantäne", (r.stdout + r.stderr).strip() or "Erledigt.")
        self._nebenreiter_laden()

    # ── Bericht ─────────────────────────────────────────────────────────────
    def _bericht(self) -> str:
        return P.bericht_text({k: v for k, v in self.ergebnisse.items() if v is not None})

    def bericht_kopieren(self) -> None:
        QApplication.clipboard().setText(self._bericht())
        self.status.setText("Bericht in die Zwischenablage kopiert")

    def bericht_speichern(self) -> None:
        pfad, _ = QFileDialog.getSaveFileName(self, "Bericht speichern", str(Path.home() / "ROAT-Defender-Bericht.txt"),
                                              "Textdatei (*.txt)")
        if pfad:
            Path(pfad).write_text(self._bericht(), encoding="utf-8")
            self.status.setText(f"Gespeichert: {pfad}")


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("ROAT Defender")
    app.setDesktopFileName("roat-defender")
    app.setStyle("Fusion")
    app.setFont(QFont("Selawik", 10))
    app.setWindowIcon(QIcon.fromTheme("roat-defender", QIcon(str(ASSETS / "sentinel.ico"))))
    try:
        app.setStyleSheet((ASSETS / "styles.qss").read_text(encoding="utf-8"))
    except OSError:
        pass
    if "--bericht" in sys.argv:
        print(P.bericht_text(P.alle()))
        return 0
    f = Fenster()
    f.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
