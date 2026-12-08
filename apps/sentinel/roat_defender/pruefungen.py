"""ROAT Defender – Prüfungen für Linux (Sentinel für ROAT OS).

Wie Sentinel unter Windows: Jede Prüfung liest nur und liefert Befunde mit Vorschlag.
Geändert wird nur nach ausdrücklicher Bestätigung (Befund.aktion), meist über pkexec.
"""
from __future__ import annotations

import configparser
import json
import os
import re
import sqlite3
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
SCHWERE_ORDNUNG = {"kritisch": 0, "warnung": 1, "info": 2, "ok": 3}

KATEGORIEN = [
    ("virenschutz", "🔒", "Virenschutz"),
    ("firewall", "🛡", "Firewall"),
    ("privatsphaere", "🕶", "Privatsphäre"),
    ("system", "🖥", "System & Updates"),
    ("netzwerk", "🌐", "Netzwerk"),
]


@dataclass
class Befund:
    kategorie: str
    schwere: str            # ok · info · warnung · kritisch
    titel: str
    beschreibung: str
    vorschlag: str = ""
    betroffen: str = ""
    aktion_text: str = ""   # Beschriftung des Knopfs
    aktion: list[str] = field(default_factory=list)  # Befehl (ohne Shell); pkexec bei Systemänderungen


def lauf(cmd: list[str], timeout: int = 15) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def dienst_aktiv(name: str, benutzer: bool = False) -> bool:
    rc, out = lauf(["systemctl"] + (["--user"] if benutzer else []) + ["is-active", name], 5)
    return out.strip() == "active"


def dienst_maskiert(name: str) -> bool:
    rc, out = lauf(["systemctl", "is-enabled", name], 5)
    return out.strip() in ("masked", "masked-runtime") or rc == 4 and "not-found" in out


# ── Virenschutz ─────────────────────────────────────────────────────────────
def defender_status() -> dict:
    rc, out = lauf(["roat-defender", "status"], 20)
    try:
        return json.loads(out[out.index("{"):]) if rc == 0 else {}
    except ValueError:
        return {}


def pruefe_virenschutz() -> list[Befund]:
    b: list[Befund] = []
    k = "virenschutz"
    s = defender_status()
    if not s:
        return [Befund(k, "kritisch", "ROAT Defender antwortet nicht",
                       "Der Befehl „roat-defender status“ liefert keine Daten.",
                       "ROAT OS neu starten. Bleibt der Fehler, ist das Image beschädigt – Rollback mit „sudo bootc rollback“.")]
    sig = s.get("signaturen", {})
    if not sig.get("vorhanden"):
        b.append(Befund(k, "kritisch", "Keine Virensignaturen",
                        "ClamAV hat noch keine Signaturen geladen – ohne sie erkennt der Scanner nichts.",
                        "Signaturen jetzt laden (braucht Internet, die Firewall erlaubt database.clamav.net).",
                        aktion_text="Signaturen laden", aktion=["pkexec", "systemctl", "start", "roat-freshclam.service"]))
    elif (sig.get("alter_tage") or 0) > 10:
        b.append(Befund(k, "warnung", f"Virensignaturen {sig['alter_tage']:.0f} Tage alt",
                        f"Stand: {sig.get('stand')}. Normal ist höchstens eine Woche.",
                        "Signaturen aktualisieren.", aktion_text="Jetzt aktualisieren",
                        aktion=["pkexec", "systemctl", "start", "roat-freshclam.service"]))
    else:
        b.append(Befund(k, "ok", "Virensignaturen aktuell", f"Stand: {sig.get('stand')}"))
    if s.get("clamd") != "active":
        b.append(Befund(k, "warnung" if sig.get("vorhanden") else "info", "Scan-Dienst (clamd) läuft nicht",
                        "Ohne den Dienst prüft ROAT Defender langsamer (clamscan statt clamdscan).",
                        "Dienst starten.", aktion_text="Dienst starten",
                        aktion=["pkexec", "systemctl", "start", "clamd@scan.service"]))
    else:
        b.append(Befund(k, "ok", "Scan-Dienst läuft", "clamd@scan ist aktiv."))
    if s.get("echtzeit") != "active":
        b.append(Befund(k, "kritisch", "Echtzeitprüfung des Downloads-Ordners aus",
                        f"Neue Dateien in {s.get('downloads')} werden nicht sofort geprüft.",
                        "Echtzeitprüfung wieder einschalten.", aktion_text="Einschalten",
                        aktion=["systemctl", "--user", "enable", "--now", "roat-defender-waechter.service"]))
    else:
        b.append(Befund(k, "ok", "Echtzeitprüfung aktiv", f"Überwacht: {s.get('downloads')}"))
    if s.get("wochenscan") != "active":
        b.append(Befund(k, "warnung", "Wöchentlicher Scan ist aus", "Der persönliche Ordner wird nicht regelmäßig geprüft.",
                        "Wochen-Scan einschalten.", aktion_text="Einschalten",
                        aktion=["systemctl", "--user", "enable", "--now", "roat-defender-wochenscan.timer"]))
    lw = s.get("letzter_wochenscan")
    if lw:
        alter = datetime.now() - datetime.fromisoformat(lw["zeit"])
        b.append(Befund(k, "info" if alter.days <= 8 else "warnung", "Letzter Wochen-Scan",
                        f"{lw['zeit'][:16].replace('T', ' ')} – {lw.get('funde', 0)} Fund(e), Ergebnis: {lw.get('ergebnis')}"))
    offen = [q for q in s.get("quarantaene", []) if q.get("status") == "isoliert"]
    if offen:
        b.append(Befund(k, "warnung", f"{len(offen)} Datei(en) in Quarantäne",
                        "\n".join(f"• {q['fund']} – {q['datei']}" for q in offen[:10]),
                        "Im Reiter „Quarantäne“ endgültig löschen oder – nur wenn sicher harmlos – wiederherstellen."))
    return b


