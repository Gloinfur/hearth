"""Modul Kalender: Termine aus beliebig vielen Google-Kalendern und Geburtstage, nur lesen (iCal).

Konfiguration (nur auf dem Pi in ``/opt/hearth/hearth.env``, nie im Repo)::

    HEARTH_ICAL_FAMILIE=https://calendar.google.com/calendar/ical/…/private-…/basic.ics
    HEARTH_ICAL_JAN=…
    HEARTH_ICAL_JULIA=…
    HEARTH_ICAL_GEBURTSTAGE=…
    HEARTH_ICAL_SCHULE_NAME=Schule & Kita      (optional: Anzeigename für HEARTH_ICAL_SCHULE)

Jede Variable ``HEARTH_ICAL_<KENNUNG>`` ist ein Kalender. Heißt die Kennung wie ein Profil
(JAN, JULIA, CHARLOTTE), bekommt der Kalender Name und Farbe der Person. Beginnt sie mit
GEBURTSTAG, gelten die Termine als Geburtstage (Geschenk-Symbol, Alter, Liste „nächste Geburtstage“).

Routen (unter /api/kalender/)::

    GET  /kalender                 die eingerichteten Kalender mit Stand (nie die Adressen)
    GET  /termine?von=&bis=        Termine aller Kalender im Zeitraum (höchstens 62 Tage)
    GET  /geburtstage?tage=14      die nächsten Geburtstage
    POST /aktualisieren            alle Kalender sofort neu abrufen

Abruf: höchstens alle 15 Minuten, beim Anschauen. Ist ein Kalender veraltet, wird er im Hintergrund
neu geholt und bis dahin der letzte Stand gezeigt; nur wenn noch gar nichts da ist, wartet die Anfrage.
Der Stand liegt zusätzlich in ``kalender_stand``, damit nach einem Neustart sofort etwas zu sehen ist.
"""

# Ohne ``from __future__ import annotations``, damit FastAPI die Typen direkt sieht.
import hashlib
import json
import logging
import os
import re
import sqlite3
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from hearth.modul_api import db, db_pfad, heute, jetzt, personen, verbinden, zeitzone

from . import ical

router = APIRouter()
log = logging.getLogger("hearth.kalender")

PRAEFIX = "HEARTH_ICAL_"
ALTER_MINUTEN = 15  # so alt darf ein Stand sein, bevor neu abgerufen wird
WARTEN_SEKUNDEN = 25  # so lange wartet eine Anfrage, wenn noch gar nichts da ist
MAX_BYTES = 20 * 1024 * 1024
MAX_TAGE = 62
RUECKBLICK_TAGE = 400  # ältere Einzeltermine werden gar nicht erst gespeichert


# ---------- Kalender aus der Konfiguration ----------

@dataclass
class Quelle:
    id: str
    name: str
    art: str  # "termine" oder "geburtstage"
    farbe: str  # Werkstatt-Diagrammfarbe chart-1 … chart-5
    person: str | None
    url: str = field(repr=False)

    @property
    def fingerabdruck(self) -> str:
        return hashlib.sha256(self.url.encode()).hexdigest()[:16]


def _url(wert: str) -> str:
    wert = wert.strip().strip('"').strip("'")
    if wert.lower().startswith("webcal://"):
        wert = "https://" + wert[9:]
    return wert


def quellen(con: sqlite3.Connection) -> list[Quelle]:
    """Alle Kalender aus den Umgebungsvariablen HEARTH_ICAL_<KENNUNG>, in fester Reihenfolge:
    Familie, Personen, weitere (alphabetisch), Geburtstage."""
    env = os.environ
    leute = {p["id"]: p for p in personen(con, nur_nutzer=False)}
    reihenfolge = {pid: i for i, pid in enumerate(leute)}
    gefunden = []
    for schl, wert in env.items():
        if not schl.startswith(PRAEFIX) or schl.endswith("_NAME") or not wert.strip():
            continue
        kennung = schl[len(PRAEFIX) :].lower()
        if not re.fullmatch(r"[a-z0-9_]{1,40}", kennung):
            continue
        eigener_name = env.get(f"{schl}_NAME", "").strip()
        if kennung.startswith("geburtstag"):
            art, farbe, person, name, rang = "geburtstage", "chart-2", None, "Geburtstage", (3, 0, kennung)
        elif kennung in leute:
            p = leute[kennung]
            farbe = p["farbe"] if re.fullmatch(r"chart-[1-5]", p["farbe"] or "") else "chart-5"
            art, person, name, rang = "termine", p["id"], p["name"], (1, reihenfolge[kennung], kennung)
        elif kennung == "familie":
            art, farbe, person, name, rang = "termine", "chart-1", None, "Familie", (0, 0, kennung)
        else:
            art, farbe, person, rang = "termine", "chart-5", None, (2, 0, kennung)
            name = kennung.replace("_", " ").title()
        gefunden.append((rang, Quelle(kennung, eigener_name[:40] or name, art, farbe, person, _url(wert))))
    return [q for _, q in sorted(gefunden, key=lambda x: x[0])]


