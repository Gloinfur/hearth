"""Datensicherung der ganzen Datenbank (Kern und alle Module).

- **Wie:** SQLite-Online-Backup (konsistent, auch während die App schreibt), Prüfung der Kopie mit
  ``integrity_check``, dann gepackt: ``<ordner>/hearth-JJJJ-MM-TT.db.gz``. Eine Datei je Tag,
  „Jetzt sichern“ am selben Tag ersetzt sie.
- **Wann:** jede Nacht ab 3 Uhr (Zeitzone der Familie). Ein Hintergrund-Thread schaut alle 15 Minuten nach,
  ob es die Sicherung von heute schon gibt; war der Pi um 3 Uhr aus, wird sie beim nächsten Blick nachgeholt.
- **Wie lange:** die letzten 14 Tage, dazu von jedem der letzten 12 Monate die erste Sicherung.
- **Wohin:** ``HEARTH_SICHERUNG_DIR`` (auf dem Pi ``/opt/hearth/sicherung``). Das liegt auf derselben SD-Karte,
  deshalb holt man sich die neueste Sicherung regelmäßig auf ein anderes Gerät: über „Mehr“ oder
  ``deploy/sicherung_holen.ps1`` (``GET /api/kern/sicherungen/neueste``).

Die Sicherungen vor einem Update (``deploy/pi/aktualisieren.sh``, ``hearth.db.<zeit>.vor-<version>``) liegen im
selben Ordner, haben aber andere Namen und werden hier weder gezeigt noch gelöscht.
"""

from __future__ import annotations

import gzip
import logging
import os
import re
import shutil
import sqlite3
import threading
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from . import db, kern

log = logging.getLogger("hearth.sicherung")

NAME = re.compile(r"^hearth-(\d{4}-\d{2}-\d{2})\.db\.gz$")
TAGE = 14
MONATE = 12
STUNDE = 3
PRUEFEN_ALLE_S = 15 * 60

# Zustand in kern_einstellungen (überlebt Neustarts, erscheint unter „Mehr“)
FEHLER = "sicherung.fehler"
HERUNTERGELADEN = "sicherung.heruntergeladen"

_sperre = threading.Lock()


class SicherungsFehler(RuntimeError):
    pass


def _datum(name: str) -> date | None:
    m = NAME.match(name)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def info(datei: Path) -> dict:
    st = datei.stat()
    return {
        "name": datei.name,
        "datum": _datum(datei.name).isoformat(),
        "groesse": st.st_size,
        "erstellt": datetime.fromtimestamp(st.st_mtime, kern.zeitzone()).isoformat(timespec="seconds"),
    }


def liste(ordner: Path) -> list[dict]:
    """Alle Sicherungen, neueste zuerst."""
    if not ordner.is_dir():
        return []
    dateien = [p for p in ordner.iterdir() if p.is_file() and _datum(p.name)]
    return [info(p) for p in sorted(dateien, key=lambda p: p.name, reverse=True)]


def datei(ordner: Path, name: str) -> Path | None:
    """Pfad einer Sicherung, nur für gültige Namen (kein Weg aus dem Ordner hinaus)."""
    if name == "neueste":
        alle = liste(ordner)
        return ordner / alle[0]["name"] if alle else None
    if not _datum(name):
        return None
    p = ordner / name
    return p if p.is_file() else None


def behalten(daten: list[date], heute: date) -> set[date]:
    """Welche Tage bleiben: die letzten TAGE Tage, je Monat die erste der letzten MONATE Monate, immer die neueste."""
    if not daten:
        return set()
    bleiben = {d for d in daten if 0 <= (heute - d).days < TAGE}
    erste: dict[tuple[int, int], date] = {}
    for d in sorted(daten):
        erste.setdefault((d.year, d.month), d)
    for (j, m), d in erste.items():
        if (heute.year - j) * 12 + heute.month - m < MONATE:
            bleiben.add(d)
    bleiben.add(max(daten))
    return bleiben


def aufraeumen(ordner: Path, heute: date) -> list[str]:
    """Löscht Sicherungen, die nicht mehr gebraucht werden. Gibt die gelöschten Namen zurück."""
    dateien = {_datum(p.name): p for p in ordner.iterdir() if p.is_file() and _datum(p.name)}
    bleiben = behalten(list(dateien), heute)
    weg = []
    for d, p in sorted(dateien.items()):
        if d not in bleiben:
            p.unlink(missing_ok=True)
            weg.append(p.name)
    if weg:
        log.info("Alte Sicherungen gelöscht: %s", ", ".join(weg))
    return weg


