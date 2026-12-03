"""Modul Haushalt: wiederkehrende Aufgaben und Pflanzen.

Routen (unter /api/haushalt/), jeweils für ``aufgaben`` und ``pflanzen``::

    GET    /{art}                    Liste mit berechneter Fälligkeit
    POST   /{art}                    anlegen
    PUT    /{art}/{id}               ändern
    DELETE /{art}/{id}               löschen (bleibt mit Zeitstempel in der Datenbank)
    POST   /{art}/{id}/erledigt      abhaken: zuletzt = heute, Eintrag im Verlauf
    DELETE /{art}/{id}/erledigt      Abhaken von heute zurücknehmen
    GET    /{art}/{id}/verlauf       wer hat wann erledigt/gegossen

Dienst für andere Module: ``verteilung.beitraege(von, bis)`` (wer hat erledigt und gegossen).

Regeln (PROJEKTSTAND.md, Entscheidungen 2026-11-30): Jede Aufgabe gehört genau einer Person
(Jan oder Julia), Pflanzen gehören allen, abhaken darf jeder. Nächster Termin = zuletzt + Intervall.
"""

# Ohne ``from __future__ import annotations``: FastAPI muss die Eingabe-Klasse in _routen()
# direkt sehen, als Text ließe sie sich dort nicht auflösen.
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from hearth.modul_api import anbieten, db, ereignisse, heute, ich, jetzt, personen

router = APIRouter()


@dataclass(frozen=True)
class Art:
    pfad: str       # aufgaben / pflanzen
    typ: str        # aufgabe / pflanze (haushalt_log.typ)
    tabelle: str
    ort_spalte: str  # raum / standort
    einzahl: str    # für Meldungen


ARTEN = {
    "aufgaben": Art("aufgaben", "aufgabe", "haushalt_aufgabe", "raum", "Aufgabe"),
    "pflanzen": Art("pflanzen", "pflanze", "haushalt_pflanze", "standort", "Pflanze"),
}


# ---------- Eingaben ----------

