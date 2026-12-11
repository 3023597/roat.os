"""Die einzelnen Einrichtungsschritte. Jeder Schritt gibt (ok, meldung) zurück und wirft keine Ausnahmen.

Benutzerschritte laufen direkt; Systemschritte gehen über pkexec an /usr/libexec/roat/einrichtung-helfer.
"""
from __future__ import annotations

import configparser
import getpass
import json
import os
import re
import shutil
import subprocess
import time
import xml.sax.saxutils as sx
from pathlib import Path

HOME = Path.home()
HELFER = "/usr/libexec/roat/einrichtung-helfer"
ROAT_CFG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "roat"
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local" / "share"))
Ergebnis = tuple[bool, str]


def lauf(cmd: list[str], eingabe: str | None = None, timeout: int = 120) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, input=eingabe, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def helfer(auftrag: dict) -> tuple[bool, dict]:
    """Ruft den Systemteil auf (Passwortabfrage über polkit, „auth_admin_keep“: nur einmal je Sitzung)."""
    rc, out = lauf(["pkexec", HELFER], json.dumps(auftrag), timeout=900)
    try:
        antwort = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        antwort = {"ok": False, "meldungen": [out.strip()[-400:] or "Abgebrochen (Passwortabfrage geschlossen?)"]}
    return bool(antwort.get("ok")), antwort


# ── Monitore ────────────────────────────────────────────────────────────────
def edid_name(edid: bytes) -> str:
    """Modellname aus dem EDID-Deskriptor 0xFC."""
    namen = []
    for i in range(54, 126, 18):
        block = edid[i:i + 18]
        if len(block) == 18 and block[0:3] == b"\x00\x00\x00" and block[3] == 0xFC:
            namen.append(block[5:18].split(b"\x0a")[0].decode("ascii", "ignore").strip())
    hersteller = ""
    if len(edid) > 10 and (edid[8] or edid[9]):
        w = (edid[8] << 8) | edid[9]
        hersteller = "".join(chr(((w >> s) & 0x1F) + 64) for s in (10, 5, 0))
    return " ".join(x for x in [hersteller] + namen if x)


def monitore_erkennen() -> list[dict]:
    """[{anschluss: 'HDMI-A-1', name: 'TCL …', verbunden: bool}] aus /sys/class/drm."""
    out = []
    for d in sorted(Path("/sys/class/drm").glob("card*-*")):
        try:
            status = (d / "status").read_text().strip()
        except OSError:
            continue
        anschluss = d.name.split("-", 1)[1]
        name = ""
        try:
            name = edid_name((d / "edid").read_bytes())
        except OSError:
            pass
        out.append({"anschluss": anschluss, "name": name, "verbunden": status == "connected"})
    return [m for m in out if m["verbunden"]]


def monitor_zuordnen(wunsch: dict, erkannt: list[dict], vergeben: set, nur_modell: bool = False) -> str | None:
    modell = (wunsch.get("modell") or "").lower()
    art = (wunsch.get("anschluss") or "").upper()
    kandidaten = [m for m in erkannt if m["anschluss"] not in vergeben]
    for m in kandidaten:
        if modell and modell in m["name"].lower():
            return m["anschluss"]
    if nur_modell:
        return None
    for m in kandidaten:  # Rückfall: über die Anschlussart (z. B. einziger HDMI-Anschluss)
        if art and m["anschluss"].upper().startswith(art) and sum(
                x["anschluss"].upper().startswith(art) for x in kandidaten) == 1:
            return m["anschluss"]
    return None


def monitore_zuordnen(wuensche: list[dict], erkannt: list[dict]) -> list[str | None]:
    """Erst alle Monitore über den Modellnamen zuordnen, dann die übrigen über die Anschlussart.
    So kann ein später im Profil stehender Monitor mit eindeutigem Namen einem früheren nicht den
    Anschluss „wegnehmen“, und die Reihenfolge im Profil spielt keine Rolle."""
    vergeben: set = set()
    ergebnis: list[str | None] = [None] * len(wuensche)
    for nur_modell in (True, False):
        for i, w in enumerate(wuensche):
            if ergebnis[i] is None:
                a = monitor_zuordnen(w, erkannt, vergeben, nur_modell=nur_modell)
                if a:
                    ergebnis[i] = a
                    vergeben.add(a)
    return ergebnis


