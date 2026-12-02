"""Modul Kalender (modules/kalender): iCal-Leser mit Wiederholungen und die API mit mehreren Kalendern.

Ohne Netz: der Abruf wird durch Testdaten ersetzt.
"""

import importlib.util
import os
import sys
import tempfile
import unittest
import urllib.error
from datetime import date, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

from hearth.config import Einstellungen

PROJEKT = Path(__file__).resolve().parents[2]
TZ = ZoneInfo("Europe/Berlin")


def _ical_laden():
    """modules/kalender/backend/ical.py direkt laden (ohne FastAPI)."""
    pfad = PROJEKT / "modules" / "kalender" / "backend" / "ical.py"
    spec = importlib.util.spec_from_file_location("hearth_test_ical", pfad)
    m = importlib.util.module_from_spec(spec)
    sys.modules["hearth_test_ical"] = m
    spec.loader.exec_module(m)
    return m


ical = _ical_laden()


def kal(*events, kopf="X-WR-TIMEZONE:Europe/Berlin"):
    teile = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Google Inc//Google Calendar 70.9054//EN", kopf]
    for e in events:
        teile += ["BEGIN:VEVENT", *e.strip().splitlines(), "END:VEVENT"]
    teile.append("END:VCALENDAR")
    return "\r\n".join(teile) + "\r\n"


def termine(inhalt, von, bis):
    return ical.termine(ical.lesen(inhalt, TZ), von, bis, TZ)


def beginne(inhalt, von, bis):
    return [t["beginn"] for t in termine(inhalt, von, bis)]


FAMILIE = kal(
    """
DTSTART;TZID=Europe/Berlin:20261202T163000
DTEND;TZID=Europe/Berlin:20261202T171500
UID:turnen@google.com
RRULE:FREQ=WEEKLY;BYDAY=WE
EXDATE;TZID=Europe/Berlin:20261216T163000
SUMMARY:Kinderturnen
LOCATION:Turnhalle\\, Schulstraße 1
DESCRIPTION:Erste Zeile\\nZweite Zeile\\, gefaltet
  über zwei Zeilen
BEGIN:VALARM
ACTION:DISPLAY
DESCRIPTION:Erinnerung darf nicht stören
TRIGGER:-P0DT0H10M0S
END:VALARM
""",
    """
DTSTART;TZID=Europe/Berlin:20261209T170000
DTEND;TZID=Europe/Berlin:20261209T180000
RECURRENCE-ID;TZID=Europe/Berlin:20261209T163000
UID:turnen@google.com
SUMMARY:Kinderturnen (später)
""",
    """
DTSTART;VALUE=DATE:20261203
DTEND;VALUE=DATE:20261205
UID:oma@google.com
SUMMARY:Oma zu Besuch
""",
    """
DTSTART:20261202T070000Z
DTEND:20261202T080000Z
UID:arzt@google.com
SUMMARY:Zahnarzt
""",
    """
DTSTART:20261202T100000Z
DTEND:20261202T110000Z
UID:abgesagt@google.com
STATUS:CANCELLED
SUMMARY:Fällt aus
""",
    """
DTSTART;VALUE=DATE:20200101
DTEND;VALUE=DATE:20200102
UID:alt@google.com
SUMMARY:Uralt
""",
    """
DTSTART:20261205T090000Z
UID:kaputt
DTEND:kaputt
SUMMARY:Kaputter Eintrag
""",
)


