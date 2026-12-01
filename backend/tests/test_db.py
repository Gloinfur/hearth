import sqlite3
import tempfile
import unittest
from pathlib import Path

from hearth import db, kern


def _ordner(dateien: dict[str, str]) -> Path:
    d = Path(tempfile.mkdtemp())
    for name, inhalt in dateien.items():
        (d / name).write_text(inhalt, encoding="utf-8")
    return d


class Migrationen(unittest.TestCase):
    def setUp(self):
        self.con = db.verbinden(":memory:")

    def tearDown(self):
        self.con.close()

    def test_kern_migration_legt_profile_an(self):
        self.assertEqual(db.migrieren(self.con, "kern", kern.MIGRATIONEN), ["001"])
        namen = [p["name"] for p in kern.personen(self.con)]
        self.assertEqual(namen, ["Jan", "Julia"])  # Charlotte nur als Bezug
        self.assertEqual(kern.person(self.con, "charlotte")["rolle"], "bezug")

    def test_zweiter_lauf_tut_nichts(self):
        db.migrieren(self.con, "kern", kern.MIGRATIONEN)
        self.assertEqual(db.migrieren(self.con, "kern", kern.MIGRATIONEN), [])

    def test_neue_migration_wird_nachgezogen(self):
        o = _ordner({"001_a.sql": "CREATE TABLE test_a (id INTEGER);"})
        self.assertEqual(db.migrieren(self.con, "test", o), ["001"])
        (o / "002_b.sql").write_text("ALTER TABLE test_a ADD COLUMN x TEXT;", encoding="utf-8")
        self.assertEqual(db.migrieren(self.con, "test", o), ["002"])

    def test_fremde_tabelle_wird_abgelehnt(self):
        for sql in (
            "CREATE TABLE kern_hack (id INTEGER);",
            "CREATE TABLE IF NOT EXISTS \"andere_x\" (id INTEGER);",
            "INSERT INTO kern_personen (id) VALUES ('x');",
            "UPDATE kern_personen SET name = 'x';",
            "DROP TABLE haushalt_aufgabe;",
        ):
            with self.subTest(sql=sql), self.assertRaises(db.MigrationsFehler):
                db.migrieren(self.con, "test", _ordner({"001_x.sql": sql}))

    def test_eigene_tabellen_und_trigger_sind_erlaubt(self):
        sql = """
        -- Kommentar mit CREATE TABLE kern_x wird ignoriert
        CREATE TABLE test_a (id INTEGER PRIMARY KEY, n INTEGER DEFAULT 0);
        CREATE INDEX test_a_n ON test_a(n);
        CREATE TRIGGER test_t AFTER UPDATE ON test_a BEGIN UPDATE test_a SET n = n WHERE id = NEW.id; END;
        INSERT INTO test_a (id) VALUES (1) ON CONFLICT(id) DO UPDATE SET n = 1;
        """
        self.assertEqual(db.migrieren(self.con, "test", _ordner({"001_x.sql": sql})), ["001"])

    def test_fehlerhafte_migration_wird_ganz_zurueckgerollt(self):
        o = _ordner({"001_x.sql": "CREATE TABLE test_a (id INTEGER); CREATE TABLE test_a (id INTEGER);"})
        with self.assertRaises(db.MigrationsFehler):
            db.migrieren(self.con, "test", o)
        tabellen = [r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE name LIKE 'test_%'")]
        self.assertEqual(tabellen, [])
        self.assertFalse(self.con.in_transaction)

    def test_ungueltiger_dateiname(self):
        with self.assertRaises(db.MigrationsFehler):
            db.migrieren(self.con, "test", _ordner({"1_x.sql": "SELECT 1;"}))

    def test_ungueltige_modul_id(self):
        with self.assertRaises(db.MigrationsFehler):
            db.migrieren(self.con, "Test'; DROP", _ordner({}))


class Einstellungen(unittest.TestCase):
    def test_modul_schalter(self):
        con = db.verbinden(":memory:")
        db.migrieren(con, "kern", kern.MIGRATIONEN)
        self.assertTrue(kern.modul_aktiv(con, "haushalt", True))
        kern.einstellung_setzen(con, "modul.haushalt.aktiv", "0", "jan")
        self.assertFalse(kern.modul_aktiv(con, "haushalt", True))
        kern.einstellung_setzen(con, "modul.haushalt.aktiv", "1", None)
        self.assertTrue(kern.modul_aktiv(con, "haushalt", False))

    def test_wal_in_datei(self):
        pfad = Path(tempfile.mkdtemp()) / "sub" / "h.db"
        con = db.verbinden(pfad)
        self.assertEqual(con.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertIsInstance(con, sqlite3.Connection)
        con.close()


class Ereignisse(unittest.TestCase):
    def test_fehler_eines_empfaengers_stoppt_nicht(self):
        bus = kern.Ereignisse()
        erhalten = []
        bus.abonnieren("x", lambda d: 1 / 0)
        bus.abonnieren("x", erhalten.append)
        with self.assertLogs("hearth.kern", level="ERROR"):
            bus.senden("x", {"a": 1})
        self.assertEqual(erhalten, [{"a": 1}])


if __name__ == "__main__":
    unittest.main()
