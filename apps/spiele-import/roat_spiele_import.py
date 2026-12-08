#!/usr/bin/env python3
"""ROAT Spiele-Import – Spiele von den Windows-Laufwerken (S:, O:) auf die Linux-Spiele-SSD kopieren.

Steam-Spiele: Spielordner + appmanifest werden kopiert, danach prüft Steam die Dateien
(steam://validate/<appid>) statt alles neu herunterzuladen. Die Windows-Laufwerke werden nur gelesen.
Andere Spiele (Epic/GOG über Heroic, Lutris): Ordner kopieren, danach in Heroic „Spiel importieren“.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QMainWindow, QMessageBox, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

HOME = Path.home()
CFG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "roat"
QUELL_WURZELN = [Path("/var/mnt"), Path("/run/media") / os.environ.get("USER", ""), Path("/mnt")]


def vdf_werte(text: str) -> dict[str, str]:
    """Einfache Schlüssel/Wert-Paare der obersten Ebene eines appmanifest (reicht für appid, name, installdir …)."""
    return {k.lower(): v for k, v in re.findall(r'^\s*"([^"]+)"\s+"([^"]*)"\s*$', text, re.M)}


def finde_steam_spiele(wurzeln: list[Path] | None = None) -> list[dict]:
    spiele = []
    gesehen = set()
    for w in wurzeln or QUELL_WURZELN:
        if not w.is_dir():
            continue
        for manifest in w.glob("*/*steamapps/appmanifest_*.acf"):
            spiele += _aus_manifest(manifest, gesehen)
        for manifest in w.glob("*/*/steamapps/appmanifest_*.acf"):
            spiele += _aus_manifest(manifest, gesehen)
        for manifest in w.glob("*/*/*/steamapps/appmanifest_*.acf"):
            spiele += _aus_manifest(manifest, gesehen)
    return sorted(spiele, key=lambda s: s["name"].lower())


def _aus_manifest(manifest: Path, gesehen: set) -> list[dict]:
    if manifest in gesehen or ziel_bibliothek() and str(manifest).startswith(str(ziel_bibliothek())):
        return []
    gesehen.add(manifest)
    try:
        w = vdf_werte(manifest.read_text(encoding="utf-8", errors="ignore"))
    except OSError:
        return []
    ordner = manifest.parent / "common" / w.get("installdir", "")
    if not w.get("appid") or not w.get("installdir") or not ordner.is_dir():
        return []
    return [{"appid": w["appid"], "name": w.get("name", w["installdir"]), "installdir": w["installdir"],
             "groesse": int(w.get("sizeondisk", "0") or 0), "manifest": manifest, "ordner": ordner}]


def ziel_bibliothek() -> Path | None:
    p = CFG / "steam-bibliothek"
    if p.exists():
        return Path(p.read_text(encoding="utf-8").strip())
    standard = Path("/var/mnt/Spiele/SteamLibrary")
    return standard if standard.parent.is_dir() else None


def frei(pfad: Path) -> int:
    try:
        return shutil.disk_usage(pfad).free
    except OSError:
        return 0


def gb(b: int) -> str:
    return f"{b / 1e9:.1f} GB"


class Kopierer(QObject):
    fortschritt = Signal(int, str)
    fertig = Signal(list)

    def __init__(self, auftraege: list[tuple[Path, Path, Path | None]]) -> None:
        super().__init__()
        self.auftraege = auftraege
        self.abbrechen = False

    def lauf(self) -> None:
        gesamt = sum(_ordner_groesse(q) for q, _, _ in self.auftraege) or 1
        erledigt = 0
        ergebnisse = []
        for quelle, ziel, manifest in self.auftraege:
            try:
                for wurzel, _dirs, dateien in os.walk(quelle):
                    rel = Path(wurzel).relative_to(quelle)
                    (ziel / rel).mkdir(parents=True, exist_ok=True)
                    for d in dateien:
                        if self.abbrechen:
                            raise InterruptedError
                        q, z = Path(wurzel) / d, ziel / rel / d
                        if not z.exists() or z.stat().st_size != q.stat().st_size:
                            shutil.copy2(q, z)
                        erledigt += q.stat().st_size
                        self.fortschritt.emit(int(erledigt * 1000 / gesamt), str(rel / d)[:90])
                if manifest:
                    shutil.copy2(manifest, ziel.parent.parent / manifest.name)
                ergebnisse.append((True, quelle.name))
            except InterruptedError:
                ergebnisse.append((False, f"{quelle.name}: abgebrochen"))
                break
            except OSError as e:
                ergebnisse.append((False, f"{quelle.name}: {e}"))
        self.fertig.emit(ergebnisse)


def _ordner_groesse(p: Path) -> int:
    s = 0
    for wurzel, _d, dateien in os.walk(p):
        for f in dateien:
            try:
                s += (Path(wurzel) / f).stat().st_size
            except OSError:
                pass
    return s


class Fenster(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ROAT Spiele-Import")
        self.setWindowIcon(QIcon.fromTheme("roat-spiele-import"))
        self.resize(1100, 700)
        w = QWidget()
        z = QVBoxLayout(w)
        z.setContentsMargins(24, 18, 24, 18)
        t = QLabel("Spiele von Windows-Laufwerken übernehmen")
        t.setStyleSheet("font-size: 18pt; font-weight: 600;")
        z.addWidget(t)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        z.addWidget(self.info)
        self.tabelle = QTableWidget(0, 4)
        self.tabelle.setHorizontalHeaderLabels(["Spiel", "Größe", "Quelle", "Status"])
        self.tabelle.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabelle.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabelle.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.itemChanged.connect(lambda _i: self._summe())
        z.addWidget(self.tabelle, 1)
        self.balken = QProgressBar()
        self.balken.setRange(0, 1000)
        self.balken.hide()
        self.datei = QLabel("")
        z.addWidget(self.balken)
        z.addWidget(self.datei)
        k = QHBoxLayout()
        neu = QPushButton("Neu suchen")
        neu.clicked.connect(self.laden)
        anderes = QPushButton("Anderes Spiel (Heroic/Lutris) kopieren …")
        anderes.clicked.connect(self.anderes)
        self.start = QPushButton("Ausgewählte kopieren und von Steam prüfen lassen")
        self.start.setStyleSheet("font-weight: 600; padding: 6px 18px;")
        self.start.clicked.connect(self.kopieren)
        self.stopp = QPushButton("Abbrechen")
        self.stopp.hide()
        self.stopp.clicked.connect(lambda: setattr(self.kopierer, "abbrechen", True))
        k.addWidget(neu)
        k.addWidget(anderes)
        k.addStretch(1)
        k.addWidget(self.stopp)
        k.addWidget(self.start)
        z.addLayout(k)
        self.setCentralWidget(w)
        self.spiele: list[dict] = []
        self.laden()

    def laden(self) -> None:
        self.ziel = ziel_bibliothek()
        self.spiele = finde_steam_spiele()
        self.tabelle.blockSignals(True)
        self.tabelle.setRowCount(0)
        for s in self.spiele:
            r = self.tabelle.rowCount()
            self.tabelle.insertRow(r)
            name = QTableWidgetItem(s["name"])
            name.setFlags(name.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            vorhanden = self.ziel and (self.ziel / "steamapps" / "common" / s["installdir"]).exists()
            name.setCheckState(Qt.CheckState.Unchecked)
            self.tabelle.setItem(r, 0, name)
            self.tabelle.setItem(r, 1, QTableWidgetItem(gb(s["groesse"])))
            self.tabelle.setItem(r, 2, QTableWidgetItem(str(s["ordner"].parent.parent.parent)))
            self.tabelle.setItem(r, 3, QTableWidgetItem("schon auf der Linux-SSD" if vorhanden else ""))
        self.tabelle.blockSignals(False)
        self._summe()

    def _summe(self) -> None:
        if not self.ziel:
            self.info.setText("Es ist noch kein Linux-Spiele-Laufwerk eingerichtet. Bitte zuerst die ROAT-Einrichtung "
                              "starten (Startmenü → ROAT Software).")
            self.start.setEnabled(False)
            return
        gewaehlt = [s for i, s in enumerate(self.spiele) if self.tabelle.item(i, 0).checkState() == Qt.CheckState.Checked]
        summe = sum(s["groesse"] for s in gewaehlt)
        self.info.setText(f"{len(self.spiele)} Steam-Spiele auf den Windows-Laufwerken gefunden. Ziel: {self.ziel} "
                          f"(frei: {gb(frei(self.ziel.parent))}). Ausgewählt: {len(gewaehlt)} Spiel(e), {gb(summe)}.\n"
                          "Hinweis: Spiele, die nur unter Windows laufen (z. B. EA SPORTS FC mit Anti-Cheat), "
                          "bleiben besser auf den Windows-Laufwerken.")
        self.start.setEnabled(bool(gewaehlt))

    def kopieren(self) -> None:
        gewaehlt = [s for i, s in enumerate(self.spiele) if self.tabelle.item(i, 0).checkState() == Qt.CheckState.Checked]
        summe = sum(s["groesse"] for s in gewaehlt)
        self.ziel.mkdir(parents=True, exist_ok=True)
        if summe > frei(self.ziel):
            QMessageBox.warning(self, "Zu wenig Platz", f"Benötigt {gb(summe)}, frei {gb(frei(self.ziel))}.")
            return
        auftraege = [(s["ordner"], self.ziel / "steamapps" / "common" / s["installdir"], s["manifest"]) for s in gewaehlt]
        self._laufend = gewaehlt
        self._starten(auftraege)

    def anderes(self) -> None:
        quelle = QFileDialog.getExistingDirectory(self, "Spielordner auf dem Windows-Laufwerk wählen", "/var/mnt")
        if not quelle or not self.ziel:
            return
        ziel = self.ziel.parent / "Heroic" / Path(quelle).name
        self._laufend = []
        self._starten([(Path(quelle), ziel, None)])

    def _starten(self, auftraege) -> None:
        self.balken.setValue(0)
        self.balken.show()
        self.stopp.show()
        self.start.setEnabled(False)
        self.faden = QThread(self)
        self.kopierer = Kopierer(auftraege)
        self.kopierer.moveToThread(self.faden)
        self.faden.started.connect(self.kopierer.lauf)
        self.kopierer.fortschritt.connect(lambda v, d: (self.balken.setValue(v), self.datei.setText(d)))
        self.kopierer.fertig.connect(self._fertig)
        self.faden.start()

    def _fertig(self, ergebnisse: list) -> None:
        self.faden.quit()
        self.stopp.hide()
        self.balken.hide()
        self.datei.setText("")
        fehler = [t for ok, t in ergebnisse if not ok]
        ok_spiele = [s for s in self._laufend if any(ok and t == s["ordner"].name for ok, t in ergebnisse)]
        for s in ok_spiele:  # Steam prüft die Dateien, statt neu herunterzuladen
            subprocess.Popen(["steam", f"steam://validate/{s['appid']}"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        text = f"{len(ergebnisse) - len(fehler)} kopiert."
        if ok_spiele:
            text += "\n\nSteam öffnet sich und prüft die Spieldateien. Falls Steam die neue Bibliothek noch nicht " \
                    "kennt: Steam → Einstellungen → Speicher → Laufwerk hinzufügen → " + str(self.ziel)
        if not self._laufend and not fehler:
            text += "\n\nIn Heroic: „Spiel importieren“ und den kopierten Ordner wählen."
        if fehler:
            text += "\n\nProbleme:\n" + "\n".join(fehler)
        QMessageBox.information(self, "Spiele-Import", text)
        self.laden()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("ROAT Spiele-Import")
    app.setDesktopFileName("roat-spiele-import")
    app.setFont(QFont("Selawik", 10))
    f = Fenster()
    f.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