def monitore_anwenden(wuensche: list[dict]) -> Ergebnis:
    if not shutil.which("kscreen-doctor"):
        return False, "kscreen-doctor fehlt."
    erkannt = monitore_erkennen()
    if not erkannt:
        return False, "Keine Monitore erkannt."
    args, notizen = [], []
    for w, a in zip(wuensche, monitore_zuordnen(wuensche, erkannt)):
        if not a:
            notizen.append(f"„{w.get('modell')}“ nicht angeschlossen")
            continue
        if not w.get("aktiv", True):
            args.append(f"output.{a}.disable")
            continue
        args.append(f"output.{a}.enable")
        if w.get("aufloesung"):
            args.append(f"output.{a}.mode.{w['aufloesung']}@{int(w.get('hz', 60))}")
        if w.get("skalierung"):
            args.append(f"output.{a}.scale.{float(w['skalierung']):g}")
        args.append(f"output.{a}.rotation.{w.get('drehung', 'none') if w.get('drehung', 'none') != 'none' else 'normal'}")
        if w.get("position"):
            args.append(f"output.{a}.position.{int(w['position'][0])},{int(w['position'][1])}")
        if w.get("primaer"):
            args.append(f"output.{a}.priority.1")
    if not args:
        return False, "Keiner der Monitore aus dem Profil ist angeschlossen."
    rc, out = lauf(["kscreen-doctor", *args], timeout=60)
    if rc != 0:
        # ältere kscreen-doctor-Versionen kennen „normal“ nicht – mit „none“ erneut versuchen
        args = [x.replace(".rotation.normal", ".rotation.none") for x in args]
        rc, out = lauf(["kscreen-doctor", *args], timeout=60)
    text = "Monitore eingestellt" + (f" ({'; '.join(notizen)})" if notizen else "")
    return rc == 0, text if rc == 0 else f"Monitore: {out.strip()[-300:]}"


# ── Sound ───────────────────────────────────────────────────────────────────
def standard_ausgabe(suchbegriffe: list[str]) -> Ergebnis:
    rc, out = lauf(["env", "LC_ALL=C", "pactl", "-f", "json", "list", "sinks"], timeout=15)
    try:
        senken = json.loads(out)
        if not isinstance(senken, list):
            raise ValueError
    except ValueError:
        # Rückfall: Textausgabe (englisch erzwungen) – „Name:“ / „Description:“ je Ausgabe
        rc2, text_aus = lauf(["env", "LC_ALL=C", "pactl", "list", "sinks"], timeout=15)
        senken = []
        for zeile in text_aus.splitlines():
            z = zeile.strip()
            if z.startswith("Sink #"):
                senken.append({"name": "", "description": "", "properties": {}})
            elif senken and z.startswith("Name:"):
                senken[-1]["name"] = z.split(":", 1)[1].strip()
            elif senken and z.startswith("Description:"):
                senken[-1]["description"] = z.split(":", 1)[1].strip()
            elif senken and " = " in z:
                k, v = z.split(" = ", 1)
                senken[-1]["properties"][k.strip()] = v.strip().strip('"')
        senken = [s for s in senken if s["name"]]
        if not senken:
            grund = (out or text_aus or "").strip().splitlines()
            return False, "Soundgeräte nicht lesbar (pactl): " + (grund[-1][:200] if grund else f"Rückgabe {rc}/{rc2}")
    def text(s):
        return " ".join([s.get("name", ""), s.get("description", ""), json.dumps(s.get("properties", {}))]).lower()
    treffer = [s for s in senken if any(b.lower() in text(s) for b in suchbegriffe)]
    treffer.sort(key=lambda s: ("iec958" in s.get("name", "") or "digital" in text(s), s.get("name", "")))
    if not treffer:
        return False, "Standard-Soundgerät („" + "/".join(suchbegriffe) + "“) nicht gefunden."
    rc, out = lauf(["pactl", "set-default-sink", treffer[0]["name"]])
    return rc == 0, f"Standard-Soundausgabe: {treffer[0].get('description', treffer[0]['name'])}"


