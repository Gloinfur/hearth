"""Modul Essen (modules/essen) über die echte App mit allen Projektmodulen."""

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
CHARLOTTE = {"X-Hearth-Person": "charlotte"}
URL = "/api/essen/gerichte"


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class Essen(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        self.einst = Einstellungen(
            daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin"
        )
        self.client = TestClient(create_app(self.einst))
        self.tag = date(2026, 12, 1)
        self.modul = sys.modules["hearth_modul_essen"]
        patcher = mock.patch.object(self.modul, "heute", lambda: self.tag)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _gericht(self, kopf=JAN, **daten):
        werte = {"name": "Nudeln mit Tomatensoße", "dauer_min": 20, "vegetarisch": True, "charlotte_favorit": True} | daten
        r = self.client.post(URL, json=werte, headers=kopf)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def test_modul_ist_bereit(self):
        m = {x["id"]: x for x in self.client.get("/api/kern/module").json()}
        self.assertEqual(m["essen"]["stand"], "bereit")
        self.assertTrue(m["essen"]["widget"])
        self.assertIsNone(m["essen"]["fehler"])

    def test_anlegen_mit_zutaten_und_rezept(self):
        g = self._gericht(
            name="  Pfannkuchen ",
            dauer_min=45,
            zutaten=["250 g Mehl", "3 Eier", " ", "500ml  Milch", "1 Prise Salz", "Apfelmus", "1/2 TL Zucker", "2 Lauchstangen"],
            rezept="Alles verrühren.\nIn der Pfanne ausbacken.",
        )
        self.assertEqual(g["name"], "Pfannkuchen")
        self.assertFalse(g["schnell"])
        self.assertTrue(g["vegetarisch"])
        self.assertEqual(
            [(z["menge"], z["name"]) for z in g["zutaten"]],
            [("250 g", "Mehl"), ("3", "Eier"), ("500 ml", "Milch"), ("1 Prise", "Salz"), ("", "Apfelmus"), ("1/2 TL", "Zucker"), ("2", "Lauchstangen")],
        )
        self.assertEqual(g["rezept"], "Alles verrühren.\nIn der Pfanne ausbacken.")
        self.assertIsNone(g["zuletzt_gekocht"])
        self.assertEqual((g["anzahl_gekocht"], g["bewertungen"]), (0, {}))
        self.assertEqual(self.client.get(f"{URL}/{g['id']}").json(), g)

    def test_nur_name_ist_pflicht(self):
        r = self.client.post(URL, json={"name": "Fischstäbchen"}, headers=JULIA)
        self.assertEqual(r.status_code, 201, r.text)
        g = r.json()
        self.assertEqual((g["dauer_min"], g["schnell"], g["vegetarisch"], g["charlotte_favorit"], g["zutaten"]), (None, False, False, False, []))

    def test_eingaben_werden_geprueft(self):
        self.assertEqual(self.client.post(URL, json={"name": "X"}).status_code, 400)  # ohne Profil
        self.assertEqual(self.client.post(URL, json={"name": "X"}, headers=CHARLOTTE).status_code, 400)  # kein Nutzer
        for falsch in ({"name": "  "}, {"dauer_min": 0}, {"zutaten": ["x" * 121]}, {"zutaten": ["a"] * 61}):
            with self.subTest(falsch=falsch):
                self.assertEqual(self.client.post(URL, json={"name": "Suppe"} | falsch, headers=JAN).status_code, 422)

    def test_name_doppelt_409(self):
        self._gericht()
        self.assertEqual(self.client.post(URL, json={"name": "nudeln mit tomatensoße"}, headers=JAN).status_code, 409)
        andere = self._gericht(name="Gemüsecurry")
        self.assertEqual(self.client.put(f"{URL}/{andere['id']}", json={"name": "Nudeln mit Tomatensoße"}, headers=JAN).status_code, 409)

    def test_schnell_bis_30_minuten(self):
        self.assertTrue(self._gericht(name="A", dauer_min=30)["schnell"])
        self.assertFalse(self._gericht(name="B", dauer_min=31)["schnell"])

    def test_aendern_ersetzt_zutaten_und_loeschen(self):
        g = self._gericht(zutaten=["500 g Nudeln", "1 Dose Tomaten"])
        r = self.client.put(f"{URL}/{g['id']}", json={"name": "Nudeln mit Soße", "zutaten": ["400 g Spaghetti"], "dauer_min": 25}, headers=JULIA)
        self.assertEqual(r.status_code, 200, r.text)
        e = r.json()
        self.assertEqual((e["name"], e["dauer_min"], e["vegetarisch"], e["charlotte_favorit"]), ("Nudeln mit Soße", 25, False, False))
        self.assertEqual(e["zutaten"], [{"menge": "400 g", "name": "Spaghetti"}])
        self.assertEqual(self.client.delete(f"{URL}/{g['id']}", headers=JULIA).status_code, 204)
        self.assertEqual(self.client.get(URL).json(), [])
        self.assertEqual(self.client.get(f"{URL}/{g['id']}").status_code, 404)
        self.assertEqual(self.client.post(f"{URL}/{g['id']}/gekocht", headers=JAN).status_code, 404)
        # gelöschter Name ist wieder frei
        self._gericht()

    def test_liste_alphabetisch(self):
        for n in ("Zucchini-Puffer", "apfelpfannkuchen", "Brokkoli-Auflauf"):
            self._gericht(name=n)
        self.assertEqual([g["name"] for g in self.client.get(URL).json()], ["apfelpfannkuchen", "Brokkoli-Auflauf", "Zucchini-Puffer"])

    def test_favorit_umschalten(self):
        g = self._gericht(charlotte_favorit=False)
        e = self.client.put(f"{URL}/{g['id']}/favorit", json={"charlotte_favorit": True}, headers=JULIA).json()
        self.assertTrue(e["charlotte_favorit"])

    def test_bewertung_je_person(self):
        g = self._gericht()
        url = f"{URL}/{g['id']}/bewertung"
        self.client.put(url, json={"wertung": "ja"}, headers=JAN)
        e = self.client.put(url, json={"wertung": "geht"}, headers=JULIA).json()
        self.assertEqual(e["bewertungen"], {"jan": "ja", "julia": "geht"})
        e = self.client.put(url, json={"wertung": "nein"}, headers=JAN).json()
        self.assertEqual(e["bewertungen"], {"jan": "nein", "julia": "geht"})
        e = self.client.put(url, json={"wertung": None}, headers=JULIA).json()
        self.assertEqual(e["bewertungen"], {"jan": "nein"})
        self.assertEqual(self.client.put(url, json={"wertung": "lecker"}, headers=JAN).status_code, 422)
        self.assertEqual(self.client.put(url, json={"wertung": "ja"}, headers=CHARLOTTE).status_code, 400)

    def test_gekocht_verlauf_und_zuruecknehmen(self):
        g = self._gericht()
        url = f"{URL}/{g['id']}/gekocht"
        e = self.client.post(url, headers=JULIA).json()
        self.assertEqual((e["zuletzt_gekocht"], e["tage_seit"], e["gekocht_heute"], e["gekocht_von"], e["anzahl_gekocht"]), ("2026-12-01", 0, True, "julia", 1))
        self.client.post(url, headers=JAN)  # zählt am selben Tag nicht doppelt
        self.assertEqual(self.client.get(f"{URL}/{g['id']}").json()["anzahl_gekocht"], 1)

        self.tag = date(2026, 12, 9)
        e = self.client.get(f"{URL}/{g['id']}").json()
        self.assertEqual((e["tage_seit"], e["gekocht_heute"]), (8, False))
        e = self.client.post(url, headers=JAN).json()
        self.assertEqual((e["anzahl_gekocht"], e["gekocht_von"]), (2, "jan"))
        v = self.client.get(f"{URL}/{g['id']}/verlauf").json()
        self.assertEqual([(x["person"], x["datum"]) for x in v], [("jan", "2026-12-09"), ("julia", "2026-12-01")])

        e = self.client.delete(url, headers=JULIA).json()
        self.assertEqual((e["zuletzt_gekocht"], e["anzahl_gekocht"], e["gekocht_heute"]), ("2026-12-01", 1, False))
        self.assertEqual(self.client.delete(url, headers=JULIA).status_code, 409)

    def test_gewicht_fuer_zufallsvorschlag(self):
        g = self._gericht(charlotte_favorit=False)
        self.assertEqual(g["gewicht"], 1.0)
        self.client.put(f"{URL}/{g['id']}/favorit", json={"charlotte_favorit": True}, headers=JAN)
        self.client.put(f"{URL}/{g['id']}/bewertung", json={"wertung": "ja"}, headers=JAN)
        e = self.client.put(f"{URL}/{g['id']}/bewertung", json={"wertung": "nein"}, headers=JULIA).json()
        self.assertAlmostEqual(e["gewicht"], 2 * 1.5 * 0.4)
        e = self.client.post(f"{URL}/{g['id']}/gekocht", headers=JAN).json()
        self.assertAlmostEqual(e["gewicht"], 2 * 1.5 * 0.4 * 0.1)
        self.tag = date(2026, 12, 10)
        self.assertAlmostEqual(self.client.get(f"{URL}/{g['id']}").json()["gewicht"], 2 * 1.5 * 0.4 * 0.5)
        self.tag = date(2026, 12, 15)
        self.assertAlmostEqual(self.client.get(f"{URL}/{g['id']}").json()["gewicht"], 2 * 1.5 * 0.4)

    def test_ereignis_beim_kochen(self):
        from hearth.kern import ereignisse

        empfangen = []
        ereignisse.abonnieren("essen.gekocht", empfangen.append)
        g = self._gericht()
        self.client.post(f"{URL}/{g['id']}/gekocht", headers=JULIA)
        self.assertEqual(empfangen[-1], {"id": g["id"], "name": "Nudeln mit Tomatensoße", "person": "julia"})

    def test_ausgeschaltet_404(self):
        self._gericht()
        self.client.put("/api/kern/module/essen", json={"aktiv": False}, headers=JAN)
        self.assertEqual(self.client.get(URL).status_code, 404)
        self.client.put("/api/kern/module/essen", json={"aktiv": True}, headers=JAN)
        self.assertEqual(len(self.client.get(URL).json()), 1)


class Zutaten(unittest.TestCase):
    def test_zerlegen(self):
        from importlib import util

        spec = util.spec_from_file_location("essen_test_zutaten", PROJEKT / "modules" / "essen" / "backend" / "__init__.py")
        try:
            modul = util.module_from_spec(spec)
            spec.loader.exec_module(modul)
        except ImportError:  # pragma: no cover – fastapi fehlt
            self.skipTest("fastapi nicht installiert")
        for zeile, erwartet in {
            "200g Mehl": ("200 g", "Mehl"),
            "1,5 l Brühe": ("1,5 l", "Brühe"),
            "2-3 Zehen Knoblauch": ("2-3 Zehen", "Knoblauch"),
            "½ Bund Petersilie": ("½ Bund", "Petersilie"),
            "1 EL Öl": ("1 EL", "Öl"),
            "2 Eier": ("2", "Eier"),
            "Salz und Pfeffer": ("", "Salz und Pfeffer"),
            "500 g": ("", "500 g"),
            "1 Gläser Gurken": ("1 Gläser", "Gurken"),
            "4 große Kartoffeln": ("4", "große Kartoffeln"),
        }.items():
            with self.subTest(zeile=zeile):
                self.assertEqual(modul.zutat_zerlegen(zeile), erwartet)


if __name__ == "__main__":
    unittest.main()
