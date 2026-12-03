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


# ---------- Dienste: Abfragen zwischen Modulen ----------

_MODUL_PRAEFIX = "hearth_modul_"


def _modul_von(fn: Callable) -> str:
    """Modul-id aus dem Python-Modulnamen (die Registry lädt Module als ``hearth_modul_<id>``)."""
    name = getattr(fn, "__module__", "") or ""
    if not name.startswith(_MODUL_PRAEFIX):
        # Außerhalb der Registry geladen (z. B. ein Test lädt eine Datei direkt): kein Modul fragt danach
        return f"?{name}"
    return name[len(_MODUL_PRAEFIX):].split(".")[0]


class Dienste:
    """Funktionen, die ein Modul anderen anbietet, ohne dass sie sich kennen.

    Ergänzt die Ereignisse (Schieben) um Abfragen (Holen): Modul essen bietet z. B.
    ``einkauf.zutaten`` an, Modul einkauf fragt alle Anbieter. Ein Anbieter bekommt immer die
    Datenbankverbindung der Anfrage als erstes Argument. Angefragt wird über
    ``hearth.modul_api.dienste`` (nur eingeschaltete, fehlerfreie Module antworten).
    """

    def __init__(self) -> None:
        self._anbieter: dict[str, dict[str, Callable]] = defaultdict(dict)

    def anbieten(self, name: str, fn: Callable, modul: str | None = None) -> Callable:
        # Je Modul und Name ein Anbieter: lädt die Registry ein Modul neu (Tests), ersetzt er den alten
        self._anbieter[name][modul or _modul_von(fn)] = fn
        return fn

    def anbieter(self, name: str) -> dict[str, Callable]:
        return dict(self._anbieter.get(name, {}))


dienste = Dienste()