# ── Drucker ─────────────────────────────────────────────────────────────────
def drucker_einrichten(suche: str, name: str) -> Ergebnis:
    rc, out = lauf(["lpinfo", "-v"], timeout=60)
    uris = [z.split(None, 1)[1] for z in out.splitlines() if " " in z and suche.lower() in z.lower()]
    if not uris:
        return False, f"Drucker „{suche}“ nicht gefunden (eingeschaltet und im Netz/USB?)."
    uri = sorted(uris, key=lambda u: (not u.startswith(("ipp", "dnssd")), u))[0]
    modell = "everywhere"
    if uri.startswith("usb"):
        rc, out = lauf(["lpinfo", "-m"], timeout=60)
        passend = [z.split(None, 1)[0] for z in out.splitlines() if suche.lower() in z.lower()]
        if passend:
            modell = passend[0]
    ok, antwort = helfer({"aktion": "drucker", "uri": uri, "name": name, "modell": modell})
    return ok, "; ".join(antwort.get("meldungen", [])) or ("Drucker eingerichtet" if ok else "Drucker fehlgeschlagen")


# ── Laufwerke ───────────────────────────────────────────────────────────────
def blockgeraete() -> list[dict]:
    rc, out = lauf(["lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,UUID,MOUNTPOINTS,MODEL,PKNAME,RM,TRAN"])
    try:
        roh = json.loads(out)["blockdevices"]
    except (ValueError, KeyError):
        return []
    flach = []

    def gehen(liste, eltern=None):
        for d in liste:
            d["eltern"] = eltern
            flach.append(d)
            gehen(d.get("children", []), d)
    gehen(roh)
    return flach


def groesse(b: int | None) -> str:
    b = int(b or 0)
    return f"{b / 1e12:.1f} TB" if b >= 1e12 else f"{b / 1e9:.0f} GB"


def laufwerk_nach_bezeichnung(bezeichnung: str) -> dict | None:
    return next((d for d in blockgeraete() if (d.get("label") or "").lower() == bezeichnung.lower()), None)


def laufwerk_einbinden(uuid: str, name: str, besitzer: bool = False) -> tuple[bool, str, str]:
    ok, antwort = helfer({"aktion": "laufwerk-einbinden", "uuid": uuid, "name": name, "besitzer": besitzer})
    return ok, "; ".join(antwort.get("meldungen", [])), antwort.get("pfad", "")


def spiele_kandidaten() -> list[dict]:
    """Leere Platten (zum Formatieren) und ext4/btrfs-Partitionen außerhalb des Systems."""
    alle = blockgeraete()
    system = set()
    for d in alle:
        mps = [m for m in (d.get("mountpoints") or []) if m]
        if any(m in ("/", "/sysroot", "/boot", "/boot/efi", "/var", "/usr", "/etc") for m in mps):
            e = d
            while e.get("eltern"):
                e = e["eltern"]
            system.add(e["name"])
    out = []
    for d in alle:
        wurzel = d
        while wurzel.get("eltern"):
            wurzel = wurzel["eltern"]
        if wurzel["name"] in system or d.get("rm") or (d.get("tran") == "usb"):
            continue
        # nur echte Platten (SATA/NVMe/virtuell) – nie zram-Swap, Loop-Geräte, Kartenleser, optische Laufwerke
        if not re.match(r"^(sd[a-z]+|nvme\d+n\d+|vd[a-z]+)$", wurzel["name"]) or int(wurzel.get("size") or 0) < 16e9:
            continue
        if any(m == "[SWAP]" for m in (d.get("mountpoints") or [])):
            continue
        if d["type"] == "disk" and not d.get("children") and not d.get("fstype"):
            out.append({"art": "leer", "geraet": d["path"], "text": f"{d.get('model') or d['name']} – {groesse(d['size'])} "
                                                                 "– leer (wird formatiert)"})
        elif d["type"] == "part" and d.get("fstype") in ("ext4", "btrfs", "xfs"):
            out.append({"art": "partition", "uuid": d.get("uuid"), "label": d.get("label") or "",
                        "text": f"{wurzel.get('model') or wurzel['name']} – {d['name']} {d.get('fstype')} "
                                f"„{d.get('label') or 'ohne Namen'}“ – {groesse(d['size'])}"})
    return out