def sichern(db_pfad: Path, ordner: Path, tag: date | None = None) -> dict:
    """Sichert die Datenbank nach ``ordner/hearth-<tag>.db.gz`` und räumt alte Sicherungen auf."""
    tag = tag or kern.heute()
    if not Path(db_pfad).is_file():
        raise SicherungsFehler("Es gibt noch keine Datenbank.")
    with _sperre:
        roh = ordner / f".hearth-{tag}.db.tmp"
        gepackt = ordner / f".hearth-{tag}.db.gz.tmp"
        ziel = ordner / f"hearth-{tag}.db.gz"
        try:
            ordner.mkdir(parents=True, exist_ok=True)
            roh.unlink(missing_ok=True)
            with closing(db.verbinden(db_pfad)) as quelle, closing(sqlite3.connect(str(roh))) as kopie:
                quelle.backup(kopie)
                kopie.execute("PRAGMA journal_mode = DELETE")  # eine einzige Datei, ohne -wal
                ergebnis = kopie.execute("PRAGMA integrity_check").fetchone()[0]
                if ergebnis != "ok":
                    raise SicherungsFehler(f"Kopie ist beschädigt: {ergebnis}")
            with roh.open("rb") as ein, gzip.open(gepackt, "wb", compresslevel=6) as aus:
                shutil.copyfileobj(ein, aus)
            os.replace(gepackt, ziel)
        except sqlite3.Error as e:
            raise SicherungsFehler(f"SQLite: {e}") from e
        except OSError as e:
            raise SicherungsFehler(f"{type(e).__name__}: {e.strerror or e}") from e
        finally:
            for rest in (roh, gepackt):
                try:
                    rest.unlink(missing_ok=True)
                except OSError:
                    pass
        aufraeumen(ordner, tag)
        log.info("Sicherung %s (%d KB)", ziel.name, ziel.stat().st_size // 1024)
        return info(ziel)


def sichern_mit_status(db_pfad: Path, ordner: Path) -> dict:
    """Wie ``sichern``, merkt sich aber einen Fehler (oder löscht ihn) in den Einstellungen."""
    try:
        ergebnis = sichern(db_pfad, ordner)
    except Exception as e:
        log.error("Sicherung fehlgeschlagen: %s", e)
        with closing(db.verbinden(db_pfad)) as con:
            kern.einstellung_setzen(con, FEHLER, f"{kern.jetzt().isoformat(timespec='seconds')}|{e}")
        raise
    with closing(db.verbinden(db_pfad)) as con:
        if kern.einstellung(con, FEHLER) is not None:
            con.execute("DELETE FROM kern_einstellungen WHERE schluessel = ?", (FEHLER,))
            con.commit()
    return ergebnis


def faellig(ordner: Path, jetzt: datetime | None = None) -> bool:
    """True, wenn es ab STUNDE Uhr noch keine Sicherung von heute gibt."""
    jetzt = jetzt or kern.jetzt()
    if jetzt.hour < STUNDE:
        return False
    return not (ordner / f"hearth-{jetzt.date()}.db.gz").is_file()


class Planer:
    """Hintergrund-Thread für die nächtliche Sicherung. Ein Fehler stoppt ihn nicht, er versucht es beim nächsten Blick."""

    def __init__(self, db_pfad: Path, ordner: Path, takt_s: float = PRUEFEN_ALLE_S) -> None:
        self.db_pfad, self.ordner, self.takt_s = db_pfad, ordner, takt_s
        self._halt = threading.Event()
        self._thread: threading.Thread | None = None

    def starten(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._laufen, name="hearth-sicherung", daemon=True)
            self._thread.start()

    def stoppen(self) -> None:
        self._halt.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _laufen(self) -> None:
        # Kurz warten: direkt nach dem Start (Update) gibt es ohnehin eine frische Kopie von aktualisieren.sh
        if self._halt.wait(min(60, self.takt_s)):
            return
        while True:
            try:
                if faellig(self.ordner):
                    sichern_mit_status(self.db_pfad, self.ordner)
            except Exception:  # noqa: BLE001 – Fehler steht in den Einstellungen, nächster Versuch beim nächsten Takt
                pass
            if self._halt.wait(self.takt_s):
                return
