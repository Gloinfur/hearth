"""Modul-Registry: findet Module über ihre ``module.json`` und lädt deren Backend.

Vertrag eines Moduls (Ordner ``modules/<id>/``)::

    module.json                  Pflicht. id, name, icon, position, version, aktiv, stand, beschreibung, widget,
                                 widget_position, wand_position
    backend/__init__.py          optional. Stellt ``router`` bereit (FastAPI APIRouter, Pfade relativ)
    backend/migrations/*.sql     optional. NNN_name.sql, nur Tabellen mit Präfix ``<id>_``
    frontend/index.js            optional. Seite, Widget und Kennzahlen fürs Frontend (siehe modules/README.md)

Ein Modul, das beim Laden scheitert, wird mit ``fehler`` markiert und nicht eingehängt.
Die übrigen Module und der Kern laufen weiter.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .db import MODUL_ID

log = logging.getLogger("hearth.registry")

# IDs, die mit Routen des Kerns oder des Frontends kollidieren würden
RESERVIERT = {"kern", "api", "mehr", "heute", "app", "static", "wand"}
STAENDE = {"bereit", "geplant"}


@dataclass
class Modul:
    id: str
    name: str
    icon: str = "dots"
    position: int = 100
    version: str = "0.0.0"
    standard_aktiv: bool = True
    stand: str = "bereit"
    beschreibung: str = ""
    widget: bool = False
    widget_position: int | None = None  # Reihenfolge auf „Heute“ (None = wie position)
    wand_position: int | None = None  # Reihenfolge auf dem Wandtablet (None = wie widget_position)
    ordner: Path | None = None
    router: Any = None
    fehler: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def migrations_ordner(self) -> Path | None:
        return self.ordner / "backend" / "migrations" if self.ordner else None

    def als_dict(self, aktiv: bool) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon,
            "position": self.position,
            "version": self.version,
            "stand": self.stand,
            "beschreibung": self.beschreibung,
            "widget": self.widget,
            "widget_position": self.position if self.widget_position is None else self.widget_position,
            "wand_position": self.wand_position if self.wand_position is not None else (self.position if self.widget_position is None else self.widget_position),
            "aktiv": aktiv and self.fehler is None,
            "eingeschaltet": aktiv,
            "fehler": self.fehler,
        }


def _manifest_lesen(ordner: Path) -> Modul:
    daten = json.loads((ordner / "module.json").read_text(encoding="utf-8"))
    mid = daten.get("id")
    if not isinstance(mid, str) or not MODUL_ID.match(mid):
        raise ValueError(f"ungültige id {mid!r} (nur a–z und 0–9, beginnt mit Buchstabe)")
    if mid != ordner.name:
        raise ValueError(f"id '{mid}' passt nicht zum Ordnernamen '{ordner.name}'")
    if mid in RESERVIERT:
        raise ValueError(f"id '{mid}' ist reserviert")
    if not isinstance(daten.get("name"), str) or not daten["name"].strip():
        raise ValueError("name fehlt")
    stand = daten.get("stand", "bereit")
    if stand not in STAENDE:
        raise ValueError(f"stand muss eins von {sorted(STAENDE)} sein")
    bekannt = {"id", "name", "icon", "position", "version", "aktiv", "stand", "beschreibung", "widget", "widget_position", "wand_position"}
    return Modul(
        id=mid,
        name=daten["name"].strip(),
        icon=str(daten.get("icon", "dots")),
        position=int(daten.get("position", 100)),
        version=str(daten.get("version", "0.0.0")),
        standard_aktiv=bool(daten.get("aktiv", True)),
        stand=stand,
        beschreibung=str(daten.get("beschreibung", "")),
        widget=bool(daten.get("widget", False)),
        widget_position=int(daten["widget_position"]) if "widget_position" in daten else None,
        wand_position=int(daten["wand_position"]) if "wand_position" in daten else None,
        ordner=ordner,
        extra={k: v for k, v in daten.items() if k not in bekannt},
    )


def _backend_laden(modul: Modul) -> None:
    init = modul.ordner / "backend" / "__init__.py"
    if not init.is_file():
        return
    name = f"hearth_modul_{modul.id}"
    spec = importlib.util.spec_from_file_location(name, init, submodule_search_locations=[str(init.parent)])
    if spec is None or spec.loader is None:
        raise ImportError(f"{init} lässt sich nicht laden")
    py = importlib.util.module_from_spec(spec)
    sys.modules[name] = py
    try:
        spec.loader.exec_module(py)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    modul.router = getattr(py, "router", None)


def module_finden(wurzel: Path) -> list[Modul]:
    """Liest alle ``modules/*/module.json``. Fehlerhafte Module kommen mit ``fehler`` zurück."""
    gefunden: list[Modul] = []
    if not wurzel.is_dir():
        log.warning("Modulordner %s fehlt, es laufen nur Kernfunktionen", wurzel)
        return gefunden
    ids: set[str] = set()
    for ordner in sorted(p for p in wurzel.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))):
        if not (ordner / "module.json").is_file():
            continue
        try:
            modul = _manifest_lesen(ordner)
        except Exception as e:  # noqa: BLE001 – ein kaputtes Modul darf den Rest nicht stoppen
            log.error("Modul %s: module.json fehlerhaft: %s", ordner.name, e)
            gefunden.append(Modul(id=ordner.name, name=ordner.name, ordner=ordner, fehler=f"module.json: {e}"))
            continue
        if modul.id in ids:
            modul.fehler = "doppelte id"
        ids.add(modul.id)
        if modul.fehler is None:
            try:
                _backend_laden(modul)
            except Exception as e:  # noqa: BLE001
                log.exception("Modul %s: Backend lässt sich nicht laden", modul.id)
                modul.fehler = f"Backend: {type(e).__name__}: {e}"
        gefunden.append(modul)
    gefunden.sort(key=lambda m: (m.position, m.id))
    return gefunden
