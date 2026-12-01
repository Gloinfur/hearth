"""Modul Haushalt (modules/haushalt) über die echte App mit allen Projektmodulen."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

from hearth.config import Einstellungen

PROJEKT = Path(__file__).resolve().parents[2]
JAN = {"X-Hearth-Person": "jan"}
JULIA = {"X-Hearth-Person": "julia"}


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Haushalt(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        self.einst = Einstellungen(
            daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin"
        )
        self.client = TestClient(create_app(self.einst))
        self.tag = date(2026, 12, 1)
        modul = sys.modules["hearth_modul_haushalt"]
        patcher = mock.patch.object(modul, "heute", lambda: self.tag)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _aufgabe(self, **daten):
        werte = {"name": "Hauptbad reinigen", "ort": "Hauptbad", "intervall_tage": 7, "zustaendig": "julia"} | daten
        r = self.client.post("/api/haushalt/aufgaben", json=werte, headers=JAN)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def test_modul_ist_bereit(self):
        m = {x["id"]: x for x in self.client.get("/api/kern/module").json()}
        self.assertEqual(m["haushalt"]["stand"], "bereit")
        self.assertTrue(m["haushalt"]["widget"])
        self.assertIsNone(m["haushalt"]["fehler"])

    def test_anlegen_ist_ab_heute_faellig(self):
        a = self._aufgabe(name="  Wischen ", ort="Ganzes Haus")
        self.assertEqual((a["name"], a["ort"], a["zustaendig"]), ("Wischen", "Ganzes Haus", "julia"))
        self.assertEqual(a["faellig_am"], "2026-12-01")
        self.assertEqual(a["tage_bis"], 0)
        self.assertFalse(a["erledigt_heute"])
        self.assertEqual(len(self.client.get("/api/haushalt/aufgaben").json()), 1)

    def test_eingaben_werden_geprueft(self):
        url = "/api/haushalt/aufgaben"
        gut = {"name": "Wischen", "ort": "Flur", "intervall_tage": 7, "zustaendig": "jan"}
        self.assertEqual(self.client.post(url, json=gut).status_code, 400)  # ohne Profil
        for falsch in ({"zustaendig": "charlotte"}, {"zustaendig": "alle"}, {"intervall_tage": 0}, {"name": "  "}):
            with self.subTest(falsch=falsch):
                self.assertEqual(self.client.post(url, json=gut | falsch, headers=JAN).status_code, 422)
        ohne = {k: v for k, v in gut.items() if k != "zustaendig"}
        self.assertEqual(self.client.post(url, json=ohne, headers=JAN).status_code, 422)

    def test_abhaken_setzt_naechsten_termin_und_verlauf(self):
        a = self._aufgabe()
        r = self.client.post(f"/api/haushalt/aufgaben/{a['id']}/erledigt", headers=JAN)
        self.assertEqual(r.status_code, 200)
        e = r.json()
        # Aufgabe gehört Julia, erledigen darf trotzdem jeder; der Verlauf zeigt, wer es war
        self.assertTrue(e["erledigt_heute"])
        self.assertEqual(e["erledigt_von"], "jan")
        self.assertEqual(e["zuletzt"], "2026-12-01")
        self.assertEqual(e["faellig_am"], "2026-12-08")
        self.assertEqual(e["tage_bis"], 7)
        # zweites Abhaken am selben Tag zählt nicht doppelt
        self.client.post(f"/api/haushalt/aufgaben/{a['id']}/erledigt", headers=JULIA)
        v = self.client.get(f"/api/haushalt/aufgaben/{a['id']}/verlauf").json()
        self.assertEqual([(x["person"], x["datum"]) for x in v], [("jan", "2026-12-01")])
        # am nächsten Tag nicht mehr „erledigt“, aber noch nicht fällig
        self.tag = date(2026, 12, 2)
        e = self.client.get("/api/haushalt/aufgaben").json()[0]
        self.assertFalse(e["erledigt_heute"])
        self.assertEqual(e["tage_bis"], 6)
        # überfällig
        self.tag = date(2026, 12, 10)
        self.assertEqual(self.client.get("/api/haushalt/aufgaben").json()[0]["tage_bis"], -2)

    def test_zuruecknehmen_stellt_alten_stand_her(self):
        a = self._aufgabe()
        url = f"/api/haushalt/aufgaben/{a['id']}/erledigt"
        self.client.post(url, headers=JULIA)
        self.tag = date(2026, 12, 9)
        self.client.post(url, headers=JAN)
        r = self.client.delete(url, headers=JULIA)
        self.assertEqual(r.status_code, 200)
        e = r.json()
        self.assertEqual(e["zuletzt"], "2026-12-01")
        self.assertEqual(e["tage_bis"], -1)
        self.assertFalse(e["erledigt_heute"])
        self.assertEqual(len(self.client.get(f"/api/haushalt/aufgaben/{a['id']}/verlauf").json()), 1)
        # nichts mehr von heute da → 409
        self.assertEqual(self.client.delete(url, headers=JULIA).status_code, 409)

    def test_zuruecknehmen_nach_erstem_abhaken_macht_wieder_faellig(self):
        a = self._aufgabe()
        url = f"/api/haushalt/aufgaben/{a['id']}/erledigt"
        self.client.post(url, headers=JAN)
        e = self.client.delete(url, headers=JAN).json()
        self.assertIsNone(e["zuletzt"])
        self.assertEqual(e["tage_bis"], 0)

    def test_aendern_und_loeschen(self):
        a = self._aufgabe()
        url = f"/api/haushalt/aufgaben/{a['id']}"
        r = self.client.put(url, json={"name": "Bad putzen", "ort": "Hauptbad", "intervall_tage": 14, "zustaendig": "jan"}, headers=JULIA)
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["name"], r.json()["zustaendig"], r.json()["intervall_tage"]), ("Bad putzen", "jan", 14))
        self.assertEqual(self.client.delete(url, headers=JULIA).status_code, 204)
        self.assertEqual(self.client.get("/api/haushalt/aufgaben").json(), [])
        self.assertEqual(self.client.put(url, json={"name": "x", "ort": "y", "intervall_tage": 1, "zustaendig": "jan"}, headers=JAN).status_code, 404)
        self.assertEqual(self.client.post(url + "/erledigt", headers=JAN).status_code, 404)

    def test_pflanzen_ohne_zustaendig(self):
        r = self.client.post(
            "/api/haushalt/pflanzen",
            json={"name": "Monstera", "ort": "Wohnzimmer", "intervall_tage": 7, "hinweis": "Erde 2 cm tief trocken"},
            headers=JULIA,
        )
        self.assertEqual(r.status_code, 201, r.text)
        p = r.json()
        self.assertEqual((p["typ"], p["ort"], p["zustaendig"], p["hinweis"]), ("pflanze", "Wohnzimmer", None, "Erde 2 cm tief trocken"))
        e = self.client.post(f"/api/haushalt/pflanzen/{p['id']}/erledigt", headers=JAN).json()
        self.assertEqual(e["faellig_am"], "2026-12-08")
        # Aufgaben und Pflanzen haben getrennte Verläufe, auch bei gleicher id
        a = self._aufgabe()
        self.assertEqual(a["id"], p["id"])
        self.assertFalse(self.client.get("/api/haushalt/aufgaben").json()[0]["erledigt_heute"])
        self.assertEqual(self.client.get(f"/api/haushalt/aufgaben/{a['id']}/verlauf").json(), [])

    def test_ereignis_beim_abhaken(self):
        from hearth.kern import ereignisse

        empfangen = []
        ereignisse.abonnieren("haushalt.erledigt", empfangen.append)
        a = self._aufgabe()
        self.client.post(f"/api/haushalt/aufgaben/{a['id']}/erledigt", headers=JULIA)
        self.assertEqual(empfangen[-1], {"typ": "aufgabe", "id": a["id"], "name": "Hauptbad reinigen", "person": "julia"})

    def test_ausgeschaltet_404(self):
        self._aufgabe()
        self.client.put("/api/kern/module/haushalt", json={"aktiv": False}, headers=JAN)
        self.assertEqual(self.client.get("/api/haushalt/aufgaben").status_code, 404)
        self.client.put("/api/kern/module/haushalt", json={"aktiv": True}, headers=JAN)
        self.assertEqual(len(self.client.get("/api/haushalt/aufgaben").json()), 1)


if __name__ == "__main__":
    unittest.main()
