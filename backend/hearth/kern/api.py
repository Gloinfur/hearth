"""HTTP-Schnittstelle des Kerns: /api/kern/…"""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .. import VERSION, kern
from ..modul_api import db, ich_optional

router = APIRouter(prefix="/api/kern", tags=["Kern"])


class ModulSchalter(BaseModel):
    aktiv: bool


def _module(request: Request, con: sqlite3.Connection) -> list[dict]:
    return [m.als_dict(kern.modul_aktiv(con, m.id, m.standard_aktiv)) for m in request.app.state.module]


@router.get("/status")
def status(request: Request, con: sqlite3.Connection = Depends(db)) -> dict:
    module = _module(request, con)
    return {
        "app": "Hearth",
        "version": VERSION,
        "zeit": kern.jetzt().isoformat(timespec="seconds"),
        "module": len(module),
        "module_mit_fehler": [m["id"] for m in module if m["fehler"]],
    }


@router.get("/personen")
def personen(con: sqlite3.Connection = Depends(db)) -> list[dict]:
    """Wählbare Profile für „Wer bist du?“."""
    return kern.personen(con)


@router.get("/module")
def module(request: Request, con: sqlite3.Connection = Depends(db)) -> list[dict]:
    """Alle Module mit Navigationsdaten, sortiert nach Position."""
    return _module(request, con)


@router.put("/module/{modul_id}")
def modul_schalten(
    modul_id: str,
    schalter: ModulSchalter,
    request: Request,
    con: sqlite3.Connection = Depends(db),
    person: dict | None = Depends(ich_optional),
) -> dict:
    modul = next((m for m in request.app.state.module if m.id == modul_id), None)
    if modul is None:
        raise HTTPException(status_code=404, detail=f"Modul '{modul_id}' gibt es nicht.")
    kern.einstellung_setzen(con, f"modul.{modul_id}.aktiv", "1" if schalter.aktiv else "0", person["id"] if person else None)
    return modul.als_dict(schalter.aktiv)