# ── Spiele-Bibliotheken ─────────────────────────────────────────────────────
def steam_libraryfolders() -> Path | None:
    for p in (DATA / "Steam/steamapps/libraryfolders.vdf", HOME / ".steam/steam/steamapps/libraryfolders.vdf",
              HOME / ".var/app/com.valvesoftware.Steam/data/Steam/steamapps/libraryfolders.vdf"):
        if p.exists():
            return p
    return None


def steam_bibliothek_eintragen(ordner: Path) -> Ergebnis:
    """Trägt die Linux-Spiele-SSD als Steam-Bibliothek ein. Ohne Steam-Daten: merken, später nachholen."""
    (ordner / "steamapps").mkdir(parents=True, exist_ok=True)
    marke = ordner / "libraryfolder.vdf"
    if not marke.exists():
        marke.write_text('"libraryfolder"\n{\n\t"contentid"\t\t"0"\n\t"label"\t\t"ROAT Spiele"\n}\n', encoding="utf-8")
    vdf = steam_libraryfolders()
    ROAT_CFG.mkdir(parents=True, exist_ok=True)
    (ROAT_CFG / "steam-bibliothek").write_text(str(ordner), encoding="utf-8")
    if vdf is None:
        return True, "Steam-Bibliothek vorbereitet – wird nach dem ersten Steam-Start automatisch eingetragen."
    if lauf(["pgrep", "-x", "steam"])[0] == 0:
        return True, "Steam läuft – Bibliothek wird beim nächsten Anmelden eingetragen (Steam vorher schließen)."
    text = vdf.read_text(encoding="utf-8", errors="ignore")
    if f'"{ordner}"' in text:
        return True, "Steam-Bibliothek ist bereits eingetragen."
    nummern = [int(n) for n in re.findall(r'^\t"(\d+)"\s*$', text, re.M)]
    neu = max(nummern, default=0) + 1
    eintrag = (f'\t"{neu}"\n\t{{\n\t\t"path"\t\t"{ordner}"\n\t\t"label"\t\t"ROAT Spiele"\n'
               f'\t\t"contentid"\t\t"0"\n\t\t"totalsize"\t\t"0"\n\t\t"apps"\n\t\t{{\n\t\t}}\n\t}}\n')
    ende = text.rstrip().rfind("}")
    if ende < 0:
        return False, "libraryfolders.vdf hat ein unbekanntes Format."
    shutil.copy2(vdf, vdf.with_suffix(".vdf.roat-sicherung"))
    vdf.write_text(text[:ende] + eintrag + text[ende:], encoding="utf-8")
    return True, f"Steam-Bibliothek eingetragen: {ordner}"


def heroic_lutris_pfad(ordner: Path) -> Ergebnis:
    meldungen = []
    heroic = HOME / ".var/app/com.heroicgameslauncher.hgl/config/heroic/config.json"
    ziel = ordner / "Heroic"
    ziel.mkdir(parents=True, exist_ok=True)
    try:
        daten = json.loads(heroic.read_text(encoding="utf-8")) if heroic.exists() else {}
        daten.setdefault("defaultSettings", {})["defaultInstallPath"] = str(ziel)
        heroic.parent.mkdir(parents=True, exist_ok=True)
        heroic.write_text(json.dumps(daten, indent=2), encoding="utf-8")
        meldungen.append("Heroic")
    except (OSError, ValueError) as e:
        meldungen.append(f"Heroic nicht möglich ({e})")
    lutris = HOME / ".config/lutris/system.yml"
    lziel = ordner / "Lutris"
    lziel.mkdir(parents=True, exist_ok=True)
    try:
        text = lutris.read_text(encoding="utf-8") if lutris.exists() else "system:\n"
        if re.search(r"^\s+game_path:", text, re.M):
            text = re.sub(r"^(\s+game_path:).*$", rf"\1 {lziel}", text, flags=re.M)
        else:
            text = text.replace("system:\n", f"system:\n  game_path: {lziel}\n", 1)
        lutris.parent.mkdir(parents=True, exist_ok=True)
        lutris.write_text(text, encoding="utf-8")
        meldungen.append("Lutris")
    except OSError as e:
        meldungen.append(f"Lutris nicht möglich ({e})")
    return True, "Spiele-Ordner gesetzt: " + ", ".join(meldungen)


