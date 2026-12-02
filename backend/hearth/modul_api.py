"""Die einzige Schnittstelle, über die Module den Kern benutzen.

Beispiel für ``modules/<id>/backend/__init__.py``::

    from fastapi import APIRouter, Depends
    from hearth.modul_api import db, ich, heute

    router = APIRouter()

    @router.get("/liste")
    def liste(con=Depends(db)):
        return [dict(r) for r in con.execute("SELECT * FROM meinmodul_eintrag")]

Der Router wird unter ``/api/<id>/`` eingehängt. Ist das Modul ausgeschaltet, antwortet
jede Route mit 404, ohne dass das Modul selbst etwas prüfen muss.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterator

from fastapi import Depends, Header, HTTPException, Request

from . import kern
from .db import verbinden
from .kern import ereignisse, heute, jetzt, zeitzone  # noqa: F401 – Weitergabe an Module

__all__ = [
    "db", "db_pfad", "verbinden", "ich", "ich_optional", "person", "personen", "ereignisse", "heute", "jetzt", "zeitzone",
]


def db_pfad(request: Request) -> Path:
    """FastAPI-Abhängigkeit: Pfad der Datenbank.

    Für Arbeit außerhalb der Anfrage (z. B. ein Abruf im Hintergrund-Thread), die sich mit
    ``verbinden(pfad)`` eine eigene Verbindung öffnet und sie selbst wieder schließt.
    """
    return request.app.state.einstellungen.db_pfad


def db(request: Request) -> Iterator[sqlite3.Connection]:
    """FastAPI-Abhängigkeit: eine Datenbankverbindung pro Anfrage."""
    con = verbinden(request.app.state.einstellungen.db_pfad)
    try:
        yield con
    finally:
        con.close()


def ich_optional(
    x_hearth_person: str | None = Header(default=None), con: sqlite3.Connection = Depends(db)
) -> dict | None:
    """Das gewählte Profil des Geräts (Header ``X-Hearth-Person``), falls gesetzt."""
    return kern.person(con, x_hearth_person)


def ich(person: dict | None = Depends(ich_optional)) -> dict:
    """Wie ``ich_optional``, aber Pflicht. Für alles, was „erledigt von“ speichert."""
    if person is None or person["rolle"] != "nutzer":
        raise HTTPException(status_code=400, detail="Kein gültiges Profil gewählt (Header X-Hearth-Person).")
    return person


def person(con: sqlite3.Connection, pid: str | None) -> dict | None:
    return kern.person(con, pid)


def personen(con: sqlite3.Connection, nur_nutzer: bool = True) -> list[dict]:
    return kern.personen(con, nur_nutzer)
