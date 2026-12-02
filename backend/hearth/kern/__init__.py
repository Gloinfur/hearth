"""Kern-Funktionen ohne Web-Framework: Personen, Einstellungen, Ereignisse, Zeit.

Module nutzen diese Funktionen über ``hearth.modul_api``, nie über Tabellen des Kerns direkt.
"""

from __future__ import annotations

import logging
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

MIGRATIONEN = Path(__file__).parent / "migrations"
log = logging.getLogger("hearth.kern")

_zone = ZoneInfo("Europe/Berlin")


def zeitzone_setzen(name: str) -> None:
    global _zone
    _zone = ZoneInfo(name)


def zeitzone() -> ZoneInfo:
    """Zeitzone der Familie (HEARTH_TZ, Standard Europe/Berlin)."""
    return _zone


def jetzt() -> datetime:
    """Aktuelle Zeit in der Zeitzone der Familie (Standard Europe/Berlin)."""
    return datetime.now(timezone.utc).astimezone(_zone)


def heute() -> date:
    return jetzt().date()


# ---------- Personen ----------

def personen(con: sqlite3.Connection, nur_nutzer: bool = True) -> list[dict]:
    sql = "SELECT id, name, kuerzel, farbe, rolle FROM kern_personen"
    if nur_nutzer:
        sql += " WHERE rolle = 'nutzer'"
    sql += " ORDER BY reihenfolge, name"
    return [dict(r) for r in con.execute(sql)]


def person(con: sqlite3.Connection, pid: str | None) -> dict | None:
    if not pid:
        return None
    r = con.execute("SELECT id, name, kuerzel, farbe, rolle FROM kern_personen WHERE id = ?", (pid,)).fetchone()
    return dict(r) if r else None


# ---------- Einstellungen ----------

def einstellung(con: sqlite3.Connection, schluessel: str, standard: str | None = None) -> str | None:
    r = con.execute("SELECT wert FROM kern_einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
    return r["wert"] if r else standard


def einstellung_setzen(con: sqlite3.Connection, schluessel: str, wert: str, von: str | None = None) -> None:
    con.execute(
        "INSERT INTO kern_einstellungen (schluessel, wert, geaendert, von) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert, geaendert = excluded.geaendert, von = excluded.von",
        (schluessel, wert, jetzt().isoformat(timespec="seconds"), von),
    )
    con.commit()


def modul_aktiv(con: sqlite3.Connection, modul_id: str, standard: bool) -> bool:
    wert = einstellung(con, f"modul.{modul_id}.aktiv")
    return standard if wert is None else wert == "1"


# ---------- Ereignisse zwischen Modulen ----------

class Ereignisse:
    """Einfacher, synchroner Ereignis-Bus im Prozess.

    Beispiel: Modul haushalt sendet ``haushalt.erledigt``, ein späteres Modul hört zu,
    ohne dass sich die beiden kennen. Fehler eines Empfängers werden geloggt und stoppen nichts.
    """

    def __init__(self) -> None:
        self._empfaenger: dict[str, list[Callable[[dict], None]]] = defaultdict(list)

    def abonnieren(self, name: str, fn: Callable[[dict], None]) -> None:
        self._empfaenger[name].append(fn)

    def senden(self, name: str, daten: dict | None = None) -> None:
        for fn in list(self._empfaenger.get(name, [])):
            try:
                fn(dict(daten or {}))
            except Exception:  # noqa: BLE001
                log.exception("Empfänger für Ereignis %s fehlgeschlagen", name)


ereignisse = Ereignisse()
