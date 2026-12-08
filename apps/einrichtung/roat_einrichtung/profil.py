"""ROAT-Profil: Datei-Format, Laden (aus .zip oder profil.json) und Speichern.

Ein Profil ist eine kleine .zip-Datei, die nur beim Besitzer liegt (nie im Repository):
  profil.json          Einstellungen (Monitore, Sound, Drucker, Netz, Netzlaufwerke, Laufwerke, Bootmenü …)
  hintergrund.*        optional: eigenes Hintergrundbild
  winamp*.exe          optional: Winamp-Installer (wird über Wine installiert)
Zugangsdaten und PIN stehen nie im Profil – sie werden beim Einrichten eingegeben.
"""
from __future__ import annotations

import ipaddress
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = "roat-profil-1"
ERLAUBTE_DATEIEN = re.compile(r"^(profil\.json|hintergrund\.(png|jpe?g|webp)|winamp[A-Za-z0-9_.-]{0,40}\.exe|LIESMICH\.txt)$",
                              re.I)
MAX_GROESSE = 200 * 1024 * 1024


class ProfilFehler(Exception):
    pass


@dataclass
class Profil:
    daten: dict
    ordner: Path | None = None          # entpackte Zusatzdateien
    _tmp: tempfile.TemporaryDirectory | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return str(self.daten.get("name") or "Profil")

    def datei(self, schluessel: str) -> Path | None:
        name = self.daten.get(schluessel)
        if not name or not self.ordner:
            return None
        p = self.ordner / Path(str(name)).name
        return p if p.is_file() else None

    def zusammenfassung(self) -> list[str]:
        d = self.daten
        z = []
        mon = d.get("monitore") or []
        if mon:
            aktiv = [m for m in mon if m.get("aktiv", True)]
            z.append(f"Monitore: {len(aktiv)} aktiv" + (f", {len(mon) - len(aktiv)} aus" if len(mon) > len(aktiv) else ""))
        if d.get("sound", {}).get("standard"):
            z.append("Standard-Soundausgabe: " + " / ".join(d["sound"]["standard"][:2]))
        if d.get("drucker"):
            z.append("Drucker: " + d["drucker"].get("suche", "?"))
        nl = d.get("netzlaufwerke") or {}
        if nl.get("freigaben"):
            z.append(f"Netzlaufwerke: {len(nl['freigaben'])} Freigaben vom Server „{nl.get('server')}“")
        netz = d.get("netz") or {}
        if netz.get("heimnetz"):
            z.append("Heimnetz: " + ", ".join(netz["heimnetz"]))
        if netz.get("dns"):
            z.append("DNS: " + ", ".join(netz["dns"]))
        if d.get("laufwerke"):
            z.append("Windows-Laufwerke: " + ", ".join(l.get("anzeigename", l.get("bezeichnung", "?")) for l in d["laufwerke"]))
        if d.get("spiele_ssd"):
            z.append("Linux-Spiele-SSD: " + d["spiele_ssd"].get("bezeichnung", "ROAT-SPIELE"))
        if self.datei("hintergrund"):
            z.append("Hintergrundbild: " + self.datei("hintergrund").name)
        if self.datei("winamp"):
            z.append("Winamp-Installer: " + self.datei("winamp").name)
        if d.get("geraete"):
            g = d["geraete"]
            z.append("Geräte: " + ", ".join(k for k, v in g.items() if v))
        if d.get("bootmenue"):
            b = d["bootmenue"]
            z.append(f"Bootmenü: Standard {'Windows 10' if b.get('standard') == 'windows' else 'ROAT OS'}, "
                     f"{b.get('wartezeit', 5)} s")
        return z

    def schliessen(self) -> None:
        if self._tmp:
            self._tmp.cleanup()
            self._tmp = None


def pruefen(d: dict) -> dict:
    """Prüft Aufbau und Werte; wirft ProfilFehler mit verständlichem Text."""
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise ProfilFehler("Das ist keine ROAT-Profildatei (Format fehlt oder ist unbekannt).")
    for n in (d.get("netz") or {}).get("heimnetz", []):
        netz = ipaddress.ip_network(n, strict=False)
        if not netz.is_private:
            raise ProfilFehler(f"Heimnetz {n} ist kein privates Netz.")
    for a in (d.get("netz") or {}).get("dns", []):
        ipaddress.ip_address(a)
    nl = d.get("netzlaufwerke") or {}
    if nl:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,62}", str(nl.get("server", ""))):
            raise ProfilFehler("Servername im Profil ist ungültig.")
        for f in nl.get("freigaben", []):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._$-]{0,79}", str(f.get("freigabe", ""))):
                raise ProfilFehler(f"Freigabe {f!r} ist ungültig.")
    for m in d.get("monitore") or []:
        if m.get("drehung", "none") not in ("none", "left", "right", "inverted"):
            raise ProfilFehler("Monitor-Drehung muss none, left, right oder inverted sein.")
    return d


def laden(pfad: str | Path) -> Profil:
    pfad = Path(pfad)
    if pfad.suffix.lower() == ".json":
        return Profil(pruefen(json.loads(pfad.read_text(encoding="utf-8"))), ordner=pfad.parent)
    if not zipfile.is_zipfile(pfad):
        raise ProfilFehler("Die Datei ist weder eine .zip noch eine profil.json.")
    tmp = tempfile.TemporaryDirectory(prefix="roat-profil-")
    ziel = Path(tmp.name)
    gesamt = 0
    with zipfile.ZipFile(pfad) as z:
        for info in z.infolist():
            name = Path(info.filename).name
            if info.is_dir() or not ERLAUBTE_DATEIEN.match(name):
                continue  # nur bekannte Dateien, keine Pfade aus dem Archiv übernehmen
            gesamt += info.file_size
            if gesamt > MAX_GROESSE:
                tmp.cleanup()
                raise ProfilFehler("Profil ist ungewöhnlich groß – abgebrochen.")
            with z.open(info) as quelle, open(ziel / name, "wb") as aus:
                shutil.copyfileobj(quelle, aus)
    j = ziel / "profil.json"
    if not j.exists():
        tmp.cleanup()
        raise ProfilFehler("In der .zip fehlt die Datei profil.json.")
    try:
        daten = pruefen(json.loads(j.read_text(encoding="utf-8")))
    except (ValueError, ProfilFehler):
        tmp.cleanup()
        raise
    return Profil(daten, ordner=ziel, _tmp=tmp)


def speichern(daten: dict, ziel: str | Path, extra: list[Path] | None = None) -> Path:
    daten = dict(daten)
    daten["format"] = FORMAT
    pruefen(daten)
    ziel = Path(ziel)
    if ziel.suffix.lower() != ".zip":
        ziel = ziel.with_suffix(".zip")
    with zipfile.ZipFile(ziel, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("profil.json", json.dumps(daten, ensure_ascii=False, indent=2))
        for p in extra or []:
            if p and p.is_file():
                z.write(p, p.name)
    return ziel
