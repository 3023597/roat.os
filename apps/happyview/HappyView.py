#!/usr/bin/env python3
"""
HappyView – privater Bild- und Videobetrachter mit PIN-Sperre und Playlisten (Tkinter + Pillow)
Autor: Für Robert  ·  basiert auf dem Fotoalbum

PIN-Sperre
  Erster Start ................... PIN festlegen (6–12 Ziffern, keine einfachen Folgen wie 123456/111111)
  Jeder Start .................... erst nach der richtigen PIN erscheint die Übersicht
  Alle 3 Monate (beim Start) ..... „PIN ändern“ oder „Beibehalten bis …“ (nächste Erinnerung in 3 Monaten)
  Fehlversuche ................... ab dem 3. Fehlversuch Wartezeit (30 s, 1 min, 2 min … höchstens 15 min),
                                   gilt auch nach einem Neustart
  Strg+L ......................... sofort sperren (schließt auch Vollbild und Player)
  „⚙ Extras ▾“ (oben) ........... Jetzt sperren, PIN ändern, automatisch sperren nach x Minuten ohne Eingabe
                                   (Standard 10 min; nicht während Video oder Diashow), beim Minimieren sperren
  Gespeichert in ~/.happyview_pin.json – nie die PIN selbst: scrypt-Ableitung, HMAC-Prüfsumme und der damit
  verpackte (AES-256-GCM) Datenschlüssel. Ältere PIN-Dateien werden beim nächsten Entsperren umgestellt.
  PIN vergessen? Programm schließen und ~/.happyview_pin.json löschen – beim nächsten Start wird eine neue
  PIN festgelegt. Ordner, Favoriten, Playlisten und Schlagwörter bleiben erhalten; der verschlüsselte
  Zwischenspeicher wird dann neu aufgebaut (sein alter Inhalt ist ohne die alte PIN nicht mehr lesbar).

Verschlüsselter Zwischenspeicher  (%LOCALAPPDATA%/HappyView/cache.db)
  Vorschaubilder und Dateiindex (Pfad, Datum, Größe, Aufnahmejahr) liegen nur AES-256-GCM-verschlüsselt darin,
  Dateien werden über BLAKE2-Kennungen gefunden – kein Datei- oder Ordnername im Klartext. Der Schlüssel
  existiert nur im Arbeitsspeicher, nachdem die richtige PIN eingegeben wurde. Ein alter, unverschlüsselter
  Zwischenspeicher wird beim ersten Start vollständig gelöscht. Benötigt das Paket „cryptography“ – fehlt
  es, speichert HappyView gar keine Vorschaubilder (lieber langsamer als im Klartext).
  Die Stärke hängt an der PIN: jede zusätzliche Ziffer macht Durchprobieren 10× aufwendiger.

Playlisten (linke Spalte, unter den Ordnern)
  „+ Neue Playlist …“ ............ Playlist anlegen (auch Strg+N)
  Drag & Drop .................... Bild/Video aus der Übersicht auf eine Playlist ziehen = Pfad wird eingetragen
                                   (die Datei selbst bleibt, wo sie ist); auf „+ Neue Playlist“ ziehen = neue
                                   Playlist damit anlegen; Esc bricht das Ziehen ab
  Mehrfachauswahl ................ Strg+Klick einzeln, Umschalt+Klick Bereich, Strg+A alles, Esc aufheben –
                                   gezogen bzw. per Rechtsklick hinzugefügt werden dann alle markierten Dateien
  Klick auf eine Playlist ........ zeigt nur ihre Einträge (in eigener Reihenfolge); nochmal klicken = alles
  In der Playlist-Ansicht ........ Einträge per Drag & Drop umsortieren; Entf entfernt nur den Eintrag
                                   (nie die Datei); Diashow spielt die Playlist in ihrer Reihenfolge
  Rechtsklick auf Bild ........... „Zu Playlist hinzufügen ▸“ (auch im Vollbild und im Player)
  Rechtsklick auf Playlist ....... Öffnen, Diashow, Umbenennen, Nach oben/unten, fehlende Dateien entfernen, Löschen
  Gespeichert in ~/.happyview_playlists.json (nur Pfade). Wird eine Datei in HappyView gelöscht,
  verschwindet sie auch aus allen Playlisten.

Schlagwörter
  T ............................. Schlagwörter der markierten Datei(en) eingeben (auch im Vollbild und im Player);
                                  mehrere mit Komma trennen
  Rechtsklick → „Schlagwörter ▸“ . vorhandene Schlagwörter per Haken setzen/entfernen
  Ziehen ........................ Dateien auf ein Schlagwort in der linken Spalte ziehen = Schlagwort vergeben
  Klick auf ein Schlagwort ...... nur Dateien mit diesem Schlagwort; Entf entfernt dort nur das Schlagwort
  Rechtsklick auf Schlagwort .... Umbenennen/Zusammenführen, überall entfernen, Diashow
  Gespeichert in ~/.happyview_tags.json (nur Pfade); Infos-Fenster zeigt die Schlagwörter einer Datei.

Suche (Feld oben links, Strg+F)
  Sucht in Dateinamen, Ordnernamen und Schlagwörtern; alle Begriffe müssen passen.
  #strand = nur Schlagwörter (Wortanfang), "Sammlung B" = genaue Wortfolge, Esc = Suche leeren.
  Wirkt in jeder Ansicht (alles, Favoriten, Playlist, Schlagwort).

Automatische Sicherung  (%APPDATA%/HappyView/Sicherungen, im Menü „Extras“ änderbar – z. B. Netzlaufwerk)
  Playlisten, Favoriten, Schlagwörter und Einstellungen als ZIP: täglich und beim Beenden, aber nur bei
  Änderungen; die neuesten 30 bleiben. „Extras → Sicherung wiederherstellen“ (vorher wird der jetzige Stand
  gesichert). Ist beim Start eine Datei beschädigt, bietet HappyView die Wiederherstellung an.
  Die PIN wird nicht mitgesichert.

Bedienung
  Klick auf ein Bild ............ Vollbild-Ansicht (wird weich eingeblendet)
      ← / →  (oder Leertaste / Rück)  = vorheriges / nächstes Bild
      Mausrad = Zoom, Ziehen = Verschieben, Esc oder Doppelklick = Schließen
  Rechtsklick auf Bild/Video .... Kontextmenü
  Buttonleiste unter dem Bild ... Zoom, Anpassen, Zurück, Diashow, Weiter, Drehen, Papierkorb, rotes X = Schließen
  F5 ............................ Diashow mit weicher Überblendung (Rechtsklick → „Weiche Überblendung“ an/aus;
                                  Klick = nächstes Bild, Leertaste = Pause, +/− = Anzeigedauer)
  Klick auf ein Video (▶) ....... Videoplayer
      Leertaste = Pause/Weiter, ← / → = 5 s springen (Umschalt: 30 s)
      Mausrad = 5 s vor/zurück (mehrere Rasten = ein Sprung)
      ↑ / ↓ oder Strg+Mausrad (oder Mausrad über dem Lautstärkeregler) = Lautstärke
      M = Ton aus, F / Doppelklick = Vollbild
      Bild↑ / Bild↓ = vorheriges / nächstes Medium, I = Infos, Esc = Schließen
      Strg+D = Statistik (Ausgabeart, Bildrate, Zeichenzeit)
  Mausrad ....................... Raster scrollen
  Strg + Mausrad ................ Vorschaugröße ändern (oder Regler oben)
  Jahres-Leiste (rechts) ........ Klick = zum Jahr springen, Ziehen = scrollen
  Bild↑ / Bild↓ / Pos1 / Ende ... Raster blättern
  Strg+R ........................ Ordner neu einlesen (Rechtsklick auf „Aktualisieren“: Zwischenspeicher leeren)
  Theme-Knopf oben rechts ....... „Rouge“ (Schwarz → Bordeaux) ↔ „Noir“ (fast schwarz, rote Akzente)

Zuletzt verwendet / Häufig geschaut (linke Spalte, unter Favoriten)
  Je 30 Dateien: zuletzt geöffnet (neueste zuerst) bzw. am häufigsten geöffnet. Gezählt wird das Öffnen im
  Vollbild/Player und das Weiterblättern – nicht jedes Bild einer automatisch laufenden Diashow.
  Entf bzw. Rechtsklick entfernt einen Eintrag aus dem Verlauf (nie die Datei); Rechtsklick auf die Zeile
  oder „Extras“: Verlauf leeren, Verlauf aufzeichnen ein/aus. Gespeichert in ~/.happyview_history.json.

Videowiedergabe
  Hardware-Dekodierung über die Grafikkarte (d3d11va/CUDA/DXVA2, ab HD und für H.264, HEVC, VP9, AV1 …):
  wird beim Öffnen getestet, sonst automatisch per Software auf allen CPU-Kernen; streikt der Hardware-
  Dekoder mitten im Video, geht es an derselben Stelle per Software weiter. Abschaltbar unter „Extras“.
  Ausgabe direkt per GDI: auf 4K-Bildschirmen volle Auflösung 1:1 (nur wenn der Rechner nicht mitkommt,
  wird vorübergehend kleiner gerechnet). Skalierung: bikubisch beim Vergrößern, AREA beim Verkleinern.
  Strg+D im Player zeigt Dekoder, Auflösung, Bildrate und verworfene Bilder.

Favoriten
  H ............................. Bild/Video als Favorit markieren bzw. entfernen (im Vollbild, in der Diashow, im Player)
  „♥ Favoriten“ (oben links) .... zeigt nur die Favoriten; nochmal klicken (oder einen Ordner wählen) = alles
  Gespeichert in ~/.happyview_favorites.json.

Aufnahmejahr, Abgleich beim Start, Reihenfolge – wie im Fotoalbum.

Windows
  Als .exe legt das Programm einen Startmenü-Eintrag „HappyView“ an. Fehler landen in ~/.happyview_fehler.log.
  Das Logo HappyView.ico neben das Programm legen (bzw. beim Bauen mit einpacken).

Offline & Sicherheit
  Das Programm arbeitet vollständig offline (alle Netzwerkfunktionen von Python sind gesperrt).
  Netzlaufwerke (UNC-Freigaben, verbundene Laufwerke) funktionieren trotzdem – das erledigt Windows.
  Start mit  --readonly  (oder "read_only": true in der Konfiguration) = Löschen ist gesperrt.
  Zwischenspeicher (Index + Vorschaubilder): %LOCALAPPDATA%/HappyView/cache.db – nur lokal, jederzeit löschbar.
"""

import calendar
import ctypes
import hashlib
import hmac
import json
import math
import os
import queue
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import zipfile
from array import array
from bisect import bisect_right
from collections import OrderedDict, deque
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, wait as _fwait, FIRST_COMPLETED
from io import BytesIO
from operator import itemgetter
from datetime import date, datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont
from PIL import Image, ImageTk, ImageOps, ImageChops, ImageDraw, ExifTags, UnidentifiedImageError

# ──────────────────────────────────────────────
#  OFFLINE-BETRIEB
#  HappyView braucht kein Internet und baut nie eine Verbindung auf. Zusätzlich wird jede
#  Socket-Funktion von Python gesperrt: Selbst wenn in einer Bibliothek eine Schwachstelle
#  stecken sollte, kann dieser Prozess nichts senden und nichts nachladen.
#  Netzwerkordner (\\Server\Freigabe) funktionieren trotzdem – sie stellt Windows wie ein
#  normales Laufwerk bereit, das geht nicht über Python-Sockets.
# ──────────────────────────────────────────────
import socket as _socket


class NetworkBlocked(PermissionError):
    """Wird ausgelöst, sobald irgendein Code versucht, das Netzwerk zu benutzen."""


def _net_blocked(*_args, **_kwargs):
    raise NetworkBlocked("Netzwerkzugriff ist gesperrt – HappyView arbeitet ausschließlich offline.")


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


def av_open_raw(path, hwaccel=None):
    if hwaccel is not None:
        return av.open(path, options=_AV_OPTIONS, hwaccel=hwaccel)
    return av.open(path, options=_AV_OPTIONS)


# ──────────────────────────────────────────────
#  HARDWARE-DEKODIERUNG (Grafikkarte) – wie bei VLC
#  Nur für HD/4K und Codecs, die Grafikkarten können. Vor dem Abspielen wird ein Bild testweise
#  dekodiert und umgerechnet; klappt das nicht, wird für diese Codec/Geräte-Kombination in dieser
#  Sitzung nur noch per Software dekodiert. Bilder werden automatisch in den Arbeitsspeicher geholt.
# ──────────────────────────────────────────────
_HW_PREF = ("d3d11va", "cuda", "dxva2", "qsv", "videotoolbox", "vaapi")
_HW_CODECS = {"h264", "hevc", "vp9", "av1", "mpeg2video", "vc1", "wmv3"}
_HW_FAILED = set()                  # (Gerät, Codec), die in dieser Sitzung nicht funktioniert haben
_HW_MIN_PIXELS = 1280 * 700         # SD dekodiert die CPU nebenbei – Hardware lohnt erst ab HD


def hw_devices():
    try:
        from av.codec.hwaccel import hwdevices_available
        avail = set(hwdevices_available())
    except Exception:
        return []
    return [d for d in _HW_PREF if d in avail]


def open_hw_container(path, codec, width, height):
    """→ (Container mit Hardware-Dekodierung, Gerätename) oder (None, "")."""
    if codec not in _HW_CODECS or width * height < _HW_MIN_PIXELS:
        return None, ""
    try:
        from av.codec.hwaccel import HWAccel
    except Exception:
        return None, ""
    for dev in hw_devices():
        if (dev, codec) in _HW_FAILED:
            continue
        probe = None
        try:
            probe = av_open_raw(path, HWAccel(dev, allow_software_fallback=False))
            vs = probe.streams.video[0]
            ok = False
            for fr in probe.decode(vs):                       # erstes Bild: dekodieren, herunterladen, umrechnen
                fr.reformat(width=64, height=36, format="bgra")
                ok = bool(getattr(vs.codec_context, "is_hwaccel", True))
                break
        except Exception:
            ok = False
        finally:
            if probe is not None:
                try:
                    probe.close()
                except Exception:
                    pass
        if not ok:
            _HW_FAILED.add((dev, codec))
            continue
        try:
            return av_open_raw(path, HWAccel(dev, allow_software_fallback=True)), dev
        except Exception:
            _HW_FAILED.add((dev, codec))
    return None, ""


def _interp(name):
    try:
        from av.video.reformatter import Interpolation
        return getattr(Interpolation, name)
    except Exception:
        return None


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


# Verschlüsselung des Zwischenspeichers (Paket „cryptography“, rein lokal). Fehlt es, legt HappyView gar keinen
# Zwischenspeicher an – lieber langsamer als Vorschaubilder im Klartext auf der Platte.
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except Exception:
    AESGCM = None

# Videos: PyAV (FFmpeg) und sounddevice sind optional – ohne sie öffnen sich Videos im Standard-Player.
try:
    import av
    # WICHTIG: keine Python-Protokollierung aus FFmpeg. Mit set_level(FATAL) ruft FFmpeg aus seinen
    # Dekodier-Threads Python auf; beim Schließen eines Videos wartet der Hauptthread (mit Python-Sperre)
    # auf genau diese Threads → Programm hängt (vor allem bei HEVC/4K). None = FFmpeg-Meldungen still verwerfen.
    try:
        av.logging.set_level(None)
    except Exception:
        try:
            av.logging.restore_default_callback()
        except Exception:
            pass
    try:
        av.logging.set_libav_level(av.logging.PANIC)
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
APP_NAME = "HappyView"
CONFIG_FILE = os.path.join(str(Path.home()), ".happyview_config.json")
ERROR_LOG = os.path.join(str(Path.home()), ".happyview_fehler.log")          # Fehler-/Absturzprotokoll
FAV_FILE = os.path.join(str(Path.home()), ".happyview_favorites.json")     # Favoriten (getrennt vom löschbaren Zwischenspeicher)
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.tif', '.webp', '.ico'}
VIDEO_EXTS = {'.mp4', '.m4v', '.mov', '.avi', '.mkv', '.wmv', '.mpg', '.mpeg', '.mpe', '.webm',
              '.flv', '.3gp', '.3g2', '.mts', '.m2ts', '.vob', '.ogv', '.asf', '.divx'}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS
MIN_THUMB, MAX_THUMB = 60, 480            # Vorschaugröße (logische Pixel bei 96 DPI)

Image.MAX_IMAGE_PIXELS = 400_000_000      # große Panoramen nicht als "Bombe" abweisen

PIN_FILE = os.path.join(str(Path.home()), ".happyview_pin.json")          # PIN (nur als Hash) + Erinnerungstermin
PLAYLIST_FILE = os.path.join(str(Path.home()), ".happyview_playlists.json")  # Playlisten (nur Pfade, keine Dateien)
TAG_FILE = os.path.join(str(Path.home()), ".happyview_tags.json")            # Schlagwörter (nur Pfade)
HISTORY_FILE = os.path.join(str(Path.home()), ".happyview_history.json")     # Verlauf (zuletzt / häufig geöffnet)
CORRUPT_FILES = set()           # beim Laden beschädigt vorgefundene Dateien (→ Wiederherstellung anbieten)

THEMES = {
    # „Rouge“: tiefes Schwarz, das diagonal in Bordeaux übergeht, mit sanftem Lichtschein und dunklen Ecken
    "rouge": {
        "grad1":         "#0b0406",
        "grad2":         "#4c0f1d",
        "glow":          "#8a1830",
        "vignette":      0.50,
        "bg":            "#140a0d",
        "bg_secondary":  "#1a0c10",
        "bg_tertiary":   "#2a1218",
        "fg":            "#f3e6e8",
        "fg_secondary":  "#b89aa1",
        "accent":        "#d7263d",
        "accent_hover":  "#ff4d5e",
        "selection":     "#7a1426",
        "border":        "#4a2229",
        "hover":         "#3a1820",
        "info_bg":       "#1a0c10",
        "info_fg":       "#efdfe2",
        "sidebar_bg":    "#170a0e",
        "timeline_bg":   "#170a0e",
        "scrollbar_bg":  "#4a1e27",
        "scrollbar_tr":  "#7a2a38",
        "tooltip_bg":    "#3a1820",
        "tooltip_fg":    "#ffffff",
        "button_bg":     "#3a141c",
        "button_fg":     "#f3e6e8",
        "canvas_bg":     "#160a0d",
    },
    # „Noir“: fast schwarz, Rot nur als Glut in der Ecke und in den Akzenten
    "noir": {
        "grad1":         "#040303",
        "grad2":         "#1f080d",
        "glow":          "#4a0c18",
        "vignette":      0.60,
        "bg":            "#0d0b0c",
        "bg_secondary":  "#121011",
        "bg_tertiary":   "#1e1a1b",
        "fg":            "#ece6e7",
        "fg_secondary":  "#9d9093",
        "accent":        "#b3122e",
        "accent_hover":  "#e0213f",
        "selection":     "#5c0f1d",
        "border":        "#352a2c",
        "hover":         "#2a2022",
        "info_bg":       "#121011",
        "info_fg":       "#e6dfe0",
        "sidebar_bg":    "#100e0f",
        "timeline_bg":   "#100e0f",
        "scrollbar_bg":  "#3a2c2f",
        "scrollbar_tr":  "#5a3a40",
        "tooltip_bg":    "#2a2022",
        "tooltip_fg":    "#ffffff",
        "button_bg":     "#2a1c1f",
        "button_fg":     "#ece6e7",
        "canvas_bg":     "#0f0d0e",
    },
}
DEFAULT_THEME = "rouge"
THEME_LABEL = {"rouge": "🌹  Rouge", "noir": "🖤  Noir"}

