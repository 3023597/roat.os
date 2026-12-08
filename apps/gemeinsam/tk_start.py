"""ROAT OS – Starthilfe für Roberts Tkinter-Programme (Fotoalbum, HappyView).

Unter Windows sorgt SetProcessDpiAwareness für scharfe, richtig große Fenster. Unter Linux (XWayland)
übernimmt das diese Starthilfe: Tk bekommt die Skalierung, die KDE für ältere Programme meldet (Xft.dpi),
z. B. 110 dpi bei 115 % auf dem 4K-Fernseher. Danach läuft das Programm unverändert.

Aufruf:  python tk_start.py <programm.py> [argumente …]
"""
from __future__ import annotations

import os
import runpy
import subprocess
import sys


def xft_dpi() -> float | None:
    """DPI, die Plasma für X11-Programme setzt (Systemeinstellungen → Anzeige → Skalierung)."""
    wert = os.environ.get("ROAT_TK_DPI")
    if wert:
        try:
            return float(wert)
        except ValueError:
            pass
    try:
        r = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=3)
        for zeile in r.stdout.splitlines():
            if zeile.startswith("Xft.dpi:"):
                return float(zeile.split(":", 1)[1].strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def tk_skalierung_einbauen() -> None:
    import tkinter

    dpi = xft_dpi()
    if not dpi or dpi < 48 or dpi > 480:
        return
    original_init = tkinter.Tk.__init__

    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            self.tk.call("tk", "scaling", dpi / 72.0)
        except tkinter.TclError:
            pass

    tkinter.Tk.__init__ = init


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Aufruf: tk_start.py <programm.py> [argumente …]")
    programm = os.path.abspath(sys.argv[1])
    sys.argv = [programm] + sys.argv[2:]
    os.environ.setdefault("GDK_BACKEND", "x11")
    tk_skalierung_einbauen()
    sys.path.insert(0, os.path.dirname(programm))
    runpy.run_path(programm, run_name="__main__")


if __name__ == "__main__":
    main()