# ── Firewall ────────────────────────────────────────────────────────────────
def pruefe_firewall() -> list[Befund]:
    k = "firewall"
    b: list[Befund] = []
    if dienst_aktiv("opensnitch.service"):
        b.append(Befund(k, "ok", "Anwendungs-Firewall läuft", "OpenSnitch überwacht alle ausgehenden Verbindungen."))
    else:
        b.append(Befund(k, "kritisch", "Anwendungs-Firewall läuft nicht",
                        "Ohne OpenSnitch dürfen alle Programme ungefragt ins Internet.",
                        "Firewall starten.", aktion_text="Firewall starten",
                        aktion=["pkexec", "systemctl", "enable", "--now", "opensnitch.service"]))
    try:
        cfg = json.loads(Path("/etc/opensnitchd/default-config.json").read_text())
        if cfg.get("DefaultAction") == "deny":
            b.append(Befund(k, "ok", "Standard: ausgehend verweigern", "Nicht erlaubte Verbindungen werden blockiert."))
        else:
            b.append(Befund(k, "kritisch", "Firewall erlaubt standardmäßig alles",
                            f"DefaultAction ist „{cfg.get('DefaultAction')}“ statt „deny“.",
                            "In /etc/opensnitchd/default-config.json wieder „deny“ eintragen (ROAT-Vorgabe)."))
    except (OSError, ValueError):
        b.append(Befund(k, "warnung", "Firewall-Konfiguration nicht lesbar", "/etc/opensnitchd/default-config.json fehlt."))
    rc, out = lauf(["pgrep", "-u", str(os.getuid()), "-f", "opensnitch-ui"], 5)
    if rc != 0:
        b.append(Befund(k, "warnung", "Firewall-Nachfragen erscheinen nicht",
                        "Die OpenSnitch-Oberfläche läuft nicht – neue Programme werden dann ohne Nachfrage blockiert.",
                        "Oberfläche starten.", aktion_text="Oberfläche starten", aktion=["opensnitch-ui"]))
    regeln = sorted(Path("/etc/opensnitchd/rules").glob("*.json"))
    eigene = [r for r in regeln if not r.name.startswith(("0", "010-roat"))]
    b.append(Befund(k, "info", f"{len(regeln)} Firewall-Regeln", f"davon {len(eigene)} selbst erstellt (bei Nachfragen).",
                    "Regeln ansehen und bearbeiten: OpenSnitch-Fenster → „Regeln“.", aktion_text="Regeln öffnen",
                    aktion=["opensnitch-ui"]))
    if dienst_aktiv("firewalld.service"):
        b.append(Befund(k, "ok", "Eingehende Firewall aktiv", "firewalld schützt vor Zugriffen von außen."))
    else:
        b.append(Befund(k, "warnung", "Eingehende Firewall aus", "firewalld läuft nicht.",
                        aktion_text="Einschalten", aktion=["pkexec", "systemctl", "enable", "--now", "firewalld.service"]))
    blockiert = blockierte_verbindungen(500)
    if blockiert:
        b.append(Befund(k, "info", f"{len(blockiert)} blockierte Verbindungen (zuletzt)",
                        "\n".join(f"• {v['zeit'][:16]}  {Path(v['programm']).name} → {v['ziel']}:{v['port']}"
                                  for v in blockiert[:8]),
                        "Alle Einträge im Reiter „Blockierte Verbindungen“."))
    return b


