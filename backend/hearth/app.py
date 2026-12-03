"""FastAPI-Anwendung: Kern + Module + ausgeliefertes Frontend.

Start lokal (aus ``backend/``)::

    uvicorn --factory hearth.app:create_app --port 8091 --reload
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from . import VERSION, config, db, kern, sicherung
from .kern.api import router as kern_router
from .registry import Modul, module_finden

log = logging.getLogger("hearth")


def _aktiv_pruefen(modul: Modul):
    def pruefen(request: Request) -> None:
        with closing(db.verbinden(request.app.state.einstellungen.db_pfad)) as con:
            if not kern.modul_aktiv(con, modul.id, modul.standard_aktiv):
                raise HTTPException(status_code=404, detail=f"Modul '{modul.name}' ist ausgeschaltet.")

    return pruefen


def _datenbank_vorbereiten(einst: config.Einstellungen, module: list[Modul]) -> None:
    with closing(db.verbinden(einst.db_pfad)) as con:
        neu = db.migrieren(con, "kern", kern.MIGRATIONEN)  # Fehler im Kern: Start abbrechen
        if neu:
            log.info("Kern: Migrationen %s angewendet", ", ".join(neu))
        for m in module:
            if m.fehler or not m.migrations_ordner:
                continue
            try:
                neu = db.migrieren(con, m.id, m.migrations_ordner)
                if neu:
                    log.info("Modul %s: Migrationen %s angewendet", m.id, ", ".join(neu))
            except Exception as e:  # noqa: BLE001 – Modul fällt aus, App läuft weiter
                log.error("Modul %s: %s", m.id, e)
                m.fehler = str(e)


def _frontend_einhaengen(app: FastAPI, static_dir: Path) -> None:
    wurzel = static_dir.resolve()
    index = wurzel / "index.html"

    @app.get("/{pfad:path}", include_in_schema=False)
    def frontend(pfad: str):
        if pfad == "api" or pfad.startswith("api/"):
            return JSONResponse({"detail": "Nicht gefunden"}, status_code=404)
        if not index.is_file():
            return HTMLResponse(
                "<!doctype html><meta charset=utf-8><title>Hearth</title>"
                "<p>Hearth-Backend läuft, aber das Frontend ist nicht gebaut "
                f"(erwartet in <code>{wurzel}</code>). API-Doku: <a href=/api/docs>/api/docs</a></p>",
                status_code=503,
            )
        if pfad:
            datei = (wurzel / pfad).resolve()
            if datei.is_relative_to(wurzel) and datei.is_file():
                lang = pfad.startswith("_app/immutable/")
                cache = "public, max-age=31536000, immutable" if lang else "no-cache"
                return FileResponse(datei, headers={"Cache-Control": cache})
        # Alle übrigen Pfade sind Seiten der App (SPA): index.html, nie zwischenspeichern
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def create_app(einst: config.Einstellungen | None = None) -> FastAPI:
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    einst = einst or config.laden()
    kern.zeitzone_setzen(einst.zeitzone)
    module = module_finden(einst.module_dir)
    _datenbank_vorbereiten(einst, module)

    planer = sicherung.Planer(einst.db_pfad, einst.sicherung_pfad)

    @asynccontextmanager
    async def lebenszeit(_app: FastAPI):
        # Nächtliche Sicherung nur im laufenden Server (nicht in Tests ohne Lebenszeit)
        planer.starten()
        try:
            yield
        finally:
            planer.stoppen()

    app = FastAPI(
        title="Hearth",
        version=VERSION,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lebenszeit,
    )
    app.state.einstellungen = einst
    app.state.module = module

    app.include_router(kern_router)
    for m in module:
        if m.fehler or m.router is None:
            continue
        try:
            app.include_router(
                m.router, prefix=f"/api/{m.id}", tags=[m.name], dependencies=[Depends(_aktiv_pruefen(m))]
            )
        except Exception as e:  # noqa: BLE001
            log.exception("Modul %s: Router lässt sich nicht einhängen", m.id)
            m.fehler = f"Router: {e}"

    ok = [m.id for m in module if not m.fehler]
    kaputt = [m.id for m in module if m.fehler]
    log.info("Hearth %s: Module %s%s", VERSION, ", ".join(ok) or "–", f" (Fehler: {', '.join(kaputt)})" if kaputt else "")

    _frontend_einhaengen(app, einst.static_dir)
    return app
