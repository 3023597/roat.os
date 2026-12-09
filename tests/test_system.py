"""Tests für die ROAT-Systemwerkzeuge (PIN, Heimnetz-Regel, Defender, Einrichtungs-Helfer)."""
from __future__ import annotations

import base64
import hashlib
import importlib.machinery
import importlib.util
import io
import ipaddress
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent


def laden(pfad: str, name: str):
    loader = importlib.machinery.SourceFileLoader(name, str(WURZEL / pfad))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class PinTest(unittest.TestCase):
    def setUp(self):
        self.mod = laden("system_files/usr/libexec/roat/pin-pruefen", "pin_pruefen")
        self.tmp = tempfile.TemporaryDirectory()
        self.mod.PIN_DIR = self.tmp.name
        salt = b"0123456789abcdef"
        wert = hashlib.scrypt(b"4711", salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
        Path(self.tmp.name, "robert").write_text(
            f"scrypt$16384$8$1${base64.b64encode(salt).decode()}${base64.b64encode(wert).decode()}\n")

    def pruefen(self, eingabe: bytes, user="robert") -> int:
        stdin = mock.Mock()
        stdin.buffer = io.BytesIO(eingabe)
        with mock.patch.dict(os.environ, {"PAM_USER": user}), mock.patch.object(sys, "stdin", stdin):
            return self.mod.main()

    def test_richtige_pin(self):
        self.assertEqual(self.pruefen(b"4711\0"), 0)

    def test_falsche_pin(self):
        self.assertEqual(self.pruefen(b"4712\0"), 1)

    def test_passwort_statt_pin_faellt_durch(self):
        self.assertEqual(self.pruefen(b"geheimesPasswort\0"), 1)

    def test_sperre_nach_fuenf_fehlversuchen(self):
        Path(self.tmp.name, "robert.zaehler").write_text("0 0\n")
        for _ in range(5):
            self.assertEqual(self.pruefen(b"0000\0"), 1)
        self.assertEqual(self.pruefen(b"4711\0"), 1)  # richtige PIN, aber gesperrt
        # Sperre abgelaufen (Zeit vordrehen) → richtige PIN geht und setzt den Zähler zurück
        fehl, letzte = self.mod.zaehler_lesen(str(Path(self.tmp.name, "robert.zaehler")))
        self.assertEqual(fehl, 5)
        with mock.patch.object(self.mod.time, "time", return_value=letzte + 61):
            self.assertEqual(self.pruefen(b"4711\0"), 0)
        self.assertEqual(self.mod.zaehler_lesen(str(Path(self.tmp.name, "robert.zaehler")))[0], 0)

    def test_sperrdauer_waechst_und_ist_begrenzt(self):
        self.assertEqual(self.mod.gesperrt_bis(4, 100), 0)
        self.assertEqual(self.mod.gesperrt_bis(5, 100), 160)
        self.assertEqual(self.mod.gesperrt_bis(6, 100), 220)
        self.assertEqual(self.mod.gesperrt_bis(30, 100), 3700)

    def test_fremder_benutzer(self):
        self.assertEqual(self.pruefen(b"4711\0", user="anna"), 1)

    def test_boeser_benutzername(self):
        self.assertEqual(self.pruefen(b"4711\0", user="../etc/passwd"), 1)


class HeimnetzTest(unittest.TestCase):
    def test_nur_private_netze(self):
        mod = laden("system_files/usr/libexec/roat/heimnetz-regel", "heimnetz")
        with tempfile.TemporaryDirectory() as d:
            mod.REGEL_DIR = d
            mod.FEST = os.path.join(d, "gibtsnicht")
            with mock.patch.object(mod, "netze_aktuell", return_value=[
                    ipaddress.ip_network("192.168.1.0/24"), ipaddress.ip_network("85.10.0.0/24"),
                    ipaddress.ip_network("10.0.0.0/8")]):
                mod.main()
            regeln = sorted(os.listdir(d))
            daten = [json.load(open(os.path.join(d, r)))["operator"]["data"] for r in regeln]
            self.assertEqual(daten, ["192.168.1.0/24"])  # öffentlich und zu groß (/8) werden nicht freigegeben


class DefenderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_DATA_HOME"] = self.tmp.name
        self.mod = laden("system_files/usr/bin/roat-defender", "roat_defender")

    def test_fund_kommt_in_quarantaene_und_zurueck(self):
        datei = Path(self.tmp.name, "eicar.com")
        datei.write_text("X5O!P%@AP")
        with mock.patch.object(self.mod, "scannen", return_value=[(str(datei), "Eicar-Signature")]), \
                mock.patch.object(self.mod, "melden"):
            self.assertEqual(self.mod.befehl_scan([str(datei)]), 1)
        self.assertFalse(datei.exists())
        q = self.mod.quarantaene_liste()
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]["fund"], "Eicar-Signature")
        self.assertEqual(self.mod.befehl_wiederherstellen(q[0]["id"], loeschen=False), 0)
        self.assertTrue(datei.exists())

    def test_ungueltige_kennung(self):
        self.assertEqual(self.mod.befehl_wiederherstellen("../../x", loeschen=True), 2)


class HelferTest(unittest.TestCase):
    def test_unbekannte_aktion_und_root_pflicht(self):
        mod = laden("system_files/usr/libexec/roat/einrichtung-helfer", "helfer")
        with mock.patch.object(os, "geteuid", return_value=0), \
                mock.patch.object(sys, "stdin", io.StringIO('{"aktion": "rm -rf /"}')), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(mod.main(), 1)
            self.assertIn("Unbekannte Aktion", out.getvalue())

    def test_heimnetz_lehnt_internet_ab(self):
        mod = laden("system_files/usr/libexec/roat/einrichtung-helfer", "helfer2")
        with self.assertRaises(mod.Fehler):
            mod.heimnetz({"netze": ["8.8.8.0/24"]})

    def test_formatieren_braucht_bestaetigung(self):
        mod = laden("system_files/usr/libexec/roat/einrichtung-helfer", "helfer3")
        with self.assertRaises(mod.Fehler):
            mod.laufwerk_formatieren({"geraet": "/dev/sdb"})
        with self.assertRaises(mod.Fehler):
            mod.laufwerk_formatieren({"geraet": "/dev/sdb; rm -rf /", "bestaetigung": "FORMATIEREN"})


if __name__ == "__main__":
    unittest.main()