class Leser(unittest.TestCase):
    def test_einfache_termine_und_text(self):
        t = termine(FAMILIE, date(2026, 12, 2), date(2026, 12, 2))
        self.assertEqual([x["titel"] for x in t], ["Zahnarzt", "Kinderturnen"])
        zahnarzt, turnen = t
        self.assertEqual((zahnarzt["beginn"], zahnarzt["ende"]), ("2026-12-02T08:00", "2026-12-02T09:00"))  # UTC → Berlin
        self.assertEqual((turnen["beginn"], turnen["ende"]), ("2026-12-02T16:30", "2026-12-02T17:15"))
        self.assertEqual(turnen["ort"], "Turnhalle, Schulstraße 1")
        self.assertEqual(turnen["beschreibung"], "Erste Zeile\nZweite Zeile, gefaltet über zwei Zeilen")
        self.assertTrue(turnen["serie"])

    def test_ganztaegig_ueber_mehrere_tage(self):
        for tag in (date(2026, 12, 3), date(2026, 12, 4)):
            t = [x for x in termine(FAMILIE, tag, tag) if x["ganztaegig"]]
            self.assertEqual([(x["titel"], x["beginn"], x["ende"]) for x in t], [("Oma zu Besuch", "2026-12-03", "2026-12-05")])
        self.assertFalse([x for x in termine(FAMILIE, date(2026, 12, 5), date(2026, 12, 5)) if x["ganztaegig"]])

    def test_serie_mit_ausnahme_und_geaendertem_termin(self):
        t = [x for x in termine(FAMILIE, date(2026, 12, 1), date(2026, 12, 31)) if x["titel"].startswith("Kinderturnen")]
        self.assertEqual(
            [(x["beginn"], x["titel"]) for x in t],
            [
                ("2026-12-02T16:30", "Kinderturnen"),
                ("2026-12-09T17:00", "Kinderturnen (später)"),  # geändert
                ("2026-12-23T16:30", "Kinderturnen"),  # 16.12. fällt aus (EXDATE)
                ("2026-12-30T16:30", "Kinderturnen"),
            ],
        )

    def test_abgesagt_alt_und_kaputt_fehlen(self):
        titel = {x["titel"] for x in termine(FAMILIE, date(2026, 12, 1), date(2026, 12, 31))}
        self.assertNotIn("Fällt aus", titel)
        self.assertNotIn("Kaputter Eintrag", titel)
        uids = {e.uid for e in ical.lesen(FAMILIE, TZ, ab=date(2026, 1, 1))}
        self.assertNotIn("alt@google.com", uids)  # vor dem Rückblick beendet
        self.assertIn("turnen@google.com", uids)

    def test_sommerzeit_bleibt_bei_ortszeit(self):
        inhalt = kal("DTSTART;TZID=Europe/Berlin:20261021T163000\nDURATION:PT45M\nUID:x\nRRULE:FREQ=WEEKLY\nSUMMARY:Chor")
        self.assertEqual(beginne(inhalt, date(2026, 10, 20), date(2026, 11, 1)), ["2026-10-21T16:30", "2026-10-28T16:30"])
        self.assertEqual(termine(inhalt, date(2026, 10, 28), date(2026, 10, 28))[0]["ende"], "2026-10-28T17:15")

    def test_monatlich_nach_wochentag_und_monatstag(self):
        zweiter_mo = kal("DTSTART;VALUE=DATE:20260112\nUID:a\nRRULE:FREQ=MONTHLY;BYDAY=2MO\nSUMMARY:Elternabend")
        self.assertEqual(beginne(zweiter_mo, date(2026, 2, 1), date(2026, 3, 31)), ["2026-02-09", "2026-03-09"])
        letzter_fr = kal("DTSTART;VALUE=DATE:20260130\nUID:b\nRRULE:FREQ=MONTHLY;BYDAY=-1FR\nSUMMARY:Stammtisch")
        self.assertEqual(beginne(letzter_fr, date(2026, 2, 1), date(2026, 3, 31)), ["2026-02-27", "2026-03-27"])
        am_31 = kal("DTSTART;VALUE=DATE:20260131\nUID:c\nRRULE:FREQ=MONTHLY\nSUMMARY:Monatsende")
        self.assertEqual(beginne(am_31, date(2026, 2, 1), date(2026, 5, 31)), ["2026-03-31", "2026-05-31"])
        setpos = kal("DTSTART;VALUE=DATE:20260130\nUID:d\nRRULE:FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1\nSUMMARY:Letzter Werktag")
        self.assertEqual(beginne(setpos, date(2026, 5, 1), date(2026, 5, 31)), ["2026-05-29"])

    def test_anzahl_ende_intervall(self):
        drei = kal("DTSTART;TZID=Europe/Berlin:20261201T080000\nUID:a\nRRULE:FREQ=DAILY;COUNT=3\nSUMMARY:Kur")
        self.assertEqual(beginne(drei, date(2026, 11, 1), date(2026, 12, 31)), ["2026-12-01T08:00", "2026-12-02T08:00", "2026-12-03T08:00"])
        bis = kal("DTSTART;VALUE=DATE:20261201\nUID:b\nRRULE:FREQ=DAILY;UNTIL=20261203\nSUMMARY:Ferien")
        self.assertEqual(beginne(bis, date(2026, 12, 1), date(2026, 12, 31)), ["2026-12-01", "2026-12-02", "2026-12-03"])
        bis_utc = kal("DTSTART;TZID=Europe/Berlin:20261201T080000\nUID:c\nRRULE:FREQ=WEEKLY;UNTIL=20261208T070000Z\nSUMMARY:x")
        self.assertEqual(beginne(bis_utc, date(2026, 12, 1), date(2026, 12, 31)), ["2026-12-01T08:00", "2026-12-08T08:00"])
        zwei_wochen = kal("DTSTART;VALUE=DATE:20261203\nUID:d\nRRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH;WKST=MO\nSUMMARY:Müll")
        self.assertEqual(
            beginne(zwei_wochen, date(2026, 12, 1), date(2026, 12, 31)), ["2026-12-03", "2026-12-14", "2026-12-17", "2026-12-28", "2026-12-31"]
        )

    def test_lange_serie_wird_vorgespult(self):
        inhalt = kal("DTSTART;TZID=Europe/Berlin:20100104T073000\nUID:a\nRRULE:FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR\nSUMMARY:Schule")
        self.assertEqual(beginne(inhalt, date(2026, 12, 4), date(2026, 12, 7)), ["2026-12-04T07:30", "2026-12-07T07:30"])

    def test_jaehrlich_und_29_februar(self):
        geb = kal("DTSTART;VALUE=DATE:19880229\nUID:a\nRRULE:FREQ=YEARLY\nSUMMARY:Schaltjahr")
        self.assertEqual(beginne(geb, date(2026, 1, 1), date(2028, 12, 31)), ["2028-02-29"])
        t = termine(kal("DTSTART;VALUE=DATE:19800310\nUID:b\nRRULE:FREQ=YEARLY\nSUMMARY:Max"), date(2027, 3, 1), date(2027, 3, 31))
        self.assertEqual((t[0]["beginn"], t[0]["serie_jahr"]), ("2027-03-10", 1980))

    def test_zusatztermine_und_unbekannte_zeitzone(self):
        inhalt = kal(
            "DTSTART;TZID=W. Europe Standard Time:20261201T090000\nUID:a\nRRULE:FREQ=WEEKLY;COUNT=1\n"
            "RDATE;TZID=Europe/Berlin:20261210T090000\nSUMMARY:x"
        )
        self.assertEqual(beginne(inhalt, date(2026, 12, 1), date(2026, 12, 31)), ["2026-12-01T09:00", "2026-12-10T09:00"])

    def test_speichern_und_laden_ergibt_dasselbe(self):
        ev = ical.lesen(FAMILIE, TZ)
        zurueck = [ical.Ereignis.aus_dict(e.als_dict()) for e in ev]
        von, bis = date(2026, 12, 1), date(2027, 1, 31)
        self.assertEqual(ical.termine(zurueck, von, bis, TZ), ical.termine(ev, von, bis, TZ))

    def test_unbekannte_wiederholung_wird_uebersprungen(self):
        inhalt = kal("DTSTART:20261201T090000Z\nUID:a\nRRULE:FREQ=HOURLY\nSUMMARY:x", "DTSTART:20261201T090000Z\nUID:b\nSUMMARY:y")
        self.assertEqual([e.uid for e in ical.lesen(inhalt, TZ)], ["b"])


