"""Modul Wetter (modules/wetter) mit nachgestellten Open-Meteo-Antworten (kein Netz nötig)."""

import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

from hearth.config import Einstellungen

PROJEKT = Path(__file__).resolve().parents[2]
JAN = {"X-Hearth-Person": "jan"}
BERLIN = ZoneInfo("Europe/Berlin")


def antwort(temp=3.4):
    stunden = [f"2026-12-07T{h:02d}:00" for h in range(24)] + [f"2026-12-08T{h:02d}:00" for h in range(24)]
    return {
        "current": {"time": "2026-12-07T10:15", "temperature_2m": temp, "apparent_temperature": 0.5, "weather_code": 61, "is_day": 1, "wind_speed_10m": 12.0, "precipitation": 0.2},
        "hourly": {
            "time": stunden,
            "temperature_2m": [float(i) for i in range(48)],
            "weather_code": [3] * 48,
            "precipitation_probability": [40] * 48,
            "is_day": [1] * 48,
        },
        "daily": {
            "time": ["2026-12-07", "2026-12-08"],
            "weather_code": [61, 0],
            "temperature_2m_max": [5.1, 7.0],
            "temperature_2m_min": [-1.0, 1.5],
            "precipitation_probability_max": [80, None],
            "sunrise": ["2026-12-07T08:12", "2026-12-08T08:13"],
            "sunset": ["2026-12-07T16:01", "2026-12-08T16:01"],
        },
    }


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Wetter(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        einst = Einstellungen(daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin")
        self.client = TestClient(create_app(einst))
        self.modul = sys.modules["hearth_modul_wetter"]
        self.zeit = datetime(2026, 12, 7, 10, 20, tzinfo=BERLIN)
        self.urls = []
        self.antwort = antwort()

        def holen(url):
            self.urls.append(url)
            if isinstance(self.antwort, Exception):
                raise self.antwort
            return self.antwort

        for name, wert in (("jetzt", lambda: self.zeit), ("holen", holen)):
            p = mock.patch.object(self.modul, name, wert)
            p.start()
            self.addCleanup(p.stop)

    def _ort(self):
        r = self.client.put("/api/wetter/ort", json={"name": " Hildesheim ", "region": "Niedersachsen", "breite": 52.15077, "laenge": 9.95112}, headers=JAN)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_ohne_ort(self):
        self.assertIsNone(self.client.get("/api/wetter/ort").json())
        self.assertEqual(self.client.get("/api/wetter/vorhersage").json(), {"ort": None})
        self.assertEqual(self.urls, [])

    def test_ort_pruefen(self):
        self.assertEqual(self.client.put("/api/wetter/ort", json={"name": "X", "breite": 1, "laenge": 1}).status_code, 400)
        self.assertEqual(self.client.put("/api/wetter/ort", json={"name": "X", "breite": 91, "laenge": 1}, headers=JAN).status_code, 422)
        self.assertEqual(self._ort(), {"name": "Hildesheim", "region": "Niedersachsen", "breite": 52.1508, "laenge": 9.9511})

    def test_vorhersage_und_zwischenspeicher(self):
        self._ort()
        r = self.client.get("/api/wetter/vorhersage").json()
        self.assertIn("latitude=52.1508", self.urls[0])
        self.assertIn("timezone=Europe%2FBerlin", self.urls[0])
        self.assertEqual(r["aktuell"]["temperatur"], 3.4)
        self.assertEqual(r["aktuell"]["code"], 61)
        self.assertEqual(r["stunden"][0]["zeit"], "2026-12-07T10:00")  # ab der laufenden Stunde
        self.assertEqual(len(r["stunden"]), 24)
        self.assertEqual(r["tage"][0], {"datum": "2026-12-07", "code": 61, "max": 5.1, "min": -1.0, "regen": 80, "aufgang": "2026-12-07T08:12", "untergang": "2026-12-07T16:01"})
        self.assertIsNone(r["tage"][1]["regen"])
        self.assertIsNone(r["fehler"])
        # innerhalb von 30 Minuten kein neuer Abruf, danach schon
        self.zeit += timedelta(minutes=20)
        self.client.get("/api/wetter/vorhersage")
        self.assertEqual(len(self.urls), 1)
        self.zeit += timedelta(minutes=15)
        self.antwort = antwort(temp=8.0)
        self.assertEqual(self.client.get("/api/wetter/vorhersage").json()["aktuell"]["temperatur"], 8.0)
        self.assertEqual(len(self.urls), 2)

    def test_fehler_behaelt_letzten_stand(self):
        self._ort()
        self.client.get("/api/wetter/vorhersage")
        self.zeit += timedelta(hours=1)
        self.antwort = OSError("kein Netz")
        r = self.client.get("/api/wetter/vorhersage").json()
        self.assertEqual(r["aktuell"]["temperatur"], 3.4)
        self.assertIn("nicht erreichbar", r["fehler"])
        # nach einem Fehler erst nach 5 Minuten wieder versuchen
        self.client.get("/api/wetter/vorhersage")
        self.assertEqual(len(self.urls), 2)
        self.zeit += timedelta(minutes=6)
        self.antwort = antwort(temp=1.0)
        r = self.client.get("/api/wetter/vorhersage").json()
        self.assertEqual((r["aktuell"]["temperatur"], r["fehler"]), (1.0, None))

    def test_neuer_ort_holt_sofort_und_loeschen(self):
        self._ort()
        self.client.get("/api/wetter/vorhersage")
        self.client.put("/api/wetter/ort", json={"name": "Berlin", "breite": 52.52, "laenge": 13.41}, headers=JAN)
        self.client.get("/api/wetter/vorhersage")
        self.assertEqual(len(self.urls), 2)
        self.assertIn("latitude=52.52", self.urls[1])
        self.assertEqual(self.client.delete("/api/wetter/ort", headers=JAN).status_code, 204)
        self.assertEqual(self.client.get("/api/wetter/vorhersage").json(), {"ort": None})

    def test_suche(self):
        self.antwort = {"results": [
            {"name": "Hildesheim", "latitude": 52.15, "longitude": 9.95, "admin1": "Niedersachsen", "admin3": "Landkreis Hildesheim", "country": "Deutschland"},
            {"name": "Ohne Koordinaten"},
        ]}
        r = self.client.get("/api/wetter/suche", params={"q": "Hildes"}).json()
        self.assertEqual(r, [{"name": "Hildesheim", "region": "Landkreis Hildesheim, Niedersachsen, Deutschland", "breite": 52.15, "laenge": 9.95}])
        self.assertIn("language=de", self.urls[0])
        self.antwort = {}
        self.assertEqual(self.client.get("/api/wetter/suche", params={"q": "xyz"}).json(), [])
        self.antwort = OSError("weg")
        self.assertEqual(self.client.get("/api/wetter/suche", params={"q": "xyz"}).status_code, 502)
        self.assertEqual(self.client.get("/api/wetter/suche", params={"q": "x"}).status_code, 422)
