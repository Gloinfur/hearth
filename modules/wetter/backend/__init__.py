"""Modul Wetter: Vorhersage von Open-Meteo (https://open-meteo.com, ohne Konto und Schlüssel).

Routen (unter /api/wetter/)::

    GET    /ort              gewählter Ort oder null
    PUT    /ort              Ort setzen {name, region, breite, laenge}
    DELETE /ort              Ort entfernen
    GET    /suche?q=…        Orte suchen (Open-Meteo Geocoding, deutsch)
    GET    /vorhersage       jetzt, nächste 24 Stunden, 7 Tage

Abgerufen wird beim Anschauen, höchstens alle 30 Minuten; nach einem Fehler frühestens nach 5 Minuten
wieder. Bis dahin gilt der letzte Stand (auch nach einem Neustart, er liegt in ``wetter_stand``).
An Open-Meteo gehen nur die Koordinaten des Orts bzw. der Suchbegriff, keine Namen oder Daten der Familie.
"""

# Ohne ``from __future__ import annotations``, damit FastAPI die Eingabe-Klassen direkt sieht.
import json
import logging
import sqlite3
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator

from hearth.modul_api import db, ich, jetzt, zeitzone

router = APIRouter()
log = logging.getLogger("hearth.wetter")

VORHERSAGE_URL = "https://api.open-meteo.com/v1/forecast"
SUCHE_URL = "https://geocoding-api.open-meteo.com/v1/search"
GUELTIG = timedelta(minutes=30)
NACH_FEHLER = timedelta(minutes=5)
ZEITLIMIT_S = 10
STUNDEN = 24

_sperre = threading.Lock()


def holen(url: str) -> dict:
    """GET und JSON lesen. In Tests ersetzt."""
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Hearth-Familienplaner", "Accept": "application/json"})
    with urllib.request.urlopen(anfrage, timeout=ZEITLIMIT_S) as antwort:  # noqa: S310 – feste https-Adressen
        return json.loads(antwort.read().decode("utf-8"))


# ---------- Eingaben ----------

class OrtEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    region: str = Field(default="", max_length=120)
    breite: float = Field(ge=-90, le=90)
    laenge: float = Field(ge=-180, le=180)

    @field_validator("name", "region", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


# ---------- Ort ----------

def _ort(con: sqlite3.Connection) -> dict | None:
    r = con.execute("SELECT name, region, breite, laenge FROM wetter_ort WHERE id = 1").fetchone()
    return dict(r) if r else None


def _schluessel(ort: dict) -> str:
    return f"{ort['breite']:.4f},{ort['laenge']:.4f}"


@router.get("/ort")
def ort_lesen(con: sqlite3.Connection = Depends(db)) -> dict | None:
    return _ort(con)


@router.put("/ort")
def ort_setzen(daten: OrtEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    con.execute(
        "INSERT INTO wetter_ort (id, name, region, breite, laenge, von, geaendert) VALUES (1, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(id) DO UPDATE SET name = excluded.name, region = excluded.region, breite = excluded.breite,"
        " laenge = excluded.laenge, von = excluded.von, geaendert = excluded.geaendert",
        (daten.name, daten.region, round(daten.breite, 4), round(daten.laenge, 4), person["id"], jetzt().isoformat(timespec="seconds")),
    )
    con.commit()
    return _ort(con)


@router.delete("/ort", status_code=204)
def ort_loeschen(person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> Response:
    con.execute("DELETE FROM wetter_ort")
    con.execute("DELETE FROM wetter_stand")
    con.commit()
    return Response(status_code=204)


@router.get("/suche")
def suche(q: str = Query(min_length=2, max_length=80)) -> list[dict]:
    url = SUCHE_URL + "?" + urllib.parse.urlencode({"name": q.strip(), "count": 8, "language": "de", "format": "json"})
    try:
        antwort = holen(url)
    except Exception as e:  # noqa: BLE001
        log.warning("Ortssuche fehlgeschlagen: %s", e)
        raise HTTPException(status_code=502, detail="Die Ortssuche ist gerade nicht erreichbar. Hat der Pi Internet?") from e
    treffer = []
    for r in antwort.get("results") or []:
        teile = [r.get("admin1"), r.get("country")]
        if r.get("admin3") and r.get("admin3") != r.get("name"):
            teile.insert(0, r["admin3"])
        treffer.append(
            {
                "name": r.get("name", ""),
                "region": ", ".join(t for t in teile if t),
                "breite": r.get("latitude"),
                "laenge": r.get("longitude"),
            }
        )
    return [t for t in treffer if t["name"] and t["breite"] is not None and t["laenge"] is not None]


# ---------- Vorhersage ----------

def _vorhersage_url(ort: dict) -> str:
    return VORHERSAGE_URL + "?" + urllib.parse.urlencode(
        {
            "latitude": ort["breite"],
            "longitude": ort["laenge"],
            "current": "temperature_2m,apparent_temperature,weather_code,is_day,wind_speed_10m,precipitation",
            "hourly": "temperature_2m,weather_code,precipitation_probability,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
            "timezone": str(zeitzone()),
            "forecast_days": 7,
        }
    )


def _spalte(block: dict, name: str, i: int, standard=None):
    werte = block.get(name) or []
    return werte[i] if i < len(werte) and werte[i] is not None else standard


def _aufbereiten(roh: dict, jetzt_lokal: datetime) -> dict:
    """Open-Meteo-Antwort in das schlanke Format der App bringen."""
    c = roh.get("current") or {}
    aktuell = {
        "zeit": c.get("time"),
        "temperatur": c.get("temperature_2m"),
        "gefuehlt": c.get("apparent_temperature"),
        "code": c.get("weather_code"),
        "tag": bool(c.get("is_day", 1)),
        "wind": c.get("wind_speed_10m"),
        "niederschlag": c.get("precipitation"),
    }
    h = roh.get("hourly") or {}
    ab = jetzt_lokal.strftime("%Y-%m-%dT%H:00")
    stunden = []
    for i, zeit in enumerate(h.get("time") or []):
        if zeit < ab:
            continue
        stunden.append(
            {
                "zeit": zeit,
                "temperatur": _spalte(h, "temperature_2m", i),
                "code": _spalte(h, "weather_code", i),
                "regen": _spalte(h, "precipitation_probability", i),
                "tag": bool(_spalte(h, "is_day", i, 1)),
            }
        )
        if len(stunden) >= STUNDEN:
            break
    d = roh.get("daily") or {}
    tage = [
        {
            "datum": datum,
            "code": _spalte(d, "weather_code", i),
            "max": _spalte(d, "temperature_2m_max", i),
            "min": _spalte(d, "temperature_2m_min", i),
            "regen": _spalte(d, "precipitation_probability_max", i),
            "aufgang": _spalte(d, "sunrise", i),
            "untergang": _spalte(d, "sunset", i),
        }
        for i, datum in enumerate(d.get("time") or [])
    ]
    return {"aktuell": aktuell, "stunden": stunden, "tage": tage}


def _stand(con: sqlite3.Connection) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM wetter_stand WHERE id = 1").fetchone()


def _abrufen_falls_noetig(con: sqlite3.Connection, ort: dict, erzwingen: bool = False) -> None:
    schluessel = _schluessel(ort)
    with _sperre:
        st = _stand(con)
        jetzt_ = jetzt()
        if st is not None and st["ort"] == schluessel and not erzwingen:
            if st["abgerufen"] and jetzt_ - datetime.fromisoformat(st["abgerufen"]) < GUELTIG:
                return
            if st["fehler"] and jetzt_ - datetime.fromisoformat(st["versucht"]) < NACH_FEHLER:
                return
        alte_daten = st["daten"] if st is not None and st["ort"] == schluessel else None
        alter_abruf = st["abgerufen"] if st is not None and st["ort"] == schluessel else None
        try:
            roh = holen(_vorhersage_url(ort))
            if "current" not in roh or "daily" not in roh:
                raise ValueError(roh.get("reason") or "unerwartete Antwort")
            werte = (schluessel, jetzt_.isoformat(timespec="seconds"), jetzt_.isoformat(timespec="seconds"), None, json.dumps(roh))
        except Exception as e:  # noqa: BLE001 – letzter Stand bleibt
            log.warning("Wetter-Abruf fehlgeschlagen: %s", e)
            werte = (schluessel, alter_abruf, jetzt_.isoformat(timespec="seconds"), "Open-Meteo ist gerade nicht erreichbar.", alte_daten)
        con.execute(
            "INSERT INTO wetter_stand (id, ort, abgerufen, versucht, fehler, daten) VALUES (1, ?, ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET ort = excluded.ort, abgerufen = excluded.abgerufen, versucht = excluded.versucht,"
            " fehler = excluded.fehler, daten = excluded.daten",
            werte,
        )
        con.commit()


@router.get("/vorhersage")
def vorhersage(neu: bool = False, con: sqlite3.Connection = Depends(db)) -> dict:
    """``neu=true`` holt sofort (höchstens alle 30 Sekunden wirksam, sonst wie gewohnt)."""
    ort = _ort(con)
    if ort is None:
        return {"ort": None}
    st = _stand(con)
    erzwingen = neu and not (st and st["abgerufen"] and jetzt() - datetime.fromisoformat(st["abgerufen"]) < timedelta(seconds=30))
    _abrufen_falls_noetig(con, ort, erzwingen)
    st = _stand(con)
    ergebnis = {"ort": ort, "abgerufen": st["abgerufen"] if st else None, "fehler": st["fehler"] if st else None}
    if st and st["daten"]:
        ergebnis |= _aufbereiten(json.loads(st["daten"]), jetzt())
    return ergebnis
