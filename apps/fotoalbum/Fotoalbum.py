#!/usr/bin/env python3
"""
Fotoalbum – eine Windows-Fotos-ähnliche App (Tkinter + Pillow)
Autor: Für Robert

Bedienung
  Klick auf ein Bild ............ Vollbild-Ansicht
      ← / →  (oder Leertaste / Rück)  = vorheriges / nächstes Bild
      Mausrad = Zoom, Ziehen = Verschieben, Esc oder Doppelklick = Schließen
  Rechtsklick auf Bild/Video .... Kontextmenü (wie Windows-Fotoanzeige)
  Buttonleiste unter dem Bild ... Zoom, Anpassen, Zurück, Diashow, Weiter, Drehen, Papierkorb, rotes X = Schließen
  F5 ............................ Diashow (Klick = nächstes Bild, Leertaste = Pause, +/− = Anzeigedauer)
  Klick auf ein Video (▶) ....... Videoplayer
      Leertaste = Pause/Weiter, ← / → = 5 s springen (Umschalt: 30 s)
      ↑ / ↓ oder Mausrad = Lautstärke, M = Ton aus, F / Doppelklick = Vollbild
      Bild↑ / Bild↓ = vorheriges / nächstes Medium, I = Infos, Esc = Schließen
      Strg+D = Statistik (Ausgabeart, Bildrate, Zeichenzeit) – zum Prüfen der Wiedergabe
  Mausrad ....................... Raster scrollen
  Strg + Mausrad ................ Vorschaugröße ändern (oder Regler oben)
  Jahres-Leiste (rechts) ........ Klick = zum Jahr springen, Ziehen = scrollen
  Bild↑ / Bild↓ / Pos1 / Ende ... Raster blättern
  Strg+R ........................ Ordner neu einlesen (Rechtsklick auf „Aktualisieren“: Zwischenspeicher leeren)

Reihenfolge
  Schalter oben rechts über der Jahresleiste: „Älteste zuerst“ ↔ „Neueste zuerst“ (wird gemerkt).

Doppelte
  Schalter „Doppelte ausblenden“ (Kopfzeile): Bilder/Videos mit identischem Inhalt erscheinen nur einmal – und zwar die
  Datei, die zuerst da war (Erstellungsdatum, dann Änderungsdatum, dann Reihenfolge der Ordner). Gleiche Größe → grobe
  Prüfsumme (Anfang/Ende) → bis 16 MB ganze Datei, bei größeren Videos Anfang/Mitte/Ende. Prüfsummen stehen im
  Zwischenspeicher (nur beim ersten Mal dauert es). Es wird nichts gelöscht oder verändert.

Aufnahmejahr
  Reihenfolge der Quellen: EXIF-/Video-Datum → Änderungsdatum der Datei → (nur wenn beides unmöglich ist, z. B. 2100
  von einer Kamera ohne gestellte Uhr) ein Jahr im Dateinamen („Maike_2011_008.JPG“, „IMG_20051231_1.jpg“) bzw. in den
  zwei nächsten Ordnernamen.

Windows
  Als .exe legt das Programm einen Startmenü-Eintrag „Fotoalbum“ an (→ „An Start anheften“) und teilt der Taskleiste
  Symbol und Startbefehl mit (→ angeheftetes Symbol behält das Logo). Fehler landen in ~/.fotoalbum_fehler.log.

Favoriten
  H ............................. Bild/Video als Favorit markieren bzw. entfernen (im Vollbild, in der Diashow, im Player)
  ♥ in der Buttonleiste ......... dasselbe per Klick;  Rechtsklick-Menü: „Als Favorit markieren / Aus Favoriten entfernen“
  „♥ Favoriten“ (oben links) .... zeigt nur die Favoriten; nochmal klicken (oder einen Ordner wählen) = alles
  Gespeichert in ~/.fotoalbum_favorites.json (bleibt auch erhalten, wenn der Zwischenspeicher geleert wird).

Abgleich beim Start
  Die zuletzt hinzugefügten Ordner (samt Unterordnern) werden beim Start mit dem gespeicherten Index verglichen
  (Pfad, Änderungsdatum, Größe): neue Dateien kommen dazu, gelöschte verschwinden, geänderte werden neu gelesen.
  Danach erscheint unten rechts für ca. 5 s eine Meldung, z. B. „Sync abgeschlossen: +23 neue Bilder, 1 gelöscht,
  2 geändert.“ (nur wenn sich etwas geändert hat; Klick darauf schließt sie).

Offline & Sicherheit
  Das Programm arbeitet vollständig offline (alle Netzwerkfunktionen von Python sind gesperrt).
  Start mit  --readonly  (oder "read_only": true in der Konfiguration) = Löschen ist gesperrt.
  Zwischenspeicher (Index + Vorschaubilder): %LOCALAPPDATA%/Fotoalbum/cache.db – nur lokal, jederzeit löschbar.
"""

import ctypes
import gc
import hashlib
import json
import math
import os
import queue
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from array import array
from bisect import bisect_right
from collections import OrderedDict, deque
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, wait as _fwait, FIRST_COMPLETED
from io import BytesIO
from operator import itemgetter
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont
from PIL import Image, ImageTk, ImageOps, ImageChops, ImageDraw, ExifTags, UnidentifiedImageError

# ──────────────────────────────────────────────
#  OFFLINE-BETRIEB
#  Das Fotoalbum braucht kein Internet und baut nie eine Verbindung auf. Zusätzlich wird jede
#  Socket-Funktion von Python gesperrt: Selbst wenn in einer Bibliothek eine Schwachstelle
#  stecken sollte, kann dieser Prozess nichts senden und nichts nachladen.
#  Netzwerkordner (\\Server\Freigabe) funktionieren trotzdem – sie stellt Windows wie ein
#  normales Laufwerk bereit, das geht nicht über Python-Sockets.
# ──────────────────────────────────────────────
import socket as _socket


class NetworkBlocked(PermissionError):
    """Wird ausgelöst, sobald irgendein Code versucht, das Netzwerk zu benutzen."""


def _net_blocked(*_args, **_kwargs):
    raise NetworkBlocked("Netzwerkzugriff ist gesperrt – das Fotoalbum arbeitet ausschließlich offline.")


def lock_network():
    base = _socket.socket

    class _BlockedSocket(base):                      # jede Socket-Erzeugung scheitert
        def __init__(self, *args, **kwargs):
            _net_blocked()

    for mod in (_socket, sys.modules.get("_socket")):
        if mod is None:
            continue
        for name in ("create_connection", "create_server", "getaddrinfo", "gethostbyname",
                     "gethostbyname_ex", "gethostbyaddr", "getnameinfo", "socketpair", "fromfd",
                     "getfqdn"):
            if hasattr(mod, name):
                setattr(mod, name, _net_blocked)
        mod.socket = _BlockedSocket


lock_network()


# Bilder werden nur in den erwarteten Formaten geöffnet (kein Umweg über Ghostscript/EPS & Co.),
# FFmpeg darf ausschließlich lokale Dateien lesen (keine http-/rtsp-/tcp-Adressen in Wiedergabelisten).
_OPEN_FORMATS = None                # wird beim ersten Öffnen aus den installierten Pillow-Plugins gebildet
_AV_OPTIONS = {"protocol_whitelist": "file"}


def open_image(path):
    global _OPEN_FORMATS
    if _OPEN_FORMATS is None:
        Image.init()                    # (MPO-Kamerabilder werden vom JPEG-Plugin erkannt)
        _OPEN_FORMATS = [f for f in ("JPEG", "PNG", "BMP", "DIB", "GIF", "TIFF", "WEBP", "ICO")
                         if f in Image.OPEN] or False
    if not _OPEN_FORMATS:
        return Image.open(path)
    try:
        return Image.open(path, formats=_OPEN_FORMATS)
    except KeyError:                    # kein erlaubtes Format erkannt
        raise UnidentifiedImageError("Kein unterstütztes Bildformat: " + str(path)) from None
    except TypeError:                   # sehr alte Pillow-Version ohne formats=
        return Image.open(path)


def av_open_raw(path):
    return av.open(path, options=_AV_OPTIONS)


_AV_SLOTS = threading.BoundedSemaphore(3)       # höchstens 3 Videodateien gleichzeitig öffnen/dekodieren


@contextmanager
def av_open(path):
    """Container für kurze Hintergrundjobs (Aufnahmedatum, Vorschau, Infos). Die Begrenzung schützt vor
    Speicherhunger und Abstürzen im FFmpeg-Teil, wenn Dutzende Threads gleichzeitig Videos von einer
    langsamen Netzwerkfreigabe öffnen."""
    with _AV_SLOTS:
        ct = av_open_raw(path)
        try:
            yield ct
        finally:
            ct.close()


# Videos: PyAV (FFmpeg) und sounddevice sind optional – ohne sie öffnen sich Videos im Standard-Player.
try:
    import av
    try:
        av.logging.set_level(av.logging.FATAL)
    except Exception:
        pass
except Exception:
    av = None
try:
    import audioop              # C-schnelle Lautstärke im Ton-Callback (bis Python 3.12 vorhanden)
except Exception:
    audioop = None
try:
    import sounddevice as sd
except Exception:               # auch OSError, wenn PortAudio fehlt
    sd = None

# ──────────────────────────────────────────────
#  KONSTANTEN & FARBEN
# ──────────────────────────────────────────────
APP_NAME = "Fotoalbum"
CONFIG_FILE = os.path.join(str(Path.home()), ".fotoalbum_config.json")
ERROR_LOG = os.path.join(str(Path.home()), ".fotoalbum_fehler.log")          # Fehler-/Absturzprotokoll
FAV_FILE = os.path.join(str(Path.home()), ".fotoalbum_favorites.json")     # Favoriten (getrennt vom löschbaren Zwischenspeicher)
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.tif', '.webp', '.ico'}
VIDEO_EXTS = {'.mp4', '.m4v', '.mov', '.avi', '.mkv', '.wmv', '.mpg', '.mpeg', '.mpe', '.webm',
              '.flv', '.3gp', '.3g2', '.mts', '.m2ts', '.vob', '.ogv', '.asf', '.divx'}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS
MIN_THUMB, MAX_THUMB = 60, 480            # Vorschaugröße (logische Pixel bei 96 DPI)

Image.MAX_IMAGE_PIXELS = 400_000_000      # große Panoramen nicht als "Bombe" abweisen

THEMES = {
    # Zurückhaltender Verlauf: zwei Blau-Grau-Töne (dunkel) bzw. warmes Weiß in kühles Blaugrau (hell)
    "dark": {
        "grad1":         "#0e131a",
        "grad2":         "#2a3441",
        "bg":            "#151b24",
        "bg_secondary":  "#19202a",
        "bg_tertiary":   "#263140",
        "fg":            "#e8edf3",
        "fg_secondary":  "#9aa7b6",
        "accent":        "#6cb2eb",
        "accent_hover":  "#86c3f2",
        "selection":     "#2c5f9e",
        "border":        "#3a4757",
        "hover":         "#2a3646",
        "info_bg":       "#1b222c",
        "info_fg":       "#dfe5ec",
        "sidebar_bg":    "#19202a",
        "timeline_bg":   "#19202a",
        "scrollbar_bg":  "#3d4959",
        "scrollbar_tr":  "#566579",
        "tooltip_bg":    "#2a3646",
        "tooltip_fg":    "#ffffff",
        "button_bg":     "#2a3646",
        "button_fg":     "#e8edf3",
        "canvas_bg":     "#1b232d",
    },
    "light": {
        "grad1":         "#f8f5ef",
        "grad2":         "#d2dae6",
        "bg":            "#eceff4",
        "bg_secondary":  "#e4e8ef",
        "bg_tertiary":   "#f7f8fb",
        "fg":            "#1f2933",
        "fg_secondary":  "#55616f",
        "accent":        "#2a6db0",
        "accent_hover":  "#3b80c6",
        "selection":     "#b9d2ee",
        "border":        "#bcc6d3",
        "hover":         "#d6deea",
        "info_bg":       "#f4f6f9",
        "info_fg":       "#27323d",
        "sidebar_bg":    "#e9ecf1",
        "timeline_bg":   "#e9ecf1",
        "scrollbar_bg":  "#b4bfce",
        "scrollbar_tr":  "#94a3b6",
        "tooltip_bg":    "#d6deea",
        "tooltip_fg":    "#1f2933",
        "button_bg":     "#d6deea",
        "button_fg":     "#1f2933",
        "canvas_bg":     "#e3e8ef",
    }
}


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def make_gradient(size, c1, c2):
    """Weicher Diagonalverlauf (links oben c1 → rechts unten c2) mit feinem Rauschen gegen Farbstufen.
    Der Verlauf wird klein berechnet und hochskaliert – schnell auch auf 4K."""
    w, h = max(2, int(size[0])), max(2, int(size[1]))
    sw, sh = max(2, w // 4), max(2, h // 4)
    ramp = Image.linear_gradient("L")                       # 256×256, oben schwarz → unten weiß
    vert = ramp.resize((sw, sh), Image.BILINEAR)
    horiz = ramp.transpose(Image.ROTATE_90).resize((sw, sh), Image.BILINEAR)
    mask = ImageChops.add(vert, horiz, 2.0)
    small = Image.composite(Image.new("RGB", (sw, sh), c2), Image.new("RGB", (sw, sh), c1), mask)
    img = small.resize((w, h), Image.BICUBIC)
    noise = Image.effect_noise((w, h), 2.5)
    return ImageChops.add(img, Image.merge("RGB", (noise, noise, noise)), 1.0, -128)


# ──────────────────────────────────────────────
#  4K / DPI
# ──────────────────────────────────────────────
def enable_dpi_awareness():
    """Windows: DPI-Awareness einschalten – MUSS vor dem Erzeugen des Tk-Fensters
    passieren, sonst skaliert Windows das Fenster als Bitmap (unscharf)."""
    if sys.platform != "win32":
        return
    try:
        from ctypes import windll
    except Exception:
        return
    try:
        windll.shcore.SetProcessDpiAwareness(1)      # System-DPI-aware (Win 8.1 / 10)
    except Exception:
        try:
            windll.user32.SetProcessDPIAware()       # Fallback (Vista / 7)
        except Exception:
            pass


# ──────────────────────────────────────────────
#  KONFIGURATION
# ──────────────────────────────────────────────
def load_config():
    default = {
        "folders": [],
        "theme": "dark",
        "thumb_size": 160,          # logische Pixel (wird mit dem DPI-Faktor skaliert)
        "window_width": 1400,       # logische Pixel
        "window_height": 900,
        "last_folder_dir": str(Path.home()),
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                default.update(data)
        except Exception:
            pass
    if not isinstance(default.get("folders"), list):
        default["folders"] = []
    return default


def save_config(cfg):
    try:
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)
    except Exception:
        pass


# ──────────────────────────────────────────────
#  FAVORITEN  (~/.fotoalbum_favorites.json – bleibt erhalten, auch wenn der Zwischenspeicher geleert wird)
# ──────────────────────────────────────────────
def fav_key(path):
    return os.path.normcase(os.path.normpath(path))


def load_favorites(path=None):
    """{normierter Pfad: Pfad}. Eine beschädigte Datei wird zur Seite gelegt (.defekt), nicht überschrieben."""
    path = path or FAV_FILE
    favs = {}
    if not os.path.exists(path):
        return favs
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data.get("favorites", []) if isinstance(data, dict) else []
        for p in items:
            if isinstance(p, str) and p:
                favs[fav_key(p)] = p
    except Exception:
        try:
            os.replace(path, path + ".defekt")
        except OSError:
            pass
        return {}
    return favs


def save_favorites(favs, path=None):
    path = path or FAV_FILE
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "favorites": sorted(favs.values(), key=fav_key)}, f,
                      indent=1, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  PROGRAMM-ICON  (Fotoalbum.ico liegt neben dem Programm bzw. in der .exe-Ordnerstruktur)
# ──────────────────────────────────────────────
def app_icon_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (getattr(sys, "_MEIPASS", None), here, os.path.dirname(os.path.abspath(sys.executable))):
        if base:
            p = os.path.join(base, APP_NAME + ".ico")
            if os.path.isfile(p):
                return p
    return None


def apply_app_icon(root):
    """Titelleiste und Taskleiste zeigen das Logo (statt der Tk-Feder). Alle weiteren Fenster erben es."""
    path = app_icon_path()
    if not path:
        return False
    try:
        frames = []
        with Image.open(path, formats=["ICO"]) as ico:
            for size in sorted(ico.info.get("sizes") or [ico.size], reverse=True):
                ico.size = size
                ico.load()
                frames.append(ico.convert("RGBA").copy())
        root._app_icons = [ImageTk.PhotoImage(f) for f in frames]       # Referenz halten
        root.iconphoto(True, *root._app_icons)
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
#  BILD-HELFER (laufen teilweise in Worker-Threads – kein Tk-Zugriff!)
# ──────────────────────────────────────────────
_YEAR_RE = re.compile(r"^\s*(\d{4})")


def _valid_year(value):
    m = _YEAR_RE.match(str(value)) if value else None
    if m:
        year = int(m.group(1))
        if 1900 <= year <= datetime.now().year + 1:
            return year
    return None


def _exif_date(exif):
    """(rohes Datum, Quelle) aus den EXIF-Daten – oder (None, None)."""
    if not exif:
        return None, None
    candidates = []
    try:
        sub = exif.get_ifd(0x8769)                                  # Exif-IFD
        candidates += [(sub.get(36867), "Aufnahmedatum"),            # DateTimeOriginal
                       (sub.get(36868), "Digitalisierungsdatum")]    # DateTimeDigitized
    except Exception:
        pass
    candidates.append((exif.get(306), "EXIF-Änderungsdatum"))        # DateTime
    for val, source in candidates:
        if _valid_year(val):
            return str(val), source
    return None, None


def _format_exif_date(raw):
    """'2019:05:03 14:22:01' → '03.05.2019 14:22:01'"""
    m = re.match(r"^\s*(\d{4})[:\-](\d{2})[:\-](\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?", raw)
    if not m:
        return raw
    y, mo, d, h, mi, sec = m.groups()
    text = f"{d}.{mo}.{y}"
    if h:
        text += f" {h}:{mi}:{sec or '00'}"
    return text


def get_image_year_source(filepath):
    """(Jahr, Quelle): Aufnahmejahr aus den EXIF-/Video-Metadaten, sonst Änderungsdatum der Datei."""
    if is_video(filepath):
        if av is not None:
            try:
                with av_open(filepath) as ct:
                    year, _text = _video_creation(ct)
                if year:
                    return year, "Aufnahmedatum (Video-Metadaten)"
            except Exception:
                pass
    else:
        try:
            with open_image(filepath) as img:
                raw, source = _exif_date(img.getexif())
                if raw:
                    return _valid_year(raw), source
        except Exception:
            pass
    try:
        year, source = fallback_year(filepath, int(os.path.getmtime(filepath) * 1000))
        return year, source
    except Exception:
        return 2000, "unbekannt"


def get_image_year(filepath):
    return get_image_year_source(filepath)[0]


def _to_displayable(img):
    """Nur RGB/RGBA kann Tk sicher anzeigen."""
    if img.mode in ("RGB", "RGBA"):
        return img
    has_alpha = "A" in img.mode or img.info.get("transparency") is not None
    return img.convert("RGBA" if has_alpha else "RGB")


def make_thumbnail(path, px, rot=0):
    """Vorschaubild (max. px × px). Nutzt bei JPEG den schnellen Reduce-Decoder.
    rot = zusätzliche Drehung (Grad im Uhrzeigersinn), vom Nutzer per Menü eingestellt."""
    with open_image(path) as img:
        img.draft("RGB", (px, px))        # JPEG: gleich verkleinert dekodieren (viel schneller)
        img.thumbnail((px, px), Image.LANCZOS)
        img = ImageOps.exif_transpose(img)
        return _rotate_cw(_to_displayable(img).copy(), rot)


def load_full_image(path, rot=0):
    """Bild in voller Auflösung, EXIF-Drehung und Nutzer-Drehung angewendet."""
    with open_image(path) as im:
        im.load()
        img = ImageOps.exif_transpose(im)
        if img is im:
            img = im.copy()
    return _rotate_cw(_to_displayable(img), rot)


def fit_view(img, cw, ch):
    """Bild auf Fenstergröße gerechnet (Anzeige bei Zoom 1). Bei starker Verkleinerung erst schnell
    per Box-Filter vorreduzieren (reducing_gap) – 3–4× schneller bei Fotos mit 20+ Megapixeln."""
    s = min(cw / img.width, ch / img.height)
    out = (max(1, round(img.width * s)), max(1, round(img.height * s)))
    if out == img.size:
        return img
    if s < 1:
        return img.resize(out, Image.LANCZOS, reducing_gap=2.0)
    return img.resize(out, Image.BICUBIC)


# ──────────────────────────────────────────────
#  VIDEO-HELFER (laufen teilweise in Worker-Threads – kein Tk-Zugriff!)
# ──────────────────────────────────────────────
def is_video(path):
    return os.path.splitext(path)[1].lower() in VIDEO_EXTS


def fmt_duration(seconds):
    """83 → '1:23', 3725 → '1:02:05'"""
    try:
        s = int(round(float(seconds)))
    except (TypeError, ValueError):
        return ""
    if s < 0:
        return ""
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _container_duration(ct, vs=None):
    try:
        if ct.duration:
            return ct.duration / 1_000_000.0
    except Exception:
        pass
    try:
        if vs is not None and vs.duration and vs.time_base:
            return float(vs.duration * vs.time_base)
    except Exception:
        pass
    return None


def _frame_rotation(frame, stream):
    """Drehung in Grad (gegen den Uhrzeigersinn: 0/90/180/270) – z. B. bei Handy-Hochkantvideos."""
    rot = getattr(frame, "rotation", None) if frame is not None else None
    if rot is None:
        try:
            rot = -float(stream.metadata.get("rotate", 0))   # alte 'rotate'-Angabe: im Uhrzeigersinn
        except Exception:
            rot = 0
    try:
        rot = int(round(float(rot))) % 360
    except (TypeError, ValueError):
        rot = 0
    return rot if rot in (90, 180, 270) else 0


def _rotate_image(img, rot):
    if rot == 90:
        return img.transpose(Image.ROTATE_90)
    if rot == 180:
        return img.transpose(Image.ROTATE_180)
    if rot == 270:
        return img.transpose(Image.ROTATE_270)
    return img


def _video_creation(ct):
    """(Jahr, Anzeigetext) aus den Container-Metadaten (creation_time) – oder (None, None)."""
    try:
        raw = ct.metadata.get("creation_time")
    except Exception:
        raw = None
    m = re.match(r"^\s*(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})", str(raw)) if raw else None
    if not m:
        return None, None
    year = int(m.group(1))
    if not (1995 <= year <= datetime.now().year + 1):      # 1904/1970 = "nicht gesetzt"
        return None, None
    return year, f"{m.group(3)}.{m.group(2)}.{m.group(1)} {m.group(4)}:{m.group(5)}:{m.group(6)} (UTC)"


def make_video_thumbnail(path, px):
    """(Vorschaubild, Dauer in Sekunden) – ein Bild kurz nach dem Anfang (nicht das schwarze erste)."""
    if av is None:
        raise RuntimeError("PyAV nicht installiert")
    with av_open(path) as ct:
        vs = ct.streams.video[0]
        duration = _container_duration(ct, vs)
    target = min(duration * 0.1, 10.0) if duration else 0.0
    frame_img = None
    for seek_to in ((target, 0.0) if target > 0.5 else (0.0,)):      # zweiter Versuch: ohne Springen
        with av_open(path) as ct:
            vs = ct.streams.video[0]
            if seek_to > 0:
                try:
                    start = max(0.0, (ct.start_time or 0) / 1_000_000.0)
                    ct.seek(int((seek_to + start) / float(vs.time_base)), stream=vs, backward=True)
                except Exception:
                    pass
            try:
                for fr in ct.decode(vs):
                    rot = _frame_rotation(fr, vs)
                    try:
                        sar = float(fr.sample_aspect_ratio or vs.sample_aspect_ratio or 1)
                    except Exception:
                        sar = 1.0
                    if sar <= 0:
                        sar = 1.0
                    w = max(2, int(round(fr.width * sar)))
                    s = min(1.0, px / max(w, fr.height))
                    tw, th = max(2, int(w * s)), max(2, int(fr.height * s))
                    frame_img = fr.reformat(width=tw, height=th, format="rgb24").to_image()
                    break
            except Exception:
                frame_img = None
        if frame_img is not None:
            break
    if frame_img is None:
        raise RuntimeError("kein Bild gefunden")
    return _rotate_image(frame_img, rot), duration


def get_video_info(filepath):
    """Alle verfügbaren Daten eines Videos (Reihenfolge = Anzeige-Reihenfolge)."""
    year, source = get_image_year_source(filepath)
    info = {
        "Dateiname":         os.path.basename(filepath),
        "Typ":               "Video  (" + os.path.splitext(filepath)[1].upper().lstrip(".") + ")",
        "Aufgenommen":       "nicht in den Video-Metadaten vorhanden",
        "Einsortiert unter": f"{year}  (nach: {source})",
        "Datei erstellt":    "",
        "Datei geändert":    "",
        "Dauer":             "",
        "Auflösung":         "",
        "Bildrate":          "",
        "Videocodec":        "",
        "Ton":               "",
        "Bitrate":           "",
        "Container":         "",
        "Größe (MB)":        "",
        "Ordner":            os.path.dirname(filepath),
        "Pfad":              filepath,
    }
    try:
        info["Größe (MB)"] = f"{os.path.getsize(filepath) / (1024 * 1024):.2f}"
        info["Datei erstellt"] = datetime.fromtimestamp(os.path.getctime(filepath)).strftime("%d.%m.%Y %H:%M:%S")
        info["Datei geändert"] = datetime.fromtimestamp(os.path.getmtime(filepath)).strftime("%d.%m.%Y %H:%M:%S")
    except Exception:
        pass
    if av is None:
        info["Videocodec"] = "(Details nur mit installiertem PyAV: pip install av)"
        return info
    try:
        with av_open(filepath) as ct:
            _y, text = _video_creation(ct)
            if text:
                info["Aufgenommen"] = text
            vs = ct.streams.video[0]
            dur = _container_duration(ct, vs)
            if dur:
                info["Dauer"] = fmt_duration(dur)
            rot = _frame_rotation(None, vs)
            w, h = (vs.height, vs.width) if rot in (90, 270) else (vs.width, vs.height)
            info["Auflösung"] = f"{w} × {h} px  ({w * h / 1e6:.1f} MP)" + (f"  – gedreht um {rot}°" if rot else "")
            rate = vs.average_rate or getattr(vs, "guessed_rate", None)
            if rate:
                info["Bildrate"] = f"{float(rate):.2f} Bilder/s"
            codec = vs.codec_context
            info["Videocodec"] = f"{codec.name}" + (f"  ({codec.profile})" if getattr(codec, "profile", None) else "")
            if ct.streams.audio:
                a = ct.streams.audio[0].codec_context
                ch = getattr(a, "channels", None)
                info["Ton"] = f"{a.name}, {a.sample_rate} Hz" + (f", {ch} Kanäle" if isinstance(ch, int) else "")
            else:
                info["Ton"] = "keine Tonspur"
            if ct.bit_rate:
                info["Bitrate"] = f"{ct.bit_rate / 1e6:.1f} MBit/s"
            fmt = (ct.format.long_name or ct.format.name) if getattr(ct, "format", None) else ""
            if fmt:
                info["Container"] = fmt
    except Exception as ex:
        info["Videocodec"] = f"(nicht lesbar: {ex})"
    return info


_BITS = {"1": 1, "L": 8, "P": 8, "LA": 16, "RGB": 24, "RGBA": 32, "CMYK": 32,
         "YCbCr": 24, "I": 32, "F": 32, "I;16": 16}
_EXIF_SKIP = {0x8769, 0x8825, 0xA005, 0x927C, 0x9286}   # IFD-Zeiger, MakerNote, UserComment


def get_image_info(filepath):
    """Alle verfügbaren Metadaten eines Bildes oder Videos (Reihenfolge = Anzeige-Reihenfolge)."""
    if is_video(filepath):
        return get_video_info(filepath)
    year, source = get_image_year_source(filepath)
    info = {
        "Dateiname":         os.path.basename(filepath),
        "Aufgenommen":       "nicht in den Bild-Metadaten vorhanden",
        "Einsortiert unter": f"{year}  (nach: {source})",
        "Datei erstellt":    "",
        "Datei geändert":    "",
        "Auflösung":         "",
        "Größe (MB)":        "",
        "Farbtiefe":         "",
        "Modus":             "",
        "Dateityp":          os.path.splitext(filepath)[1].upper().lstrip("."),
        "Ordner":            os.path.dirname(filepath),
        "Pfad":              filepath,
        "EXIF":              "",
    }
    try:
        info["Größe (MB)"] = f"{os.path.getsize(filepath) / (1024 * 1024):.2f}"
        info["Datei erstellt"] = datetime.fromtimestamp(os.path.getctime(filepath)).strftime("%d.%m.%Y %H:%M:%S")
        info["Datei geändert"] = datetime.fromtimestamp(os.path.getmtime(filepath)).strftime("%d.%m.%Y %H:%M:%S")
    except Exception:
        pass
    try:
        with open_image(filepath) as img:
            info["Auflösung"] = f"{img.width} × {img.height} px  ({img.width * img.height / 1e6:.1f} MP)"
            info["Modus"] = img.mode
            if img.mode in _BITS:
                info["Farbtiefe"] = f"{_BITS[img.mode]} bit"
            exif = img.getexif()
            raw, _src = _exif_date(exif)
            if raw:
                info["Aufgenommen"] = _format_exif_date(raw)
            if exif:
                items = dict(exif)
                try:
                    items.update(exif.get_ifd(0x8769))
                except Exception:
                    pass
                lines = []
                for tag_id, value in items.items():
                    if tag_id in _EXIF_SKIP:
                        continue
                    if isinstance(value, bytes):
                        if len(value) > 64:
                            continue
                        value = value.decode("utf-8", errors="replace")
                    text = str(value).strip().replace("\x00", "")
                    if not text:
                        continue
                    if len(text) > 120:
                        text = text[:117] + "…"
                    lines.append(f"  {ExifTags.TAGS.get(tag_id, tag_id)}: {text}")
                info["EXIF"] = "\n" + "\n".join(lines[:60]) if lines else ""
    except Exception:
        pass
    return info



# ──────────────────────────────────────────────
#  GROSSE BIBLIOTHEKEN (100 000+ Dateien, lokal oder im Netzwerk)
#   · MediaCache  – SQLite im Benutzerprofil (nie im Bilderordner): Dateiindex mit Aufnahmejahr
#                   und fertige Vorschaubilder → zweiter Start ist sofort da, auch bei Netzlaufwerken
#   · scan_media  – paralleles Auflisten der Ordner mit os.scandir (keine Datei wird geöffnet)
#   · build_model – sortierte Bildliste + Jahresgruppen; das Raster rechnet nur noch mit Jahresgruppen
# ──────────────────────────────────────────────
_SKIP_DIRS = {"$recycle.bin", "system volume information", "@eadir", "#recycle", ".thumbnails",
              ".trash", ".trashes", ".fseventsd", ".spotlight-v100", ".git", "__macosx"}
_MAX_DEPTH = 48


def fmt_n(n):
    """12345 → '12.345' (deutsche Tausendertrennung)."""
    return f"{int(n):,}".replace(",", ".")


_DRIVE_TYPES = {}


_NETZ_FS = {"cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "fuse.gvfsd-fuse", "fuse.rclone", "9p"}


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
                mp = teile[4].replace("\\040", " ")
                typ = teile[teile.index("-") + 1]
                if (p == mp or p.startswith(mp.rstrip("/") + "/")) and len(mp) >= len(best):
                    best, fs = mp, typ
        return fs in _NETZ_FS
    except Exception:
        return False


def is_network_path(path):
    """True für UNC-Pfade (\\\\Server\\Freigabe) und zugeordnete Netzlaufwerke."""
    if sys.platform != "win32":
        return _linux_netzpfad(path)
    try:
        p = os.path.abspath(path)
        if p.startswith("\\\\?\\UNC\\") or (p.startswith("\\\\") and not p.startswith("\\\\?\\")
                                            and not p.startswith("\\\\.\\")):
            return True
        drive = os.path.splitdrive(p)[0]
        if not drive:
            return False
        if drive not in _DRIVE_TYPES:
            _DRIVE_TYPES[drive] = ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4   # DRIVE_REMOTE
        return _DRIVE_TYPES[drive]
    except Exception:
        return False


def cache_dir():
    d = os.environ.get("FOTOALBUM_CACHE_DIR")
    if d:
        return d
    if sys.platform == "win32":
        return os.path.join(os.environ.get("LOCALAPPDATA") or str(Path.home()), APP_NAME)
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(str(Path.home()), ".cache"),
                        APP_NAME)


