#!/usr/bin/env python3
"""ROBERTS WETTER – Linux-Teil für ROAT OS.

Unter Windows zeigt ein WPF-Fenster mit WebView2 die Oberfläche (HTML/JS), und eine C#-„Brücke“ beantwortet
deren Anfragen. Unter Linux übernimmt dieses Programm beides:

* eine kleine Brücke auf 127.0.0.1 (zufälliger Port, nur mit Sitzungs-Cookie erreichbar) mit denselben Wegen
  /proxy · /wms · /store · /native · /bg  – die Oberfläche bleibt unverändert,
* ein Fenster mit Qt WebEngine (PySide6), Symbol mit Temperatur im Infobereich, Autostart über ~/.config/autostart.
Fehlt Qt WebEngine, öffnet sich die Oberfläche im Standardbrowser (die Brücke läuft dann im Infobereich weiter).

Daten: ~/.local/share/RobertsWetter (daten, cache, backgrounds, protokoll.txt)
Sidebar-Feed: ~/.local/share/RoatSidebar/weather/feed.json (für ROAT's Sidebar)
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_NAME = "ROBERTS WETTER"
VERSION = "1.0.0-linux"
HIER = Path(__file__).resolve().parent
WEB = HIER / "web"
XDG_DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
DATEN = XDG_DATA / "RobertsWetter"
CACHE = DATEN / "cache"
BG = DATEN / "backgrounds"
STORE = DATEN / "daten"
FEED = XDG_DATA / "RoatSidebar" / "weather" / "feed.json"
AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / "roat-wetter.desktop"

ERLAUBT = {"opendata.dwd.de", "www.dwd.de", "maps.dwd.de", "api.open-meteo.com", "ensemble-api.open-meteo.com",
           "geocoding-api.open-meteo.com", "services.swpc.noaa.gov", "tiles.openfreemap.org"}
NAME_RE = re.compile(r"^[a-zA-Z0-9_\-]{1,40}\.json$")
LAYER_RE = re.compile(r"^dwd:[A-Za-z0-9_\-\.]+$")
BBOX_RE = re.compile(r"^[\-0-9\.,e+]+$")
BG_RE = re.compile(r"^[a-z0-9_\-]{1,40}\.(jpg|jpeg|png)$")
TYPEN = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json",
         ".geojson": "application/json", ".woff2": "font/woff2", ".png": "image/png", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".wasm": "application/wasm", ".ico": "image/x-icon"}


# ── Protokoll ───────────────────────────────────────────────────────────────
_plock = threading.Lock()


def protokoll(text: str) -> None:
    with _plock:
        try:
            DATEN.mkdir(parents=True, exist_ok=True)
            p = DATEN / "protokoll.txt"
            if p.exists() and p.stat().st_size > 1_000_000:
                p.unlink()
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
        except OSError:
            pass


# ── Zwischenspeicher (wie HttpCache.cs) ─────────────────────────────────────
class Ergebnis:
    def __init__(self, daten=None, typ="application/octet-stream", stand=None, veraltet=False, aus_cache=False,
                 hinweis=None, status=200):
        self.daten, self.typ, self.veraltet, self.aus_cache = daten, typ, veraltet, aus_cache
        self.stand = stand or datetime.now(timezone.utc)
        self.hinweis, self.status = hinweis, status


class HttpCache:
    def __init__(self) -> None:
        CACHE.mkdir(parents=True, exist_ok=True)
        self._sperren: dict[str, threading.Lock] = {}
        self._sperren_lock = threading.Lock()
        self._parallel = threading.Semaphore(6)

    def _sperre(self, k: str) -> threading.Lock:
        with self._sperren_lock:
            return self._sperren.setdefault(k, threading.Lock())

    @staticmethod
    def erlaubt(url: str) -> bool:
        u = urllib.parse.urlsplit(url)
        return u.scheme == "https" and (u.hostname or "").lower() in ERLAUBT

    def holen(self, url: str, max_age: int) -> Ergebnis:
        if not self.erlaubt(url):
            return Ergebnis(status=403, hinweis="Server nicht freigegeben: " + (urllib.parse.urlsplit(url).hostname or "?"))
        k = hashlib.sha1(url.encode()).hexdigest()
        datei, meta_datei = CACHE / f"{k}.bin", CACHE / f"{k}.json"
        with self._sperre(k):
            meta = None
            if datei.exists() and meta_datei.exists():
                try:
                    meta = json.loads(meta_datei.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    meta = None
            if meta and time.time() - meta.get("abgerufen", 0) < max_age:
                return Ergebnis(datei.read_bytes(), meta.get("typ"), datetime.fromtimestamp(meta["abgerufen"], timezone.utc),
                                aus_cache=True)
            req = urllib.request.Request(url, headers={"User-Agent": f"RobertsWetter/{VERSION} (privat; Linux)",
                                                       "Accept-Encoding": "identity"})
            if meta:
                if meta.get("etag"):
                    req.add_header("If-None-Match", meta["etag"])
                if meta.get("last_modified"):
                    req.add_header("If-Modified-Since", meta["last_modified"])
            try:
                with self._parallel:
                    try:
                        with urllib.request.urlopen(req, timeout=90) as r:
                            daten = r.read()
                            neu = {"url": url, "abgerufen": time.time(),
                                   "typ": r.headers.get("Content-Type", "application/octet-stream"),
                                   "etag": r.headers.get("ETag"), "last_modified": r.headers.get("Last-Modified")}
                    except urllib.error.HTTPError as e:
                        if e.code == 304 and meta:
                            meta["abgerufen"] = time.time()
                            meta_datei.write_text(json.dumps(meta), encoding="utf-8")
                            return Ergebnis(datei.read_bytes(), meta.get("typ"), datetime.now(timezone.utc), aus_cache=True)
                        if meta:
                            return self._alt(datei, meta, f"Server antwortet {e.code}")
                        return Ergebnis(status=e.code, hinweis=f"HTTP {e.code} {e.reason}")
                tmp = datei.with_suffix(".tmp")
                tmp.write_bytes(daten)
                os.replace(tmp, datei)
                meta_datei.write_text(json.dumps(neu), encoding="utf-8")
                return Ergebnis(daten, neu["typ"], datetime.fromtimestamp(neu["abgerufen"], timezone.utc))
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                protokoll(f"Netzfehler {url}: {e}")
                if meta and datei.exists():
                    return self._alt(datei, meta, "Keine Verbindung – letzte Daten")
                return Ergebnis(status=504, hinweis=f"Keine Internetverbindung oder Server nicht erreichbar ({e})")

    @staticmethod
    def _alt(datei: Path, meta: dict, hinweis: str) -> Ergebnis:
        return Ergebnis(datei.read_bytes(), meta.get("typ"), datetime.fromtimestamp(meta.get("abgerufen", 0), timezone.utc),
                        veraltet=True, aus_cache=True, hinweis=hinweis)

    @staticmethod
    def aufraeumen() -> None:
        try:
            dateien = sorted((p for p in CACHE.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime)
            grenze = time.time() - 10 * 86400
            for p in dateien:
                if p.stat().st_mtime < grenze:
                    p.unlink(missing_ok=True)
            dateien = [p for p in dateien if p.exists()]
            summe = sum(p.stat().st_size for p in dateien)
            for p in dateien:
                if summe < 300 * 1024 * 1024:
                    break
                summe -= p.stat().st_size
                p.unlink(missing_ok=True)
        except OSError as e:
            protokoll(f"Cache aufräumen: {e}")

    @staticmethod
    def leeren() -> None:
        for p in CACHE.glob("*"):
            try:
                p.unlink()
            except OSError:
                pass


# ── Brücke (HTTP auf 127.0.0.1) ─────────────────────────────────────────────
class Bruecke:
    """Verbindet die Oberfläche mit dem System. `nativ` wird vom Fensterteil gesetzt (Tray usw.)."""

    def __init__(self) -> None:
        for d in (STORE, CACHE, BG):
            d.mkdir(parents=True, exist_ok=True)
        self.cache = HttpCache()
        self.token = secrets.token_urlsafe(24)
        self.nativ_rueckruf = None  # callable(befehl, daten) -> dict | None
        bruecke = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "RobertsWetter"
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):  # nichts auf die Konsole
                pass

            def _senden(self, status, typ, daten=b"", extra=None, cache="no-store", cookie=None):
                self.send_response(status)
                self.send_header("Content-Type", typ)
                self.send_header("Content-Length", str(len(daten)))
                self.send_header("Cache-Control", cache)
                self.send_header("X-Content-Type-Options", "nosniff")
                if cookie:
                    self.send_header("Set-Cookie", cookie)
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(daten)

            def _berechtigt(self, pfad, query) -> bool:
                host = (self.headers.get("Host") or "").split(":")[0]
                if host not in ("127.0.0.1", "localhost"):
                    return False
                if query.get("t", [""])[0] == bruecke.token and pfad in ("/", "/index.html"):
                    return True
                cookies = self.headers.get("Cookie") or ""
                return f"rw={bruecke.token}" in [c.strip() for c in cookies.split(";")]

            def do_GET(self):
                self._bearbeiten()

            def do_HEAD(self):
                self._bearbeiten()

            def do_PUT(self):
                self._bearbeiten()

            def do_POST(self):
                self._bearbeiten()

            def _koerper(self) -> bytes:
                n = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(min(n, 5_000_000)) if n > 0 else b""

            def _bearbeiten(self):
                try:
                    u = urllib.parse.urlsplit(self.path)
                    pfad = urllib.parse.unquote(u.path)
                    q = urllib.parse.parse_qs(u.query)
                    if not self._berechtigt(pfad, q):
                        return self._senden(403, "text/plain; charset=utf-8", b"Kein Zugriff")
                    if pfad == "/proxy":
                        return self._proxy(q)
                    if pfad.startswith("/wms/"):
                        return self._wms(u.path)
                    if pfad.startswith("/store/"):
                        return self._store(pfad[7:])
                    if pfad.startswith("/native/"):
                        return self._nativ(pfad[8:])
                    if pfad.startswith("/bg/"):
                        return self._bg(pfad[4:])
                    return self._datei(pfad, q)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                except Exception as e:  # noqa: BLE001
                    protokoll(f"FEHLER Brücke {self.path}: {traceback.format_exc()}")
                    try:
                        self._senden(500, "text/plain; charset=utf-8", f"Interner Fehler: {e}".encode())
                    except OSError:
                        pass

            def _datei(self, pfad, q):
                if pfad in ("", "/"):
                    pfad = "/index.html"
                ziel = (WEB / pfad.lstrip("/")).resolve()
                if WEB.resolve() not in ziel.parents or not ziel.is_file():
                    return self._senden(404, "text/plain; charset=utf-8", f"nicht gefunden: {pfad}".encode())
                typ = TYPEN.get(ziel.suffix.lower()) or mimetypes.guess_type(ziel.name)[0] or "application/octet-stream"
                cookie = None
                if pfad == "/index.html" and q.get("t", [""])[0] == bruecke.token:
                    cookie = f"rw={bruecke.token}; Path=/; HttpOnly; SameSite=Strict"
                self._senden(200, typ, ziel.read_bytes(), cache="max-age=3600", cookie=cookie)

            def _proxy(self, q):
                ziel = q.get("u", [""])[0]
                try:
                    max_age = max(0, int(q.get("maxAge", ["0"])[0]))
                except ValueError:
                    max_age = 0
                if not ziel.startswith("https://"):
                    return self._senden(400, "text/plain; charset=utf-8", "Ungültige Adresse".encode())
                r = bruecke.cache.holen(ziel, max_age)
                if r.daten is None:
                    return self._senden(502 if r.status == 200 else r.status, "text/plain; charset=utf-8",
                                        (r.hinweis or "Abruf fehlgeschlagen").encode())
                self._senden(200, r.typ or "application/octet-stream", r.daten, extra={
                    "X-RW-Stand": r.stand.isoformat(), "X-RW-Veraltet": "1" if r.veraltet else "0",
                    "X-RW-Cache": "1" if r.aus_cache else "0", "X-RW-Bytes": str(len(r.daten)),
                    "X-RW-Fehler": urllib.parse.quote(r.hinweis or ""),
                    "Access-Control-Expose-Headers": "X-RW-Stand, X-RW-Veraltet, X-RW-Cache, X-RW-Bytes, X-RW-Fehler"})

            def _wms(self, roh):
                teile = [urllib.parse.unquote(t) for t in roh.split("/") if t]
                if len(teile) < 4 or not LAYER_RE.match(teile[1]) or not BBOX_RE.match(teile[3]):
                    return self._senden(400, "text/plain; charset=utf-8", "Ungültige WMS-Anfrage".encode())
                layer, zeit, bbox = teile[1], teile[2], teile[3]
                url = ("https://maps.dwd.de/geoserver/dwd/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&FORMAT=image%2Fpng"
                       "&TRANSPARENT=true&LAYERS=" + urllib.parse.quote(layer, safe="") +
                       "&STYLES=&CRS=EPSG%3A3857&WIDTH=512&HEIGHT=512&BBOX=" + bbox)
                max_age = 600
                if zeit != "aktuell":
                    url += "&TIME=" + urllib.parse.quote(zeit, safe="")
                    try:
                        t = datetime.fromisoformat(zeit.replace("Z", "+00:00"))
                        if t.tzinfo is None:
                            t = t.replace(tzinfo=timezone.utc)
                        if (datetime.now(timezone.utc) - t).total_seconds() > 900:
                            max_age = 7 * 86400
                    except ValueError:
                        pass
                r = bruecke.cache.holen(url, max_age)
                if r.daten is None or not (r.typ or "").startswith("image"):
                    return self._senden(204, "image/png", b"")
                self._senden(200, r.typ, r.daten)

            def _store(self, name):
                if not NAME_RE.match(name):
                    return self._senden(400, "text/plain", b"")
                datei = STORE / name
                if self.command in ("PUT", "POST"):
                    text = self._koerper().decode("utf-8", "replace")
                    try:
                        json.loads(text)
                    except ValueError:
                        return self._senden(400, "text/plain; charset=utf-8", "kein gültiges JSON".encode())
                    tmp = datei.with_suffix(".tmp")
                    tmp.write_text(text, encoding="utf-8")
                    os.replace(tmp, datei)
                    if name == "einstellungen.json" and bruecke.nativ_rueckruf:
                        bruecke.nativ_rueckruf("einstellungen", json.loads(text))
                    return self._senden(200, "application/json", b"{}")
                return self._senden(200, "application/json", datei.read_bytes() if datei.exists() else b"")

            def _nativ(self, befehl):
                text = self._koerper().decode("utf-8", "replace") if self.command in ("POST", "PUT") else ""
                try:
                    daten = json.loads(text) if text.strip() else {}
                except ValueError:
                    daten = {}
                ergebnis = bruecke.nativ(befehl, daten)
                if ergebnis is None:
                    return self._senden(404, "text/plain", b"")
                self._senden(200, "application/json", json.dumps(ergebnis, ensure_ascii=False).encode())

            def _bg(self, name):
                if not BG_RE.match(name):
                    return self._senden(404, "text/plain", b"")
                datei = BG / name
                if not datei.exists():
                    stamm = datei.stem
                    datei = next((BG / (stamm + x) for x in (".jpg", ".jpeg", ".png") if (BG / (stamm + x)).exists()), None)
                    if datei is None:
                        return self._senden(404, "text/plain", b"")
                self._senden(200, "image/png" if datei.suffix.lower() == ".png" else "image/jpeg", datei.read_bytes())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, name="bruecke", daemon=True).start()
        protokoll(f"Start {APP_NAME} {VERSION}, Brücke auf 127.0.0.1:{self.port}")

    @property
    def start_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/index.html?t={self.token}"

    # Befehle, die keine Oberfläche brauchen
    def nativ(self, befehl: str, d: dict):
        if befehl == "cache-leeren":
            HttpCache.leeren()
            return {}
        if befehl == "autostart":
            autostart_setzen(bool(d.get("an")))
            return {}
        if befehl == "bilder-ordner":
            subprocess.Popen(["xdg-open", str(BG)])
            return {}
        if befehl == "standort":
            return {"fehler": "Der Standortdienst ist in ROAT OS ab Werk aus (Privatsphäre). "
                              "Bitte den Ort über die Suche hinzufügen."}
        if befehl == "sidebar-feed":
            return feed_schreiben(d)
        if befehl in ("tray", "benachrichtigung", "fenster-schliessen") and self.nativ_rueckruf:
            self.nativ_rueckruf(befehl, d)
            return {}
        if befehl in ("tray", "benachrichtigung", "fenster-schliessen"):
            if befehl == "benachrichtigung":
                benachrichtigen(str(d.get("titel") or APP_NAME), str(d.get("text") or ""))
            return {}
        return None


def benachrichtigen(titel: str, text: str) -> None:
    try:
        subprocess.Popen(["notify-send", "-a", APP_NAME, "-i", "roat-wetter", "-u", "critical", titel, text or " "])
    except OSError:
        pass


def autostart_setzen(an: bool) -> None:
    try:
        if an:
            AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=Roberts Wetter\nExec=roat-wetter --minimiert\n"
                                 "Icon=roat-wetter\nX-KDE-autostart-phase=2\n", encoding="utf-8")
        else:
            AUTOSTART.unlink(missing_ok=True)
    except OSError as e:
        protokoll(f"Autostart: {e}")


def feed_schreiben(d) -> dict:
    """Wie SidebarFeed.cs: höchstens 4 Orte, Feld „source“ wird nie übernommen."""
    if not isinstance(d, list):
        return {"ok": False, "fehler": "kein Array"}
    orte = [{k: v for k, v in o.items() if k.lower() != "source"} for o in d if isinstance(o, dict)][:4]
    try:
        FEED.parent.mkdir(parents=True, exist_ok=True)
        tmp = FEED.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(orte, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, FEED)
        return {"ok": True, "datei": str(FEED)}
    except OSError as e:
        return {"ok": False, "fehler": str(e)}


# ── Fenster (PySide6 / Qt WebEngine) ────────────────────────────────────────
def starte_mit_qt(bruecke: Bruecke, minimiert: bool) -> int:
    from PySide6.QtCore import QRect, Qt, QTimer, QUrl
    from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

    try:
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView
        webengine = True
    except ImportError:
        webengine = False

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("RobertsWetter")
    app.setDesktopFileName("roat-wetter")
    app.setQuitOnLastWindowClosed(False)
    symbol = QIcon.fromTheme("roat-wetter", QIcon(str(HIER / "app.ico")))
    app.setWindowIcon(symbol)

    # Nur eine Instanz: zweite Instanz holt die erste nach vorne
    schluessel = f"roberts-wetter-{os.getuid()}"
    sock = QLocalSocket()
    sock.connectToServer(schluessel)
    if sock.waitForConnected(300):
        sock.write(b"zeigen")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(schluessel)
    einzel = QLocalServer()
    einzel.listen(schluessel)

    class Fenster(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(APP_NAME)
            self.setStyleSheet("background:#061226;")
            self.beenden = False
            self.hinweis = False
            if webengine:
                profil = QWebEngineProfile("RobertsWetter", self)
                profil.setPersistentStoragePath(str(DATEN / "webengine"))
                profil.setCachePath(str(DATEN / "webengine-cache"))
                self.view = QWebEngineView(self)
                seite = Seite(profil, self.view)
                self.view.setPage(seite)
                s = seite.settings()
                s.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
                s.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
                self.view.page().setBackgroundColor(QColor(6, 18, 38))
                self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
                self.setCentralWidget(self.view)
                self.view.load(QUrl(bruecke.start_url))
            self.zustand_laden()

        def skript(self, js: str) -> None:
            if webengine:
                self.view.page().runJavaScript(js)

        def zeigen(self) -> None:
            if not webengine:
                subprocess.Popen(["xdg-open", bruecke.start_url])
                return
            self.showNormal() if self.isMinimized() else self.show()
            self.raise_()
            self.activateWindow()
            self.skript("window.RW && RW.ereignis('gezeigt')")

        def in_infobereich(self) -> None:
            self.zustand_speichern()
            self.hide()
            if not self.hinweis:
                self.hinweis = True
                tray.showMessage(APP_NAME, "Läuft im Infobereich weiter und meldet Warnungen. Beenden über Rechtsklick.",
                                 QSystemTrayIcon.MessageIcon.Information, 8000)

        def closeEvent(self, e):  # noqa: N802
            self.zustand_speichern()
            if not self.beenden:
                e.ignore()
                self.in_infobereich()
            else:
                e.accept()

        def zustand_laden(self) -> None:
            p = STORE / "fenster.json"
            self.resize(1600, 1000)
            try:
                z = json.loads(p.read_text(encoding="utf-8"))
                if z.get("W", 0) > 300 and z.get("H", 0) > 200:
                    self.setGeometry(QRect(int(z["L"]), int(z["T"]), int(z["W"]), int(z["H"])))
                self.maximiert = bool(z.get("Max"))
            except (OSError, ValueError, KeyError):
                self.maximiert = True

        def zustand_speichern(self) -> None:
            g = self.normalGeometry() if self.isMaximized() else self.geometry()
            try:
                (STORE / "fenster.json").write_text(json.dumps(
                    {"L": g.x(), "T": g.y(), "W": g.width(), "H": g.height(), "Max": self.isMaximized()}), encoding="utf-8")
            except OSError:
                pass

    if webengine:
        class Seite(QWebEnginePage):
            def acceptNavigationRequest(self, url, typ, haupt):  # noqa: N802
                if url.toString().startswith(f"http://127.0.0.1:{bruecke.port}/"):
                    return True
                if haupt and url.scheme() in ("http", "https"):
                    subprocess.Popen(["xdg-open", url.toString()])
                return False

            def createWindow(self, typ):  # noqa: N802 – Links mit target=_blank im Browser öffnen
                neu = QWebEnginePage(self.profile(), self)
                neu.urlChanged.connect(lambda u: (subprocess.Popen(["xdg-open", u.toString()]), neu.deleteLater()))
                return neu

    fenster = Fenster()

    # Infobereich mit Temperatur im Symbol
    def temp_symbol(temp: str) -> QIcon:
        pm = QPixmap(64, 64)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(6, 18, 38, 235))
        p.setPen(QColor(63, 211, 255))
        p.drawEllipse(2, 2, 60, 60)
        f = QFont("Selawik", 22 if len(temp) >= 3 else 28)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, temp)
        p.end()
        return QIcon(pm)

    tray = QSystemTrayIcon(symbol)
    menue = QMenu()
    a_oeffnen = QAction("Öffnen", menue)
    a_neu = QAction("Aktualisieren", menue)
    a_ende = QAction("Beenden", menue)
    menue.addAction(a_oeffnen)
    menue.addAction(a_neu)
    menue.addSeparator()
    menue.addAction(a_ende)
    tray.setContextMenu(menue)
    tray.setToolTip(APP_NAME)
    tray.show()

    def beenden():
        fenster.beenden = True
        fenster.zustand_speichern()
        tray.hide()
        bruecke.server.shutdown()
        app.quit()

    a_oeffnen.triggered.connect(fenster.zeigen)
    a_neu.triggered.connect(lambda: fenster.skript("window.RW && RW.ereignis('aktualisieren')"))
    a_ende.triggered.connect(beenden)
    tray.activated.connect(lambda grund: fenster.zeigen() if grund == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.messageClicked.connect(fenster.zeigen)

    def auf_verbindung():
        c = einzel.nextPendingConnection()
        if c:
            c.readyRead.connect(lambda: (c.readAll(), fenster.zeigen()))
    einzel.newConnection.connect(auf_verbindung)

    # Aufrufe aus der Brücke kommen aus einem anderen Thread → in die Qt-Schleife übergeben
    def im_ui(f):
        QTimer.singleShot(0, app, f)

    def nativ(befehl, d):
        if befehl == "tray":
            im_ui(lambda: (tray.setIcon(temp_symbol((str(d.get("temp") or "–")).replace("°", "").replace("−", "-"))),
                           tray.setToolTip(str(d.get("text") or APP_NAME)[:120])))
        elif befehl == "benachrichtigung":
            im_ui(lambda: tray.showMessage(str(d.get("titel") or APP_NAME), str(d.get("text") or " "),
                                           QSystemTrayIcon.MessageIcon.Warning, 10000))
        elif befehl == "fenster-schliessen":
            im_ui(fenster.in_infobereich)
        elif befehl == "einstellungen" and isinstance(d, dict) and "autostart" in d:
            autostart_setzen(d.get("autostart") is True)
    bruecke.nativ_rueckruf = nativ

    HttpCache.aufraeumen()
    if not webengine:
        protokoll("Qt WebEngine fehlt – Oberfläche öffnet im Standardbrowser.")
        if not minimiert:
            fenster.zeigen()
    elif not minimiert:
        fenster.showMaximized() if getattr(fenster, "maximiert", True) else fenster.show()
    return app.exec()


def main() -> int:
    minimiert = any(a.lower() == "--minimiert" for a in sys.argv[1:])
    bruecke = Bruecke()
    if "--nur-bruecke" in sys.argv[1:]:  # für Tests
        print(bruecke.start_url, flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0
    try:
        return starte_mit_qt(bruecke, minimiert)
    except ImportError as e:
        protokoll(f"PySide6 fehlt ({e}) – öffne im Browser")
        subprocess.Popen(["xdg-open", bruecke.start_url])
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main())
