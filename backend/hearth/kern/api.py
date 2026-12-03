"""HTTP-Schnittstelle des Kerns: /api/kern/…"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import VERSION, kern, sicherung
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


# ---------- Datensicherung (siehe hearth/sicherung.py) ----------

def _sicherung_ordner(request: Request) -> Path:
    return request.app.state.einstellungen.sicherung_pfad


@router.get("/sicherungen")
def sicherungen(request: Request, con: sqlite3.Connection = Depends(db)) -> dict:
    """Vorhandene Sicherungen (neueste zuerst), letzter Fehler und wann zuletzt eine heruntergeladen wurde."""
    fehler = kern.einstellung(con, sicherung.FEHLER)
    zeit, _, text = fehler.partition("|") if fehler else (None, None, None)
    return {
        "sicherungen": sicherung.liste(_sicherung_ordner(request)),
        "fehler": {"zeit": zeit, "text": text} if fehler else None,
        "heruntergeladen": kern.einstellung(con, sicherung.HERUNTERGELADEN),
        "stunde": sicherung.STUNDE,
        "tage": sicherung.TAGE,
        "monate": sicherung.MONATE,
    }


@router.post("/sicherungen")
def jetzt_sichern(request: Request) -> dict:
    """Sichert sofort (ersetzt die Sicherung von heute)."""
    einst = request.app.state.einstellungen
    try:
        return sicherung.sichern_mit_status(einst.db_pfad, einst.sicherung_pfad)
    except sicherung.SicherungsFehler as e:
        raise HTTPException(status_code=500, detail=f"Sicherung fehlgeschlagen: {e}") from e


@router.get("/sicherungen/{name}")
def sicherung_laden(name: str, request: Request, con: sqlite3.Connection = Depends(db)) -> FileResponse:
    """Lädt eine Sicherung herunter; ``neueste`` = die jüngste. Merkt sich den Zeitpunkt (Hinweis unter „Mehr“)."""
    datei = sicherung.datei(_sicherung_ordner(request), name)
    if datei is None:
        raise HTTPException(status_code=404, detail="Diese Sicherung gibt es nicht.")
    kern.einstellung_setzen(con, sicherung.HERUNTERGELADEN, kern.jetzt().isoformat(timespec="seconds"))
    return FileResponse(datei, media_type="application/gzip", filename=datei.name, headers={"Cache-Control": "no-store"})