class _Basis(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    ort: str = Field(min_length=1, max_length=40, description="Raum (Aufgabe) bzw. Standort (Pflanze)")
    intervall_tage: int = Field(ge=1, le=365)
    hinweis: str = Field(default="", max_length=300)

    @field_validator("name", "ort", "hinweis", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return v.strip() if isinstance(v, str) else v


class AufgabeEingabe(_Basis):
    zustaendig: str = Field(description="id der Person (jan, julia)")


class PflanzeEingabe(_Basis):
    pass


# ---------- Hilfen ----------

def _datum(text: str | None) -> date | None:
    return date.fromisoformat(text[:10]) if text else None


def _eintrag(art: Art, r: sqlite3.Row, letzter_log: sqlite3.Row | None, tag: date) -> dict:
    zuletzt = _datum(r["zuletzt"])
    faellig = zuletzt + timedelta(days=r["intervall_tage"]) if zuletzt else _datum(r["angelegt"])
    erledigt_heute = bool(letzter_log and letzter_log["datum"] == tag.isoformat() and zuletzt == tag)
    return {
        "id": r["id"],
        "typ": art.typ,
        "name": r["name"],
        "ort": r[art.ort_spalte],
        "intervall_tage": r["intervall_tage"],
        "zustaendig": r["zustaendig"] if art.typ == "aufgabe" else None,
        "hinweis": r["hinweis"],
        "zuletzt": r["zuletzt"],
        "faellig_am": faellig.isoformat(),
        "tage_bis": (faellig - tag).days,
        "erledigt_heute": erledigt_heute,
        "erledigt_von": letzter_log["person"] if erledigt_heute else None,
    }


def _letzte_logs(con: sqlite3.Connection, art: Art) -> dict[int, sqlite3.Row]:
    sql = (
        "SELECT l.* FROM haushalt_log l JOIN ("
        " SELECT ref_id, MAX(id) AS id FROM haushalt_log WHERE typ = ? GROUP BY ref_id"
        ") m ON l.id = m.id"
    )
    return {r["ref_id"]: r for r in con.execute(sql, (art.typ,))}


def _letzter_log(con: sqlite3.Connection, art: Art, eid: int) -> sqlite3.Row | None:
    return con.execute(
        "SELECT * FROM haushalt_log WHERE typ = ? AND ref_id = ? ORDER BY id DESC LIMIT 1", (art.typ, eid)
    ).fetchone()


def _zeile(con: sqlite3.Connection, art: Art, eid: int) -> sqlite3.Row:
    r = con.execute(f"SELECT * FROM {art.tabelle} WHERE id = ? AND geloescht IS NULL", (eid,)).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail=f"{art.einzahl} gibt es nicht (mehr).")
    return r


def _einzeln(con: sqlite3.Connection, art: Art, eid: int) -> dict:
    return _eintrag(art, _zeile(con, art, eid), _letzter_log(con, art, eid), heute())


def _zustaendig_pruefen(con: sqlite3.Connection, pid: str) -> None:
    if pid not in {p["id"] for p in personen(con)}:
        raise HTTPException(status_code=422, detail="Zuständig muss Jan oder Julia sein.")


def _werte(art: Art, daten: _Basis) -> dict:
    werte = {"name": daten.name, art.ort_spalte: daten.ort, "intervall_tage": daten.intervall_tage, "hinweis": daten.hinweis}
    if isinstance(daten, AufgabeEingabe):
        werte["zustaendig"] = daten.zustaendig
    return werte


# ---------- Routen je Art ----------

def _routen(art: Art, Eingabe: type[_Basis]) -> None:
    p = f"/{art.pfad}"

    @router.get(p, name=f"{art.pfad}_liste")
    def liste(con: sqlite3.Connection = Depends(db)) -> list[dict]:
        tag = heute()
        logs = _letzte_logs(con, art)
        zeilen = con.execute(f"SELECT * FROM {art.tabelle} WHERE geloescht IS NULL ORDER BY id")
        return [_eintrag(art, r, logs.get(r["id"]), tag) for r in zeilen]

    @router.post(p, status_code=201, name=f"{art.pfad}_anlegen")
    def anlegen(daten: Eingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:  # type: ignore[valid-type]
        if isinstance(daten, AufgabeEingabe):
            _zustaendig_pruefen(con, daten.zustaendig)
        werte = _werte(art, daten) | {"angelegt": heute().isoformat()}
        spalten = ", ".join(werte)
        platz = ", ".join("?" for _ in werte)
        cur = con.execute(f"INSERT INTO {art.tabelle} ({spalten}) VALUES ({platz})", tuple(werte.values()))
        con.commit()
        return _einzeln(con, art, cur.lastrowid)

    @router.put(p + "/{eid}", name=f"{art.pfad}_aendern")
    def aendern(eid: int, daten: Eingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:  # type: ignore[valid-type]
        _zeile(con, art, eid)
        if isinstance(daten, AufgabeEingabe):
            _zustaendig_pruefen(con, daten.zustaendig)
        werte = _werte(art, daten)
        setzen = ", ".join(f"{k} = ?" for k in werte)
        con.execute(f"UPDATE {art.tabelle} SET {setzen} WHERE id = ?", (*werte.values(), eid))
        con.commit()
        return _einzeln(con, art, eid)

    @router.delete(p + "/{eid}", status_code=204, name=f"{art.pfad}_loeschen")
    def loeschen(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> Response:
        _zeile(con, art, eid)
        con.execute(f"UPDATE {art.tabelle} SET geloescht = ? WHERE id = ?", (jetzt().isoformat(timespec="seconds"), eid))
        con.commit()
        return Response(status_code=204)

    @router.post(p + "/{eid}/erledigt", name=f"{art.pfad}_erledigt")
    def erledigt(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
        r = _zeile(con, art, eid)
        tag = heute()
        eintrag = _eintrag(art, r, _letzter_log(con, art, eid), tag)
        if eintrag["erledigt_heute"]:
            return eintrag  # zweimal abhaken am selben Tag zählt einmal
        con.execute(
            "INSERT INTO haushalt_log (typ, ref_id, person, datum, zeitpunkt, vorher) VALUES (?, ?, ?, ?, ?, ?)",
            (art.typ, eid, person["id"], tag.isoformat(), jetzt().isoformat(timespec="seconds"), r["zuletzt"]),
        )
        con.execute(f"UPDATE {art.tabelle} SET zuletzt = ? WHERE id = ?", (tag.isoformat(), eid))
        con.commit()
        ereignisse.senden("haushalt.erledigt", {"typ": art.typ, "id": eid, "name": r["name"], "person": person["id"]})
        return _einzeln(con, art, eid)

    @router.delete(p + "/{eid}/erledigt", name=f"{art.pfad}_zuruecknehmen")
    def zuruecknehmen(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
        _zeile(con, art, eid)
        log = _letzter_log(con, art, eid)
        if log is None or log["datum"] != heute().isoformat():
            raise HTTPException(status_code=409, detail="Heute wurde das noch nicht abgehakt, es gibt nichts zurückzunehmen.")
        con.execute(f"UPDATE {art.tabelle} SET zuletzt = ? WHERE id = ?", (log["vorher"], eid))
        con.execute("DELETE FROM haushalt_log WHERE id = ?", (log["id"],))
        con.commit()
        return _einzeln(con, art, eid)

    @router.get(p + "/{eid}/verlauf", name=f"{art.pfad}_verlauf")
    def verlauf(eid: int, con: sqlite3.Connection = Depends(db)) -> list[dict]:
        _zeile(con, art, eid)
        zeilen = con.execute(
            "SELECT person, datum, zeitpunkt FROM haushalt_log WHERE typ = ? AND ref_id = ? ORDER BY id DESC LIMIT 10",
            (art.typ, eid),
        )
        return [dict(r) for r in zeilen]


_routen(ARTEN["aufgaben"], AufgabeEingabe)
_routen(ARTEN["pflanzen"], PflanzeEingabe)


# ---------- Dienste für andere Module ----------

@anbieten("verteilung.beitraege")
def beitraege(con: sqlite3.Connection, von: date, bis: date) -> list[dict]:
    """Wer hat im Zeitraum Aufgaben erledigt und Pflanzen gegossen.

    ``uebernommen`` zählt Aufgaben, die eigentlich der anderen Person gehören (auch gelöschte Aufgaben zählen mit).
    """
    werte = (von.isoformat(), bis.isoformat())
    aufgaben = con.execute(
        "SELECT l.person, COUNT(*) AS n, SUM(CASE WHEN a.zustaendig IS NOT NULL AND a.zustaendig <> l.person THEN 1 ELSE 0 END) AS fremd"
        " FROM haushalt_log l LEFT JOIN haushalt_aufgabe a ON a.id = l.ref_id"
        " WHERE l.typ = 'aufgabe' AND l.datum BETWEEN ? AND ? GROUP BY l.person",
        werte,
    )
    pflanzen = con.execute(
        "SELECT person, COUNT(*) AS n FROM haushalt_log WHERE typ = 'pflanze' AND datum BETWEEN ? AND ? GROUP BY person", werte
    )
    return [
        {"bereich": "Aufgaben", "icon": "broom", "person": r["person"], "anzahl": r["n"], "uebernommen": r["fremd"] or 0}
        for r in aufgaben
    ] + [{"bereich": "Pflanzen gegossen", "icon": "droplet", "person": r["person"], "anzahl": r["n"]} for r in pflanzen]