# ---------- Abruf und Zwischenspeicher ----------

class Abruffehler(Exception):
    """Fehlertext für die Anzeige. Enthält absichtlich nie die (geheime) Adresse."""


def abrufen(url: str) -> str:
    """Holt den Kalender als Text. Fehlermeldungen nennen die Adresse nicht."""
    if not url.lower().startswith(("https://", "http://")):
        raise Abruffehler("Die Adresse ist keine http(s)-Adresse. Bitte in hearth.env prüfen.")
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Hearth-Familienplaner", "Accept": "text/calendar"})
    try:
        with urllib.request.urlopen(anfrage, timeout=20) as antwort:
            daten = antwort.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        hinweis = " Adresse falsch oder in Google zurückgesetzt?" if e.code in (401, 403, 404) else ""
        raise Abruffehler(f"Google antwortet mit Fehler {e.code}.{hinweis}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Abruffehler("Google ist nicht erreichbar. Hat der Pi Internet?") from None
    except ValueError:
        raise Abruffehler("Die Adresse ist ungültig. Bitte in hearth.env prüfen.") from None
    if len(daten) > MAX_BYTES:
        raise Abruffehler("Der Kalender ist zu groß (über 20 MB).")
    inhalt = daten.decode("utf-8", errors="replace")
    if "BEGIN:VCALENDAR" not in inhalt[:4096].upper():
        raise Abruffehler("Die Antwort ist kein Kalender (iCal). Ist es die „Privatadresse im iCal-Format“?")
    return inhalt


@dataclass
class Stand:
    fingerabdruck: str
    ereignisse: list = field(default_factory=list)
    abgerufen: datetime | None = None
    versucht: datetime | None = None
    fehler: str | None = None
    laeuft: bool = False


class Speicher:
    """Stand je Kalender im Speicher, gespiegelt in ``kalender_stand``."""

    def __init__(self) -> None:
        self._staende: dict[str, Stand] = {}
        self._sperre = threading.Lock()

    def stand(self, q: Quelle, con: sqlite3.Connection) -> Stand:
        st = self._staende.get(q.id)
        if st is not None and st.fingerabdruck == q.fingerabdruck:
            return st
        st = Stand(q.fingerabdruck)
        r = con.execute("SELECT * FROM kalender_stand WHERE quelle = ?", (q.id,)).fetchone()
        if r is not None and r["fingerabdruck"] == q.fingerabdruck:
            try:
                st.ereignisse = [ical.Ereignis.aus_dict(d) for d in json.loads(r["ereignisse"])]
                st.abgerufen = datetime.fromisoformat(r["abgerufen"]) if r["abgerufen"] else None
                st.versucht = datetime.fromisoformat(r["versucht"]) if r["versucht"] else None
                st.fehler = r["fehler"]
            except (ValueError, KeyError, TypeError):
                st = Stand(q.fingerabdruck)  # unlesbarer Stand: neu abrufen
        with self._sperre:
            vorhanden = self._staende.get(q.id)
            if vorhanden is not None and vorhanden.fingerabdruck == q.fingerabdruck:
                return vorhanden
            self._staende[q.id] = st
        return st

    def _abholen(self, q: Quelle, st: Stand, pfad: Path) -> None:
        """Ruft einen Kalender ab und speichert ihn. Läuft im Hintergrund-Thread."""
        zeit = jetzt()
        try:
            inhalt = abrufen(q.url)
            ereignisse = ical.lesen(inhalt, zeitzone(), ab=heute() - timedelta(days=RUECKBLICK_TAGE))
            del inhalt
            st.ereignisse, st.abgerufen, st.fehler = ereignisse, zeit, None
        except Abruffehler as e:
            st.fehler = str(e)
            log.warning("Kalender %s: %s", q.id, e)
        except Exception as e:  # noqa: BLE001 – ein kaputter Kalender darf nichts anderes stören
            st.fehler = "Der Kalender ließ sich nicht lesen."
            log.error("Kalender %s: %s", q.id, type(e).__name__)
        st.versucht = zeit
        try:
            con = verbinden(pfad)
            try:
                con.execute(
                    "INSERT INTO kalender_stand (quelle, fingerabdruck, abgerufen, versucht, fehler, ereignisse)"
                    " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(quelle) DO UPDATE SET fingerabdruck = excluded.fingerabdruck,"
                    " abgerufen = excluded.abgerufen, versucht = excluded.versucht, fehler = excluded.fehler,"
                    " ereignisse = excluded.ereignisse",
                    (
                        q.id,
                        q.fingerabdruck,
                        st.abgerufen.isoformat(timespec="seconds") if st.abgerufen else None,
                        zeit.isoformat(timespec="seconds"),
                        st.fehler,
                        json.dumps([e.als_dict() for e in st.ereignisse], ensure_ascii=False, separators=(",", ":")),
                    ),
                )
                con.commit()
            finally:
                con.close()
        except sqlite3.Error as e:
            log.error("Kalender %s: Stand nicht gespeichert: %s", q.id, e)
        finally:
            st.laeuft = False

    def bereitstellen(self, qs: list[Quelle], con: sqlite3.Connection, pfad: Path, sofort: bool = False) -> None:
        """Sorgt für einen aktuellen Stand. Veraltete Kalender werden im Hintergrund geholt;
        gewartet wird nur auf Kalender ohne jeden Stand (oder bei ``sofort``)."""
        grenze = jetzt() - timedelta(minutes=ALTER_MINUTEN)
        warten = []
        for q in qs:
            st = self.stand(q, con)
            with self._sperre:
                if st.laeuft or not (sofort or st.versucht is None or st.versucht < grenze):
                    continue
                st.laeuft = True
            t = threading.Thread(target=self._abholen, args=(q, st, pfad), name=f"kalender-{q.id}", daemon=True)
            t.start()
            if sofort or st.abgerufen is None:
                warten.append(t)
        for t in warten:
            t.join(WARTEN_SEKUNDEN)


speicher = Speicher()


def _status(q: Quelle, st: Stand) -> dict:
    return {
        "id": q.id,
        "name": q.name,
        "art": q.art,
        "farbe": q.farbe,
        "person": q.person,
        "abgerufen": st.abgerufen.isoformat(timespec="seconds") if st.abgerufen else None,
        "fehler": st.fehler,
        "laeuft": st.laeuft,  # Abruf im Hintergrund: das Frontend fragt gleich noch einmal
    }


# ---------- Geburtstage ----------

_JAHR = re.compile(r"\s*\(\s*(?:\*\s*)?((?:19|20)\d{2})\s*\)|\s*\*\s*((?:19|20)\d{2})\b")
_NAME_MUSTER = [
    re.compile(r"^(.+?)\s+hat\s+Geburtstag!?$", re.IGNORECASE),
    re.compile(r"^(?:Geburtstag|Geb\.|Birthday)(?:\s+(?:von|of)\s+|\s*[:\-–]\s*|\s+)(.+)$", re.IGNORECASE),
    re.compile(r"^(.+?)['’]s\s+(?:birthday|Geburtstag)$", re.IGNORECASE),
]


def geburtstag(titel: str, beschreibung: str, jahr: int, serie_jahr: int, serie: bool) -> dict:
    """Name und Alter aus einem Geburtstagstermin.

    Geburtsjahr: eine Jahreszahl im Titel oder in der Beschreibung („Oma (1948)“, „* 1948“),
    sonst das Startjahr der jährlichen Serie (Termin am Geburtstag angelegt). Alter nur zwischen 1 und 120.
    """
    m = _JAHR.search(titel) or _JAHR.search(beschreibung)
    geburtsjahr = int(m.group(1) or m.group(2)) if m else (serie_jahr if serie else None)
    sauber = _JAHR.sub("", titel).strip()
    name = None
    for muster in _NAME_MUSTER:
        t = muster.match(sauber)
        if t:
            name = t.group(1).strip()
            break
    alter = jahr - geburtsjahr if geburtsjahr else None
    return {"name": name, "titel": sauber or titel, "alter": alter if alter and 1 <= alter <= 120 else None}


# ---------- Termine zusammenführen ----------

def _termine(qs: list[Quelle], von: date, bis: date, con: sqlite3.Connection) -> list[dict]:
    """Termine aller Kalender; ein Termin, der in mehreren Kalendern steht (Einladung), kommt einmal mit allen Kalendern."""
    tz = zeitzone()
    gesehen: dict[tuple[str, str], dict] = {}
    ergebnis = []
    for q in qs:
        for t in ical.termine(speicher.stand(q, con).ereignisse, von, bis, tz):
            schl = (t["uid"], t["beginn"])
            if schl in gesehen:
                if q.id not in gesehen[schl]["kalender"]:
                    gesehen[schl]["kalender"].append(q.id)
                continue
            t["id"] = hashlib.sha1(f"{q.id}|{t['uid']}|{t['beginn']}".encode()).hexdigest()[:12]
            t["kalender"] = [q.id]
            t["geburtstag"] = None
            if q.art == "geburtstage":
                jahr = date.fromisoformat(t["beginn"][:10]).year
                t["geburtstag"] = geburtstag(t["titel"], t["beschreibung"], jahr, t["serie_jahr"], t["serie"])
            gesehen[schl] = t
            ergebnis.append(t)
    for t in ergebnis:
        del t["uid"], t["serie_jahr"]
    ergebnis.sort(key=lambda t: (t["beginn"][:10], not t["ganztaegig"], t["beginn"], t["titel"].lower()))
    return ergebnis


# ---------- Routen ----------

@router.get("/kalender")
def kalender(con: sqlite3.Connection = Depends(db), pfad: Path = Depends(db_pfad)) -> list[dict]:
    qs = quellen(con)
    speicher.bereitstellen(qs, con, pfad)
    return [_status(q, speicher.stand(q, con)) for q in qs]


@router.get("/termine")
def termine(
    von: date | None = None,
    bis: date | None = None,
    con: sqlite3.Connection = Depends(db),
    pfad: Path = Depends(db_pfad),
) -> dict:
    von = von or heute()
    bis = bis or von + timedelta(days=6)
    if bis < von:
        raise HTTPException(status_code=422, detail="„bis“ liegt vor „von“.")
    if (bis - von).days >= MAX_TAGE:
        raise HTTPException(status_code=422, detail=f"Höchstens {MAX_TAGE} Tage auf einmal.")
    qs = quellen(con)
    speicher.bereitstellen(qs, con, pfad)
    return {
        "von": von.isoformat(),
        "bis": bis.isoformat(),
        "heute": heute().isoformat(),
        "kalender": [_status(q, speicher.stand(q, con)) for q in qs],
        "termine": _termine(qs, von, bis, con),
    }


@router.get("/geburtstage")
def geburtstage(
    tage: int = Query(default=14, ge=0, le=366),
    con: sqlite3.Connection = Depends(db),
    pfad: Path = Depends(db_pfad),
) -> dict:
    qs = [q for q in quellen(con) if q.art == "geburtstage"]
    speicher.bereitstellen(qs, con, pfad)
    tag = heute()
    liste = []
    for t in _termine(qs, tag, tag + timedelta(days=tage), con):
        d = date.fromisoformat(t["beginn"][:10])
        if d < tag:  # mehrtägig und schon begonnen
            continue
        liste.append(
            {
                "id": t["id"],
                "datum": d.isoformat(),
                "tage_bis": (d - tag).days,
                "kalender": t["kalender"],
                **t["geburtstag"],
            }
        )
    return {"heute": tag.isoformat(), "kalender": [_status(q, speicher.stand(q, con)) for q in qs], "geburtstage": liste}


@router.post("/aktualisieren")
def aktualisieren(con: sqlite3.Connection = Depends(db), pfad: Path = Depends(db_pfad)) -> list[dict]:
    qs = quellen(con)
    speicher.bereitstellen(qs, con, pfad, sofort=True)
    return [_status(q, speicher.stand(q, con)) for q in qs]
