import json
import tempfile
import unittest
from pathlib import Path

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

from hearth.config import Einstellungen

BEISPIEL_BACKEND = '''
from fastapi import APIRouter, Depends
from hearth.modul_api import db, ich

router = APIRouter()

@router.get("/eintraege")
def eintraege(con=Depends(db)):
    return [dict(r) for r in con.execute("SELECT id, text FROM beispiel_eintrag ORDER BY id")]

@router.post("/eintraege")
def anlegen(person=Depends(ich), con=Depends(db)):
    con.execute("INSERT INTO beispiel_eintrag (text) VALUES (?)", (f"von {person['name']}",))
    con.commit()
    return {"ok": True}
'''


def _modul(wurzel: Path, mid: str, backend: str | None = None, migration: str | None = None, **manifest) -> None:
    d = wurzel / mid
    (d / "backend" / "migrations").mkdir(parents=True)
    (d / "module.json").write_text(json.dumps({"id": mid, "name": mid.title(), **manifest}), encoding="utf-8")
    if backend:
        (d / "backend" / "__init__.py").write_text(backend, encoding="utf-8")
    if migration:
        (d / "backend" / "migrations" / "001_start.sql").write_text(migration, encoding="utf-8")


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Api(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        module = tmp / "modules"
        _modul(module, "beispiel", BEISPIEL_BACKEND, "CREATE TABLE beispiel_eintrag (id INTEGER PRIMARY KEY, text TEXT);", position=10)
        _modul(module, "frech", "from fastapi import APIRouter\nrouter = APIRouter()\n", "CREATE TABLE kern_frech (x);")
        _modul(module, "geplant", stand="geplant", position=50, widget_position=5)
        static = tmp / "static"
        (static / "_app" / "immutable").mkdir(parents=True)
        (static / "index.html").write_text("<!doctype html><title>Hearth</title>", encoding="utf-8")
        (static / "_app" / "immutable" / "a.js").write_text("1", encoding="utf-8")
        self.einst = Einstellungen(daten_dir=tmp / "daten", module_dir=module, static_dir=static, zeitzone="Europe/Berlin")
        self.client = TestClient(create_app(self.einst))

    def test_status_und_personen(self):
        s = self.client.get("/api/kern/status").json()
        self.assertEqual(s["app"], "Hearth")
        self.assertEqual(s["module_mit_fehler"], ["frech"])
        self.assertTrue(s["zeit"].endswith(("+01:00", "+02:00")))
        p = self.client.get("/api/kern/personen").json()
        self.assertEqual([x["id"] for x in p], ["jan", "julia"])

    def test_module_liste(self):
        m = {x["id"]: x for x in self.client.get("/api/kern/module").json()}
        # Sortiert nach position: beispiel 10, geplant 50, frech ohne Angabe = 100
        self.assertEqual(list(m), ["beispiel", "geplant", "frech"])
        self.assertTrue(m["beispiel"]["aktiv"])
        self.assertFalse(m["frech"]["aktiv"])
        self.assertIn("kern_frech", m["frech"]["fehler"])
        self.assertEqual(m["geplant"]["stand"], "geplant")
        # Reihenfolge auf „Heute“: ohne Angabe wie die Navigation, sonst widget_position
        self.assertEqual(m["beispiel"]["widget_position"], 10)
        self.assertEqual(m["geplant"]["widget_position"], 5)

    def test_modul_route_und_profil(self):
        self.assertEqual(self.client.get("/api/beispiel/eintraege").json(), [])
        self.assertEqual(self.client.post("/api/beispiel/eintraege").status_code, 400)
        r = self.client.post("/api/beispiel/eintraege", headers={"X-Hearth-Person": "julia"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/beispiel/eintraege").json(), [{"id": 1, "text": "von Julia"}])
        r = self.client.post("/api/beispiel/eintraege", headers={"X-Hearth-Person": "charlotte"})
        self.assertEqual(r.status_code, 400)

    def test_modul_ausschalten_ohne_neustart(self):
        r = self.client.put("/api/kern/module/beispiel", json={"aktiv": False}, headers={"X-Hearth-Person": "jan"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["aktiv"])
        self.assertEqual(self.client.get("/api/beispiel/eintraege").status_code, 404)
        self.assertEqual(self.client.get("/api/kern/status").status_code, 200)
        self.client.put("/api/kern/module/beispiel", json={"aktiv": True})
        self.assertEqual(self.client.get("/api/beispiel/eintraege").status_code, 200)
        self.assertEqual(self.client.put("/api/kern/module/gibtsnicht", json={"aktiv": True}).status_code, 404)

    def test_frontend_auslieferung(self):
        r = self.client.get("/haushalt/pflanzen")
        self.assertEqual(r.status_code, 200)
        self.assertIn("<title>Hearth", r.text)
        self.assertEqual(r.headers["cache-control"], "no-cache")
        r = self.client.get("/_app/immutable/a.js")
        self.assertIn("immutable", r.headers["cache-control"])
        self.assertEqual(self.client.get("/api/gibtsnicht").status_code, 404)
        # Pfade außerhalb des Frontend-Ordners liefern nie die Datei, sondern die App-Seite (index.html)
        geheim = self.einst.static_dir.parent / "geheim.txt"
        geheim.write_text("GEHEIM", encoding="utf-8")
        for pfad in ("/../geheim.txt", "/%2e%2e/geheim.txt", "/_app/..%2f..%2fgeheim.txt", "/..%5cgeheim.txt"):
            with self.subTest(pfad=pfad):
                r = self.client.get(pfad)
                self.assertNotIn("GEHEIM", r.text)
                self.assertIn(r.status_code, (200, 404))

    def test_daten_bleiben_nach_neustart(self):
        from hearth.app import create_app

        self.client.post("/api/beispiel/eintraege", headers={"X-Hearth-Person": "jan"})
        zweiter = TestClient(create_app(self.einst))
        self.assertEqual(len(zweiter.get("/api/beispiel/eintraege").json()), 1)


if __name__ == "__main__":
    unittest.main()
