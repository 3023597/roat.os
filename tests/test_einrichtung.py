"""Tests für Einrichtungsassistent (Profil, Monitore, Steam-Bibliothek) und Spiele-Import."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "apps/einrichtung"))
sys.path.insert(0, str(WURZEL / "apps/spiele-import"))

from roat_einrichtung import profil as PR  # noqa: E402
from roat_einrichtung import schritte as S  # noqa: E402
import roat_spiele_import as SI  # noqa: E402

BEISPIEL = {"format": "roat-profil-1", "name": "Test-PC",
            "monitore": [{"modell": "Beispiel TV", "anschluss": "HDMI", "aufloesung": "3840x2160", "hz": 60,
                          "skalierung": 1.15, "position": [0, 0], "primaer": True},
                         {"modell": "Beispiel Monitor", "anschluss": "DP", "aufloesung": "1920x1080", "hz": 60,
                          "skalierung": 1.15, "position": [3200, 120], "drehung": "right"}],
            "netz": {"heimnetz": ["192.168.1.0/24"], "dns": ["9.9.9.9"]},
            "netzlaufwerke": {"server": "nas", "freigaben": [{"name": "Musik (NAS)", "freigabe": "musik"}]}}


class ProfilTest(unittest.TestCase):
    def test_zip_laden_nur_bekannte_dateien(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d, "p.zip")
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("profil.json", json.dumps(BEISPIEL))
                zf.writestr("../../boese.sh", "rm -rf ~")
                zf.writestr("hintergrund.png", b"\x89PNG")
            p = PR.laden(z)
            self.assertEqual(p.name, "Test-PC")
            self.assertTrue(p.datei("hintergrund") is None)  # nicht im Profil eingetragen
            self.assertFalse((p.ordner / "boese.sh").exists())
            self.assertFalse(Path(d).parent.joinpath("boese.sh").exists())
            self.assertTrue(any("Netzlaufwerke" in z for z in p.zusammenfassung()))
            p.schliessen()

    def test_oeffentliches_heimnetz_abgelehnt(self):
        d = dict(BEISPIEL, netz={"heimnetz": ["8.8.8.0/24"]})
        with self.assertRaises(PR.ProfilFehler):
            PR.pruefen(d)

    def test_speichern_und_wieder_laden(self):
        with tempfile.TemporaryDirectory() as d:
            ziel = PR.speichern(BEISPIEL, Path(d, "neu"))
            self.assertEqual(ziel.suffix, ".zip")
            self.assertEqual(PR.laden(ziel).daten["netzlaufwerke"]["server"], "nas")


class MonitorTest(unittest.TestCase):
    def test_edid_name(self):
        edid = bytearray(128)
        edid[8], edid[9] = 0x1E, 0x6D  # Herstellerkennung „GSM“
        edid[54:72] = bytes([0, 0, 0, 0xFC, 0]) + b"Beispiel TV\n "
        self.assertIn("Beispiel TV", S.edid_name(bytes(edid)))

    def test_zuordnung_und_befehl(self):
        erkannt = [{"anschluss": "HDMI-A-1", "name": "XYZ Beispiel TV", "verbunden": True},
                   {"anschluss": "DP-1", "name": "ABC Beispiel Monitor", "verbunden": True},
                   {"anschluss": "DP-2", "name": "Fremd", "verbunden": True}]
        with mock.patch.object(S, "monitore_erkennen", return_value=erkannt), \
                mock.patch.object(S.shutil, "which", return_value="/usr/bin/kscreen-doctor"), \
                mock.patch.object(S, "lauf", return_value=(0, "")) as lauf:
            ok, _ = S.monitore_anwenden(BEISPIEL["monitore"] + [{"modell": "Fremd", "aktiv": False}])
        args = lauf.call_args[0][0]
        self.assertTrue(ok)
        self.assertIn("output.HDMI-A-1.mode.3840x2160@60", args)
        self.assertIn("output.HDMI-A-1.priority.1", args)
        self.assertIn("output.DP-1.rotation.right", args)
        self.assertIn("output.DP-1.position.3200,120", args)
        self.assertIn("output.DP-2.disable", args)


class SteamTest(unittest.TestCase):
    def test_bibliothek_eintragen(self):
        with tempfile.TemporaryDirectory() as d:
            vdf = Path(d, "libraryfolders.vdf")
            vdf.write_text('"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"/home/x/.local/share/Steam"\n\t}\n}\n')
            with mock.patch.object(S, "steam_libraryfolders", return_value=vdf), \
                    mock.patch.object(S, "ROAT_CFG", Path(d, "cfg")), \
                    mock.patch.object(S, "lauf", return_value=(1, "")):
                ok, text = S.steam_bibliothek_eintragen(Path(d, "SteamLibrary"))
            inhalt = vdf.read_text()
            self.assertTrue(ok, text)
            self.assertIn(f'"{Path(d, "SteamLibrary")}"', inhalt)
            self.assertIn('\t"1"\n', inhalt)
            self.assertEqual(inhalt.count("{"), inhalt.count("}"))

    def test_spiele_finden(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d, "SPIELE", "SteamLibrary", "steamapps")
            (lib / "common" / "Cyberpunk 2077").mkdir(parents=True)
            (lib / "appmanifest_1091500.acf").write_text(
                '"AppState"\n{\n\t"appid"\t\t"1091500"\n\t"name"\t\t"Cyberpunk 2077"\n'
                '\t"installdir"\t\t"Cyberpunk 2077"\n\t"SizeOnDisk"\t\t"70000000000"\n}\n')
            with mock.patch.object(SI, "ziel_bibliothek", return_value=None):
                spiele = SI.finde_steam_spiele([Path(d)])
            self.assertEqual([s["appid"] for s in spiele], ["1091500"])
            self.assertEqual(spiele[0]["groesse"], 70_000_000_000)


if __name__ == "__main__":
    unittest.main()


class MonitorZuordnungTest(unittest.TestCase):
    ERKANNT = [{"anschluss": "DP-1", "name": "GSM LG TV", "verbunden": True},
               {"anschluss": "DP-2", "name": "MSI Beispiel 27", "verbunden": True},
               {"anschluss": "HDMI-A-1", "name": "TCL", "verbunden": True}]

    def test_modellname_vor_anschlussart_reihenfolge_egal(self):
        # Der erste Wunsch hat keinen passenden Namen und nur „DP“ – er darf erst zum Schluss den übrig
        # gebliebenen DP-Anschluss bekommen, nicht vorher einen beliebigen.
        wuensche = [{"modell": "Unbekannt", "anschluss": "DP"},
                    {"modell": "Beispiel 27", "anschluss": "DP"},
                    {"modell": "TCL", "anschluss": "HDMI"}]
        self.assertEqual(S.monitore_zuordnen(wuensche, self.ERKANNT), ["DP-1", "DP-2", "HDMI-A-1"])

    def test_kscreen_befehle(self):
        wuensche = [{"modell": "TCL", "anschluss": "HDMI", "aufloesung": "3840x2160", "hz": 60, "skalierung": 1.15,
                     "position": [0, 0], "primaer": True},
                    {"modell": "Beispiel 27", "anschluss": "DP", "aufloesung": "1920x1080", "hz": 60,
                     "skalierung": 1.15, "drehung": "right", "position": [3200, 120]},
                    {"modell": "LG", "anschluss": "DP", "aktiv": False}]
        aufrufe = []
        with mock.patch.object(S, "monitore_erkennen", return_value=self.ERKANNT), \
                mock.patch.object(S.shutil, "which", return_value="/usr/bin/kscreen-doctor"), \
                mock.patch.object(S, "lauf", side_effect=lambda cmd, **k: (aufrufe.append(cmd), (0, ""))[1]):
            ok, text = S.monitore_anwenden(wuensche)
        self.assertTrue(ok, text)
        args = aufrufe[0][1:]
        self.assertIn("output.HDMI-A-1.mode.3840x2160@60", args)
        self.assertIn("output.HDMI-A-1.scale.1.15", args)
        self.assertIn("output.HDMI-A-1.priority.1", args)
        self.assertIn("output.DP-2.rotation.right", args)
        self.assertIn("output.DP-2.position.3200,120", args)
        self.assertIn("output.DP-1.disable", args)
        self.assertNotIn("output.DP-1.enable", args)
