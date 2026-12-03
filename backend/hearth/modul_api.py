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

import logging
import sqlite3
from pathlib import Path
from typing import Any, Callable, Iterator

from fastapi import Depends, Header, HTTPException, Request

from . import kern
from .db import verbinden
from .kern import ereignisse, heute, jetzt, zeitzone  # noqa: F401 – Weitergabe an Module

__all__ = [
    "db", "db_pfad", "verbinden", "ich", "ich_optional", "person", "personen", "ereignisse", "heute", "jetzt", "zeitzone",
    "anbieten", "dienste", "Dienstzugang",
]

log = logging.getLogger("hearth.dienste")


def anbieten(name: str) -> Callable[[Callable], Callable]:
    """Dekorator: bietet eine Funktion anderen Modulen an.

    ::

        @anbieten("einkauf.zutaten")
        def geplante_zutaten(con, von: date, bis: date) -> list[dict]: ...

    Die Funktion bekommt die Datenbankverbindung der Anfrage als erstes Argument.
    Was ein Dienst liefern soll, beschreibt das fragende Modul (siehe modules/README.md).
    """

    def eintragen(fn: Callable) -> Callable:
        return kern.dienste.anbieten(name, fn)

    return eintragen


class Dienstzugang:
    """Fragt die Dienste anderer Module ab. Ausgeschaltete oder kaputte Module antworten nicht,
    ein Fehler eines Anbieters wird geloggt und übersprungen."""

    def __init__(self, con: sqlite3.Connection, module: dict[str, Any]) -> None:
        self.con = con
        self._module = module

    def _bereit(self, mid: str) -> bool:
        m = self._module.get(mid)
        return m is not None and m.fehler is None and kern.modul_aktiv(self.con, mid, m.standard_aktiv)

    def alle(self, name: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Antworten aller bereiten Anbieter: ``{modul_id: ergebnis}``."""
        antworten: dict[str, Any] = {}
        for mid, fn in sorted(kern.dienste.anbieter(name).items()):
            if not self._bereit(mid):
                continue
            try:
                antworten[mid] = fn(self.con, *args, **kwargs)
            except Exception:  # noqa: BLE001 – ein Anbieter darf den Fragenden nicht stoppen
                log.exception("Dienst %s von Modul %s fehlgeschlagen", name, mid)
        return antworten

    def gibt_es(self, name: str) -> bool:
        return any(self._bereit(mid) for mid in kern.dienste.anbieter(name))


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


def dienste(request: Request, con: sqlite3.Connection = Depends(db)) -> Dienstzugang:
    """FastAPI-Abhängigkeit: Zugang zu den Diensten anderer Module (gleiche Verbindung wie ``db``)."""
    return Dienstzugang(con, {m.id: m for m in request.app.state.module})
