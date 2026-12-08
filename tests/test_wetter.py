"""Tests für die Linux-Brücke von Roberts Wetter (ohne Fenster)."""
from __future__ import annotations

import http.cookiejar
import importlib.util
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


class WetterBrueckeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_DATA_HOME"] = cls.tmp.name
        spec = importlib.util.spec_from_file_location("rw", WURZEL / "apps/wetter/roberts_wetter.py")
        cls.rw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.rw)
        cls.b = cls.rw.Bruecke()
        cls.basis = f"http://127.0.0.1:{cls.b.port}"
        cls.jar = http.cookiejar.CookieJar()
        cls.oeffner = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cls.jar))
        cls.oeffner.open(cls.b.start_url).read()

    @classmethod
    def tearDownClass(cls):
        cls.b.server.shutdown()

    def test_ohne_cookie_kein_zugriff(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(self.basis + "/store/orte.json")
        self.assertEqual(e.exception.code, 403)

    def test_speichern_und_laden(self):
        req = urllib.request.Request(self.basis + "/store/orte.json", data=b'{"liste": []}', method="PUT")
        self.oeffner.open(req).read()
        self.assertEqual(json.loads(self.oeffner.open(self.basis + "/store/orte.json").read()), {"liste": []})

    def test_nur_freigegebene_server(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.oeffner.open(self.basis + "/proxy?u=https%3A%2F%2Fbeispiel.invalid%2F&maxAge=0")
        self.assertEqual(e.exception.code, 403)

    def test_sidebar_feed_ohne_source(self):
        req = urllib.request.Request(self.basis + "/native/sidebar-feed", method="POST",
                                     data=json.dumps([{"ort": "A", "source": "x"}] * 6).encode())
        antwort = json.loads(self.oeffner.open(req).read())
        self.assertTrue(antwort["ok"])
        feed = json.loads(Path(antwort["datei"]).read_text())
        self.assertEqual(len(feed), 4)
        self.assertNotIn("source", feed[0])

    def test_oberflaeche_wird_ausgeliefert(self):
        self.assertIn(b"<html", self.oeffner.open(self.basis + "/index.html").read().lower())


if __name__ == "__main__":
    unittest.main()
