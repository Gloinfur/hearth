# Hearth

Familienplaner für Jan und Julia: Haushalt, Essen, Termine. Läuft auf dem Raspberry Pi im Heimnetz, bedienbar auf Handy, Tablet und PC.

- **Projektstand, Entscheidungen, nächster Schritt:** [`PROJEKTSTAND.md`](PROJEKTSTAND.md)
- **Installieren und Betrieb:** [`INSTALLATION.md`](INSTALLATION.md)
- **Module schreiben:** [`modules/README.md`](modules/README.md)

## Aufbau

```
backend/hearth/        Kern (FastAPI + SQLite): Modul-Registry, Migrationen, Profile, Einstellungen
  kern/                Kern-Funktionen und /api/kern/…
  modul_api.py         die einzige Schnittstelle der Module zum Kern
backend/tests/         Tests (unittest), API-Tests brauchen fastapi + httpx
frontend/              SvelteKit (statischer Build, SPA), Werkstatt-Bausteine
  src/lib/kern/        gemeinsame Bausteine ($kern): api, zustand, Icon, Avatar, Leer …
modules/<id>/          je Modul: module.json, backend/, frontend/
vendor/styleguides/    Werkstatt als Git-Submodul, Tag werkstatt-v1.1.0
deploy/                Containerfile, Paket bauen, aufspielen, Pi-Skripte
entwurf/               freigegebener Klick-Entwurf (Vorlage für die UI)
```

Ablauf beim Start: Kern liest `modules/*/module.json` → wendet Migrationen an (Kern zuerst, Tabellen-Präfix wird geprüft) → hängt Router unter `/api/<id>/` ein → liefert das Frontend aus. Ein kaputtes Modul wird markiert und übersprungen, der Rest läuft weiter.

## Schnellstart (WSL)

```bash
git submodule update --init
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -t .
.venv/bin/uvicorn --factory hearth.app:create_app --port 8091 --reload
# zweites Terminal
cd frontend && npm install && npm run dev    # http://localhost:5173
```