GEBURTSTAGE = kal(
    "DTSTART;VALUE=DATE:19800310\nUID:max\nRRULE:FREQ=YEARLY\nSUMMARY:Max Mustermann hat Geburtstag",
    "DTSTART;VALUE=DATE:20261205\nUID:oma\nRRULE:FREQ=YEARLY\nSUMMARY:Geburtstag Oma Erika (1948)",
    "DTSTART;VALUE=DATE:20251204\nUID:nachbar\nRRULE:FREQ=YEARLY\nSUMMARY:Nachbar Paul",
    "DTSTART;VALUE=DATE:20261220\nUID:tante\nSUMMARY:Tante Ute",
)
JAN = kal(
    "DTSTART;TZID=Europe/Berlin:20261203T190000\nDTEND;TZID=Europe/Berlin:20261203T210000\nUID:sport\nSUMMARY:Sport",
    # Einladung: steht auch im Familienkalender
    "DTSTART:20261202T070000Z\nDTEND:20261202T080000Z\nUID:arzt@google.com\nSUMMARY:Zahnarzt",
)
JULIA = kal("DTSTART;VALUE=DATE:20261202\nUID:julia1\nSUMMARY:Homeoffice")

GEHEIM = "https://calendar.google.com/calendar/ical/geheim%40group/private-abc123/basic.ics"
UMGEBUNG = {
    "HEARTH_ICAL_FAMILIE": GEHEIM.replace("abc123", "familie"),
    "HEARTH_ICAL_JAN": GEHEIM.replace("abc123", "jan"),
    "HEARTH_ICAL_JULIA": GEHEIM.replace("abc123", "julia"),
    "HEARTH_ICAL_GEBURTSTAGE": GEHEIM.replace("abc123", "geb"),
    "HEARTH_ICAL_SCHULE": "webcal://calendar.google.com/calendar/ical/schule/basic.ics",
    "HEARTH_ICAL_SCHULE_NAME": "Schule & Kita",
}
INHALTE = {"familie": FAMILIE, "jan": JAN, "julia": JULIA, "geb": GEBURTSTAGE, "schule": kal()}


