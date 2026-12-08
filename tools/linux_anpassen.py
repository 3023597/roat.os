#!/usr/bin/env python3
"""Passt Fotoalbum.py und HappyView.py für ROAT OS (Linux) an – kleine, nachvollziehbare Änderungen.

Aufruf:  python3 tools/linux_anpassen.py <original.py> <ziel.py>
Jede Änderung sucht eine genaue Textstelle; fehlt sie, bricht das Skript ab (statt still falsch zu patchen).
Geändert wird nur, was unter Linux sonst nicht ginge:
  1. Netzlaufwerke erkennen (SMB/NFS-Freigaben unter /proc/self/mountinfo) – wie GetDriveType unter Windows
  2. „Als Desktophintergrund“ über Plasma (plasma-apply-wallpaperimage)
  3. „Im Dateimanager zeigen“ markiert die Datei in Dolphin
"""
import sys

NETZ_HILFE = '''_NETZ_FS = {"cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "fuse.gvfsd-fuse", "fuse.rclone", "9p"}


def _linux_netzpfad(path):
    """ROAT OS: liegt der Pfad auf einer Netzwerkfreigabe (SMB/NFS)? Linux-Gegenstück zu GetDriveTypeW."""
    try:
        p = os.path.realpath(path)
        if p.startswith("/var/mnt/netz/") or p.startswith("/run/user/") and "/gvfs/" in p:
            return True
        best, fs = "", ""
        with open("/proc/self/mountinfo", encoding="utf-8") as f:
            for line in f:
                teile = line.split()
                if "-" not in teile:
                    continue
                mp = teile[4].replace("\\\\040", " ")
                typ = teile[teile.index("-") + 1]
                if (p == mp or p.startswith(mp.rstrip("/") + "/")) and len(mp) >= len(best):
                    best, fs = mp, typ
        return fs in _NETZ_FS
    except Exception:
        return False


def is_network_path(path):'''

TAPETE_ALT = '''    if sys.platform != "win32":
        return "Der Desktophintergrund kann nur unter Windows gesetzt werden."'''
TAPETE_NEU = '''    if sys.platform != "win32":                              # ROAT OS: Plasma-Hintergrund
        try:
            img = load_full_image(path, rot).convert("RGB")
            ordner = os.path.join(str(Path.home()), ".local", "share", "wallpapers")
            os.makedirs(ordner, exist_ok=True)
            for alt in os.listdir(ordner):
                if alt.startswith(APP_NAME.lower() + "_hintergrund_"):
                    try:
                        os.remove(os.path.join(ordner, alt))
                    except OSError:
                        pass
            target = os.path.join(ordner, f"{APP_NAME.lower()}_hintergrund_{int(time.time())}.jpg")
            img.save(target, "JPEG", quality=95)
            r = subprocess.run(["plasma-apply-wallpaperimage", target], capture_output=True, text=True, timeout=30)
            return None if r.returncode == 0 else (r.stderr.strip() or "Plasma hat den Hintergrund nicht übernommen.")
        except Exception as ex:
            return str(ex)'''

ZEIGEN_ALT = '''        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])'''
ZEIGEN_NEU = '''        elif shutil.which("dolphin"):                     # ROAT OS: Datei in Dolphin markieren
            subprocess.Popen(["dolphin", "--select", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])'''


def ersetzen(text: str, alt: str, neu: str, wo: str) -> str:
    if text.count(alt) != 1:
        raise SystemExit(f"Stelle für „{wo}“ nicht eindeutig gefunden ({text.count(alt)}×) – Original geändert?")
    return text.replace(alt, neu)


def main() -> None:
    quelle, ziel = sys.argv[1], sys.argv[2]
    text = open(quelle, encoding="utf-8").read()
    text = ersetzen(text, "def is_network_path(path):", NETZ_HILFE, "Netzlaufwerk-Hilfsfunktion")
    text = ersetzen(text, '''    if sys.platform != "win32":
        return False
    try:
        p = os.path.abspath(path)''', '''    if sys.platform != "win32":
        return _linux_netzpfad(path)
    try:
        p = os.path.abspath(path)''', "Netzlaufwerk-Erkennung")
    text = ersetzen(text, TAPETE_ALT, TAPETE_NEU, "Desktophintergrund")
    text = ersetzen(text, ZEIGEN_ALT, ZEIGEN_NEU, "Im Dateimanager zeigen")
    if "\nimport shutil" not in text:
        text = ersetzen(text, "\nimport sqlite3\n", "\nimport shutil\nimport sqlite3\n", "import shutil")
    open(ziel, "w", encoding="utf-8").write(text)
    print(f"{ziel}: angepasst")


if __name__ == "__main__":
    main()
