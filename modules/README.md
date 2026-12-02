# Module

Jede Funktion von Hearth ist ein Modul in einem eigenen Ordner. Ein neues Modul ist ein neuer Ordner, am Kern und an anderen Modulen ändert sich nichts.

```
modules/<id>/
  module.json                 Pflicht
  backend/__init__.py         optional: FastAPI-Router (Variable `router`)
  backend/migrations/NNN_*.sql optional: eigene Tabellen, Präfix <id>_
  frontend/index.js           optional: { Seite, Widget } als Svelte-Komponenten
```

## module.json

| Feld | Bedeutung |
| --- | --- |
| `id` | gleich dem Ordnernamen, nur `a–z` und `0–9`, beginnt mit Buchstabe |
| `name` | Name in der Navigation |
| `icon` | Icon aus `frontend/src/lib/kern/Icons.svelte` (ohne `i-`) |
| `position` | Reihenfolge in der Navigation (klein = weiter vorn). Auf dem Handy passen 3 Module in die untere Leiste, weitere stehen unter „Mehr“ |
| `version` | Version des Moduls |
| `aktiv` | Standard an/aus. Umschalten unter „Mehr“ speichert den Zustand in der Datenbank |
| `stand` | `bereit` oder `geplant` (geplant = Platzhalterseite) |
| `widget` | `true`, wenn das Frontend ein Widget für „Heute“ hat |
| `beschreibung` | ein Satz, erscheint auf der Platzhalterseite und unter „Mehr“ |

## Regeln

1. Eigene Tabellen mit Präfix `<id>_`. Die Migrationen werden beim Start geprüft: wer fremde Tabellen anlegt oder ändert, wird nicht geladen.
2. Andere Module nur über den Kern: `hearth.modul_api` im Backend (`db`, `ich`, `person`, `personen`, `ereignisse`, `heute`, `jetzt`, `zeitzone`; für Hintergrund-Threads `db_pfad` + `verbinden`), `$kern` im Frontend.
3. Ein Modul, das beim Laden scheitert, wird unter „Mehr“ als Fehler angezeigt. Der Rest läuft weiter.
4. Ausgeschaltete Module: alle Routen unter `/api/<id>/` antworten mit 404, die Navigation blendet sie aus. Die Daten bleiben.

## Backend-Beispiel

```python
# modules/beispiel/backend/__init__.py
from fastapi import APIRouter, Depends
from hearth.modul_api import db, ich

router = APIRouter()

@router.get("/eintraege")              # → GET /api/beispiel/eintraege
def eintraege(con=Depends(db)):
    return [dict(r) for r in con.execute("SELECT * FROM beispiel_eintrag")]

@router.post("/eintraege")
def anlegen(person=Depends(ich), con=Depends(db)):   # ich = Profil aus Header X-Hearth-Person
    ...
```

## Frontend-Beispiel

```js
// modules/beispiel/frontend/index.js
import Seite from './Seite.svelte';   // Props: { modul, pfad }
import Widget from './Widget.svelte'; // Props: { modul }
export default { Seite, Widget };
```

```svelte
<!-- modules/beispiel/frontend/Seite.svelte -->
<script>
  import { api, Icon } from '$kern';
  let { modul, pfad } = $props();
  let eintraege = $state([]);
  $effect(() => { api.get('beispiel/eintraege').then((e) => (eintraege = e)); });
</script>
```

Bausteine aus `$kern`: `api`, `zustand`, `person`, `ichPerson`, `datum`, `Icon`, `Avatar`, `Leer`, `Sheet` (Bottom Sheet/Dialog, `bind:offen`), `toast(text, rueckgaengig?)` (Meldung unten, optional mit „Rückgängig“). Vollständiges Beispiel: `modules/haushalt/`.

Module-Frontends liegen außerhalb von `frontend/`. Sie importieren nur `svelte` und `$kern`, keine eigenen npm-Pakete.