def opensnitch_db() -> Path | None:
    p = HOME / ".config" / "opensnitch" / "settings.conf"
    c = configparser.ConfigParser(interpolation=None)
    try:
        c.read(p, encoding="utf-8")
        if c.get("database", "type", fallback="0") == "1":
            f = Path(c.get("database", "file", fallback=""))
            return f if f.is_file() else None
    except (configparser.Error, OSError):
        pass
    return None


def blockierte_verbindungen(limit: int = 1000) -> list[dict]:
    db = opensnitch_db()
    if not db:
        return []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        zeilen = con.execute(
            "SELECT time, process, dst_host, dst_ip, dst_port, protocol, rule FROM connections "
            "WHERE action IN ('deny','reject','drop') ORDER BY time DESC LIMIT ?", (limit,)).fetchall()
        con.close()
    except sqlite3.Error:
        return []
    return [{"zeit": z[0] or "", "programm": z[1] or "?", "ziel": z[2] or z[3] or "?", "ip": z[3] or "",
             "port": z[4] or "", "protokoll": z[5] or "", "regel": z[6] or ""} for z in zeilen]


# ── Privatsphäre („offline ab Werk“) ────────────────────────────────────────
def pruefe_privatsphaere() -> list[Befund]:
    k = "privatsphaere"
    b: list[Befund] = []
    maskiert = {
        "rpm-ostree-countme.timer": "Nutzerzählung von Fedora/Bazzite",
        "geoclue.service": "Standortdienst",
        "fwupd-refresh.timer": "automatische Firmware-Listen-Abfrage",
    }
    for einheit, was in maskiert.items():
        if dienst_maskiert(einheit):
            b.append(Befund(k, "ok", f"{was} aus", einheit))
        else:
            b.append(Befund(k, "warnung", f"{was} ist nicht abgeschaltet", f"{einheit} ist nicht maskiert.",
                            "Wieder abschalten.", aktion_text="Abschalten",
                            aktion=["pkexec", "systemctl", "mask", "--now", einheit]))
    nm = Path("/etc/NetworkManager/conf.d/90-roat-keine-verbindungspruefung.conf")
    b.append(Befund(k, "ok" if nm.exists() else "warnung",
                    "Verbindungsprüfung von NetworkManager aus" if nm.exists() else "Verbindungsprüfung aktiv",
                    "Fedora fragt sonst regelmäßig einen Server im Internet ab."))
    autostart = [p for p in (HOME / ".config" / "autostart").glob("*.desktop")
                 if re.search(r"steam|heroic|lutris|epic|battle|ubisoft", p.name, re.I)]
    if autostart:
        b.append(Befund(k, "warnung", "Spiele-Launcher im Autostart",
                        "\n".join(f"• {p.name}" for p in autostart),
                        "Aus dem Autostart nehmen (Systemeinstellungen → Autostart).",
                        aktion_text="Entfernen", aktion=["rm", "-f", *map(str, autostart)]))
    else:
        b.append(Befund(k, "ok", "Kein Launcher im Autostart", "Steam, Heroic und Lutris starten nur, wenn du sie öffnest."))
    if Path("/etc/brave/policies/managed/roat-os.json").exists():
        b.append(Befund(k, "ok", "Brave-Richtlinien aktiv", "Rewards, Wallet, Leo, P3A, Nutzungsmeldung, Web Discovery aus."))
    else:
        b.append(Befund(k, "warnung", "Brave-Richtlinien fehlen", "/etc/brave/policies/managed/roat-os.json fehlt."))
    fx = Path("/var/lib/flatpak/extension/org.mozilla.firefox.systemconfig/x86_64/stable/policies/policies.json")
    b.append(Befund(k, "ok" if fx.exists() else "info",
                    "Firefox-Richtlinien aktiv" if fx.exists() else "Firefox-Richtlinien noch nicht eingerichtet",
                    "Telemetrie und Studien aus, uBlock Origin, Nur-HTTPS, DNS über Quad9." if fx.exists() else
                    "Werden beim nächsten Start von „roat-flatpak-verwaltung“ angelegt."))
    return b