def thumb_tier(px):
    """Vorschaubilder werden in 64-px-Stufen zwischengespeichert (Reglerbewegungen erzeugen keine Flut)."""
    return max(64, ((int(px) + 63) // 64) * 64)


class MediaCache:
    """Zwischenspeicher (SQLite, WAL). Nur lesbarer Komfort: geht etwas schief, arbeitet das Programm
    einfach ohne ihn weiter. Schreibzugriffe laufen gebündelt in einem eigenen Thread."""
    SCHEMA = "2"

    def __init__(self, directory=None, limit_mb=2048):
        self.ok = False
        self.limit = max(64, int(limit_mb)) * 1024 * 1024
        self.dir = directory or cache_dir()
        self.path = os.path.join(self.dir, "cache.db")
        self._tl = threading.local()
        self._q = queue.Queue()
        self._bytes = 0
        self._thread = None
        try:
            os.makedirs(self.dir, exist_ok=True)
            try:
                self._init_db()
            except sqlite3.DatabaseError:            # beschädigt → löschen und neu anlegen (nur Zwischenspeicher)
                self._wipe_files()
                self._init_db()
            self.ok = True
        except Exception:
            self.ok = False
            return
        self._thread = threading.Thread(target=self._writer, name="cache-writer", daemon=True)
        self._thread.start()

    # ── Verbindung ──
    def _connect(self, writer=False):
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA temp_store=MEMORY")
        c.execute(f"PRAGMA cache_size={-16384 if writer else -2048}")
        return c

    def _rconn(self):
        c = getattr(self._tl, "c", None)
        if c is None:
            c = self._tl.c = self._connect()
        return c

    def _wipe_files(self):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    @staticmethod
    def _create_tables(c):
        c.execute("CREATE TABLE IF NOT EXISTS files(key TEXT PRIMARY KEY, path TEXT NOT NULL, "
                  "mtime INTEGER NOT NULL, size INTEGER NOT NULL, year INTEGER NOT NULL) WITHOUT ROWID")
        c.execute("CREATE TABLE IF NOT EXISTS thumbs(id INTEGER PRIMARY KEY, key TEXT NOT NULL, px INTEGER NOT NULL, "
                  "mtime INTEGER NOT NULL, size INTEGER NOT NULL, dur REAL, data BLOB NOT NULL, "
                  "UNIQUE(key, px))")
        c.execute("CREATE TABLE IF NOT EXISTS hashes(key TEXT PRIMARY KEY, mtime INTEGER NOT NULL, size INTEGER NOT NULL, "
                  "q TEXT NOT NULL, h TEXT NOT NULL, birth REAL NOT NULL) WITHOUT ROWID")

    def _init_db(self):
        c = self._connect()
        try:
            c.execute("PRAGMA auto_vacuum=2")                 # nur bei neuer Datei wirksam
            c.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
            row = c.execute("SELECT v FROM meta WHERE k='schema'").fetchone()
            if row is not None and row[0] != self.SCHEMA:
                c.execute("DROP TABLE IF EXISTS files")
                c.execute("DROP TABLE IF EXISTS thumbs")
            self._create_tables(c)
            c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('schema', ?)", (self.SCHEMA,))
            self._bytes = c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0]
        finally:
            c.close()

    # ── Lesen (beliebiger Thread) ──
    def load_files(self, root_key):
        """Alle bekannten Dateien unterhalb eines Ordners: [(key, path, mtime, size, year)]."""
        if not self.ok:
            return []
        lo = root_key.rstrip(os.sep) + os.sep
        hi = lo[:-1] + chr(ord(os.sep) + 1)
        try:
            return self._rconn().execute(
                "SELECT key, path, mtime, size, year FROM files WHERE key >= ? AND key < ?", (lo, hi)).fetchall()
        except sqlite3.Error:
            return []

    def load_hashes(self):
        """Gespeicherte Prüfsummen für die Doppelte-Suche: {key: (mtime, size, grob, genau, erstellt)}."""
        if not self.ok:
            return {}
        try:
            return {r[0]: r[1:] for r in self._rconn().execute("SELECT key, mtime, size, q, h, birth FROM hashes")}
        except sqlite3.Error:
            return {}

    def get_thumb(self, key, px, mtime, size):
        """(JPEG-Bytes, Dauer) oder None."""
        if not self.ok:
            return None
        try:
            return self._rconn().execute(
                "SELECT data, dur FROM thumbs WHERE key=? AND px=? AND mtime=? AND size=?",
                (key, px, mtime, size)).fetchone()
        except sqlite3.Error:
            return None

    def get_thumb_any(self, key, px):
        """Offline-Ansicht: irgendein gespeichertes Vorschaubild der Datei (nächstliegende Stufe), ohne Prüfung."""
        if not self.ok:
            return None
        try:
            return self._rconn().execute(
                "SELECT data, dur FROM thumbs WHERE key=? ORDER BY ABS(px - ?) LIMIT 1", (key, px)).fetchone()
        except sqlite3.Error:
            return None

    def stats(self):
        """(Dateien, Vorschaubilder, Bytes der Vorschaubilder)."""
        try:
            c = self._rconn()
            return (c.execute("SELECT COUNT(*) FROM files").fetchone()[0],
                    c.execute("SELECT COUNT(*) FROM thumbs").fetchone()[0],
                    c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0])
        except sqlite3.Error:
            return (0, 0, 0)

    # ── Schreiben (gebündelt im Hintergrund) ──
    def put_files(self, rows):
        if self.ok and rows:
            self._q.put(("files", list(rows)))

    def put_hashes(self, rows):
        if self.ok and rows:
            self._q.put(("hashes", list(rows)))

    def delete_files(self, keys):
        if self.ok and keys:
            self._q.put(("del", list(keys)))

    def put_thumb(self, key, px, mtime, size, dur, data):
        if self.ok:
            self._q.put(("thumb", (key, px, mtime, size, dur, data)))

    def clear(self):
        if self.ok:
            self._q.put(("clear",))
            self.flush(60)

    def flush(self, timeout=10.0):
        if not self.ok:
            return
        ev = threading.Event()
        self._q.put(("flush", ev))
        ev.wait(timeout)

    def close(self):
        if not self.ok:
            return
        self.flush(5.0)
        self._q.put(("stop",))
        if self._thread is not None:
            self._thread.join(3.0)

    def _writer(self):
        try:
            c = self._connect(writer=True)
        except Exception:
            self.ok = False
            return
        stop = False
        while not stop:
            batch = [self._q.get()]
            t0 = time.monotonic()
            while len(batch) < 600:
                try:
                    batch.append(self._q.get(timeout=max(0.0, 0.25 - (time.monotonic() - t0))))
                except queue.Empty:
                    break
            events = []
            try:
                c.execute("BEGIN")
                for op in batch:
                    kind = op[0]
                    if kind == "thumb":
                        key, px, mt, sz, dur, data = op[1]
                        old = c.execute("SELECT LENGTH(data) FROM thumbs WHERE key=? AND px=?", (key, px)).fetchone()
                        if old:
                            self._bytes -= old[0]
                        c.execute("INSERT OR REPLACE INTO thumbs(key, px, mtime, size, dur, data) "
                                  "VALUES(?,?,?,?,?,?)", (key, px, mt, sz, dur, data))
                        self._bytes += len(data)
                    elif kind == "files":
                        c.executemany("INSERT OR REPLACE INTO files(key, path, mtime, size, year) "
                                      "VALUES(?,?,?,?,?)", op[1])
                    elif kind == "hashes":
                        c.executemany("INSERT OR REPLACE INTO hashes(key, mtime, size, q, h, birth) "
                                      "VALUES(?,?,?,?,?,?)", op[1])
                    elif kind == "del":
                        for i in range(0, len(op[1]), 500):
                            part = op[1][i:i + 500]
                            marks = ",".join("?" * len(part))
                            c.execute(f"DELETE FROM files WHERE key IN ({marks})", part)
                            c.execute(f"DELETE FROM hashes WHERE key IN ({marks})", part)
                            c.execute(f"DELETE FROM thumbs WHERE key IN ({marks})", part)
                        self._bytes = c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0]
                    elif kind == "clear":
                        c.execute("DROP TABLE IF EXISTS files")
                        c.execute("DROP TABLE IF EXISTS thumbs")
                        c.execute("DROP TABLE IF EXISTS hashes")
                        self._create_tables(c)
                        self._bytes = 0
                    elif kind == "flush":
                        events.append(op[1])
                    elif kind == "stop":
                        stop = True
                c.execute("COMMIT")
            except Exception:
                try:
                    c.execute("ROLLBACK")
                except Exception:
                    pass
                self._bytes = 0
            if self._bytes > self.limit:
                self._prune(c)
            for ev in events:
                ev.set()
        try:
            c.close()
        except Exception:
            pass

    def _prune(self, c):
        """Älteste Vorschaubilder entfernen, bis der Zwischenspeicher wieder unter ~85 % der Grenze liegt."""
        try:
            n = c.execute("SELECT COUNT(*) FROM thumbs").fetchone()[0]
            if n:
                avg = max(1, self._bytes // n)
                drop = int((self._bytes - self.limit * 0.85) / avg) + 1
                c.execute("DELETE FROM thumbs WHERE id IN (SELECT id FROM thumbs ORDER BY id LIMIT ?)", (drop,))
            self._bytes = c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0]
            c.execute("PRAGMA incremental_vacuum(2000)")
        except Exception:
            pass


def _mtime_year(mtime_ms):
    try:
        return time.localtime(mtime_ms / 1000.0).tm_year
    except (OverflowError, OSError, ValueError):
        return 2000


# ──────────────────────────────────────────────
#  DOPPELTE DATEIEN (Bilder und Videos mit identischem Inhalt)
#  Stufe 0: gleiche Größe (kostet nichts, steht im Index) → nur diese Dateien kommen überhaupt in Frage.
#  Stufe 1: Größe + Anfang + Ende (128 KB gelesen) → trennt fast alles.
#  Stufe 2: bis 16 MB die ganze Datei, bei größeren (Videos) Anfang, Mitte und Ende zu je 1 MB.
#  Behalten wird die Datei, die zuerst da war (Erstellungsdatum, dann Änderungsdatum, dann Ordnerreihenfolge).
#  Die Prüfsummen stehen im Zwischenspeicher: ab dem zweiten Start ist das praktisch kostenlos.
# ──────────────────────────────────────────────
HASH_FULL_LIMIT = 16 * 1024 * 1024
_HASH_EDGE = 64 * 1024
_HASH_SAMPLE = 1024 * 1024


def quick_hash(path, size):
    h = hashlib.blake2b(digest_size=16)
    h.update(str(size).encode())
    with open(path, "rb") as f:
        h.update(f.read(_HASH_EDGE))
        if size > _HASH_EDGE:
            f.seek(max(_HASH_EDGE, size - _HASH_EDGE))
            h.update(f.read(_HASH_EDGE))
    return h.hexdigest()