@unittest.skipIf(TestClient is None, "fastapi/httpx nicht installiert (pip install -r requirements-dev.txt)")
class KalenderApi(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.einst = Einstellungen(
            daten_dir=tmp / "daten", module_dir=PROJEKT / "modules", static_dir=tmp / "static", zeitzone="Europe/Berlin"
        )
        self.umgebung({k: v for k, v in os.environ.items() if not k.startswith("HEARTH_ICAL_")}, ganz=True)
        self.abrufe = []
        self.fehler = None
        self.neue_app()

    def umgebung(self, werte, ganz=False):
        p = mock.patch.dict(os.environ, werte, clear=ganz)
        p.start()
        self.addCleanup(p.stop)

    def neue_app(self):
        from hearth.app import create_app

        self.client = TestClient(create_app(self.einst))
        self.modul = sys.modules["hearth_modul_kalender"]
        for name, wert in (("heute", lambda: date(2026, 12, 2)), ("abrufen", self._abrufen)):
            p = mock.patch.object(self.modul, name, wert)
            p.start()
            self.addCleanup(p.stop)

    def _abrufen(self, url):
        self.abrufe.append(url)
        if self.fehler:
            raise self.modul.Abruffehler(self.fehler)
        for schl, inhalt in INHALTE.items():
            if f"/{schl}/" in url or url.endswith(f"private-{schl}/basic.ics"):
                return inhalt
        raise AssertionError(url)

    def test_modul_ist_bereit(self):
        m = {x["id"]: x for x in self.client.get("/api/kern/module").json()}
        self.assertEqual((m["kalender"]["stand"], m["kalender"]["widget"], m["kalender"]["fehler"]), ("bereit", True, None))

    def test_ohne_konfiguration_leer(self):
        self.assertEqual(self.client.get("/api/kalender/kalender").json(), [])
        r = self.client.get("/api/kalender/termine").json()
        self.assertEqual((r["kalender"], r["termine"], r["von"], r["bis"]), ([], [], "2026-12-02", "2026-12-08"))
        self.assertEqual(self.client.get("/api/kalender/geburtstage").json()["geburtstage"], [])
        self.assertEqual(self.abrufe, [])

    def test_mehrere_kalender_in_einer_ansicht(self):
        self.umgebung(UMGEBUNG)
        k = self.client.get("/api/kalender/kalender").json()
        self.assertEqual(
            [(x["id"], x["name"], x["art"], x["farbe"], x["person"]) for x in k],
            [
                ("familie", "Familie", "termine", "chart-1", None),
                ("jan", "Jan", "termine", "chart-3", "jan"),
                ("julia", "Julia", "termine", "chart-4", "julia"),
                ("schule", "Schule & Kita", "termine", "chart-5", None),
                ("geburtstage", "Geburtstage", "geburtstage", "chart-2", None),
            ],
        )
        self.assertTrue(all(x["abgerufen"] and x["fehler"] is None for x in k))
        self.assertIn("https://calendar.google.com/calendar/ical/schule/basic.ics", self.abrufe)  # webcal → https

        r = self.client.get("/api/kalender/termine?von=2026-12-02&bis=2026-12-03")
        self.assertEqual(r.status_code, 200, r.text)
        t = [(x["beginn"], x["titel"], x["kalender"]) for x in r.json()["termine"]]
        self.assertEqual(
            t,
            [
                ("2026-12-02", "Homeoffice", ["julia"]),
                ("2026-12-02T08:00", "Zahnarzt", ["familie", "jan"]),  # Einladung nur einmal
                ("2026-12-02T16:30", "Kinderturnen", ["familie"]),
                ("2026-12-03", "Oma zu Besuch", ["familie"]),
                ("2026-12-03T19:00", "Sport", ["jan"]),
            ],
        )
        # Die geheimen Adressen tauchen nirgends auf
        for antwort in (r.text, self.client.get("/api/kalender/kalender").text):
            self.assertNotIn("private-", antwort)
            self.assertNotIn("calendar.google.com", antwort)

    def test_geburtstage(self):
        self.umgebung(UMGEBUNG)
        g = self.client.get("/api/kalender/geburtstage?tage=30").json()["geburtstage"]
        self.assertEqual(
            [(x["datum"], x["tage_bis"], x["name"], x["titel"], x["alter"]) for x in g],
            [
                ("2026-12-04", 2, None, "Nachbar Paul", 1),
                ("2026-12-05", 3, "Oma Erika", "Geburtstag Oma Erika", 78),  # Jahr aus dem Titel
                ("2026-12-20", 18, None, "Tante Ute", None),  # Einzeltermin: kein Alter
            ],
        )
        self.assertEqual(len(self.client.get("/api/kalender/geburtstage?tage=1").json()["geburtstage"]), 0)
        maerz = self.client.get("/api/kalender/termine?von=2027-03-10&bis=2027-03-10").json()["termine"]
        self.assertEqual(maerz[0]["geburtstag"], {"name": "Max Mustermann", "titel": "Max Mustermann hat Geburtstag", "alter": 47})

    def test_zwischenspeicher_und_neustart(self):
        self.umgebung(UMGEBUNG)
        self.client.get("/api/kalender/termine")
        self.assertEqual(len(self.abrufe), 5)
        self.client.get("/api/kalender/termine")
        self.assertEqual(len(self.abrufe), 5)  # innerhalb von 15 Minuten kein neuer Abruf
        self.neue_app()  # Neustart: Stand kommt aus der Datenbank
        r = self.client.get("/api/kalender/termine?von=2026-12-02&bis=2026-12-02").json()
        self.assertEqual(len(self.abrufe), 5)
        self.assertIn("Kinderturnen", [x["titel"] for x in r["termine"]])
        self.client.post("/api/kalender/aktualisieren")
        self.assertEqual(len(self.abrufe), 10)

    def test_geaenderte_adresse_wird_neu_abgerufen(self):
        self.umgebung({"HEARTH_ICAL_JAN": UMGEBUNG["HEARTH_ICAL_JAN"]})
        self.client.get("/api/kalender/termine")
        self.umgebung({"HEARTH_ICAL_JAN": UMGEBUNG["HEARTH_ICAL_JULIA"]})
        t = self.client.get("/api/kalender/termine").json()["termine"]
        self.assertEqual([x["titel"] for x in t], ["Homeoffice"])
        self.assertEqual(len(self.abrufe), 2)

    def test_fehler_behaelt_letzten_stand(self):
        self.umgebung({"HEARTH_ICAL_JAN": UMGEBUNG["HEARTH_ICAL_JAN"]})
        self.fehler = "Google ist nicht erreichbar. Hat der Pi Internet?"
        k = self.client.get("/api/kalender/kalender").json()
        self.assertEqual((k[0]["fehler"], k[0]["abgerufen"]), (self.fehler, None))
        self.fehler = None
        self.client.post("/api/kalender/aktualisieren")
        self.fehler = "Google antwortet mit Fehler 500."
        k = self.client.post("/api/kalender/aktualisieren").json()
        self.assertEqual(k[0]["fehler"], self.fehler)
        self.assertIsNotNone(k[0]["abgerufen"])
        t = self.client.get("/api/kalender/termine?von=2026-12-03&bis=2026-12-03").json()["termine"]
        self.assertEqual([x["titel"] for x in t], ["Sport"])

    def test_zeitraum_wird_geprueft(self):
        self.assertEqual(self.client.get("/api/kalender/termine?von=2026-12-05&bis=2026-12-01").status_code, 422)
        self.assertEqual(self.client.get("/api/kalender/termine?von=2026-12-01&bis=2027-03-01").status_code, 422)
        self.assertEqual(self.client.get("/api/kalender/termine?von=2026-12-01&bis=2027-01-31").status_code, 200)
        self.assertEqual(self.client.get("/api/kalender/geburtstage?tage=400").status_code, 422)

    def test_abruffehler_nennen_die_adresse_nicht(self):
        # Das Original aus einer frisch geladenen Modulkopie (im Test ist ``abrufen`` ersetzt)
        from hearth.registry import module_finden

        frisch = sys.modules.copy()
        try:
            module_finden(PROJEKT / "modules")
            m = sys.modules["hearth_modul_kalender"]
        finally:
            sys.modules.clear()
            sys.modules.update(frisch)
        with self.assertRaises(m.Abruffehler) as f:
            m.abrufen("ftp://geheim.example/x.ics")
        self.assertNotIn("geheim", str(f.exception))
        for fehler in (
            urllib.error.URLError(f"kann {GEHEIM} nicht öffnen"),
            urllib.error.HTTPError(GEHEIM, 404, "Not Found", {}, None),
            TimeoutError(GEHEIM),
        ):
            with mock.patch("urllib.request.urlopen", side_effect=fehler):
                with self.assertRaises(m.Abruffehler) as f:
                    m.abrufen(GEHEIM)
                self.assertNotIn("private-", str(f.exception))
                self.assertIsNone(f.exception.__cause__)


if __name__ == "__main__":
    unittest.main()