# ── System & Updates ────────────────────────────────────────────────────────
def bootc_status() -> dict:
    rc, out = lauf(["bootc", "status", "--format=json"], 20)
    if rc != 0:
        rc, out = lauf(["bootc", "status", "--json"], 20)
    try:
        return json.loads(out[out.index("{"):]) if rc == 0 else {}
    except ValueError:
        return {}


def pruefe_system() -> list[Befund]:
    k = "system"
    b: list[Befund] = []
    rc, out = lauf(["mokutil", "--sb-state"], 5)
    if "enabled" in out.lower():
        b.append(Befund(k, "ok", "Secure Boot aktiv", out.strip().splitlines()[0] if out.strip() else ""))
    elif rc == 127:
        b.append(Befund(k, "info", "Secure Boot unbekannt", "mokutil ist nicht verfügbar."))
    else:
        b.append(Befund(k, "warnung", "Secure Boot aus", out.strip() or "Secure Boot ist nicht eingeschaltet.",
                        "Im BIOS (Gigabyte: Boot → Secure Boot) einschalten, nachdem der ROAT-/Bazzite-Schlüssel "
                        "eingetragen ist (ujust enroll-secure-boot-key)."))
    if os.geteuid() == 0:
        b.append(Befund(k, "kritisch", "ROAT Defender läuft als Administrator",
                        "Programme sollten nie als root laufen.", "Normal ohne sudo starten."))
    else:
        b.append(Befund(k, "ok", "Arbeit ohne Administratorrechte", "Systemänderungen fragen nach dem Passwort."))
    nopass = []
    for p in [Path("/etc/sudoers")] + sorted(Path("/etc/sudoers.d").glob("*")):
        try:
            for z in p.read_text(errors="ignore").splitlines():
                if "NOPASSWD" in z and not z.lstrip().startswith("#"):
                    nopass.append(f"{p.name}: {z.strip()}")
        except OSError:
            continue
    if nopass:
        b.append(Befund(k, "warnung", "sudo ohne Passwort erlaubt", "\n".join(nopass[:5]),
                        "Nur behalten, wenn bewusst eingerichtet."))
    if Path(f"/var/lib/roat/pin/{os.environ.get('USER', '')}").exists():
        b.append(Befund(k, "ok", "Anmeldung per PIN eingerichtet", "Anmeldung und Sperrbildschirm nehmen die PIN."))
    else:
        b.append(Befund(k, "info", "Keine PIN eingerichtet", "Anmeldung nur mit Passwort.",
                        "PIN in der ROAT-Einrichtung festlegen.", aktion_text="Einrichtung öffnen",
                        aktion=["roat-einrichtung", "--seite", "pin"]))
    s = bootc_status()
    booted = (s.get("status") or {}).get("booted") or {}
    bild = ((booted.get("image") or {}).get("image") or {})
    zeit = (booted.get("image") or {}).get("timestamp") or ""
    sig = bild.get("signature")
    if bild:
        name = bild.get("image", "?")
        b.append(Befund(k, "ok" if "roat-os" in name else "warnung", "Laufendes System-Image", f"{name}\nStand: {zeit[:16]}"))
        if sig in (None, "insecure"):
            b.append(Befund(k, "warnung", "Updates ohne Signaturprüfung",
                            "Das System nimmt Images an, ohne die ROAT-Signatur zu prüfen.",
                            "Wird automatisch umgestellt, sobald signierte Images veröffentlicht sind "
                            "(Installationsanleitung, Schritt 1: Signaturschlüssel)."))
        else:
            b.append(Befund(k, "ok", "Nur signierte ROAT-Images", "Updates werden vor dem Einspielen geprüft."))
        if zeit:
            try:
                alter = datetime.now().astimezone() - datetime.fromisoformat(zeit.replace("Z", "+00:00"))
                if alter > timedelta(days=21):
                    b.append(Befund(k, "warnung", f"System-Image {alter.days} Tage alt",
                                    "Normal ist ein Update pro Woche.",
                                    "Update anstoßen (wird beim nächsten Neustart aktiv).", aktion_text="Jetzt prüfen",
                                    aktion=["pkexec", "systemctl", "start", "uupd.service"]))
            except ValueError:
                pass
        staged = (s.get("status") or {}).get("staged")
        if staged:
            b.append(Befund(k, "info", "Update wartet auf Neustart", "Ein neues Image ist heruntergeladen und wird beim "
                                                                     "nächsten Neustart aktiv."))
        if (s.get("status") or {}).get("rollback"):
            b.append(Befund(k, "ok", "Rollback möglich", "Die Vorversion ist vorhanden („sudo bootc rollback“)."))
    else:
        b.append(Befund(k, "info", "System-Image unbekannt", "bootc status liefert keine Daten."))
    b.append(Befund(k, "ok" if dienst_aktiv("uupd.timer") else "warnung", "Wöchentliche Updates",
                    "uupd.timer ist aktiv." if dienst_aktiv("uupd.timer") else "uupd.timer läuft nicht.",
                    aktion_text="" if dienst_aktiv("uupd.timer") else "Einschalten",
                    aktion=[] if dienst_aktiv("uupd.timer") else ["pkexec", "systemctl", "enable", "--now", "uupd.timer"]))
    return b


