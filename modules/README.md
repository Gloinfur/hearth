# Module

Jede Funktion von Hearth ist ein Modul in einem eigenen Ordner. Ein neues Modul ist ein neuer Ordner, am Kern und an anderen Modulen ändert sich nichts.

```
modules/<id>/
  module.json                 Pflicht
  backend/__init__.py         optional: FastAPI-Router (Variable `router`)
  backend/migrations/NNN_*.sql optional: eigene Tabellen, Präfix <id>_
  frontend/index.js           optional: { Seite, Widget, Kennzahlen, Wand } als Svelte-Komponenten
```

## module.json

| Feld | Bedeutung |
| --- | --- |
| `id` | gleich dem Ordnernamen, nur `a–z` und `0–9`, beginnt mit Buchstabe |
| `name` | Name in der Navigation |
| `icon` | Icon aus `frontend/src/lib/kern/Icons.svelte` (ohne `i-`) |
| `position` | Reihenfolge in der Navigation (klein = weiter vorn). Auf dem Handy passen 4 Module in die untere Leiste, weitere stehen unter „Mehr“ |
| `version` | Version des Moduls |
| `aktiv` | Standard an/aus. Umschalten unter „Mehr“ speichert den Zustand in der Datenbank |
| `stand` | `bereit` oder `geplant` (geplant = Platzhalterseite) |
| `widget` | `true`, wenn das Frontend ein Widget für „Heute“ hat |
| `widget_position` | Reihenfolge der Widgets auf „Heute“ (ohne Angabe wie `position`). Jedes Gerät kann sie unter „Mehr › Heute anpassen“ ändern und Widgets ausblenden |
| `wand_position` | Reihenfolge auf dem Wandtablet (`/wand`), nur für Module mit `Wand`-Baustein (ohne Angabe wie `widget_position`) |
| `beschreibung` | ein Satz, erscheint auf der Platzhalterseite und unter „Mehr“ |

## Regeln

1. Eigene Tabellen mit Präfix `<id>_`. Die Migrationen werden beim Start geprüft: wer fremde Tabellen anlegt oder ändert, wird nicht geladen.
2. Andere Module nur über den Kern: `hearth.modul_api` im Backend (`db`, `ich`, `person`, `personen`, `ereignisse`, `anbieten`, `dienste`, `heute`, `jetzt`, `zeitzone`; für Hintergrund-Threads `db_pfad` + `verbinden`), `$kern` im Frontend.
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

## Dienste: ein Modul fragt andere

Ereignisse schieben etwas an alle, die zuhören. Braucht ein Modul Daten eines anderen, fragt es über einen **Dienst**. Das fragende Modul legt Namen und Antwort fest, die anbietenden Module liefern sie. Ausgeschaltete oder kaputte Module antworten nicht, ein Fehler eines Anbieters wird geloggt und übersprungen.

```python
# anbietendes Modul (z. B. essen)
from hearth.modul_api import anbieten

@anbieten("einkauf.zutaten")
def geplante_zutaten(con, von, bis):          # con = Verbindung der Anfrage
    return [{"name": "Mehl", "menge": "250 g", "quelle": "Pfannkuchen (Mi)"}]

# fragendes Modul (z. B. einkauf)
from hearth.modul_api import Dienstzugang, dienste

@router.get("/vorschlaege")
def vorschlaege(zugang: Dienstzugang = Depends(dienste)):
    antworten = zugang.alle("einkauf.zutaten", von, bis)   # {modul_id: ergebnis}
    zugang.gibt_es("einkauf.zutaten")                        # antwortet überhaupt jemand?
```

| Dienst | fragt | Antwort je Anbieter |
| --- | --- | --- |
| `einkauf.zutaten(von, bis)` | einkauf | `[{"name", "menge", "quelle"}]` Zutaten geplanter Gerichte (essen) |
| `verteilung.beitraege(von, bis)` | verteilung | `[{"bereich", "icon", "person", "anzahl", "uebernommen"?}]` wer hat im Zeitraum was erledigt (haushalt, essen, einkauf) |

## Frontend-Beispiel

```js
// modules/beispiel/frontend/index.js
import Seite from './Seite.svelte';           // Props: { modul, pfad }
import Widget from './Widget.svelte';         // Props: { modul }, ein oder mehrere <section class="hn-section"> (hn-span = volle Breite)
import Kennzahlen from './Kennzahlen.svelte'; // Props: { modul }, optional: Kacheln für die Leiste oben auf „Heute“
import Wand from './Wand.svelte';             // Props: { modul }, optional: Karte fürs Wandtablet (/wand)
export default { Seite, Widget, Kennzahlen, Wand };
```

**Kennzahlen** rendern eine oder mehrere Kacheln direkt (ohne Hülle), jede als Link zum Modul:

```svelte
<a class="ws-card ws-metric hn-kennzahl" href="/{modul.id}" aria-label="Offen: {n}">
  <span class="ws-metric__label"><Icon name="alert" />Offen</span>
  <span class="ws-metric__value">{n}</span>
  <span class="ws-metric__delta">kurzer Zusatz</span>
</a>
```

`hn-kennzahl--danger` / `hn-kennzahl--info` färben Zahl und Icon (nur, wenn es etwas zu tun gibt). Widget und Kennzahlen teilen sich die Daten des Moduls; damit sie nicht doppelt laden, die Ladefunktion mit `einmalGleichzeitig` umhüllen.

**Wand** zeigt eine ruhige Karte fürs Wandtablet, nur lesen (keine Knöpfe, kein Profil nötig, `ich` ist dort leer):

```svelte
<section class="hn-wand-karte">
  <div class="hn-wand-karte__kopf"><Icon name="cart" />Einkaufen</div>
  <div class="hn-wand-zeile">Großer Text</div>          <!-- oder <ul class="hn-wand-liste"><li><span class="hn-wand-zeit">9:00</span>…</li></ul> -->
  <div class="hn-wand-klein">Zusatz</div>
</section>
```

Hat das Modul gerade nichts zu zeigen, darf die Karte ganz fehlen.

**Aktuell bleiben:** `onMount(() => auffrischen(laden))` statt eigener `visibilitychange`-Abfragen. Der Kern ruft `laden` sofort, wenn die App wieder sichtbar wird, alle 10 Minuten (Wandtablet) und nach Mitternacht. `uhr.tag` (heute als `JJJJ-MM-TT`) ändert sich um Mitternacht, `uhr.stand` bei jedem Auffrischen.

```svelte
<!-- modules/beispiel/frontend/Seite.svelte -->
<script>
  import { api, Icon } from '$kern';
  let { modul, pfad } = $props();
  let eintraege = $state([]);
  $effect(() => { api.get('beispiel/eintraege').then((e) => (eintraege = e)); });
</script>
```

Bausteine aus `$kern`: `api`, `zustand`, `person`, `ichPerson`, `datum`, `Icon`, `Avatar`, `Leer`, `Sheet` (Bottom Sheet/Dialog, `bind:offen`), `toast(text, rueckgaengig?)` (Meldung unten, optional mit „Rückgängig“), `auffrischen(fn)`, `einmalGleichzeitig(fn)`, `uhr`, `goto`, `replaceState` (aus SvelteKit, z. B. Abfrage-Parameter nach dem Auswerten entfernen). Vollständiges Beispiel: `modules/haushalt/`.

Module-Frontends liegen außerhalb von `frontend/`. Sie importieren nur `svelte` und `$kern`, keine eigenen npm-Pakete.