def content_hash(path, size):
    h = hashlib.blake2b(digest_size=16)
    h.update(str(size).encode())
    with open(path, "rb") as f:
        if size <= HASH_FULL_LIMIT:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
        else:
            for off in (0, size // 2 - _HASH_SAMPLE // 2, size - _HASH_SAMPLE):
                f.seek(max(0, off))
                h.update(f.read(_HASH_SAMPLE))
    return h.hexdigest()


def file_birth(st):
    """Wann die Datei entstand (Windows: Erstellungsdatum; sonst, wo es das nicht gibt: Änderungsdatum)."""
    b = getattr(st, "st_birthtime", None)
    if b is None:
        b = st.st_ctime if sys.platform == "win32" else st.st_mtime
    return float(b)


def compute_hidden_dups(found, rows, cancelled=None, progress=None, workers=3, order=None, pause=None, io=True):
    """Welche Dateien sind Doppelte einer anderen (und sollen ausgeblendet werden)?
    found: {key: (pfad, mtime, größe)}; rows: gespeicherte Prüfsummen {key: (mtime, größe, grob, genau, erstellt)};
    order(key) → Rang des Ordners (Reihenfolge, in der die Ordner hinzugefügt wurden); io=False: nur Gespeichertes nutzen.
    Rückgabe: (versteckte Schlüssel, neue Zeilen für den Zwischenspeicher, vollständig?)"""
    cancelled = cancelled or (lambda: False)
    by_size = {}
    for key, (_p, _mt, sz) in found.items():
        if sz > 0:
            by_size.setdefault(sz, []).append(key)
    cand = [k for ks in by_size.values() if len(ks) > 1 for k in ks]
    info, dirty = {}, set()                                   # key -> [grob, genau, erstellt]
    for k in cand:
        r = rows.get(k)
        if r and r[0] == found[k][1] and r[1] == found[k][2]:
            info[k] = [r[2] or None, r[3] or None, r[4]]
    if io:
        total, done = 0, [0]

        def run(keys, fn, apply):
            with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
                for i in range(0, len(keys), 120):
                    if cancelled():
                        return False
                    chunk = keys[i:i + 120]
                    for k, res in zip(chunk, ex.map(fn, chunk)):
                        if res is not None:
                            apply(k, res)
                    done[0] += len(chunk)
                    if progress:
                        progress(min(99, done[0] * 100 // max(1, total)))
            return True

        def stage_a(k):
            if pause:
                pause()
            path, _mt, sz = found[k]
            try:
                return quick_hash(path, sz), file_birth(os.stat(path))
            except OSError:
                return None

        def apply_a(k, res):
            cur = info.setdefault(k, [None, None, None])
            cur[0], cur[2] = res
            dirty.add(k)

        need_a = [k for k in cand if k not in info or info[k][0] is None]
        # (Stufe 2 betrifft nur Dateien mit gleicher Größe UND gleichem Anfang/Ende – erst nach Stufe 1 bekannt)
        total = len(need_a)
        if not run(need_a, stage_a, apply_a):
            return set(), [], False

        groups = {}
        for k in cand:
            if k in info and info[k][0]:
                groups.setdefault((found[k][2], info[k][0]), []).append(k)
        need_b = [k for ks in groups.values() if len(ks) > 1 for k in ks if not info[k][1]]
        total += len(need_b)

        def stage_b(k):
            if pause:
                pause()
            path, _mt, sz = found[k]
            try:
                return content_hash(path, sz)
            except OSError:
                return None

        def apply_b(k, res):
            info[k][1] = res
            dirty.add(k)

        if not run(need_b, stage_b, apply_b):
            return set(), [], False
    final = {}
    for k in cand:
        if k in info and info[k][1]:
            final.setdefault((found[k][2], info[k][1]), []).append(k)
    inf = float("inf")
    hidden = set()
    for ks in final.values():
        if len(ks) < 2:
            continue
        keep = min(ks, key=lambda k: (info[k][2] if info[k][2] is not None else inf, found[k][1],
                                      order(k) if order else 0, k))
        hidden.update(k for k in ks if k != keep)
    new_rows = [(k, found[k][1], found[k][2], info[k][0] or "", info[k][1] or "", info[k][2] or 0.0) for k in dirty]
    return hidden, new_rows, True


MIN_PLAUSIBLE_YEAR = 1990          # Dateidatum davor (1970/1980 = „nicht gesetzt“) gilt als unbrauchbar


def plausible_year(year):
    """Ein Aufnahme-/Dateijahr, das es wirklich geben kann (nicht 2100 von einer Kamera ohne gestellte Uhr)."""
    return MIN_PLAUSIBLE_YEAR <= year <= datetime.now().year + 1


_NAME_DATE_RE = re.compile(r"(?<!\d)((?:19[89]|20[0-4])\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")   # 20051231
_NAME_YEAR_RE = re.compile(r"(?<!\d)((?:19[89]|20[0-4])\d)(?!\d)")                                      # …_2011_…


def _year_in_text(text):
    for rx in (_NAME_DATE_RE, _NAME_YEAR_RE):
        for m in rx.finditer(text):
            y = int(m.group(1))
            if plausible_year(y):
                return y
    return None


def year_from_name(path, folder_levels=2):
    """Jahr aus dem Dateinamen (z. B. „Maike_2011_008.JPG“, „IMG_20051231_1.jpg“), sonst aus den
    nächsten Ordnernamen (höchstens folder_levels) – oder None."""
    y = _year_in_text(os.path.splitext(os.path.basename(path))[0])
    if y:
        return y, "Dateiname"
    folder = os.path.dirname(path)
    for _ in range(folder_levels):
        name = os.path.basename(folder)
        if not name:
            break
        y = _year_in_text(name)
        if y:
            return y, "Ordnername"
        folder = os.path.dirname(folder)
    return None


def fallback_year(path, mtime_ms):
    """(Jahr, Quelle) wenn die Datei kein brauchbares Aufnahmedatum enthält: Änderungsdatum – ist das unmöglich
    (z. B. 2098/2100 oder 1970), das Jahr aus Datei- bzw. Ordnername. Findet sich dort nichts, bleibt das
    Änderungsdatum."""
    my = _mtime_year(mtime_ms)
    if not plausible_year(my):
        hit = year_from_name(path)
        if hit:
            return hit
    return my, "Änderungsdatum der Datei"


def index_year(filepath, mtime_ms):
    """(Jahr, sicher) für den Index. sicher=False: Datei war (vorübergehend) nicht lesbar –
    dann wird das Ergebnis nicht zwischengespeichert, sondern beim nächsten Start neu versucht."""
    fallback = fallback_year(filepath, mtime_ms)[0]
    try:
        if is_video(filepath):
            if av is None:
                return fallback, False
            with av_open(filepath) as ct:
                year, _text = _video_creation(ct)
            return (year or fallback), True
        with open_image(filepath) as img:
            raw, _src = _exif_date(img.getexif())
        return ((_valid_year(raw) if raw else None) or fallback), True
    except UnidentifiedImageError:
        return fallback, True
    except OSError:
        return fallback, False
    except Exception:
        return fallback, True


def _list_dir(path, sink):
    """Ein Ordner: Mediendateien gehen laufend in sink (so wächst die Anzeige schon während riesige Ordner
    noch gelesen werden), Rückgabe sind die Unterordner."""
    dirs = []
    with os.scandir(path) as it:
        for e in it:
            try:
                name = e.name
                if e.is_dir(follow_symlinks=False):
                    if name.lower() in _SKIP_DIRS:
                        continue
                    try:
                        if e.is_junction():             # Windows-Verknüpfungen nicht folgen (Schleifen)
                            continue
                    except AttributeError:
                        pass
                    dirs.append(e.path)
                elif os.path.splitext(name)[1].lower() in MEDIA_EXTS and not name.startswith("._"):
                    st = e.stat()
                    sink.append((e.path, st.st_mtime_ns // 1_000_000, st.st_size))
            except OSError:
                continue
    return dirs


def scan_media(roots, cancel, workers=4, tick=None):
    """Alle Mediendateien unter den Ordnern (parallel aufgelistet, keine Datei wird geöffnet).
    Rückgabe: (found {key: (pfad, mtime_ms, größe)}, fehlgeschlagene Ordner, {Wurzel: erreichbar}) oder None."""
    found, failed, root_ok = {}, [], {}
    jobs = {}
    sink = deque()
    last = time.monotonic()

    def drain():
        while True:
            try:
                full, mt, sz = sink.popleft()
            except IndexError:
                return
            key = os.path.normcase(full)
            if key not in found:
                found[key] = (full, mt, sz)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for r in roots:
            jobs[ex.submit(_list_dir, r, sink)] = (r, 0, True)
        while jobs:
            done, _ = _fwait(list(jobs), timeout=0.3, return_when=FIRST_COMPLETED)
            if cancel():
                for f in jobs:
                    f.cancel()
                return None
            drain()
            for f in done:
                d, depth, is_root = jobs.pop(f)
                try:
                    dirs = f.result()
                except Exception:
                    failed.append(d)
                    if is_root:
                        root_ok[d] = False
                    continue
                if is_root:
                    root_ok[d] = True
                if depth < _MAX_DEPTH:
                    for sd in dirs:
                        jobs[ex.submit(_list_dir, sd, sink)] = (sd, depth + 1, False)
            now = time.monotonic()
            if tick is not None and now - last >= 0.3:
                last = now
                tick(found)
        drain()
    return found, failed, root_ok


def group_years(images):
    """(Jahre in Listenreihenfolge, {Jahr: erster Index}) einer nach Jahr sortierten Liste (auf- oder
    absteigend; jedes Jahr steht zusammenhängend) – in O(Jahre · log N)."""
    n = len(images)
    years, first = [], {}
    i = 0
    while i < n:
        y = images[i][1]
        years.append(y)
        first[y] = i
        lo, hi = i + 1, n
        while lo < hi:                            # erster Index mit größerem Jahr
            mid = (lo + hi) // 2
            if images[mid][1] != y:
                hi = mid
            else:
                lo = mid + 1
        i = lo
    return years, first


_first_item = itemgetter(0)


def build_model(entries, folders, exclude=None, favkeys=None, desc=False):
    """entries [(key, pfad, jahr)] → fertig sortiertes Modell. Läuft im Hintergrund-Thread.
    favkeys: normierte Pfade der Favoriten → im Modell steht, welcher Eintrag zu welchem Favoriten gehört."""
    if exclude:
        entries = [e for e in entries if e[0] not in exclude]
    fav_map = {e[0]: e[1] for e in entries if e[0] in favkeys} if favkeys else {}
    buckets = {}                                  # je Jahr sortieren: kurze Sortierläufe, die den Hauptthread nicht aufhalten
    for e in entries:
        b = buckets.get(e[2])
        if b is None:
            buckets[e[2]] = b = []
        b.append(e)
    images = []
    for y in sorted(buckets, reverse=desc):       # desc: neueste zuerst (Jahre und Dateien absteigend)
        b = buckets[y]
        b.sort(key=_first_item, reverse=desc)
        images.extend([(e[1], y) for e in b])
    years, first = group_years(images)
    counts = {}
    for folder in folders:
        norm = os.path.normcase(os.path.normpath(folder))
        prefix = norm + os.sep
        counts[norm] = sum(1 for e in entries if e[0].startswith(prefix))
    return {"images": images,
            "idx_of": {p: i for i, (p, _y) in enumerate(images)},
            "years": years, "year_first": first, "counts": counts, "fav_map": fav_map, "desc": bool(desc),
            "n_videos": sum(1 for e in entries if os.path.splitext(e[0])[1].lower() in VIDEO_EXTS)}


def encode_thumb(img):
    buf = BytesIO()
    img.save(buf, "JPEG", quality=86)
    return buf.getvalue()


def get_thumb(cache, path, px, rot=0):
    """Vorschaubild (PIL) und Videodauer. Mit Zwischenspeicher: fertige JPEG-Vorschau aus der Datenbank,
    sonst erzeugen und ablegen. Gespeichert wird ungedreht (die Nutzerdrehung kommt danach drauf)."""
    video = is_video(path)
    if cache is None or not cache.ok:
        if video:
            return make_video_thumbnail(path, px)
        return make_thumbnail(path, px, rot), None
    tier = thumb_tier(px)
    key = os.path.normcase(path)
    img, dur = None, None
    try:
        st = os.stat(path)
    except OSError:                                    # Datei/Ordner gerade nicht erreichbar → gespeichertes Bild zeigen
        hit = cache.get_thumb_any(key, tier)
        if not hit:
            raise
        with Image.open(BytesIO(hit[0]), formats=["JPEG"]) as im:
            im.load()
            img = im.copy()
        if max(img.size) > px:
            img.thumbnail((px, px), Image.BICUBIC)
        return (img if video else _rotate_cw(img, rot)), hit[1]
    mt, sz = st.st_mtime_ns // 1_000_000, st.st_size
    hit = cache.get_thumb(key, tier, mt, sz)
    if hit:
        try:
            with Image.open(BytesIO(hit[0]), formats=["JPEG"]) as im:
                im.load()
                img = im.copy()
            dur = hit[1]
        except Exception:
            img = None
    if img is None:
        if video:
            img, dur = make_video_thumbnail(path, tier)
        else:
            img = make_thumbnail(path, tier, 0)
        if img.mode == "RGB":
            try:
                cache.put_thumb(key, tier, mt, sz, dur, encode_thumb(img))
            except Exception:
                pass
    if max(img.size) > px:
        img.thumbnail((px, px), Image.BICUBIC)
    if not video:
        img = _rotate_cw(img, rot)
    return img, dur


# ──────────────────────────────────────────────
#  DATEI-AKTIONEN (Drehen, Papierkorb, Zwischenablage, Explorer …)
# ──────────────────────────────────────────────
def _rotate_cw(img, deg):
    """Bild um deg Grad im Uhrzeigersinn drehen (0/90/180/270)."""
    deg %= 360
    if deg == 90:
        return img.transpose(Image.ROTATE_270)
    if deg == 180:
        return img.transpose(Image.ROTATE_180)
    if deg == 270:
        return img.transpose(Image.ROTATE_90)
    return img


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _trash_file(path):
    """Datei in den Papierkorb verschieben. Gibt None bei Erfolg zurück, sonst einen Fehlertext."""
    path = os.path.abspath(path)
    if not os.path.exists(path):
        return "Die Datei existiert nicht mehr."
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _pack_ = 1 if ctypes.sizeof(ctypes.c_void_p) == 4 else 8
                _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                            ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                            ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                            ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

            op = SHFILEOPSTRUCTW()
            op.hwnd = None
            op.wFunc = 3                                   # FO_DELETE
            op.pFrom = path + "\0"                         # doppelt nullterminiert
            op.pTo = None
            op.fFlags = 0x0040 | 0x0010 | 0x0400 | 0x0004 | 0x4000  # Papierkorb; Warnung, falls endgültig gelöscht würde
            res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            if res != 0 or op.fAnyOperationsAborted or os.path.exists(path):
                return f"Windows meldet Fehlercode {res}."
            return None
        except Exception as ex:
            return str(ex)
    try:                                                   # Linux/macOS (nur Hilfsweg)
        for cmd in (["gio", "trash", path], ["trash-put", path]):
            try:
                if subprocess.run(cmd, capture_output=True, timeout=15).returncode == 0:
                    return None
            except (OSError, subprocess.SubprocessError):
                continue
        trash = os.path.join(str(Path.home()), ".local", "share", "Trash", "files")
        os.makedirs(trash, exist_ok=True)
        dest = os.path.join(trash, os.path.basename(path))
        n = 1
        while os.path.exists(dest):
            dest = os.path.join(trash, f"{n}_{os.path.basename(path)}")
            n += 1
        os.replace(path, dest)
        return None
    except Exception as ex:
        return str(ex)


def _copy_file_to_clipboard(root, path):
    """Datei in die Zwischenablage (unter Windows als Datei, einfügbar im Explorer)."""
    if sys.platform == "win32":
        try:
            env = dict(os.environ, FOTOALBUM_COPY=os.path.abspath(path))
            subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              "Set-Clipboard -LiteralPath $env:FOTOALBUM_COPY"],
                             env=env, creationflags=_NO_WINDOW,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return None
        except Exception as ex:
            return str(ex)
    try:
        root.clipboard_clear()
        root.clipboard_append(os.path.abspath(path))
        root.update_idletasks()
        return None
    except tk.TclError as ex:
        return str(ex)


def _set_wallpaper(path, rot=0):
    """Bild als Desktophintergrund setzen (nur Windows). None = Erfolg, sonst Fehlertext."""
    if sys.platform != "win32":                              # ROAT OS: Plasma-Hintergrund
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
            return str(ex)
    try:
        import ctypes
        img = load_full_image(path, rot).convert("RGB")
        target = os.path.join(str(Path.home()), ".fotoalbum_hintergrund.jpg")
        img.save(target, "JPEG", quality=95)
        if not ctypes.windll.user32.SystemParametersInfoW(0x0014, 0, target, 0x0003):
            return "Windows hat den Hintergrund nicht übernommen."
        return None
    except Exception as ex:
        return str(ex)


def _reveal_in_explorer(path):
    """Ordner im Explorer öffnen und die Datei markieren."""
    path = os.path.abspath(path)
    try:
        if sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{path}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        elif shutil.which("dolphin"):                     # ROAT OS: Datei in Dolphin markieren
            subprocess.Popen(["dolphin", "--select", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
        return None
    except Exception as ex:
        return str(ex)


# ──────────────────────────────────────────────
#  KONTEXTMENÜ im Stil der Windows-Fotoanzeige
# ──────────────────────────────────────────────
def _round_rect(cv, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


class PopupMenu:
    """Eigenes Menü (hell, mit Spalte links, blaue Hervorhebung) – sieht aus wie das Kontextmenü der
    Windows-Fotoanzeige. items: Liste von dict(label, cmd, enabled, checked, sub) oder dict(sep=True)."""
    ROW, SEP, GUTTER = 25, 9, 28

    def __init__(self, app, items, x, y, parent=None, serial=None, focus=True):
        self.app, self.items, self.parent, self.serial = app, items, parent, serial
        self.sub, self.sub_row, self.hot = None, None, None
        self._closed = False
        self._sub_job = None
        self._t0 = time.monotonic()
        px = app.px
        self.px = px
        self.font = tkfont.Font(family="Segoe UI", size=9)
        self.rows, yy = [], px(3)
        for it in items:
            h = px(self.SEP) if it.get("sep") else px(self.ROW)
            self.rows.append((yy, yy + h))
            yy += h
        self.h = yy + px(3)
        tw = max([self.font.measure(it.get("label", "")) for it in items if not it.get("sep")] or [0])
        self.w = max(px(210), px(self.GUTTER) + px(16) + tw + px(48))

        win = self.win = tk.Toplevel(app.root)
        win.withdraw()
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        win.configure(bg="#8f9091")                         # 1 px Rand
        self.cv = tk.Canvas(win, width=self.w, height=self.h, bg="#f1f1f1", highlightthickness=0, bd=0)
        self.cv.pack(padx=1, pady=1)
        W, H = self.w + 2, self.h + 2
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        if x + W > sw:
            x = (parent.win.winfo_x() - W + px(3)) if parent else sw - W
        if y + H > sh:
            y = max(0, (sh - H) if parent else y - H)
        win.geometry(f"{W}x{H}+{max(0, x)}+{max(0, y)}")
        win.deiconify()
        win.lift()
        self._draw()

        cv = self.cv
        cv.bind("<Motion>", self._motion)
        cv.bind("<Leave>", self._leave)
        cv.bind("<ButtonRelease-1>", self._release)
        cv.bind("<ButtonRelease-3>", self._release)
        if parent is None:
            app._menu = self
            for seq, fn in (("<Escape>", lambda e: self._key_escape()), ("<Up>", lambda e: self._key_move(-1)),
                            ("<Down>", lambda e: self._key_move(1)), ("<Return>", lambda e: self._key_enter()),
                            ("<Right>", lambda e: self._key_right()), ("<Left>", lambda e: self._key_left())):
                win.bind(seq, fn)
            if focus:
                win.after_idle(self._take_focus)
            win.after(700, self._watch)

    # ── Darstellung ──────────────────────────
    def _draw(self):
        cv, px = self.cv, self.px
        cv.delete("all")
        w, h = self.w, self.h
        gx = px(self.GUTTER)
        cv.create_line(gx, 0, gx, h, fill="#e2e3e3")
        cv.create_line(gx + 1, 0, gx + 1, h, fill="#ffffff")
        for i, ((y0, y1), it) in enumerate(zip(self.rows, self.items)):
            mid = (y0 + y1) // 2
            if it.get("sep"):
                cv.create_line(gx + px(6), mid, w - px(3), mid, fill="#d7d7d7")
                cv.create_line(gx + px(6), mid + 1, w - px(3), mid + 1, fill="#ffffff")
                continue
            enabled = it.get("enabled", True)
            if i == self.hot and enabled:
                _round_rect(cv, px(2), y0, w - px(2), y1 - 1, px(3), fill="#dcebfa", outline="#9ac3ea")
            if it.get("checked"):
                cv.create_text(gx // 2, mid, text="✓", font=("Segoe UI", 10, "bold"),
                               fill="#1e1e1e" if enabled else "#8c8c8c")
            cv.create_text(gx + px(14), mid, text=it.get("label", ""), anchor="w", font=self.font,
                           fill="#1e1e1e" if enabled else "#8c8c8c")
            if it.get("sub"):
                a = px(4)
                cv.create_polygon(w - px(16), mid - a, w - px(16), mid + a, w - px(16) + a, mid,
                                  fill="#1e1e1e" if enabled else "#8c8c8c", outline="")

    def _row_at(self, y):
        for i, (y0, y1) in enumerate(self.rows):
            if y0 <= y < y1:
                return i
        return None

    # ── Mausbedienung ────────────────────────
    def _motion(self, event):
        i = self._row_at(event.y)
        if i is not None and self.items[i].get("sep"):
            i = None
        if i != self.hot:
            self.hot = i
            self._draw()
        if self._sub_job is not None:
            self.win.after_cancel(self._sub_job)
            self._sub_job = None
        if self.sub is not None and self.sub_row != i:
            self._close_sub()
        if i is not None and self.items[i].get("sub") and self.items[i].get("enabled", True) \
                and self.sub_row != i:
            self._sub_job = self.win.after(130, lambda r=i: self._open_sub(r))

    def _leave(self, event):
        if self.sub is None and self.hot is not None:
            self.hot = None
            self._draw()

    def _release(self, event):
        if event.num == 3 and time.monotonic() - self._t0 < 0.4:
            return                                           # Loslassen der rechten Taste beim Öffnen
        i = self._row_at(event.y)
        if i is not None:
            self._activate(i)

    def _activate(self, i):
        it = self.items[i]
        if it.get("sep") or not it.get("enabled", True):
            return
        if it.get("sub"):
            self._open_sub(i)
            return
        cmd = it.get("cmd")
        root = self.root_menu()
        root.close()
        if cmd:
            self.app.root.after(15, cmd)

    # ── Untermenü ────────────────────────────
    def _open_sub(self, i):
        self._sub_job = None
        if self._closed or self.sub_row == i:
            return
        self._close_sub()
        y0, _y1 = self.rows[i]
        x = self.win.winfo_x() + self.win.winfo_width() - self.px(4)
        y = self.win.winfo_y() + y0 - self.px(2)
        self.sub = PopupMenu(self.app, self.items[i]["sub"], x, y, parent=self)
        self.sub_row = i

    def _close_sub(self):
        if self.sub is not None:
            self.sub._destroy()
            self.sub, self.sub_row = None, None

    # ── Tastatur ─────────────────────────────
    def _leaf(self):
        m = self
        while m.sub is not None:
            m = m.sub
        return m

    def _key_move(self, d):
        m = self._leaf()
        ok = [i for i, it in enumerate(m.items) if not it.get("sep") and it.get("enabled", True)]
        if not ok:
            return
        if m.hot in ok:
            m.hot = ok[(ok.index(m.hot) + d) % len(ok)]
        else:
            m.hot = ok[0] if d > 0 else ok[-1]
        m._draw()

    def _key_enter(self):
        m = self._leaf()
        if m.hot is not None:
            m._activate(m.hot)

    def _key_right(self):
        m = self._leaf()
        if m.hot is not None and m.items[m.hot].get("sub") and m.items[m.hot].get("enabled", True):
            m._open_sub(m.hot)
            m.sub.hot = next((i for i, it in enumerate(m.sub.items) if not it.get("sep")), None)
            m.sub._draw()

    def _key_left(self):
        m = self._leaf()
        if m.parent is not None:
            m.parent._close_sub()

    def _key_escape(self):
        m = self._leaf()
        if m.parent is not None:
            m.parent._close_sub()
        else:
            self.close()

    # ── Schließen ────────────────────────────
    def root_menu(self):
        m = self
        while m.parent is not None:
            m = m.parent
        return m

    def _take_focus(self):
        try:
            self.win.focus_force()
        except tk.TclError:
            pass

    def _watch(self):
        """Schließt das Menü, wenn die App den Fokus verliert (Klick in ein anderes Programm)."""
        if self._closed:
            return
        try:
            if sys.platform == "win32" and self.win.focus_displayof() is None:
                self.close()
                return
            self.win.after(300, self._watch)
        except tk.TclError:
            pass

    def owns(self, widget):
        m = self
        while m is not None:
            try:
                if widget.winfo_toplevel() is m.win:
                    return True
            except (tk.TclError, AttributeError):
                pass
            m = m.sub
        return False

    def _destroy(self):
        if self._closed:
            return
        self._closed = True
        self._close_sub()
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def close(self):
        if self.parent is None and self.app._menu is self:
            self.app._menu = None
        self._destroy()


# ──────────────────────────────────────────────
#  BUTTONLEISTE (Glas-Optik wie in der Windows-Fotoanzeige)
# ──────────────────────────────────────────────
_SS = 3                                 # Überabtastung für glatte Kanten
ICON_ASPECT = {"zoom": 1.45}
_ICON_COL = {"normal": (214, 228, 245), "hover": (255, 255, 255), "disabled": (104, 116, 132)}
_DEL_COL = {"normal": (255, 112, 112), "hover": (255, 160, 160), "disabled": (104, 116, 132)}
_TRASH_COL = {"normal": (214, 228, 245), "hover": (255, 176, 176), "disabled": (104, 116, 132)}
_HEART_COL = {"normal": (214, 228, 245), "hover": (255, 190, 206), "disabled": (104, 116, 132)}      # Herz (Umriss)
_HEART_ON_COL = {"normal": (255, 92, 124), "hover": (255, 138, 162), "disabled": (104, 116, 132)}   # Herz (gefüllt)


def heart_points(cx, cy, size, n=48):
    """Umrisspunkte eines Herzens (Mittelpunkt cx, cy; size = Breite)."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x / 32.0 * size, cy + (y - 2.5) / 32.0 * size))
    return pts


def _ellipsize(font, text, maxw):
    """Text auf maxw Pixel kürzen (mit …)."""
    if maxw <= 0:
        return ""
    if font.measure(text) <= maxw:
        return text
    while len(text) > 1 and font.measure(text + "…") > maxw:
        text = text[:-1]
    return text + "…"


def _hexrgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _vgrad(w, h, top, bottom):
    ramp = Image.linear_gradient("L").resize((max(1, w), max(1, h)), Image.BILINEAR)
    return Image.composite(Image.new("RGBA", (w, h), tuple(bottom) + (255,)),
                           Image.new("RGBA", (w, h), tuple(top) + (255,)), ramp)


def _rmask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


def _icon_tile(name, s, rgb):
    """Symbol als RGBA-Kachel (Höhe s, Breite s × Seitenverhältnis)."""
    aw = int(s * ICON_ASPECT.get(name, 1.0))
    t = Image.new("RGBA", (aw, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    c = tuple(rgb) + (255,)

    def u(v):
        return v * s

    if name in ("next", "prev"):
        d.rectangle((u(.64), u(.28), u(.73), u(.72)), fill=c)
        d.polygon([(u(.27), u(.26)), (u(.27), u(.74)), (u(.58), u(.5))], fill=c)
        if name == "prev":
            t = t.transpose(Image.FLIP_LEFT_RIGHT)
    elif name == "play":
        d.polygon([(u(.30), u(.22)), (u(.30), u(.78)), (u(.80), u(.50))], fill=c)
    elif name == "pause":
        d.rectangle((u(.28), u(.24), u(.43), u(.76)), fill=c)
        d.rectangle((u(.57), u(.24), u(.72), u(.76)), fill=c)
    elif name == "zoom":
        d.ellipse((u(.14), u(.12), u(.62), u(.60)), outline=c, width=max(2, int(u(.075))))
        d.line((u(.56), u(.54), u(.84), u(.84)), fill=c, width=max(3, int(u(.12))))
        d.line((u(.38), u(.24), u(.38), u(.48)), fill=c, width=max(2, int(u(.05))))
        d.line((u(.26), u(.36), u(.50), u(.36)), fill=c, width=max(2, int(u(.05))))
        d.polygon([(aw - u(.36), u(.42)), (aw - u(.14), u(.42)), (aw - u(.25), u(.57))], fill=c)
    elif name == "fit":
        wd = max(2, int(u(.07)))
        for (x, y, dx, dy) in ((.20, .20, 1, 1), (.80, .20, -1, 1), (.20, .80, 1, -1), (.80, .80, -1, -1)):
            d.line((u(x), u(y), u(x + dx * .20), u(y)), fill=c, width=wd)
            d.line((u(x), u(y), u(x), u(y + dy * .20)), fill=c, width=wd)
        d.rounded_rectangle((u(.37), u(.37), u(.63), u(.63)), radius=int(u(.04)), outline=c,
                            width=max(2, int(u(.05))))
    elif name in ("rotr", "rotl"):
        cx = cy = s / 2
        r = u(.27)
        d.arc((cx - r, cy - r, cx + r, cy + r), -25, 250, fill=c, width=max(2, int(u(.09))))
        th = math.radians(250)
        ex, ey = cx + r * math.cos(th), cy + r * math.sin(th)
        tx, ty = -math.sin(th), math.cos(th)                 # Richtung im Uhrzeigersinn
        nx, ny = -ty, tx
        ln, bw = u(.21), u(.15)
        d.polygon([(ex + tx * ln * .8, ey + ty * ln * .8),
                   (ex - tx * ln * .2 + nx * bw, ey - ty * ln * .2 + ny * bw),
                   (ex - tx * ln * .2 - nx * bw, ey - ty * ln * .2 - ny * bw)], fill=c)
        if name == "rotl":
            t = t.transpose(Image.FLIP_LEFT_RIGHT)
    elif name == "xred":                                  # rotes Kreuz = Fenster schließen
        wd = max(3, int(u(.13)))
        d.line((u(.27), u(.27), u(.73), u(.73)), fill=c, width=wd)
        d.line((u(.73), u(.27), u(.27), u(.73)), fill=c, width=wd)
        for (x, y) in ((.27, .27), (.73, .73), (.73, .27), (.27, .73)):
            d.ellipse((u(x) - wd / 2, u(y) - wd / 2, u(x) + wd / 2, u(y) + wd / 2), fill=c)
    elif name == "trash":                                 # Papierkorb: Griff, Deckel, Korpus mit Rillen
        d.rounded_rectangle((u(.39), u(.14), u(.61), u(.25)), radius=max(1, int(u(.03))),
                            outline=c, width=max(2, int(u(.055))))
        d.rounded_rectangle((u(.22), u(.24), u(.78), u(.33)), radius=max(1, int(u(.035))), fill=c)
        d.polygon([(u(.29), u(.38)), (u(.71), u(.38)), (u(.675), u(.82)),
                   (u(.62), u(.86)), (u(.38), u(.86)), (u(.325), u(.82))], fill=c)
        for x in (.415, .5, .585):
            d.line((u(x), u(.46), u(x), u(.76)), fill=(0, 0, 0, 0), width=max(2, int(u(.05))))
    elif name in ("heart", "hearton"):                    # Favorit: Umriss bzw. gefülltes Herz
        pts = heart_points(aw / 2, s / 2, u(.60))
        if name == "hearton":
            d.polygon(pts, fill=c)
        else:
            d.line(pts + pts[:1], fill=c, width=max(2, int(u(.07))), joint="curve")
    elif name == "close":
        wd = max(2, int(u(.085)))
        d.line((u(.30), u(.30), u(.70), u(.70)), fill=c, width=wd)
        d.line((u(.70), u(.30), u(.30), u(.70)), fill=c, width=wd)
    elif name in ("minus", "plus"):
        wd = max(3, int(u(.11)))
        d.line((u(.28), u(.5), u(.72), u(.5)), fill=c, width=wd)
        if name == "plus":
            d.line((u(.5), u(.28), u(.5), u(.72)), fill=c, width=wd)
    return t


class ToolBar(tk.Canvas):
    """Buttonleiste aus Glas-Kapseln. groups: Liste von Gruppen, jede Gruppe eine Liste von Knöpfen:
    dict(key, icon | big (Symbol im großen runden Knopf) | text (Beschriftung als Funktion), tip, cmd, w, enabled)."""

    def __init__(self, parent, app, groups, bg, on_tip=None):
        self.app, self.groups, self.on_tip = app, groups, on_tip
        px = app.px
        self.S, self.BIG, self.H = px(36), px(54), px(62)
        self.PILL_H, self.GAP, self.PAD, self.MARGIN = px(40), px(16), px(8), px(6)
        self._bg = _hexrgb(bg)
        self._cache = {}
        self._hover = self._down = None
        self._photo = None
        self.rects, self.pills, self.btn = {}, [], {}
        self._layout()
        super().__init__(parent, width=self._bw, height=self.H, bg=bg, highlightthickness=0, bd=0)
        self._item = self.create_image(0, 0, anchor="nw")
        self._texts = {}
        for key, (x0, y0, x1, y1) in self.rects.items():
            if "text" in self.btn[key]:
                self._texts[key] = self.create_text((x0 + x1) // 2, (y0 + y1) // 2, fill="#e8f0fa",
                                                    font=("Segoe UI", 11, "bold"))
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.refresh()

    # ── Geometrie ────────────────────────────
    def _width_of(self, b):
        if "big" in b:
            return self.BIG
        if "text" in b:
            return self.app.px(b.get("w", 60))
        return int(self.S * ICON_ASPECT.get(b["icon"] if isinstance(b["icon"], str) else "", 1.0))

    def _layout(self):
        x = self.MARGIN
        py0 = (self.H - self.PILL_H) // 2
        for g in self.groups:
            gx0 = x
            x += self.PAD
            for b in g:
                self.btn[b["key"]] = b
                w = self._width_of(b)
                h = self.BIG if "big" in b else self.PILL_H
                y0 = (self.H - h) // 2
                self.rects[b["key"]] = (x, y0, x + w, y0 + h)
                x += w
            x += self.PAD
            self.pills.append((gx0, py0, x, py0 + self.PILL_H))
            x += self.GAP
        self._bw = x - self.GAP + self.MARGIN

    def anchor(self, key):
        """(x, y) in Bildschirmkoordinaten: linke Kante / Oberkante des Knopfes."""
        x0, y0, _x1, _y1 = self.rects[key]
        return self.winfo_rootx() + x0, self.winfo_rooty() + y0

    # ── Zeichnen ─────────────────────────────
    def _resolve(self, b, name):
        v = b.get(name)
        return v() if callable(v) else v

    def _enabled(self, b):
        v = b.get("enabled", True)
        return bool(v() if callable(v) else v)

    def _render(self, hover, down, state):
        SS, W, H = _SS, self._bw, self.H
        img = Image.new("RGBA", (W * SS, H * SS), self._bg + (255,))
        for (x0, y0, x1, y1) in self.pills:
            X0, Y0, X1, Y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
            w, h = X1 - X0, Y1 - Y0
            img.paste(_vgrad(w, h, (76, 92, 116), (24, 32, 44)), (X0, Y0), _rmask(w, h, h // 2))
            gloss = _rmask(w, h, h // 2).crop((0, 0, w, h // 2)).point(lambda v: v * 30 // 255)
            img.paste((255, 255, 255, 255), (X0, Y0, X1, Y0 + h // 2), gloss)
            dr = ImageDraw.Draw(img)
            dr.rounded_rectangle((X0, Y0, X1 - 1, Y1 - 1), h // 2, outline=(128, 146, 172, 255), width=SS)
            dr.rounded_rectangle((X0 + SS, Y0 + SS, X1 - 1 - SS, Y1 - 1 - SS), h // 2 - SS,
                                 outline=(255, 255, 255, 38), width=1)
        for key, (x0, y0, x1, y1) in self.rects.items():
            b = self.btn[key]
            enabled = state[key][1]
            X0, Y0, X1, Y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
            w, h = X1 - X0, Y1 - Y0
            is_h, is_d = key == hover and enabled, key == down and enabled
            if "big" in b:
                img.alpha_composite(self._big_tile(w, state[key][0], is_h, is_d), (X0, Y0))
                continue
            if is_h:
                hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                ImageDraw.Draw(hl).rounded_rectangle((SS, SS, w - SS, h - SS), h // 3,
                                                     fill=(255, 255, 255, 70 if is_d else 44),
                                                     outline=(255, 255, 255, 96), width=SS)
                img.alpha_composite(hl, (X0, Y0))
            if "text" in b:
                continue
            icon = state[key][0]
            pal = {"xred": _DEL_COL, "trash": _TRASH_COL, "heart": _HEART_COL,
                   "hearton": _HEART_ON_COL}.get(icon, _ICON_COL)
            col = pal["disabled" if not enabled else ("hover" if is_h else "normal")]
            tile = _icon_tile(icon, self.S * SS, col)
            dx = X0 + (w - tile.width) // 2
            dy = Y0 + (h - tile.height) // 2 + (SS if is_d else 0)
            img.alpha_composite(tile, (dx, dy))
        return img.resize((W, H), Image.LANCZOS)

    def _big_tile(self, d, icon, hover, down):
        SS = _SS
        top, bot = ((176, 224, 253), (44, 132, 220)) if hover else ((148, 208, 250), (28, 110, 198))
        if down:
            top, bot = (84, 150, 212), (16, 78, 148)
        t = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        m = Image.new("L", (d, d), 0)
        ImageDraw.Draw(m).ellipse((SS * 2, SS * 2, d - SS * 2, d - SS * 2), fill=255)
        t.paste(_vgrad(d, d, top, bot), (0, 0), m)
        dr = ImageDraw.Draw(t)
        dr.ellipse((SS * 2, SS * 2, d - SS * 2, d - SS * 2), outline=(236, 246, 255, 235), width=int(1.6 * SS))
        gl = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse((d * .16, d * .07, d * .84, d * .54), fill=(255, 255, 255, 74))
        t.alpha_composite(gl)
        g = _icon_tile(icon, int(d * .56), (255, 255, 255))
        t.alpha_composite(g, ((d - g.width) // 2 + (SS if down else 0), (d - g.height) // 2 + (SS if down else 0)))
        return t

    def _state(self):
        state = {}
        for k, b in self.btn.items():
            icon = None if "text" in b else (self._resolve(b, "big") or self._resolve(b, "icon"))
            state[k] = (icon, self._enabled(b))
        return state

    def refresh(self):
        state = self._state()
        key = (self._hover, self._down, tuple(sorted((k, v[0], v[1]) for k, v in state.items())))
        photo = self._cache.get(key)
        if photo is None:
            if len(self._cache) > 80:
                self._cache.clear()
            photo = self._cache[key] = ImageTk.PhotoImage(self._render(self._hover, self._down, state))
        self._photo = photo
        self.itemconfigure(self._item, image=photo)
        for k, item in self._texts.items():
            self.itemconfigure(item, text=self._resolve(self.btn[k], "text") or "",
                               fill="#ffffff" if k == self._hover else "#e8f0fa")

    # ── Maus ─────────────────────────────────
    def _hit(self, x, y):
        for key, (x0, y0, x1, y1) in self.rects.items():
            if x0 <= x < x1 and y0 <= y < y1:
                return key
        return None

    def _set_hover(self, key):
        if key == self._hover:
            return
        self._hover = key
        b = self.btn.get(key) if key else None
        self.configure(cursor="hand2" if b is not None and self._enabled(b) else "")
        if self.on_tip:
            self.on_tip((self._resolve(b, "tip") or "") if b else "")
        self.refresh()

    def _motion(self, event):
        self._set_hover(self._hit(event.x, event.y))

    def _press(self, event):
        self._down = self._hit(event.x, event.y)
        self.refresh()

    def _release(self, event):
        key, self._down = self._down, None
        self.refresh()
        if key is not None and key == self._hit(event.x, event.y):
            b = self.btn[key]
            if self._enabled(b) and b.get("cmd"):
                b["cmd"]()


# ──────────────────────────────────────────────
#  VOLLBILD-ANSICHT
# ──────────────────────────────────────────────
class ImageViewer:
    """Vollbild-Ansicht für ein einzelnes Bild – mit Buttonleiste unten und Diashow.

    Mausrad = Zoom (zur Mausposition), Ziehen = Verschieben, ← / → = vorheriges / nächstes Bild,
    Rechtsklick = Menü, F5 = Diashow, Esc oder Doppelklick = Schließen.
    In der Diashow: Klick = nächstes Bild, Leertaste = Pause, +/− = Anzeigedauer, Esc = beenden.
    """
    MAX_ZOOM = 20.0
    STRIP_BG = "#0d1117"
    SLIDE_STEPS = (1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 45, 60)

    def __init__(self, app, paths, index, slideshow=False):
        self.app = app
        self.paths = paths
        self.index = index
        self.img = None
        self.photo = None
        self.zoom = 1.0          # 1.0 = bildschirmfüllend
        self.cx = self.cy = 0.0  # Bildpunkt in der Fenstermitte
        self._drag = None
        self._icon_down = False
        self._icon_r = app.px(17)
        self._opened_at = time.monotonic()
        self._pool = ThreadPoolExecutor(max_workers=2)
        self._futures = {}       # index -> Future (Vorausladen der Nachbarbilder)
        self._fit_cache = None   # (Bild, (Breite, Höhe), fertig skalierte Ansicht bei Zoom 1)
        self._item = None        # Canvas-Element des Bildes (wird wiederverwendet)
        self._refine_job = self._drag_job = None
        self._closed = False
        # Diashow
        self.slide_on = False
        self.slide_paused = False
        self.slide_secs = self._valid_secs(app.cfg.get("slide_secs", 5))
        self.slide_shuffle = bool(app.cfg.get("slide_shuffle", False))
        self.slide_repeat = bool(app.cfg.get("slide_repeat", True))
        self._seq, self._seq_pos = [], 0
        self._slide_job = self._bar_job = self._toast_job = None
        self._last_step = 0.0
        self._moved = False
        self._tip = ""

        self.win = tk.Toplevel(app.root)
        self.win.configure(bg="#000000")
        self.win.attributes("-fullscreen", True)

        self._any_image = self._has_images()
        self._build_strip()
        self.canvas = tk.Canvas(self.win, bg="#000000", highlightthickness=0, bd=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        w = self.win
        w.bind("<Escape>", self._on_escape)
        w.bind("<Left>", lambda e: self._on_arrow(-1))
        w.bind("<Right>", lambda e: self._on_arrow(1))
        w.bind("<Prior>", lambda e: self._on_arrow(-1))
        w.bind("<Next>", lambda e: self._on_arrow(1))
        w.bind("<BackSpace>", lambda e: self._on_arrow(-1))
        w.bind("<space>", self._on_space)
        w.bind("<F5>", lambda e: self.toggle_slideshow())
        w.bind("<Delete>", lambda e: self.delete_current())
        w.bind("<Control-c>", lambda e: self.copy_current())
        w.bind("<KeyPress-r>", lambda e: self.rotate(90))
        w.bind("<KeyPress-l>", lambda e: self.rotate(-90))
        for seq in ("<KeyPress-plus>", "<KP_Add>", "<KeyPress-equal>"):
            w.bind(seq, lambda e: self._on_plus_minus(1))
        for seq in ("<KeyPress-minus>", "<KP_Subtract>"):
            w.bind(seq, lambda e: self._on_plus_minus(-1))
        w.bind("<KeyPress-i>", self.show_info)
        w.bind("<KeyPress-I>", self.show_info)
        w.bind("<KeyPress-h>", lambda e: self.toggle_favorite())
        w.bind("<KeyPress-H>", lambda e: self.toggle_favorite())
        w.protocol("WM_DELETE_WINDOW", self.close)

        c = self.canvas
        c.bind("<Configure>", lambda e: self._render())
        c.bind("<MouseWheel>", self._on_wheel)
        c.bind("<Button-4>", self._on_wheel)   # Linux
        c.bind("<Button-5>", self._on_wheel)   # Linux
        c.bind("<ButtonPress-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_drag)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-Button-1>", self._on_double)
        c.bind("<Motion>", self._on_motion)
        c.bind("<Button-3>", self._on_context)
        if sys.platform == "darwin":
            c.bind("<Button-2>", self._on_context)

        if not self._load(index):
            self.close()
            return
        self.win.focus_force()
        if slideshow:
            self.win.after(120, self.start_slideshow)

    # ── Buttonleiste ────────────────────────
    def _build_strip(self):
        app, px, bg = self.app, self.app.px, self.STRIP_BG
        self.strip_h = px(68)
        self.strip = tk.Frame(self.win, bg=bg, height=self.strip_h)
        self.strip.pack(side=tk.BOTTOM, fill=tk.X)
        self.strip.pack_propagate(False)
        self.status = tk.Label(self.strip, bg=bg, fg="#9aa4b2", font=("Segoe UI", 9), anchor="w")
        self.status.place(x=px(16), rely=0.5, anchor="w")
        self.hint_lbl = tk.Label(self.strip, bg=bg, fg="#6f7a89", font=("Segoe UI", 9), anchor="e")
        self.hint_lbl.place(relx=1.0, x=-px(16), rely=0.5, anchor="e")
        self._lblfont = tkfont.Font(family="Segoe UI", size=9)
        self._status_text, self._status_fg = "", "#9aa4b2"
        self.strip.bind("<Configure>", lambda e: self._apply_labels())

        groups = [
            [dict(key="zoom", icon="zoom", tip="Zoom (Menü)", cmd=self._zoom_menu),
             dict(key="fit", icon="fit", tip="Anpassen / Originalgröße", cmd=self.fit_toggle)],
            [dict(key="prev", icon="prev", tip="Vorheriges Bild (←)", cmd=lambda: self._on_arrow(-1)),
             dict(key="play", big="play", tip="Diashow starten (F5)", cmd=self.start_slideshow,
                  enabled=lambda: self._any_image),
             dict(key="next", icon="next", tip="Nächstes Bild (→)", cmd=lambda: self._on_arrow(1))],
            [dict(key="fav", icon=lambda: "hearton" if self._is_fav() else "heart", tip=self._fav_tip,
                  cmd=self.toggle_favorite),
             dict(key="rotl", icon="rotl", tip="Nach links drehen (L)", cmd=lambda: self.rotate(-90)),
             dict(key="rotr", icon="rotr", tip="Nach rechts drehen (R)", cmd=lambda: self.rotate(90)),
             dict(key="del", icon="trash", tip="In den Papierkorb (Entf)", cmd=self.delete_current)],
            [dict(key="close", icon="xred", tip="Schließen (Esc)", cmd=self.close)],
        ]
        self.tb = ToolBar(self.strip, app, groups, bg, on_tip=self._set_tip)
        slide_groups = [
            [dict(key="prev", icon="prev", tip="Zurück (←)", cmd=lambda: self.slide_step(-1)),
             dict(key="play", big=lambda: "play" if self.slide_paused else "pause",
                  tip=lambda: "Fortsetzen (Leertaste)" if self.slide_paused else "Pause (Leertaste)",
                  cmd=self.slide_toggle_pause),
             dict(key="next", icon="next", tip="Weiter (→ oder Klick)", cmd=lambda: self.slide_step(1))],
            [dict(key="minus", icon="minus", tip="Kürzere Anzeigedauer (−)",
                  cmd=lambda: self.slide_change_secs(-1)),
             dict(key="secs", text=lambda: f"{self.slide_secs} s", w=62, tip="Anzeigedauer pro Bild wählen",
                  cmd=self._secs_menu),
             dict(key="plus", icon="plus", tip="Längere Anzeigedauer (+)",
                  cmd=lambda: self.slide_change_secs(1))],
            [dict(key="fav", icon=lambda: "hearton" if self._is_fav() else "heart", tip=self._fav_tip,
                  cmd=self.toggle_favorite),
             dict(key="close", icon="close", tip="Diashow beenden (Esc)", cmd=self.stop_slideshow)],
        ]
        self.tb_slide = ToolBar(self.strip, app, slide_groups, bg, on_tip=self._set_tip)
        self.tb.place(relx=0.5, rely=0.5, anchor="center")
        self._set_tip("")

    def _has_images(self):
        return any(not is_video(p) for p in self.paths)

    _any_image = True

    def _set_tip(self, text):
        if text:
            self._status_text, self._status_fg = text, "#d6e2f2"
        else:
            name = os.path.basename(self.paths[self.index]) if self.paths else ""
            self._status_text, self._status_fg = f"{name}   ({self.index + 1} / {len(self.paths)})", "#9aa4b2"
        self._tip = text
        self._apply_labels()

    def _apply_labels(self):
        """Beschriftungen links/rechts der Leiste so kürzen, dass sie die Knöpfe nie überdecken."""
        px = self.app.px
        tb = self.tb_slide if self.slide_on else self.tb
        side = (self.strip.winfo_width() - tb.winfo_reqwidth()) // 2 - px(28)
        self.status.configure(text=_ellipsize(self._lblfont, self._status_text, side), fg=self._status_fg)
        hint = ("Klick = nächstes Bild   ·   Leertaste = Pause   ·   Rechtsklick = Menü" if self.slide_on
                else "Rechtsklick = Menü   ·   i = Infos   ·   H = Favorit   ·   Esc = Schließen")
        if self._lblfont.measure(hint) > side and not self.slide_on:
            hint = "Rechtsklick = Menü   ·   i = Infos   ·   Esc = Schließen"
        if self._lblfont.measure(hint) > side:
            hint = "Rechtsklick = Menü" if self._lblfont.measure("Rechtsklick = Menü") <= side else ""
        self.hint_lbl.configure(text=hint)

    # ── Laden ───────────────────────────────
    def _canvas_size(self):
        return self.canvas.winfo_width(), self.canvas.winfo_height()

    @staticmethod
    def _prep(path, rot, cw, ch):
        """Im Hintergrund: Bild laden und gleich auf Fenstergröße rechnen (Prefetch)."""
        img = load_full_image(path, rot)
        return img, (fit_view(img, cw, ch) if cw > 10 and ch > 10 else None), (cw, ch)

    def _get_image(self, index):
        """→ (Bild, vorgerechnete Ansicht oder None, Fenstergröße dazu)"""
        fut = self._futures.pop(index, None)
        if fut is not None:
            try:
                return fut.result()
            except Exception:
                pass
        path = self.paths[index]
        return load_full_image(path, self.app.get_rotation(path)), None, None

    def _neighbors(self):
        n = len(self.paths)
        if self.slide_on and self._seq:
            m = len(self._seq)
            wanted = {self._seq[(self._seq_pos + 1) % m], self._seq[(self._seq_pos - 1) % m]}
        else:
            wanted = {(self.index + 1) % n, (self.index - 1) % n}
        return {i for i in wanted if i != self.index and not is_video(self.paths[i])}

    def _prefetch(self):
        if self._closed or not self.win.winfo_exists() or len(self.paths) < 2:
            return
        wanted = self._neighbors()
        for i in list(self._futures):
            if i not in wanted:
                self._futures.pop(i).cancel()
        for i in wanted:
            if i not in self._futures:
                p = self.paths[i]
                cw, ch = self._canvas_size()
                self._futures[i] = self._pool.submit(self._prep, p, self.app.get_rotation(p), cw, ch)

    def _load(self, index):
        path = self.paths[index]
        try:
            img, fitv, size = self._get_image(index)
        except Exception as ex:
            messagebox.showerror("Fehler", f"Bild konnte nicht geöffnet werden:\n{ex}", parent=self.win)
            return False
        self.index = index
        self.img = img
        self._fit_cache = (img, size, fitv) if fitv is not None else None
        self.zoom = 1.0
        self.cx, self.cy = img.width / 2, img.height / 2
        self.win.title(os.path.basename(path))
        self._set_tip("")
        self.app._refresh_info(path)           # offenes Info-Fenster mitführen
        self.win.after(60, self._prefetch)
        return True

    def navigate(self, step):
        if len(self.paths) < 2:
            return
        new = (self.index + step) % len(self.paths)
        if is_video(self.paths[new]):                 # Video → der Player übernimmt
            self.app._switch_to(self, new)
            return
        if self._load(new):
            self._render()

    # ── Darstellung ─────────────────────────
    def _fit(self, cw, ch):
        return min(cw / self.img.width, ch / self.img.height)

    def _render(self, fast=False):
        if self.img is None or self._closed:
            return
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return
        iw, ih = self.img.size
        scale = self._fit(cw, ch) * self.zoom
        vw, vh = cw / scale, ch / scale   # sichtbarer Bildausschnitt

        # Mittelpunkt begrenzen (Bild kleiner als Fenster → zentrieren)
        self.cx = iw / 2 if vw >= iw else min(max(self.cx, vw / 2), iw - vw / 2)
        self.cy = ih / 2 if vh >= ih else min(max(self.cy, vh / 2), ih - vh / 2)
        left, top = self.cx - vw / 2, self.cy - vh / 2

        box = (max(0, int(math.floor(left))), max(0, int(math.floor(top))),
               min(iw, int(math.ceil(left + vw))), min(ih, int(math.ceil(top + vh))))
        if box[2] <= box[0] or box[3] <= box[1]:
            return
        out = (max(1, round((box[2] - box[0]) * scale)),
               max(1, round((box[3] - box[1]) * scale)))

        whole = box == (0, 0, iw, ih)
        view = None
        fc = self._fit_cache
        if whole and fc is not None and fc[0] is self.img and fc[1] == (cw, ch) and fc[2].size == out:
            view = fc[2]                                    # schon (im Hintergrund) fertig gerechnet
        if view is None:
            if fast:
                resample = Image.BILINEAR
            elif scale < 1:
                resample = Image.LANCZOS
            else:
                resample = Image.BICUBIC
            # Nur den sichtbaren Ausschnitt skalieren (box, ohne Zwischenkopie) – schnell auch bei 24 MP
            view = self.img.resize(out, resample, box=box, reducing_gap=2.0 if scale < 1 else None)
            if whole and not fast:
                self._fit_cache = (self.img, (cw, ch), view)
        x, y = round((box[0] - left) * scale), round((box[1] - top) * scale)
        ph = self.photo
        if ph is not None and self._item is not None and (ph.width(), ph.height()) == view.size:
            ph.paste(view)                                  # gleiche Größe: vorhandenes Tk-Bild überschreiben
            self.canvas.coords(self._item, x, y)
        else:
            self.photo = ImageTk.PhotoImage(view)           # Referenz halten (sonst GC)
            self.canvas.delete("img")
            self._item = self.canvas.create_image(x, y, image=self.photo, anchor="nw", tags="img")
        self.canvas.tag_lower("img")
        self._draw_overlay()
        self._draw_pause_badge()
        self.canvas.tag_raise("toast")
        self.tb.refresh()

    def _drag_render(self):
        self._drag_job = None
        if not self._closed:
            self._render(fast=True)

    def _render_interactive(self):
        """Beim Zoomen erst schnell (bilinear), nach kurzer Ruhe scharf nachrechnen."""
        self._render(fast=True)
        if self._refine_job is not None:
            try:
                self.win.after_cancel(self._refine_job)
            except tk.TclError:
                pass
        self._refine_job = self.win.after(170, self._refine)

    def _refine(self):
        self._refine_job = None
        if not self._closed:
            self._render()

    def _draw_pause_badge(self):
        """Solange die Diashow pausiert, bleibt oben links ein „Pause“-Hinweis stehen."""
        c, px = self.canvas, self.app.px
        c.delete("pausebadge")
        if not (self.slide_on and self.slide_paused):
            return
        t = c.create_text(px(36), px(32), text="❚❚  Pause", anchor="w", fill="#ffffff",
                          font=("Segoe UI", 12, "bold"), tags="pausebadge")
        x0, y0, x1, y1 = c.bbox(t)
        r = c.create_rectangle(x0 - px(12), y0 - px(7), x1 + px(12), y1 + px(7), fill="#000000",
                               outline="#5a6573", tags="pausebadge")
        c.tag_lower(r, t)

    # ── Zoom ────────────────────────────────
    def _cur_scale(self):
        return self._fit(self.canvas.winfo_width(), self.canvas.winfo_height()) * self.zoom

    def fit_window(self):
        if self.img is None or self.slide_on:
            return
        self.zoom = 1.0
        self.cx, self.cy = self.img.width / 2, self.img.height / 2
        self._render()
        self._toast_zoom()

    def _toast_zoom(self):
        self._toast(f"{round(self._cur_scale() * 100)} %", 800)

    def set_scale(self, scale):
        """Absoluten Maßstab setzen (1.0 = 100 % = Originalgröße), Bildmitte bleibt."""
        if self.img is None or self.slide_on:
            return
        fit = self._fit(self.canvas.winfo_width(), self.canvas.winfo_height())
        self.zoom = clamp(scale / fit, 0.02, self.MAX_ZOOM)
        self._render()
        self._toast_zoom()

    def zoom_by(self, factor):
        if self.img is None or self.slide_on:
            return
        new = clamp(self.zoom * factor, min(1.0, self.zoom), self.MAX_ZOOM)
        if abs(new - self.zoom) > 1e-9:
            self.zoom = new
            self._render_interactive()
            self._toast_zoom()

    def fit_toggle(self):
        if self.img is None or self.slide_on:
            return
        if abs(self.zoom - 1.0) < 0.02:
            self.set_scale(1.0)                       # von „angepasst“ zur Originalgröße
        else:
            self.fit_window()

    def _zoom_menu(self):
        if self.slide_on:
            return
        cur = round(self._cur_scale() * 100)
        fit_now = abs(self.zoom - 1.0) < 0.02

        def pct(p):
            return dict(label=f"{p} %", checked=(not fit_now and cur == p), cmd=lambda: self.set_scale(p / 100))
        items = [dict(label="Vergrößern", cmd=lambda: self.zoom_by(1.25)),
                 dict(label="Verkleinern", cmd=lambda: self.zoom_by(0.8)),
                 dict(sep=True),
                 dict(label="An Fenster anpassen", checked=fit_now, cmd=self.fit_window),
                 pct(100), pct(200), pct(400)]
        x, y = self.tb.anchor("zoom")
        self.app._popup_menu(items, x, y)

    # ── Bedienung ───────────────────────────
    def _on_wheel(self, event):
        if self.img is None:
            return
        up = getattr(event, "num", 0) == 4 or getattr(event, "delta", 0) > 0
        if self.slide_on:                         # in der Diashow: Mausrad blättert
            self.slide_step(-1 if up else 1)
            return
        new_zoom = min(self.MAX_ZOOM, max(min(1.0, self.zoom), self.zoom * (1.25 if up else 0.8)))
        if abs(new_zoom - self.zoom) < 1e-9:
            return
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        fit = self._fit(cw, ch)
        old_scale, new_scale = fit * self.zoom, fit * new_zoom
        # Bildpunkt unter dem Mauszeiger festhalten
        ix = self.cx + (event.x - cw / 2) / old_scale
        iy = self.cy + (event.y - ch / 2) / old_scale
        self.zoom = new_zoom
        self.cx = ix - (event.x - cw / 2) / new_scale
        self.cy = iy - (event.y - ch / 2) / new_scale
        self._render_interactive()
        self._toast_zoom()

    def _on_arrow(self, step):
        if self.slide_on:
            self.slide_step(step)
        else:
            self.navigate(step)

    def _on_space(self, event=None):
        if self.slide_on:
            self.slide_toggle_pause()
        else:
            self.navigate(1)

    def _on_escape(self, event=None):
        if self.slide_on:
            self.stop_slideshow()
        else:
            self.close()

    def _on_plus_minus(self, sign):
        if self.slide_on:
            self.slide_change_secs(sign)
        else:
            self.zoom_by(1.25 if sign > 0 else 0.8)

    # ── Info-Symbol (oben rechts) ───────────
    def _icon_center(self):
        return (self.canvas.winfo_width() - self._icon_r - self.app.px(16),
                self._icon_r + self.app.px(16))

    def _in_icon(self, x, y):
        if self.slide_on:
            return False
        cx, cy = self._icon_center()
        return (x - cx) ** 2 + (y - cy) ** 2 <= (self._icon_r + self.app.px(3)) ** 2

    def _draw_overlay(self):
        self.canvas.delete("ovl")
        if self.slide_on:
            return
        cx, cy = self._icon_center()
        r = self._icon_r
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#1a1a1a",
                                outline="#9a9a9a", width=max(1, self.app.px(2)), tags="ovl")
        self.canvas.create_text(cx, cy, text="i", font=("Segoe UI", 14, "bold"),
                                fill="#ffffff", tags="ovl")
        self.canvas.tag_raise("ovl")

    def show_info(self, event=None):
        """Alle Bildinfos in einem Fenster zeigen (bleibt über dem Vollbild)."""
        self.app._show_info(self.paths[self.index], keep_on_top=True)
        self.win.after(250, self.win.focus_force)     # Pfeiltasten sollen weiter blättern

    def _on_motion(self, event):
        if self.slide_on:
            self._poke_bar()
            self.canvas.configure(cursor="hand2")
            return
        self.canvas.configure(cursor="hand2" if self._in_icon(event.x, event.y) else "")

    def _on_press(self, event):
        self.app._close_menu()
        self._icon_down = self._in_icon(event.x, event.y)
        self._drag = None if self._icon_down else (event.x, event.y)
        self._moved = False

    def _on_drag(self, event):
        if self._drag is None or self.slide_on or self.img is None:
            return
        if abs(event.x - self._drag[0]) + abs(event.y - self._drag[1]) > 3:
            self._moved = True
        if self.zoom <= 1.0001:
            return
        scale = self._fit(self.canvas.winfo_width(), self.canvas.winfo_height()) * self.zoom
        self.cx -= (event.x - self._drag[0]) / scale
        self.cy -= (event.y - self._drag[1]) / scale
        self._drag = (event.x, event.y)
        if self._drag_job is None:                       # viele Mausbewegungen → ein Neuzeichnen
            self._drag_job = self.win.after_idle(self._drag_render)

    def _on_release(self, event):
        self._drag = None
        if self._drag_job is not None:
            try:
                self.win.after_cancel(self._drag_job)
            except tk.TclError:
                pass
            self._drag_job = None
        if self.slide_on:                                  # Klick = nächstes Bild
            if time.monotonic() - self.app._menu_closed_t < 0.35:
                return                                     # Klick diente nur dazu, das Menü zu schließen
            if time.monotonic() - self._last_step > 0.25:
                self.slide_step(1)
            return
        if self._icon_down:
            self._icon_down = False
            if self._in_icon(event.x, event.y):
                self.show_info()
            return
        if self.zoom > 1.0001:
            self._render()   # wieder in voller Qualität

    def _on_double(self, event):
        if self.slide_on or self._in_icon(event.x, event.y):
            return
        # Doppelklick auf die Vorschau soll das Bild nicht sofort wieder schließen
        if time.monotonic() - self._opened_at > 0.7:
            self.close()

    # ── Kontextmenü, Drehen, Löschen, Kopieren ─
    def _on_context(self, event):
        if self.slide_on:
            self._poke_bar()
            items = self._slide_menu_items()
        else:
            items = self.app._media_menu_items(self.paths[self.index], host=self)
        self.app._popup_menu(items, event.x_root, event.y_root, serial=event.serial)

    def rotate(self, delta):
        if self.slide_on or self.img is None:
            return
        self.app._rotate_media(self.paths[self.index], delta, host=self)

    def apply_rotation(self, delta):
        """Von der App aufgerufen, nachdem die Drehung gespeichert wurde."""
        self.img = _rotate_cw(self.img, delta)
        self._fit_cache = None
        self.zoom = 1.0
        self.cx, self.cy = self.img.width / 2, self.img.height / 2
        self._render()

    def delete_current(self):
        self.app._delete_media(self.paths[self.index], host=self)

    # ── Favorit ──
    def _is_fav(self):
        return bool(self.paths) and self.app.is_favorite(self.paths[self.index])

    def _fav_tip(self):
        return "Aus Favoriten entfernen (H)" if self._is_fav() else "Als Favorit markieren (H)"

    def toggle_favorite(self):
        if not self.paths:
            return
        self.app._toggle_favorite(self.paths[self.index], host=self)

    def on_favorite_changed(self, now_fav):
        """Von der App nach dem Umschalten aufgerufen: Herz neu zeichnen, Hinweis zeigen."""
        self.tb.refresh()
        self.tb_slide.refresh()
        self._set_tip(self._fav_tip())
        self._toast("♥  Zu den Favoriten hinzugefügt" if now_fav else "♡  Aus den Favoriten entfernt", 1300)

    def copy_current(self):
        self.app._copy_media(self.paths[self.index])
        self._toast("In die Zwischenablage kopiert")

    def remove_current(self, path):
        """Von der App nach erfolgreichem Löschen aufgerufen: zum nächsten Medium wechseln."""
        if path not in self.paths:
            return
        i = self.paths.index(path)
        self.paths.pop(i)
        for f in self._futures.values():
            f.cancel()
        self._futures.clear()
        if not self.paths:
            self.close()
            return
        self._any_image = self._has_images()
        self.tb.refresh()
        idx = i % len(self.paths)
        if self.slide_on:
            images = [k for k, p in enumerate(self.paths) if not is_video(p)]
            if not images:
                self.close()
                return
            idx = next((k for k in images if k >= idx), images[0])
            self._slide_build_seq(idx)
        elif is_video(self.paths[idx]):
            self.app._switch_to(self, idx)
            return
        if self._load(idx):
            self._render()
            if self.slide_on:
                self._slide_schedule()

    # ── Hinweis-Einblendung ──────────────────
    def _toast(self, text, ms=1500):
        c, px = self.canvas, self.app.px
        c.delete("toast")
        t = c.create_text(c.winfo_width() // 2, px(64), text=text, fill="#ffffff",
                          font=("Segoe UI", 13, "bold"), tags="toast")
        x0, y0, x1, y1 = c.bbox(t)
        r = c.create_rectangle(x0 - px(16), y0 - px(9), x1 + px(16), y1 + px(9), fill="#000000",
                               outline="#5a6573", tags="toast")
        c.tag_lower(r, t)
        c.tag_raise("toast")
        if self._toast_job is not None:
            self.win.after_cancel(self._toast_job)
        self._toast_job = self.win.after(ms, lambda: c.delete("toast"))

    # ── Diashow ─────────────────────────────
    def _valid_secs(self, v):
        try:
            v = int(v)
        except (TypeError, ValueError):
            return 5
        return min(self.SLIDE_STEPS, key=lambda s: abs(s - v))

    def toggle_slideshow(self):
        if self.slide_on:
            self.stop_slideshow()
        else:
            self.start_slideshow()

    def _slide_build_seq(self, start_index):
        imgs = [i for i, p in enumerate(self.paths) if not is_video(p)]
        if self.slide_shuffle:
            rest = [i for i in imgs if i != start_index]
            random.shuffle(rest)
            self._seq = ([start_index] if start_index in imgs else []) + rest
        else:
            self._seq = imgs
        self._seq_pos = self._seq.index(start_index) if start_index in self._seq else 0

    def start_slideshow(self):
        if self.slide_on or self._closed:
            return
        imgs = [i for i, p in enumerate(self.paths) if not is_video(p)]
        if not imgs:
            return
        start = self.index if self.index in imgs else next((i for i in imgs if i > self.index), imgs[0])
        self.slide_on, self.slide_paused = True, False
        self._slide_build_seq(start)
        # Leiste wird zur Einblendung am unteren Rand
        self.strip.pack_forget()
        self.strip.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=self.strip_h)
        self.strip.lift()
        self.tb.place_forget()
        self.tb_slide.place(relx=0.5, rely=0.5, anchor="center")
        self.tb_slide.refresh()
        self._apply_labels()
        if start != self.index:
            self._load(start)
        else:
            self.zoom = 1.0
            self.cx, self.cy = self.img.width / 2, self.img.height / 2
            self._set_tip("")
            self.win.after(40, self._prefetch)
        self._render()
        self._poke_bar()
        self._slide_schedule()
        self._toast(f"Diashow  ·  {self.slide_secs} s pro Bild  ·  Klick = weiter", 2200)

    def stop_slideshow(self):
        if not self.slide_on:
            return
        self.slide_on = False
        self._cancel_jobs(slide=True, bar=True)
        self.canvas.delete("pausebadge")
        self.strip.place_forget()
        self.tb_slide.place_forget()
        self.tb.place(relx=0.5, rely=0.5, anchor="center")
        self.strip.pack(side=tk.BOTTOM, fill=tk.X, before=self.canvas)
        self.canvas.configure(cursor="")
        self._set_tip("")
        self._render()
        self.win.after(40, self._prefetch)

    def _cancel_jobs(self, slide=False, bar=False):
        if slide and self._slide_job is not None:
            self.win.after_cancel(self._slide_job)
            self._slide_job = None
        if bar and self._bar_job is not None:
            self.win.after_cancel(self._bar_job)
            self._bar_job = None

    def _slide_schedule(self):
        self._cancel_jobs(slide=True)
        if self.slide_on and not self.slide_paused and not self._closed:
            self._slide_job = self.win.after(int(self.slide_secs * 1000), self._slide_tick)

    def _slide_tick(self):
        self._slide_job = None
        self.slide_step(1, auto=True)

    def slide_step(self, d, auto=False):
        if not self.slide_on or not self._seq:
            return
        pos = self._seq_pos + d
        if not 0 <= pos < len(self._seq):
            if self.slide_repeat:
                pos %= len(self._seq)
            elif d > 0:
                self._toast("Ende der Diashow", 1800)       # beim letzten Bild stehen bleiben
                self.slide_paused = True
                self._cancel_jobs(slide=True)
                self._draw_pause_badge()
                self.tb_slide.refresh()
                return
            else:
                pos = 0
        self._last_step = time.monotonic()
        if len(self._seq) > 1 or not auto:
            self._seq_pos = pos
            if self._load(self._seq[pos]):
                self._render()
        self._slide_schedule()

    def slide_toggle_pause(self):
        if not self.slide_on:
            return
        self.slide_paused = not self.slide_paused
        if not self.slide_paused:                    # bei Pause zeigt der Badge den Zustand dauerhaft
            self._toast("Fortgesetzt", 1100)
        self._slide_schedule()
        self._draw_pause_badge()
        self.tb_slide.refresh()
        self._poke_bar()

    def slide_change_secs(self, direction):
        steps = self.SLIDE_STEPS
        i = steps.index(self.slide_secs)
        self._set_secs(steps[clamp(i + direction, 0, len(steps) - 1)])

    def _set_secs(self, secs):
        self.slide_secs = self._valid_secs(secs) if secs not in self.SLIDE_STEPS else secs
        self.app.cfg["slide_secs"] = self.slide_secs
        self.app._schedule_save()
        self._toast(f"Anzeigedauer: {self.slide_secs} s pro Bild", 1300)
        self._slide_schedule()
        self.tb_slide.refresh()
        self._poke_bar()

    def _secs_menu(self):
        items = [dict(label=f"{s} Sekunden" if s != 1 else "1 Sekunde", checked=(s == self.slide_secs),
                      cmd=lambda v=s: self._set_secs(v)) for s in self.SLIDE_STEPS]
        x, y = self.tb_slide.anchor("secs")
        self.app._popup_menu(items, x, y)

    def _set_flag(self, name, value):
        setattr(self, name, value)
        self.app.cfg["slide_" + name.split("_", 1)[1]] = value
        self.app._schedule_save()
        if name == "slide_shuffle" and self.slide_on:
            self._slide_build_seq(self.index)
        self._slide_schedule()

    def _slide_menu_items(self):
        sec_items = [dict(label=f"{s} Sekunden" if s != 1 else "1 Sekunde", checked=(s == self.slide_secs),
                          cmd=lambda v=s: self._set_secs(v)) for s in self.SLIDE_STEPS]
        return [
            dict(label="Weiter", cmd=lambda: self.slide_step(1)),
            dict(label="Zurück", cmd=lambda: self.slide_step(-1)),
            dict(label="Fortsetzen" if self.slide_paused else "Pause", cmd=self.slide_toggle_pause),
            dict(sep=True),
            dict(label="Zufällige Reihenfolge", checked=self.slide_shuffle,
                 cmd=lambda: self._set_flag("slide_shuffle", not self.slide_shuffle)),
            dict(label="Wiederholen", checked=self.slide_repeat,
                 cmd=lambda: self._set_flag("slide_repeat", not self.slide_repeat)),
            dict(label="Anzeigedauer", sub=sec_items),
            dict(sep=True),
            dict(label="Diashow beenden", cmd=self.stop_slideshow),
        ]

    # Leiste in der Diashow: bei Mausbewegung einblenden, danach wieder ausblenden
    def _poke_bar(self):
        if not self.slide_on:
            return
        if not self.strip.winfo_ismapped():
            self.strip.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=self.strip_h)
            self.strip.lift()
        self.canvas.configure(cursor="hand2")
        self._cancel_jobs(bar=True)
        self._bar_job = self.win.after(2600, self._hide_bar)

    def _hide_bar(self):
        self._bar_job = None
        if not self.slide_on or self._closed:
            return
        try:
            py = self.win.winfo_pointery()
            inside = py >= self.strip.winfo_rooty() - 4
        except tk.TclError:
            inside = False
        if inside or self.app._menu is not None:           # Maus liegt auf der Leiste / Menü offen
            self._bar_job = self.win.after(1200, self._hide_bar)
            return
        self.strip.place_forget()
        self.canvas.configure(cursor="none")

    # ── Schließen ───────────────────────────
    def _shutdown(self):
        """Fenster schließen, ohne die App zu benachrichtigen (False = war schon zu)."""
        if self._closed or not self.win.winfo_exists():
            return False
        self._closed = True
        self.slide_on = False
        for job in (self._slide_job, self._bar_job, self._toast_job):
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except tk.TclError:
                    pass
        self.app._close_menu()
        try:
            self._pool.shutdown(wait=False, cancel_futures=True)
        except TypeError:                      # Python < 3.9
            self._pool.shutdown(wait=False)
        self.win.destroy()
        return True

    def close(self, event=None):
        path = self.paths[self.index] if self.paths else None
        if self._shutdown():
            self.app._viewer_closed(path)


# ──────────────────────────────────────────────
#  SCHNELLE BILDAUSGABE: unter Windows direkt per GDI ins Fenster (statt über Tk-PhotoImage,
#  das bei großen Bildern 20–30 ms pro Bild braucht). Mit Selbsttest und Rückfall auf Tk.
# ──────────────────────────────────────────────
_GDI_FAKE = None                         # Tests: Attrappe statt user32/gdi32
_GDI_CACHE = []


class _BMIH(ctypes.Structure):
    """BITMAPINFOHEADER (40 Byte)."""
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), ("biHeight", ctypes.c_int32),
                ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16),
                ("biCompression", ctypes.c_uint32), ("biSizeImage", ctypes.c_uint32),
                ("biXPelsPerMeter", ctypes.c_int32), ("biYPelsPerMeter", ctypes.c_int32),
                ("biClrUsed", ctypes.c_uint32), ("biClrImportant", ctypes.c_uint32)]


class _GdiApi:
    """Die wenigen Win32-Funktionen, die gebraucht werden – mit exakten Typen (auch unter 64 Bit sicher)."""

    def __init__(self):
        c = ctypes
        user32, gdi32, winmm = c.WinDLL("user32"), c.WinDLL("gdi32"), c.WinDLL("winmm")
        H, I, U = c.c_void_p, c.c_int, c.c_uint

        def fn(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f

        self.GetDC = fn(user32, "GetDC", H, H)
        self.ReleaseDC = fn(user32, "ReleaseDC", I, H, H)
        self.SetStretchBltMode = fn(gdi32, "SetStretchBltMode", I, H, I)
        self.ExcludeClipRect = fn(gdi32, "ExcludeClipRect", I, H, I, I, I, I)
        self.PatBlt = fn(gdi32, "PatBlt", I, H, I, I, I, I, c.c_uint32)
        self.StretchDIBits = fn(gdi32, "StretchDIBits", I, H, I, I, I, I, I, I, I, I,
                                c.c_void_p, c.c_void_p, U, c.c_uint32)
        self.GetPixel = fn(gdi32, "GetPixel", c.c_uint32, H, I, I)
        self.timeBeginPeriod = fn(winmm, "timeBeginPeriod", U, U)
        self.timeEndPeriod = fn(winmm, "timeEndPeriod", U, U)
        k32 = c.WinDLL("kernel32")
        self.GetCurrentThread = fn(k32, "GetCurrentThread", H)
        self.SetThreadPriority = fn(k32, "SetThreadPriority", I, H, I)


def _gdi_api():
    """Win32-Zugriff oder None (andere Systeme / Fehler)."""
    if _GDI_FAKE is not None:
        return _GDI_FAKE
    if sys.platform != "win32":
        return None
    if not _GDI_CACHE:
        try:
            _GDI_CACHE.append(_GdiApi())
        except (OSError, AttributeError):
            _GDI_CACHE.append(None)
    return _GDI_CACHE[0]


_timer_users = 0


def timer_resolution(on):
    """Windows: 1-ms-Zeitgeber anfordern. Sonst tickt after() nur im 15,6-ms-Takt, und die Bildabstände
    schwanken sichtbar (Ruckeln)."""
    global _timer_users
    api = _gdi_api()
    if api is None:
        return
    try:
        if on:
            if _timer_users == 0:
                api.timeBeginPeriod(1)
            _timer_users += 1
        elif _timer_users > 0:
            _timer_users -= 1
            if _timer_users == 0:
                api.timeEndPeriod(1)
    except Exception:
        pass


def lower_thread_priority():
    """Windows: den Dekodier-Thread etwas niedriger einstufen – Oberfläche und Ton haben Vorrang,
    wenn der Rechner voll ausgelastet ist."""
    api = _gdi_api()
    if api is None:
        return
    try:
        api.SetThreadPriority(api.GetCurrentThread(), -1)       # THREAD_PRIORITY_BELOW_NORMAL
    except Exception:
        pass


class VFrame:
    """Fertig gerechnetes Videobild für die GDI-Ausgabe: BGRA-Bytes, Zeilen von oben nach unten.
    w × h = gerechnete Größe, disp = Anzeigegröße (darauf wird gestreckt)."""
    __slots__ = ("buf", "w", "h", "stride", "disp", "keep")

    def __init__(self, buf, w, h, stride, disp, keep=None):
        self.buf, self.w, self.h, self.stride, self.disp, self.keep = buf, w, h, stride, disp, keep


class GdiSurface:
    """Zeichnet Videobilder direkt in das Fenster eines Tk-Widgets (StretchDIBits). Darüberliegende
    Tk-Widgets (Leiste, Hinweise) werden per Clip-Rechteck ausgespart."""
    SRCCOPY, BLACKNESS, COLORONCOLOR = 0x00CC0020, 0x00000042, 3
    CLR_INVALID = 0xFFFFFFFF

    def __init__(self, widget, api=None):
        self.widget = widget
        self.api = api or _gdi_api()
        self.hwnd = None
        self.ok = False
        self.hidden = False              # Selbsttest nicht möglich, weil das Fenster (noch) nicht sichtbar ist
        self.reason = ""
        self.last_rect = None
        self._bmi = _BMIH(ctypes.sizeof(_BMIH), 0, 0, 1, 32, 0, 0, 0, 0, 0, 0)
        if self.api is None:
            self.reason = "kein Windows"
            return
        try:
            self.hwnd = int(widget.winfo_id())
            self.ok = self._selftest()
        except Exception as ex:
            self.reason = f"{type(ex).__name__}: {ex}"
            self.ok = False

    def _put(self, hdc, buf, bw, bh, stride, x, y, dw, dh):
        bmi = self._bmi
        bmi.biWidth, bmi.biHeight = stride, -bh              # negative Höhe = von oben nach unten
        bmi.biSizeImage = stride * bh * 4
        return self.api.StretchDIBits(hdc, x, y, dw, dh, 0, 0, bw, bh, buf, ctypes.byref(bmi), 0, self.SRCCOPY)

    def _selftest(self):
        """2×2-Testbild (rot, grün / blau, weiß) zeichnen und die Pixel zurücklesen: prüft Sichtbarkeit,
        Farbreihenfolge und Orientierung, bevor echte Bilder darüber laufen."""
        api = self.api
        hdc = api.GetDC(self.hwnd)
        if not hdc:
            self.reason = "GetDC fehlgeschlagen"
            return False
        try:
            api.SetStretchBltMode(hdc, self.COLORONCOLOR)
            test = bytes([0, 0, 255, 255,   0, 255, 0, 255,   255, 0, 0, 255,   255, 255, 255, 255])
            self._put(hdc, test, 2, 2, 2, 0, 0, 8, 8)
            got = [api.GetPixel(hdc, x, y) & 0xFFFFFFFF for (x, y) in ((2, 2), (6, 2), (2, 6), (6, 6))]
        finally:
            api.ReleaseDC(self.hwnd, hdc)
        if all(g == self.CLR_INVALID for g in got):
            self.hidden = True
            self.reason = "Fenster nicht sichtbar"
            return False
        if got != [0x0000FF, 0x00FF00, 0xFF0000, 0xFFFFFF]:
            self.reason = "Selbsttest: " + ", ".join(f"{g:06x}" for g in got)
            return False
        return True

    def blit(self, vf, excludes=()):
        """vf (VFrame) mittig ins Widget zeichnen. excludes = [(l, t, r, b), …] in Widget-Koordinaten."""
        api = self.api
        cw, ch = self.widget.winfo_width(), self.widget.winfo_height()
        dw, dh = vf.disp
        k = min(1.0, cw / float(dw), ch / float(dh))        # nie größer als das Fenster
        if k < 1.0:
            dw, dh = max(1, int(dw * k)), max(1, int(dh * k))
        x, y = (cw - dw) // 2, (ch - dh) // 2
        hdc = api.GetDC(self.hwnd)
        if not hdc:
            return False
        try:
            api.SetStretchBltMode(hdc, self.COLORONCOLOR)
            for (l, t, r, b) in excludes:
                api.ExcludeClipRect(hdc, l, t, r, b)
            if self.last_rect != (x, y, dw, dh):
                api.PatBlt(hdc, 0, 0, cw, ch, self.BLACKNESS)   # Ränder schwarz, wenn sich die Lage ändert
                self.last_rect = (x, y, dw, dh)
            self._put(hdc, vf.buf, vf.w, vf.h, vf.stride, x, y, dw, dh)
        finally:
            api.ReleaseDC(self.hwnd, hdc)
        return True


# ──────────────────────────────────────────────
#  VIDEO-ENGINE: Ton-Ausgabe + Dekodieren im Hintergrund-Thread
# ──────────────────────────────────────────────
class AudioOut:
    """Spielt 16-bit-Stereo (48 kHz) über sounddevice. Die verbrauchten Samples sind
    zugleich die Master-Uhr für die Bild-Synchronisation."""
    RATE = 48000
    BYTES_PER_FRAME = 4           # 2 Kanäle × 2 Byte
    last_error = ""

    def __init__(self):
        self._lock = threading.Lock()
        self._buf = bytearray()
        self._consumed = 0        # abgespielte Frames seit dem letzten reset()
        self._cb_t = 0.0          # Zeitpunkt des letzten Callbacks (für die geglättete Uhr)
        self._hi = 0.0            # größter gemeldeter Stand (die Uhr läuft nie rückwärts)
        self._running = False     # False → Stille ausgeben, nichts verbrauchen
        self.volume = 1.0
        self.latency = 0.0
        self._stream = None
        self.error = ""
        self.ok = self._open()

    @classmethod
    def create(cls):
        audio = cls()
        if audio.ok:
            return audio
        cls.last_error = audio.error or "Tonausgabe nicht verfügbar"
        return None

    def _open(self):
        if sd is None:
            self.error = "sounddevice ist nicht installiert (pip install sounddevice)"
            return False
        try:
            try:
                stream = sd.RawOutputStream(samplerate=self.RATE, channels=2, dtype="int16",
                                            latency="low", callback=self._callback)
            except Exception:
                stream = sd.RawOutputStream(samplerate=self.RATE, channels=2, dtype="int16",
                                            callback=self._callback)
            stream.start()
            self._stream = stream
            try:
                self.latency = float(stream.latency)
            except Exception:
                self.latency = 0.0
            return True
        except Exception as ex:
            self.error = f"Kein Audiogerät: {ex}"
            self._stream = None
            return False

    # Audio-Thread von PortAudio ------------------------------------------------
    def _callback(self, outdata, frames, time_info, status):
        need = frames * self.BYTES_PER_FRAME
        chunk = b""
        with self._lock:
            if self._running:
                if self._buf:
                    n = min(need, len(self._buf)) // self.BYTES_PER_FRAME * self.BYTES_PER_FRAME
                    chunk = bytes(self._buf[:n])
                    del self._buf[:n]
                    self._consumed += n // self.BYTES_PER_FRAME
                self._cb_t = time.perf_counter()
        vol = self.volume
        if chunk and vol < 0.995:
            if audioop is not None:
                chunk = audioop.mul(chunk, 2, vol)
            else:
                samples = array("h")
                samples.frombytes(chunk)
                chunk = array("h", [int(v * vol) for v in samples]).tobytes()
        outdata[:len(chunk)] = chunk
        if len(chunk) < need:
            outdata[len(chunk):need] = bytes(need - len(chunk))

    # Hauptthread / Reader-Thread -----------------------------------------------
    def write(self, data):
        with self._lock:
            self._buf += data

    def buffered_seconds(self):
        with self._lock:
            return len(self._buf) / (self.RATE * self.BYTES_PER_FRAME)

    def played_seconds(self):
        """Abgespielte Zeit. Der Ton wird blockweise (ca. 10 ms) verbraucht; zwischen zwei Callbacks wird
        mit der Systemzeit weitergezählt, damit die Bild-Uhr gleichmäßig läuft (sonst Takt-Ruckeln)."""
        with self._lock:
            t = self._consumed / self.RATE
            if self._running and self._cb_t:
                t += min(0.03, max(0.0, time.perf_counter() - self._cb_t))
            if t < self._hi:
                t = self._hi
            self._hi = t
            return t

    def set_running(self, running):
        with self._lock:
            self._running = bool(running)
            if running:
                self._cb_t = time.perf_counter()

    def reset(self):
        """Puffer leeren und Zähler auf 0 (nach Seek)."""
        with self._lock:
            self._buf.clear()
            self._consumed = 0
            self._cb_t = self._hi = 0.0
            self._running = False

    def close(self):
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass


class VideoEngine:
    """Dekodiert ein Video (und den Ton) in einem Hintergrund-Thread.

    Hauptthread: update() und pop_due() regelmäßig aufrufen, play()/pause()/seek() steuern.
    Der Reader-Thread greift nie auf Tk zu."""
    MAX_QUEUE = 24                 # fertig skalierte Bilder im Voraus (zusätzlich durch QUEUE_BYTES begrenzt)
    QUEUE_BYTES = 96_000_000
    BUDGET_TK = 2_300_000          # Pixel pro Bild, die Tk noch flüssig zeichnet
    BUDGET_GDI = 4_200_000         # … bei direkter GDI-Ausgabe (größere Fenster werden gestreckt)
    AUDIO_CLASS = AudioOut         # für Tests austauschbar

    def __init__(self, path, with_audio=True):
        if av is None:
            raise RuntimeError("PyAV ist nicht installiert (pip install av)")
        self.path = path
        self.container = av_open_raw(path)
        try:
            self.vs = self.container.streams.video[0]
        except IndexError:
            self.container.close()
            raise ValueError("Die Datei enthält keine Videospur.")
        for obj in (self.vs, self.vs.codec_context):
            try:
                obj.thread_type = "AUTO"
                break
            except Exception:
                continue

        self.duration = _container_duration(self.container, self.vs) or 0.0
        try:                                   # MPEG-TS/-PS beginnen oft nicht bei 0 s
            self.t0 = max(0.0, (self.container.start_time or 0) / 1_000_000.0)
        except Exception:
            self.t0 = 0.0
        rate = self.vs.average_rate or getattr(self.vs, "guessed_rate", None)
        try:
            self.fps = float(rate) if rate else 25.0
        except Exception:
            self.fps = 25.0
        if not 1.0 <= self.fps <= 240.0:
            self.fps = 25.0
        self.src_w = self.vs.width or self.vs.codec_context.width or 0
        self.src_h = self.vs.height or self.vs.codec_context.height or 0
        try:
            sar = float(self.vs.sample_aspect_ratio or 1)
        except Exception:
            sar = 1.0
        self.sar = sar if sar > 0 else 1.0
        self.rotation = _frame_rotation(None, self.vs)

        # Ton (optional)
        self.as_ = None
        self.audio = None
        self.audio_note = ""
        if with_audio and self.container.streams.audio:
            self.audio = self.AUDIO_CLASS.create()
            if self.audio is not None:
                self.as_ = self.container.streams.audio[0]
            else:
                self.audio_note = "Kein Ton: " + (self.AUDIO_CLASS.last_error or "kein Audiogerät")
        self._resampler = None

        # Zustand (geschützt durch _lock)
        self._lock = threading.Lock()
        self._vq = deque()               # (Medienzeit, PIL-Bild)
        self._gen = 0
        self._seek_req = None
        self._eof = False
        self._stop = False
        self._target = (max(2, self.src_w), max(2, self.src_h))
        self._target_set = threading.Event()
        self._output = "rgb"             # "rgb": PIL-Bilder für Tk · "bgra": VFrame für GDI
        self.max_budget = self.budget = self.BUDGET_TK
        self._qmax = self.MAX_QUEUE
        self.dropped = 0                 # Bilder, die zu spät waren und übersprungen wurden
        self.render_ms = 0.0             # Umrechnungszeit pro Bild (Reader-Thread, geglättet)
        self.render_size = self.disp_size = (0, 0)
        self._preview_pending = True     # nach Öffnen/Seek das erste Bild auch im Pause-Zustand zeigen
        self.error = ""

        # Uhr
        self._base = 0.0                 # Medienzeit beim Uhrstart
        self._want_play = False
        self._running = False
        self._wall_mode = self.audio is None   # True = Echtzeit-Uhr statt Ton-Uhr
        self._wall0 = None
        self._wall_acc = 0.0

        self._thread = threading.Thread(target=self._run, name="video-reader", daemon=True)
        self._thread.start()

    # ── Größe ────────────────────────────────
    def display_native(self):
        """Anzeigegröße in Pixeln (Seitenverhältnis + Drehung berücksichtigt)."""
        w, h = self.src_w * self.sar, self.src_h
        if self.rotation in (90, 270):
            w, h = h, w
        return max(2, int(round(w))), max(2, int(round(h)))

    def set_output(self, mode, budget=None):
        """Bildformat der Warteschlange: "rgb" (PIL, für Tk) oder "bgra" (VFrame, für GDI)."""
        with self._lock:
            self._output = mode
            self.max_budget = self.budget = int(budget or (self.BUDGET_GDI if mode == "bgra" else self.BUDGET_TK))
            self._vq.clear()
            self._preview_pending = True

    def preview_pending(self):
        with self._lock:
            return self._preview_pending

    def queue_len(self):
        with self._lock:
            return len(self._vq)

    def next_due_in(self):
        """Sekunden bis das nächste Bild fällig ist (None = keins/angehalten)."""
        with self._lock:
            if not self._vq or not self._running:
                return None
            due = self._vq[0][0]
        return due - self.clock()

    def set_target(self, w, h):
        """Verfügbarer Platz in Pixeln – das Bild wird seitenrichtig hineingerechnet."""
        self._target = (max(2, int(w)), max(2, int(h)))
        self._target_set.set()

    # ── Uhr / Steuerung (Hauptthread) ────────
    @property
    def want_play(self):
        return self._want_play

    def clock(self):
        if not self._wall_mode:
            return self._base + max(0.0, self.audio.played_seconds() - self.audio.latency)
        run = (time.monotonic() - self._wall0) if self._wall0 is not None else 0.0
        return self._base + self._wall_acc + run

    def position(self):
        pos = self.clock()
        return min(pos, self.duration) if self.duration else pos

    def play(self):
        self._want_play = True

    def pause(self):
        self._want_play = False
        self._freeze()

    def _freeze(self):
        if not self._running:
            return
        self._running = False
        if not self._wall_mode:
            self.audio.set_running(False)
        elif self._wall0 is not None:
            self._wall_acc += time.monotonic() - self._wall0
            self._wall0 = None

    def update(self):
        """Uhr starten, sobald Bild und Ton bereit sind (Hauptthread, oft aufrufen)."""
        if self._running and not self._wall_mode:
            with self._lock:
                eof = self._eof
            if eof and self.audio.buffered_seconds() < 0.02:
                # Ton ist zu Ende (Video läuft ggf. noch weiter): auf Echtzeit-Uhr umschalten,
                # sonst bliebe die Tonuhr stehen und die letzten Bilder würden nie fällig
                self._base = self.clock()
                self._wall_acc, self._wall0, self._wall_mode = 0.0, time.monotonic(), True
            return
        if not self._want_play or self._running:
            return
        with self._lock:
            have_frame = bool(self._vq)
            eof = self._eof
        audio_ready = self.audio is None or eof or self.audio.buffered_seconds() >= 0.15
        if (have_frame and audio_ready) or (eof and not have_frame):
            self._running = True
            if not self._wall_mode:
                self.audio.set_running(True)
            else:
                self._wall0 = time.monotonic()

    def pop_due(self):
        """Das jetzt fällige Bild (Medienzeit, PIL) oder None. Verspätete Bilder werden übersprungen."""
        with self._lock:
            if not self._vq:
                return None
            if not self._running:
                if self._preview_pending:             # angehalten/gesprungen: erstes Bild zeigen
                    self._preview_pending = False
                    return self._vq.popleft()
                return None
            now = self.clock()
            out, n = None, 0
            while self._vq and self._vq[0][0] <= now + 0.004:
                out = self._vq.popleft()
                n += 1
                self._preview_pending = False
            if n > 1:
                self.dropped += n - 1
            return out

    def ended(self):
        with self._lock:
            done = self._eof and not self._vq
        if not done:
            return False
        return self.audio is None or self.audio.buffered_seconds() < 0.02

    def seek(self, t):
        t = max(0.0, min(float(t), self.duration if self.duration else float(t)))
        with self._lock:
            self._gen += 1
            self._seek_req = (self._gen, t)
            self._vq.clear()
            self._eof = False
            self._preview_pending = True
        self._running = False
        self._base = t
        self._wall_acc = 0.0
        self._wall0 = None
        self._wall_mode = self.audio is None
        if self.audio is not None:
            self.audio.reset()

    def close(self):
        self._stop = True
        self._want_play = False
        self._target_set.set()
        self._thread.join(timeout=2.0)
        if self.audio is not None:
            self.audio.close()
        try:
            self.container.close()
        except Exception:
            pass

    # ── Reader-Thread ────────────────────────
    def _backpressure(self):
        with self._lock:
            video_full = len(self._vq) >= self._qmax
            video_empty = not self._vq
        if self.audio is None:
            return video_full
        buffered = self.audio.buffered_seconds()
        if video_full and buffered > 0.3:      # Bild voll, Ton gesund → warten
            return True
        return buffered > 2.5 and not video_empty

    def _run(self):
        lower_thread_priority()
        streams = [self.vs] + ([self.as_] if self.as_ is not None else [])
        self._target_set.wait(3.0)          # erst losdekodieren, wenn die Zielgröße bekannt ist
        demux = self.container.demux(*streams)
        gen, skip_until, last_t = 0, 0.0, None
        done = False
        try:
            while not self._stop:
                with self._lock:
                    req, self._seek_req = self._seek_req, None
                if req is not None:
                    gen, t = req
                    skip_until, last_t, done = t, None, False
                    try:
                        self.container.seek(int((t + self.t0) / float(self.vs.time_base)), stream=self.vs,
                                            backward=True, any_frame=False)
                    except Exception:
                        try:
                            self.container.seek(int((t + self.t0) * 1_000_000))
                        except Exception:
                            pass
                    for s in streams:
                        try:
                            s.codec_context.flush_buffers()
                        except Exception:
                            pass
                    self._resampler = None
                    demux = self.container.demux(*streams)
                    continue
                if done or self._backpressure():
                    # Puffer voll: kaum etwas zu tun → selten nachsehen (spart Strom im Pause-Zustand)
                    time.sleep(0.02 if (done or not self._running) else 0.006)
                    continue
                try:
                    packet = next(demux)
                except StopIteration:
                    packet = None
                except Exception:
                    packet = None
                if packet is None:
                    self._flush_audio(gen)
                    done = True
                    with self._lock:
                        if gen == self._gen:
                            self._eof = True
                    continue
                try:
                    frames = packet.decode()
                except Exception:
                    continue                          # beschädigtes Paket überspringen
                for frame in frames:
                    if self._stop:
                        break
                    if packet.stream.type == "video":
                        last_t = self._on_video(frame, gen, skip_until, last_t)
                    else:
                        self._on_audio(frame, gen, skip_until)
        except Exception as ex:                       # Reader darf nie lautlos sterben
            self.error = str(ex)
            with self._lock:
                self._eof = True

    def _on_video(self, frame, gen, skip_until, last_t):
        t = frame.time
        t = (t - self.t0) if t is not None else None
        if t is None:
            t = (last_t + 1.0 / self.fps) if last_t is not None else skip_until
        if t < skip_until - 0.5 / self.fps:
            return t
        if frame.width != self.src_w or frame.height != self.src_h:
            self.src_w, self.src_h = frame.width, frame.height
        if self._running and t < self.clock() - 0.08:
            return t        # Bild ist schon zu spät → nicht mehr umrechnen (hält Ton und Tempo flüssig)
        self.rotation = _frame_rotation(frame, self.vs)
        t_start = time.perf_counter()
        # _target ist nur der verfügbare Platz (Kasten); die Bildgröße bestimmt die Engine selbst –
        # so stimmt sie schon beim ersten Bild, auch bei gedrehten Handy-Videos.
        nw, nh = self.display_native()
        bw, bh = self._target
        scale = min(bw / nw, bh / nh)
        fw, fh = max(2, int(nw * scale)), max(2, int(nh * scale))        # Anzeigegröße
        rw, rh = fw, fh                                                   # gerechnete Größe
        if rw * rh > self.budget:                                         # Pixelbudget einhalten
            k = math.sqrt(self.budget / float(rw * rh))
            rw, rh = max(2, int(rw * k)), max(2, int(rh * k))
        mode = self._output
        if mode != "bgra":
            fw, fh = rw, rh                      # Tk zeigt 1:1 – gestreckt werden kann nur per GDI
        pw, ph = (rh, rw) if self.rotation in (90, 270) else (rw, rh)    # Größe vor dem Drehen
        if mode == "bgra":
            f2 = frame.reformat(width=pw, height=ph, format="bgra")
            plane = f2.planes[0]
            stride = plane.line_size // 4
            keep = (f2, plane)                   # hält den Speicher am Leben, solange das Bild gebraucht wird
            try:
                buf = (ctypes.c_char * plane.buffer_size).from_buffer(plane)    # ohne Kopie
            except Exception:
                buf = bytes(plane)
            if self.rotation:
                im = _rotate_image(Image.frombuffer("RGBA", (pw, ph), buf, "raw", "BGRA", stride * 4, 1),
                                   self.rotation)
                buf, stride, pw, ph, keep = im.tobytes("raw", "BGRA"), im.width, im.width, im.height, None
            payload = VFrame(buf, pw, ph, stride, (fw, fh), keep)
            size_bytes = len(buf)
        else:
            payload = _rotate_image(frame.reformat(width=pw, height=ph, format="rgb24").to_image(),
                                    self.rotation)
            size_bytes = rw * rh * 3
        ms = (time.perf_counter() - t_start) * 1000.0
        self.render_ms = ms if not self.render_ms else self.render_ms * 0.9 + ms * 0.1
        self.render_size, self.disp_size = (rw, rh), (fw, fh)
        self._qmax = max(4, min(self.MAX_QUEUE, int(self.QUEUE_BYTES / max(1, size_bytes))))
        with self._lock:
            if gen == self._gen:
                self._vq.append((t, payload))
        return t

    def _resample(self, frame):
        if self._resampler is None:
            self._resampler = av.AudioResampler(format="s16", layout="stereo", rate=AudioOut.RATE)
        out = self._resampler.resample(frame)
        if out is None:
            return []
        return out if isinstance(out, list) else [out]

    def _on_audio(self, frame, gen, skip_until):
        if self.audio is None:
            return
        ft = frame.time
        ft = (ft - self.t0) if ft is not None else None
        lead = 0.0
        if ft is not None and skip_until > 0:
            dur = frame.samples / float(frame.sample_rate or AudioOut.RATE)
            if ft + dur <= skip_until:
                return
            lead = max(0.0, skip_until - ft)
        for out in self._resample(frame):
            data = bytes(out.planes[0])[:out.samples * AudioOut.BYTES_PER_FRAME]
            if lead > 0:
                data = data[int(lead * AudioOut.RATE) * AudioOut.BYTES_PER_FRAME:]
                lead = 0.0
            if data:
                with self._lock:
                    if gen == self._gen:
                        self.audio.write(data)

    def _flush_audio(self, gen):
        if self.audio is None or self._resampler is None:
            return
        try:
            out = self._resampler.resample(None)
            frames = out if isinstance(out, list) else ([out] if out is not None else [])
        except Exception:
            return
        for f in frames:
            data = bytes(f.planes[0])[:f.samples * AudioOut.BYTES_PER_FRAME]
            if data:
                with self._lock:
                    if gen == self._gen:
                        self.audio.write(data)


# ──────────────────────────────────────────────
#  VIDEO-PLAYER (Fenster + Bedienleiste)
# ──────────────────────────────────────────────
class IconButton(tk.Canvas):
    """Kleiner Symbol-Knopf, gezeichnet statt als Schriftzeichen (immer scharf, DPI-fest)."""

    def __init__(self, parent, kind, size, command, bg, fg="#d5dbe5", hover="#ffffff"):
        super().__init__(parent, width=size, height=size, bg=bg, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.kind, self.size, self.command = kind, size, command
        self._fg, self._hover_fg, self._hover = fg, hover, False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.draw()

    def _set_hover(self, on):
        self._hover = on
        self.draw()

    def _on_release(self, e):
        if self.command and 0 <= e.x < self.size and 0 <= e.y < self.size:
            self.command()

    def set_kind(self, kind):
        if kind != self.kind:
            self.kind = kind
            self.draw()

    def draw(self):
        c = self._hover_fg if self._hover else self._fg
        s, k = self.size, self.kind
        m = s * 0.26
        lw = max(1.5, s * 0.075)
        self.delete("all")
        if k == "play":
            self.create_polygon(s * .36, m, s * .36, s - m, s * .77, s / 2, fill=c, outline=c)
        elif k == "pause":
            self.create_rectangle(s * .31, m, s * .45, s - m, fill=c, outline=c)
            self.create_rectangle(s * .55, m, s * .69, s - m, fill=c, outline=c)
        elif k == "prev":
            self.create_rectangle(s * .27, m, s * .35, s - m, fill=c, outline=c)
            self.create_polygon(s * .76, m, s * .76, s - m, s * .42, s / 2, fill=c, outline=c)
        elif k == "next":
            self.create_rectangle(s * .65, m, s * .73, s - m, fill=c, outline=c)
            self.create_polygon(s * .24, m, s * .24, s - m, s * .58, s / 2, fill=c, outline=c)
        elif k in ("vol", "mute"):
            self.create_polygon(s * .20, s * .40, s * .35, s * .40, s * .53, s * .25,
                                s * .53, s * .75, s * .35, s * .60, s * .20, s * .60,
                                fill=c, outline=c)
            if k == "vol":
                self.create_arc(s * .40, s * .32, s * .70, s * .68, start=-55, extent=110,
                                style="arc", outline=c, width=lw)
                self.create_arc(s * .40, s * .20, s * .86, s * .80, start=-55, extent=110,
                                style="arc", outline=c, width=lw)
            else:
                self.create_line(s * .62, s * .38, s * .84, s * .62, fill=c, width=lw)
                self.create_line(s * .84, s * .38, s * .62, s * .62, fill=c, width=lw)
        elif k == "info":
            self.create_oval(s * .16, s * .16, s * .84, s * .84, outline=c, width=lw)
            self.create_text(s / 2, s / 2, text="i", fill=c, font=("Segoe UI", max(8, int(s * .30)), "bold"))
        elif k == "close":
            self.create_line(m, m, s - m, s - m, fill=c, width=lw)
            self.create_line(s - m, m, m, s - m, fill=c, width=lw)
        elif k == "ext":        # „extern öffnen“: Rechteck mit Pfeil
            self.create_rectangle(s * .22, s * .30, s * .66, s * .78, outline=c, width=lw)
            self.create_line(s * .46, s * .54, s * .80, s * .20, fill=c, width=lw)
            self.create_polygon(s * .58, s * .18, s * .84, s * .16, s * .82, s * .42,
                                fill=c, outline=c)
        elif k in ("heart", "hearton"):
            pts = [v for p in heart_points(s / 2, s / 2, s * .56) for v in p]
            if k == "hearton":
                red = "#ff8aa2" if self._hover else "#ff5c7c"
                self.create_polygon(pts, fill=red, outline=red, width=1)
            else:
                self.create_polygon(pts, fill="", outline=c, width=lw)
        elif k == "full":
            for (x, y, dx, dy) in ((.22, .22, 1, 1), (.78, .22, -1, 1), (.22, .78, 1, -1), (.78, .78, -1, -1)):
                self.create_line(s * x, s * y, s * (x + dx * .2), s * y, fill=c, width=lw)
                self.create_line(s * x, s * y, s * x, s * (y + dy * .2), fill=c, width=lw)


class SlideBar(tk.Canvas):
    """Waagerechter Regler (Zeitleiste / Lautstärke) mit Ziehen und Klicken."""

    def __init__(self, parent, height, on_change=None, on_commit=None, bg="#10141b",
                 track="#3a4250", fill="#5aa9e6", knob="#ffffff", thick=4, radius=7):
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.value, self._drag = 0.0, False
        self._on_change, self._on_commit = on_change, on_commit
        self._colors = (track, fill, knob)
        self._thick, self._r = thick, radius
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)

    def _val(self, x):
        span = max(1, self.winfo_width() - 2 * self._r)
        return clamp((x - self._r) / span, 0.0, 1.0)

    def set_value(self, v):
        if not self._drag:
            v = clamp(v, 0.0, 1.0)
            span = max(1, self.winfo_width() - 2 * self._r)
            if int(v * span) != int(self.value * span) or not self.find_all():   # nur bei sichtbarer Änderung
                self.value = v
                self._draw()
            else:
                self.value = v

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        track, fill, knob = self._colors
        r, t = self._r, self._thick
        x = r + self.value * (w - 2 * r)
        self.create_rectangle(r, h / 2 - t / 2, w - r, h / 2 + t / 2, fill=track, outline=track)
        self.create_rectangle(r, h / 2 - t / 2, x, h / 2 + t / 2, fill=fill, outline=fill)
        self.create_oval(x - r, h / 2 - r, x + r, h / 2 + r, fill=knob, outline=knob)

    def _press(self, e):
        self._drag, self.value = True, self._val(e.x)
        self._draw()
        if self._on_change:
            self._on_change(self.value)

    def _motion(self, e):
        if self._drag:
            self.value = self._val(e.x)
            self._draw()
            if self._on_change:
                self._on_change(self.value)

    def _release(self, e):
        if self._drag:
            self._drag, self.value = False, self._val(e.x)
            self._draw()
            if self._on_commit:
                self._on_commit(self.value)


class VideoPlayer:
    """Eingebauter Videoplayer (mp4, avi, mkv, mov, mpeg, wmv, webm …).

    Leertaste = Pause/Weiter, ← → = 5 s springen (Umschalt = 30 s), ↑ ↓ = Lautstärke,
    M = Ton aus, F / Doppelklick = Vollbild, Bild↑/Bild↓ = vorheriges/nächstes Medium,
    I = Infos, Esc = Schließen."""
    BAR_BG = "#10141b"

    def __init__(self, app, paths, index):
        self.app, self.paths, self.index = app, paths, index
        self.win = None
        self._job = None
        self._closed = False
        try:
            self.volume = clamp(float(app.cfg.get("volume", 0.8)), 0.0, 1.0)
        except (TypeError, ValueError):
            self.volume = 0.8
        self.engine = VideoEngine(paths[index])        # wirft bei Fehlern – dann gibt es noch kein Fenster
        try:
            self._setup()
        except Exception:
            self._shutdown()                           # nichts halb offen lassen
            raise

    def _setup(self):
        app, paths, index = self.app, self.paths, self.index
        px = app.px
        eng = self.engine
        self.muted = False
        self._ended = False
        self._fs = False
        self._photo = None
        self._photo_size = None
        self._gdi = None                 # GdiSurface (Windows) – sonst Tk-PhotoImage
        self._last_vf = None             # zuletzt gezeigtes GDI-Bild (Neuzeichnen bei Expose)
        self._img_item = None
        self._cost_ema, self._frames = 0.0, 0
        self._fps_n, self._fps_t, self._fps = 0, time.monotonic(), 0.0
        self._stats_on, self._stats_t = False, 0.0
        self._timer_on = False
        self._renderer_note = ""
        self._expose_job = None
        self._native = (0, 0)
        self._last_ui = 0.0
        self._last_motion = time.monotonic()
        self._bar_visible = True
        self._toast_job = None
        self._opened_at = time.monotonic()
        self._user_sized = False
        self._seeking = False
        self._apply_volume()

        self.win = tk.Toplevel(app.root)
        self.win.configure(bg="#000000")
        self.win.title(os.path.basename(paths[index]))
        self.canvas = tk.Canvas(self.win, bg="#000000", highlightthickness=0, bd=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self._build_bar()
        self.toast = tk.Label(self.win, bg="#000000", fg="#ffffff", font=("Segoe UI", 11),
                              padx=px(14), pady=px(6))
        self.stats_lbl = tk.Label(self.win, bg="#000000", fg="#9fe3a0", font=("Consolas", 10),
                                  justify="left", anchor="nw", padx=px(10), pady=px(6))
        self._fit_window()
        self.win.update_idletasks()
        self._init_renderer()                          # vor dem ersten Bild: GDI oder Tk wählen

        for seq, fn in (("<Escape>", self.close), ("<space>", self.toggle_play),
                        ("<Left>", lambda e: self.skip(-5)), ("<Right>", lambda e: self.skip(5)),
                        ("<Shift-Left>", lambda e: self.skip(-30)), ("<Shift-Right>", lambda e: self.skip(30)),
                        ("<Up>", lambda e: self.change_volume(0.05)), ("<Down>", lambda e: self.change_volume(-0.05)),
                        ("<m>", lambda e: self.toggle_mute()), ("<f>", lambda e: self.toggle_fullscreen()),
                        ("<F11>", lambda e: self.toggle_fullscreen()),
                        ("<i>", self.show_info), ("<Home>", lambda e: self.seek_to(0)),
                        ("<h>", lambda e: self.toggle_favorite()), ("<H>", lambda e: self.toggle_favorite()),
                        ("<Delete>", lambda e: self.delete_current()),
                        ("<Control-c>", lambda e: self.copy_current()),
                        ("<Control-d>", lambda e: self.toggle_stats()),
                        ("<Prior>", lambda e: self.navigate(-1)), ("<Next>", lambda e: self.navigate(1)),
                        ("<Control-Left>", lambda e: self.navigate(-1)), ("<Control-Right>", lambda e: self.navigate(1))):
            self.win.bind(seq, fn)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Expose>", self._on_expose)
        self.canvas.bind("<ButtonRelease-1>", self._on_click)
        self.canvas.bind("<Double-Button-1>", lambda e: self.toggle_fullscreen())
        self.canvas.bind("<Button-3>", self._on_context)
        if sys.platform == "darwin":
            self.canvas.bind("<Button-2>", self._on_context)
        self.win.bind("<Motion>", self._on_motion)
        self.win.bind("<MouseWheel>", lambda e: self.change_volume(0.05 if e.delta > 0 else -0.05))
        self.win.bind("<Button-4>", lambda e: self.change_volume(0.05))
        self.win.bind("<Button-5>", lambda e: self.change_volume(-0.05))

        self._update_target()
        eng.play()
        app._refresh_info(paths[index])                # offenes Info-Fenster mitführen
        self.win.focus_force()
        if eng.audio_note:
            self.toast_show(eng.audio_note, 6000)
        self._job = self.win.after(5, self._tick)

    # ── Aufbau ───────────────────────────────
    def _build_bar(self):
        """Zwei Zeilen: oben Zeitleiste über die ganze Breite, darunter die Knöpfe."""
        px = self.app.px
        bg = self.BAR_BG
        s, pad = px(34), px(6)
        self.bar = tk.Frame(self.win, bg=bg)
        self._bar_h = px(30) + s + 2 * pad

        row1 = tk.Frame(self.bar, bg=bg)
        row1.pack(side=tk.TOP, fill=tk.X, padx=px(14), pady=(px(8), 0))
        self.time_lbl = tk.Label(row1, text="0:00", bg=bg, fg="#c9d1dd", font=("Segoe UI", 10),
                                 width=7, anchor="w")
        self.time_lbl.pack(side=tk.LEFT)
        self.dur_lbl = tk.Label(row1, text="0:00", bg=bg, fg="#c9d1dd", font=("Segoe UI", 10),
                                width=7, anchor="e")
        self.dur_lbl.pack(side=tk.RIGHT)
        self.seek_bar = SlideBar(row1, height=px(20), bg=bg, thick=px(5), radius=px(8),
                                 on_change=self._on_seek_drag, on_commit=self._on_seek_commit)
        self.seek_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=px(8))

        row2 = tk.Frame(self.bar, bg=bg)
        row2.pack(side=tk.TOP, fill=tk.X, padx=px(8))
        self.btn_prev = IconButton(row2, "prev", s, lambda: self.navigate(-1), bg)
        self.btn_play = IconButton(row2, "pause", s, self.toggle_play, bg)
        self.btn_next = IconButton(row2, "next", s, lambda: self.navigate(1), bg)
        for b_ in (self.btn_prev, self.btn_play, self.btn_next):
            b_.pack(side=tk.LEFT, padx=(0, px(4)), pady=pad)
        self.btn_vol = IconButton(row2, "vol", s, self.toggle_mute, bg)
        self.btn_vol.pack(side=tk.LEFT, padx=(px(18), 0), pady=pad)
        self.vol_bar = SlideBar(row2, height=s, bg=bg, thick=px(4), radius=px(7),
                                on_change=self._on_vol, on_commit=self._on_vol)
        self.vol_bar.configure(width=px(110))
        self.vol_bar.value = self.volume
        self.vol_bar.pack(side=tk.LEFT, padx=(px(4), 0), pady=pad)

        self.btn_close = IconButton(row2, "close", s, self.close, bg)
        self.btn_full = IconButton(row2, "full", s, self.toggle_fullscreen, bg)
        self.btn_ext = IconButton(row2, "ext", s, self.open_external, bg)
        self.btn_info = IconButton(row2, "info", s, self.show_info, bg)
        self.btn_fav = IconButton(row2, "hearton" if self.app.is_favorite(self.paths[self.index]) else "heart",
                                  s, self.toggle_favorite, bg)
        for b_ in (self.btn_close, self.btn_full, self.btn_ext, self.btn_info, self.btn_fav):
            b_.pack(side=tk.RIGHT, padx=(px(4), 0), pady=pad)

        self.bar.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=self._bar_h)
        name = os.path.basename(self.paths[self.index])
        # Titel als eigenes Widget (nicht als Canvas-Text): so überschreibt die GDI-Ausgabe ihn nicht
        self.title_lbl = tk.Label(self.win, text=name, bg="#0b0e13", fg="#ffffff",
                                  font=("Segoe UI", 12, "bold"), padx=px(10), pady=px(3))
        self.title_lbl.place(x=px(12), y=px(12))

    def _fit_window(self):
        """Fenstergröße an das Video anpassen (höchstens 80 % des Bildschirms)."""
        app = self.app
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        nw, nh = self.engine.display_native()
        self._native = (nw, nh)
        scale = min(sw * 0.8 / nw, sh * 0.8 / nh, max(1.0, app.ui_scale))
        w, h = max(int(nw * scale), app.px(480)), max(int(nh * scale), app.px(300))
        w, h = min(w, sw), min(h, sh)
        self.win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - app.px(20))}")

    # ── Anzeige ──────────────────────────────
    def _init_renderer(self):
        """GDI-Schnellausgabe (Windows) einrichten – mit Selbsttest; sonst Tk-PhotoImage."""
        eng, self._renderer_note = self.engine, ""
        allowed = bool(self.app.cfg.get("gdi_video", True)) and not os.environ.get("FOTOALBUM_NO_GDI")
        if allowed and _gdi_api() is not None:
            surf = None
            for attempt in range(10):
                surf = GdiSurface(self.canvas)
                if surf.ok or not surf.hidden:
                    break
                self.win.update() if attempt >= 5 else self.win.update_idletasks()
                time.sleep(0.04)
            if surf is not None and surf.ok:
                self._gdi = surf
            elif surf is not None:
                self._renderer_note = surf.reason
        eng.set_output("bgra" if self._gdi is not None else "rgb")
        if _gdi_api() is not None:
            timer_resolution(True)
            self._timer_on = True

    def _gdi_failed(self, reason):
        """GDI-Zeichnen schlug zur Laufzeit fehl → auf die Tk-Anzeige zurückfallen."""
        self._renderer_note = reason
        self._gdi, self._last_vf = None, None
        eng = self.engine
        eng.set_output("rgb")
        eng.seek(eng.position())
        self.toast_show("Schnellanzeige nicht verfügbar – Standardanzeige aktiv", 4000)

    def _on_configure(self, event):
        if self._img_item is not None:
            self.canvas.coords(self._img_item, event.width // 2, event.height // 2)
        if time.monotonic() - self._opened_at > 1.0:
            self._user_sized = True
        self._update_target()
        self._redraw_last()

    def _on_expose(self, event):
        if self._gdi is not None and self._last_vf is not None and not self._expose_job:
            self._expose_job = self.win.after_idle(self._expose_now)      # viele Expose-Ereignisse → ein Neuzeichnen

    def _expose_now(self):
        self._expose_job = None
        if not self._closed:
            self._redraw_last()

    def _redraw_last(self):
        if self._gdi is not None and self._last_vf is not None:
            try:
                self._blit(self._last_vf)
            except Exception as ex:
                self._gdi_failed(f"{type(ex).__name__}: {ex}")

    def _update_target(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw < 20 or ch < 20:
            return
        self.engine.set_target(cw, ch)

    def _overlay_rects(self):
        """Rechtecke der darüberliegenden Widgets (Koordinaten relativ zur Bildfläche)."""
        cx, cy = self.canvas.winfo_rootx(), self.canvas.winfo_rooty()
        out = []
        for w in (self.bar, self.toast, self.title_lbl, self.stats_lbl):
            if w.winfo_ismapped():
                l, t = w.winfo_rootx() - cx, w.winfo_rooty() - cy
                out.append((l, t, l + w.winfo_width(), t + w.winfo_height()))
        return out

    def _blit(self, vf):
        self._gdi.blit(vf, self._overlay_rects())

    def _show(self, payload):
        t0 = time.perf_counter()
        if self._gdi is not None:
            if not isinstance(payload, VFrame):
                return                                  # Rest aus dem alten Format
            self._last_vf = payload
            try:
                self._blit(payload)
            except Exception as ex:
                self._gdi_failed(f"{type(ex).__name__}: {ex}")
                return
        else:
            if isinstance(payload, VFrame):
                return
            if self._photo is None or self._photo_size != payload.size:
                self._photo = ImageTk.PhotoImage(payload)
                self._photo_size = payload.size
                if self._img_item is None:
                    self._img_item = self.canvas.create_image(0, 0, anchor="center")
                self.canvas.itemconfigure(self._img_item, image=self._photo)
                self.canvas.coords(self._img_item, self.canvas.winfo_width() // 2,
                                   self.canvas.winfo_height() // 2)
            else:
                self._photo.paste(payload)
            self.canvas.update_idletasks()              # Zeichnen jetzt, damit die Kosten mitgemessen werden
        # Kostenmessung → Pixelbudget anpassen: ist das Zeichnen zu langsam, wird kleiner gerechnet
        # (GDI: gestreckt, Tk: kleineres Bild) – lieber ruckelfrei als pixelgenau.
        cost = (time.perf_counter() - t0) * 1000.0
        self._cost_ema = cost if self._frames == 0 else self._cost_ema * 0.9 + cost * 0.1
        self._frames += 1
        self._fps_n += 1
        if self._frames % 12 == 0:
            eng = self.engine
            w, h = (payload.w, payload.h) if isinstance(payload, VFrame) else payload.size
            per_mp = self._cost_ema / max(0.05, w * h / 1e6)          # ms pro Megapixel
            want = clamp(0.45 * (1000.0 / eng.fps) / max(0.01, per_mp) * 1e6, 600_000, eng.max_budget)
            if abs(want - eng.budget) > 0.12 * eng.budget:
                eng.budget = int(eng.budget * 0.5 + want * 0.5)

    # ── Statistik (Strg+D) ───────────────────
    def toggle_stats(self, event=None):
        self._stats_on = not self._stats_on
        if self._stats_on:
            self.stats_lbl.place(relx=1.0, x=-self.app.px(14), y=self.app.px(12), anchor="ne")
            self._stats_t = 0.0
        else:
            self.stats_lbl.place_forget()

    def stats_text(self):
        eng = self.engine
        mode = "GDI direkt" if self._gdi is not None else "Tk-Bild"
        if self._renderer_note and self._gdi is None and _gdi_api() is not None:
            mode += f" ({self._renderer_note})"
        return (f"Ausgabe: {mode}\n"
                f"Bild: {eng.render_size[0]}×{eng.render_size[1]} → {eng.disp_size[0]}×{eng.disp_size[1]}"
                f"  (Quelle {eng.src_w}×{eng.src_h})\n"
                f"Takt: {self._fps:.1f} / {eng.fps:.1f} Bilder/s   verworfen: {eng.dropped}"
                f"   Puffer: {eng.queue_len()}\n"
                f"Zeichnen: {self._cost_ema:.1f} ms   Berechnen: {eng.render_ms:.1f} ms"
                f"   Budget: {eng.budget / 1e6:.1f} MP")

    def _tick(self):
        if self._closed:
            return
        eng = self.engine
        try:
            eng.update()
            frame = eng.pop_due()
            if frame is not None:
                self._show(frame[1])
            now = time.monotonic()
            if now - self._fps_t >= 1.0:
                self._fps = self._fps_n / (now - self._fps_t)
                self._fps_n, self._fps_t = 0, now
            if self._stats_on and now - self._stats_t > 0.4:
                self._stats_t = now
                self.stats_lbl.configure(text=self.stats_text())
            if eng.display_native() != self._native:       # Drehung/Seitenverhältnis erst jetzt bekannt
                self._native = eng.display_native()
                if not self._user_sized and not self._fs:
                    self._fit_window()
                self._update_target()
            if now - self._last_ui > 0.1:
                self._last_ui = now
                self._update_ui()
            if not self._ended and eng.ended():
                self._on_ended()
            if (self._bar_visible and eng.want_play and not self._ended and self.app._menu is None
                    and now - self._last_motion > 2.5 and not self._seeking):
                self._hide_bar()
        except tk.TclError:
            return
        delay = 100                                    # angehalten: selten nachsehen (Tasten/Klicks wecken auf)
        if eng.preview_pending():
            delay = 10                                 # Bild nach dem Springen im Pause-Zustand abwarten
        elif eng.want_play and not self._ended:
            due = eng.next_due_in()
            delay = 8 if due is None else max(1, min(12, int(due * 1000) - 1))   # genau zum Bild aufwachen
        self._job = self.win.after(delay, self._tick)

    def _update_ui(self):
        eng = self.engine
        pos = eng.position()
        dur = eng.duration
        if not self._seeking:
            self.seek_bar.set_value(pos / dur if dur else 0.0)
            self.time_lbl.configure(text=fmt_duration(pos))
            self.dur_lbl.configure(text=fmt_duration(dur))
        self.btn_play.set_kind("pause" if (eng.want_play and not self._ended) else "play")
        self.btn_vol.set_kind("mute" if self.muted or self.volume <= 0 else "vol")
        self.btn_fav.set_kind("hearton" if self.app.is_favorite(self.paths[self.index]) else "heart")
        self.vol_bar.set_value(0.0 if self.muted else self.volume)

    def _on_ended(self):
        self._ended = True
        self.engine.pause()
        self._show_bar()
        self.toast_show("Ende – Leertaste zum Wiederholen", 4000)

    # ── Leiste ein-/ausblenden ───────────────
    def _show_bar(self):
        self._last_motion = time.monotonic()
        if not self._bar_visible:
            self._bar_visible = True
            self.bar.place(relx=0.0, rely=1.0, anchor="sw", relwidth=1.0, height=self._bar_h)
            self.title_lbl.place(x=self.app.px(12), y=self.app.px(12))
            self.canvas.configure(cursor="")

    def _hide_bar(self):
        self._bar_visible = False
        self.bar.place_forget()
        self.title_lbl.place_forget()
        self.canvas.configure(cursor="none")

    def _on_motion(self, event):
        self._show_bar()

    def toast_show(self, text, ms=2500):
        self.toast.configure(text=text)
        self.toast.place(relx=0.5, y=self.app.px(60), anchor="n")
        self.toast.lift()
        if self._toast_job is not None:
            self.win.after_cancel(self._toast_job)
        self._toast_job = self.win.after(ms, self.toast.place_forget)

    # ── Steuerung ────────────────────────────
    def toggle_play(self, event=None):
        eng = self.engine
        if self._ended:
            self._ended = False
            eng.seek(0)
            eng.play()
        elif eng.want_play:
            eng.pause()
        else:
            eng.play()
        self._show_bar()
        self._update_ui()
        self._kick()

    def _kick(self):
        """Den Takt sofort anstoßen (im Pause-Zustand tickt er nur langsam)."""
        if self._closed or self.win is None:
            return
        if self._job is not None:
            try:
                self.win.after_cancel(self._job)
            except tk.TclError:
                return
        self._job = self.win.after(1, self._tick)

    def seek_to(self, seconds):
        eng = self.engine
        self._ended = False
        eng.seek(seconds)
        self._show_bar()
        self._kick()

    def skip(self, delta):
        self.seek_to(clamp(self.engine.position() + delta, 0.0, max(0.0, self.engine.duration - 0.2)))
        self.toast_show(f"{fmt_duration(self.engine.position())} / {fmt_duration(self.engine.duration)}", 900)

    def _on_seek_drag(self, frac):
        self._seeking = True
        self._show_bar()
        self.time_lbl.configure(text=fmt_duration(frac * self.engine.duration))

    def _on_seek_commit(self, frac):
        self._seeking = False
        self.seek_to(frac * max(0.0, self.engine.duration - 0.2))

    def _apply_volume(self):
        if self.engine.audio is not None:
            self.engine.audio.volume = 0.0 if self.muted else self.volume

    def _on_vol(self, value):
        self.volume, self.muted = clamp(value, 0.0, 1.0), False
        self._apply_volume()

    def change_volume(self, delta):
        self.muted = False
        self.volume = clamp(round(self.volume + delta, 2), 0.0, 1.0)
        self._apply_volume()
        self._update_ui()
        self.toast_show(f"Lautstärke {int(self.volume * 100)} %", 900)

    def toggle_mute(self, event=None):
        self.muted = not self.muted
        self._apply_volume()
        self._update_ui()
        self.toast_show("Ton aus" if self.muted else f"Lautstärke {int(self.volume * 100)} %", 900)

    def toggle_fullscreen(self, event=None):
        self._fs = not self._fs
        self.win.attributes("-fullscreen", self._fs)
        self._user_sized = True
        self._cost_ema, self._frames = 0.0, 0
        self.engine.budget = self.engine.max_budget

    def _on_click(self, event):
        # Einzelklick aufs Bild = Pause/Weiter; der Doppelklick (Vollbild) hebt sich selbst wieder auf
        if time.monotonic() - self.app._menu_closed_t < 0.35:
            return                                   # Klick diente nur dazu, das Menü zu schließen
        if time.monotonic() - self._opened_at > 0.4:
            self.toggle_play()

    def _on_context(self, event):
        self._show_bar()
        self.app._popup_menu(self.app._media_menu_items(self.paths[self.index], host=self),
                             event.x_root, event.y_root, serial=event.serial)

    def delete_current(self):
        self.app._delete_media(self.paths[self.index], host=self)

    def copy_current(self):
        self.app._copy_media(self.paths[self.index])
        self.toast_show("In die Zwischenablage kopiert", 1500)

    def show_info(self, event=None):
        self.app._show_info(self.paths[self.index], keep_on_top=True)
        self.win.after(250, self.win.focus_force)

    def toggle_favorite(self, event=None):
        self.app._toggle_favorite(self.paths[self.index], host=self)

    def on_favorite_changed(self, now_fav):
        self.btn_fav.set_kind("hearton" if now_fav else "heart")
        self._show_bar()
        self.toast_show("♥  Zu den Favoriten hinzugefügt" if now_fav else "♡  Aus den Favoriten entfernt", 1300)

    def open_external(self, event=None):
        self.engine.pause()
        self.app._open_external(self.paths[self.index])

    def navigate(self, step):
        if len(self.paths) > 1:
            self.app._switch_to(self, (self.index + step) % len(self.paths))

    # ── Schließen ────────────────────────────
    def _shutdown(self):
        """Fenster und Decoder freigeben – ohne den Rest der App zu informieren."""
        if self._closed:
            return False
        self._closed = True
        if self._job is not None and self.win is not None:
            try:
                self.win.after_cancel(self._job)
            except tk.TclError:
                pass
        self.app.cfg["volume"] = round(self.volume, 2)
        self.app._close_menu()
        self.engine.close()
        if self._timer_on:
            self._timer_on = False
            timer_resolution(False)
        if self.win is not None:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
        return True

    def close(self, event=None):
        path = self.paths[self.index]
        if self._shutdown():
            self.app._viewer_closed(path)


# ──────────────────────────────────────────────
#  HAUPTPROGRAMM
# ──────────────────────────────────────────────
class FotoAlbumApp:
    MARGIN = 12          # logische Pixel
    GAP = 6
    BUFFER_ROWS = 2      # Zeilen über/unter dem sichtbaren Bereich, die vorgeladen werden
    CACHE_LIMIT = 900    # maximal gehaltene Vorschaubilder

    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        try:
            sys.setswitchinterval(float(os.environ.get("FOTOALBUM_SWITCH", "0.002")))   # Oberfläche kommt bei Hintergrundarbeit schneller an die Reihe
        except (ValueError, OverflowError):
            pass
        self.theme = self.cfg["theme"] if self.cfg.get("theme") in THEMES else "dark"

        # DPI-Faktor: 1.0 = 96 DPI (100 %), 1.5 = 150 %, 2.0 = 200 % …
        self.ui_scale = clamp(root.winfo_fpixels("1i") / 96.0, 0.75, 4.0)
        try:
            self.thumb_size = clamp(int(self.cfg["thumb_size"]), MIN_THUMB, MAX_THUMB)
        except (TypeError, ValueError):
            self.thumb_size = 160

        # Bilddaten
        self.images = []            # [(pfad, jahr)] – sortiert nach Jahr, Pfad
        self._idx_of = {}           # pfad -> index
        self._year_first = {}       # jahr -> erster index
        self._years = []            # sortierte Jahre
        self._gstart = []           # Index des ersten Bildes je Jahresgruppe
        self._groff = []            # erste Rasterzeile je Jahresgruppe
        self._nrows = 0
        self._layout_n = 0          # Bildanzahl, für die das Layout berechnet wurde
        self._root_ok = {}          # Ordner (normiert) -> erreichbar?
        self._note = ""             # Zusatztext im Zähler (z. B. Fortschritt)
        self._deferred = None       # fertiges Modell, wartet auf das Ende der Vollbild-Ansicht
        self._deleted_keys = set()
        self._deleted_paths = set()
        self._fav = load_favorites()    # normierter Pfad -> Pfad (alle je markierten Favoriten)
        self._fav_live = {}             # normierter Pfad -> Pfad der Favoriten, die im aktuellen Bestand vorkommen
        self._fav_mode = False          # True: nur Favoriten anzeigen
        self._fav_dirty = False         # Favoritenansicht muss nach dem Vollbild neu aufgebaut werden
        self._fav_save_job = None
        self._full = None               # vollständiges Modell (bei Favoritenansicht ist self.images nur ein Ausschnitt)
        self._toast_win = None
        self._toast_job = None
        self._pool_workers = 0
        self.year_positions = {}    # jahr -> y
        self._folder_counts = {}
        self.selected_path = None

        # Layout
        self._cols, self._cell, self._tp = 1, 1, 1
        self._m = self._g = self._x0 = 0
        self._total_h = 0
        self._scroll_h = 1
        self._last_canvas_w = 0

        # Anzeige-Zustand
        self._drawn = {}            # index -> (rect_id, img_id)
        self._thumbs = OrderedDict()   # pfad -> PhotoImage (LRU)
        self._pending = set()
        self._failed = set()
        self._wanted = set()
        self._gen = 0               # Lade-Generation (Ordnerwechsel)
        self._thumb_gen = 0         # Thumbnail-Generation (Größenwechsel)
        self._results = queue.Queue()
        self._pool = None
        self._set_pool(False)
        self.read_only = (bool(self.cfg.get("read_only")) or "--readonly" in sys.argv
                          or bool(os.environ.get("FOTOALBUM_READONLY")))
        self.cache = None
        if self.cfg.get("use_cache", True) and not os.environ.get("FOTOALBUM_NO_CACHE"):
            try:
                cache = MediaCache(limit_mb=self.cfg.get("cache_limit_mb", 2048))
            except Exception:
                cache = None
            self.cache = cache if (cache is not None and cache.ok) else None
        self._closing = False
        self._viewer = None
        self._info_frame = None
        self._info_path = None
        self._info_panel_visible = False
        self._pressed_idx = None
        self._cursor = ""
        self._empty_text = ""
        self._relayout_job = None
        self._apply_job = None
        self._save_job = None
        self._scale_lock = False
        self._icons = {}            # index -> (oval_id, text_id) – Info-Symbol je Vorschaubild
        self._pressed_icon = False
        self._info_txt = None
        self._info_top_job = None
        self._year_pos = []         # y-Position (Canvas) des ersten Bildes je Jahr
        self._tl_k = 1
        self._tl_marks = []
        self._tl_ind = None
        self._tl_cur_year = None
        self._tl_forced = None      # per Klick gewähltes Jahr (solange sichtbar)
        self._tl_press_y = 0
        self._tl_dragging = False
        self._n_videos = 0
        self._vdur = {}             # pfad -> Dauer in Sekunden (Video-Vorschau)
        self._hidden_n = 0          # wie viele Doppelte gerade ausgeblendet sind
        self._dups_dirty = False    # nach dem Vollbild neu einlesen (eine behaltene Datei wurde gelöscht)
        self._tl_btn_hot = False    # Maus über dem Reihenfolge-Schalter
        self._tl_btn_down = False
        self._tl_tip_job = None
        self._tl_tip_win = None
        self._badges = {}           # index -> Canvas-Items des Video-Symbols
        self._fav_marks = {}        # index -> Canvas-Items des Favoriten-Herzens (nur bei Favoriten)
        self._av_hint_shown = False
        self._bg_job = None
        self._bg_key = None
        self._bg_big = None
        self._bg_photos = {}
        self._sb_rows = []
        self._sb_rowh = 1
        self._sb_w = 0
        self._sb_hot = None
        self._sb_hot_x = None
        self._menu = None            # offenes Kontextmenü
        self._menu_closed_t = 0.0
        self._rot = {}               # pfad (normiert) -> Drehung in Grad (nur Ansicht, Original bleibt)
        rots = self.cfg.get("rotations")
        if isinstance(rots, dict):
            for k, v in rots.items():
                try:
                    if int(v) % 360:
                        self._rot[str(k)] = int(v) % 360
                except (TypeError, ValueError):
                    pass

        # Fenster
        self.root.title(APP_NAME + ("  –  schreibgeschützt" if self.read_only else ""))
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w = min(self.px(self._cfg_int("window_width", 1400)), sw - self.px(40))
        h = min(self.px(self._cfg_int("window_height", 900)), sh - self.px(80))
        x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 2 - self.px(20))
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(self.px(900), sw), min(self.px(550), sh))

        self._build_ui()
        self._apply_theme()
        self._bind_events()
        self._load_folders()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(25, self._poll)
        self.root.after(1200, self._shell_integration)
        # Müllabfuhr (Garbage Collector) nur im Hauptthread: Sonst räumt ein Hintergrund-Thread (Vorschaubilder,
        # Einlesen) irgendwann Tk-Objekte (Bilder, Fenster) ab → Tcl_AsyncDelete-Absturz bzw. Hänger.
        gc.disable()
        self._gc_n = 0
        self.root.after(1500, self._gc_tick)

    # ── Helfer ───────────────────────────────
    def _set_pool(self, network):
        """Vorschau-Threads: lokal je nach Kernen, im Netzwerk mehr (Wartezeit statt Rechenzeit)."""
        want = 12 if network else clamp((os.cpu_count() or 4), 2, 8)
        if self._pool is not None and want == self._pool_workers:
            return
        old, self._pool, self._pool_workers = self._pool, ThreadPoolExecutor(max_workers=want), want
        if old is not None:
            try:
                old.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                old.shutdown(wait=False)

    def _cfg_int(self, key, default):
        try:
            return clamp(int(self.cfg.get(key, default)), 300, 10000)
        except (TypeError, ValueError):
            return default

    def px(self, logical):
        """Logische Pixel (96 DPI) → echte Bildschirmpixel."""
        return max(1, int(round(logical * self.ui_scale)))

    def _c(self, key):
        return THEMES[self.theme][key]

    # ── Theme ────────────────────────────────
    def _style_scrollbars(self):
        t = THEMES[self.theme]
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")   # 'clam' lässt sich einfärben (Windows-Standardtheme nicht)
        except tk.TclError:
            pass
        st.configure("Vertical.TScrollbar",
                     background=t["scrollbar_bg"], troughcolor=t["bg_secondary"],
                     bordercolor=t["bg_secondary"], lightcolor=t["scrollbar_bg"],
                     darkcolor=t["scrollbar_bg"], arrowcolor=t["fg"], gripcount=0,
                     width=self.px(14), arrowsize=self.px(14))
        st.map("Vertical.TScrollbar",
               background=[("active", t["scrollbar_tr"]), ("pressed", t["scrollbar_tr"])])

    def _apply_theme(self):
        t = THEMES[self.theme]
        self.root.configure(bg=t["bg"])
        self._style_scrollbars()

        self.toolbar.configure(bg=t["bg_secondary"])
        for lbl in (self.title_lbl, self.size_lbl):
            lbl.configure(bg=t["bg_secondary"], fg=t["fg"])
        self.count_lbl.configure(bg=t["bg_secondary"], fg=t["fg_secondary"])
        for btn in (self.theme_btn, self.info_btn, self.slide_btn, self.add_folder_btn, self.refresh_btn,
                    self.dups_btn):
            btn.configure(bg=t["button_bg"], fg=t["button_fg"],
                          activebackground=t["hover"], activeforeground=t["button_fg"],
                          disabledforeground=t["fg_secondary"])
        self.theme_btn.configure(
            text="☀️  Hellmodus" if self.theme == "dark" else "🌙  Dunkelmodus")
        self._update_dups_button()
        self.size_scale.configure(bg=t["bg_secondary"], fg=t["fg"],
                                  troughcolor=t["bg_tertiary"], activebackground=t["accent"])

        self.sidebar.configure(bg=t["sidebar_bg"])
        self.sidebar_header.configure(bg=t["sidebar_bg"])
        self.sidebar_header.itemconfigure("hdr", fill=t["fg"])
        self._folder_canvas.configure(bg=t["sidebar_bg"])
        self.canvas_wrap.configure(bg=t["canvas_bg"])
        self.canvas.configure(bg=t["canvas_bg"])
        self.timeline.configure(bg=t["timeline_bg"])
        self._schedule_backgrounds(10)          # Verlauf in den neuen Farben

        if self._info_alive() and self._info_path:      # Info-Fenster in neuen Farben neu aufbauen
            self._info_frame.destroy()
            self._show_info(self._info_path)

    # ── Verlauf-Hintergrund ──────────────────
    def _schedule_backgrounds(self, delay=80):
        if self._closing:
            return
        if self._bg_job is not None:
            try:
                self.root.after_cancel(self._bg_job)
            except tk.TclError:
                pass
        self._bg_job = self.root.after(delay, self._apply_backgrounds)

    def _apply_backgrounds(self):
        """Ein Verlauf über das ganze Fenster; jede Fläche (Ordner, Raster, Jahres-Leiste)
        zeigt ihren Ausschnitt davon – so fließt er sichtbar über alle Bereiche."""
        self._bg_job = None
        if self._closing:
            return
        root = self.root
        rw, rh = root.winfo_width(), root.winfo_height()
        if rw < 50 or rh < 50:
            return
        t = THEMES[self.theme]
        key = (self.theme, rw, rh)
        if self._bg_key != key:
            self._bg_big = make_gradient((rw, rh), t["grad1"], t["grad2"])
            self._bg_key = key
        ox, oy = root.winfo_rootx(), root.winfo_rooty()
        photos = {}
        for name, cv, scrolling in (("side", self._folder_canvas, True),
                                    ("head", self.sidebar_header, False),
                                    ("grid", self.canvas, True),
                                    ("tl", self.timeline, False)):
            w, h = cv.winfo_width(), cv.winfo_height()
            if w < 2 or h < 2:
                continue
            x0, y0 = cv.winfo_rootx() - ox, cv.winfo_rooty() - oy
            photo = ImageTk.PhotoImage(self._bg_big.crop((x0, y0, x0 + w, y0 + h)))
            photos[name] = photo                              # Referenz halten
            cv.delete("bg")
            cv.create_image(0, cv.canvasy(0) if scrolling else 0, image=photo,
                            anchor="nw", tags="bg")
            cv.tag_lower("bg")
        self._bg_photos = photos

    # ── UI-Aufbau ─────────────────────────────
    def _build_ui(self):
        px = self.px

        # ── Toolbar oben ──
        self.toolbar = tk.Frame(self.root, height=px(48))
        self.toolbar.pack(side=tk.TOP, fill=tk.X)
        self.toolbar.pack_propagate(False)

        self.title_lbl = tk.Label(self.toolbar, text="📷  " + APP_NAME,
                                  font=("Segoe UI", 14, "bold"))
        self.title_lbl.pack(side=tk.LEFT, padx=px(12), pady=px(8))

        self.add_folder_btn = tk.Button(
            self.toolbar, text="  + Ordner hinzufügen  ", font=("Segoe UI", 9),
            command=self._add_folder, relief=tk.FLAT, padx=px(10), pady=px(4), bd=0)
        self.add_folder_btn.pack(side=tk.LEFT, padx=px(6), pady=px(8))

        self.refresh_btn = tk.Button(
            self.toolbar, text="  ⟳ Aktualisieren  ", font=("Segoe UI", 9),
            command=self._refresh, relief=tk.FLAT, padx=px(10), pady=px(4), bd=0)
        self.refresh_btn.pack(side=tk.LEFT, padx=px(2), pady=px(8))
        self.refresh_btn.bind("<Button-3>", self._refresh_menu)

        self.count_lbl = tk.Label(self.toolbar, text="", font=("Segoe UI", 9))
        self.count_lbl.pack(side=tk.LEFT, padx=px(12), pady=px(8))

        self.theme_btn = tk.Button(
            self.toolbar, text="", font=("Segoe UI", 9), command=self._toggle_theme,
            relief=tk.FLAT, padx=px(10), pady=px(4), bd=0)
        self.theme_btn.pack(side=tk.RIGHT, padx=px(12), pady=px(8))

        self.info_btn = tk.Button(
            self.toolbar, text="ℹ️  Infos", font=("Segoe UI", 9),
            command=self._toggle_info, relief=tk.FLAT, padx=px(10), pady=px(4),
            bd=0, state=tk.DISABLED)
        self.info_btn.pack(side=tk.RIGHT, padx=px(6), pady=px(8))

        self.slide_btn = tk.Button(
            self.toolbar, text="▶  Diashow", font=("Segoe UI", 9),
            command=self._start_slideshow_from_grid, relief=tk.FLAT, padx=px(10), pady=px(4),
            bd=0, state=tk.DISABLED)
        self.slide_btn.pack(side=tk.RIGHT, padx=px(6), pady=px(8))

        self.dups_btn = tk.Button(
            self.toolbar, text="", font=("Segoe UI", 9), command=self._toggle_hide_dups,
            relief=tk.FLAT, padx=px(10), pady=px(4), bd=0)
        self.dups_btn.pack(side=tk.RIGHT, padx=px(6), pady=px(8))

        self.size_scale = tk.Scale(
            self.toolbar, from_=MIN_THUMB, to=MAX_THUMB, orient=tk.HORIZONTAL,
            showvalue=False, length=px(150), sliderlength=px(18), width=px(12),
            bd=0, highlightthickness=0, relief=tk.FLAT, takefocus=0)
        self.size_scale.set(self.thumb_size)
        self.size_scale.configure(command=self._on_size_scale)   # erst nach set(), sonst Rückruf
        self.size_scale.pack(side=tk.RIGHT, padx=(px(4), px(12)), pady=px(8))
        self.size_lbl = tk.Label(self.toolbar, text="Vorschau", font=("Segoe UI", 9))
        self.size_lbl.pack(side=tk.RIGHT, pady=px(8))

        # ── Hauptbereich: Sidebar + Raster + Jahres-Leiste ──
        main = tk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True)

        # Sidebar links
        self.sidebar = tk.Frame(main, width=px(260))
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        self.sidebar_header = tk.Canvas(self.sidebar, height=px(42), highlightthickness=0, bd=0)
        self.sidebar_header.create_text(px(14), px(26), text="Ordner", anchor="w", tags="hdr",
                                        font=("Segoe UI", 11, "bold"))
        self.sidebar_header.pack(fill=tk.X)

        self._sb_font = tkfont.Font(family="Segoe UI", size=9)
        self._folder_canvas = tk.Canvas(self.sidebar, highlightthickness=0, bd=0)
        self._folder_scroll = ttk.Scrollbar(self.sidebar, orient=tk.VERTICAL,
                                            command=self._folder_canvas.yview)
        self._folder_canvas.configure(yscrollcommand=self._on_folder_scroll)
        self._folder_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._folder_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._folder_canvas.bind("<Configure>", self._on_sidebar_configure)
        self._folder_canvas.bind("<Motion>", self._on_sidebar_motion)
        self._folder_canvas.bind("<Leave>", lambda e: self._sidebar_hover(None, False))
        self._folder_canvas.bind("<ButtonRelease-1>", self._on_sidebar_click)

        # Raster + Jahres-Leiste + Scrollbar
        self.canvas_wrap = tk.Frame(main)
        self.canvas_wrap.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(self.canvas_wrap, highlightthickness=0, bd=0)
        self.canvas_scroll = ttk.Scrollbar(self.canvas_wrap, orient=tk.VERTICAL,
                                           command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self._on_yscroll)
        self.timeline = tk.Canvas(self.canvas_wrap, width=px(64), highlightthickness=0,
                                  bd=0, cursor="hand2")

        self.canvas_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.timeline.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _bind_events(self):
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_click)
        self.canvas.bind("<Button-3>", self._on_canvas_context)
        if sys.platform == "darwin":
            self.canvas.bind("<Button-2>", self._on_canvas_context)
        self.root.bind_all("<ButtonPress>", self._on_any_press, add="+")     # Menü per Klick daneben schließen
        self.root.bind("<Delete>", lambda e: self._on_key_delete())
        self.root.bind("<Control-c>", lambda e: self._on_key_copy())
        self.root.bind("<F5>", lambda e: self._start_slideshow_from_grid())
        self.root.bind("<Control-r>", lambda e: self._refresh())
        self.root.bind("<Control-Shift-R>", lambda e: self._refresh_menu_clear())

        self.timeline.bind("<Configure>", self._on_timeline_configure)
        self.sidebar_header.bind("<Configure>", lambda e: self._schedule_backgrounds())
        self.timeline.bind("<ButtonPress-1>", self._tl_press)
        self.timeline.bind("<B1-Motion>", self._tl_motion)
        self.timeline.bind("<ButtonRelease-1>", self._tl_release)
        self.timeline.bind("<Motion>", self._tl_hover)
        self.timeline.bind("<Leave>", self._tl_leave)

        # Ein globaler Mausrad-Handler (entscheidet selbst, wo der Mauszeiger ist)
        self.root.bind_all("<MouseWheel>", self._on_wheel)
        self.root.bind_all("<Button-4>", self._on_wheel)   # Linux
        self.root.bind_all("<Button-5>", self._on_wheel)

        page = lambda sign: (lambda e: self._scroll_by(sign * self.canvas.winfo_height() * 0.9))
        self.root.bind("<Prior>", page(-1))
        self.root.bind("<Next>", page(1))
        self.root.bind("<Home>", lambda e: self.canvas.yview_moveto(0))
        self.root.bind("<End>", lambda e: self.canvas.yview_moveto(1))

    # ── Mausrad ──────────────────────────────
    @staticmethod
    def _is_inside(widget, container):
        while widget is not None:
            if widget is container:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _on_wheel(self, event):
        try:
            w = self.root.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        if w is None or w.winfo_toplevel() is not self.root:
            return                      # z. B. Vollbild-Ansicht → hat eigene Bindungen
        num = getattr(event, "num", 0)
        if num == 4:
            steps = 1.0
        elif num == 5:
            steps = -1.0
        else:
            delta = getattr(event, "delta", 0)
            if not delta:
                return
            steps = delta / 120.0

        if self._is_inside(w, self.sidebar):
            n = int(round(-steps * 3)) or (-1 if steps > 0 else 1)
            self._folder_canvas.yview_scroll(n, "units")
        elif w is self.canvas or w is self.timeline:
            if event.state & 0x0004:                     # Strg gedrückt → Vorschaugröße
                new = int(round(self.thumb_size * (1.12 if steps > 0 else 1 / 1.12)))
                if new == self.thumb_size:
                    new += 1 if steps > 0 else -1
                self._set_thumb_size(new)
            else:
                self._scroll_by(-steps * self.px(110))

    def _scroll_by(self, dy):
        ch = self.canvas.winfo_height()
        if self._scroll_h <= ch:
            return
        top = clamp(self.canvas.canvasy(0) + dy, 0, self._scroll_h - ch)
        self.canvas.yview_moveto(top / self._scroll_h)

    # ── Ordner verwalten ─────────────────────
    @staticmethod
    def _norm(path):
        return os.path.normcase(os.path.normpath(path))

    def _add_folder(self):
        d = filedialog.askdirectory(
            title="Ordner mit Bildern auswählen",
            initialdir=self.cfg.get("last_folder_dir", str(Path.home())))
        if not d:
            return
        d = os.path.normpath(d)
        if all(self._norm(d) != self._norm(f) for f in self.cfg["folders"]):
            self.cfg["folders"].append(d)
        self.cfg["last_folder_dir"] = os.path.dirname(d)
        save_config(self.cfg)
        self._load_folders()

    def _remove_folder(self, path):
        self.cfg["folders"] = [f for f in self.cfg["folders"] if f != path]
        save_config(self.cfg)
        self._load_folders()

    def _on_folder_scroll(self, first, last):
        self._folder_scroll.set(first, last)
        self._folder_canvas.coords("bg", 0, self._folder_canvas.canvasy(0))
        needed = float(first) > 0.0 or float(last) < 1.0         # Leiste nur zeigen, wenn gescrollt werden kann
        shown = bool(self._folder_scroll.winfo_manager())
        if needed and not shown:
            self._folder_scroll.pack(side=tk.RIGHT, fill=tk.Y, before=self._folder_canvas)
        elif shown and not needed:
            self._folder_scroll.pack_forget()

    def _on_sidebar_configure(self, event):
        self._schedule_backgrounds()
        if event.width != self._sb_w:
            self._rebuild_sidebar()
        else:
            self._update_sidebar_region()

    def _update_sidebar_region(self):
        c = self._folder_canvas
        h = len(self._sb_rows) * self._sb_rowh + self.px(6)
        c.configure(scrollregion=(0, 0, max(c.winfo_width(), 1), max(h, c.winfo_height())))

    def _fit_text(self, text, maxw):
        font = self._sb_font
        if font.measure(text) <= maxw:
            return text
        while len(text) > 1 and font.measure(text + "…") > maxw:
            text = text[:-1]
        return text + "…"

    def _rebuild_sidebar(self):
        """Ordnerliste direkt auf die Canvas-Fläche zeichnen (so scheint der Verlauf hindurch)."""
        c = self._folder_canvas
        px = self.px
        c.delete("row")
        self._sb_rows = []
        self._sb_hot = self._sb_hot_x = None
        self._sb_rowh = rowh = px(30)
        w = max(c.winfo_width(), px(120))
        self._sb_w = c.winfo_width()
        c.create_rectangle(0, 0, 0, 0, fill=self._c("hover"), outline="", state="hidden",
                           tags=("row", "hover"))
        y = px(2)
        if self._fav_mode:                                          # aktive Favoritenansicht hervorheben
            c.create_rectangle(0, y, max(c.winfo_width(), 1), y + rowh, fill=self._c("selection"),
                               outline="", tags=("row", "favsel"))
        c.create_text(px(12), y + rowh // 2, text="♥", anchor="w", font=("Segoe UI", 10),
                      fill="#ff6b8b", tags="row")
        c.create_text(px(34), y + rowh // 2, text=self._fit_text(f"Favoriten   ({fmt_n(len(self._fav_live))})",
                                                                  w - px(54)),
                      anchor="w", font=("Segoe UI", 9, "bold"), fill=self._c("fg"), tags=("row", "favtext"))
        self._sb_rows.append((None, True))                          # Zeile 0 = Favoriten (kein Ordner)
        y += rowh
        for i, fpath in enumerate(self.cfg["folders"], start=1):
            exists = self._root_ok.get(self._norm(fpath), True)
            name = os.path.basename(os.path.normpath(fpath)) or fpath
            count = self._folder_counts.get(self._norm(fpath))
            text = f"📁 {name}" if exists else f"⚠ {name} (nicht erreichbar)"
            if exists and count is not None:
                text += f"   ({fmt_n(count)})"
            c.create_text(px(12), y + rowh // 2, text=self._fit_text(text, w - px(54)),
                          anchor="w", font=self._sb_font, fill=self._c("fg"), tags="row")
            c.create_text(w - px(18), y + rowh // 2, text="✕", anchor="center",
                          font=("Segoe UI", 9), fill=self._c("fg_secondary"), tags=("row", f"x{i}"))
            self._sb_rows.append((fpath, exists))
            y += rowh
        self._update_sidebar_region()

    def _update_fav_count(self):
        """Nur den Zähler der Zeile „Favoriten“ ändern (statt die ganze Liste neu zu zeichnen)."""
        c = self._folder_canvas
        if not c.find_withtag("favtext"):
            self._rebuild_sidebar()
            return
        w = max(c.winfo_width(), self.px(120))
        c.itemconfigure("favtext", text=self._fit_text(f"Favoriten   ({fmt_n(len(self._fav_live))})",
                                                       w - self.px(54)))

    def _sb_row_at(self, event):
        c = self._folder_canvas
        i = int((c.canvasy(event.y) - self.px(2)) // self._sb_rowh)
        return i if 0 <= i < len(self._sb_rows) else None

    def _sb_on_x(self, event):
        return self._folder_canvas.canvasx(event.x) >= self._folder_canvas.winfo_width() - self.px(34)

    def _sidebar_hover(self, row, on_x):
        c = self._folder_canvas
        if row != self._sb_hot:
            self._sb_hot = row
            if row is None:
                c.itemconfigure("hover", state="hidden")
            else:
                y0 = self.px(2) + row * self._sb_rowh
                c.coords("hover", 0, y0, max(c.winfo_width(), 1), y0 + self._sb_rowh)
                c.itemconfigure("hover", state="normal")
                c.tag_lower("hover")
                c.tag_lower("bg")
        hot_x = row if (row is not None and on_x) else None
        if hot_x != self._sb_hot_x:
            if self._sb_hot_x is not None:
                c.itemconfigure(f"x{self._sb_hot_x}", fill=self._c("fg_secondary"))
            if hot_x is not None:
                c.itemconfigure(f"x{hot_x}", fill="#ff6b6b")
            self._sb_hot_x = hot_x
        c.configure(cursor="hand2" if row is not None else "")

    def _on_sidebar_motion(self, event):
        row = self._sb_row_at(event)
        self._sidebar_hover(row, row is not None and self._sb_rows[row][0] is not None and self._sb_on_x(event))

    def _on_sidebar_click(self, event):
        row = self._sb_row_at(event)
        if row is None:
            return
        fpath, exists = self._sb_rows[row]
        if fpath is None:                                           # „♥ Favoriten“: Filter ein/aus
            self._set_fav_mode(not self._fav_mode)
        elif self._sb_on_x(event):
            self._remove_folder(fpath)
        elif exists:
            if self._fav_mode:                                      # Ordner anklicken = zurück zur vollen Ansicht
                self._set_fav_mode(False)
            self._select_folder(fpath)

    def _on_timeline_configure(self, event):
        self._schedule_backgrounds()
        self._redraw_timeline()

    def _select_folder(self, path):
        """Scrollt zum ersten Bild aus diesem Ordner."""
        prefix = self._norm(path) + os.sep
        for idx, (p, _y) in enumerate(self.images):
            if os.path.normcase(p).startswith(prefix):
                self._scroll_to_row_top(idx)
                break

    # ── Bilder laden ─────────────────────────
    def _load_folders(self, soft=False):
        """Ordner neu einlesen (Hintergrund-Thread). soft=True: die Anzeige bleibt stehen,
        bis das neue Ergebnis fertig ist (Aktualisieren). Vorschaubilder entstehen erst bei Bedarf."""
        self._gen += 1
        gen = self._gen
        folders = list(self.cfg["folders"])
        if not folders:
            soft = False
        self._deferred = None
        self._deleted_keys = set()
        self._deleted_paths = set()
        self._root_ok = {}
        self._note = ""
        self._set_pool(any(is_network_path(f) for f in folders))
        self._failed.clear()
        if not soft:
            self._thumb_gen += 1
            self.images = []
            self._idx_of, self._year_first, self._years, self._year_pos = {}, {}, [], []
            self._gstart, self._groff, self._nrows, self._layout_n = [], [], 0, 0
            self._tl_forced = None
            self.year_positions = {}
            self.selected_path = None
            self._tl_cur_year = None
            self._full = None
            self._fav_live = {}
            self._clear_drawn()
            self._thumbs.clear()
            self._pending.clear()
            self._wanted = set()
            self.info_btn.configure(state=tk.DISABLED)
            self._n_videos = 0
            self._vdur.clear()
            self.slide_btn.configure(state=tk.DISABLED)
            if self._info_frame is not None and self._info_frame.winfo_exists():
                self._info_frame.destroy()
            self._info_frame = None
            self._info_panel_visible = False
        self._rebuild_sidebar()

        if not folders:
            self._empty_text = ("📷\n\nKeine Bilder oder Videos gefunden.\n\n"
                                "Klicke oben auf „+ Ordner hinzufügen“.")
            self.count_lbl.configure(text="Keine Ordner hinzugefügt")
            self._relayout(keep_anchor=False)
            return
        if soft:
            self._set_note("Aktualisiere …")
        else:
            self._empty_text = ""
            self.count_lbl.configure(text="Suche Dateien …")
            self._relayout(keep_anchor=False)
        threading.Thread(target=self._scan, args=(gen, folders), daemon=True, name="scan").start()

    def _refresh(self, clear_cache=False):
        """Ordner neu einlesen (Strg+R). clear_cache: Index und Vorschaubilder verwerfen."""
        if self._viewer_alive():
            return
        if clear_cache and self.cache is not None:
            self._gen += 1                              # laufenden Scan verwerfen
            self.count_lbl.configure(text="Zwischenspeicher wird geleert …")

            def work():
                self.cache.clear()
                self._results.put(("reload",))
            threading.Thread(target=work, daemon=True, name="cache-clear").start()
            return
        self._load_folders(soft=True)

    def _refresh_menu_clear(self):
        if self.cache is None:
            return
        if messagebox.askyesno(
                "Zwischenspeicher leeren",
                "Der Index und alle gespeicherten Vorschaubilder werden gelöscht und danach neu aufgebaut.\n"
                "Ihre Bilder und Videos bleiben unberührt.\n\nFortfahren?", parent=self.root):
            self._refresh(clear_cache=True)

    def _refresh_menu(self, event):
        items = [dict(label="Neu einlesen   (Strg+R)", cmd=self._refresh),
                 dict(sep=True),
                 dict(label="Zwischenspeicher leeren …", cmd=self._refresh_menu_clear,
                      enabled=self.cache is not None)]
        self._popup_menu(items, event.x_root, event.y_root, serial=event.serial)

    def _set_note(self, text):
        self._note = text or ""
        if self.images:
            self.count_lbl.configure(text=self._count_text(self._tl_cur_year))
        elif text:
            self.count_lbl.configure(text=text)

    # ── Einlesen im Hintergrund ──
    def _scan(self, gen, folders):
        try:
            self._scan_impl(gen, folders)
        except Exception as ex:                         # nie still scheitern
            self._results.put(("status", gen, f"Fehler beim Einlesen: {ex}"))

    def _scan_impl(self, gen, folders):
        """Ordner auflisten (ohne eine Datei zu öffnen), bekannte Aufnahmejahre aus dem Zwischenspeicher
        nehmen, fehlende nachlesen. Ergebnisse kommen als fertig sortierte Modelle (build_model)."""
        cache, norm, out = self.cache, self._norm, self._results
        exclude = self._deleted_keys

        def cancelled():
            return gen != self._gen or self._closing

        def fav_keys():
            return frozenset(list(self._fav))           # Schnappschuss der Favoriten (list() ist atomar)

        net = any(is_network_path(f) for f in folders)
        known = {}                                      # key -> (pfad, mtime, größe, jahr)
        if cache is not None:
            for f in folders:
                for key, path, mt, sz, yr in cache.load_files(norm(f)):
                    known[key] = (path, mt, sz, yr)
        if cancelled():
            return
        # Ordner, die beim letzten Mal schon bekannt waren → nur dort zählt „neu“ als Änderung
        # (ein frisch hinzugefügter Ordner soll nicht als „+5000 neue Dateien“ gemeldet werden)
        base = []
        if known:
            for f in folders:
                pre = norm(f).rstrip(os.sep) + os.sep
                if any(k.startswith(pre) for k in known):
                    base.append(pre)
        sync = {"new_img": 0, "new_vid": 0, "changed": 0, "gone": 0, "changed_paths": []}

        def in_base(key):
            return any(key.startswith(p) for p in base)

        dedupe = bool(self.cfg.get("hide_dups")) and cache is not None and cache.ok
        hrows = cache.load_hashes() if dedupe else {}
        hid = {"keys": frozenset()}                     # ausgeblendete Doppelte
        prefixes = [norm(f).rstrip(os.sep) + os.sep for f in folders]

        def order(key):                                 # in welcher Reihenfolge die Ordner hinzugefügt wurden
            return next((i for i, pre in enumerate(prefixes) if key.startswith(pre)), len(prefixes))

        def bm(entries):                                # Reihenfolge (älteste/neueste zuerst) beim Bauen frisch lesen
            ex = (hid["keys"] | frozenset(list(exclude))) if hid["keys"] else exclude
            m = build_model(entries, folders, ex, fav_keys(), bool(self.cfg.get("newest_first")))
            m["hidden"] = len(hid["keys"])
            return m

        if known:                                       # sofort anzeigen, was zuletzt bekannt war
            if dedupe:
                hid["keys"] = frozenset(compute_hidden_dups({k: v[:3] for k, v in known.items()}, hrows,
                                                            order=order, io=False)[0])
            out.put(("model", gen, bm([(k, v[0], v[3]) for k, v in known.items()]), False))
        snap = [time.monotonic() + 1.0, 1.5]

        def tick(found):
            out.put(("status", gen, ("Aktualisiere … " if known else "Suche Dateien … ") + fmt_n(len(found))))
            if not known and found and time.monotonic() >= snap[0]:     # Zwischenstand zeigen
                ents = [(k, v[0], _mtime_year(v[1])) for k, v in found.items()]
                out.put(("model", gen, bm(ents), False))
                snap[1] = min(snap[1] * 2, 12.0)
                snap[0] = time.monotonic() + snap[1]

        res = scan_media(folders, cancelled, 8 if net else 2, tick)
        if res is None:
            return
        found, failed, root_ok = res
        out.put(("roots", gen, {norm(r): ok for r, ok in root_ok.items()}))
        if dedupe:                                      # bereits Geprüftes sofort berücksichtigen
            hid["keys"] = frozenset(compute_hidden_dups(found, hrows, order=order, io=False)[0])

        years, todo, reyear = {}, [], set()
        for key, (path, mt, sz) in found.items():
            k = known.get(key)
            same = k is not None and k[1] == mt and k[2] == sz
            if same and not plausible_year(k[3]) and year_from_name(path) is not None:
                reyear.add(key)                 # früher gespeichertes unmögliches Jahr (z. B. 2100): neu bestimmen,
                same = False                    # sobald Datei-/Ordnername ein Jahr hergeben – zählt nicht als „geändert“
            if same:
                years[key] = k[3]
            else:
                years[key] = k[3] if k is not None else _mtime_year(mt)      # vorläufig; wird unten nachgelesen
                todo.append((key, path, mt, sz))

        kept, gone = [], []                             # Bekanntes, das jetzt fehlt
        if known:
            failed_keys = {norm(d) for d in failed}
            for key in known:
                if key in found:
                    continue
                p, lost = os.path.dirname(key), False
                while p:                                # unter einem nicht lesbaren Ordner → behalten
                    if p in failed_keys:
                        lost = True
                        break
                    up = os.path.dirname(p)
                    if up == p:
                        break
                    p = up
                (kept if lost else gone).append(key)
            if gone and cache is not None:
                cache.delete_files(gone)
            sync["gone"] = sum(1 for k in gone if k not in exclude and in_base(k))
        extra = [(k, known[k][0], known[k][3]) for k in kept]

        def model():
            return bm([(k, v[0], years[k]) for k, v in found.items()] + extra)

        out.put(("model", gen, model(), not todo and not dedupe))
        if todo:
            total, done_n, changed, last_pub, pub_iv = len(todo), 0, False, time.monotonic(), 12.0

            def job(item):
                while isinstance(self._viewer, VideoPlayer) and not cancelled():
                    time.sleep(0.2)                     # während ein Video läuft, Ruhe
                if self._pending:
                    time.sleep(0.004)                   # sichtbare Vorschaubilder haben Vorrang
                return index_year(item[1], item[2])

            with ThreadPoolExecutor(max_workers=6 if net else clamp((os.cpu_count() or 2) - 1, 2, 4)) as ex:
                for i in range(0, total, 120):
                    if cancelled():
                        return
                    chunk = todo[i:i + 120]
                    rows = []
                    for (key, path, mt, sz), (yr, ok) in zip(chunk, ex.map(job, chunk)):
                        if yr != years[key]:
                            years[key] = yr
                            changed = True
                        if ok:
                            rows.append((key, path, mt, sz, yr))
                            if in_base(key) and key not in reyear:   # nur lesbare Dateien zählen (sonst käme dasselbe bei jedem Start wieder)
                                if key in known:
                                    sync["changed"] += 1
                                    sync["changed_paths"].append(path)
                                elif is_video(path):
                                    sync["new_vid"] += 1
                                else:
                                    sync["new_img"] += 1
                    done_n += len(chunk)
                    if cache is not None:
                        cache.put_files(rows)
                    out.put(("status", gen, f"Lese Aufnahmedaten … {done_n * 100 // total} %"))
                    if changed and done_n < total and time.monotonic() - last_pub > pub_iv:
                        out.put(("model", gen, model(), False))      # Zwischenstand; immer seltener (Ruhe beim Bedienen)
                        changed, last_pub, pub_iv = False, time.monotonic(), min(pub_iv * 1.7, 180.0)
            if cancelled():
                return
            out.put(("model", gen, model(), not dedupe))
        if dedupe:
            def pause():
                while isinstance(self._viewer, VideoPlayer) and not cancelled():
                    time.sleep(0.2)                     # während ein Video läuft, Ruhe
                if self._pending:
                    time.sleep(0.004)                   # sichtbare Vorschaubilder haben Vorrang

            hidden, rows, ok = compute_hidden_dups(
                found, hrows, cancelled, lambda pct: out.put(("status", gen, f"Suche Doppelte … {pct} %")),
                6 if net else clamp((os.cpu_count() or 2) - 1, 2, 3), order, pause)
            if not ok or cancelled():
                return
            cache.put_hashes(rows)
            hid["keys"] = frozenset(hidden)
            out.put(("model", gen, model(), True))
        if any(sync[k] for k in ("new_img", "new_vid", "changed", "gone")):
            out.put(("sync", gen, sync))
        out.put(("status", gen, ""))

    def _on_model(self, gen, model, final):
        if gen != self._gen:
            return
        self._deferred = None
        if self._viewer_alive():                        # unter dem Vollbild nichts verschieben
            self._deferred = (gen, model, final)
            return
        self._apply_model(model, final)

    # ── Sync-Meldung (Zusammenfassung nach dem Abgleich mit dem Dateisystem) ──
    @staticmethod
    def sync_text(st):
        def n_(n, one, many):
            return f"{fmt_n(n)} {one if n == 1 else many}"
        parts = []
        if st.get("new_img"):
            parts.append("+" + n_(st["new_img"], "neues Bild", "neue Bilder"))
        if st.get("new_vid"):
            parts.append("+" + n_(st["new_vid"], "neues Video", "neue Videos"))
        if st.get("gone"):
            parts.append(f"{fmt_n(st['gone'])} gelöscht")
        if st.get("changed"):
            parts.append(f"{fmt_n(st['changed'])} geändert")
        return "Sync abgeschlossen: " + ", ".join(parts) + "." if parts else ""

    def _on_sync(self, gen, st):
        if gen != self._gen or self._closing:
            return
        changed = st.get("changed_paths") or ()
        if changed:                                     # geänderte Dateien: Vorschau und Videodauer neu erzeugen
            for path in changed:
                self._thumbs.pop(path, None)
                self._vdur.pop(path, None)
                self._failed.discard(path)
                idx = self._idx_of.get(path)
                if idx is not None and idx in self._drawn:
                    self._remove_cell(idx)
            self._draw_visible()
        text = self.sync_text(st)
        if text:
            self._show_toast(text)

    def _gc_tick(self):
        if self._closing:
            return
        self._gc_n += 1
        try:
            gc.collect(2 if self._gc_n % 30 == 0 else 1)      # meist nur die jungen Objekte (schnell), selten alles
        except Exception:
            pass
        self.root.after(1500, self._gc_tick)

    def _shell_integration(self):
        """Windows (nur als .exe): Startmenü-Eintrag mit Logo anlegen (→ Kachel, „An Start anheften“) und dem
        Fenster Neustart-Befehl + Symbol mitgeben (→ angeheftetes Taskleisten-Symbol behält das Logo)."""
        if sys.platform != "win32" or not getattr(sys, "frozen", False) or self._closing:
            return
        exe = os.path.abspath(sys.executable)
        icon = shell_icon_path()
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            set_window_shell_properties(hwnd, APP_ID, f'"{exe}"', f"{icon},0", APP_NAME)
        except Exception as e:
            log_error(f"Taskleisten-Eigenschaften nicht gesetzt: {e!r}")
        try:
            lnk = start_menu_link_path()
            sig = f"{exe}|{icon}"
            if os.path.exists(lnk) and self.cfg.get("start_link") == sig:
                return
            create_shell_link(lnk, exe, icon, os.path.dirname(exe), APP_NAME + " – Fotos und Videos ansehen", APP_ID)
            self.cfg["start_link"] = sig
            save_config(self.cfg)
        except Exception as e:
            log_error(f"Startmenü-Eintrag nicht angelegt: {e!r}")

    def _work_area(self):
        """(links, oben, rechts, unten) des nutzbaren Bildschirmbereichs (ohne Taskleiste)."""
        if sys.platform == "win32":
            try:
                from ctypes import wintypes
                rc = wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):   # SPI_GETWORKAREA
                    return rc.left, rc.top, rc.right, rc.bottom
            except Exception:
                pass
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - self.px(48)

    def _close_toast(self):
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except tk.TclError:
                pass
            self._toast_job = None
        win, self._toast_win = self._toast_win, None
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    def _show_toast(self, text, ms=5000):
        """Kleine Meldung unten rechts über der Taskleiste (verschwindet nach ca. 5 s, Klick schließt sofort)."""
        self._close_toast()
        px = self.px
        try:
            win = tk.Toplevel(self.root)
            win.withdraw()
            win.overrideredirect(True)
            try:
                win.attributes("-topmost", True)
            except tk.TclError:
                pass
            border = tk.Frame(win, bg="#3a4757")
            border.pack(fill=tk.BOTH, expand=True)
            card = tk.Frame(border, bg="#1b222c")
            card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
            tk.Frame(card, bg=THEMES["dark"]["accent"], width=px(5)).pack(side=tk.LEFT, fill=tk.Y)
            body = tk.Frame(card, bg="#1b222c")
            body.pack(side=tk.LEFT, padx=px(14), pady=px(10))
            tk.Label(body, text="📷  " + APP_NAME, bg="#1b222c", fg="#9aa7b6", anchor="w",
                     font=("Segoe UI", 9, "bold")).pack(fill=tk.X)
            tk.Label(body, text=text, bg="#1b222c", fg="#e8edf3", anchor="w", justify="left",
                     wraplength=px(380), font=("Segoe UI", 10)).pack(fill=tk.X, pady=(px(4), 0))
            for w in (win, border, card, body) + tuple(body.winfo_children()):
                w.bind("<Button-1>", lambda e: self._close_toast())
            win.update_idletasks()
            l, t, r, b = self._work_area()
            W, H = win.winfo_reqwidth(), win.winfo_reqheight()
            win.geometry(f"{W}x{H}+{max(l, r - W - px(16))}+{max(t, b - H - px(16))}")
            win.deiconify()
            win.lift()
            self._toast_win = win
            self._toast_job = self.root.after(ms, self._close_toast)
        except tk.TclError:
            self._toast_win = None

    def _top_index(self):
        """Index des ersten Bildes der obersten sichtbaren Rasterzeile (oder None)."""
        if not self.images or not self._nrows or self._layout_n != len(self.images) or not self._cell:
            return None
        row = clamp(int(self.canvas.canvasy(0) // self._cell), 0, self._nrows - 1)
        return self._row_first(row)

    def _drop_deleted(self, m):
        """Ein Modell, das vor dem Löschen berechnet wurde, darf Gelöschtes nicht wieder anzeigen."""
        gone = self._deleted_paths
        if not gone or not any(p in m["idx_of"] for p in gone):
            return m
        images = [it for it in m["images"] if it[0] not in gone]
        years, first = group_years(images)
        counts = dict(m["counts"])
        for folder in self.cfg["folders"]:
            norm = self._norm(folder)
            counts[norm] = sum(1 for p, _y in images if os.path.normcase(p).startswith(norm + os.sep))
        return {"images": images, "idx_of": {p: i for i, (p, _y) in enumerate(images)}, "years": years,
                "year_first": first, "counts": counts, "fav_map": m.get("fav_map", {}),
                "desc": m.get("desc", False), "n_videos": sum(1 for p, _y in images if is_video(p))}

    # ── Favoriten: Zuordnung, Ansicht, Umschalten ──
    def is_favorite(self, path):
        return fav_key(path) in self._fav

    def _reconcile_favs(self, m):
        """Welche Favoriten kommen im Bestand m tatsächlich vor? (rechnet nur mit den Favoriten, nicht mit allen Bildern)"""
        fm, idx_of, live = m.get("fav_map") or {}, m["idx_of"], {}
        for key, path in self._fav.items():
            p = fm.get(key)
            if p is None:
                p = path
            if p in idx_of:
                live[key] = p
        self._fav_live = live

    def _fav_view(self, m):
        """Ausschnitt des Bestands m mit nur den Favoriten (Reihenfolge bleibt: Jahr, Pfad)."""
        idx_of, images = m["idx_of"], m["images"]
        sel = sorted({idx_of[p] for p in self._fav_live.values() if p in idx_of})
        sub = [images[i] for i in sel]
        years, first = group_years(sub)
        return {"images": sub, "idx_of": {p: i for i, (p, _y) in enumerate(sub)}, "years": years,
                "year_first": first, "counts": m["counts"], "fav_map": m.get("fav_map", {}),
                "desc": m.get("desc", False), "n_videos": sum(1 for p, _y in sub if is_video(p))}

    def _full_model(self):
        """Der vollständige, aktuelle Bestand (berücksichtigt zwischenzeitlich Gelöschtes)."""
        m = self._full
        if m is None:
            return None
        if self._fav_mode:
            m = self._drop_deleted(m)
        else:                                           # self.images ist der vollständige Bestand (selbe Liste)
            years, first = group_years(self.images)
            m = dict(m, images=self.images, idx_of=self._idx_of, years=years, year_first=first,
                     n_videos=self._n_videos, counts=self._folder_counts)
        self._full = m
        return m

    def _set_fav_mode(self, on):
        on = bool(on)
        if on == self._fav_mode or self._viewer_alive():
            return
        m = self._full_model()                          # vor dem Umschalten holen (hängt vom bisherigen Modus ab)
        self._fav_mode = on
        self._fav_dirty = False
        if m is None:                                   # Bestand wird noch geladen → wirkt beim Eintreffen
            self._rebuild_sidebar()
            return
        self._show_model(self._fav_view(m) if on else m, True, reset=True)
        if self.selected_path and self.selected_path not in self._idx_of:
            self.selected_path = None
            self.info_btn.configure(state=tk.DISABLED)

    def _refresh_fav_view(self):
        """Favoritenansicht nach Änderungen neu aufbauen (Position bleibt)."""
        self._fav_dirty = False
        if not self._fav_mode:
            return
        m = self._full_model()
        if m is None:
            return
        self._show_model(self._fav_view(m), True)
        if self.selected_path and self.selected_path not in self._idx_of:
            self.selected_path = None
            self.info_btn.configure(state=tk.DISABLED)

    def _toggle_favorite(self, path, host=None):
        key = fav_key(path)
        now = key not in self._fav
        if now:
            self._fav[key] = path
            self._fav_live[key] = path
        else:
            self._fav.pop(key, None)
            self._fav_live.pop(key, None)
        self._save_favorites_soon()
        idx = self._idx_of.get(path)
        if idx is not None and idx in self._drawn:
            self._draw_fav_mark(idx)
        self._update_fav_count()                        # Zähler hinter „♥ Favoriten“
        if host is not None:
            try:
                host.on_favorite_changed(now)
            except tk.TclError:
                pass
        if self._fav_mode:
            self._fav_dirty = True                      # entfernte Favoriten verschwinden aus der Ansicht …
            if not self._viewer_alive():                # … im Vollbild erst nach dem Schließen
                self._refresh_fav_view()
        return now

    def _save_favorites_soon(self, delay=400):
        if self._fav_save_job is not None:
            self.root.after_cancel(self._fav_save_job)
        self._fav_save_job = self.root.after(delay, self._save_favorites_now)

    def _save_favorites_now(self):
        if self._fav_save_job is not None:
            try:
                self.root.after_cancel(self._fav_save_job)
            except tk.TclError:
                pass
            self._fav_save_job = None
        if not save_favorites(self._fav) and not getattr(self, "_fav_err_shown", False):
            self._fav_err_shown = True
            messagebox.showwarning("Favoriten", "Die Favoriten konnten nicht gespeichert werden:\n" + FAV_FILE,
                                   parent=self.root)

    def _want_desc(self):
        return bool(self.cfg.get("newest_first"))

    @staticmethod
    def _reversed_model(m):
        """Dasselbe Modell in umgekehrter Reihenfolge (älteste ↔ neueste zuerst) – ohne neu zu lesen."""
        images = m["images"][::-1]
        years, first = group_years(images)
        return dict(m, images=images, idx_of={p: i for i, (p, _y) in enumerate(images)}, years=years,
                    year_first=first, desc=not m.get("desc", False))

    def _apply_model(self, m, final):
        if m.get("hidden", 0) != self._hidden_n:
            self._hidden_n = m.get("hidden", 0)
            self._update_dups_button()
        if m.get("desc", False) != self._want_desc():     # Reihenfolge wurde umgeschaltet, während das Modell gebaut wurde
            m = self._reversed_model(m)
        m = self._drop_deleted(m)
        self._full = m
        self._reconcile_favs(m)
        self._show_model(self._fav_view(m) if self._fav_mode else m, final)

    def _show_model(self, m, final, reset=False):
        """Zeigt den Bestand m im Raster (m = alles oder – in der Favoritenansicht – nur die Favoriten)."""
        n = len(m["images"])
        if n == 0 and not final:
            return                                      # noch nichts gefunden – nicht „leer“ melden
        had = bool(self.images)
        top_y = self.canvas.canvasy(0)
        old_idx = self._top_index()
        anchor_path = self.images[old_idx][0] if old_idx is not None else None
        keep = had and top_y > self._cell * 0.5 and not reset      # ganz oben bleibt man oben
        self.images = m["images"]
        self._idx_of = m["idx_of"]
        self._years, self._year_first = m["years"], m["year_first"]
        self._folder_counts = m["counts"]
        self._n_videos = m["n_videos"]
        self._layout_n = -1
        anchor_idx = None
        if keep:
            anchor_idx = self._idx_of.get(anchor_path)
            if anchor_idx is None:
                anchor_idx = min(old_idx or 0, max(0, n - 1))
        self._rebuild_sidebar()
        if n:
            self._empty_text = ""
            self.slide_btn.configure(state=tk.NORMAL if self._n_videos < n else tk.DISABLED)
        else:
            lost = any(ok is False for ok in self._root_ok.values())
            if self._fav_mode:
                self._empty_text = ("♥\n\nNoch keine Favoriten.\n\nMarkiere Bilder oder Videos mit dem Herz "
                                    "(Taste H oder Rechtsklick) – sie erscheinen dann hier.")
            else:
                self._empty_text = ("📷\n\n⚠ Die Ordner sind nicht erreichbar.\n\nBitte Verbindung bzw. Laufwerk prüfen "
                                    "und oben auf „Aktualisieren“ klicken." if lost else
                                    "📷\n\nIn den gewählten Ordnern wurden keine Bilder oder Videos gefunden.")
            self.count_lbl.configure(text="♥ Favoriten  ·  0 Dateien" if self._fav_mode else "0 Dateien")
            self.slide_btn.configure(state=tk.DISABLED)
        if not keep:
            self.canvas.yview_moveto(0)
        self._relayout(keep_anchor=keep and n > 0, anchor_idx=anchor_idx)
        if n:
            self.count_lbl.configure(text=self._count_text(self._tl_cur_year))

    def _update_dups_button(self):
        on = bool(self.cfg.get("hide_dups"))
        n = f"  ({fmt_n(self._hidden_n)})" if on and self._hidden_n else ""
        self.dups_btn.configure(text=("☑  " if on else "☐  ") + "Doppelte ausblenden" + n)

    def _toggle_hide_dups(self):
        """Doppelte Bilder/Videos (gleicher Inhalt) ein-/ausblenden; sichtbar bleibt die Datei, die zuerst da war."""
        if self._viewer_alive():
            return
        self.cfg["hide_dups"] = not self.cfg.get("hide_dups", False)
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(400, lambda: save_config(self.cfg))
        self._hidden_n = 0
        self._update_dups_button()
        if self.cfg.get("folders"):
            self._refresh()                             # schnell: Index und Prüfsummen kommen aus dem Zwischenspeicher

    def _after_delete_dups(self):
        if self._closing:
            return
        if self._viewer_alive():
            self._dups_dirty = True                     # erst nach dem Vollbild neu einlesen
        else:
            self._refresh()

    def _count_text(self, year=None):
        n, v = len(self.images), self._n_videos
        if v == 0:
            text = f"{fmt_n(n)} Bilder"
        elif v == n:
            text = f"{fmt_n(n)} Videos"
        else:
            text = f"{fmt_n(n - v)} Bilder  ·  {fmt_n(v)} Videos"
        text = f"{text}  ·  {year}" if year is not None else text
        if self._fav_mode:
            text = "♥ Favoriten  ·  " + text
        return f"{text}  ·  {self._note}" if self._note else text

    # ── Hintergrund-Ergebnisse abholen ───────
    def _poll(self):
        if self._closing:
            return
        redraw = False
        deadline = time.monotonic() + 0.012
        try:
            while time.monotonic() < deadline:
                msg = self._results.get_nowait()
                kind = msg[0]
                if kind == "thumb":
                    if self._handle_thumb(*msg[1:]):
                        redraw = True
                elif kind == "model":
                    self._on_model(*msg[1:])
                elif kind == "sync":
                    self._on_sync(*msg[1:])
                elif kind == "roots":
                    if msg[1] == self._gen:
                        self._root_ok = dict(msg[2])
                        self._rebuild_sidebar()
                elif kind == "status":
                    if msg[1] == self._gen:
                        self._set_note(msg[2])
                elif kind == "reload":
                    self._load_folders()
        except queue.Empty:
            pass
        if self._deferred is not None and not self._viewer_alive():
            gen, model, final = self._deferred
            self._deferred = None
            if gen == self._gen:
                self._apply_model(model, final)
        if redraw:
            self._draw_visible()
        try:
            self.root.after(15, self._poll)
        except tk.TclError:
            pass

    # ── Layout ───────────────────────────────
    def _compute_layout(self):
        cw = max(self.canvas.winfo_width(), 100)
        ch = max(self.canvas.winfo_height(), 1)
        self._m, self._g = self.px(self.MARGIN), self.px(self.GAP)
        self._tp = self.px(self.thumb_size)
        self._cell = self._tp + self._g
        self._cols = max(1, (cw - 2 * self._m + self._g) // self._cell)
        # Raster waagerecht zentrieren
        self._x0 = max(self._m, (cw - (self._cols * self._cell - self._g)) // 2)
        # Jedes Jahr beginnt in einer neuen Zeile (exakte Jahressprünge). Gerechnet wird nur je Jahresgruppe –
        # das ist unabhängig von der Bildanzahl (200 000 Bilder kosten nicht mehr als 20).
        cols, n = self._cols, len(self.images)
        gstart = [self._year_first[y] for y in self._years]
        groff, rows = [], 0
        for g, first in enumerate(gstart):
            end = gstart[g + 1] if g + 1 < len(gstart) else n
            groff.append(rows)
            rows += (end - first + cols - 1) // cols
        self._gstart, self._groff, self._nrows, self._layout_n = gstart, groff, rows, n
        self._total_h = 2 * self._m + rows * self._cell - self._g if rows else 0
        self._scroll_h = max(self._total_h, ch)
        self.year_positions = {y: self._m + groff[g] * self._cell for g, y in enumerate(self._years)}
        self._year_pos = [self.year_positions[y] for y in self._years]
        self.canvas.configure(scrollregion=(0, 0, cw, self._scroll_h))
        self._last_canvas_w = cw

    def _row_of_idx(self, idx):
        """Rasterzeile eines Bildes."""
        g = bisect_right(self._gstart, idx) - 1
        return self._groff[g] + (idx - self._gstart[g]) // self._cols

    def _remove_cell(self, idx):
        rect, img = self._drawn.pop(idx)
        self.canvas.delete(rect)
        if img is not None:
            self.canvas.delete(img)
        for item in self._icons.pop(idx, ()):
            self.canvas.delete(item)
        for item in self._badges.pop(idx, ()):
            self.canvas.delete(item)
        for item in self._fav_marks.pop(idx, ()):
            self.canvas.delete(item)

    def _clear_drawn(self):
        for idx in list(self._drawn):
            self._remove_cell(idx)

    def _relayout(self, keep_anchor=True, anchor_idx=None):
        """Raster komplett neu berechnen (Fensterbreite, Vorschaugröße, neue Bilder)."""
        self._relayout_job = None
        if not self.images:
            self._clear_drawn()
            self.canvas.delete("empty")
            self._compute_layout()
            self._draw_empty_canvas()
            self._redraw_timeline()
            return
        anchor = 0
        if keep_anchor and anchor_idx is not None:
            anchor = clamp(anchor_idx, 0, len(self.images) - 1)
        elif keep_anchor:
            anchor = min(self._top_index() or 0, max(0, len(self.images) - 1))
        self.canvas.delete("empty")
        self._clear_drawn()
        self._compute_layout()
        ch = max(self.canvas.winfo_height(), 1)
        if keep_anchor:
            top = self._row_of_idx(anchor) * self._cell
            self.canvas.yview_moveto(min(top, max(0, self._scroll_h - ch)) / self._scroll_h)
        self._draw_visible()
        self._redraw_timeline()

    def _schedule_relayout(self, delay=40):
        if self._relayout_job is not None:
            self.root.after_cancel(self._relayout_job)
        self._relayout_job = self.root.after(delay, self._relayout)

    def _on_canvas_configure(self, event):
        self._schedule_backgrounds()
        if not self.images:
            self._relayout(keep_anchor=False)
        elif event.width != self._last_canvas_w:
            self._schedule_relayout()     # Spaltenanzahl ändert sich
        else:
            self._scroll_h = max(self._total_h, event.height)
            self.canvas.configure(scrollregion=(0, 0, event.width, self._scroll_h))
            self._draw_visible()
            self._redraw_timeline()

    def _draw_empty_canvas(self):
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 300)
        self.canvas.delete("empty")
        if self._empty_text:
            self.canvas.create_text(w // 2, h // 2, text=self._empty_text,
                                    font=("Segoe UI", 14), fill=self._c("fg_secondary"),
                                    width=self.px(520), justify="center", tags="empty")
        self.canvas.configure(scrollregion=(0, 0, w, h))
        self._scroll_h = h

    # ── Zeichnen (nur der sichtbare Bereich!) ─
    def _on_yscroll(self, first, last):
        self._set_scrollbar(first, last)
        self.canvas.coords("bg", 0, self.canvas.canvasy(0))      # Verlauf bleibt im Fenster stehen
        self._draw_visible()
        self._update_timeline_indicator()

    def _set_scrollbar(self, first, last):
        self.canvas_scroll.set(first, last)

    def _cell_xy(self, idx):
        row = self._row_of_idx(idx)
        return (self._x0 + (idx - self._row_first(row)) * self._cell,
                self._m + row * self._cell)

    def _row_first(self, row):
        """Index des ersten Bildes der Zeile (hinter der letzten Zeile: Bildanzahl)."""
        if row >= self._nrows:
            return len(self.images)
        g = bisect_right(self._groff, row) - 1
        return self._gstart[g] + (row - self._groff[g]) * self._cols

    def _style_cell(self, rect, selected):
        if selected:
            self.canvas.itemconfigure(rect, fill=self._c("selection"),
                                      outline=self._c("accent"), width=self.px(3))
        else:
            self.canvas.itemconfigure(rect, fill=self._c("bg_tertiary"),
                                      outline=self._c("border"), width=1)

    def _draw_cell(self, idx):
        path = self.images[idx][0]
        x, y = self._cell_xy(idx)
        tp = self._tp
        rect = self.canvas.create_rectangle(x, y, x + tp, y + tp, tags="cell")
        self._style_cell(rect, path == self.selected_path)
        img_id = None
        ph = self._thumbs.get(path)
        if ph is not None:
            self._thumbs.move_to_end(path)
            img_id = self.canvas.create_image(x + tp // 2, y + tp // 2, image=ph, anchor="center")
        self._drawn[idx] = (rect, img_id)
        self._draw_icon(idx)
        if is_video(path):
            self._draw_badge(idx)
        self._draw_fav_mark(idx)

    def _draw_fav_mark(self, idx):
        """Kleines Herz oben links im Vorschaubild – nur bei Favoriten (abschaltbar: "fav_marks": false)."""
        for item in self._fav_marks.pop(idx, ()):
            self.canvas.delete(item)
        if idx not in self._drawn or not self.cfg.get("fav_marks", True):
            return
        path = self.images[idx][0]
        if fav_key(path) not in self._fav:
            return
        x, y = self._cell_xy(idx)
        px = self.px
        r = clamp(self._tp // 8, px(9), px(14))
        cx, cy = x + px(5) + r, y + px(5) + r
        pts = [v for p in heart_points(cx, cy, r * 1.15) for v in p]
        self._fav_marks[idx] = (
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=self._c("bg_secondary"),
                                    outline="#ff5c7c", width=max(1, px(1)), tags="favmark"),
            self.canvas.create_polygon(pts, fill="#ff5c7c", outline="", tags="favmark"))

    def _draw_badge(self, idx):
        """Video-Kennzeichnung: Play-Symbol unten links, Dauer unten rechts."""
        for item in self._badges.pop(idx, ()):
            self.canvas.delete(item)
        path = self.images[idx][0]
        x, y = self._cell_xy(idx)
        tp, px = self._tp, self.px
        r = clamp(tp // 7, px(10), px(17))
        pad = px(6)
        cx, cy = x + pad + r, y + tp - pad - r
        items = [
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#0b0d10", outline="#f2f2f2",
                                    width=max(1, px(1)), tags="badge"),
            self.canvas.create_polygon(cx - r * 0.28, cy - r * 0.5, cx - r * 0.28, cy + r * 0.5,
                                       cx + r * 0.52, cy, fill="#ffffff", outline="#ffffff",
                                       tags="badge"),
        ]
        dur = fmt_duration(self._vdur.get(path)) if path in self._vdur else ""
        if dur and tp >= px(90):
            tx, ty = x + tp - pad - px(4), cy
            label = self.canvas.create_text(tx, ty, text=dur, anchor="e", fill="#ffffff",
                                            font=("Segoe UI", 8, "bold"), tags="badge")
            x0, y0, x1, y1 = self.canvas.bbox(label)
            pill = self.canvas.create_rectangle(x0 - px(5), y0 - px(1), x1 + px(5), y1 + px(1),
                                                fill="#0b0d10", outline="", tags="badge")
            self.canvas.tag_lower(pill, label)
            items += [pill, label]
        self._badges[idx] = tuple(items)

    def _icon_geom(self, idx):
        """(Mittelpunkt x, y, Radius) des Info-Symbols oben rechts im Vorschaubild."""
        x, y = self._cell_xy(idx)
        r = min(self.px(11), max(self.px(6), self._tp // 6))
        pad = self.px(5)
        return x + self._tp - pad - r, y + pad + r, r

    def _draw_icon(self, idx):
        cx, cy, r = self._icon_geom(idx)
        oval = self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                       fill=self._c("bg_secondary"), outline=self._c("accent"),
                                       width=max(1, self.px(1)), tags="icon")
        label = self.canvas.create_text(cx, cy, text="i", fill=self._c("fg"), tags="icon",
                                        font=("Segoe UI", 9 if r >= self.px(10) else 7, "bold"))
        self._icons[idx] = (oval, label)

    def _icon_hit(self, idx, cx, cy):
        ix, iy, r = self._icon_geom(idx)
        return (cx - ix) ** 2 + (cy - iy) ** 2 <= (r + self.px(3)) ** 2

    def _draw_visible(self):
        n = len(self.images)
        ch = self.canvas.winfo_height()
        nrows = self._nrows
        if not n or ch < 10 or not nrows or self._layout_n != n:
            return
        cell, m = self._cell, self._m
        top = self.canvas.canvasy(0)
        vr0 = clamp(int((top - m) // cell), 0, nrows - 1)
        vr1 = clamp(int((top + ch - m) // cell), 0, nrows - 1)
        v0, v1 = self._row_first(vr0), self._row_first(vr1 + 1)
        i0 = self._row_first(max(0, vr0 - self.BUFFER_ROWS))
        i1 = self._row_first(min(nrows - 1, vr1 + self.BUFFER_ROWS) + 1)

        for idx in [i for i in self._drawn if i < i0 or i >= i1]:
            self._remove_cell(idx)
        for idx in range(i0, i1):
            if idx not in self._drawn:
                self._draw_cell(idx)

        self._request_thumbs(i0, i1, v0, v1)
        self._evict()

    # ── Vorschaubilder ───────────────────────
    def _request_thumbs(self, i0, i1, v0, v1):
        self._wanted = {self.images[i][0] for i in range(i0, i1)}
        order = list(range(max(i0, v0), min(i1, v1))) + \
                [i for i in range(i0, i1) if i < v0 or i >= v1]     # Sichtbares zuerst
        for idx in order:
            path = self.images[idx][0]
            if path in self._thumbs or path in self._pending or path in self._failed:
                continue
            self._pending.add(path)
            self._pool.submit(self._thumb_job, self._thumb_gen, path, self._tp)

    def _thumb_job(self, gen, path, px):
        """Worker-Thread: kein Tk-Zugriff!"""
        n = 0
        while isinstance(self._viewer, VideoPlayer) and not self._closing and n < 300:
            time.sleep(0.1)          # während ein Video läuft, hat es die CPU für sich (kein Ruckeln)
            n += 1
        if gen != self._thumb_gen or path not in self._wanted:
            self._results.put(("thumb", gen, path, "skip", None, None, 0))
            return
        rot = self._rot.get(self._rkey(path), 0)
        try:
            pil, duration = get_thumb(self.cache, path, px, rot)
            if is_video(path):
                self._results.put(("thumb", gen, path, "ok", pil, duration, 0))
            else:
                self._results.put(("thumb", gen, path, "ok", pil, None, rot))
        except Exception:
            self._results.put(("thumb", gen, path, "fail", None, None, 0))

    def _handle_thumb(self, gen, path, status, pil, extra=None, rot=0):
        """Hauptthread. Gibt True zurück, wenn neu gezeichnet werden soll."""
        if gen != self._thumb_gen:
            return False
        self._pending.discard(path)
        if status == "skip":
            return True
        if status == "fail":
            self._failed.add(path)
            return False
        if rot != self.get_rotation(path):
            return True                               # inzwischen gedreht → Vorschau neu anfordern
        ph = ImageTk.PhotoImage(pil)
        self._thumbs[path] = ph
        idx = self._idx_of.get(path)
        if extra:
            self._vdur[path] = extra
        cell = self._drawn.get(idx)
        if cell is not None:
            rect, img_id = cell
            if img_id is None:
                x, y = self._cell_xy(idx)
                img_id = self.canvas.create_image(x + self._tp // 2, y + self._tp // 2,
                                                  image=ph, anchor="center")
                self._drawn[idx] = (rect, img_id)
            else:
                self.canvas.itemconfigure(img_id, image=ph)
            if idx in self._badges:
                self._draw_badge(idx)                      # Dauer ist jetzt bekannt
            for item in self._icons.get(idx, ()) + self._badges.get(idx, ()) + self._fav_marks.get(idx, ()):
                self.canvas.tag_raise(item)                # Symbole bleiben über dem Bild
        return False

    def _evict(self):
        if len(self._thumbs) <= self.CACHE_LIMIT:
            return
        for path in list(self._thumbs):
            if len(self._thumbs) <= self.CACHE_LIMIT:
                break
            if self._idx_of.get(path) in self._drawn:
                continue
            del self._thumbs[path]

    def _on_size_scale(self, value):
        if not self._scale_lock:
            self._set_thumb_size(int(float(value)))

    def _unlock_scale(self):
        self._scale_lock = False

    def _set_thumb_size(self, size):
        size = clamp(int(size), MIN_THUMB, MAX_THUMB)
        if size == self.thumb_size:
            return
        self.thumb_size = size
        self._scale_lock = True            # Rückruf des Reglers beim programmatischen set() ignorieren
        self.size_scale.set(size)
        self.root.after_idle(self._unlock_scale)
        if self._apply_job is not None:
            self.root.after_cancel(self._apply_job)
        self._apply_job = self.root.after(90, self._apply_thumb_size)

    def _apply_thumb_size(self):
        self._apply_job = None
        self._thumb_gen += 1          # laufende Aufträge für die alte Größe verwerfen
        self._thumbs.clear()
        self._pending.clear()
        self._relayout(keep_anchor=True)
        self.cfg["thumb_size"] = self.thumb_size
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(800, lambda: save_config(self.cfg))

    # ── Jahres-Leiste ────────────────────────
    def _tl_geometry(self):
        """(oberer Rand, nutzbare Höhe, Höhe je Jahr) – jedes Jahr bekommt gleich viel Platz,
        egal wie viele Fotos darin liegen."""
        top = self.px(14) + self._tl_btn_h               # oben ist Platz für den Reihenfolge-Schalter
        avail = max(1, self.timeline.winfo_height() - top - self.px(14))
        n = max(1, len(self._years))
        slot = min(avail / n, self.px(56))
        return top, slot * n, slot

    def _content_to_tl(self, content_y):
        """Canvas-y → y auf der Leiste (stückweise linear: Jahr i belegt Platz i)."""
        pad, _usable, slot = self._tl_geometry()
        pos, n = self._year_pos, len(self._years)
        i = clamp(bisect_right(pos, content_y) - 1, 0, n - 1)
        end = pos[i + 1] if i + 1 < n else max(self._total_h, pos[i] + 1)
        frac = clamp((content_y - pos[i]) / max(1, end - pos[i]), 0.0, 1.0)
        return pad + slot * (i + frac)

    def _tl_to_content(self, y):
        """y auf der Leiste → Canvas-y (Umkehrung von _content_to_tl)."""
        pad, _usable, slot = self._tl_geometry()
        pos, n = self._year_pos, len(self._years)
        f = clamp((y - pad) / slot, 0.0, n - 1e-6)
        i = int(f)
        end = pos[i + 1] if i + 1 < n else max(self._total_h, pos[i] + 1)
        return pos[i] + (f - i) * (end - pos[i])

    # ── Schalter „Älteste / Neueste zuerst“ (oben in der Jahres-Leiste) ──
    @property
    def _tl_btn_h(self):
        return self.px(50)

    def _order_btn_box(self):
        w = max(self.timeline.winfo_width(), self.px(48))
        return self.px(5), self.px(6), w - self.px(5), self.px(42)

    def _in_order_btn(self, x, y):
        x0, y0, x1, y1 = self._order_btn_box()
        return x0 <= x <= x1 and y0 <= y <= y1

    def _draw_order_button(self):
        t = self.timeline
        t.delete("tsort")
        x0, y0, x1, y1 = self._order_btn_box()
        px, desc = self.px, self._want_desc()
        t.create_rectangle(x0, y0, x1, y1, outline=self._c("border"), width=max(1, px(1)),
                           fill=self._c("hover") if self._tl_btn_hot else self._c("bg_tertiary"), tags="tsort")
        cx = (x0 + x1) // 2
        t.create_text(cx, y0 + px(11), text="Neueste" if desc else "Älteste", fill=self._c("fg"),
                      font=("Segoe UI", 8, "bold"), tags="tsort")
        t.create_text(cx, y0 + px(25), text="zuerst ▾", fill=self._c("fg_secondary"),
                      font=("Segoe UI", 7), tags="tsort")

    def _tl_hover(self, event):
        hot = self._in_order_btn(event.x, event.y)
        if hot != self._tl_btn_hot:
            self._tl_btn_hot = hot
            self._draw_order_button()
            self._tl_tip_hide()
            if hot:
                self._tl_tip_job = self.root.after(450, self._tl_tip_show)
        self.timeline.configure(cursor="hand2")

    def _tl_leave(self, _event=None):
        if self._tl_btn_hot:
            self._tl_btn_hot = False
            self._draw_order_button()
        self._tl_tip_hide()

    def _tl_tip_show(self):
        self._tl_tip_job = None
        if not self._tl_btn_hot:
            return
        self._tl_tip_hide()
        text = ("Zeigt zuerst die ältesten Bilder.\nKlick: neueste zuerst" if not self._want_desc()
                else "Zeigt zuerst die neuesten Bilder.\nKlick: älteste zuerst")
        try:
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            tk.Label(win, text=text, justify="left", bg=self._c("tooltip_bg"), fg=self._c("tooltip_fg"),
                     bd=1, relief="solid", padx=self.px(8), pady=self.px(4), font=("Segoe UI", 9)).pack()
            win.update_idletasks()
            x0, _y0, _x1, y1 = self._order_btn_box()
            wx = self.timeline.winfo_rootx() + x0 - win.winfo_reqwidth() - self.px(6)
            wy = self.timeline.winfo_rooty() + y1 + self.px(4)
            win.geometry(f"+{max(0, wx)}+{wy}")
            self._tl_tip_win = win
        except tk.TclError:
            self._tl_tip_win = None

    def _tl_tip_hide(self):
        if self._tl_tip_job is not None:
            try:
                self.root.after_cancel(self._tl_tip_job)
            except tk.TclError:
                pass
            self._tl_tip_job = None
        win, self._tl_tip_win = self._tl_tip_win, None
        if win is not None:
            try:
                win.destroy()
            except tk.TclError:
                pass

    def _toggle_order(self):
        """Zwischen „älteste zuerst“ und „neueste zuerst“ umschalten (Einstellung wird gemerkt)."""
        if self._viewer_alive():
            return
        desc = not self._want_desc()
        self.cfg["newest_first"] = desc
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(400, lambda: save_config(self.cfg))
        self._tl_tip_hide()
        self._draw_order_button()
        m = self._full_model()
        if m is None:                                   # Bestand wird noch geladen → kommt in der neuen Reihenfolge an
            return
        if m.get("desc", False) != desc:
            m = self._reversed_model(m)
        self._full = m
        self._tl_forced = None
        self._show_model(self._fav_view(m) if self._fav_mode else m, True, reset=True)

    def _redraw_timeline(self):
        t = self.timeline
        t.delete("tlabel", "tdot", "tind", "tcur")          # Hintergrund-Verlauf ("bg") bleibt
        self._tl_marks = []
        self._tl_ind = None
        self._tl_cur_year = None
        self._draw_order_button()
        if not self.images or not self._years or self._total_h <= 0:
            return
        w = t.winfo_width()
        pad, usable, slot = self._tl_geometry()
        if usable < 20:
            return
        # Passen nicht alle Jahre mit Beschriftung hinein, wird nur jedes k-te beschriftet
        self._tl_k = max(1, math.ceil(self.px(22) / slot))
        for i, yr in enumerate(self._years):
            y = pad + slot * (i + 0.5)
            self._tl_marks.append((y, yr))
            if i % self._tl_k == 0:
                t.create_text(w // 2 + self.px(2), y, text=str(yr),
                              font=("Segoe UI", 9, "bold"), fill=self._c("fg_secondary"),
                              tags=("tlabel", f"yr{yr}"))
            else:                                           # keine Beschriftung → kleiner Punkt
                r = max(1, self.px(1))
                t.create_oval(w // 2 - r, y - r, w // 2 + r, y + r,
                              fill=self._c("fg_secondary"), outline="", tags=("tdot", f"dot{i}"))
        self._tl_ind = t.create_rectangle(0, 0, self.px(4), 1, fill=self._c("accent"),
                                          outline="", tags="tind")
        self._update_timeline_indicator()

    def _current_year(self):
        if not self._years or not self._nrows or self._layout_n != len(self.images):
            return None
        cell, m = self._cell, self._m
        top = self.canvas.canvasy(0)
        top_row = clamp(int((top - m + cell / 2) // cell), 0, self._nrows - 1)
        if self._tl_forced is not None:        # per Klick gewähltes Jahr, solange es sichtbar ist
            bottom_row = int((top + self.canvas.winfo_height() - m) // cell)
            row = self._row_of_idx(self._year_first[self._tl_forced])
            if top_row <= row <= bottom_row:
                return self._tl_forced
            self._tl_forced = None
        return self.images[self._row_first(top_row)][1]

    def _update_timeline_indicator(self):
        if not self.images or self._tl_ind is None or not self._year_pos:
            return
        pad, usable, slot = self._tl_geometry()
        top = self.canvas.canvasy(0)
        y0 = self._content_to_tl(top + self._m)
        y1 = max(self._content_to_tl(top + self.canvas.winfo_height()), y0 + self.px(8))
        self.timeline.coords(self._tl_ind, 0, y0, self.px(4), min(y1, pad + usable))

        cur = self._current_year()
        if cur != self._tl_cur_year:
            self._tl_cur_year = cur
            t = self.timeline
            t.delete("tcur")
            t.itemconfigure("tdot", state="normal")
            t.itemconfigure("tlabel", fill=self._c("fg_secondary"))
            t.itemconfigure(f"yr{cur}", fill=self._c("accent"))
            i = self._years.index(cur) if cur in self._year_first else 0
            if i % self._tl_k != 0:            # Jahr hat keine eigene Beschriftung → Einblendung
                y = pad + slot * (i + 0.5)
                t.create_text(t.winfo_width() // 2 + self.px(2), y, text=str(cur),
                       font=("Segoe UI", 9, "bold"), fill=self._c("accent"),
                       tags="tcur")
                t.itemconfigure(f"dot{i}", state="hidden")      # Punkt weicht der Einblendung
            self.count_lbl.configure(text=self._count_text(cur))

    def _tl_press(self, event):
        self._tl_press_y = event.y
        self._tl_dragging = False
        self._tl_forced = None
        self._tl_btn_down = self._in_order_btn(event.x, event.y)

    def _tl_motion(self, event):
        if self._tl_btn_down:
            return
        if not self._tl_dragging and abs(event.y - self._tl_press_y) > self.px(4):
            self._tl_dragging = True
        if self._tl_dragging and self.images and self._year_pos:
            ch = self.canvas.winfo_height()
            top = clamp(self._tl_to_content(event.y) - self._m, 0, max(0, self._scroll_h - ch))
            self.canvas.yview_moveto(top / self._scroll_h)

    def _tl_release(self, event):
        if self._tl_btn_down:
            self._tl_btn_down = False
            if self._in_order_btn(event.x, event.y):
                self._toggle_order()
            return
        if self._tl_dragging or not self._tl_marks:
            return
        _y, year = min(self._tl_marks, key=lambda mk: abs(mk[0] - event.y))
        self._jump_to_year(year)

    def _jump_to_year(self, year):
        y = self.year_positions.get(year)
        if y is None:
            return
        self._tl_forced = year
        ch = self.canvas.winfo_height()
        top = clamp(y - self._m, 0, max(0, self._scroll_h - ch))
        self.canvas.yview_moveto(top / self._scroll_h)

    # ── Auswahl, Klicks & Vollbild ───────────
    def _image_index_at(self, cx, cy):
        """Index des Bildes an Canvas-Position (cx, cy) oder None."""
        cell, m = self._cell, self._m
        rx, ry = cx - self._x0, cy - m
        if rx < 0 or ry < 0 or not self.images or self._layout_n != len(self.images):
            return None
        col, row = int(rx // cell), int(ry // cell)
        if row >= self._nrows:
            return None
        # Klick im Zwischenraum zwischen zwei Kacheln ignorieren
        if rx - col * cell > self._tp or ry - row * cell > self._tp:
            return None
        idx = self._row_first(row) + col
        return idx if idx < self._row_first(row + 1) else None

    def _canvas_idx(self, event):
        return self._image_index_at(self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))

    def _on_canvas_motion(self, event):
        cursor = "hand2" if self._canvas_idx(event) is not None else ""
        if cursor != self._cursor:
            self._cursor = cursor
            self.canvas.configure(cursor=cursor)

    def _on_canvas_press(self, event):
        self._pressed_idx = self._canvas_idx(event)
        self._pressed_icon = (self._pressed_idx is not None and self._icon_hit(
            self._pressed_idx, self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)))

    def _on_canvas_click(self, event):
        idx = self._canvas_idx(event)
        pressed, self._pressed_idx = self._pressed_idx, None
        on_icon, self._pressed_icon = self._pressed_icon, False
        if idx is None or idx != pressed:            # nur echte Klicks, keine "Rest-Releases"
            return
        if on_icon and self._icon_hit(idx, self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)):
            self._set_selected(self.images[idx][0])  # Info-Symbol: nur die Infos zeigen
            self.info_btn.configure(state=tk.NORMAL)
            self._show_info(self.images[idx][0])
        else:
            self._select_image(idx)

    def _set_selected(self, path):
        old, self.selected_path = self.selected_path, path
        for p in (old, path):
            cell = self._drawn.get(self._idx_of.get(p))
            if cell is not None:
                self._style_cell(cell[0], p == path)

    def _select_image(self, idx):
        self._set_selected(self.images[idx][0])
        self.info_btn.configure(state=tk.NORMAL)
        self._open_viewer(idx)

    def _viewer_alive(self):
        return self._viewer is not None and bool(self._viewer.win is not None
                                                 and self._viewer.win.winfo_exists())

    def _open_viewer(self, idx):
        if self._viewer_alive():
            return
        self._show_media([p for p, _y in self.images], idx)

    def _show_media(self, paths, idx):
        if is_video(paths[idx]):
            self._open_video(paths, idx)
        else:
            self._viewer = ImageViewer(self, paths, idx)

    def _open_video(self, paths, idx):
        """Eingebauten Player starten – ohne PyAV oder bei Fehlern im Standard-Player öffnen."""
        path = paths[idx]
        if av is None:
            if not self._av_hint_shown:
                self._av_hint_shown = True
                messagebox.showinfo(
                    "Videos", "Für den eingebauten Videoplayer fehlen die Pakete „av“ und „sounddevice“.\n\n"
                              "Installieren mit:   py -m pip install av sounddevice\n\n"
                              "Bis dahin wird das Video im Standard-Player geöffnet.", parent=self.root)
            self._open_external(path)
            return
        try:
            self._viewer = VideoPlayer(self, paths, idx)
        except Exception as ex:
            self._viewer = None
            if messagebox.askyesno("Video", f"Das Video konnte nicht abgespielt werden:\n{ex}\n\n"
                                            "Im Standard-Player öffnen?", parent=self.root):
                self._open_external(path)

    def _open_external(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)                                  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as ex:
            messagebox.showerror("Fehler", f"Datei konnte nicht geöffnet werden:\n{ex}", parent=self.root)

    def _switch_to(self, old, idx):
        """Vom Bild-Vollbild zum Player (oder zurück) wechseln, ohne dazwischen das Raster zu zeigen."""
        paths = old.paths
        new_path = paths[idx]
        if not old._shutdown():
            return
        self._viewer = None
        if is_video(new_path):
            self._open_video(paths, idx)
        else:
            self._viewer = ImageViewer(self, paths, idx)
        if self._viewer is None or not self._viewer_alive():
            self._viewer_closed(new_path)

    def _start_slideshow_from_grid(self):
        if self._viewer_alive() or not self.images:
            return
        paths = [p for p, _y in self.images]
        if all(is_video(p) for p in paths):
            return
        idx = self._idx_of.get(self.selected_path, 0) if self.selected_path else 0
        if is_video(paths[idx]):
            idx = next((i for i in range(idx, len(paths)) if not is_video(paths[i])),
                       next(i for i, p in enumerate(paths) if not is_video(p)))
        self._viewer = ImageViewer(self, paths, idx, slideshow=True)

    def _viewer_closed(self, path):
        """Wird beim Schließen der Vollbild-Ansicht aufgerufen."""
        self._viewer = None
        self._close_menu()
        if self._fav_dirty:                          # in der Favoritenansicht wurden Favoriten entfernt
            self._refresh_fav_view()
        if self._dups_dirty:
            self._dups_dirty = False
            self.root.after(300, self._refresh)
        if self._info_alive():                       # nach dem Vollbild nicht mehr „immer oben“
            self._info_frame.attributes("-topmost", False)
        idx = self._idx_of.get(path) if path else None
        if idx is not None:
            self._set_selected(path)
            self.info_btn.configure(state=tk.NORMAL)
            self._reveal_image(idx)

    def _reveal_image(self, idx):
        """Scrollt das Raster so, dass das Bild sichtbar ist (mittig)."""
        y = self._cell_xy(idx)[1]
        top = self.canvas.canvasy(0)
        ch = self.canvas.winfo_height()
        if y < top or y + self._tp > top + ch:
            new_top = clamp(y - (ch - self._tp) / 2, 0, max(0, self._scroll_h - ch))
            self.canvas.yview_moveto(new_top / self._scroll_h)

    def _scroll_to_row_top(self, idx):
        ch = self.canvas.winfo_height()
        top = clamp(self._cell_xy(idx)[1] - self._m, 0, max(0, self._scroll_h - ch))
        self.canvas.yview_moveto(top / self._scroll_h)

    # ── Kontextmenü ──────────────────────────
    def _popup_menu(self, items, x, y, serial=None):
        self._close_menu()
        PopupMenu(self, items, int(x), int(y), serial=serial)

    def _close_menu(self):
        m = self._menu
        if m is not None:
            self._menu = None
            self._menu_closed_t = time.monotonic()
            m.close()
            self.root.after_idle(self._refocus_viewer)   # Tastatur soll gleich wieder im Betrachter ankommen

    def _refocus_viewer(self):
        try:
            if self._menu is None and self._viewer_alive():
                self._viewer.win.focus_force()
        except tk.TclError:
            pass

    def _on_any_press(self, event):
        m = self._menu
        if m is None:
            return
        if m.serial is not None and getattr(event, "serial", None) == m.serial:
            return                                   # derselbe Klick, der das Menü geöffnet hat
        if m.owns(event.widget):
            return
        self._close_menu()

    def _media_menu_items(self, path, host=None):
        """Menüpunkte wie in der Windows-Fotoanzeige."""
        video = is_video(path)
        open_with = [dict(label="Standardprogramm", cmd=lambda: self._open_external(path))]
        if sys.platform == "win32":
            if not video:
                open_with.append(dict(label="Paint", cmd=lambda: self._open_with_paint(path)))
            open_with.append(dict(label="Anderes Programm wählen …", cmd=lambda: self._open_with_dialog(path)))
        return [
            dict(label="Öffnen mit", sub=open_with),
            dict(sep=True),
            dict(label="Als Desktophintergrund verwenden", enabled=not video,
                 cmd=lambda: self._wallpaper_media(path)),
            dict(sep=True),
            dict(label="Speicherort öffnen", cmd=lambda: self._reveal_media(path)),
            dict(sep=True),
            dict(label=("♥  Aus Favoriten entfernen" if self.is_favorite(path) else "♥  Als Favorit markieren"),
                 cmd=lambda: self._toggle_favorite(path, host)),
            dict(sep=True),
            dict(label="Nach rechts drehen", enabled=not video, cmd=lambda: self._rotate_media(path, 90, host)),
            dict(label="Nach links drehen", enabled=not video, cmd=lambda: self._rotate_media(path, -90, host)),
            dict(sep=True),
            dict(label="Kopieren", cmd=lambda: self._copy_media(path)),
            dict(label="Löschen", cmd=lambda: self._delete_media(path, host)),
            dict(sep=True),
            dict(label="Eigenschaften",
                 cmd=(host.show_info if host is not None else (lambda: self._show_info(path)))),
        ]

    def _on_canvas_context(self, event):
        idx = self._canvas_idx(event)
        if idx is None:
            return
        path = self.images[idx][0]
        self._set_selected(path)
        self.info_btn.configure(state=tk.NORMAL)
        self._popup_menu(self._media_menu_items(path), event.x_root, event.y_root, serial=event.serial)

    def _on_key_delete(self):
        if self.selected_path and not self._viewer_alive():
            self._delete_media(self.selected_path)

    def _on_key_copy(self):
        if self.selected_path and not self._viewer_alive():
            self._copy_media(self.selected_path)

    def _error(self, title, text):
        messagebox.showerror(title, text, parent=self.root)

    def _open_with_paint(self, path):
        try:
            subprocess.Popen(["mspaint", path])
        except Exception as ex:
            self._error("Paint", f"Paint konnte nicht gestartet werden:\n{ex}")

    def _open_with_dialog(self, path):
        try:
            subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", path])
        except Exception as ex:
            self._error("Öffnen mit", f"Der Dialog konnte nicht geöffnet werden:\n{ex}")

    def _reveal_media(self, path):
        err = _reveal_in_explorer(path)
        if err:
            self._error("Speicherort öffnen", err)

    def _wallpaper_media(self, path):
        err = _set_wallpaper(path, self.get_rotation(path))
        if err:
            self._error("Desktophintergrund", err)

    def _copy_media(self, path):
        err = _copy_file_to_clipboard(self.root, path)
        if err:
            self._error("Kopieren", f"Die Datei konnte nicht kopiert werden:\n{err}")

    # ── Drehen (nur Ansicht – die Originaldatei bleibt unverändert) ──
    @staticmethod
    def _rkey(path):
        return os.path.normcase(os.path.normpath(path))

    def get_rotation(self, path):
        return self._rot.get(self._rkey(path), 0)

    def _schedule_save(self, delay=800):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(delay, lambda: save_config(self.cfg))

    def _rotate_media(self, path, delta, host=None):
        if is_video(path):
            return
        key = self._rkey(path)
        new = (self._rot.get(key, 0) + delta) % 360
        if new:
            self._rot[key] = new
        else:
            self._rot.pop(key, None)
        self.cfg["rotations"] = dict(self._rot)
        self._schedule_save()
        self._thumbs.pop(path, None)
        self._failed.discard(path)
        idx = self._idx_of.get(path)
        if idx in self._drawn:
            self._remove_cell(idx)
        self._draw_visible()
        if isinstance(host, ImageViewer) and host.paths[host.index] == path:
            host.apply_rotation(delta)

    # ── Löschen (Papierkorb) ─────────────────
    def _delete_media(self, path, host=None):
        parent = host.win if host is not None else self.root
        if self.read_only:
            messagebox.showinfo("Schreibgeschützt", "Das Fotoalbum läuft im schreibgeschützten Modus – "
                                "es können keine Dateien gelöscht werden.", parent=parent)
            return False
        if is_network_path(path):                        # im Netzwerk gibt es keinen Papierkorb
            if not messagebox.askyesno(
                    "Netzwerkordner – endgültig löschen",
                    "Diese Datei liegt in einem Netzwerkordner. Dort gibt es keinen Papierkorb: "
                    "Sie wird ENDGÜLTIG gelöscht und lässt sich nicht wiederherstellen.\n\n"
                    + os.path.basename(path) + "\n\nTrotzdem löschen?",
                    icon="warning", default="no", parent=parent):
                return False
        elif not messagebox.askyesno(
                "Datei löschen", "Möchten Sie diese Datei wirklich in den Papierkorb verschieben?\n\n"
                + os.path.basename(path), icon="warning", parent=parent):
            return False
        is_player = isinstance(host, VideoPlayer)
        if is_player:
            host._shutdown()                         # Datei freigeben (Windows sperrt sonst)
            self._viewer = None
        err = _trash_file(path)
        if err:
            self._error("Löschen fehlgeschlagen", f"{os.path.basename(path)} konnte nicht gelöscht werden:\n{err}")
            if is_player:
                self._show_media(host.paths, host.index)
            return False
        self._remove_media(path)
        if host is None:
            return True
        if is_player:
            paths = [p for p in host.paths if p != path]
            if paths:
                self._show_media(paths, min(host.index, len(paths) - 1))
            else:
                self._viewer_closed(None)
        else:
            host.remove_current(path)
        return True

    def _remove_media(self, path):
        """Datei aus Raster, Jahres-Leiste und Zählern entfernen (nach dem Löschen)."""
        idx = self._idx_of.get(path)
        if idx is None:
            return
        top = self._top_index()
        if top is not None and top > idx:
            top -= 1
        self.images.pop(idx)
        self._layout_n = -1
        idx_of = self._idx_of
        del idx_of[path]
        for i in range(idx, len(self.images)):          # nur die nachfolgenden Indizes verschieben
            idx_of[self.images[i][0]] = i
        self._years, self._year_first = group_years(self.images)
        if is_video(path):
            self._n_videos = max(0, self._n_videos - 1)
        key = os.path.normcase(path)
        self._deleted_keys.add(key)
        self._deleted_paths.add(path)
        fk = fav_key(path)
        if self._fav.pop(fk, None) is not None:                 # gelöschte Datei ist kein Favorit mehr
            self._fav_live.pop(fk, None)
            self._save_favorites_soon()
        if self.cache is not None:
            self.cache.delete_files([key])
        if self._hidden_n and self.cfg.get("hide_dups") and not self._closing:
            self.root.after(600, self._after_delete_dups)   # war es die behaltene Datei, rückt ein ausgeblendetes Doppelt nach
        norm = os.path.normcase(path)
        for folder in self.cfg["folders"]:
            key = self._norm(folder)
            if key in self._folder_counts and norm.startswith(key + os.sep):
                self._folder_counts[key] = max(0, self._folder_counts[key] - 1)
        self._thumbs.pop(path, None)
        self._vdur.pop(path, None)
        self._failed.discard(path)
        self._pending.discard(path)
        if self._rot.pop(self._rkey(path), None) is not None:
            self.cfg["rotations"] = dict(self._rot)
            self._schedule_save()
        if self.selected_path == path:
            self.selected_path = None
            self.info_btn.configure(state=tk.DISABLED)
        if self._info_alive() and self._info_path == path:
            self._info_frame.destroy()
        self._clear_drawn()
        self._rebuild_sidebar()
        if self.images:
            self.slide_btn.configure(state=tk.NORMAL if self._n_videos < len(self.images) else tk.DISABLED)
            self._relayout(keep_anchor=True, anchor_idx=top)
        else:
            self._empty_text = "📷\n\nKeine Bilder oder Videos mehr vorhanden."
            self.count_lbl.configure(text="0 Dateien")
            self.slide_btn.configure(state=tk.DISABLED)
            self._relayout(keep_anchor=False)

    # ── Info-Fenster ─────────────────────────
    def _toggle_info(self):
        if self.selected_path:
            self._show_info(self.selected_path)

    def _info_alive(self):
        return self._info_frame is not None and bool(self._info_frame.winfo_exists())

    def _refresh_info(self, path):
        """Ist das Info-Fenster offen, zeigt es danach die Infos des neuen Bildes."""
        if self._info_alive():
            self._info_path = path
            self._fill_info(path)

    def _show_info(self, path, keep_on_top=False):
        self._info_path = path
        if not self._info_alive():
            self._build_info_window()
        self._fill_info(path)
        win = self._info_frame
        win.deiconify()
        win.lift()
        if self._info_top_job is not None:
            win.after_cancel(self._info_top_job)
            self._info_top_job = None
        win.attributes("-topmost", True)
        if not keep_on_top:                       # nur kurz in den Vordergrund holen
            def release_topmost():
                self._info_top_job = None
                try:
                    win.attributes("-topmost", False)
                except tk.TclError:
                    pass
            self._info_top_job = win.after(3000, release_topmost)

    def _build_info_window(self):
        px = self.px
        win = tk.Toplevel(self.root)
        self._info_frame = win
        win.title("Informationen")
        w, h = px(500), px(640)
        sw = self.root.winfo_screenwidth()
        win.geometry(f"{w}x{h}+{max(0, sw - w - px(40))}+{px(70)}")
        win.configure(bg=self._c("info_bg"))
        win.resizable(True, True)

        tk.Label(win, text="ℹ️  Informationen", font=("Segoe UI", 13, "bold"),
                 fg=self._c("info_fg"), bg=self._c("info_bg")
                 ).pack(fill=tk.X, padx=px(14), pady=(px(12), px(6)))

        frame = tk.Frame(win, bg=self._c("info_bg"))
        frame.pack(fill=tk.BOTH, expand=True, padx=px(8), pady=px(4))
        txt = tk.Text(frame, wrap="word", font=("Consolas", 10), bg=self._c("info_bg"),
                      fg=self._c("info_fg"), insertbackground=self._c("fg"),
                      relief=tk.FLAT, padx=px(8), pady=px(8))
        scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=txt.yview)
        txt.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        txt.tag_config("label", font=("Segoe UI", 10, "bold"), foreground=self._c("fg"))
        txt.tag_config("value", font=("Consolas", 10), foreground=self._c("info_fg"))
        txt.tag_config("sep", foreground=self._c("border"))
        self._info_txt = txt

        tk.Button(win, text="Schließen", font=("Segoe UI", 10), command=win.destroy,
                  bg=self._c("button_bg"), fg=self._c("button_fg"),
                  activebackground=self._c("hover"), activeforeground=self._c("button_fg"),
                  relief=tk.FLAT, bd=0, padx=px(16), pady=px(6)).pack(pady=px(10))

        win.bind("<Escape>", lambda e: win.destroy())

        def on_destroy(e):
            if e.widget is win:
                self._info_panel_visible = False
        win.bind("<Destroy>", on_destroy)
        self._info_panel_visible = True

    def _fill_info(self, path):
        txt = self._info_txt
        self._info_frame.title(f"Informationen – {os.path.basename(path)}")
        txt.configure(state=tk.NORMAL)
        txt.delete("1.0", tk.END)
        for key, val in get_image_info(path).items():
            if val:
                txt.insert(tk.END, f"{key}:  ", "label")
                txt.insert(tk.END, f"{val}\n", "value")
                txt.insert(tk.END, "─" * 48 + "\n", "sep")
        txt.configure(state=tk.DISABLED)
        txt.yview_moveto(0)

    # ── Theme umschalten ─────────────────────
    def _toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.cfg["theme"] = self.theme
        save_config(self.cfg)
        self._apply_theme()
        self._rebuild_sidebar()
        self._clear_drawn()
        self._apply_backgrounds()
        if self.images:
            self._draw_visible()
        else:
            self._draw_empty_canvas()
        self._redraw_timeline()

    # ── Schließen ────────────────────────────
    def _on_close(self):
        self._closing = True
        self._close_menu()
        self._tl_tip_hide()
        if self._viewer is not None:
            try:
                self._viewer._shutdown()
            except Exception:
                pass
        self._gen += 1
        self._thumb_gen += 1
        try:
            if self.root.state() == "normal":
                self.cfg["window_width"] = int(self.root.winfo_width() / self.ui_scale)
                self.cfg["window_height"] = int(self.root.winfo_height() / self.ui_scale)
        except tk.TclError:
            pass
        self.cfg["thumb_size"] = self.thumb_size
        save_config(self.cfg)
        if self._fav_save_job is not None:
            self._save_favorites_now()
        self._close_toast()
        try:
            self._pool.shutdown(wait=False, cancel_futures=True)
        except TypeError:                      # Python < 3.9
            self._pool.shutdown(wait=False)
        if self.cache is not None:
            self.cache.close()
        self.root.destroy()


# ──────────────────────────────────────────────
#  START
# ──────────────────────────────────────────────
APP_ID = "Robert.Fotoalbum"


def set_app_id():
    """Windows: eigene Programm-Kennung, damit die Taskleiste das Fotoalbum-Logo zeigt (nicht das von python.exe)."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


# ──────────────────────────────────────────────
#  WINDOWS-SHELL: Startmenü-Eintrag und „Anheften“-Eigenschaften
#  Mit eigener Programm-Kennung (APP_ID) findet Windows das Programm nur, wenn
#   · im Startmenü eine Verknüpfung mit derselben Kennung liegt (→ Kachel/„An Start anheften“, richtiges Symbol), und
#   · das Fenster Neustart-Befehl und Symbol mitteilt (→ ein angeheftetes Taskleisten-Symbol behält sein Logo).
#  Ohne beides fällt das angeheftete Symbol nach dem Schließen auf ein altes/Standard-Symbol zurück.
# ──────────────────────────────────────────────
_PKEY_APPUSERMODEL = "9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"
_PID_RELAUNCH_COMMAND, _PID_RELAUNCH_ICON, _PID_RELAUNCH_NAME, _PID_APP_ID = 2, 3, 4, 5
_CLSID_SHELLLINK = "00021401-0000-0000-C000-000000000046"
_IID_ISHELLLINKW = "000214F9-0000-0000-C000-000000000046"
_IID_IPERSISTFILE = "0000010B-0000-0000-C000-000000000046"
_IID_IPROPERTYSTORE = "886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"
_VT_LPWSTR = 31


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16),
                ("Data4", ctypes.c_ubyte * 8)]


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_uint32)]


class _PROPVARIANT(ctypes.Structure):               # 16 Byte (32 Bit) bzw. 24 Byte (64 Bit), wie in Windows
    _fields_ = [("vt", ctypes.c_uint16), ("r1", ctypes.c_uint16), ("r2", ctypes.c_uint16),
                ("r3", ctypes.c_uint16), ("ptr", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


def _guid(text):
    import uuid
    u = uuid.UUID(text)
    return _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))


_FUNCTYPE = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)


class _ComObj:
    """Dünner Wrapper um einen COM-Zeiger: Methoden werden über ihre Nummer in der Vtable aufgerufen."""

    def __init__(self, ptr):
        self.ptr = ptr                                    # ctypes.c_void_p

    def _fn(self, index, restype, argtypes):
        vt = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.c_void_p))[0]
        addr = ctypes.cast(vt, ctypes.POINTER(ctypes.c_void_p))[index]
        return _FUNCTYPE(restype, ctypes.c_void_p, *argtypes)(addr)

    def call(self, index, argtypes=(), *args):
        hr = self._fn(index, ctypes.c_long, argtypes)(self.ptr, *args)
        if hr < 0:
            raise OSError(f"COM-Aufruf {index} fehlgeschlagen (0x{hr & 0xFFFFFFFF:08X})")

    def query(self, iid_text):
        out, iid = ctypes.c_void_p(), _guid(iid_text)
        self.call(0, (ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)), ctypes.byref(iid), ctypes.byref(out))
        return _ComObj(out)

    def release(self):
        try:
            self._fn(2, ctypes.c_ulong, ())(self.ptr)
        except Exception:
            pass


