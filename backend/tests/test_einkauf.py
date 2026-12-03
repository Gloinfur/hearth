"""Modul Einkauf (modules/einkauf) und Wochenplan (modules/essen) über die echte App mit allen Projektmodulen."""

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
URL = "/api/einkauf"


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Einkauf(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        self.einst = Einstellungen(
            daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin"
        )
        self.client = TestClient(create_app(self.einst))
        self.tag = date(2026, 12, 7)  # Montag
        for name in ("hearth_modul_einkauf", "hearth_modul_essen"):
            modul = sys.modules[name]
            p1 = mock.patch.object(modul, "heute", lambda: self.tag)
            p2 = mock.patch.object(modul, "jetzt", lambda: datetime.combine(self.tag, datetime.min.time().replace(hour=10), ZoneInfo("Europe/Berlin")))
            p1.start(), p2.start()
            self.addCleanup(p1.stop)
            self.addCleanup(p2.stop)
        self.modul = sys.modules["hearth_modul_einkauf"]

    def _dazu(self, *namen, kopf=JAN):
        r = self.client.post(f"{URL}/eintraege", json={"eintraege": [{"name": n} for n in namen]}, headers=kopf)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def _liste(self):
        return self.client.get(f"{URL}/liste").json()["eintraege"]

    # ---------- Zerlegen und Zusammenzählen ----------

    def test_zerlegen_und_mengen_addieren(self):
        z = self.modul.zerlegen
        self.assertEqual(z("2 l Milch"), ("2 l", "Milch"))
        self.assertEqual(z("500g Hack"), ("500 g", "Hack"))
        self.assertEqual(z("6 Eier"), ("6", "Eier"))
        self.assertEqual(z("Brot"), ("", "Brot"))
        self.assertEqual(z("1 Dose"), ("", "1 Dose"))
        a = self.modul.mengen_addieren
        self.assertEqual(a("200 g", "300 g"), "500 g")
        self.assertEqual(a("2", "1"), "3")
        self.assertEqual(a("0,5 l", "1 L"), "1,5 l")
        self.assertEqual(a("1 Dose", "400 g"), "1 Dose + 400 g")
        self.assertEqual(a("", "2"), "2")

    # ---------- Liste ----------

    def test_hinzufuegen_zusammenlegen_und_ohne_profil(self):
        self.assertEqual(self.client.post(f"{URL}/eintraege", json={"eintraege": [{"name": "Milch"}]}).status_code, 400)
        r = self._dazu("2 l Milch", "Brot", kopf=JULIA)
        self.assertEqual((r["neu"], r["zusammengelegt"]), (2, 0))
        r = self._dazu("1 l milch", "Brot")
        self.assertEqual((r["neu"], r["zusammengelegt"]), (0, 2))
        liste = {e["name"]: e for e in r["eintraege"]}
        self.assertEqual(liste["Milch"]["menge"], "3 l")
        self.assertEqual(liste["Brot"]["menge"], "")
        self.assertEqual(liste["Milch"]["von"], "julia")

    def test_stand_fuer_den_abgleich(self):
        self._dazu("Butter")
        r = self.client.get(f"{URL}/liste").json()
        stand = r["stand"]
        self.assertTrue(self.client.get(f"{URL}/liste", params={"stand": stand}).json()["unveraendert"])
        self._dazu("Käse", kopf=JULIA)
        r2 = self.client.get(f"{URL}/liste", params={"stand": stand}).json()
        self.assertNotIn("unveraendert", r2)
        self.assertEqual([e["name"] for e in r2["eintraege"]], ["Butter", "Käse"])
        # Neuer Tag = neuer Stand (gestern Abgehaktes fällt weg)
        self.tag = date(2026, 12, 8)
        self.assertNotIn("unveraendert", self.client.get(f"{URL}/liste", params={"stand": r2["stand"]}).json())

    def test_abhaken_zuruecknehmen_aufraeumen(self):
        ids = {e["name"]: e["id"] for e in self._dazu("Butter", "Käse", "Äpfel")["eintraege"]}
        r = self.client.post(f"{URL}/eintraege/{ids['Käse']}/erledigt", headers=JULIA).json()
        kaese = next(e for e in r["eintraege"] if e["name"] == "Käse")
        self.assertTrue(kaese["erledigt"])
        self.assertEqual(kaese["erledigt_von"], "julia")
        self.assertEqual([e["name"] for e in r["eintraege"]], ["Butter", "Äpfel", "Käse"])  # Abgehaktes unten
        # Abgehaktes zählt beim Zusammenlegen nicht: neuer Eintrag
        self.assertEqual(self._dazu("Käse")["neu"], 1)
        r = self.client.delete(f"{URL}/eintraege/{ids['Käse']}/erledigt", headers=JAN).json()
        self.assertFalse(next(e for e in r["eintraege"] if e["id"] == ids["Käse"])["erledigt"])
        self.client.post(f"{URL}/eintraege/{ids['Butter']}/erledigt", headers=JAN)
        r = self.client.post(f"{URL}/aufraeumen", headers=JAN).json()
        self.assertNotIn("Butter", [e["name"] for e in r["eintraege"]])

    def test_abgehaktes_verschwindet_am_naechsten_tag(self):
        ids = {e["name"]: e["id"] for e in self._dazu("Butter", "Käse")["eintraege"]}
        self.client.post(f"{URL}/eintraege/{ids['Butter']}/erledigt", headers=JAN)
        self.assertEqual(len(self._liste()), 2)
        self.tag = date(2026, 12, 8)
        self.assertEqual([e["name"] for e in self._liste()], ["Käse"])
        self.assertEqual(self.client.post(f"{URL}/eintraege/{ids['Butter']}/erledigt", headers=JAN).status_code, 404)

    def test_aendern_entfernen_wiederherstellen(self):
        eid = self._dazu("Milch")["eintraege"][0]["id"]
        r = self.client.put(f"{URL}/eintraege/{eid}", json={"name": " Hafermilch ", "menge": "2 l"}, headers=JULIA).json()
        self.assertEqual((r["eintraege"][0]["name"], r["eintraege"][0]["menge"]), ("Hafermilch", "2 l"))
        self.assertEqual(self.client.delete(f"{URL}/eintraege/{eid}", headers=JULIA).json()["eintraege"], [])
        self.assertEqual(self.client.delete(f"{URL}/eintraege/{eid}", headers=JULIA).status_code, 404)
        self.assertEqual(len(self.client.post(f"{URL}/eintraege/{eid}/wiederherstellen", headers=JULIA).json()["eintraege"]), 1)
        self.assertEqual(self.client.put(f"{URL}/eintraege/{eid}", json={"name": " "}, headers=JAN).status_code, 422)

    def test_haeufig(self):
        self._dazu("Milch", "Brot")
        eid = self._liste()[0]["id"]
        self.client.delete(f"{URL}/eintraege/{eid}", headers=JAN)
        self._dazu("milch")
        self.assertEqual(self.client.get(f"{URL}/haeufig").json(), ["milch", "Brot"])

    # ---------- Wochenplan und Übernahme ----------

    def _gericht(self, name, zutaten):
        r = self.client.post("/api/essen/gerichte", json={"name": name, "zutaten": zutaten}, headers=JAN)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

    def test_wochenplan(self):
        gid = self._gericht("Lasagne", ["500 g Hack"])
        self.assertEqual(self.client.put("/api/essen/plan/2026-12-07", json={"gericht_id": gid}).status_code, 400)  # ohne Profil
        r = self.client.put("/api/essen/plan/2026-12-07", json={"gericht_id": gid}, headers=JULIA)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["name"], r.json()["von"]), ("Lasagne", "julia"))
        r = self.client.put("/api/essen/plan/2026-12-08", json={"text": "  Reste "}, headers=JAN).json()
        self.assertEqual((r["name"], r["gericht_id"]), ("Reste", None))
        for falsch in ({}, {"text": " "}, {"gericht_id": 999}):
            self.assertIn(self.client.put("/api/essen/plan/2026-12-09", json=falsch, headers=JAN).status_code, (404, 422), falsch)
        self.assertEqual(self.client.put("/api/essen/plan/2026-13-01", json={"text": "x"}, headers=JAN).status_code, 422)
        woche = self.client.get("/api/essen/plan", params={"von": "2026-12-07", "tage": 7}).json()
        self.assertEqual([(t["datum"], t["name"]) for t in woche], [("2026-12-07", "Lasagne"), ("2026-12-08", "Reste")])
        self.assertEqual(len(self.client.get("/api/essen/plan", params={"tage": 1}).json()), 1)  # ab heute
        # Ersetzen, freigeben, gelöschtes Gericht bleibt sichtbar
        self.client.put("/api/essen/plan/2026-12-08", json={"gericht_id": gid}, headers=JAN)
        self.assertEqual(self.client.delete("/api/essen/plan/2026-12-08", headers=JAN).status_code, 204)
        self.client.delete(f"/api/essen/gerichte/{gid}", headers=JAN)
        woche = self.client.get("/api/essen/plan", params={"von": "2026-12-07"}).json()
        self.assertEqual([(t["name"], t["gericht_geloescht"]) for t in woche], [("Lasagne", True)])

    def test_vorschlaege_aus_dem_wochenplan(self):
        lasagne = self._gericht("Lasagne", ["500 g Hack", "2 Zwiebeln", "Salz", "1 Dose Tomaten"])
        chili = self._gericht("Chili", ["250 g Hack", "1 Zwiebel", "Kidneybohnen"])
        self.client.put("/api/essen/plan/2026-12-07", json={"gericht_id": lasagne}, headers=JAN)
        self.client.put("/api/essen/plan/2026-12-09", json={"gericht_id": chili}, headers=JAN)
        self.client.put("/api/essen/plan/2026-12-20", json={"gericht_id": chili}, headers=JAN)  # außerhalb
        self.client.put("/api/essen/plan/2026-12-10", json={"text": "Reste"}, headers=JAN)
        self._dazu("Kidneybohnen")
        r = self.client.get(f"{URL}/vorschlaege").json()
        self.assertEqual((r["von"], r["bis"], r["anbieter"]), ("2026-12-07", "2026-12-13", True))
        z = {x["name"]: x for x in r["zutaten"]}
        self.assertEqual(z["Hack"]["menge"], "750 g")
        self.assertEqual(z["Hack"]["quellen"], ["Lasagne (Mo)", "Chili (Mi)"])
        self.assertEqual(z["Zwiebeln"]["menge"], "2")  # „Zwiebel“ und „Zwiebeln“ bleiben getrennt
        self.assertTrue(z["Salz"]["vorrat"])
        self.assertTrue(z["Kidneybohnen"]["schon_drauf"])
        # Übernehmen: Menge wird nicht noch einmal zerlegt, gleiche Namen zusammengelegt
        r = self.client.post(
            f"{URL}/eintraege",
            json={"eintraege": [{"name": "Hack", "menge": "750 g", "quelle": "Lasagne (Mo), Chili (Mi)"}, {"name": "Kidneybohnen", "menge": "", "quelle": "Chili (Mi)"}]},
            headers=JULIA,
        ).json()
        liste = {e["name"]: e for e in r["eintraege"]}
        self.assertEqual((liste["Hack"]["menge"], liste["Hack"]["quelle"]), ("750 g", "Lasagne (Mo), Chili (Mi)"))
        self.assertEqual(liste["Kidneybohnen"]["quelle"], "Chili (Mi)")
        self.assertEqual(self.client.get(f"{URL}/vorschlaege", params={"von": "2026-12-09", "bis": "2026-12-01"}).status_code, 422)

    def test_vorschlaege_ohne_essen(self):
        self.client.put("/api/kern/module/essen", json={"aktiv": False}, headers=JAN)
        r = self.client.get(f"{URL}/vorschlaege").json()
        self.assertEqual((r["anbieter"], r["zutaten"]), (False, []))