# Kontextmenü (dunkel, rote Hervorhebung) – gilt für alle Menüs der App
MENU_COL = {"border": "#5a2430", "bg": "#1c0d11", "gutter1": "#2c151a", "gutter2": "#0f0608",
            "sep1": "#3a1d23", "sep2": "#0f0608", "hot": "#5a1424", "hot_line": "#a32a40",
            "fg": "#f3e6e8", "fg_off": "#7a6468"}


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def make_gradient(size, c1, c2, glow=None, vignette=0.0):
    """Weicher Diagonalverlauf (links oben c1 → rechts unten c2), optional mit sanftem Lichtschein (glow,
    oben rechts) und abgedunkelten Ecken (vignette 0…1); feines Rauschen verhindert sichtbare Farbstufen.
    Gerechnet wird klein und dann hochskaliert – schnell auch auf 4K."""
    w, h = max(2, int(size[0])), max(2, int(size[1]))
    sw, sh = max(2, w // 4), max(2, h // 4)
    ramp = Image.linear_gradient("L")                       # 256×256, oben schwarz → unten weiß
    vert = ramp.resize((sw, sh), Image.BILINEAR)
    horiz = ramp.transpose(Image.ROTATE_90).resize((sw, sh), Image.BILINEAR)
    mask = ImageChops.add(vert, horiz, 2.0)
    small = Image.composite(Image.new("RGB", (sw, sh), c2), Image.new("RGB", (sw, sh), c1), mask)
    radial = Image.radial_gradient("L")                     # Mitte schwarz → Rand weiß
    if glow:
        gw, gh = max(2, int(sw * 1.4)), max(2, int(sh * 1.5))
        # radial_gradient ist am Kreisrand (Mitte der Kanten) ≈181 hell, in den Ecken 255 → Rand = 0 setzen,
        # sonst entsteht eine sichtbare Kante, wo der Lichtfleck endet
        spot = radial.point(lambda v: max(0, 181 - v) * 150 // 181).resize((gw, gh), Image.BILINEAR)
        gmask = Image.new("L", (sw, sh), 0)
        gmask.paste(spot, (int(sw * 0.78) - gw // 2, int(sh * 0.12) - gh // 2))
        small = Image.composite(Image.new("RGB", (sw, sh), glow), small, gmask)
    if vignette:
        vmask = radial.resize((sw, sh), Image.BILINEAR).point(lambda v: int(v * clamp(vignette, 0, 1)))
        small = Image.composite(Image.new("RGB", (sw, sh), (0, 0, 0)), small, vmask)
    img = small.resize((w, h), Image.BICUBIC)
    noise = Image.effect_noise((w, h), 2.5)
    return ImageChops.add(img, Image.merge("RGB", (noise, noise, noise)), 1.0, -128)


def theme_gradient(theme, size):
    t = THEMES.get(theme) or THEMES[DEFAULT_THEME]
    return make_gradient(size, t["grad1"], t["grad2"], t.get("glow"), t.get("vignette", 0.0))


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
        "theme": DEFAULT_THEME,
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
            CORRUPT_FILES.add(CONFIG_FILE)              # Kopie beiseitelegen – sie wird gleich überschrieben
            try:
                import shutil
                shutil.copyfile(CONFIG_FILE, CONFIG_FILE + ".defekt")
            except OSError:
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
#  FAVORITEN  (~/.happyview_favorites.json – bleibt erhalten, auch wenn der Zwischenspeicher geleert wird)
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
        CORRUPT_FILES.add(path)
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
#  PIN-SPERRE  (~/.happyview_pin.json)
#  Die PIN wird nie gespeichert. Aus ihr wird mit scrypt (absichtlich langsam und speicherhungrig, gegen
#  Durchprobieren) ein Schlüssel abgeleitet. Dieser Schlüssel
#    · prüft die PIN (gespeichert ist nur eine HMAC-Prüfsumme) und
#    · entsperrt den zufälligen Datenschlüssel, mit dem der Zwischenspeicher (Vorschaubilder, Dateiindex)
#      verschlüsselt ist (AES-256-GCM).
#  Beim Ändern der PIN bleibt der Datenschlüssel gleich – er wird nur neu „verpackt“.
#  Fehlversuche werden mitgezählt (auch über einen Neustart hinweg): ab dem 3. Fehlversuch gibt es eine
#  Wartezeit, die sich jedes Mal verdoppelt (30 s, 1 min, 2 min … höchstens 15 min).
#  Alle 3 Monate fragt HappyView beim Start, ob die PIN geändert oder beibehalten werden soll.
# ──────────────────────────────────────────────
PIN_MIN, PIN_MAX = 6, 12        # mehr Ziffern = auch stärkere Verschlüsselung des Zwischenspeichers
PIN_ITER = 240_000              # nur noch für alte PIN-Dateien (Version 1, PBKDF2)
PIN_SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}
PIN_REMIND_MONTHS = 3
PIN_FREE_TRIES = 2              # so viele Fehlversuche ohne Wartezeit
PIN_MAX_WAIT = 15 * 60


def add_months(d, months):
    """Datum + n Monate (31.11. gibt es nicht → letzter Tag des Monats)."""
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def fmt_date(d):
    return d.strftime("%d.%m.%Y") if d else ""


def pin_problem(p1, p2=None):
    """Fehlertext für eine neue PIN – oder None, wenn sie in Ordnung ist."""
    if not p1.isdigit() or not PIN_MIN <= len(p1) <= PIN_MAX:
        return f"Die PIN muss aus {PIN_MIN} bis {PIN_MAX} Ziffern bestehen."
    if len(set(p1)) <= 2 or p1 in "012345678901234" or p1 in "098765432109876":
        return "Bitte keine einfache Folge wie 123456, 111111 oder 121212 verwenden."
    if p2 is not None and p1 != p2:
        return "Die beiden Eingaben stimmen nicht überein."
    return None


class PinStore:
    def __init__(self, path=None):
        self.path = path or PIN_FILE
        self.data = {}
        self._dek = None                # Datenschlüssel – nur im Speicher, nur nach richtiger PIN
        self.load()

    def load(self):
        self.data = {}
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.data = data
        except Exception:
            try:
                os.replace(self.path, self.path + ".defekt")
            except OSError:
                pass

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, self.path)
            return True
        except Exception:
            return False

    @property
    def is_set(self):
        return bool(self.data.get("salt") and (self.data.get("check") or self.data.get("hash")))

    def cache_key(self):
        """Datenschlüssel für den Zwischenspeicher (None vor dem Entsperren oder ohne „cryptography“)."""
        return self._dek

    # ── Schlüssel ──
    @staticmethod
    def _best_kdf():
        if hasattr(hashlib, "scrypt") or AESGCM is not None:
            return "scrypt", dict(PIN_SCRYPT)
        return "pbkdf2", {"iter": 600_000}

    @staticmethod
    def _kek(pin, salt, prm, kdf="scrypt"):
        """Schlüssel aus der PIN: scrypt (Python oder – falls dort nicht vorhanden – „cryptography“), sonst PBKDF2."""
        raw = pin.encode("utf-8")
        if kdf == "scrypt":
            n, r, p = int(prm["n"]), int(prm["r"]), int(prm["p"])
            if hasattr(hashlib, "scrypt"):
                return hashlib.scrypt(raw, salt=salt, n=n, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32)
            from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
            return Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(raw)
        return hashlib.pbkdf2_hmac("sha256", raw, salt, int(prm.get("iter", 600_000)))

    @staticmethod
    def _check_of(kek):
        return hmac.new(kek, b"happyview-pin-check", hashlib.sha256).hexdigest()

    def _record(self, pin, dek, set_on, remind_on):
        salt = secrets.token_bytes(16)
        kdf, prm = self._best_kdf()
        kek = self._kek(pin, salt, prm, kdf)
        rec = {"version": 2, "kdf": kdf, "kdf_params": prm, "salt": salt.hex(), "check": self._check_of(kek),
               "set_on": set_on.isoformat(), "remind_on": remind_on.isoformat(), "fails": 0, "locked_until": 0}
        if AESGCM is not None and dek is not None:
            nonce = secrets.token_bytes(12)
            rec["wrapped"] = (nonce + AESGCM(kek).encrypt(nonce, dek, b"happyview-dek")).hex()
        return rec

    def set_pin(self, pin, today=None):
        """Neue PIN festlegen. Ein schon entsperrter Datenschlüssel bleibt erhalten (Zwischenspeicher bleibt lesbar)."""
        today = today or date.today()
        dek = self._dek or (secrets.token_bytes(32) if AESGCM is not None else None)
        old = self.data
        self.data = self._record(pin, dek, today, add_months(today, PIN_REMIND_MONTHS))
        if self.save():
            self._dek = dek
            return True
        self.data = old
        return False

    def check(self, pin):
        """PIN prüfen; bei Erfolg wird der Datenschlüssel entsperrt (alte PIN-Dateien werden dabei umgestellt)."""
        d = self.data
        try:
            salt = bytes.fromhex(d["salt"])
        except (KeyError, ValueError, TypeError):
            return False
        if d.get("version", 1) < 2:                     # Version 1: PBKDF2-Hash, noch kein Datenschlüssel
            try:
                iters = int(d.get("iter", PIN_ITER))
                ok = hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iters).hex(),
                                         str(d.get("hash", "")))
            except (ValueError, TypeError):
                return False
            if ok:
                self._migrate(pin, None)
            return ok
        try:
            kek = self._kek(pin, salt, d.get("kdf_params") or PIN_SCRYPT, d.get("kdf", "scrypt"))
        except Exception:
            return False
        if not hmac.compare_digest(self._check_of(kek), str(d.get("check", ""))):
            return False
        dek = None
        if AESGCM is not None and d.get("wrapped"):
            try:
                blob = bytes.fromhex(d["wrapped"])
                dek = AESGCM(kek).decrypt(blob[:12], blob[12:], b"happyview-dek")
            except Exception:
                dek = None
        if dek is None and AESGCM is not None:          # noch kein Datenschlüssel (z. B. „cryptography“ nachinstalliert)
            self._migrate(pin, None)
        else:
            self._dek = dek
        return True

    def _migrate(self, pin, dek):
        """Auf das aktuelle Format umstellen – Datum der PIN und Erinnerung bleiben unverändert."""
        set_on = self.set_on or date.today()
        remind = self.remind_on or add_months(date.today(), PIN_REMIND_MONTHS)
        dek = dek or (secrets.token_bytes(32) if AESGCM is not None else None)
        rec = self._record(pin, dek, set_on, remind)
        old, self.data = self.data, rec
        if self.save():
            self._dek = dek
        else:
            self.data = old

    # ── Fehlversuche ──
    def wait_seconds(self, now=None):
        now = time.time() if now is None else now
        try:
            until = float(self.data.get("locked_until", 0))
        except (TypeError, ValueError):
            until = 0.0
        if until - now > PIN_MAX_WAIT + 60:            # Uhr wurde zurückgestellt → nicht ewig sperren
            until = now + PIN_MAX_WAIT
            self.data["locked_until"] = until
        return max(0, int(math.ceil(until - now)))

    def register_fail(self, now=None):
        now = time.time() if now is None else now
        fails = int(self.data.get("fails", 0) or 0) + 1
        self.data["fails"] = fails
        if fails > PIN_FREE_TRIES:
            self.data["locked_until"] = now + min(PIN_MAX_WAIT, 30 * 2 ** (fails - PIN_FREE_TRIES - 1))
        self.save()
        return fails

    def register_success(self):
        if self.data.get("fails") or self.data.get("locked_until"):
            self.data["fails"], self.data["locked_until"] = 0, 0
            self.save()

    # ── Erinnerung alle 3 Monate ──
    def _date(self, key):
        try:
            return date.fromisoformat(str(self.data.get(key, "")))
        except ValueError:
            return None

    @property
    def set_on(self):
        return self._date("set_on")

    @property
    def remind_on(self):
        return self._date("remind_on")

    def reminder_due(self, today=None):
        today = today or date.today()
        due = self.remind_on
        return due is None or today >= due

    def next_reminder_if_kept(self, today=None):
        return add_months(today or date.today(), PIN_REMIND_MONTHS)

    def keep_until_next(self, today=None):
        self.data["remind_on"] = self.next_reminder_if_kept(today).isoformat()
        return self.save()


# ──────────────────────────────────────────────
#  PLAYLISTEN  (~/.happyview_playlists.json)
#  Eine Playlist ist nur eine geordnete Liste von Dateipfaden – die Dateien selbst werden nie
#  kopiert, verschoben oder verändert.
# ──────────────────────────────────────────────
class PlaylistStore:
    def __init__(self, path=None):
        self.path = path or PLAYLIST_FILE
        self.lists = []                 # [{"id", "name", "items": [pfad, …]}]
        self.error = ""
        self.load()

    def load(self):
        self.lists = []
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for pl in (data.get("playlists", []) if isinstance(data, dict) else []):
                if not isinstance(pl, dict) or not str(pl.get("name", "")).strip():
                    continue
                items, seen = [], set()
                for p in pl.get("items", []):
                    if isinstance(p, str) and p and fav_key(p) not in seen:
                        seen.add(fav_key(p))
                        items.append(p)
                self.lists.append({"id": str(pl.get("id") or secrets.token_hex(4)),
                                   "name": str(pl["name"]).strip(), "items": items})
        except Exception:
            CORRUPT_FILES.add(self.path)
            try:
                os.replace(self.path, self.path + ".defekt")
            except OSError:
                pass
            self.lists = []

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "playlists": self.lists}, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.error = ""
            return True
        except Exception as ex:
            self.error = str(ex)
            return False

    def get(self, pid):
        return next((pl for pl in self.lists if pl["id"] == pid), None)

    def unique_name(self, name, ignore=None):
        name = " ".join(str(name).split())[:80] or "Playlist"
        taken = {pl["name"].casefold() for pl in self.lists if pl["id"] != ignore}
        cand, n = name, 2
        while cand.casefold() in taken:
            cand = f"{name} ({n})"
            n += 1
        return cand

    def create(self, name, items=()):
        pl = {"id": secrets.token_hex(4), "name": self.unique_name(name), "items": []}
        self.lists.append(pl)
        self.add(pl["id"], items, save=False)
        self.save()
        return pl

    def rename(self, pid, name):
        pl = self.get(pid)
        if pl is not None:
            pl["name"] = self.unique_name(name, ignore=pid)
            self.save()
        return pl

    def delete(self, pid):
        self.lists = [pl for pl in self.lists if pl["id"] != pid]
        self.save()

    def move_list(self, pid, step):
        i = next((k for k, pl in enumerate(self.lists) if pl["id"] == pid), None)
        if i is None or not 0 <= i + step < len(self.lists):
            return False
        self.lists[i], self.lists[i + step] = self.lists[i + step], self.lists[i]
        self.save()
        return True

    def add(self, pid, paths, save=True):
        """→ (hinzugefügt, schon vorhanden)"""
        pl = self.get(pid)
        if pl is None:
            return 0, 0
        have = {fav_key(p) for p in pl["items"]}
        added = dup = 0
        for p in paths:
            k = fav_key(p)
            if k in have:
                dup += 1
                continue
            have.add(k)
            pl["items"].append(p)
            added += 1
        if save and added:
            self.save()
        return added, dup

    def remove(self, pid, paths):
        pl = self.get(pid)
        if pl is None:
            return 0
        drop = {fav_key(p) for p in paths}
        before = len(pl["items"])
        pl["items"] = [p for p in pl["items"] if fav_key(p) not in drop]
        if len(pl["items"]) != before:
            self.save()
        return before - len(pl["items"])

    def move_items(self, pid, paths, before_path=None):
        """Einträge (in ihrer bisherigen Reihenfolge) vor before_path stellen (None = ans Ende)."""
        pl = self.get(pid)
        if pl is None:
            return False
        moving = {fav_key(p) for p in paths}
        picked = [p for p in pl["items"] if fav_key(p) in moving]
        rest = [p for p in pl["items"] if fav_key(p) not in moving]
        pos = len(rest)
        if before_path is not None:
            bk = fav_key(before_path)
            pos = next((i for i, p in enumerate(rest) if fav_key(p) == bk), len(rest))
        new = rest[:pos] + picked + rest[pos:]
        if new == pl["items"]:
            return False
        pl["items"] = new
        self.save()
        return True

    def forget_path(self, path):
        """Datei wurde gelöscht → aus allen Playlisten nehmen."""
        k, changed = fav_key(path), False
        for pl in self.lists:
            n = len(pl["items"])
            pl["items"] = [p for p in pl["items"] if fav_key(p) != k]
            changed |= len(pl["items"]) != n
        if changed:
            self.save()
        return changed


# ──────────────────────────────────────────────
#  SCHLAGWÖRTER  (~/.happyview_tags.json)
#  Je Datei (nur der Pfad) eine Liste eigener Schlagwörter. Groß-/Kleinschreibung zählt nicht doppelt:
#  „Blond“ und „blond“ sind dasselbe Schlagwort (die zuerst verwendete Schreibweise wird angezeigt).
# ──────────────────────────────────────────────
def clean_tag(text):
    t = " ".join(str(text).replace("#", " ").split())
    return t[:40]


def split_tags(text):
    """„blond, Strand  ,Urlaub 2024“ → ["blond", "Strand", "Urlaub 2024"]"""
    out, seen = [], set()
    for part in str(text).replace(";", ",").split(","):
        t = clean_tag(part)
        if t and t.casefold() not in seen:
            seen.add(t.casefold())
            out.append(t)
    return out


class TagStore:
    def __init__(self, path=None):
        self.path = path or TAG_FILE
        self.files = {}                 # normierter Pfad -> [Pfad, [Schlagwörter]]
        self.canon = {}                 # casefold -> angezeigte Schreibweise
        self.error = ""
        self._by_path = None
        self.rev = 0                    # Änderungszähler (für Zwischenergebnisse der Suche)
        self.load()

    def load(self):
        self.files, self.canon = {}, {}
        self._touch()
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for it in (data.get("files", []) if isinstance(data, dict) else []):
                p = it.get("path") if isinstance(it, dict) else None
                if not isinstance(p, str) or not p:
                    continue
                tags = []
                for t in it.get("tags", []):
                    t = clean_tag(t)
                    if t:
                        t = self.canon.setdefault(t.casefold(), t)
                        if t not in tags:
                            tags.append(t)
                if tags:
                    self.files[fav_key(p)] = [p, tags]
        except Exception:
            CORRUPT_FILES.add(self.path)
            try:
                os.replace(self.path, self.path + ".defekt")
            except OSError:
                pass
            self.files, self.canon = {}, {}

    def save(self):
        try:
            tmp = self.path + ".tmp"
            items = [{"path": p, "tags": tags} for p, tags in sorted(self.files.values(), key=lambda v: fav_key(v[0]))]
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "files": items}, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.error = ""
            return True
        except Exception as ex:
            self.error = str(ex)
            return False

    def _touch(self):
        self._by_path = None
        self.rev += 1

    def _rebuild_canon(self):
        used = {t.casefold() for _p, tags in self.files.values() for t in tags}
        self.canon = {k: v for k, v in self.canon.items() if k in used}

    # ── Abfragen ──
    def by_path(self):
        """{Pfad (wie gespeichert): [Schlagwörter]} – für die schnelle Suche."""
        if self._by_path is None:
            self._by_path = {p: tags for p, tags in self.files.values()}
        return self._by_path

    def tags_of(self, path):
        v = self.files.get(fav_key(path))
        return list(v[1]) if v else []

    def counts(self):
        """{Schlagwort: Anzahl Dateien}, alphabetisch."""
        c = {}
        for _p, tags in self.files.values():
            for t in tags:
                c[t] = c.get(t, 0) + 1
        return dict(sorted(c.items(), key=lambda kv: kv[0].casefold()))

    def paths_with(self, tag):
        k = clean_tag(tag).casefold()
        return [p for p, tags in self.files.values() if any(t.casefold() == k for t in tags)]

    def canonical(self, tag):
        t = clean_tag(tag)
        return self.canon.get(t.casefold(), t)

    # ── Ändern ──
    def add(self, paths, tags):
        """→ Anzahl Dateien, die tatsächlich ein neues Schlagwort bekommen haben."""
        tags = [self.canon.setdefault(t.casefold(), t) for t in (clean_tag(x) for x in tags) if t]
        if not tags:
            return 0
        changed = 0
        for p in paths:
            k = fav_key(p)
            entry = self.files.setdefault(k, [p, []])
            before = len(entry[1])
            for t in tags:
                if t not in entry[1]:
                    entry[1].append(t)
            changed += len(entry[1]) != before
        if changed:
            self._touch()
            self.save()
        return changed

    def remove(self, paths, tags):
        keys = {clean_tag(t).casefold() for t in tags}
        changed = 0
        for p in paths:
            k = fav_key(p)
            entry = self.files.get(k)
            if not entry:
                continue
            n = len(entry[1])
            entry[1] = [t for t in entry[1] if t.casefold() not in keys]
            changed += len(entry[1]) != n
            if not entry[1]:
                del self.files[k]
        if changed:
            self._rebuild_canon()
            self._touch()
            self.save()
        return changed

    def rename(self, old, new):
        """Schlagwort umbenennen (auch zum Zusammenführen: „Blondine“ → „blond“)."""
        ok, new = clean_tag(old).casefold(), clean_tag(new)
        if not new:
            return 0
        target = self.canon.get(new.casefold(), new)
        if new.casefold() == ok:                # nur die Schreibweise ändern
            target = new
        n = 0
        for entry in self.files.values():
            if any(t.casefold() == ok for t in entry[1]):
                rest = [t for t in entry[1] if t.casefold() not in (ok, target.casefold())]
                entry[1] = rest + [target]
                n += 1
        self.canon[target.casefold()] = target
        if n:
            self._rebuild_canon()
            self.canon[target.casefold()] = target
            self._touch()
            self.save()
        return n

    def delete(self, tag):
        return self.remove([p for p in self.paths_with(tag)], [tag])

    def forget_path(self, path):
        if self.files.pop(fav_key(path), None) is not None:
            self._rebuild_canon()
            self._touch()
            self.save()
            return True
        return False


# ──────────────────────────────────────────────
#  VERLAUF  (~/.happyview_history.json) – „Zuletzt verwendet“ und „Häufig geschaut“
#  Je geöffneter Datei: Pfad, wie oft geöffnet, wann zuletzt. Gezählt wird das Öffnen im Vollbild bzw.
#  Player und das Weiterblättern – nicht jedes Bild einer automatisch laufenden Diashow.
# ──────────────────────────────────────────────
HISTORY_SHOW = 30
HISTORY_KEEP = 5000                 # so viele Dateien werden höchstens gemerkt (älteste fallen heraus)


class HistoryStore:
    def __init__(self, path=None):
        self.path = path or HISTORY_FILE
        self.files = {}                 # normierter Pfad -> [Pfad, Anzahl, Zeitpunkt]
        self.error = ""
        self.dirty = False
        self.load()

    def load(self):
        self.files = {}
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for it in (data.get("files", []) if isinstance(data, dict) else []):
                p = it.get("path") if isinstance(it, dict) else None
                if isinstance(p, str) and p:
                    self.files[fav_key(p)] = [p, max(1, int(it.get("count", 1))), float(it.get("last", 0))]
        except Exception:
            CORRUPT_FILES.add(self.path)
            try:
                os.replace(self.path, self.path + ".defekt")
            except OSError:
                pass
            self.files = {}

    def save(self):
        if not self.dirty:
            return True
        try:
            tmp = self.path + ".tmp"
            items = [{"path": p, "count": n, "last": round(t, 1)} for p, n, t in self.files.values()]
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "files": items}, f, indent=0, ensure_ascii=False)
            os.replace(tmp, self.path)
            self.dirty, self.error = False, ""
            return True
        except Exception as ex:
            self.error = str(ex)
            return False

    def record(self, path, now=None):
        now = time.time() if now is None else now
        k = fav_key(path)
        e = self.files.get(k)
        if e is None:
            self.files[k] = [path, 1, now]
            if len(self.files) > HISTORY_KEEP:          # die am längsten nicht geöffneten fallen heraus
                for kk, _v in sorted(self.files.items(), key=lambda kv: kv[1][2])[:len(self.files) - HISTORY_KEEP]:
                    del self.files[kk]
        else:
            e[0], e[1], e[2] = path, e[1] + 1, now
        self.dirty = True

    def recent(self, n=HISTORY_SHOW):
        return [v[0] for v in sorted(self.files.values(), key=lambda v: v[2], reverse=True)[:n]]

    def top(self, n=HISTORY_SHOW):
        return [v[0] for v in sorted(self.files.values(), key=lambda v: (v[1], v[2]), reverse=True)[:n]]

    def count_of(self, path):
        e = self.files.get(fav_key(path))
        return e[1] if e else 0

    def remove(self, paths):
        n = 0
        for p in paths:
            if self.files.pop(fav_key(p), None) is not None:
                n += 1
        if n:
            self.dirty = True
        return n

    def clear(self):
        if self.files:
            self.files = {}
            self.dirty = True

    def forget_path(self, path):
        return self.remove([path]) > 0


