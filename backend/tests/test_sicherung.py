import gzip
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

from hearth import db, sicherung
from hearth.config import Einstellungen

BERLIN = ZoneInfo("Europe/Berlin")


def _db_mit_daten(pfad: Path, n: int = 3) -> None:
    with closing(db.verbinden(pfad)) as con:
        con.execute("CREATE TABLE IF NOT EXISTS probe_x (id INTEGER PRIMARY KEY, text TEXT)")
        con.executemany("INSERT INTO probe_x (text) VALUES (?)", [(f"zeile {i}",) for i in range(n)])
        con.commit()


def _entpacken(datei: Path, ziel: Path) -> sqlite3.Connection:
    ziel.write_bytes(gzip.decompress(datei.read_bytes()))
    return sqlite3.connect(str(ziel))


class Sichern(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "daten" / "hearth.db"
        self.ordner = self.tmp / "sicherung"
        _db_mit_daten(self.db)

    def test_sicherung_ist_vollstaendig_und_einzeln(self):
        # Offene Verbindung mit ungeschriebenem WAL: die Kopie muss trotzdem alles enthalten
        offen = db.verbinden(self.db)
        offen.execute("INSERT INTO probe_x (text) VALUES ('im wal')")
        offen.commit()
        e = sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        offen.close()
        self.assertEqual(e["name"], "hearth-2026-12-03.db.gz")
        self.assertEqual(e["datum"], "2026-12-03")
        self.assertEqual(sorted(p.name for p in self.ordner.iterdir()), ["hearth-2026-12-03.db.gz"])  # keine Reste
        with closing(_entpacken(self.ordner / e["name"], self.tmp / "zurueck.db")) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM probe_x").fetchone()[0], 4)
            self.assertEqual(con.execute("PRAGMA journal_mode").fetchone()[0], "delete")
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_gleicher_tag_ersetzt(self):
        sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        _db_mit_daten(self.db, 2)
        sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        self.assertEqual(len(sicherung.liste(self.ordner)), 1)
        with closing(_entpacken(self.ordner / "hearth-2026-12-03.db.gz", self.tmp / "z.db")) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM probe_x").fetchone()[0], 5)

    def test_ohne_datenbank(self):
        with self.assertRaises(sicherung.SicherungsFehler):
            sicherung.sichern(self.tmp / "gibtsnicht.db", self.ordner, date(2026, 12, 3))

    def test_aufbewahrung(self):
        heute = date(2026, 12, 3)
        # tägliche Sicherungen über 15 Monate
        tage = [date.fromordinal(heute.toordinal() - i) for i in range(0, 460)]
        bleiben = sicherung.behalten(tage, heute)
        letzte14 = {date.fromordinal(heute.toordinal() - i) for i in range(14)}
        self.assertTrue(letzte14 <= bleiben)
        monatserste = bleiben - letzte14
        # Erste des Monats für Dezember 2026 zurück bis Januar 2026 (12 Monate), Dezember-Erster ist schon in letzte14
        self.assertEqual(sorted(monatserste), [date(2026, m, 1) for m in range(1, 12)])
        self.assertNotIn(date(2025, 12, 1), bleiben)
        # Lange nichts gesichert: die neueste bleibt immer
        self.assertEqual(sicherung.behalten([date(2024, 5, 5)], heute), {date(2024, 5, 5)})

    def test_aufraeumen_laesst_fremde_dateien(self):
        self.ordner.mkdir()
        for name in ("hearth-2026-01-15.db.gz", "hearth-2025-06-01.db.gz", "hearth.db.2026-11-30_2000.vor-0.4.0", "notiz.txt"):
            (self.ordner / name).write_bytes(b"x")
        sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        namen = sorted(p.name for p in self.ordner.iterdir())
        self.assertEqual(
            namen,
            ["hearth-2026-01-15.db.gz", "hearth-2026-12-03.db.gz", "hearth.db.2026-11-30_2000.vor-0.4.0", "notiz.txt"],
        )

    def test_faellig(self):
        self.assertFalse(sicherung.faellig(self.ordner, datetime(2026, 12, 3, 2, 59, tzinfo=BERLIN)))
        self.assertTrue(sicherung.faellig(self.ordner, datetime(2026, 12, 3, 3, 0, tzinfo=BERLIN)))
        sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        self.assertFalse(sicherung.faellig(self.ordner, datetime(2026, 12, 3, 23, 0, tzinfo=BERLIN)))
        self.assertTrue(sicherung.faellig(self.ordner, datetime(2026, 12, 4, 9, 0, tzinfo=BERLIN)))

    def test_datei_nur_gueltige_namen(self):
        sicherung.sichern(self.db, self.ordner, date(2026, 12, 3))
        self.assertIsNotNone(sicherung.datei(self.ordner, "neueste"))
        for name in ("../daten/hearth.db", "hearth-2026-13-40.db.gz", "hearth.db", "hearth-2026-12-02.db.gz"):
            with self.subTest(name=name):
                self.assertIsNone(sicherung.datei(self.ordner, name))
        self.assertIsNone(sicherung.datei(self.tmp / "leer", "neueste"))


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class SicherungApi(unittest.TestCase):
    def setUp(self):
        from hearth.app import create_app

        tmp = Path(tempfile.mkdtemp())
        (tmp / "modules").mkdir()
        (tmp / "static").mkdir()
        self.einst = Einstellungen(
            daten_dir=tmp / "daten", module_dir=tmp / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin",
            sicherung_dir=tmp / "sicherung",
        )
        self.client = TestClient(create_app(self.einst))

    def test_ablauf(self):
        r = self.client.get("/api/kern/sicherungen").json()
        self.assertEqual(r["sicherungen"], [])
        self.assertIsNone(r["fehler"])
        self.assertIsNone(r["heruntergeladen"])
        self.assertEqual(self.client.get("/api/kern/sicherungen/neueste").status_code, 404)

        neu = self.client.post("/api/kern/sicherungen")
        self.assertEqual(neu.status_code, 200)
        name = neu.json()["name"]
        self.assertEqual([s["name"] for s in self.client.get("/api/kern/sicherungen").json()["sicherungen"]], [name])

        r = self.client.get("/api/kern/sicherungen/neueste")
        self.assertEqual(r.status_code, 200)
        self.assertIn(name, r.headers["content-disposition"])
        roh = gzip.decompress(r.content)
        self.assertTrue(roh.startswith(b"SQLite format 3"))
        self.assertIsNotNone(self.client.get("/api/kern/sicherungen").json()["heruntergeladen"])

        self.assertEqual(self.client.get("/api/kern/sicherungen/..%2Fdaten%2Fhearth.db").status_code, 404)
        self.assertEqual(self.client.get("/api/kern/sicherungen/hearth.db").status_code, 404)

    def test_fehler_wird_gemerkt_und_geloescht(self):
        # Ordner ist eine Datei → Sicherung scheitert
        self.einst.sicherung_pfad.write_text("kein ordner", encoding="utf-8")
        r = self.client.post("/api/kern/sicherungen")
        self.assertEqual(r.status_code, 500)
        self.assertIn("Sicherung fehlgeschlagen", r.json()["detail"])
        f = self.client.get("/api/kern/sicherungen").json()["fehler"]
        self.assertTrue(f["text"])
        self.einst.sicherung_pfad.unlink()
        self.assertEqual(self.client.post("/api/kern/sicherungen").status_code, 200)
        self.assertIsNone(self.client.get("/api/kern/sicherungen").json()["fehler"])


if __name__ == "__main__":
    unittest.main()