# ── Netzwerk ────────────────────────────────────────────────────────────────
def pruefe_netzwerk() -> list[Befund]:
    k = "netzwerk"
    b: list[Befund] = []
    rc, out = lauf(["ss", "-tulnpH"], 10)
    offen = []
    for z in out.splitlines():
        teile = z.split()
        if len(teile) < 5:
            continue
        lokal = teile[4]
        if lokal.startswith(("127.", "[::1]", "::1", "[::ffff:127.")) or "%lo" in lokal:
            continue
        prozess = re.search(r'"([^"]+)"', z)
        offen.append(f"{teile[0]} {lokal}" + (f"  ({prozess.group(1)})" if prozess else ""))
    bekannt = ("kdeconnect", "avahi", "cupsd", "chronyd", "systemd-resolve", "dhcp", "NetworkManager")
    unbekannt = [o for o in offen if not any(x in o for x in bekannt)]
    if unbekannt:
        b.append(Befund(k, "warnung", f"{len(unbekannt)} offene Netzwerk-Ports",
                        "\n".join(f"• {o}" for o in unbekannt[:15]),
                        "Prüfen, ob die Programme Verbindungen von außen brauchen. firewalld blockiert sie zusätzlich."))
    b.append(Befund(k, "info", f"{len(offen)} Dienste hören im Netz", "\n".join(f"• {o}" for o in offen[:20]) or "keine"))
    dns = ""
    rc, out = lauf(["resolvectl", "status"], 8)
    m = re.findall(r"(?:Current DNS Server|DNS Servers):\s*(.+)", out)
    if m:
        dns = ", ".join(sorted(set(x.strip() for x in m)))
    b.append(Befund(k, "info", "DNS-Server", dns or "unbekannt",
                    "Brave und Firefox nutzen zusätzlich verschlüsseltes DNS (Quad9)."))
    hn = Path("/etc/roat/heimnetz.conf")
    b.append(Befund(k, "info", "Heimnetz in der Firewall",
                    hn.read_text().strip() if hn.exists() else "automatisch (aktuelles lokales Netz)"))
    return b


PRUEFUNGEN = {
    "virenschutz": pruefe_virenschutz,
    "firewall": pruefe_firewall,
    "privatsphaere": pruefe_privatsphaere,
    "system": pruefe_system,
    "netzwerk": pruefe_netzwerk,
}


def alle(kategorien: list[str] | None = None) -> dict[str, list[Befund]]:
    out = {}
    for k in kategorien or list(PRUEFUNGEN):
        try:
            out[k] = PRUEFUNGEN[k]()
        except Exception as e:  # noqa: BLE001 – eine kaputte Prüfung darf die anderen nicht verhindern
            out[k] = [Befund(k, "warnung", "Prüfung fehlgeschlagen", f"{type(e).__name__}: {e}")]
    return out


def ampel(befunde: list[Befund] | None) -> str:
    if befunde is None:
        return "grey"
    if any(x.schwere == "kritisch" for x in befunde):
        return "red"
    if any(x.schwere == "warnung" for x in befunde):
        return "yellow"
    return "green"


def bericht_text(ergebnisse: dict[str, list[Befund]]) -> str:
    namen = {k: n for k, _, n in KATEGORIEN}
    zeilen = [f"ROAT Defender – Bericht vom {datetime.now():%d.%m.%Y %H:%M}", ""]
    for k, liste in ergebnisse.items():
        zeilen.append(f"== {namen.get(k, k)} ==")
        for x in sorted(liste, key=lambda x: SCHWERE_ORDNUNG.get(x.schwere, 9)):
            zeilen.append(f"[{x.schwere.upper()}] {x.titel}")
            if x.beschreibung:
                zeilen += [f"    {z}" for z in x.beschreibung.splitlines()]
            if x.vorschlag:
                zeilen.append(f"    → {x.vorschlag}")
        zeilen.append("")
    return "\n".join(zeilen)


if __name__ == "__main__":
    print(bericht_text(alle()))
