"""Modul Essen: Gerichte, die allen schmecken, vor allem Charlotte.

Routen (unter /api/essen/)::

    GET    /gerichte                     alle Gerichte mit Zutaten, Bewertungen, „zuletzt gekocht“, Gewicht
    POST   /gerichte                     anlegen
    GET    /gerichte/{id}                ein Gericht
    PUT    /gerichte/{id}                ändern (Zutaten werden komplett ersetzt)
    DELETE /gerichte/{id}                löschen (bleibt mit Zeitstempel in der Datenbank)
    PUT    /gerichte/{id}/favorit        Charlotte-Favorit an/aus
    PUT    /gerichte/{id}/bewertung      eigene Bewertung setzen (ja/geht/nein) oder löschen (null)
    POST   /gerichte/{id}/gekocht        heute gekocht: zuletzt_gekocht = heute, Eintrag im Verlauf
    DELETE /gerichte/{id}/gekocht        „heute gekocht“ zurücknehmen
    GET    /gerichte/{id}/verlauf        wer hat wann gekocht (letzte 10)
    GET    /plan?von=JJJJ-MM-TT&tage=7   Wochenplan: geplante Tage im Zeitraum
    PUT    /plan/{JJJJ-MM-TT}            Tag planen: Gericht (gericht_id) oder freier Text
    DELETE /plan/{JJJJ-MM-TT}            Tag wieder frei

Dienste für andere Module (hearth.modul_api.anbieten):
    einkauf.zutaten(von, bis)        Zutaten der geplanten Gerichte, für die Einkaufsliste
    verteilung.beitraege(von, bis)   wer hat gekocht und wer hat Essen geplant

Der Zufallsvorschlag „Was kochen wir?“ läuft im Browser, gewichtet mit ``gewicht``
(Charlotte-Favorit und „mag ich“ öfter, kürzlich Gekochtes seltener), siehe ``_gewicht``.
"""

# Ohne ``from __future__ import annotations``, damit FastAPI die Eingabe-Klassen direkt sieht.
import re
import sqlite3
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator, model_validator

from hearth.modul_api import anbieten, db, ereignisse, heute, ich, jetzt

router = APIRouter()

SCHNELL_BIS_MIN = 30
WERTUNGEN = ("ja", "geht", "nein")

# ---------- Zutaten: „200 g Mehl“ → Menge „200 g“, Name „Mehl“ ----------

_ZAHL = r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s*[-–]\s*\d+(?:[.,]\d+)?)?|[½¼¾⅓⅔]"
_EINHEIT = (
    r"kg|g|mg|ml|cl|dl|l|Liter|Gramm|EL|TL|Msp\.?|Prisen?|Pck\.?|Päckchen|Dosen?|Becher|Bund|"
    r"Stücke?|Stk\.?|Zehen?|Scheiben?|Tassen?|Handvoll|Glas|Gläser|Kopf|Köpfe|Zweige?"
)
_ZUTAT = re.compile(rf"^({_ZAHL})(?:\s*({_EINHEIT})(?=\s))?\s+(\S.*)$", re.IGNORECASE)
_NUR_EINHEIT = re.compile(rf"^(?:{_EINHEIT})$", re.IGNORECASE)


def zutat_zerlegen(zeile: str) -> tuple[str, str]:
    """Trennt eine Zutatenzeile in (Menge, Name). Ohne erkennbare Menge ist die Menge leer."""
    zeile = " ".join(zeile.split())
    m = _ZUTAT.match(zeile)
    if not m or (not m.group(2) and _NUR_EINHEIT.match(m.group(3))):
        return "", zeile
    zahl = re.sub(r"\s+", "", m.group(1))
    menge = f"{zahl} {m.group(2)}" if m.group(2) else zahl
    return menge, m.group(3)


# ---------- Eingaben ----------

class GerichtEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    beschreibung: str = Field(default="", max_length=300)
    dauer_min: int | None = Field(default=None, ge=1, le=1440)
    vegetarisch: bool = False
    charlotte_favorit: bool = False
    rezept: str = Field(default="", max_length=10000)
    zutaten: list[str] = Field(default_factory=list, max_length=60, description="eine Zutat je Eintrag, z. B. „200 g Mehl“")

    @field_validator("name", "beschreibung", "rezept", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("zutaten")
    @classmethod
    def _zutaten(cls, v: list[str]) -> list[str]:
        sauber = [" ".join(z.split()) for z in v]
        sauber = [z for z in sauber if z]
        if any(len(z) > 120 for z in sauber):
            raise ValueError("Eine Zutat darf höchstens 120 Zeichen lang sein.")
        return sauber


class FavoritEingabe(BaseModel):
    charlotte_favorit: bool


class BewertungEingabe(BaseModel):
    wertung: Literal["ja", "geht", "nein"] | None


class PlanEingabe(BaseModel):
    gericht_id: int | None = None
    text: str = Field(default="", max_length=80, description="statt eines Gerichts, z. B. „Reste“ oder „Pizza bestellen“")

    @field_validator("text", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v

    @model_validator(mode="after")
    def _eins_von_beiden(self):
        if self.gericht_id is None and not self.text:
            raise ValueError("Bitte ein Gericht wählen oder etwas eintragen.")
        if self.gericht_id is not None:
            self.text = ""
        return self


# ---------- Hilfen ----------

def _datum(text: str | None) -> date | None:
    return date.fromisoformat(text[:10]) if text else None


def _gewicht(favorit: bool, bewertungen: dict[str, str], tage_seit: int | None) -> float:
    """Wie wahrscheinlich „Was kochen wir?“ dieses Gericht vorschlägt (relativ zu den anderen).

    Charlotte-Favorit ×2, je Person „mag ich“ ×1,5 / „geht so“ ×1 / „mag ich nicht“ ×0,4,
    in den letzten 7 Tagen gekocht ×0,1, in den letzten 14 Tagen ×0,5.
    """
    g = 2.0 if favorit else 1.0
    for w in bewertungen.values():
        g *= {"ja": 1.5, "geht": 1.0, "nein": 0.4}[w]
    if tage_seit is not None:
        if tage_seit < 7:
            g *= 0.1
        elif tage_seit < 14:
            g *= 0.5
    return round(g, 4)


def _eintrag(
    r: sqlite3.Row,
    zutaten: list[dict],
    bewertungen: dict[str, str],
    letzter: sqlite3.Row | None,
    anzahl: int,
    tag: date,
) -> dict:
    zuletzt = _datum(r["zuletzt_gekocht"])
    tage_seit = (tag - zuletzt).days if zuletzt else None
    gekocht_heute = bool(letzter and letzter["datum"] == tag.isoformat() and zuletzt == tag)
    favorit = bool(r["charlotte_favorit"])
    return {
        "id": r["id"],
        "name": r["name"],
        "beschreibung": r["beschreibung"],
        "dauer_min": r["dauer_min"],
        "schnell": r["dauer_min"] is not None and r["dauer_min"] <= SCHNELL_BIS_MIN,
        "vegetarisch": bool(r["vegetarisch"]),
        "charlotte_favorit": favorit,
        "rezept": r["rezept"],
        "zutaten": zutaten,
        "bewertungen": bewertungen,
        "zuletzt_gekocht": r["zuletzt_gekocht"],
        "tage_seit": tage_seit,
        "gekocht_heute": gekocht_heute,
        "gekocht_von": letzter["person"] if gekocht_heute else None,
        "anzahl_gekocht": anzahl,
        "gewicht": _gewicht(favorit, bewertungen, tage_seit),
    }


def _alle(con: sqlite3.Connection, nur_id: int | None = None) -> list[dict]:
    """Gerichte samt Zutaten, Bewertungen und Kochverlauf mit wenigen Abfragen."""
    bedingung, werte = ("AND id = ?", (nur_id,)) if nur_id is not None else ("", ())
    gerichte = con.execute(
        f"SELECT * FROM essen_gericht WHERE geloescht IS NULL {bedingung} ORDER BY name COLLATE NOCASE, id", werte
    ).fetchall()
    if not gerichte:
        return []
    ids = [r["id"] for r in gerichte]
    platz = ",".join("?" for _ in ids)

    zutaten: dict[int, list[dict]] = {i: [] for i in ids}
    for z in con.execute(
        f"SELECT gericht_id, menge, name FROM essen_zutat WHERE gericht_id IN ({platz}) ORDER BY gericht_id, position", ids
    ):
        zutaten[z["gericht_id"]].append({"menge": z["menge"], "name": z["name"]})

    bewertungen: dict[int, dict[str, str]] = {i: {} for i in ids}
    for b in con.execute(
        f"SELECT gericht_id, person, wertung FROM essen_bewertung WHERE gericht_id IN ({platz}) ORDER BY person", ids
    ):
        bewertungen[b["gericht_id"]][b["person"]] = b["wertung"]

    letzte: dict[int, sqlite3.Row] = {}
    anzahl: dict[int, int] = {}
    for g in con.execute(
        "SELECT l.*, m.anzahl FROM essen_gekocht l JOIN ("
        f" SELECT gericht_id, MAX(id) AS id, COUNT(*) AS anzahl FROM essen_gekocht WHERE gericht_id IN ({platz}) GROUP BY gericht_id"
        ") m ON l.id = m.id",
        ids,
    ):
        letzte[g["gericht_id"]] = g
        anzahl[g["gericht_id"]] = g["anzahl"]

    tag = heute()
    return [_eintrag(r, zutaten[r["id"]], bewertungen[r["id"]], letzte.get(r["id"]), anzahl.get(r["id"], 0), tag) for r in gerichte]


def _einzeln(con: sqlite3.Connection, gid: int) -> dict:
    gefunden = _alle(con, gid)
    if not gefunden:
        raise HTTPException(status_code=404, detail="Dieses Gericht gibt es nicht (mehr).")
    return gefunden[0]


def _pruefen(con: sqlite3.Connection, gid: int) -> sqlite3.Row:
    r = con.execute("SELECT * FROM essen_gericht WHERE id = ? AND geloescht IS NULL", (gid,)).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Dieses Gericht gibt es nicht (mehr).")
    return r


def _name_frei(con: sqlite3.Connection, name: str, ausser: int | None = None) -> None:
    r = con.execute(
        "SELECT id FROM essen_gericht WHERE geloescht IS NULL AND lower(name) = lower(?) AND id IS NOT ?", (name, ausser)
    ).fetchone()
    if r is not None:
        raise HTTPException(status_code=409, detail=f"„{name}“ gibt es schon.")


def _zutaten_schreiben(con: sqlite3.Connection, gid: int, zutaten: list[str]) -> None:
    con.execute("DELETE FROM essen_zutat WHERE gericht_id = ?", (gid,))
    con.executemany(
        "INSERT INTO essen_zutat (gericht_id, position, menge, name) VALUES (?, ?, ?, ?)",
        [(gid, i, *zutat_zerlegen(z)) for i, z in enumerate(zutaten)],
    )


def _letzter_log(con: sqlite3.Connection, gid: int) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM essen_gekocht WHERE gericht_id = ? ORDER BY id DESC LIMIT 1", (gid,)).fetchone()


# ---------- Routen ----------

@router.get("/gerichte")
def liste(con: sqlite3.Connection = Depends(db)) -> list[dict]:
    return _alle(con)


@router.post("/gerichte", status_code=201)
def anlegen(daten: GerichtEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _name_frei(con, daten.name)
    cur = con.execute(
        "INSERT INTO essen_gericht (name, beschreibung, dauer_min, vegetarisch, charlotte_favorit, rezept, angelegt)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (daten.name, daten.beschreibung, daten.dauer_min, int(daten.vegetarisch), int(daten.charlotte_favorit), daten.rezept, heute().isoformat()),
    )
    _zutaten_schreiben(con, cur.lastrowid, daten.zutaten)
    con.commit()
    return _einzeln(con, cur.lastrowid)


@router.get("/gerichte/{gid}")
def einzeln(gid: int, con: sqlite3.Connection = Depends(db)) -> dict:
    return _einzeln(con, gid)


@router.put("/gerichte/{gid}")
def aendern(gid: int, daten: GerichtEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _pruefen(con, gid)
    _name_frei(con, daten.name, ausser=gid)
    con.execute(
        "UPDATE essen_gericht SET name = ?, beschreibung = ?, dauer_min = ?, vegetarisch = ?, charlotte_favorit = ?, rezept = ?"
        " WHERE id = ?",
        (daten.name, daten.beschreibung, daten.dauer_min, int(daten.vegetarisch), int(daten.charlotte_favorit), daten.rezept, gid),
    )
    _zutaten_schreiben(con, gid, daten.zutaten)
    con.commit()
    return _einzeln(con, gid)


@router.delete("/gerichte/{gid}", status_code=204)
def loeschen(gid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> Response:
    _pruefen(con, gid)
    con.execute("UPDATE essen_gericht SET geloescht = ? WHERE id = ?", (jetzt().isoformat(timespec="seconds"), gid))
    con.commit()
    return Response(status_code=204)


@router.put("/gerichte/{gid}/favorit")
def favorit(gid: int, daten: FavoritEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _pruefen(con, gid)
    con.execute("UPDATE essen_gericht SET charlotte_favorit = ? WHERE id = ?", (int(daten.charlotte_favorit), gid))
    con.commit()
    return _einzeln(con, gid)


@router.put("/gerichte/{gid}/bewertung")
def bewerten(gid: int, daten: BewertungEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    """Jede Person bewertet nur für sich selbst (Profil aus dem Header)."""
    _pruefen(con, gid)
    if daten.wertung is None:
        con.execute("DELETE FROM essen_bewertung WHERE gericht_id = ? AND person = ?", (gid, person["id"]))
    else:
        con.execute(
            "INSERT INTO essen_bewertung (gericht_id, person, wertung, geaendert) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(gericht_id, person) DO UPDATE SET wertung = excluded.wertung, geaendert = excluded.geaendert",
            (gid, person["id"], daten.wertung, jetzt().isoformat(timespec="seconds")),
        )
    con.commit()
    return _einzeln(con, gid)


@router.post("/gerichte/{gid}/gekocht")
def gekocht(gid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    r = _pruefen(con, gid)
    tag = heute()
    letzter = _letzter_log(con, gid)
    if letzter and letzter["datum"] == tag.isoformat() and r["zuletzt_gekocht"] == tag.isoformat():
        return _einzeln(con, gid)  # zweimal am selben Tag zählt einmal
    con.execute(
        "INSERT INTO essen_gekocht (gericht_id, person, datum, zeitpunkt, vorher) VALUES (?, ?, ?, ?, ?)",
        (gid, person["id"], tag.isoformat(), jetzt().isoformat(timespec="seconds"), r["zuletzt_gekocht"]),
    )
    con.execute("UPDATE essen_gericht SET zuletzt_gekocht = ? WHERE id = ?", (tag.isoformat(), gid))
    con.commit()
    ereignisse.senden("essen.gekocht", {"id": gid, "name": r["name"], "person": person["id"]})
    return _einzeln(con, gid)


@router.delete("/gerichte/{gid}/gekocht")
def gekocht_zuruecknehmen(gid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _pruefen(con, gid)
    log = _letzter_log(con, gid)
    if log is None or log["datum"] != heute().isoformat():
        raise HTTPException(status_code=409, detail="Heute wurde das nicht gekocht, es gibt nichts zurückzunehmen.")
    con.execute("UPDATE essen_gericht SET zuletzt_gekocht = ? WHERE id = ?", (log["vorher"], gid))
    con.execute("DELETE FROM essen_gekocht WHERE id = ?", (log["id"],))
    con.commit()
    return _einzeln(con, gid)


@router.get("/gerichte/{gid}/verlauf")
def verlauf(gid: int, con: sqlite3.Connection = Depends(db)) -> list[dict]:
    _pruefen(con, gid)
    zeilen = con.execute(
        "SELECT person, datum, zeitpunkt FROM essen_gekocht WHERE gericht_id = ? ORDER BY id DESC LIMIT 10", (gid,)
    )
    return [dict(r) for r in zeilen]


# ---------- Wochenplan ----------

PLAN_MAX_TAGE = 42
WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

_PLAN_SQL = (
    "SELECT p.datum, p.gericht_id, p.text, p.von, p.geaendert, g.name AS gericht_name, g.geloescht AS gericht_geloescht"
    " FROM essen_plan p LEFT JOIN essen_gericht g ON g.id = p.gericht_id"
)


def _plan_eintrag(r: sqlite3.Row) -> dict:
    return {
        "datum": r["datum"],
        "gericht_id": r["gericht_id"],
        # Anzeigename: Gericht (auch wenn es inzwischen gelöscht ist) oder freier Text
        "name": r["gericht_name"] if r["gericht_id"] is not None else r["text"],
        "text": r["text"],
        "gericht_geloescht": r["gericht_id"] is not None and r["gericht_geloescht"] is not None,
        "von": r["von"],
        "geaendert": r["geaendert"],
    }


def _plan_tag(con: sqlite3.Connection, tag: date) -> dict | None:
    r = con.execute(_PLAN_SQL + " WHERE p.datum = ?", (tag.isoformat(),)).fetchone()
    return _plan_eintrag(r) if r else None


@router.get("/plan")
def plan(
    von: date | None = None,
    tage: int = Query(default=7, ge=1, le=PLAN_MAX_TAGE),
    con: sqlite3.Connection = Depends(db),
) -> list[dict]:
    """Geplante Tage von ``von`` (Standard heute) an, ``tage`` Tage lang. Freie Tage fehlen in der Liste."""
    start = von or heute()
    ende = start + timedelta(days=tage - 1)
    zeilen = con.execute(_PLAN_SQL + " WHERE p.datum BETWEEN ? AND ? ORDER BY p.datum", (start.isoformat(), ende.isoformat()))
    return [_plan_eintrag(r) for r in zeilen]


@router.put("/plan/{tag}")
def planen(tag: date, daten: PlanEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    if daten.gericht_id is not None:
        _pruefen(con, daten.gericht_id)
    con.execute(
        "INSERT INTO essen_plan (datum, gericht_id, text, von, geaendert) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(datum) DO UPDATE SET gericht_id = excluded.gericht_id, text = excluded.text,"
        " von = excluded.von, geaendert = excluded.geaendert",
        (tag.isoformat(), daten.gericht_id, daten.text, person["id"], jetzt().isoformat(timespec="seconds")),
    )
    con.commit()
    return _plan_tag(con, tag)


@router.delete("/plan/{tag}", status_code=204)
def plan_loeschen(tag: date, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> Response:
    con.execute("DELETE FROM essen_plan WHERE datum = ?", (tag.isoformat(),))
    con.commit()
    return Response(status_code=204)


# ---------- Dienste für andere Module ----------

@anbieten("einkauf.zutaten")
def geplante_zutaten(con: sqlite3.Connection, von: date, bis: date) -> list[dict]:
    """Zutaten aller Gerichte, die von ``von`` bis ``bis`` geplant sind (je Gericht und Tag einmal).

    ``[{"name": "Mehl", "menge": "250 g", "quelle": "Pfannkuchen (Mi)", "datum": "2026-12-09"}, …]``
    """
    zeilen = con.execute(
        "SELECT p.datum, g.name AS gericht, z.menge, z.name FROM essen_plan p"
        " JOIN essen_gericht g ON g.id = p.gericht_id AND g.geloescht IS NULL"
        " JOIN essen_zutat z ON z.gericht_id = g.id"
        " WHERE p.datum BETWEEN ? AND ? ORDER BY p.datum, z.position",
        (von.isoformat(), bis.isoformat()),
    )
    return [
        {
            "name": r["name"],
            "menge": r["menge"],
            "quelle": f"{r['gericht']} ({WOCHENTAGE[date.fromisoformat(r['datum']).weekday()]})",
            "datum": r["datum"],
        }
        for r in zeilen
    ]


@anbieten("verteilung.beitraege")
def beitraege(con: sqlite3.Connection, von: date, bis: date) -> list[dict]:
    """Wer hat im Zeitraum gekocht („Heute gekocht“) und wer hat Tage im Wochenplan eingetragen."""
    werte = (von.isoformat(), bis.isoformat())
    gekocht = con.execute(
        "SELECT person, COUNT(*) AS n FROM essen_gekocht WHERE datum BETWEEN ? AND ? GROUP BY person", werte
    )
    geplant = con.execute(
        "SELECT von AS person, COUNT(*) AS n FROM essen_plan WHERE substr(geaendert, 1, 10) BETWEEN ? AND ? GROUP BY von", werte
    )
    return [{"bereich": "Gekocht", "icon": "essen", "person": r["person"], "anzahl": r["n"]} for r in gekocht] + [
        {"bereich": "Essen geplant", "icon": "calendar", "person": r["person"], "anzahl": r["n"]} for r in geplant
    ]