# ──────────────────────────────────────────────
#  AUTOMATISCHE SICHERUNG
#  Playlisten, Favoriten, Schlagwörter und Einstellungen werden als ZIP gesichert: täglich (beim Start bzw.
#  stündlich geprüft) und beim Beenden – aber nur, wenn sich seit der letzten Sicherung etwas geändert hat.
#  Die neuesten 30 Sicherungen bleiben erhalten. Die PIN wird bewusst NICHT mitgesichert.
#  Standardordner: %APPDATA%\HappyView\Sicherungen (im Menü „Extras“ änderbar, z. B. auf ein Netzlaufwerk).
# ──────────────────────────────────────────────
BACKUP_KEEP = 30
BACKUP_EVERY = 24 * 3600


def default_backup_dir():
    d = os.environ.get("HAPPYVIEW_BACKUP_DIR")
    if d:
        return d
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or str(Path.home()), APP_NAME, "Sicherungen")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(str(Path.home()), ".local", "share"),
                        APP_NAME, "Sicherungen")


def backup_sources():
    """Name in der Sicherung → Datei. Die ersten drei sind die „Daten“ (zählen für „hat sich etwas geändert?“)."""
    return {"playlists.json": PLAYLIST_FILE, "favoriten.json": FAV_FILE, "schlagwoerter.json": TAG_FILE,
            "einstellungen.json": CONFIG_FILE, "verlauf.json": HISTORY_FILE}


DATA_NAMES = ("playlists.json", "favoriten.json", "schlagwoerter.json")


class Backups:
    def __init__(self, directory=None):
        self.dir = directory or default_backup_dir()
        self.error = ""

    def list(self):
        """[(Pfad, Zeitpunkt)] – neueste zuerst."""
        out = []
        try:
            names = os.listdir(self.dir)
        except OSError:
            return out
        for n in names:
            m = re.match(r"^HappyView_Sicherung_(\d{4}-\d{2}-\d{2})_(\d{6})(?:_(\d+))?\.zip$", n)
            if not m:
                continue
            try:
                when = datetime.strptime(m.group(1) + m.group(2), "%Y-%m-%d%H%M%S")
            except ValueError:
                continue
            out.append((os.path.join(self.dir, n), when, int(m.group(3) or 0)))
        out.sort(key=lambda x: (x[1], x[2]), reverse=True)
        return [(p, w) for p, w, _n in out]

    def last_time(self):
        lst = self.list()
        return lst[0][1] if lst else None

    @staticmethod
    def manifest(path):
        try:
            with zipfile.ZipFile(path) as z:
                return json.loads(z.read("sicherung.json").decode("utf-8"))
        except Exception:
            return {}

    @staticmethod
    def _counts(contents):
        def items(name, key):
            try:
                v = json.loads(contents[name].decode("utf-8")).get(key, [])
                return len(v)
            except Exception:
                return 0
        return {"playlists": items("playlists.json", "playlists"), "favoriten": items("favoriten.json", "favorites"),
                "verschlagwortet": items("schlagwoerter.json", "files")}

    def create(self, reason="automatisch", force=False):
        """→ Pfad der neuen Sicherung oder None (nichts geändert / Fehler – dann steht er in self.error)."""
        contents = {}
        for name, src in backup_sources().items():
            try:
                with open(src, "rb") as f:
                    contents[name] = f.read()
            except OSError:
                pass
        try:                                             # Ordnerliste zählt mit (Fenstergröße & Co. nicht)
            folders = json.dumps(json.loads(contents.get("einstellungen.json", b"{}").decode("utf-8")).get("folders"))
        except Exception:
            folders = ""
        digest = hashlib.sha256(b"".join(name.encode() + b"\0" + contents.get(name, b"") + b"\0"
                                         for name in DATA_NAMES) + folders.encode("utf-8")).hexdigest()
        if not any(n in contents for n in DATA_NAMES) and not force:
            return None                                  # noch nichts da, was sich zu sichern lohnt
        lst = self.list()
        if not force and lst and self.manifest(lst[0][0]).get("digest") == digest:
            return None
        now = datetime.now()
        name = f"HappyView_Sicherung_{now:%Y-%m-%d_%H%M%S}.zip"
        path = os.path.join(self.dir, name)
        n = 1
        while os.path.exists(path):                      # zwei Sicherungen in derselben Sekunde
            path = os.path.join(self.dir, name[:-4] + f"_{n}.zip")
            n += 1
        man = {"app": APP_NAME, "erstellt": now.isoformat(timespec="seconds"), "anlass": reason, "digest": digest,
               "inhalt": self._counts(contents)}
        try:
            os.makedirs(self.dir, exist_ok=True)
            tmp = path + ".tmp"
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for nm, data in contents.items():
                    z.writestr(nm, data)
                z.writestr("sicherung.json", json.dumps(man, indent=1, ensure_ascii=False))
            os.replace(tmp, path)
        except Exception as ex:
            self.error = str(ex)
            try:
                os.remove(path + ".tmp")
            except OSError:
                pass
            return None
        self.error = ""
        self.prune()
        return path

    def prune(self, keep=BACKUP_KEEP):
        for path, _when in self.list()[keep:]:
            try:
                os.remove(path)
            except OSError:
                pass

    def restore(self, path, names=DATA_NAMES + ("verlauf.json",)):
        """Ausgewählte Dateien aus einer Sicherung zurückschreiben (vorher wird der jetzige Stand gesichert).
        → Liste der wiederhergestellten Namen."""
        self.create("vor Wiederherstellung", force=True)
        done = []
        srcs = backup_sources()
        with zipfile.ZipFile(path) as z:
            avail = set(z.namelist())
            for name in names:
                if name not in avail or name not in srcs:
                    continue
                data = z.read(name)
                json.loads(data.decode("utf-8"))         # nur gültige Dateien zurückschreiben
                tmp = srcs[name] + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, srcs[name])
                done.append(name)
        return done

    def restore_file(self, target):
        """Eine (beschädigte) Datei aus der neuesten Sicherung holen, die eine gültige Fassung enthält."""
        name = next((n for n, src in backup_sources().items() if src == target), None)
        if name is None:
            return None
        for path, when in self.list():
            try:
                with zipfile.ZipFile(path) as z:
                    data = z.read(name)
                json.loads(data.decode("utf-8"))
            except Exception:
                continue
            tmp = target + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, target)
            return when
        return None


# ──────────────────────────────────────────────
#  SPERRBILDSCHIRM, ÜBERGÄNGE, EINGABEDIALOG
# ──────────────────────────────────────────────
def ui_scale_of(root):
    return clamp(root.winfo_fpixels("1i") / 96.0, 0.75, 4.0)


def _ease(f):
    return f * f * (3 - 2 * f)


def fade_window(win, start, end, ms=280, done=None):
    """Sanftes Ein-/Ausblenden über die Fenster-Transparenz (wo das System es kann, sonst sofort)."""
    steps = max(1, ms // 16)

    def step(i):
        try:
            if not win.winfo_exists():
                return
            win.attributes("-alpha", start + (end - start) * _ease(i / steps))
        except tk.TclError:
            i = steps
        if i < steps:
            win.after(16, step, i + 1)
        elif done is not None:
            done()
    try:
        win.attributes("-alpha", start)
    except tk.TclError:
        if done is not None:
            done()
        return
    win.after(16, step, 1)


def _button(parent, text, cmd, t, primary=False, px=lambda v: v):
    bg = t["accent"] if primary else t["button_bg"]
    b = tk.Button(parent, text=text, command=cmd, font=("Segoe UI", 10, "bold" if primary else "normal"),
                  bg=bg, fg="#ffffff" if primary else t["button_fg"], relief=tk.FLAT, bd=0, cursor="hand2",
                  activebackground=t["accent_hover"] if primary else t["hover"],
                  activeforeground="#ffffff", padx=px(18), pady=px(7), highlightthickness=0)
    b.bind("<Enter>", lambda e: b.configure(bg=t["accent_hover"] if primary else t["hover"]))
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b


def ask_text(root, title, prompt, initial="", theme=DEFAULT_THEME, ok_text="OK", allow_empty=False):
    """Kleiner Eingabedialog im HappyView-Stil. → Text oder None (Abbrechen)."""
    t = THEMES.get(theme) or THEMES[DEFAULT_THEME]
    s = ui_scale_of(root)

    def px(v):
        return max(1, int(round(v * s)))
    win = tk.Toplevel(root)
    win.withdraw()
    win.title(title)
    win.configure(bg=t["border"])
    win.resizable(False, False)
    try:
        win.transient(root.winfo_toplevel())
    except tk.TclError:
        pass
    card = tk.Frame(win, bg=t["bg_secondary"])
    card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
    tk.Frame(card, bg=t["accent"], height=px(3)).pack(fill=tk.X)
    body = tk.Frame(card, bg=t["bg_secondary"])
    body.pack(padx=px(22), pady=(px(16), px(18)))
    tk.Label(body, text=prompt, bg=t["bg_secondary"], fg=t["fg"], font=("Segoe UI", 10), anchor="w",
             justify="left", wraplength=px(360)).pack(fill=tk.X)
    var = tk.StringVar(value=initial)
    ent = tk.Entry(body, textvariable=var, font=("Segoe UI", 12), width=30, bg=t["bg_tertiary"], fg=t["fg"],
                   insertbackground=t["fg"], relief=tk.FLAT, highlightthickness=1,
                   highlightbackground=t["border"], highlightcolor=t["accent"])
    ent.pack(fill=tk.X, pady=(px(8), px(14)), ipady=px(4))
    result = [None]

    def ok(_e=None):
        txt = " ".join(var.get().split())
        if txt or allow_empty:
            result[0] = txt
            win.destroy()

    row = tk.Frame(body, bg=t["bg_secondary"])
    row.pack(fill=tk.X)
    _button(row, "Abbrechen", win.destroy, t, px=px).pack(side=tk.RIGHT)
    _button(row, ok_text, ok, t, primary=True, px=px).pack(side=tk.RIGHT, padx=(0, px(8)))
    win.bind("<Return>", ok)
    win.bind("<KP_Enter>", ok)
    win.bind("<Escape>", lambda e: win.destroy())
    win.update_idletasks()
    try:
        top = root.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - win.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - win.winfo_reqheight()) // 3
    except tk.TclError:
        x, y = px(200), px(200)
    win.geometry(f"+{max(0, x)}+{max(0, y)}")
    win.deiconify()
    win.lift()
    ent.focus_force()
    ent.select_range(0, tk.END)
    try:
        win.grab_set()
    except tk.TclError:
        pass
    root.wait_window(win)
    return result[0]