class _WinApi:
    """Die wenigen Windows-Funktionen, die gebraucht werden (austauschbar für Tests)."""

    def __init__(self):
        self.ole32 = ctypes.WinDLL("ole32")
        self.shell32 = ctypes.WinDLL("shell32")
        self.ole32.CoTaskMemAlloc.restype = ctypes.c_void_p
        self.ole32.CoTaskMemAlloc.argtypes = [ctypes.c_size_t]

    def co_init(self):
        return self.ole32.CoInitializeEx(None, 2) >= 0       # nur dann später CoUninitialize

    def co_uninit(self):
        self.ole32.CoUninitialize()

    def create_instance(self, clsid_text, iid_text):
        out, clsid, iid = ctypes.c_void_p(), _guid(clsid_text), _guid(iid_text)
        hr = self.ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(out))
        if hr < 0:
            raise OSError(f"CoCreateInstance fehlgeschlagen (0x{hr & 0xFFFFFFFF:08X})")
        return _ComObj(out)

    def alloc_string(self, text):
        buf = ctypes.create_unicode_buffer(text)
        mem = self.ole32.CoTaskMemAlloc(ctypes.sizeof(buf))
        ctypes.memmove(mem, buf, ctypes.sizeof(buf))
        return mem

    def clear(self, pv):
        self.ole32.PropVariantClear(ctypes.byref(pv))

    def window_store(self, hwnd):
        out, iid = ctypes.c_void_p(), _guid(_IID_IPROPERTYSTORE)
        hr = self.shell32.SHGetPropertyStoreForWindow(ctypes.c_void_p(hwnd), ctypes.byref(iid), ctypes.byref(out))
        if hr < 0:
            raise OSError(f"SHGetPropertyStoreForWindow fehlgeschlagen (0x{hr & 0xFFFFFFFF:08X})")
        return _ComObj(out)


