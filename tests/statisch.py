#!/usr/bin/env python3
"""Statische Prüfungen für ROAT OS (laufen in GitHub Actions vor jedem Bau und lokal).

* Shell-Skripte: bash -n und shellcheck
* JSON-Dateien (Firewall-Regeln, Richtlinien): gültig
* Workflows: yamllint
* Startmenü-Einträge: desktop-file-validate
* Python: kompilierbar
* Datenschutz: keine persönlichen Daten im Repository (Heimnetz, Server, Adresse …)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
FEHLER: list[str] = []


def fehler(text: str) -> None:
    FEHLER.append(text)
    print("FEHLER:", text)


def dateien(*muster: str) -> list[Path]:
    out: list[Path] = []
    for m in muster:
        out += [p for p in WURZEL.glob(m) if p.is_file() and ".git/" not in str(p)]
    return sorted(set(out))


def ist_shell(p: Path) -> bool:
    try:
        kopf = p.open("rb").readline()
    except OSError:
        return False
    return kopf.startswith(b"#!") and (b"bash" in kopf or kopf.strip().endswith(b"/sh"))


def ist_python(p: Path) -> bool:
    if p.suffix == ".py":
        return True
    try:
        return p.open("rb").readline().startswith(b"#!") and b"python" in p.open("rb").readline()
    except OSError:
        return False


def shell() -> None:
    kandidaten = [p for p in dateien("build_files/*.sh", "system_files/**/*", "apps/bin/*", "apps/optional/*")
                  if ist_shell(p)]
    for p in kandidaten:
        r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
        if r.returncode:
            fehler(f"Syntax {p.relative_to(WURZEL)}: {r.stderr.strip()}")
    if shutil.which("shellcheck"):
        r = subprocess.run(["shellcheck", "-S", "warning", "-x", *map(str, kandidaten)], capture_output=True, text=True,
                           cwd=WURZEL)
        if r.returncode:
            fehler("shellcheck:\n" + r.stdout[-4000:])
    print(f"Shell: {len(kandidaten)} Skripte geprüft")


def json_dateien() -> None:
    n = 0
    for p in dateien("**/*.json"):
        if "/web/" in str(p) or "/bin/" in str(p) or "/obj/" in str(p):
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
            n += 1
        except ValueError as e:
            fehler(f"JSON {p.relative_to(WURZEL)}: {e}")
    regeln = list((WURZEL / "system_files/etc/opensnitchd/rules").glob("*.json"))
    for p in regeln:
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("name") != p.stem or r.get("action") not in ("allow", "deny", "reject"):
            fehler(f"Firewall-Regel {p.name}: Name/Aktion stimmt nicht")
    cfg = json.loads((WURZEL / "system_files/etc/opensnitchd/default-config.json").read_text())
    if cfg.get("DefaultAction") != "deny":
        fehler("OpenSnitch: Standardaktion ist nicht „deny“")
    print(f"JSON: {n} Dateien, {len(regeln)} Firewall-Regeln")


def yaml() -> None:
    if not shutil.which("yamllint"):
        print("yamllint fehlt – übersprungen")
        return
    r = subprocess.run(["yamllint", "-d", "{extends: relaxed, rules: {line-length: {max: 200}}}", ".github/workflows"],
                       capture_output=True, text=True, cwd=WURZEL)
    if r.returncode:
        fehler("yamllint:\n" + r.stdout)
    print("YAML: Workflows geprüft")


def desktop() -> None:
    eintraege = dateien("apps/desktop/*.desktop", "apps/desktop/autostart/*.desktop")
    if shutil.which("desktop-file-validate"):
        for p in eintraege:
            r = subprocess.run(["desktop-file-validate", str(p)], capture_output=True, text=True)
            if r.returncode:
                fehler(f"{p.name}: {r.stdout.strip()}")
    for p in eintraege:
        if "autostart" not in str(p) and p.name != "roat-teamviewer.desktop" and "X-ROAT-Software" not in p.read_text():
            fehler(f"{p.name}: fehlt im Startmenü-Ordner „ROAT Software“")
    print(f"Startmenü: {len(eintraege)} Einträge")


def python() -> None:
    n = 0
    for p in dateien("**/*"):
        if "/web/" in str(p) or ".git" in p.parts or not ist_python(p):
            continue
        r = subprocess.run([sys.executable, "-m", "py_compile", str(p)], capture_output=True, text=True)
        if r.returncode:
            fehler(f"Python {p.relative_to(WURZEL)}: {r.stderr.strip()}")
        n += 1
    for c in WURZEL.rglob("__pycache__"):
        shutil.rmtree(c, ignore_errors=True)
    print(f"Python: {n} Dateien kompiliert")


# Persönliche Daten, die laut Briefing nie ins öffentliche Repository dürfen
VERBOTEN = [
    (re.compile(r"192\.168\.178\.\d"), "Heimnetz-Adresse"),
    (re.compile(r"\\\\Server\\[a-z]\b", re.I), "Servername mit Freigabe"),
    (re.compile(r"//Server/[a-z]\b"), "Server-Freigabe"),
***REMOVED***
***REMOVED***
    (re.compile(r"-----BEGIN (ENCRYPTED )?(SIGSTORE |COSIGN )?PRIVATE KEY"), "privater Schlüssel"),
]
AUSNAHMEN = {"tests/statisch.py"}


def datenschutz() -> None:
    n = 0
    for p in dateien("**/*"):
        rel = str(p.relative_to(WURZEL))
        if rel in AUSNAHMEN or p.suffix.lower() in (".png", ".jpg", ".ico", ".woff2", ".jxl", ".svg"):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        n += 1
        for muster, was in VERBOTEN:
            if muster.search(text):
                fehler(f"Datenschutz: {was} in {rel}")
    print(f"Datenschutz: {n} Dateien durchsucht")


def main() -> int:
    for pruefung in (shell, json_dateien, yaml, desktop, python, datenschutz):
        pruefung()
    if FEHLER:
        print(f"\n{len(FEHLER)} Fehler.")
        return 1
    print("\nAlle statischen Prüfungen bestanden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