class LockScreen(tk.Frame):
    """Sperrbildschirm über dem ganzen Hauptfenster.

    mode: "setup"  – erste PIN festlegen (erster Start)
          "unlock" – PIN abfragen (mit remind=True folgt bei Fälligkeit die 3-Monats-Erinnerung)
          "verify" – PIN ändern: zuerst die aktuelle PIN, dann die neue
    on_done(ok, meldung) – ok=False nur, wenn eine PIN-Änderung abgebrochen wurde."""
    ERR = "#ff6b7d"
    OK = "#7ee2a8"

    def __init__(self, root, store, mode, on_done, theme=DEFAULT_THEME, remind=False):
        self.t = t = THEMES.get(theme) or THEMES[DEFAULT_THEME]
        super().__init__(root, bg=t["bg"])
        self.root, self.store, self.on_done, self.theme, self.remind = root, store, on_done, theme, remind
        s = ui_scale_of(root)
        self.px = lambda v: max(1, int(round(v * s)))
        self._closed = False
        self._bg_photo = None
        self._bg_size = None
        self._bg_job = self._wait_job = self._shake_job = None
        self._entries = []
        self._primary = self._secondary = None
        self._back = None
        self.cv = tk.Canvas(self, highlightthickness=0, bd=0, bg=t["bg"])
        self.cv.pack(fill=tk.BOTH, expand=True)
        self.card = tk.Frame(self.cv, bg=t["bg_secondary"], highlightthickness=1,
                             highlightbackground=t["border"], highlightcolor=t["border"])
        self._card_item = self.cv.create_window(0, 0, window=self.card, anchor="center")
        self.cv.bind("<Configure>", self._on_resize)
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.show(mode)

    # ── Hintergrund ──
    def _on_resize(self, event):
        self.cv.coords(self._card_item, event.width // 2, int(event.height * 0.46))
        if self._bg_job is not None:
            self.after_cancel(self._bg_job)
        self._bg_job = self.after(60, self._paint_bg)

    def _paint_bg(self):
        self._bg_job = None
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if w < 20 or h < 20 or (w, h) == self._bg_size:
            return
        self._bg_size = (w, h)
        self._bg_photo = ImageTk.PhotoImage(theme_gradient(self.theme, (w, h)))
        self.cv.delete("bg")
        self.cv.create_image(0, 0, image=self._bg_photo, anchor="nw", tags="bg")
        self.cv.tag_lower("bg")

    # ── Bausteine ──
    def _clear(self):
        for job in (self._wait_job, self._shake_job):
            if job is not None:
                self.after_cancel(job)
        self._wait_job = self._shake_job = None
        for w in self.card.winfo_children():
            w.destroy()
        self._entries = []
        self._primary = self._secondary = None

    def _logo(self, parent):
        """Herz im Ring – mit Pillow 4-fach überabgetastet gezeichnet, damit die Kanten glatt sind."""
        px, t = self.px, self.t
        d = px(64)
        k = 4
        D = d * k
        img = Image.new("RGB", (D, D), _hexrgb(t["bg_secondary"]))
        dr = ImageDraw.Draw(img)
        dr.ellipse((px(2) * k, px(2) * k, D - px(2) * k, D - px(2) * k), outline=_hexrgb(t["accent"]),
                   width=max(k, px(2) * k))
        dr.polygon(heart_points(D / 2, D / 2 + px(1) * k, D * 0.50, n=160), fill=_hexrgb(t["accent"]))
        self._logo_photo = ImageTk.PhotoImage(img.resize((d, d), Image.LANCZOS))
        return tk.Label(parent, image=self._logo_photo, bg=t["bg_secondary"], bd=0)

    def _frame(self, title, text):
        self._clear()
        px, t = self.px, self.t
        tk.Frame(self.card, bg=t["accent"], height=px(3)).pack(fill=tk.X)
        body = tk.Frame(self.card, bg=t["bg_secondary"])
        body.pack(padx=px(44), pady=(px(26), px(28)))
        self._logo(body).pack()
        tk.Label(body, text=APP_NAME, bg=t["bg_secondary"], fg=t["fg"],
                 font=("Segoe UI", 20, "bold")).pack(pady=(px(6), 0))
        tk.Label(body, text=title, bg=t["bg_secondary"], fg=t["accent_hover"],
                 font=("Segoe UI", 11, "bold")).pack(pady=(px(2), px(10)))
        tk.Label(body, text=text, bg=t["bg_secondary"], fg=t["fg_secondary"], font=("Segoe UI", 10),
                 justify="center", wraplength=px(380)).pack(pady=(0, px(12)))
        return body

    def _entry(self, body, caption):
        px, t = self.px, self.t
        tk.Label(body, text=caption, bg=t["bg_secondary"], fg=t["fg_secondary"],
                 font=("Segoe UI", 9)).pack(anchor="w")
        vcmd = (self.register(lambda v: v == "" or (v.isdigit() and len(v) <= PIN_MAX)), "%P")
        e = tk.Entry(body, show="●", font=("Segoe UI", 18), width=14, justify="center",
                     bg=t["bg_tertiary"], fg=t["fg"], insertbackground=t["fg"], relief=tk.FLAT,
                     highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"],
                     disabledbackground=t["bg"], validate="key", validatecommand=vcmd)
        e.pack(fill=tk.X, pady=(px(3), px(10)), ipady=px(5))
        e.bind("<Return>", lambda ev: self._primary_cmd())
        e.bind("<KP_Enter>", lambda ev: self._primary_cmd())
        e.bind("<Escape>", lambda ev: self._secondary_cmd())
        self._entries.append(e)
        return e

    def _status(self, body):
        self.status = tk.Label(body, text="", bg=self.t["bg_secondary"], fg=self.ERR, font=("Segoe UI", 9, "bold"),
                               wraplength=self.px(380), justify="center")
        self.status.pack(pady=(0, self.px(8)))

    def _buttons(self, body, primary, secondary=None):
        row = tk.Frame(body, bg=self.t["bg_secondary"])
        row.pack(pady=(self.px(4), 0))
        self._primary = primary
        self._secondary = secondary
        if secondary is not None:
            _button(row, secondary[0], secondary[1], self.t, px=self.px).pack(side=tk.LEFT, padx=(0, self.px(10)))
        self._primary_btn = _button(row, primary[0], primary[1], self.t, primary=True, px=self.px)
        self._primary_btn.pack(side=tk.LEFT)

    def _primary_cmd(self):
        if self._primary is not None and str(self._primary_btn["state"]) != "disabled":
            self._primary[1]()

    def _secondary_cmd(self):
        if self._secondary is not None:
            self._secondary[1]()

    def _focus(self):
        if self._entries:
            try:
                self._entries[0].focus_force()
            except tk.TclError:
                pass

    def _error(self, text, shake=True, clear=True):
        self.status.configure(text=text, fg=self.ERR)
        if clear:
            for e in self._entries:
                e.delete(0, tk.END)
        self._focus()
        if shake:
            self._shake()

    def _shake(self, i=0):
        """Karte kurz hin und her wackeln lassen (falsche Eingabe)."""
        offs = (0, -10, 10, -8, 8, -5, 5, -2, 2, 0)
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        self.cv.coords(self._card_item, w // 2 + self.px(offs[i]), int(h * 0.46))
        self._shake_job = self.after(28, self._shake, i + 1) if i + 1 < len(offs) else None

    # ── Schritte ──
    def show(self, mode):
        getattr(self, "_step_" + mode)()
        self.after(60, self._focus)

    def _step_setup(self):
        body = self._frame("Willkommen!",
                           f"Lege eine PIN mit {PIN_MIN}–{PIN_MAX} Ziffern fest. HappyView fragt sie ab jetzt bei "
                           f"jedem Start ab. Alle {PIN_REMIND_MONTHS} Monate wirst du gefragt, ob du sie ändern möchtest.\n"
                           "Die PIN sichert auch den verschlüsselten Vorschau-Speicher – je länger, desto sicherer.")
        self._entry(body, "Neue PIN")
        self._entry(body, "PIN wiederholen")
        self._status(body)
        self._buttons(body, ("PIN festlegen", self._do_setup))
        tk.Label(body, text="Die PIN schützt den Zugang zu HappyView und verschlüsselt dessen Vorschau-Speicher. "
                            "Deine Bilder und Videos selbst bleiben unverändert.", bg=self.t["bg_secondary"], fg=self.t["fg_secondary"],
                 font=("Segoe UI", 8), wraplength=self.px(380), justify="center").pack(pady=(self.px(16), 0))

    def _do_setup(self):
        p1, p2 = self._entries[0].get(), self._entries[1].get()
        err = pin_problem(p1, p2)
        if err:
            self._error(err)
            return
        if not self.store.set_pin(p1):
            self._error("Die PIN konnte nicht gespeichert werden:\n" + self.store.path, shake=False)
            return
        self._finish(True, "PIN festgelegt. Nächste Erinnerung am " + fmt_date(self.store.remind_on) + ".")

    def _step_unlock(self):
        body = self._frame("Gesperrt", "Bitte gib deine PIN ein.")
        self._entry(body, "PIN")
        self._status(body)
        self._buttons(body, ("Entsperren", self._do_unlock))
        self._check_wait()

    def _check_wait(self):
        """Nach zu vielen Fehlversuchen: Eingabe bis zum Ablauf der Wartezeit sperren (mit Countdown)."""
        self._wait_job = None
        left = self.store.wait_seconds()
        state = tk.DISABLED if left else tk.NORMAL
        for e in self._entries:
            e.configure(state=state)
        if self._primary is not None:
            self._primary_btn.configure(state=state)
        if left:
            m, s = divmod(left, 60)
            self.status.configure(text=f"Zu viele Fehlversuche – bitte noch {m}:{s:02d} warten.", fg=self.ERR)
            self._wait_job = self.after(1000, self._check_wait)
        elif self.status.cget("text").startswith("Zu viele"):
            self.status.configure(text="")
            self._focus()

    def _do_unlock(self):
        if self.store.wait_seconds():
            return
        pin = self._entries[0].get()
        if not pin:
            return
        if self.store.check(pin):
            self.store.register_success()
            if self.remind and self.store.reminder_due():
                self.show("remind")
            else:
                self._finish(True)
            return
        fails = self.store.register_fail()
        left = max(0, PIN_FREE_TRIES - fails)
        self._error("Falsche PIN." + (f"  Noch {left} Versuch{'e' if left != 1 else ''} ohne Wartezeit." if left else ""))
        self._check_wait()

    def _step_remind(self):
        since = self.store.set_on
        months = ""
        if since:
            n = (date.today().year - since.year) * 12 + date.today().month - since.month
            months = f" – seit {n} Monat{'en' if n != 1 else ''}" if n > 0 else ""
        keep = self.store.next_reminder_if_kept()
        body = self._frame("PIN-Erinnerung",
                           f"Deine PIN ist seit dem {fmt_date(since) or 'unbekannt'} aktiv{months}.\n"
                           "Du kannst sie jetzt ändern oder bis zur nächsten Erinnerung beibehalten.")
        self._status(body)
        self._buttons(body, ("PIN ändern", lambda: self._go_change("remind")),
                      (f"Beibehalten bis {fmt_date(keep)}", self._do_keep))
        self._back = None

    def _do_keep(self):
        self.store.keep_until_next()
        self._finish(True, "PIN beibehalten. Nächste Erinnerung am " + fmt_date(self.store.remind_on) + ".")

    def _step_verify(self):
        body = self._frame("PIN ändern", "Bitte gib zuerst deine aktuelle PIN ein.")
        self._entry(body, "Aktuelle PIN")
        self._status(body)
        self._buttons(body, ("Weiter", self._do_verify), ("Abbrechen", lambda: self._finish(False)))
        self._check_wait()

    def _do_verify(self):
        if self.store.wait_seconds():
            return
        pin = self._entries[0].get()
        if not pin:
            return
        if self.store.check(pin):
            self.store.register_success()
            self._go_change(None)
            return
        self.store.register_fail()
        self._error("Falsche PIN.")
        self._check_wait()

    def _go_change(self, back):
        self._back = back
        self.show("change")

    def _step_change(self):
        body = self._frame("Neue PIN", f"Wähle eine neue PIN mit {PIN_MIN}–{PIN_MAX} Ziffern.")
        self._entry(body, "Neue PIN")
        self._entry(body, "Neue PIN wiederholen")
        self._status(body)
        back = self._back
        self._buttons(body, ("Speichern", self._do_change),
                      ("Zurück" if back else "Abbrechen",
                       (lambda: self.show(back)) if back else (lambda: self._finish(False))))

    def _do_change(self):
        p1, p2 = self._entries[0].get(), self._entries[1].get()
        err = pin_problem(p1, p2)
        if not err and self.store.check(p1):
            err = "Die neue PIN muss sich von der bisherigen unterscheiden."
        if err:
            self._error(err)
            return
        if not self.store.set_pin(p1):
            self._error("Die PIN konnte nicht gespeichert werden:\n" + self.store.path, shake=False)
            return
        self._finish(True, "Neue PIN gespeichert. Nächste Erinnerung am " + fmt_date(self.store.remind_on) + ".")

    def _finish(self, ok, message=None):
        if self._closed:
            return
        self._closed = True
        self._clear()
        if self._bg_job is not None:
            self.after_cancel(self._bg_job)
        self.destroy()
        self.on_done(ok, message)


# ──────────────────────────────────────────────
#  PROGRAMM-ICON  (HappyView.ico liegt neben dem Programm bzw. in der .exe-Ordnerstruktur)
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
    d = os.environ.get("HAPPYVIEW_CACHE_DIR")
    if d:
        return d
    if sys.platform == "win32":
        return os.path.join(os.environ.get("LOCALAPPDATA") or str(Path.home()), APP_NAME)
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(str(Path.home()), ".cache"),
                        APP_NAME)


def thumb_tier(px):
    """Vorschaubilder werden in 64-px-Stufen zwischengespeichert (Reglerbewegungen erzeugen keine Flut)."""
    return max(64, ((int(px) + 63) // 64) * 64)


class CacheCipher:
    """AES-256-GCM für den Zwischenspeicher. Aus dem Datenschlüssel (geschützt durch die PIN) werden zwei
    Unterschlüssel abgeleitet: einer zum Verschlüsseln, einer für die Datei-Kennungen (HMAC statt Pfad –
    so steht nirgends ein Dateiname im Klartext)."""
    KEYCHECK = b"HappyView-Schluesselpruefung-v1"

    def __init__(self, key):
        if AESGCM is None:
            raise RuntimeError("Paket „cryptography“ fehlt")
        if not isinstance(key, (bytes, bytearray)) or len(key) != 32:
            raise ValueError("kein gültiger Schlüssel")
        self._aead = AESGCM(hmac.new(bytes(key), b"happyview-cache-enc", hashlib.sha256).digest())
        self._idk = hmac.new(bytes(key), b"happyview-cache-id", hashlib.sha256).digest()

    def ident(self, key):
        # BLAKE2b mit Schlüssel ist ein vollwertiger MAC – und deutlich schneller als HMAC (200 000 Dateien)
        return hashlib.blake2b(key.encode("utf-8", "surrogatepass"), key=self._idk, digest_size=20).hexdigest()

    def seal(self, data, aad):
        nonce = os.urandom(12)
        return nonce + self._aead.encrypt(nonce, bytes(data), aad)

    def open(self, blob, aad):
        blob = bytes(blob)
        return self._aead.decrypt(blob[:12], blob[12:], aad)       # wirft bei falschem Schlüssel/Manipulation


class MediaCache:
    """Zwischenspeicher (SQLite, WAL) – VERSCHLÜSSELT: Vorschaubilder und Dateiindex (Pfad, Datum, Größe,
    Aufnahmejahr) liegen nur AES-256-GCM-verschlüsselt in der Datei, Dateien werden über HMAC-Kennungen
    gefunden. Ohne den Schlüssel (→ PIN) ist der Inhalt nicht lesbar. Passt der Schlüssel nicht (z. B. nach
    „PIN vergessen“) oder liegt noch ein alter, unverschlüsselter Zwischenspeicher vor, wird die Datei
    vollständig gelöscht und neu aufgebaut. Nur Komfort: geht etwas schief, arbeitet das Programm ohne ihn."""
    SCHEMA = "4-aes256gcm"

    def __init__(self, directory=None, limit_mb=2048, key=None):
        self.ok = False
        self.error = ""
        self.limit = max(64, int(limit_mb)) * 1024 * 1024
        self.dir = directory or cache_dir()
        self.path = os.path.join(self.dir, "cache.db")
        self._tl = threading.local()
        self._q = queue.Queue()
        self._bytes = 0
        self._thread = None
        try:
            self.cipher = CacheCipher(key)
        except Exception as ex:
            self.error = str(ex)
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
            try:
                self._init_db()
            except sqlite3.DatabaseError:            # beschädigt → löschen und neu anlegen (nur Zwischenspeicher)
                self._wipe_files()
                self._init_db()
            self.ok = True
        except Exception as ex:
            self.error = str(ex)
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
        c.execute("PRAGMA secure_delete=ON")               # Gelöschtes wird überschrieben, nicht nur freigegeben
        c.execute(f"PRAGMA cache_size={-16384 if writer else -2048}")
        return c

    def _rconn(self):
        c = getattr(self._tl, "c", None)
        if c is None:
            c = self._tl.c = self._connect()
        return c

    def _wipe_files(self):
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                os.remove(self.path + suffix)
            except OSError:
                pass

    @staticmethod
    def _create_tables(c):
        c.execute("CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, data BLOB NOT NULL) WITHOUT ROWID")
        c.execute("CREATE TABLE IF NOT EXISTS thumbs(id INTEGER PRIMARY KEY, key TEXT NOT NULL, px INTEGER NOT NULL, "
                  "mtime INTEGER NOT NULL, size INTEGER NOT NULL, dur REAL, data BLOB NOT NULL, "
                  "UNIQUE(key, px))")

    def _usable(self):
        """Vorhandene Datei: richtiges (verschlüsseltes) Format und passender Schlüssel?"""
        try:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                meta = dict(c.execute("SELECT k, v FROM meta").fetchall())
            finally:
                c.close()
        except sqlite3.Error:
            return False
        if meta.get("schema") != self.SCHEMA:
            return False
        try:
            return self.cipher.open(bytes.fromhex(meta.get("keycheck", "")), b"keycheck") == CacheCipher.KEYCHECK
        except Exception:
            return False

    def _init_db(self):
        if os.path.exists(self.path) and not self._usable():
            self._wipe_files()                         # alter Klartext-Cache oder fremder Schlüssel → komplett weg
        c = self._connect()
        try:
            c.execute("PRAGMA auto_vacuum=2")                 # nur bei neuer Datei wirksam
            c.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
            self._create_tables(c)
            if c.execute("SELECT v FROM meta WHERE k='keycheck'").fetchone() is None:
                c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('keycheck', ?)",
                          (self.cipher.seal(CacheCipher.KEYCHECK, b"keycheck").hex(),))
            c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('schema', ?)", (self.SCHEMA,))
            self._bytes = c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0]
        finally:
            c.close()

    # ── Lesen (beliebiger Thread) ──
    def load_files(self, root_keys):
        """Alle bekannten Dateien unterhalb der Ordner (entschlüsselt): [(key, path, mtime, size, year)]."""
        if not self.ok:
            return []
        if isinstance(root_keys, str):
            root_keys = [root_keys]
        prefixes = tuple(r.rstrip(os.sep) + os.sep for r in root_keys)
        if not prefixes:
            return []
        out, dec, loads, norm = [], self.cipher.open, json.loads, os.path.normcase
        try:
            rows = self._rconn().execute("SELECT data FROM files").fetchall()
        except sqlite3.Error:
            return []
        for (blob,) in rows:
            try:
                path, mt, sz, yr = loads(dec(blob, b"file"))
            except Exception:
                continue
            key = norm(path)
            if key.startswith(prefixes):
                out.append((key, path, mt, sz, yr))
        return out

    def _thumb_row(self, row):
        if not row:
            return None
        try:
            return self.cipher.open(row[0], b"thumb"), row[1]
        except Exception:
            return None

    def get_thumb(self, key, px, mtime, size):
        """(JPEG-Bytes, Dauer) oder None."""
        if not self.ok:
            return None
        try:
            return self._thumb_row(self._rconn().execute(
                "SELECT data, dur FROM thumbs WHERE key=? AND px=? AND mtime=? AND size=?",
                (self.cipher.ident(key), px, mtime, size)).fetchone())
        except sqlite3.Error:
            return None

    def get_thumb_any(self, key, px):
        """Offline-Ansicht: irgendein gespeichertes Vorschaubild der Datei (nächstliegende Stufe), ohne Prüfung."""
        if not self.ok:
            return None
        try:
            return self._thumb_row(self._rconn().execute(
                "SELECT data, dur FROM thumbs WHERE key=? ORDER BY ABS(px - ?) LIMIT 1",
                (self.cipher.ident(key), px)).fetchone())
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

    # ── Schreiben (verschlüsselt im aufrufenden Thread, gebündelt geschrieben im Hintergrund) ──
    def put_files(self, rows):
        if self.ok and rows:
            seal, ident = self.cipher.seal, self.cipher.ident
            self._q.put(("files", [(ident(k), seal(json.dumps([p, mt, sz, yr]).encode("ascii"), b"file"))
                                   for (k, p, mt, sz, yr) in rows]))

    def delete_files(self, keys):
        if self.ok and keys:
            self._q.put(("del", [self.cipher.ident(k) for k in keys]))

    def put_thumb(self, key, px, mtime, size, dur, data):
        if self.ok:
            self._q.put(("thumb", (self.cipher.ident(key), px, mtime, size, dur, self.cipher.seal(data, b"thumb"))))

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
                        c.executemany("INSERT OR REPLACE INTO files(id, data) VALUES(?,?)", op[1])
                    elif kind == "del":
                        for i in range(0, len(op[1]), 500):
                            part = op[1][i:i + 500]
                            marks = ",".join("?" * len(part))
                            c.execute(f"DELETE FROM files WHERE id IN ({marks})", part)
                            c.execute(f"DELETE FROM thumbs WHERE key IN ({marks})", part)
                        self._bytes = c.execute("SELECT COALESCE(SUM(LENGTH(data)), 0) FROM thumbs").fetchone()[0]
                    elif kind == "clear":
                        c.execute("DROP TABLE IF EXISTS files")
                        c.execute("DROP TABLE IF EXISTS thumbs")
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
            env = dict(os.environ, HAPPYVIEW_COPY=os.path.abspath(path))
            subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              "Set-Clipboard -LiteralPath $env:HAPPYVIEW_COPY"],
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
        target = os.path.join(str(Path.home()), ".happyview_hintergrund.jpg")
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
        win.configure(bg=MENU_COL["border"])                 # 1 px Rand
        self.cv = tk.Canvas(win, width=self.w, height=self.h, bg=MENU_COL["bg"], highlightthickness=0, bd=0)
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
        cv.create_line(gx, 0, gx, h, fill=MENU_COL["gutter1"])
        cv.create_line(gx + 1, 0, gx + 1, h, fill=MENU_COL["gutter2"])
        for i, ((y0, y1), it) in enumerate(zip(self.rows, self.items)):
            mid = (y0 + y1) // 2
            if it.get("sep"):
                cv.create_line(gx + px(6), mid, w - px(3), mid, fill=MENU_COL["sep1"])
                cv.create_line(gx + px(6), mid + 1, w - px(3), mid + 1, fill=MENU_COL["sep2"])
                continue
            enabled = it.get("enabled", True)
            if i == self.hot and enabled:
                _round_rect(cv, px(2), y0, w - px(2), y1 - 1, px(3), fill=MENU_COL["hot"], outline=MENU_COL["hot_line"])
            if it.get("checked"):
                cv.create_text(gx // 2, mid, text="✓", font=("Segoe UI", 10, "bold"),
                               fill=MENU_COL["fg"] if enabled else MENU_COL["fg_off"])
            cv.create_text(gx + px(14), mid, text=it.get("label", ""), anchor="w", font=self.font,
                           fill=MENU_COL["fg"] if enabled else MENU_COL["fg_off"])
            if it.get("sub"):
                a = px(4)
                cv.create_polygon(w - px(16), mid - a, w - px(16), mid + a, w - px(16) + a, mid,
                                  fill=MENU_COL["fg"] if enabled else MENU_COL["fg_off"], outline="")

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
_ICON_COL = {"normal": (240, 221, 226), "hover": (255, 255, 255), "disabled": (112, 84, 90)}
_DEL_COL = {"normal": (255, 96, 110), "hover": (255, 150, 160), "disabled": (112, 84, 90)}
_TRASH_COL = {"normal": (240, 221, 226), "hover": (255, 176, 176), "disabled": (112, 84, 90)}
_HEART_COL = {"normal": (240, 221, 226), "hover": (255, 190, 206), "disabled": (112, 84, 90)}      # Herz (Umriss)
_HEART_ON_COL = {"normal": (255, 92, 124), "hover": (255, 138, 162), "disabled": (112, 84, 90)}   # Herz (gefüllt)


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
            img.paste(_vgrad(w, h, (96, 30, 44), (26, 8, 13)), (X0, Y0), _rmask(w, h, h // 2))
            gloss = _rmask(w, h, h // 2).crop((0, 0, w, h // 2)).point(lambda v: v * 30 // 255)
            img.paste((255, 255, 255, 255), (X0, Y0, X1, Y0 + h // 2), gloss)
            dr = ImageDraw.Draw(img)
            dr.rounded_rectangle((X0, Y0, X1 - 1, Y1 - 1), h // 2, outline=(150, 62, 78, 255), width=SS)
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
        top, bot = ((250, 112, 130), (168, 20, 46)) if hover else ((228, 74, 96), (128, 10, 30))
        if down:
            top, bot = (150, 30, 50), (84, 4, 20)
        t = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        m = Image.new("L", (d, d), 0)
        ImageDraw.Draw(m).ellipse((SS * 2, SS * 2, d - SS * 2, d - SS * 2), fill=255)
        t.paste(_vgrad(d, d, top, bot), (0, 0), m)
        dr = ImageDraw.Draw(t)
        dr.ellipse((SS * 2, SS * 2, d - SS * 2, d - SS * 2), outline=(255, 226, 232, 235), width=int(1.6 * SS))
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
    STRIP_BG = "#12080b"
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
        self.slide_fade = bool(app.cfg.get("slide_fade", True))      # weiche Überblendung zwischen den Bildern
        self._fade_job = None
        self._fade_state = None
        self._fade_photo = None
        self._seq, self._seq_pos = [], 0
        self._slide_job = self._bar_job = self._toast_job = None
        self._last_step = 0.0
        self._moved = False
        self._tip = ""

        self.win = tk.Toplevel(app.root)
        self.win.configure(bg="#000000")
        try:
            self.win.attributes("-alpha", 0.0)          # wird nach dem Laden weich eingeblendet
        except tk.TclError:
            pass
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
        w.bind("<KeyPress-t>", lambda e: self.app._ask_tags([self.paths[self.index]], host=self))
        w.bind("<KeyPress-T>", lambda e: self.app._ask_tags([self.paths[self.index]], host=self))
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
        fade_window(self.win, 0.0, 1.0, 240)
        if not slideshow:
            app._record_view(self.paths[self.index])
        if slideshow:
            self.win.after(120, self.start_slideshow)

    # ── Buttonleiste ────────────────────────
    def _build_strip(self):
        app, px, bg = self.app, self.app.px, self.STRIP_BG
        self.strip_h = px(68)
        self.strip = tk.Frame(self.win, bg=bg, height=self.strip_h)
        self.strip.pack(side=tk.BOTTOM, fill=tk.X)
        self.strip.pack_propagate(False)
        self.status = tk.Label(self.strip, bg=bg, fg="#b89aa1", font=("Segoe UI", 9), anchor="w")
        self.status.place(x=px(16), rely=0.5, anchor="w")
        self.hint_lbl = tk.Label(self.strip, bg=bg, fg="#8a6f75", font=("Segoe UI", 9), anchor="e")
        self.hint_lbl.place(relx=1.0, x=-px(16), rely=0.5, anchor="e")
        self._lblfont = tkfont.Font(family="Segoe UI", size=9)
        self._status_text, self._status_fg = "", "#b89aa1"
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
            self._status_text, self._status_fg = text, "#f6dfe4"
        else:
            name = os.path.basename(self.paths[self.index]) if self.paths else ""
            self._status_text, self._status_fg = f"{name}   ({self.index + 1} / {len(self.paths)})", "#b89aa1"
        self._tip = text
        self._apply_labels()

    def _apply_labels(self):
        """Beschriftungen links/rechts der Leiste so kürzen, dass sie die Knöpfe nie überdecken."""
        px = self.app.px
        tb = self.tb_slide if self.slide_on else self.tb
        side = (self.strip.winfo_width() - tb.winfo_reqwidth()) // 2 - px(28)
        self.status.configure(text=_ellipsize(self._lblfont, self._status_text, side), fg=self._status_fg)
        hint = ("Klick = nächstes Bild   ·   Leertaste = Pause   ·   Rechtsklick = Menü" if self.slide_on
                else "Rechtsklick = Menü   ·   i = Infos   ·   H = Favorit   ·   T = Schlagwörter   ·   Esc = Schließen")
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
            self.app._record_view(self.paths[new])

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
                               outline="#7a2a38", tags="pausebadge")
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
        self._fade_cancel()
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
                               outline="#7a2a38", tags="toast")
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
        self._fade_cancel()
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
            self._fade_cancel()
            old = self._snapshot() if self.slide_fade else None
            if self._load(self._seq[pos]):
                self._render()
                if old is not None:
                    self._crossfade(old)
                if not auto:                              # nur bewusstes Weiterblättern zählt für den Verlauf
                    self.app._record_view(self.paths[self.index])
        self._slide_schedule()

    # ── Überblendung (Diashow) ──
    def _snapshot(self):
        """Die aktuelle Anzeige als Bild in Fenstergröße (in der Diashow ist das Bild immer eingepasst)."""
        if self.img is None:
            return None
        cw, ch = self._canvas_size()
        if cw < 10 or ch < 10:
            return None
        fc = self._fit_cache
        view = fc[2] if (fc is not None and fc[0] is self.img and fc[1] == (cw, ch)) else fit_view(self.img, cw, ch)
        out = Image.new("RGB", (cw, ch), (0, 0, 0))
        out.paste(view, ((cw - view.width) // 2, (ch - view.height) // 2), view if view.mode == "RGBA" else None)
        return out

    def _crossfade(self, old, ms=450):
        new = self._snapshot()
        if new is None or new.size != old.size:
            return
        steps = 8 if new.width * new.height <= 4_200_000 else 5     # 4K: weniger, dafür flüssige Schritte
        self._fade_photo = ImageTk.PhotoImage(old)
        c = self.canvas
        c.delete("fade")
        c.create_image(0, 0, image=self._fade_photo, anchor="nw", tags="fade")
        for tag in ("fade", "pausebadge", "toast"):
            c.tag_raise(tag)
        self._fade_state = (old, new, 1, steps, max(16, ms // steps))
        self._fade_job = self.win.after(16, self._fade_tick)

    def _fade_tick(self):
        self._fade_job = None
        if self._closed or self._fade_state is None:
            return
        old, new, i, n, dt = self._fade_state
        try:
            self._fade_photo.paste(Image.blend(old, new, _ease(i / n)))
        except (tk.TclError, ValueError):
            self._fade_cancel()
            return
        if i < n:
            self._fade_state = (old, new, i + 1, n, dt)
            self._fade_job = self.win.after(dt, self._fade_tick)
        else:
            self._fade_cancel()

    def _fade_cancel(self):
        if self._fade_job is not None:
            try:
                self.win.after_cancel(self._fade_job)
            except tk.TclError:
                pass
            self._fade_job = None
        self._fade_state = None
        self._fade_photo = None
        try:
            self.canvas.delete("fade")
        except tk.TclError:
            pass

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
            dict(label="Weiche Überblendung", checked=self.slide_fade,
                 cmd=lambda: self._set_flag("slide_fade", not self.slide_fade)),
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
        self._fade_cancel()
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
    QUEUE_BYTES = 240_000_000      # 4K: ~7 Bilder Vorrat (vorher nur 4 → bei kurzen Lastspitzen Ruckler)
    BUDGET_TK = 2_300_000          # Pixel pro Bild, die Tk noch flüssig zeichnet
    BUDGET_GDI = 8_900_000         # … bei direkter GDI-Ausgabe: volle 4K-Auflösung 1:1 (nur bei Bedarf weniger)
    AUDIO_CLASS = AudioOut         # für Tests austauschbar
    INTERP_UP = _interp("BICUBIC")     # Vergrößern (SD/HD auf großen Bildschirm): scharf, kaum teurer
    INTERP_DOWN = _interp("AREA")      # Verkleinern (4K im Fenster): flimmerfrei, ohne Treppen

    def __init__(self, path, with_audio=True, hw=True):
        if av is None:
            raise RuntimeError("PyAV ist nicht installiert (pip install av)")
        self.path = path
        self.hw = ""                     # Name des Hardware-Dekoders ("" = Software)
        self._dec_errors = 0
        self.container = av_open_raw(path)
        try:
            self.vs = self.container.streams.video[0]
        except IndexError:
            self.container.close()
            raise ValueError("Die Datei enthält keine Videospur.")
        if hw:
            cc = self.vs.codec_context
            hwct, dev = open_hw_container(path, cc.name, self.vs.width or cc.width or 0,
                                          self.vs.height or cc.height or 0)
            if hwct is not None:
                self.container.close()
                self.container, self.hw = hwct, dev
                self.vs = self.container.streams.video[0]
        self._software_threads()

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

    def _software_threads(self):
        for obj in (self.vs, self.vs.codec_context):
            try:
                obj.thread_type = "AUTO"                 # Bild- und Slice-Threads: alle CPU-Kerne
                break
            except Exception:
                continue

    def decoder_text(self):
        if self.hw:
            return f"Hardware ({self.hw})"
        return f"Software ({os.cpu_count() or '?'} Threads)"

    def _fallback_to_software(self):
        """Hardware-Dekoder streikt mitten im Video → Datei per Software neu öffnen (Reader-Thread)."""
        _HW_FAILED.add((self.hw, self.vs.codec_context.name))
        try:
            self.container.close()
        except Exception:
            pass
        self.container = av_open_raw(self.path)
        self.vs = self.container.streams.video[0]
        self._software_threads()
        if self.as_ is not None:
            self.as_ = self.container.streams.audio[0]
        self.hw = ""
        self._resampler = None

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
                    self._set_skip(t > 0.5)               # bis zum Ziel: B-Bilder gar nicht erst dekodieren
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
                    self._dec_errors += 1             # beschädigtes Paket überspringen …
                    if self.hw and self._dec_errors >= 12 and packet.stream.type == "video":
                        # … streikt dagegen der Hardware-Dekoder: per Software an derselben Stelle weiter
                        self._fallback_to_software()
                        streams = [self.vs] + ([self.as_] if self.as_ is not None else [])
                        resume = last_t if last_t is not None else skip_until
                        with self._lock:
                            self._seek_req = (gen, max(0.0, resume))
                    continue
                if packet.stream.type == "video":
                    self._dec_errors = 0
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

    _skipping = False

    def _set_skip(self, on):
        """Nach einem Sprung: bis zum Ziel nur Bilder dekodieren, auf die andere aufbauen (I/P). B-Bilder vor dem
        Ziel würden ohnehin verworfen – das spart beim Spulen (Mausrad) je nach Video 30–60 % Rechenzeit."""
        if on == self._skipping:
            return
        try:
            self.vs.codec_context.skip_frame = "NONREF" if on else "DEFAULT"
            self._skipping = on
        except Exception:
            self._skipping = False

    def _on_video(self, frame, gen, skip_until, last_t):
        t = frame.time
        t = (t - self.t0) if t is not None else None
        if t is None:
            t = (last_t + 1.0 / self.fps) if last_t is not None else skip_until
        if self._skipping and t >= skip_until - 3.5 / self.fps:
            self._set_skip(False)                       # kurz vor dem Ziel wieder alle Bilder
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
        interp = self.INTERP_DOWN if pw * ph < frame.width * frame.height else self.INTERP_UP
        if mode == "bgra":
            f2 = frame.reformat(width=pw, height=ph, format="bgra", interpolation=interp)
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
            payload = _rotate_image(frame.reformat(width=pw, height=ph, format="rgb24", interpolation=interp).to_image(),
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

    def __init__(self, parent, kind, size, command, bg, fg="#ecd6db", hover="#ffffff"):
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

    def __init__(self, parent, height, on_change=None, on_commit=None, bg="#12080b",
                 track="#4a2a30", fill="#d7263d", knob="#ffffff", thick=4, radius=7):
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

    Leertaste = Pause/Weiter, ← → oder Mausrad = 5 s springen (Umschalt = 30 s), ↑ ↓ / Strg+Mausrad = Lautstärke,
    M = Ton aus, F / Doppelklick = Vollbild, Bild↑/Bild↓ = vorheriges/nächstes Medium,
    I = Infos, Esc = Schließen."""
    BAR_BG = "#12080b"

    def __init__(self, app, paths, index):
        self.app, self.paths, self.index = app, paths, index
        self.win = None
        self._job = None
        self._closed = False
        try:
            self.volume = clamp(float(app.cfg.get("volume", 0.8)), 0.0, 1.0)
        except (TypeError, ValueError):
            self.volume = 0.8
        self.engine = VideoEngine(paths[index], hw=bool(app.cfg.get("hw_video", True)))   # wirft bei Fehlern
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
        self._wheel_target = None        # Ziel beim Spulen mit dem Mausrad (mehrere Rasten = ein Sprung)
        self._wheel_t = 0.0
        self._wheel_job = None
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
                        ("<t>", lambda e: self.app._ask_tags([self.paths[self.index]], host=self)),
                        ("<T>", lambda e: self.app._ask_tags([self.paths[self.index]], host=self)),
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
        self.win.bind("<MouseWheel>", self._on_wheel)          # Mausrad = 5 s spulen, Strg+Mausrad = Lautstärke
        self.win.bind("<Button-4>", self._on_wheel)
        self.win.bind("<Button-5>", self._on_wheel)

        self._update_target()
        eng.play()
        app._record_view(paths[index])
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
        self.time_lbl = tk.Label(row1, text="0:00", bg=bg, fg="#e0c9ce", font=("Segoe UI", 10),
                                 width=7, anchor="w")
        self.time_lbl.pack(side=tk.LEFT)
        self.dur_lbl = tk.Label(row1, text="0:00", bg=bg, fg="#e0c9ce", font=("Segoe UI", 10),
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
        self.title_lbl = tk.Label(self.win, text=name, bg="#12080b", fg="#ffffff",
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
        allowed = bool(self.app.cfg.get("gdi_video", True)) and not os.environ.get("HAPPYVIEW_NO_GDI")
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
        return (f"Dekoder: {eng.decoder_text()}   Codec: {eng.vs.codec_context.name}\n"
                f"Ausgabe: {mode}\n"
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
        if not self._seeking and self._wheel_job is None:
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
        y = self.app.px(60)
        if self._stats_on and self.stats_lbl.winfo_ismapped():        # nicht über die Statistik legen
            y = max(y, self.stats_lbl.winfo_y() + self.stats_lbl.winfo_height() + self.app.px(8))
        self.toast.place(relx=0.5, y=y, anchor="n")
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

    WHEEL_STEP = 5.0                     # Sekunden je Mausrad-Raste (wie in LocalTune)

    def _on_wheel(self, event):
        """Mausrad: hoch = 5 s vor, runter = 5 s zurück. Über dem Lautstärkeregler oder mit Strg: Lautstärke."""
        num, delta = getattr(event, "num", 0), getattr(event, "delta", 0)
        if num not in (4, 5) and not delta:
            return
        up = num == 4 or delta > 0
        notches = max(1, abs(delta) // 120) if delta else 1
        try:
            w = self.win.winfo_containing(event.x_root, event.y_root)
        except (tk.TclError, KeyError):
            w = None
        if event.state & 0x0004 or w in (self.vol_bar, self.btn_vol):
            self.change_volume((0.05 if up else -0.05) * notches)
            return
        self.wheel_seek((self.WHEEL_STEP if up else -self.WHEEL_STEP) * notches)

    def wheel_seek(self, delta):
        """Schnelles Drehen wird zusammengefasst: Anzeige sofort, gesprungen wird nach kurzer Ruhe (ein Sprung
        statt vieler – bei 4K mit langen Keyframe-Abständen spürbar schneller)."""
        eng = self.engine
        now = time.monotonic()
        pending = self._wheel_target is not None and (self._wheel_job is not None or now - self._wheel_t < 0.5)
        base = self._wheel_target if pending else eng.position()
        end = max(0.0, eng.duration - 0.2) if eng.duration else None
        target = max(0.0, base + delta)
        if end is not None:
            target = min(target, end)
        self._wheel_target, self._wheel_t = target, now
        self._show_bar()
        if eng.duration:
            self.seek_bar.set_value(target / eng.duration)
        self.time_lbl.configure(text=fmt_duration(target))
        self.toast_show(f"{'⏩' if delta > 0 else '⏪'}  {fmt_duration(target)} / {fmt_duration(eng.duration)}", 900)
        if self._wheel_job is not None:
            self.win.after_cancel(self._wheel_job)
        self._wheel_job = self.win.after(120, self._wheel_commit)

    def _wheel_commit(self):
        self._wheel_job = None
        if self._closed or self._wheel_target is None:
            return
        self.seek_to(self._wheel_target)
        self._wheel_t = time.monotonic()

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
        if self._wheel_job is not None and self.win is not None:
            try:
                self.win.after_cancel(self._wheel_job)
            except tk.TclError:
                pass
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
def apply_window_geometry(root, cfg):
    """Fenstergröße aus der Konfiguration (logische Pixel), mittig auf dem Bildschirm."""
    scale = ui_scale_of(root)

    def px(v):
        return max(1, int(round(v * scale)))

    def num(key, default):
        try:
            return clamp(int(cfg.get(key, default)), 300, 10000)
        except (TypeError, ValueError):
            return default
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    w = min(px(num("window_width", 1400)), sw - px(40))
    h = min(px(num("window_height", 900)), sh - px(80))
    x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 2 - px(20))
    root.geometry(f"{w}x{h}+{x}+{y}")
    root.minsize(min(px(900), sw), min(px(550), sh))


class HappyViewApp:
    MARGIN = 12          # logische Pixel
    GAP = 6
    BUFFER_ROWS = 2      # Zeilen über/unter dem sichtbaren Bereich, die vorgeladen werden
    CACHE_LIMIT = 900    # maximal gehaltene Vorschaubilder

    def __init__(self, root, pin_store=None):
        self.root = root
        self.cfg = load_config()
        self.pins = pin_store or PinStore()
        self.playlists = PlaylistStore()
        self.tags = TagStore()
        self.history = HistoryStore()
        self._hist = None               # "recent" (zuletzt verwendet) / "top" (häufig geschaut) / None
        self._hist_save_job = None
        self.backups = Backups(self.cfg.get("backup_dir") or None)
        self._pl_id = None              # Id der gerade angezeigten Playlist (None = keine)
        self._tag = None                # angezeigtes Schlagwort (None = keins)
        self._search = ""               # aktiver Suchtext
        self._search_job = None
        self._hay_cache = None
        self._multi = {}                # Mehrfachauswahl (Strg/Umschalt+Klick): pfad -> None (Reihenfolge bleibt)
        self._drag = None               # laufendes Ziehen aus dem Raster (Drag & Drop in Playlisten)
        self._drag_start = None
        self._locked = False
        self._lockscreen = None
        self._last_input = time.monotonic()
        try:
            sys.setswitchinterval(float(os.environ.get("HAPPYVIEW_SWITCH", "0.002")))   # Oberfläche kommt bei Hintergrundarbeit schneller an die Reihe
        except (ValueError, OverflowError):
            pass
        self.theme = self.cfg["theme"] if self.cfg.get("theme") in THEMES else DEFAULT_THEME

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
                          or bool(os.environ.get("HAPPYVIEW_READONLY")))
        self.cache = None
        self._cache_note = ""
        if self.cfg.get("use_cache", True) and not os.environ.get("HAPPYVIEW_NO_CACHE"):
            try:
                cache = MediaCache(limit_mb=self.cfg.get("cache_limit_mb", 2048), key=self.pins.cache_key())
            except Exception as ex:
                cache = None
                self._cache_note = str(ex)
            self.cache = cache if (cache is not None and cache.ok) else None
            if self.cache is None:
                if AESGCM is None:
                    self._cache_note = ("Vorschau-Zwischenspeicher ist aus, weil das Paket „cryptography“ fehlt "
                                        "(py -m pip install cryptography). Ohne Verschlüsselung speichert HappyView "
                                        "keine Vorschaubilder.")
                else:
                    self._cache_note = "Vorschau-Zwischenspeicher nicht verfügbar: " + (
                        self._cache_note or (cache.error if cache is not None else "") or "unbekannter Fehler")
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
        self.root.title(self._title())
        if not root.winfo_ismapped():                   # nach dem Sperrbildschirm bleibt das Fenster, wo es ist
            apply_window_geometry(root, self.cfg)

        self._build_ui()
        self._apply_theme()
        self._bind_events()
        self._update_search_hint()
        self._load_folders()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(25, self._poll)
        self.root.after(1200, self._shell_integration)
        self.root.after(15000, self._idle_check)
        self.root.after(20000, self._backup_tick)
        self.root.after(900, self._check_corrupt)
        if self._cache_note:
            self.root.after(1500, lambda: self._show_toast(self._cache_note, 10000))

    # ── Helfer ───────────────────────────────
    def _title(self):
        return APP_NAME + ("  –  schreibgeschützt" if self.read_only else "")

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
        for btn in (self.theme_btn, self.lock_btn, self.info_btn, self.slide_btn, self.add_folder_btn, self.refresh_btn):
            btn.configure(bg=t["button_bg"], fg=t["button_fg"],
                          activebackground=t["hover"], activeforeground=t["button_fg"],
                          disabledforeground=t["fg_secondary"])
        self.theme_btn.configure(text=THEME_LABEL.get(self.theme, self.theme))
        self.size_scale.configure(bg=t["bg_secondary"], fg=t["fg"],
                                  troughcolor=t["bg_tertiary"], activebackground=t["accent"])

        self.sidebar.configure(bg=t["sidebar_bg"])
        self.sidebar_header.configure(bg=t["sidebar_bg"])
        self.sidebar_header.itemconfigure("hdr", fill=t["fg"])
        self.search_box.configure(bg=t["bg_tertiary"], highlightbackground=t["border"], highlightcolor=t["accent"])
        self.search_entry.configure(bg=t["bg_tertiary"], fg=t["fg"], insertbackground=t["fg"],
                                    selectbackground=t["selection"], selectforeground=t["fg"])
        for w in (self.search_icon, self.search_hint):
            w.configure(bg=t["bg_tertiary"], fg=t["fg_secondary"])
        self.search_clear.configure(bg=t["bg_tertiary"], fg=t["fg_secondary"])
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
        key = (self.theme, rw, rh)
        if self._bg_key != key:
            self._bg_big = theme_gradient(self.theme, (rw, rh))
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

        self.title_lbl = tk.Label(self.toolbar, text="🌹  " + APP_NAME,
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

        self.lock_btn = tk.Button(
            self.toolbar, text="⚙  Extras ▾", font=("Segoe UI", 9), command=self._lock_menu,
            relief=tk.FLAT, padx=px(10), pady=px(4), bd=0)
        self.lock_btn.pack(side=tk.RIGHT, padx=px(2), pady=px(8))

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

        self.sidebar_header = tk.Canvas(self.sidebar, height=px(84), highlightthickness=0, bd=0)
        self.sidebar_header.create_text(px(14), px(68), text="Ordner", anchor="w", tags="hdr",
                                        font=("Segoe UI", 11, "bold"))
        self.sidebar_header.pack(fill=tk.X)
        # Suchfeld (Name, Ordner, #Schlagwort) – mit Platzhaltertext und ✕ zum Leeren
        self.search_var = tk.StringVar()
        self.search_box = tk.Frame(self.sidebar_header, bd=0, highlightthickness=1)
        self.search_icon = tk.Label(self.search_box, text="🔍", font=("Segoe UI", 9), bd=0)
        self.search_icon.pack(side=tk.LEFT, padx=(px(6), 0))
        self.search_entry = tk.Entry(self.search_box, textvariable=self.search_var, font=("Segoe UI", 10),
                                     relief=tk.FLAT, bd=0, highlightthickness=0)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=px(6), ipady=px(4))
        self.search_clear = tk.Label(self.search_box, text="✕", font=("Segoe UI", 9), bd=0, cursor="hand2")
        self.search_hint = tk.Label(self.search_box, text="Name, Ordner oder #Schlagwort",
                                    font=("Segoe UI", 9), bd=0, cursor="xterm")
        self._search_item = self.sidebar_header.create_window(px(12), px(10), window=self.search_box, anchor="nw",
                                                              width=px(236))
        self.sidebar_header.bind("<Configure>", lambda e: (
            self.sidebar_header.itemconfigure(self._search_item, width=max(px(80), e.width - px(24))),
            self._schedule_backgrounds()))
        self.search_var.trace_add("write", lambda *a: self._on_search_typed())
        self.search_entry.bind("<FocusIn>", lambda e: self._update_search_hint())
        self.search_entry.bind("<FocusOut>", lambda e: self._update_search_hint())
        self.search_entry.bind("<Escape>", lambda e: (self._clear_search(), self.canvas.focus_set(), "break")[-1])
        self.search_entry.bind("<Return>", lambda e: (self._apply_search(), "break")[-1])
        self.search_entry.bind("<Down>", lambda e: (self.canvas.focus_set(), "break")[-1])
        self.search_hint.bind("<Button-1>", lambda e: self.search_entry.focus_set())
        self.search_clear.bind("<Button-1>", lambda e: self._clear_search())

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
        self._folder_canvas.bind("<Button-3>", self._on_sidebar_context)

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
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<Button-3>", self._on_canvas_context)
        if sys.platform == "darwin":
            self.canvas.bind("<Button-2>", self._on_canvas_context)
        self.root.bind_all("<ButtonPress>", self._on_any_press, add="+")     # Menü per Klick daneben schließen
        for seq in ("<Any-KeyPress>", "<Motion>", "<ButtonPress>"):           # für die automatische Sperre
            self.root.bind_all(seq, self._touch, add="+")

        def key(seq, fn):
            """Tastenkürzel des Hauptfensters – wirkungslos im gesperrten Zustand (dort tippt man die PIN) und
            solange in ein Eingabefeld (Suche) getippt wird."""
            def handler(_e):
                if not self._locked and not self._typing():
                    fn()
            self.root.bind(seq, handler)
        key("<Delete>", self._on_key_delete)
        key("<Control-c>", self._on_key_copy)
        key("<F5>", self._start_slideshow_from_grid)
        key("<Control-r>", self._refresh)
        key("<Control-Shift-R>", self._refresh_menu_clear)
        key("<Control-a>", self._select_all)
        key("<Escape>", self._on_key_escape)
        key("<Control-n>", lambda: self._new_playlist())
        key("<KeyPress-t>", self._tag_selected)
        key("<KeyPress-T>", self._tag_selected)
        self.root.bind("<Control-f>", lambda e: None if self._locked else self._focus_search())
        self.root.bind_all("<Control-l>", lambda e: self.lock())
        self.root.bind_all("<Control-L>", lambda e: self.lock())
        self.root.bind("<Unmap>", self._on_unmap, add="+")

        self.timeline.bind("<Configure>", self._on_timeline_configure)
        self.timeline.bind("<ButtonPress-1>", self._tl_press)
        self.timeline.bind("<B1-Motion>", self._tl_motion)
        self.timeline.bind("<ButtonRelease-1>", self._tl_release)
        self.timeline.bind("<Motion>", self._tl_hover)
        self.timeline.bind("<Leave>", self._tl_leave)

        # Ein globaler Mausrad-Handler (entscheidet selbst, wo der Mauszeiger ist)
        self.root.bind_all("<MouseWheel>", self._on_wheel)
        self.root.bind_all("<Button-4>", self._on_wheel)   # Linux
        self.root.bind_all("<Button-5>", self._on_wheel)

        key("<Prior>", lambda: self._scroll_by(-self.canvas.winfo_height() * 0.9))
        key("<Next>", lambda: self._scroll_by(self.canvas.winfo_height() * 0.9))
        key("<Home>", lambda: self.canvas.yview_moveto(0))
        key("<End>", lambda: self.canvas.yview_moveto(1))

    # ── Sperre (PIN) ─────────────────────────
    AUTO_LOCK_STEPS = (0, 5, 10, 15, 30, 60)

    def _auto_lock_min(self):
        try:
            v = int(self.cfg.get("auto_lock_min", 10))
        except (TypeError, ValueError):
            v = 10
        return v if v in self.AUTO_LOCK_STEPS else 10

    def _touch(self, _event=None):
        self._last_input = time.monotonic()

    def _media_running(self):
        """Läuft gerade ein Video oder eine Diashow? (dann wird nicht automatisch gesperrt)"""
        v = self._viewer if self._viewer_alive() else None
        if isinstance(v, VideoPlayer):
            return v.engine.want_play and not v._ended
        if isinstance(v, ImageViewer):
            return v.slide_on and not v.slide_paused
        return False

    def _idle_check(self):
        if self._closing:
            return
        mins = self._auto_lock_min()
        if mins and not self._locked and time.monotonic() - self._last_input > mins * 60:
            if self._media_running():
                self._last_input = time.monotonic()
            else:
                self.lock()
        try:
            self.root.after(15000, self._idle_check)
        except tk.TclError:
            pass

    def _on_unmap(self, event):
        if event.widget is self.root and self.cfg.get("lock_on_minimize") and not self._locked:
            self.root.after(80, self._lock_if_iconic)

    def _lock_if_iconic(self):
        try:
            if self.root.state() == "iconic":
                self.lock()
        except tk.TclError:
            pass

    def _hide_everything(self):
        """Vor dem Sperren: Vollbild/Player, Info-Fenster, Menüs, Hinweise und Dialoge schließen."""
        self._cancel_drag()
        self._close_menu()
        self._tl_tip_hide()
        self._close_toast()
        if self._viewer is not None:
            try:
                self._viewer._shutdown()
            except Exception:
                pass
            self._viewer_closed(None)
        for w in self.root.winfo_children():
            if isinstance(w, tk.Toplevel):
                try:
                    w.destroy()
                except tk.TclError:
                    pass

    def lock(self, mode="unlock"):
        """Sperrbildschirm zeigen (Strg+L, automatisch, Menü). mode="verify": PIN ändern."""
        if self._locked or self._closing:
            return
        if not self.pins.is_set:
            mode = "setup"
        self._hide_everything()
        self._locked = True
        if mode != "verify":
            self.root.title(APP_NAME + "  –  gesperrt")
        self._lockscreen = LockScreen(self.root, self.pins, mode, self._lock_done, theme=self.theme)

    def change_pin(self):
        self.lock(mode="verify")

    def _lock_done(self, ok, message=None):
        self._lockscreen = None
        self._locked = False
        self._last_input = time.monotonic()
        self.root.title(self._title())
        try:
            self.root.focus_force()
        except tk.TclError:
            pass
        fade_window(self.root, 0.0, 1.0, 320)
        if message:
            self._show_toast(message, 4500)

    def _lock_menu(self):
        mins = self._auto_lock_min()
        sub = [dict(label="Aus" if m == 0 else f"nach {m} Minuten ohne Eingabe", checked=(m == mins),
                    cmd=lambda v=m: self._set_cfg("auto_lock_min", v)) for m in self.AUTO_LOCK_STEPS]
        last = self.backups.last_time()
        cache = ("Zwischenspeicher: verschlüsselt (AES-256)" if self.cache is not None
                 else "Zwischenspeicher: aus (nichts gespeichert)")
        items = [dict(label="🔒  Jetzt sperren   (Strg+L)", cmd=self.lock),
                 dict(label="PIN ändern …", cmd=self.change_pin),
                 dict(label=f"Nächste PIN-Erinnerung: {fmt_date(self.pins.remind_on) or '–'}", enabled=False),
                 dict(label="Automatisch sperren", sub=sub),
                 dict(label="Beim Minimieren sperren", checked=bool(self.cfg.get("lock_on_minimize")),
                      cmd=lambda: self._set_cfg("lock_on_minimize", not self.cfg.get("lock_on_minimize"))),
                 dict(sep=True)] + self._history_menu_items() + [
                 dict(sep=True),
                 dict(label="Jetzt sichern", cmd=self._backup_now),
                 dict(label="Sicherung wiederherstellen", sub=self._backup_menu_items()),
                 dict(label="Sicherungsordner öffnen", cmd=self._open_backup_dir),
                 dict(label="Sicherungsordner ändern …", cmd=self._choose_backup_dir),
                 dict(label="Letzte Sicherung: " + (f"{last:%d.%m.%Y  %H:%M}" if last else "noch keine"),
                      enabled=False),
                 dict(sep=True),
                 dict(label="Hardware-Videodekodierung (Grafikkarte)", checked=bool(self.cfg.get("hw_video", True)),
                      cmd=lambda: self._set_cfg("hw_video", not self.cfg.get("hw_video", True))),
                 dict(label=cache, enabled=False),
                 dict(label="Zwischenspeicher leeren …", enabled=self.cache is not None,
                      cmd=self._refresh_menu_clear)]
        b = self.lock_btn
        self._popup_menu(items, b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def _set_cfg(self, key, value):
        self.cfg[key] = value
        save_config(self.cfg)

    # ── Verlauf (Zuletzt verwendet / Häufig geschaut) ──
    def _record_view(self, path):
        """Wird beim Öffnen und Weiterblättern im Vollbild/Player aufgerufen (nicht von der Auto-Diashow)."""
        if self.cfg.get("history_off") or not path:
            return
        self.history.record(path)
        if self._hist is not None:
            self._fav_dirty = True                      # Reihenfolge der Verlaufsansicht nach dem Schließen auffrischen
        self._history_save_soon()

    def _history_save_soon(self, delay=2500):
        if self._hist_save_job is not None:
            try:
                self.root.after_cancel(self._hist_save_job)
            except tk.TclError:
                pass
        self._hist_save_job = self.root.after(delay, self._history_save_now)

    def _history_save_now(self):
        self._hist_save_job = None
        if not self.history.save():
            log_error("Verlauf konnte nicht gespeichert werden: " + self.history.error)

    def _remove_from_history(self, paths):
        n = self.history.remove(paths)
        self._multi = {}
        if n:
            self._history_save_now()
            self._rebuild_sidebar()
            self._refresh_fav_view()
            self._notify(f"{fmt_n(n)} {'Eintrag' if n == 1 else 'Einträge'} aus dem Verlauf entfernt "
                         "(die Dateien bleiben erhalten).")

    def _clear_history(self):
        if not self.history.files:
            return
        if not messagebox.askyesno("Verlauf leeren", "„Zuletzt verwendet“ und „Häufig geschaut“ komplett leeren?\n\n"
                                   "Die Dateien selbst bleiben unverändert.", parent=self.root):
            return
        self.history.clear()
        self._history_save_now()
        self._rebuild_sidebar()
        if self._hist is not None:
            self._refresh_fav_view()

    def _toggle_history(self):
        off = not self.cfg.get("history_off")
        self._set_cfg("history_off", off)
        self._rebuild_sidebar()
        if off and self.history.files and messagebox.askyesno(
                "Verlauf ausgeschaltet", "Es wird nichts mehr aufgezeichnet.\n\nDen bisherigen Verlauf auch löschen?",
                parent=self.root):
            self.history.clear()
            self._history_save_now()
            self._rebuild_sidebar()
            if self._hist is not None:
                self._refresh_fav_view()

    def _hist_slideshow(self, kind):
        self._set_view(hist=kind)
        if self._hist == kind:
            self.selected_path = None
            self._start_slideshow_from_grid()

    def _history_menu_items(self):
        return [dict(label="Verlauf aufzeichnen (Zuletzt verwendet / Häufig geschaut)",
                     checked=not self.cfg.get("history_off"), cmd=self._toggle_history),
                dict(label="Verlauf leeren …", enabled=bool(self.history.files), cmd=self._clear_history)]

    # ── Suche ────────────────────────────────
    def _typing(self):
        try:
            return isinstance(self.root.focus_get(), tk.Entry)
        except (KeyError, tk.TclError):
            return False

    def _focus_search(self):
        if self._viewer_alive():
            return
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def _update_search_hint(self):
        px = self.px
        has_text = bool(self.search_var.get())
        try:
            focused = self.root.focus_get() is self.search_entry
        except (KeyError, tk.TclError):
            focused = False
        if has_text or focused:
            self.search_hint.place_forget()
        else:
            self.search_hint.place(in_=self.search_entry, x=0, rely=0.5, anchor="w")
        if has_text:
            if not self.search_clear.winfo_manager():
                self.search_clear.pack(side=tk.RIGHT, padx=(0, px(8)))
        else:
            self.search_clear.pack_forget()

    def _on_search_typed(self):
        self._update_search_hint()
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(280, self._apply_search)       # erst suchen, wenn kurz Ruhe ist

    def _apply_search(self):
        if self._search_job is not None:
            try:
                self.root.after_cancel(self._search_job)
            except tk.TclError:
                pass
            self._search_job = None
        text = " ".join(self.search_var.get().split())
        if text == self._search or self._locked or self._viewer_alive():
            return
        m = self._full_model()                          # vor dem Umschalten (hängt von der bisherigen Ansicht ab)
        self._search = text
        self._multi = {}
        if m is None:                                   # Bestand wird noch geladen → wirkt beim Eintreffen
            self._update_count()
            return
        self._show_model(self._view_of(m), True, reset=True)
        if self.selected_path and self.selected_path not in self._idx_of:
            self.selected_path = None
            self.info_btn.configure(state=tk.DISABLED)

    def _clear_search(self, apply=True):
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        if self.search_var.get():
            self.search_var.set("")
            if self._search_job is not None:
                self.root.after_cancel(self._search_job)
                self._search_job = None
        if apply:
            self._apply_search()
        else:                                           # der Aufrufer baut die Ansicht selbst neu
            self._search = ""
        self._update_search_hint()

    # ── Schlagwörter ─────────────────────────
    def _tags_changed(self, host=None):
        if self.tags.error:
            self._error("Schlagwörter", "Die Schlagwörter konnten nicht gespeichert werden:\n" + self.tags.error)
        self._rebuild_sidebar()
        if self._info_alive() and self._info_path:
            self._fill_info(self._info_path)
        if self._tag is not None and not self.tags.paths_with(self._tag):
            if self._viewer_alive():
                self._fav_dirty = True
            else:
                self._set_view()                        # Schlagwort gibt es nicht mehr → zurück zu allem
                return
        if self._tag is not None or self._search:
            if self._viewer_alive():
                self._fav_dirty = True                  # Ansicht nach dem Schließen des Vollbilds auffrischen
            else:
                self._refresh_fav_view()

    def _tag_selected(self):
        if self._viewer_alive():
            return
        paths = self._marked_paths(self.selected_path) if self.selected_path else self._marked_paths()
        if paths:
            self._ask_tags(paths)

    def _ask_tags(self, paths, host=None):
        """Schlagwörter eingeben (Komma trennt). Eine Datei: Liste wird bearbeitet (auch Entfernen möglich);
        mehrere Dateien: die eingegebenen Schlagwörter kommen dazu."""
        if not paths:
            return
        single = len(paths) == 1
        cur = self.tags.tags_of(paths[0]) if single else []
        known = list(self.tags.counts())[:14]
        what = f"„{os.path.basename(paths[0])}“" if single else f"{fmt_n(len(paths))} Dateien"
        prompt = f"Schlagwörter für {what} – mehrere mit Komma trennen."
        if not single:
            prompt += " Sie werden zu den vorhandenen hinzugefügt."
        if known:
            prompt += "\n\nVorhanden: " + ", ".join(known) + (" …" if len(self.tags.counts()) > 14 else "")
        parent = host.win if host is not None else self.root
        text = ask_text(parent, "Schlagwörter", prompt, initial=", ".join(cur), theme=self.theme,
                        ok_text="Speichern", allow_empty=single)
        if host is not None:
            try:
                host.win.focus_force()
            except tk.TclError:
                pass
        if text is None:
            return
        new = [self.tags.canonical(t) for t in split_tags(text)]
        if single:
            drop = [t for t in cur if t.casefold() not in {n.casefold() for n in new}]
            if drop:
                self.tags.remove(paths, drop)
        n = self.tags.add(paths, new) if new else 0
        if single:
            msg = "Schlagwörter: " + (", ".join(new) if new else "keine")
        else:
            msg = f"{', '.join(new)} an {fmt_n(n)} {'Datei' if n == 1 else 'Dateien'} vergeben"
        self._tags_changed(host)
        self._notify(msg + ".", host)

    def _add_tags(self, paths, tags, host=None):
        n = self.tags.add(paths, tags)
        tag = self.tags.canonical(tags[0]) if tags else ""
        self._tags_changed(host)
        self._notify(f"Schlagwort „{tag}“ an {fmt_n(n)} {'Datei' if n == 1 else 'Dateien'} vergeben." if n
                     else f"Schon mit „{tag}“ verschlagwortet.", host)

    def _remove_tags(self, paths, tags, host=None):
        n = self.tags.remove(paths, tags)
        self._multi = {} if self._tag is not None else self._multi
        self._tags_changed(host)
        self._notify(f"Schlagwort „{tags[0]}“ bei {fmt_n(n)} {'Datei' if n == 1 else 'Dateien'} entfernt "
                     "(die Dateien bleiben erhalten).", host)

    def _rename_tag(self, tag):
        name = ask_text(self.root, "Schlagwort umbenennen",
                        f"Neuer Name für „{tag}“ (ein vorhandener Name führt beide zusammen):",
                        initial=tag, theme=self.theme)
        new = clean_tag(name or "")
        if not new or new == tag:
            return
        self.tags.rename(tag, new)
        if self._tag is not None and self._tag.casefold() == tag.casefold():
            self._tag = self.tags.canonical(new)
        self._tags_changed()

    def _delete_tag(self, tag):
        n = len(self.tags.paths_with(tag))
        if not messagebox.askyesno("Schlagwort entfernen",
                                   f"Schlagwort „{tag}“ bei {fmt_n(n)} {'Datei' if n == 1 else 'Dateien'} entfernen?\n\n"
                                   "Die Dateien selbst bleiben unverändert.", parent=self.root):
            return
        if self._tag is not None and self._tag.casefold() == tag.casefold():
            self._set_view()
        self.tags.delete(tag)
        self._tags_changed()

    def _tag_slideshow(self, tag):
        self._set_view(tag=tag)
        if self._tag is not None:
            self.selected_path = None
            self._start_slideshow_from_grid()

    def _tag_menu_items(self, targets, host=None):
        counts = self.tags.counts()
        have = [{t.casefold() for t in self.tags.tags_of(p)} for p in targets[:2000]]
        sub = []
        for tag in list(counts)[:30]:
            k = tag.casefold()
            on = bool(have) and all(k in h for h in have)
            sub.append(dict(label=tag, checked=on,
                            cmd=(lambda t=tag: self._remove_tags(targets, [t], host)) if on else
                                (lambda t=tag: self._add_tags(targets, [t], host))))
        if sub:
            sub.append(dict(sep=True))
        sub.append(dict(label="Schlagwörter eingeben …   (T)", cmd=lambda: self._ask_tags(targets, host)))
        return sub

    # ── Sicherung ────────────────────────────
    def _backup_tick(self):
        if self._closing:
            return
        last = self.backups.last_time()
        if last is None or (datetime.now() - last).total_seconds() >= BACKUP_EVERY:
            self._backup_now("täglich", quiet=True)
        try:
            self.root.after(3600 * 1000, self._backup_tick)
        except tk.TclError:
            pass

    def _backup_now(self, reason="manuell", quiet=False):
        if self._fav_save_job is not None:
            self._save_favorites_now()
        path = self.backups.create(reason, force=not quiet)
        if quiet:
            if path is None and self.backups.error:
                log_error("Sicherung fehlgeschlagen: " + self.backups.error)
            return path
        if path:
            self._notify("Gesichert: " + os.path.basename(path))
        else:
            self._error("Sicherung", "Die Sicherung ist fehlgeschlagen:\n" + (self.backups.error or "unbekannt")
                        + "\n\nOrdner: " + self.backups.dir)
        return path

    def _restore_backup(self, path):
        man = self.backups.manifest(path)
        inh = man.get("inhalt", {})
        when = man.get("erstellt", "").replace("T", "  ")
        try:
            when = datetime.fromisoformat(man["erstellt"]).strftime("%d.%m.%Y  %H:%M")
        except (KeyError, ValueError):
            pass
        if not messagebox.askyesno(
                "Sicherung wiederherstellen",
                f"Stand vom {when} wiederherstellen?\n\n"
                f"  {fmt_n(inh.get('playlists', 0))} Playlisten\n  {fmt_n(inh.get('favoriten', 0))} Favoriten\n"
                f"  {fmt_n(inh.get('verschlagwortet', 0))} Dateien mit Schlagwörtern\n\n"
                "Playlisten, Favoriten und Schlagwörter werden ersetzt. Der jetzige Stand wird vorher automatisch "
                "gesichert. Ordner und Einstellungen bleiben, wie sie sind.", parent=self.root):
            return
        if self._fav_save_job is not None:
            self._save_favorites_now()
        try:
            self.backups.restore(path)
        except Exception as ex:
            self._error("Wiederherstellen", f"Die Sicherung konnte nicht gelesen werden:\n{ex}")
            return
        self._reload_user_data()
        self._notify(f"Stand vom {when} wiederhergestellt.")

    def _reload_user_data(self):
        """Playlisten, Favoriten und Schlagwörter neu laden (nach dem Wiederherstellen)."""
        self.playlists.load()
        self.tags.load()
        self.history.load()
        self._fav = load_favorites()
        if self._viewer_alive():
            self._viewer._shutdown()
            self._viewer_closed(None)
        self._pl_id, self._tag, self._fav_mode, self._hist = None, None, False, None
        m = self._full_model()
        if m is not None:
            self._reconcile_favs(m)
        self._set_view(force=True)
        self._rebuild_sidebar()
        self._clear_drawn()
        self._draw_visible()

    def _check_corrupt(self):
        """Beim Start beschädigt vorgefundene Dateien aus der letzten Sicherung holen (auf Nachfrage)."""
        bad = sorted(CORRUPT_FILES)
        CORRUPT_FILES.clear()
        if not bad or self._closing:
            return
        names = "\n".join("  " + os.path.basename(b) for b in bad)
        if not self.backups.list():
            self._error("Beschädigte Datei", f"Folgende Datei war beschädigt und wurde beiseitegelegt (.defekt):\n"
                                             f"{names}\n\nEs gibt noch keine Sicherung, aus der sie geholt werden kann.")
            return
        if not messagebox.askyesno("Beschädigte Datei",
                                   f"Folgende Datei war beschädigt:\n{names}\n\nAus der letzten Sicherung "
                                   "wiederherstellen?", parent=self.root):
            return
        restored = [b for b in bad if self.backups.restore_file(b)]
        if CONFIG_FILE in restored:
            self.cfg = load_config()
            self._load_folders()
        self._reload_user_data()
        self._notify(f"{len(restored)} von {len(bad)} Dateien aus der Sicherung wiederhergestellt.")

    def _choose_backup_dir(self):
        d = filedialog.askdirectory(title="Ordner für die Sicherungen wählen", initialdir=self.backups.dir,
                                    parent=self.root)
        if not d:
            return
        self.backups.dir = os.path.normpath(d)
        self.cfg["backup_dir"] = self.backups.dir
        save_config(self.cfg)
        self._backup_now("neuer Ordner")

    def _open_backup_dir(self):
        try:
            os.makedirs(self.backups.dir, exist_ok=True)
        except OSError:
            pass
        self._open_external(self.backups.dir)

    def _backup_menu_items(self):
        items = []
        for path, when in self.backups.list()[:15]:
            inh = self.backups.manifest(path).get("inhalt", {})
            label = (f"{when:%d.%m.%Y  %H:%M}   –   {inh.get('playlists', 0)} Playlisten, "
                     f"{inh.get('favoriten', 0)} Favoriten, {inh.get('verschlagwortet', 0)} verschlagwortet")
            items.append(dict(label=label, cmd=lambda p=path: self._restore_backup(p)))
        return items or [dict(label="(noch keine Sicherung)", enabled=False)]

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

    def _fit_text(self, text, maxw):
        font = self._sb_font
        if font.measure(text) <= maxw:
            return text
        while len(text) > 1 and font.measure(text + "…") > maxw:
            text = text[:-1]
        return text + "…"

    def _rebuild_sidebar(self):
        """Seitenleiste direkt auf die Canvas-Fläche zeichnen (so scheint der Verlauf hindurch):
        ♥ Favoriten, die Ordner und darunter die Playlisten."""
        c = self._folder_canvas
        px = self.px
        c.delete("row")
        self._sb_rows = []
        self._sb_hot = self._sb_hot_x = None
        self._sb_rowh = rowh = px(30)
        cw = max(c.winfo_width(), 1)
        w = max(c.winfo_width(), px(120))
        self._sb_w = c.winfo_width()
        c.create_rectangle(0, 0, 0, 0, fill=self._c("hover"), outline="", state="hidden", tags=("row", "hover"))
        y = px(2)

        def add(row, icon, icon_fill, text, bold=False, removable=False, selected=False, fg=None, tag=None,
                icon_font=("Segoe UI", 10)):
            nonlocal y
            i = len(self._sb_rows)
            if selected:                                            # aktive Ansicht hervorheben
                c.create_rectangle(0, y, cw, y + rowh, fill=self._c("selection"), outline="", tags=("row", "sel"))
                c.create_rectangle(0, y, px(3), y + rowh, fill=self._c("accent"), outline="", tags=("row", "sel"))
            c.create_text(px(13), y + rowh // 2, text=icon, anchor="w", font=icon_font, fill=icon_fill, tags="row")
            tags = ("row", tag) if tag else "row"
            c.create_text(px(34), y + rowh // 2, text=self._fit_text(text, w - px(62 if removable else 44)),
                          anchor="w", font=("Segoe UI", 9, "bold") if bold else self._sb_font,
                          fill=fg or self._c("fg"), tags=tags)
            if removable:
                c.create_text(w - px(18), y + rowh // 2, text="✕", anchor="center",
                              font=("Segoe UI", 9), fill=self._c("fg_secondary"), tags=("row", f"x{i}"))
            row.update(y0=y, y1=y + rowh, removable=removable)
            self._sb_rows.append(row)
            y += rowh

        add({"kind": "fav"}, "♥", "#ff6b8b", f"Favoriten   ({fmt_n(len(self._fav_live))})", bold=True,
            selected=self._fav_mode, tag="favtext")
        nh = len(self.history.files)
        off = " – aus" if self.cfg.get("history_off") else ""
        add({"kind": "recent"}, "◷", self._c("accent_hover"),
            f"Zuletzt verwendet   ({min(nh, HISTORY_SHOW)}){off}", selected=self._hist == "recent",
            icon_font=("Segoe UI", 11))
        add({"kind": "top"}, "★", self._c("accent_hover"), f"Häufig geschaut   ({min(nh, HISTORY_SHOW)}){off}",
            selected=self._hist == "top", icon_font=("Segoe UI", 10))
        for fpath in self.cfg["folders"]:
            exists = self._root_ok.get(self._norm(fpath), True)
            name = os.path.basename(os.path.normpath(fpath)) or fpath
            count = self._folder_counts.get(self._norm(fpath))
            text = name if exists else f"{name} (nicht erreichbar)"
            if exists and count is not None:
                text += f"   ({fmt_n(count)})"
            add({"kind": "folder", "path": fpath, "exists": exists}, "📁" if exists else "⚠",
                self._c("fg_secondary") if exists else "#ffb15c", text, removable=True, icon_font=("Segoe UI", 9))

        # ── Playlisten ──
        y += px(10)
        c.create_line(px(12), y, w - px(12), y, fill=self._c("border"), tags="row")
        y += px(4)
        c.create_text(px(13), y + rowh // 2, text="PLAYLISTS", anchor="w", font=("Segoe UI", 8, "bold"),
                      fill=self._c("fg_secondary"), tags="row")
        self._sb_rows.append({"kind": "plhead", "y0": y, "y1": y + rowh, "removable": False})
        y += rowh
        for pl in self.playlists.lists:
            add({"kind": "pl", "id": pl["id"]}, "▶", self._c("accent"),
                f"{pl['name']}   ({fmt_n(len(pl['items']))})", removable=True,
                selected=(pl["id"] == self._pl_id), icon_font=("Segoe UI", 8))
        add({"kind": "plnew"}, "+", self._c("accent_hover"), "Neue Playlist …", fg=self._c("fg_secondary"),
            icon_font=("Segoe UI", 12, "bold"))
        if not self.playlists.lists:
            hint = c.create_text(px(14), y + px(4), anchor="nw", width=w - px(28), font=("Segoe UI", 8),
                                 fill=self._c("fg_secondary"), tags="row",
                                 text="Tipp: Bilder oder Videos aus der Übersicht einfach auf „Neue Playlist“ oder "
                                      "auf eine Playlist ziehen. Gespeichert wird nur der Pfad.")
            y = c.bbox(hint)[3] + px(6)

        # ── Schlagwörter ──
        y += px(10)
        c.create_line(px(12), y, w - px(12), y, fill=self._c("border"), tags="row")
        y += px(4)
        c.create_text(px(13), y + rowh // 2, text="SCHLAGWÖRTER", anchor="w", font=("Segoe UI", 8, "bold"),
                      fill=self._c("fg_secondary"), tags="row")
        self._sb_rows.append({"kind": "taghead", "y0": y, "y1": y + rowh, "removable": False})
        y += rowh
        counts = self.tags.counts()
        cur = self._tag.casefold() if self._tag else None
        for tag, n in counts.items():
            add({"kind": "tag", "tag": tag}, "#", self._c("accent_hover"), f"{tag}   ({fmt_n(n)})", removable=True,
                selected=(tag.casefold() == cur), icon_font=("Segoe UI", 10, "bold"))
        if not counts:
            hint = c.create_text(px(14), y + px(2), anchor="nw", width=w - px(28), font=("Segoe UI", 8),
                                 fill=self._c("fg_secondary"), tags="row",
                                 text="Schlagwörter vergeben: Taste T, Rechtsklick → „Schlagwörter“ – oder Dateien auf "
                                      "ein Schlagwort hier ziehen. Suche oben mit #Schlagwort.")
            y = c.bbox(hint)[3] + px(6)
        c.create_rectangle(0, 0, 0, 0, fill="", outline=self._c("accent_hover"), width=max(1, px(2)),
                           state="hidden", tags=("row", "drop"))
        self._sb_total_h = y + px(6)
        self._update_sidebar_region()

    def _update_sidebar_region(self):
        c = self._folder_canvas
        h = getattr(self, "_sb_total_h", len(self._sb_rows) * self._sb_rowh + self.px(6))
        c.configure(scrollregion=(0, 0, max(c.winfo_width(), 1), max(h, c.winfo_height())))

    def _update_fav_count(self):
        """Nur den Zähler der Zeile „Favoriten“ ändern (statt die ganze Liste neu zu zeichnen)."""
        c = self._folder_canvas
        if not c.find_withtag("favtext"):
            self._rebuild_sidebar()
            return
        w = max(c.winfo_width(), self.px(120))
        c.itemconfigure("favtext", text=self._fit_text(f"Favoriten   ({fmt_n(len(self._fav_live))})",
                                                       w - self.px(44)))

    def _sb_index_at_y(self, cy):
        for i, row in enumerate(self._sb_rows):
            if row["y0"] <= cy < row["y1"]:
                return i
        return None

    def _sb_row_at(self, event):
        return self._sb_index_at_y(self._folder_canvas.canvasy(event.y))

    def _sb_on_x(self, event):
        return self._folder_canvas.canvasx(event.x) >= self._folder_canvas.winfo_width() - self.px(34)

    def _sidebar_hover(self, row, on_x):
        c = self._folder_canvas
        if row is not None and self._sb_rows[row]["kind"] in ("plhead", "taghead"):
            row = None
        if row != self._sb_hot:
            self._sb_hot = row
            if row is None:
                c.itemconfigure("hover", state="hidden")
            else:
                r = self._sb_rows[row]
                c.coords("hover", 0, r["y0"], max(c.winfo_width(), 1), r["y1"])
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

    def _sb_drop(self, row):
        """Ziel beim Ziehen hervorheben (Rahmen um die Playlist-Zeile)."""
        c = self._folder_canvas
        if row is None:
            c.itemconfigure("drop", state="hidden")
            return
        r = self._sb_rows[row]
        p = self.px(2)
        c.coords("drop", p, r["y0"] + p, max(c.winfo_width(), 1) - p, r["y1"] - p)
        c.itemconfigure("drop", state="normal")
        c.tag_raise("drop")

    def _on_sidebar_motion(self, event):
        row = self._sb_row_at(event)
        self._sidebar_hover(row, row is not None and self._sb_rows[row].get("removable") and self._sb_on_x(event))

    def _on_sidebar_click(self, event):
        i = self._sb_row_at(event)
        if i is None:
            return
        row = self._sb_rows[i]
        kind = row["kind"]
        if kind == "fav":                                           # „♥ Favoriten“: Filter ein/aus
            self._set_view(fav=not self._fav_mode)
        elif kind in ("recent", "top"):
            self._set_view(hist=None if self._hist == kind else kind)
        elif kind == "folder":
            if self._sb_on_x(event):
                self._remove_folder(row["path"])
            elif row["exists"]:
                if self._filtered():                                # Ordner anklicken = zurück zur vollen Ansicht
                    self._clear_search(apply=False)
                    self._set_view(force=True)
                self._select_folder(row["path"])
        elif kind == "pl":
            if self._sb_on_x(event):
                self._delete_playlist(row["id"])
            else:                                                   # nochmal klicken = zurück zu allem
                self._set_view(pl=None if self._pl_id == row["id"] else row["id"])
        elif kind == "plnew":
            self._new_playlist()
        elif kind == "tag":
            if self._sb_on_x(event):
                self._delete_tag(row["tag"])
            else:
                same = self._tag is not None and self._tag.casefold() == row["tag"].casefold()
                self._set_view(tag=None if same else row["tag"])

    def _on_sidebar_context(self, event):
        i = self._sb_row_at(event)
        if i is None:
            return
        row = self._sb_rows[i]
        kind = row["kind"]
        if kind == "pl":
            pid = row["id"]
            pl = self.playlists.get(pid)
            if pl is None:
                return
            k = next((n for n, p in enumerate(self.playlists.lists) if p["id"] == pid), 0)
            items = [dict(label="Öffnen", cmd=lambda: self._set_view(pl=pid)),
                     dict(label="Diashow starten", enabled=bool(pl["items"]),
                          cmd=lambda: self._playlist_slideshow(pid)),
                     dict(sep=True),
                     dict(label="Umbenennen …", cmd=lambda: self._rename_playlist(pid)),
                     dict(label="Nach oben", enabled=k > 0, cmd=lambda: self._move_playlist(pid, -1)),
                     dict(label="Nach unten", enabled=k < len(self.playlists.lists) - 1,
                          cmd=lambda: self._move_playlist(pid, 1)),
                     dict(label="Nicht mehr vorhandene Dateien entfernen", enabled=bool(pl["items"]),
                          cmd=lambda: self._clean_playlist(pid)),
                     dict(sep=True),
                     dict(label="Playlist löschen …", cmd=lambda: self._delete_playlist(pid))]
        elif kind == "folder":
            path = row["path"]
            items = [dict(label="Im Explorer zeigen", cmd=lambda: self._reveal_media(path)),
                     dict(sep=True),
                     dict(label="Ordner aus HappyView entfernen", cmd=lambda: self._remove_folder(path))]
        elif kind in ("plhead", "plnew"):
            items = [dict(label="Neue Playlist …", cmd=self._new_playlist)]
        elif kind in ("recent", "top"):
            items = [dict(label="Anzeigen", cmd=lambda: self._set_view(hist=kind)),
                     dict(label="Diashow starten", enabled=bool(self.history.files),
                          cmd=lambda: self._hist_slideshow(kind)),
                     dict(sep=True)] + self._history_menu_items()
        elif kind == "tag":
            tag = row["tag"]
            items = [dict(label="Anzeigen", cmd=lambda: self._set_view(tag=tag)),
                     dict(label="Diashow starten", cmd=lambda: self._tag_slideshow(tag)),
                     dict(sep=True),
                     dict(label="Umbenennen / zusammenführen …", cmd=lambda: self._rename_tag(tag)),
                     dict(sep=True),
                     dict(label="Schlagwort überall entfernen …", cmd=lambda: self._delete_tag(tag))]
        else:
            return
        self._popup_menu(items, event.x_root, event.y_root, serial=event.serial)

    # ── Ansicht: alles / Favoriten / Playlist ──
    def _filtered(self):
        """Zeigt das Raster gerade nur einen Ausschnitt des Bestands?"""
        return (self._fav_mode or self._pl_id is not None or self._tag is not None or self._hist is not None
                or bool(self._search))

    def _custom_order(self):
        """Eigene Reihenfolge statt Jahresgruppen (Playlist, Zuletzt verwendet, Häufig geschaut)."""
        return self._pl_id is not None or self._hist is not None

    def _view_of(self, m):
        if self._hist is not None:
            v = self._ordered_view(m, self.history.recent() if self._hist == "recent" else self.history.top())
        elif self._pl_id is not None:
            v = self._pl_view(m)
        elif self._tag is not None:
            v = self._tag_view(m)
        elif self._fav_mode:
            v = self._fav_view(m)
        else:
            v = m
        return self._search_view(v) if self._search else v

    def _tag_view(self, m):
        """Alle Dateien mit dem Schlagwort (Reihenfolge und Jahre wie in der Übersicht)."""
        idx_of, norm = m["idx_of"], None
        sel = set()
        for p in self.tags.paths_with(self._tag):
            i = idx_of.get(p)
            if i is None:
                if norm is None:
                    norm = self._norm_index(m)
                i = idx_of.get(norm.get(fav_key(p)))
            if i is not None:
                sel.add(i)
        sub = [m["images"][i] for i in sorted(sel)]
        years, first = group_years(sub)
        return dict(m, images=sub, idx_of={p: i for i, (p, _y) in enumerate(sub)}, years=years, year_first=first,
                    n_videos=sum(1 for p, _y in sub if is_video(p)))

    def _haystack(self, images):
        """Suchtext je Datei (Dateiname + Ordnername, klein) – je Bestand nur einmal berechnet."""
        hc = self._hay_cache
        if hc is not None and hc[0] is images:
            return hc[1]
        base, dirn = os.path.basename, os.path.dirname
        hay = [(base(p) + " " + base(dirn(p))).casefold() for p, _y in images]
        self._hay_cache = (images, hay)
        return hay

    def _search_view(self, v):
        """Suche: alle Begriffe müssen passen (Teil des Datei- oder Ordnernamens oder eines Schlagworts);
        „#wort“ sucht nur in den Schlagwörtern (Wortanfang), „#“ allein = alle Dateien mit Schlagwörtern,
        "in Anführungszeichen" = genau diese Wortfolge."""
        terms = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', self._search.casefold())]
        terms = [t for t in terms if t.strip()] or [""]
        images = v["images"]
        hay = self._haystack(images)
        tagmap = self.tags.by_path()
        out = []
        for item, h in zip(images, hay):
            tg = tagmap.get(item[0])
            tl = " ".join(tg).casefold() if tg else ""
            for t in terms:
                if t[:1] == "#":
                    k = t[1:]
                    if not tg or not any(x.casefold().startswith(k) for x in tg):
                        break
                elif t not in h and t not in tl:
                    break
            else:
                out.append(item)
        years, first = group_years(out)
        return dict(v, images=out, idx_of={p: i for i, (p, _y) in enumerate(out)}, years=years, year_first=first,
                    n_videos=sum(1 for p, _y in out if is_video(p)))

    def _norm_index(self, m):
        """{normierter Pfad: Pfad im Bestand} – nur nötig, wenn ein Playlist-Pfad anders geschrieben ist."""
        cached = getattr(self, "_norm_cache", None)
        if cached is not None and cached[0] is m["images"]:
            return cached[1]
        idx = {fav_key(p): p for p, _y in m["images"]}
        self._norm_cache = (m["images"], idx)
        return idx

    def _pl_view(self, m):
        pl = self.playlists.get(self._pl_id)
        return self._ordered_view(m, pl["items"] if pl else ())

    def _ordered_view(self, m, paths):
        """Dateien in vorgegebener Reihenfolge (eine Gruppe, keine Jahreseinteilung) – Playlisten und Verlauf.
        Auch Dateien außerhalb der hinzugefügten Ordner werden gezeigt – der Pfad genügt."""
        idx_of, gone, norm = m["idx_of"], self._deleted_paths, None
        sub, seen = [], set()
        for p in paths:
            if p not in idx_of:
                if norm is None:
                    norm = self._norm_index(m)
                p = norm.get(fav_key(p), p)
            if p in gone or p in seen:
                continue
            seen.add(p)
            sub.append((p, None))
        years, first = group_years(sub)
        return {"images": sub, "idx_of": {p: i for i, (p, _y) in enumerate(sub)}, "years": years,
                "year_first": first, "counts": m["counts"], "fav_map": m.get("fav_map", {}),
                "desc": m.get("desc", False), "n_videos": sum(1 for p, _y in sub if is_video(p))}

    def _empty_model(self):
        return {"images": [], "idx_of": {}, "years": [], "year_first": {}, "counts": dict(self._folder_counts),
                "fav_map": {}, "desc": self._want_desc(), "n_videos": 0}

    def _set_view(self, fav=False, pl=None, tag=None, hist=None, force=False):
        """Zwischen allen Dateien, den Favoriten, dem Verlauf, einer Playlist und einem Schlagwort umschalten
        (eine laufende Suche gilt in jeder Ansicht weiter)."""
        if hist is not None:
            fav, pl, tag = False, None, None
        fav = bool(fav) and pl is None and tag is None
        if pl is not None:
            tag = None
        if self._viewer_alive() or self._locked:
            return
        if not force and (fav, pl, tag, hist) == (self._fav_mode, self._pl_id, self._tag, self._hist):
            return
        m = self._full_model()                          # vor dem Umschalten holen (hängt von der bisherigen Ansicht ab)
        self._fav_mode, self._pl_id, self._tag, self._hist = fav, pl, tag, hist
        self._fav_dirty = False
        self._multi = {}
        if m is None and pl is None and hist is None:   # Bestand wird noch geladen → wirkt beim Eintreffen
            self._rebuild_sidebar()
            self._redraw_timeline()
            return
        self._show_model(self._view_of(m or self._empty_model()), True, reset=True)
        if self.selected_path and self.selected_path not in self._idx_of:
            self.selected_path = None
            self.info_btn.configure(state=tk.DISABLED)

    def _set_fav_mode(self, on):
        self._set_view(fav=on)

    def _playlist_slideshow(self, pid):
        self._set_view(pl=pid)
        if self._pl_id == pid:
            self.selected_path = None
            self._start_slideshow_from_grid()

    # ── Playlisten verwalten ──
    def _notify(self, text, host=None, ms=3000):
        """Kurze Rückmeldung – im Vollbild/Player als Einblendung dort, sonst unten rechts."""
        try:
            if isinstance(host, ImageViewer):
                host._toast(text, min(ms, 2200))
                return
            if isinstance(host, VideoPlayer):
                host.toast_show(text, min(ms, 2200))
                return
        except tk.TclError:
            pass
        self._show_toast(text, ms)

    def _playlists_changed(self, pid=None):
        if self.playlists.error:
            self._error("Playlisten", "Die Playlisten konnten nicht gespeichert werden:\n" + self.playlists.error)
        self._rebuild_sidebar()
        if pid is not None and pid == self._pl_id and not self._viewer_alive():
            self._refresh_fav_view()

    def _add_to_playlist(self, pid, paths, host=None):
        pl = self.playlists.get(pid)
        if pl is None or not paths:
            return
        added, dup = self.playlists.add(pid, paths)
        name = pl["name"]
        if added:
            text = f"{fmt_n(added)} {'Datei' if added == 1 else 'Dateien'} zu „{name}“ hinzugefügt"
            if dup:
                text += f" ({fmt_n(dup)} schon enthalten)"
        else:
            text = f"Schon in „{name}“ enthalten"
        self._playlists_changed(pid)
        self._notify(text + ".", host)

    def _new_playlist(self, paths=(), host=None):
        parent = host.win if host is not None else self.root
        name = ask_text(parent, "Neue Playlist", "Name der neuen Playlist:",
                        initial=self.playlists.unique_name(f"Playlist {len(self.playlists.lists) + 1}"),
                        theme=self.theme, ok_text="Anlegen")
        if host is not None:
            try:
                host.win.focus_force()
            except tk.TclError:
                pass
        if not name:
            return None
        pl = self.playlists.create(name, paths)
        self._playlists_changed(pl["id"])
        if paths:
            n = len(pl["items"])
            self._notify(f"Playlist „{pl['name']}“ mit {fmt_n(n)} {'Datei' if n == 1 else 'Dateien'} angelegt.", host)
        return pl

    def _rename_playlist(self, pid):
        pl = self.playlists.get(pid)
        if pl is None:
            return
        name = ask_text(self.root, "Playlist umbenennen", "Neuer Name:", initial=pl["name"], theme=self.theme)
        if name and name != pl["name"]:
            self.playlists.rename(pid, name)
            self._playlists_changed()
            if self._pl_id == pid and self.images:
                self.count_lbl.configure(text=self._count_text(self._tl_cur_year))

    def _move_playlist(self, pid, step):
        if self.playlists.move_list(pid, step):
            self._playlists_changed()

    def _delete_playlist(self, pid):
        pl = self.playlists.get(pid)
        if pl is None:
            return
        n = len(pl["items"])
        if not messagebox.askyesno("Playlist löschen",
                                   f"Playlist „{pl['name']}“ ({fmt_n(n)} {'Eintrag' if n == 1 else 'Einträge'}) löschen?\n\n"
                                   "Die Dateien selbst bleiben unverändert erhalten.", parent=self.root):
            return
        if self._pl_id == pid:
            self._set_view()
        self.playlists.delete(pid)
        self._playlists_changed()

    def _remove_from_playlist(self, paths):
        pid = self._pl_id
        pl = self.playlists.get(pid) if pid else None
        if pl is None or not paths:
            return
        n = self.playlists.remove(pid, paths)
        self._multi = {}
        if n:
            self._playlists_changed(pid)
            self._notify(f"{fmt_n(n)} {'Eintrag' if n == 1 else 'Einträge'} aus „{pl['name']}“ entfernt "
                         "(die Dateien bleiben erhalten).")

    def _clean_playlist(self, pid):
        """Einträge entfernen, deren Datei es nicht mehr gibt (Prüfung im Hintergrund – Netzlaufwerke können dauern)."""
        pl = self.playlists.get(pid)
        if pl is None:
            return
        items = list(pl["items"])
        self._notify(f"Prüfe {fmt_n(len(items))} Einträge …", ms=1500)

        def work():
            missing = []
            for p in items:
                try:
                    if not os.path.isfile(p):
                        missing.append(p)
                except OSError:
                    missing.append(p)
            self._results.put(("call", lambda: self._clean_done(pid, missing)))
        threading.Thread(target=work, daemon=True, name="pl-check").start()

    def _clean_done(self, pid, missing):
        pl = self.playlists.get(pid)
        if pl is None:
            return
        if not missing:
            self._notify(f"Alle Dateien in „{pl['name']}“ sind vorhanden.")
            return
        if not messagebox.askyesno("Playlist bereinigen",
                                   f"{fmt_n(len(missing))} {'Datei ist' if len(missing) == 1 else 'Dateien sind'} nicht "
                                   f"(mehr) erreichbar.\n\nAus „{pl['name']}“ entfernen?\n\n(Bei einem gerade getrennten "
                                   "Netzlaufwerk lieber „Nein“ wählen.)", parent=self.root):
            return
        self.playlists.remove(pid, missing)
        self._playlists_changed(pid)

    # ── Mehrfachauswahl ──
    def _is_marked(self, path):
        return path == self.selected_path or path in self._multi

    def _restyle_drawn(self):
        for idx, (rect, _img) in list(self._drawn.items()):
            if idx < len(self.images):
                self._style_cell(rect, self._is_marked(self.images[idx][0]))

    def _update_count(self):
        if self.images:
            self.count_lbl.configure(text=self._count_text(self._tl_cur_year))

    def _clear_multi(self):
        if self._multi:
            self._multi = {}
            self._restyle_drawn()
            self._update_count()

    def _select_all(self):
        if self._viewer_alive() or not self.images:
            return
        self._multi = dict.fromkeys(p for p, _y in self.images)
        self._restyle_drawn()
        self._update_count()

    def _marked_paths(self, path=None):
        """Die markierten Dateien in Raster-Reihenfolge – bzw. nur path, wenn path nicht dazugehört."""
        if path is not None and (path not in self._multi or len(self._multi) < 2):
            return [path]
        idx_of = self._idx_of
        return sorted((p for p in self._multi if p in idx_of), key=idx_of.get)

    def _on_key_escape(self):
        if self._drag is not None:
            self._cancel_drag()
        elif self._multi:
            self._clear_multi()
        elif self.selected_path:
            self._set_selected(None)
            self.info_btn.configure(state=tk.DISABLED)

    # ── Drag & Drop: Dateien (nur ihre Pfade) aus dem Raster in eine Playlist ziehen ──
    def _on_canvas_drag(self, event):
        st = self._drag_start
        if st is None or self._locked:
            return
        if self._drag is None:
            if abs(event.x_root - st[0]) + abs(event.y_root - st[1]) < self.px(10):
                return
            idx = st[2]
            if idx is None or idx >= len(self.images):
                self._drag_start = None
                return
            self._start_drag(self._marked_paths(self.images[idx][0]))
        self._drag_motion(event.x_root, event.y_root)

    def _start_drag(self, paths):
        self._close_menu()
        px, t = self.px, THEMES[self.theme]
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
            win.attributes("-alpha", 0.94)
        except tk.TclError:
            pass
        border = tk.Frame(win, bg=t["accent"])
        border.pack(fill=tk.BOTH, expand=True)
        card = tk.Frame(border, bg=t["bg_secondary"])
        card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        n = len(paths)
        head = f"❐  {fmt_n(n)} Dateien" if n > 1 else "❐  " + _ellipsize(self._sb_font, os.path.basename(paths[0]),
                                                                         px(240))
        tk.Label(card, text=head, bg=t["bg_secondary"], fg=t["fg"], font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(fill=tk.X, padx=px(10), pady=(px(6), 0))
        hint = tk.Label(card, text="", bg=t["bg_secondary"], fg=t["fg_secondary"], font=("Segoe UI", 8), anchor="w")
        hint.pack(fill=tk.X, padx=px(10), pady=(px(1), px(6)))
        self._drag = {"paths": paths, "win": win, "hint": hint, "target": None, "pos": None, "job": None}
        self.canvas.configure(cursor="fleur")
        self._cursor = "fleur"
        win.deiconify()
        self._drag["job"] = self.root.after(60, self._drag_tick)

    def _insert_index_at(self, cx, cy):
        """Einfügeposition im Raster (Playlist-Ansicht): vor welchem Eintrag landet das Gezogene?"""
        n = len(self.images)
        if not n or not self._nrows:
            return 0
        row = int((cy - self._m) // self._cell)
        if row < 0:
            return 0
        if row >= self._nrows:
            return n
        col = clamp(int(round((cx - self._x0) / self._cell)), 0, self._cols)
        return min(self._row_first(row) + col, self._row_first(row + 1))

    def _drag_target_at(self, x, y):
        w = self.root.winfo_containing(x, y)
        fc = self._folder_canvas
        if w is fc:
            i = self._sb_index_at_y(fc.canvasy(y - fc.winfo_rooty()))
            if i is not None and self._sb_rows[i]["kind"] in ("pl", "plnew", "tag"):
                return ("side", i)
            return None
        if w is self.canvas and self._pl_id is not None:
            cx = self.canvas.canvasx(x - self.canvas.winfo_rootx())
            cy = self.canvas.canvasy(y - self.canvas.winfo_rooty())
            return ("grid", self._insert_index_at(cx, cy))
        return None

    def _drag_motion(self, x, y):
        d = self._drag
        if d is None:
            return
        d["pos"] = (x, y)
        try:
            d["win"].geometry(f"+{x + self.px(18)}+{y + self.px(14)}")
        except tk.TclError:
            pass
        tgt = self._drag_target_at(x, y)
        d["target"] = tgt
        self._sb_drop(tgt[1] if tgt and tgt[0] == "side" else None)
        self.canvas.delete("dropmark")
        t = THEMES[self.theme]
        if tgt is None:
            text, fg = "auf eine Playlist oder ein Schlagwort links ziehen  ·  Esc = abbrechen", t["fg_secondary"]
        elif tgt[0] == "side":
            row = self._sb_rows[tgt[1]]
            if row["kind"] == "pl":
                pl = self.playlists.get(row["id"])
                text = f"→ zu „{pl['name'] if pl else ''}“ hinzufügen"
            elif row["kind"] == "tag":
                text = f"→ Schlagwort „{row['tag']}“ vergeben"
            else:
                text = "→ neue Playlist damit anlegen"
            fg = t["accent_hover"]
        else:
            text, fg = "→ hier einsortieren", t["accent_hover"]
            self._draw_drop_mark(tgt[1])
        if d["hint"].cget("text") != text:
            d["hint"].configure(text=text, fg=fg)

    def _draw_drop_mark(self, pos):
        n = len(self.images)
        if not n:
            return
        g, tp, px = self._g, self._tp, self.px
        if pos < n:
            x, y = self._cell_xy(pos)
            x -= max(1, g // 2)
        else:
            x, y = self._cell_xy(n - 1)
            x += tp + max(1, g // 2)
        wd = max(2, px(3))
        self.canvas.create_line(x, y - px(4), x, y + tp + px(4), fill=self._c("accent_hover"), width=wd,
                                capstyle="round", tags="dropmark")

    def _drag_tick(self):
        """Während des Ziehens: am Rand automatisch scrollen (Seitenleiste und Raster)."""
        d = self._drag
        if d is None:
            return
        d["job"] = None
        pos = d["pos"]
        if pos is not None:
            x, y = pos
            edge = self.px(28)
            moved = False
            for cv, step in ((self._folder_canvas, None), (self.canvas, self.px(40))):
                x0, y0 = cv.winfo_rootx(), cv.winfo_rooty()
                if not (x0 <= x < x0 + cv.winfo_width()):
                    continue
                if y0 <= y < y0 + edge:
                    direction = -1
                elif y0 + cv.winfo_height() - edge <= y < y0 + cv.winfo_height():
                    direction = 1
                else:
                    continue
                if step is None:
                    cv.yview_scroll(direction, "units")
                else:
                    self._scroll_by(direction * step)
                moved = True
            if moved:
                self._drag_motion(x, y)
        d["job"] = self.root.after(60, self._drag_tick)

    def _cancel_drag(self):
        d, self._drag, self._drag_start = self._drag, None, None
        if d is None:
            return
        if d.get("job") is not None:
            try:
                self.root.after_cancel(d["job"])
            except tk.TclError:
                pass
        try:
            d["win"].destroy()
        except tk.TclError:
            pass
        self._sb_drop(None)
        self.canvas.delete("dropmark")
        self.canvas.configure(cursor="")
        self._cursor = ""

    def _finish_drag(self):
        d = self._drag
        tgt, paths = d["target"], d["paths"]
        self._cancel_drag()
        if not tgt:
            return
        if tgt[0] == "side":
            row = self._sb_rows[tgt[1]]
            if row["kind"] == "pl":
                self._add_to_playlist(row["id"], paths)
            elif row["kind"] == "tag":
                self._add_tags(paths, [row["tag"]])
            else:
                self._new_playlist(paths)
            return
        pid, pos = self._pl_id, tgt[1]                  # Reihenfolge innerhalb der Playlist ändern
        moving = set(paths)
        while pos < len(self.images) and self.images[pos][0] in moving:
            pos += 1
        before = self.images[pos][0] if pos < len(self.images) else None
        if self.playlists.move_items(pid, paths, before):
            self._playlists_changed(pid)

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
            self._empty_text = ("🌹\n\nKeine Bilder oder Videos gefunden.\n\n"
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
        if cache is not None:                           # ein Durchgang (Index ist verschlüsselt) für alle Ordner
            for key, path, mt, sz, yr in cache.load_files([norm(f) for f in folders]):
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

        def bm(entries):                                # Reihenfolge (älteste/neueste zuerst) beim Bauen frisch lesen
            return build_model(entries, folders, exclude, fav_keys(), bool(self.cfg.get("newest_first")))

        if known:                                       # sofort anzeigen, was zuletzt bekannt war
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

        out.put(("model", gen, model(), not todo))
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
            border = tk.Frame(win, bg="#5a1e2a")
            border.pack(fill=tk.BOTH, expand=True)
            card = tk.Frame(border, bg="#1a0c10")
            card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
            tk.Frame(card, bg=THEMES["rouge"]["accent"], width=px(5)).pack(side=tk.LEFT, fill=tk.Y)
            body = tk.Frame(card, bg="#1a0c10")
            body.pack(side=tk.LEFT, padx=px(14), pady=px(10))
            tk.Label(body, text="🌹  " + APP_NAME, bg="#1a0c10", fg="#b89aa1", anchor="w",
                     font=("Segoe UI", 9, "bold")).pack(fill=tk.X)
            tk.Label(body, text=text, bg="#1a0c10", fg="#f3e6e8", anchor="w", justify="left",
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
        if self._filtered():
            m = self._drop_deleted(m)
        else:                                           # self.images ist der vollständige Bestand (selbe Liste)
            years, first = group_years(self.images)
            m = dict(m, images=self.images, idx_of=self._idx_of, years=years, year_first=first,
                     n_videos=self._n_videos, counts=self._folder_counts)
        self._full = m
        return m

    def _refresh_fav_view(self):
        """Favoriten- bzw. Playlist-Ansicht nach Änderungen neu aufbauen (Position bleibt)."""
        self._fav_dirty = False
        if not self._filtered():
            return
        m = self._full_model()
        if m is None:
            if self._pl_id is None:
                return
            m = self._empty_model()
        self._show_model(self._view_of(m), True)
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
        if m.get("desc", False) != self._want_desc():     # Reihenfolge wurde umgeschaltet, während das Modell gebaut wurde
            m = self._reversed_model(m)
        m = self._drop_deleted(m)
        self._full = m
        self._reconcile_favs(m)
        self._show_model(self._view_of(m), final)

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
            if self._search:
                self._empty_text = (f"🔍\n\nKeine Treffer für „{self._search}“.\n\nGesucht wird in Dateinamen, "
                                    "Ordnernamen und Schlagwörtern (#wort = nur Schlagwörter). Esc im Suchfeld leert die Suche.")
            elif self._tag is not None:
                self._empty_text = f"#\n\nKeine Dateien mit dem Schlagwort „{self._tag}“ in den Ordnern."
            elif self._hist is not None:
                self._empty_text = ("◷\n\nNoch nichts angesehen." if not self.cfg.get("history_off") else
                                    "◷\n\nDer Verlauf ist ausgeschaltet (Extras → Verlauf aufzeichnen).")
            elif self._pl_id is not None:
                self._empty_text = ("▶\n\nDiese Playlist ist noch leer.\n\nZiehe Bilder oder Videos aus der Übersicht "
                                    "auf ihren Namen in der linken Spalte – oder Rechtsklick → „Zu Playlist hinzufügen“.")
            elif self._fav_mode:
                self._empty_text = ("♥\n\nNoch keine Favoriten.\n\nMarkiere Bilder oder Videos mit dem Herz "
                                    "(Taste H oder Rechtsklick) – sie erscheinen dann hier.")
            else:
                self._empty_text = ("🌹\n\n⚠ Die Ordner sind nicht erreichbar.\n\nBitte Verbindung bzw. Laufwerk prüfen "
                                    "und oben auf „Aktualisieren“ klicken." if lost else
                                    "🌹\n\nIn den gewählten Ordnern wurden keine Bilder oder Videos gefunden.")
            self.count_lbl.configure(text=self._view_prefix() + "0 Dateien")
            self.slide_btn.configure(state=tk.DISABLED)
        if not keep:
            self.canvas.yview_moveto(0)
        self._relayout(keep_anchor=keep and n > 0, anchor_idx=anchor_idx)
        if n:
            self.count_lbl.configure(text=self._count_text(self._tl_cur_year))

    def _count_text(self, year=None):
        n, v = len(self.images), self._n_videos
        if v == 0:
            text = f"{fmt_n(n)} Bilder"
        elif v == n:
            text = f"{fmt_n(n)} Videos"
        else:
            text = f"{fmt_n(n - v)} Bilder  ·  {fmt_n(v)} Videos"
        text = f"{text}  ·  {year}" if year is not None else text
        text = self._view_prefix() + text
        if self._multi:
            text += f"  ·  {fmt_n(len(self._multi))} ausgewählt"
        return f"{text}  ·  {self._note}" if self._note else text

    def _view_prefix(self):
        if self._hist is not None:
            text = "◷ Zuletzt verwendet  ·  " if self._hist == "recent" else "★ Häufig geschaut  ·  "
        elif self._pl_id is not None:
            pl = self.playlists.get(self._pl_id)
            text = f"▶ {pl['name'] if pl else 'Playlist'}  ·  "
        elif self._tag is not None:
            text = f"# {self._tag}  ·  "
        else:
            text = "♥ Favoriten  ·  " if self._fav_mode else ""
        if self._search:
            text += f"🔍 „{_ellipsize(self._sb_font, self._search, self.px(140))}“  ·  "
        return text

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
                elif kind == "call":                    # Ergebnis eines Hintergrund-Jobs im Hauptthread verarbeiten
                    msg[1]()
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
        self._style_cell(rect, self._is_marked(path))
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
        if self._custom_order():                        # Playlisten und Verlauf haben ihre eigene Reihenfolge
            return False
        x0, y0, x1, y1 = self._order_btn_box()
        return x0 <= x <= x1 and y0 <= y <= y1

    def _draw_order_button(self):
        t = self.timeline
        t.delete("tsort")
        x0, y0, x1, y1 = self._order_btn_box()
        px, desc = self.px, self._want_desc()
        if self._custom_order():
            cx = (x0 + x1) // 2
            t.create_text(cx, y0 + px(11), text="Eigene", fill=self._c("fg_secondary"),
                          font=("Segoe UI", 8, "bold"), tags="tsort")
            t.create_text(cx, y0 + px(25), text="Reihenfolge", fill=self._c("fg_secondary"),
                          font=("Segoe UI", 7), tags="tsort")
            return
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
        if self._viewer_alive() or self._custom_order():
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
        self._show_model(self._view_of(m), True, reset=True)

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
            if yr is None:                                  # Playlist: keine Jahre, nur die Positionsanzeige
                continue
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
        self._drag_start = ((event.x_root, event.y_root, self._pressed_idx)
                            if self._pressed_idx is not None and not self._pressed_icon else None)

    def _on_canvas_click(self, event):
        if self._drag is not None:                   # Ende eines Drag & Drop – kein Klick
            self._pressed_idx, self._pressed_icon = None, False
            self._finish_drag()
            return
        self._drag_start = None
        idx = self._canvas_idx(event)
        pressed, self._pressed_idx = self._pressed_idx, None
        on_icon, self._pressed_icon = self._pressed_icon, False
        if idx is None or idx != pressed:            # nur echte Klicks, keine "Rest-Releases"
            return
        if on_icon and self._icon_hit(idx, self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)):
            self._set_selected(self.images[idx][0])  # Info-Symbol: nur die Infos zeigen
            self.info_btn.configure(state=tk.NORMAL)
            self._show_info(self.images[idx][0])
        elif event.state & 0x0004:                   # Strg+Klick: zur Auswahl hinzufügen / entfernen
            self._toggle_mark(self.images[idx][0])
        elif event.state & 0x0001:                   # Umschalt+Klick: Bereich auswählen
            self._mark_range(idx)
        else:
            self._clear_multi()
            self._select_image(idx)

    def _toggle_mark(self, path):
        if not self._multi and self.selected_path and self.selected_path != path \
                and self.selected_path in self._idx_of:
            self._multi[self.selected_path] = None
        if path in self._multi:
            del self._multi[path]
            if self.selected_path == path:
                self.selected_path = None
        else:
            self._multi[path] = None
            self.selected_path = path
            self.info_btn.configure(state=tk.NORMAL)
        self._restyle_drawn()
        self._update_count()

    def _mark_range(self, idx):
        a = self._idx_of.get(self.selected_path) if self.selected_path else None
        if a is None:
            self._toggle_mark(self.images[idx][0])
            return
        lo, hi = sorted((a, idx))
        self._multi = dict.fromkeys(self.images[i][0] for i in range(lo, hi + 1))
        self._restyle_drawn()
        self._update_count()

    def _set_selected(self, path):
        old, self.selected_path = self.selected_path, path
        for p in (old, path):
            cell = self._drawn.get(self._idx_of.get(p))
            if cell is not None:
                self._style_cell(cell[0], self._is_marked(p))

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
        if self.history.dirty or self._fav_dirty:
            self._rebuild_sidebar()                  # Zähler (Verlauf, Favoriten, Schlagwörter) auffrischen
        if self._fav_dirty:                          # Ansicht hat sich geändert (Favoriten, Verlauf, Schlagwörter …)
            self._refresh_fav_view()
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
        targets = self._marked_paths(path) if host is None else [path]
        many = f"  ({fmt_n(len(targets))})" if len(targets) > 1 else ""
        pl_sub = [dict(label=pl["name"], cmd=lambda pid=pl["id"]: self._add_to_playlist(pid, targets, host))
                  for pl in self.playlists.lists]
        if pl_sub:
            pl_sub.append(dict(sep=True))
        pl_sub.append(dict(label="Neue Playlist …", cmd=lambda: self._new_playlist(targets, host)))
        pl_items = [dict(label="Zu Playlist hinzufügen" + many, sub=pl_sub),
                    dict(label="Schlagwörter" + many, sub=self._tag_menu_items(targets, host))]
        if host is None and self._pl_id is not None:
            pl_items.append(dict(label="Aus dieser Playlist entfernen" + many + "   (Entf)",
                                 cmd=lambda: self._remove_from_playlist(targets)))
        if host is None and self._hist is not None:
            pl_items.append(dict(label="Aus dem Verlauf entfernen" + many + "   (Entf)",
                                 cmd=lambda: self._remove_from_history(targets)))
        if host is None and self._tag is not None:
            tag = self._tag
            pl_items.append(dict(label=f"Schlagwort „{tag}“ entfernen" + many + "   (Entf)",
                                 cmd=lambda: self._remove_tags(targets, [tag])))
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
        ] + pl_items + [
            dict(sep=True),
            dict(label="Nach rechts drehen", enabled=not video, cmd=lambda: self._rotate_media(path, 90, host)),
            dict(label="Nach links drehen", enabled=not video, cmd=lambda: self._rotate_media(path, -90, host)),
            dict(sep=True),
            dict(label="Kopieren", cmd=lambda: self._copy_media(path)),
            dict(label="Datei löschen …", cmd=lambda: self._delete_media(path, host)),
            dict(sep=True),
            dict(label="Eigenschaften",
                 cmd=(host.show_info if host is not None else (lambda: self._show_info(path)))),
        ]

    def _on_canvas_context(self, event):
        idx = self._canvas_idx(event)
        if idx is None:
            return
        path = self.images[idx][0]
        if path not in self._multi:                  # Rechtsklick außerhalb der Auswahl → nur diese Datei
            self._clear_multi()
        self._set_selected(path)
        self.info_btn.configure(state=tk.NORMAL)
        self._popup_menu(self._media_menu_items(path), event.x_root, event.y_root, serial=event.serial)

    def _on_key_delete(self):
        if self._viewer_alive():
            return
        if self._pl_id is not None or self._tag is not None or self._hist is not None:
            # nur Eintrag, Schlagwort bzw. Verlaufseintrag entfernen – nie die Datei
            targets = self._marked_paths(self.selected_path) if self.selected_path else self._marked_paths()
            if self._hist is not None:
                self._remove_from_history(targets)
            elif self._pl_id is not None:
                self._remove_from_playlist(targets)
            elif targets:
                self._remove_tags(targets, [self._tag])
        elif self.selected_path:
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
            messagebox.showinfo("Schreibgeschützt", "HappyView läuft im schreibgeschützten Modus – "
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
        self._multi.pop(path, None)
        self.playlists.forget_path(path)                        # … und steht in keiner Playlist mehr
        self.tags.forget_path(path)                             # … und hat keine Schlagwörter mehr
        if self.history.forget_path(path):                      # … und steht nicht mehr im Verlauf
            self._history_save_soon()
        fk = fav_key(path)
        if self._fav.pop(fk, None) is not None:                 # gelöschte Datei ist kein Favorit mehr
            self._fav_live.pop(fk, None)
            self._save_favorites_soon()
        if self.cache is not None:
            self.cache.delete_files([key])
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
            self._empty_text = "🌹\n\nKeine Bilder oder Videos mehr vorhanden."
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
        tags = self.tags.tags_of(path)
        txt.insert(tk.END, "Schlagwörter:  ", "label")
        txt.insert(tk.END, (", ".join(tags) if tags else "keine   (Taste T zum Vergeben)") + "\n", "value")
        txt.insert(tk.END, "─" * 48 + "\n", "sep")
        for key, val in get_image_info(path).items():
            if val:
                txt.insert(tk.END, f"{key}:  ", "label")
                txt.insert(tk.END, f"{val}\n", "value")
                txt.insert(tk.END, "─" * 48 + "\n", "sep")
        txt.configure(state=tk.DISABLED)
        txt.yview_moveto(0)

    # ── Theme umschalten ─────────────────────
    def _toggle_theme(self):
        names = list(THEMES)
        self.theme = names[(names.index(self.theme) + 1) % len(names)] if self.theme in names else DEFAULT_THEME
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
        self.history.save()
        try:
            self.backups.create("beim Beenden")            # nur, wenn sich seit der letzten Sicherung etwas geändert hat
        except Exception as ex:
            log_error(f"Sicherung beim Beenden fehlgeschlagen: {ex!r}")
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
APP_ID = "Robert.HappyView"


def set_app_id():
    """Windows: eigene Programm-Kennung, damit die Taskleiste das HappyView-Logo zeigt (nicht das von python.exe)."""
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
    (Speicherzugriffsfehler in FFmpeg/Pillow/Tk) landen in ~/.happyview_fehler.log – die .exe läuft ohne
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
    # Zuerst nur der Sperrbildschirm: das Hauptfenster (Ordner, Vorschaubilder) entsteht erst nach der
    # richtigen PIN. Beim allerersten Start wird die PIN hier festgelegt.
    cfg = load_config()
    theme = cfg.get("theme") if cfg.get("theme") in THEMES else DEFAULT_THEME
    root.title(APP_NAME + "  –  gesperrt")
    root.configure(bg=THEMES[theme]["bg"])
    apply_window_geometry(root, cfg)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    store = PinStore()

    def unlocked(_ok, message=None):
        app = HappyViewApp(root, pin_store=store)
        fade_window(root, 0.0, 1.0, 420)                 # Übersicht weich einblenden
        if message:
            root.after(700, lambda: app._show_toast(message, 4500))

    LockScreen(root, store, "unlock" if store.is_set else "setup", unlocked, theme=theme, remind=True)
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