# ── Dolphin-Seitenleiste ────────────────────────────────────────────────────
STANDARD_ORTE = [("Persönlicher Ordner", f"file://{HOME}", "user-home"), ("Desktop", f"file://{HOME}/Desktop", "user-desktop"),
                 ("Dokumente", f"file://{HOME}/Documents", "folder-documents"),
                 ("Downloads", f"file://{HOME}/Downloads", "folder-downloads"),
                 ("Bilder", f"file://{HOME}/Pictures", "folder-pictures"), ("Musik", f"file://{HOME}/Music", "folder-music"),
                 ("Videos", f"file://{HOME}/Videos", "folder-videos"), ("Netzwerk", "remote:/", "folder-network"),
                 ("Papierkorb", "trash:/", "user-trash")]


def orte_hinzufuegen(eintraege: list[tuple[str, str, str]]) -> Ergebnis:
    """[(titel, pfad, symbol)] in ~/.local/share/user-places.xbel eintragen (vorhandene bleiben)."""
    datei = DATA / "user-places.xbel"
    def bm(titel, href, symbol):
        return (f' <bookmark href="{sx.escape(href)}">\n  <title>{sx.escape(titel)}</title>\n  <info>\n'
                f'   <metadata owner="http://freedesktop.org">\n    <bookmark:icon name="{symbol}"/>\n   </metadata>\n'
                f'   <metadata owner="http://www.kde.org"><ID>roat-{abs(hash(href)) % 10**8}</ID></metadata>\n'
                f'  </info>\n </bookmark>\n')
    if datei.exists():
        text = datei.read_text(encoding="utf-8")
    else:
        text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xbel>\n<xbel xmlns:bookmark="http://www.freedesktop.org/standards/'
                'desktop-bookmarks" xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info" '
                'xmlns:kdepriv="http://www.kde.org/kdepriv">\n')
        text += "".join(bm(t, h, s) for t, h, s in STANDARD_ORTE) + "</xbel>\n"
    neu = 0
    for titel, pfad, symbol in eintraege:
        href = "file://" + pfad if pfad.startswith("/") else pfad
        if f'href="{sx.escape(href)}"' in text:
            continue
        text = text.replace("</xbel>", bm(titel, href, symbol) + "</xbel>", 1)
        neu += 1
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(text, encoding="utf-8")
    return True, f"{neu} Einträge in der Dateimanager-Seitenleiste ergänzt"


# ── Netzlaufwerke ───────────────────────────────────────────────────────────
def netzlaufwerke(server: str, freigaben: list[dict], benutzer: str, passwort: str) -> Ergebnis:
    auftrag = {"aktion": "netzlaufwerke", "server": server, "freigaben": freigaben}
    if benutzer:
        auftrag.update({"benutzer": benutzer, "passwort": passwort})
    ok, antwort = helfer(auftrag)
    meldung = "; ".join(antwort.get("meldungen", []))
    if ok:
        orte_hinzufuegen([(e["name"], e["pfad"], "folder-network") for e in antwort.get("netzlaufwerke", [])])
    return ok, meldung


# ── Sonstiges ───────────────────────────────────────────────────────────────
def hintergrund(bild: Path) -> Ergebnis:
    ziel = DATA / "wallpapers" / ("roat-profil-hintergrund" + bild.suffix.lower())
    ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(bild, ziel)
    rc, out = lauf(["plasma-apply-wallpaperimage", str(ziel)])
    sperr = HOME / ".config/kscreenlockerrc"
    try:
        c = configparser.RawConfigParser(strict=False)
        c.optionxform = str
        c.read(sperr)
        g = "Greeter][Wallpaper][org.kde.image][General"
        if not c.has_section(g):
            c.add_section(g)
        c.set(g, "Image", f"file://{ziel}")
        with open(sperr, "w") as f:
            c.write(f, space_around_delimiters=False)
    except (OSError, configparser.Error):
        pass
    return rc == 0, "Hintergrundbild gesetzt" if rc == 0 else f"Hintergrund: {out.strip()[-200:]}"