def _set_string_property(api, store, pid, text):
    key = _PROPERTYKEY(_guid(_PKEY_APPUSERMODEL), pid)
    pv = _PROPVARIANT()
    pv.vt, pv.ptr = _VT_LPWSTR, api.alloc_string(text)
    try:
        store.call(6, (ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT)),   # IPropertyStore::SetValue
                   ctypes.byref(key), ctypes.byref(pv))
    finally:
        api.clear(pv)


def create_shell_link(lnk_path, target, icon, workdir, description, app_id, api=None):
    """Verknüpfung (.lnk) mit Ziel, Symbol und Programm-Kennung anlegen bzw. überschreiben."""
    api = api or _WinApi()
    inited = api.co_init()
    try:
        os.makedirs(os.path.dirname(lnk_path), exist_ok=True)
        link = api.create_instance(_CLSID_SHELLLINK, _IID_ISHELLLINKW)
        try:
            w = ctypes.c_wchar_p
            link.call(20, (w,), target)                                   # SetPath
            link.call(9, (w,), workdir)                                   # SetWorkingDirectory
            link.call(7, (w,), description)                               # SetDescription
            link.call(17, (w, ctypes.c_int), icon, 0)                     # SetIconLocation
            store = link.query(_IID_IPROPERTYSTORE)
            try:
                _set_string_property(api, store, _PID_APP_ID, app_id)
                store.call(7)                                             # Commit
            finally:
                store.release()
            pf = link.query(_IID_IPERSISTFILE)
            try:
                pf.call(6, (w, ctypes.c_int), lnk_path, 1)                # IPersistFile::Save(Pfad, TRUE)
            finally:
                pf.release()
        finally:
            link.release()
    finally:
        if inited:
            api.co_uninit()


