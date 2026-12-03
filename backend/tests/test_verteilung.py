"""Modul Verteilung (modules/verteilung): sammelt über den Dienst verteilung.beitraege aus Haushalt, Essen, Einkauf."""

import sys
import tempfile
import unittest
from datetime import date, datetime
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
JULIA = {"X-Hearth-Person": "julia"}
URL = "/api/verteilung/uebersicht"


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Verteilung(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        einst = Einstellungen(daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin")
        self.client = TestClient(create_app(einst))
        self.tag = date(2026, 12, 7)
        for name in ("hearth_modul_einkauf", "hearth_modul_essen", "hearth_modul_haushalt", "hearth_modul_verteilung"):
            modul = sys.modules[name]
            p = mock.patch.object(modul, "heute", lambda: self.tag)
            p.start()
            self.addCleanup(p.stop)
            if hasattr(modul, "jetzt"):
                q = mock.patch.object(modul, "jetzt", lambda: datetime.combine(self.tag, datetime.min.time().replace(hour=18), ZoneInfo("Europe/Berlin")))
                q.start()
                self.addCleanup(q.stop)

    def _erledigen(self, art, eid, kopf):
        r = self.client.post(f"/api/haushalt/{art}/{eid}/erledigt", headers=kopf)
        self.assertEqual(r.status_code, 200, r.text)

    def test_leer(self):
        r = self.client.get(URL).json()
        self.assertEqual((r["von"], r["bis"], r["tage"]), ("2026-11-08", "2026-12-07", 30))
        self.assertEqual(r["gesamt"], {"jan": 0, "julia": 0})
        self.assertEqual(r["bereiche"], [])
        self.assertEqual(r["einschaetzung"]["art"], "leer")
        self.assertEqual([p["id"] for p in r["personen"]], ["jan", "julia"])

    def test_sammelt_aus_allen_modulen(self):
        bad = self.client.post("/api/haushalt/aufgaben", json={"name": "Bad", "ort": "Bad", "intervall_tage": 1, "zustaendig": "jan"}, headers=JAN).json()
        pflanze = self.client.post("/api/haushalt/pflanzen", json={"name": "Monstera", "ort": "Flur", "intervall_tage": 1}, headers=JAN).json()
        gericht = self.client.post("/api/essen/gerichte", json={"name": "Suppe"}, headers=JAN).json()
        eid = self.client.post("/api/einkauf/eintraege", json={"eintraege": [{"name": "Milch"}, {"name": "Brot"}]}, headers=JAN).json()["eintraege"]
        # Julia putzt Jans Bad an zwei Tagen, Jan gießt, kocht und plant, Julia kauft ein (zwei Einträge = ein Einkauf)
        for tag in (date(2026, 12, 5), date(2026, 12, 6)):
            self.tag = tag
            self._erledigen("aufgaben", bad["id"], JULIA)
        self.tag = date(2026, 12, 7)
        self._erledigen("pflanzen", pflanze["id"], JAN)
        self.client.post(f"/api/essen/gerichte/{gericht['id']}/gekocht", headers=JAN)
        self.client.put("/api/essen/plan/2026-12-08", json={"gericht_id": gericht["id"]}, headers=JAN)
        for e in eid:
            self.client.post(f"/api/einkauf/eintraege/{e['id']}/erledigt", headers=JULIA)

        r = self.client.get(URL, params={"tage": 7}).json()
        b = {x["bereich"]: x for x in r["bereiche"]}
        self.assertEqual(b["Aufgaben"]["je"], {"jan": 0, "julia": 2})
        self.assertEqual(b["Aufgaben"]["uebernommen"], {"jan": 0, "julia": 2})
        self.assertEqual(b["Pflanzen gegossen"]["je"], {"jan": 1, "julia": 0})
        self.assertEqual(b["Gekocht"]["je"], {"jan": 1, "julia": 0})
        self.assertEqual(b["Essen geplant"]["je"], {"jan": 1, "julia": 0})
        self.assertEqual(b["Eingekauft"]["je"], {"jan": 0, "julia": 1})
        self.assertEqual(r["gesamt"], {"jan": 3, "julia": 3})
        self.assertEqual(r["uebernommen"], {"jan": 0, "julia": 2})
        self.assertEqual(r["bereiche"][0]["bereich"], "Aufgaben")  # meiste zuerst
        self.assertEqual(r["einschaetzung"]["art"], "ausgeglichen")

        # Nur heute: Julias Putzen fällt raus; ausgeschaltetes Modul zählt nicht mit
        r = self.client.get(URL, params={"tage": 1}).json()
        self.assertEqual(r["gesamt"], {"jan": 3, "julia": 1})
        self.client.put("/api/kern/module/essen", json={"aktiv": False}, headers=JAN)
        r = self.client.get(URL, params={"tage": 7}).json()
        self.assertNotIn("Gekocht", [x["bereich"] for x in r["bereiche"]])
        self.assertEqual(self.client.get(URL, params={"tage": 0}).status_code, 422)

    def test_einschaetzung(self):
        e = sys.modules["hearth_modul_verteilung"].einschaetzung
        self.assertEqual(e({"jan": 0, "julia": 0})["art"], "leer")
        self.assertEqual(e({"jan": 4, "julia": 0})["art"], "wenig")
        self.assertEqual(e({"jan": 6, "julia": 4})["art"], "ausgeglichen")
        self.assertEqual(e({"jan": 4, "julia": 6})["art"], "ausgeglichen")
        self.assertEqual(e({"jan": 3, "julia": 7}), {"art": "deutlich", "person": "julia", "anteil": 0.7})
        self.assertEqual(e({"jan": 13, "julia": 7})["art"], "mehr")
