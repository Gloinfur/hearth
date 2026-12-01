"""SQLite-Zugriff und Migrationen je Modul.

Regeln (siehe PROJEKTSTAND.md, Abschnitt 2.3):
- Jedes Modul hat eigene Migrationen: ``<modul>/backend/migrations/NNN_name.sql``.
- Tabellen eines Moduls beginnen mit ``<modul>_``. Das wird hier beim Migrieren geprüft,
  damit ein Modul nicht versehentlich Tabellen anderer Module anlegt oder ändert.
- Angewendete Migrationen stehen in ``kern_migrationen`` (modul, version).
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

MODUL_ID = re.compile(r"^[a-z][a-z0-9]{1,30}$")
_DATEINAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")
# Anweisungen, die eine Tabelle/View/einen Trigger anlegen, ändern, löschen oder beschreiben
_N = r"[\"`\[]?(\w+)"
_ZIELE = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bCREATE\s+(?:TEMP(?:ORARY)?\s+)?(?:TABLE|VIEW|TRIGGER)(?:\s+IF\s+NOT\s+EXISTS)?\s+" + _N,
        r"\bALTER\s+TABLE\s+" + _N,
        r"\bDROP\s+(?:TABLE|VIEW|TRIGGER)(?:\s+IF\s+EXISTS)?\s+" + _N,
        r"\bINSERT\s+(?:OR\s+\w+\s+)?INTO\s+" + _N,
        r"\bREPLACE\s+INTO\s+" + _N,
        r"\bUPDATE(?:\s+OR\s+\w+)?\s+" + _N + r"[\"`\]]?\s+SET\b",
        r"\bDELETE\s+FROM\s+" + _N,
    )
]


class MigrationsFehler(RuntimeError):
    pass


def verbinden(pfad: Path | str) -> sqlite3.Connection:
    """Neue Verbindung mit den Hearth-Standards (WAL, Fremdschlüssel, Row-Zugriff per Name)."""
    if str(pfad) != ":memory:":
        Path(pfad).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(pfad), timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    if str(pfad) != ":memory:":
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA synchronous = NORMAL")
    return con


def _grundtabelle(con: sqlite3.Connection) -> None:
    con.execute(
        "CREATE TABLE IF NOT EXISTS kern_migrationen ("
        " modul TEXT NOT NULL, version TEXT NOT NULL, datei TEXT NOT NULL, angewendet TEXT NOT NULL,"
        " PRIMARY KEY (modul, version))"
    )
    con.commit()


def _ohne_kommentare(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", " ", sql)


def pruefe_praefix(modul: str, sql: str) -> None:
    """Wirft MigrationsFehler, wenn das SQL Tabellen außerhalb von ``<modul>_…`` anfasst."""
    praefix = f"{modul}_"
    sauber = _ohne_kommentare(sql)
    for name in (n for muster in _ZIELE for n in muster.findall(sauber)):
        if not name.lower().startswith(praefix):
            raise MigrationsFehler(
                f"Modul '{modul}' darf nur Tabellen mit Präfix '{praefix}' anlegen oder ändern, nicht '{name}'."
            )


def migrationen_finden(ordner: Path) -> list[tuple[str, Path]]:
    if not ordner.is_dir():
        return []
    gefunden = []
    for datei in sorted(ordner.iterdir()):
        if datei.suffix != ".sql":
            continue
        m = _DATEINAME.match(datei.name)
        if not m:
            raise MigrationsFehler(f"Ungültiger Migrationsname: {datei.name} (erwartet NNN_name.sql)")
        gefunden.append((m.group(1), datei))
    versionen = [v for v, _ in gefunden]
    if len(set(versionen)) != len(versionen):
        raise MigrationsFehler(f"Doppelte Migrationsnummer in {ordner}")
    return gefunden


def migrieren(con: sqlite3.Connection, modul: str, ordner: Path) -> list[str]:
    """Wendet alle noch fehlenden Migrationen eines Moduls an. Gibt die neuen Versionen zurück.

    Jede Datei läuft in einer eigenen Transaktion: entweder ganz oder gar nicht.
    """
    if not MODUL_ID.match(modul):
        raise MigrationsFehler(f"Ungültige Modul-ID: {modul!r}")
    _grundtabelle(con)
    erledigt = {
        r["version"] for r in con.execute("SELECT version FROM kern_migrationen WHERE modul = ?", (modul,))
    }
    neu = []
    for version, datei in migrationen_finden(ordner):
        if version in erledigt:
            continue
        sql = datei.read_text(encoding="utf-8")
        pruefe_praefix(modul, sql)
        jetzt = datetime.now(timezone.utc).isoformat(timespec="seconds")
        # Werte sind oben per Regex geprüft, daher hier als Literal zulässig
        skript = (
            f"BEGIN;\n{sql}\n;\n"
            f"INSERT INTO kern_migrationen (modul, version, datei, angewendet) "
            f"VALUES ('{modul}', '{version}', '{datei.name}', '{jetzt}');\nCOMMIT;"
        )
        try:
            con.executescript(skript)
        except sqlite3.Error as e:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise MigrationsFehler(f"Migration {modul}/{datei.name} fehlgeschlagen: {e}") from e
        neu.append(version)
    return neu