def set_window_shell_properties(hwnd, app_id, relaunch_cmd, icon_resource, display_name, api=None):
    """Dem Fenster Kennung, Neustart-Befehl und Symbol mitgeben: Windows legt damit beim Anheften an die
    Taskleiste eine Verknüpfung mit dem richtigen Logo an (unabhängig vom Symbol in der .exe)."""
    api = api or _WinApi()
    inited = api.co_init()
    try:
        store = api.window_store(hwnd)
        try:
            _set_string_property(api, store, _PID_APP_ID, app_id)
            _set_string_property(api, store, _PID_RELAUNCH_COMMAND, relaunch_cmd)
            _set_string_property(api, store, _PID_RELAUNCH_ICON, icon_resource)
            _set_string_property(api, store, _PID_RELAUNCH_NAME, display_name)
            store.call(7)                                                 # Commit
        finally:
            store.release()
    finally:
        if inited:
            api.co_uninit()


def shell_icon_path():
    """Symbol für Startmenü und angeheftete Taskleisten-Symbole: die .ico direkt neben der .exe (bleibt beim
    Verschieben des Ordners gültig und liegt nicht im Unterordner der Bibliotheken), sonst die eingebettete."""
    p = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), APP_NAME + ".ico")
    if os.path.isfile(p):
        return p
    return app_icon_path() or os.path.abspath(sys.executable)