def akzentfarbe(farbe: str) -> Ergebnis:
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", farbe):
        return False, "Ungültige Farbe"
    rc, out = lauf(["plasma-apply-colorscheme", "--accent-color", farbe])
    return rc == 0, f"Akzentfarbe {farbe}"


def winamp_installieren(installer: Path) -> Ergebnis:
    if not shutil.which("wine"):
        return False, "Wine fehlt im Image – Winamp kann nicht installiert werden."
    prefix = DATA / "roat" / "winamp"
    prefix.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all", WINEDLLOVERRIDES="mscoree,mshtml=")
    try:
        try:
            # Erster Start legt die ganze Wine-Umgebung an – kann dauern; ein Zeitablauf ist kein Abbruchgrund.
            subprocess.run(["wine", "wineboot", "-i"], env=env, capture_output=True, timeout=900)
        except subprocess.TimeoutExpired:
            pass
        r = subprocess.run(["wine", str(installer), "/S"], env=env, capture_output=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"Winamp: {e}"
    exe = next(iter(prefix.glob("drive_c/Program Files*/Winamp/winamp.exe")), None)
    if not exe:
        return False, f"Winamp-Installation nicht gefunden (Wine-Rückgabe {r.returncode})."
    eintrag = DATA / "applications" / "roat-winamp.desktop"
    eintrag.parent.mkdir(parents=True, exist_ok=True)
    eintrag.write_text("[Desktop Entry]\nType=Application\nName=Winamp 2.81\nComment=Musik abspielen (über Wine)\n"
                       f"Exec=env WINEPREFIX={prefix} WINEDEBUG=-all wine \"{exe}\" %F\n"
                       "Icon=audio-x-generic\nCategories=X-ROAT-Software;\nMimeType=audio/mpeg;audio/x-mp3;\n"
                       "StartupWMClass=winamp.exe\n", encoding="utf-8")
    return True, "Winamp 2.81 installiert (Startmenü → ROAT Software)"


def pin_setzen(pin: str) -> Ergebnis:
    rc, out = lauf(["pkexec", "/usr/libexec/roat/pin-setzen", getpass.getuser()], eingabe=pin, timeout=300)
    return rc == 0, out.strip() or ("PIN gespeichert" if rc == 0 else "PIN nicht gespeichert")


def pin_vorhanden() -> bool:
    return Path(f"/var/lib/roat/pin/{getpass.getuser()}").exists()


# ── Bei jeder Anmeldung (schnell, still) ────────────────────────────────────
def benutzer_vorgaben() -> None:
    """Firewall-Ereignisse in eine Datei (für ROAT Defender) und ausstehende Steam-Bibliothek nachtragen."""
    cfg = HOME / ".config" / "opensnitch" / "settings.conf"
    try:
        c = configparser.RawConfigParser(strict=False)
        c.optionxform = str
        c.read(cfg)
        if not c.has_section("database"):
            c.add_section("database")
        if c.get("database", "type", fallback="0") != "1":
            db = DATA / "opensnitch" / "ereignisse.db"
            db.parent.mkdir(parents=True, exist_ok=True)
            c.set("database", "type", "1")
            c.set("database", "file", str(db))
            cfg.parent.mkdir(parents=True, exist_ok=True)
            with open(cfg, "w") as f:
                c.write(f, space_around_delimiters=False)
    except (OSError, configparser.Error):
        pass
    offen = ROAT_CFG / "steam-bibliothek"
    if offen.exists() and steam_libraryfolders():
        ordner = Path(offen.read_text(encoding="utf-8").strip())
        if ordner.is_dir() and lauf(["pgrep", "-x", "steam"])[0] != 0:
            ok, _ = steam_bibliothek_eintragen(ordner)
            if ok and f'"{ordner}"' in steam_libraryfolders().read_text(encoding="utf-8", errors="ignore"):
                offen.unlink(missing_ok=True)


def fertig_markieren() -> None:
    ROAT_CFG.mkdir(parents=True, exist_ok=True)
    (ROAT_CFG / "einrichtung-fertig").write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")


def ist_fertig() -> bool:
    return (ROAT_CFG / "einrichtung-fertig").exists()
