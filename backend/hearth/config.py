"""Einstellungen aus Umgebungsvariablen.

Alle Pfade sind so voreingestellt, dass ``uvicorn hearth.app:app`` direkt aus ``backend/``
heraus läuft (lokale Entwicklung). Im Container setzt das Containerfile sie auf /data, /app/…

Geheimnisse (z. B. iCal-Adressen ab Phase 4) kommen nie in Dateien im Repo, sondern nur in
``/opt/hearth/hearth.env`` auf dem Pi.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent  # .../hearth/backend
_PROJEKT = _BACKEND.parent  # .../hearth


@dataclass(frozen=True)
class Einstellungen:
    daten_dir: Path
    module_dir: Path
    static_dir: Path
    zeitzone: str
    # Ordner der nächtlichen Sicherungen (None = <daten_dir>/sicherung); auf dem Pi /opt/hearth/sicherung
    sicherung_dir: Path | None = None

    @property
    def db_pfad(self) -> Path:
        return self.daten_dir / "hearth.db"

    @property
    def sicherung_pfad(self) -> Path:
        return self.sicherung_dir or self.daten_dir / "sicherung"


def laden() -> Einstellungen:
    env = os.environ.get
    sicherung = env("HEARTH_SICHERUNG_DIR")
    return Einstellungen(
        daten_dir=Path(env("HEARTH_DATA_DIR", str(_PROJEKT / "daten"))),
        module_dir=Path(env("HEARTH_MODULES_DIR", str(_PROJEKT / "modules"))),
        static_dir=Path(env("HEARTH_STATIC_DIR", str(_PROJEKT / "frontend" / "build"))),
        zeitzone=env("HEARTH_TZ", "Europe/Berlin"),
        sicherung_dir=Path(sicherung) if sicherung else None,
    )