def start_menu_link_path():
    base = os.environ.get("APPDATA") or os.path.join(str(Path.home()), "AppData", "Roaming")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs", APP_NAME + ".lnk")


_log_lock = threading.Lock()
_crash_file = None


def log_error(text):
    """Meldung mit Zeitstempel ins Fehlerprotokoll schreiben (nie selbst einen Fehler auslösen)."""
    try:
        with _log_lock:
            try:
                if os.path.getsize(ERROR_LOG) > 512 * 1024:          # nicht endlos wachsen lassen
                    os.replace(ERROR_LOG, ERROR_LOG + ".alt")
            except OSError:
                pass
            with open(ERROR_LOG, "a", encoding="utf-8", errors="replace") as f:
                f.write(f"\n[{datetime.now():%d.%m.%Y %H:%M:%S}] {text.rstrip()}\n")
    except Exception:
        pass


def install_error_log(root):
    """Unbehandelte Fehler (Hauptthread, Hintergrund-Threads, Tk-Ereignisse) und harte Abstürze
    (Speicherzugriffsfehler in FFmpeg/Pillow/Tk) landen in ~/.fotoalbum_fehler.log – die .exe läuft ohne
    Konsole, sonst ginge jede Meldung verloren."""
    global _crash_file
    import traceback
    sys.excepthook = lambda et, ev, tb: log_error("Fehler:\n" + "".join(traceback.format_exception(et, ev, tb)))
    threading.excepthook = lambda a: log_error(
        f"Fehler im Thread {getattr(a.thread, 'name', '?')}:\n"
        + "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    root.report_callback_exception = lambda et, ev, tb: log_error(
        "Fehler in einer Bedienaktion:\n" + "".join(traceback.format_exception(et, ev, tb)))
    try:
        import faulthandler
        _crash_file = open(ERROR_LOG + ".absturz", "a", encoding="utf-8", errors="replace")
        _crash_file.write(f"\n--- Start {datetime.now():%d.%m.%Y %H:%M:%S} ---\n")
        _crash_file.flush()
        faulthandler.enable(file=_crash_file, all_threads=True)
    except Exception:
        pass


def main():
    enable_dpi_awareness()      # unbedingt VOR tk.Tk()! (scharfe Darstellung auf 4K)
    set_app_id()
    root = tk.Tk()
    install_error_log(root)
    apply_app_icon(root)
    FotoAlbumApp(root)
    root.mainloop()
    # Alles ist gespeichert. Sofort beenden – hängende Netzwerk-Zugriffe eines Hintergrund-Threads
    # (z. B. offline gegangene Freigabe) dürfen den Prozess nicht unsichtbar am Leben halten.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:
            pass
    os._exit(0)


if __name__ == "__main__":
    main()
