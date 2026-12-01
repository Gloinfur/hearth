<script>
  // Aufgabe oder Pflanze anlegen bzw. bearbeiten (haushalt.formular = { typ, eintrag | null })
  import { Avatar, Icon, Sheet, zustand } from '$kern';
  import { haushalt, loeschen, orte, speichern } from './daten.svelte.js';

  const f = $derived(haushalt.formular);
  const pflanze = $derived(f?.typ === 'pflanze');
  const neu = $derived(!f?.eintrag);

  let name = $state('');
  let ort = $state('');
  let intervall = $state(7);
  let zustaendig = $state(null);
  let hinweis = $state('');
  let fehler = $state(null);
  let speichert = $state(false);
  let namensFeld = $state();

  // Felder füllen, sobald das Formular aufgeht
  $effect(() => {
    if (!f) return;
    const e = f.eintrag;
    name = e?.name ?? '';
    ort = e?.ort ?? '';
    intervall = e?.intervall_tage ?? (f.typ === 'pflanze' ? 4 : 7);
    zustaendig = e?.zustaendig ?? zustand.ich;
    hinweis = e?.hinweis ?? '';
    fehler = null;
    queueMicrotask(() => namensFeld?.focus());
  });

  const offenLesen = () => !!f;
  const offenSetzen = (v) => {
    if (!v) haushalt.formular = null;
  };
  const titel = $derived(`${pflanze ? 'Pflanze' : 'Aufgabe'} ${neu ? 'hinzufügen' : 'bearbeiten'}`);

  async function absenden(ev) {
    ev.preventDefault();
    if (speichert) return;
    const daten = { name: name.trim(), ort: ort.trim(), intervall_tage: Number(intervall), hinweis: hinweis.trim() };
    if (!pflanze) daten.zustaendig = zustaendig;
    if (!daten.name || !daten.ort || !(daten.intervall_tage >= 1)) {
      fehler = 'Bitte Name, Ort und Intervall ausfüllen.';
      return;
    }
    if (!pflanze && !daten.zustaendig) {
      fehler = 'Bitte auswählen, wer zuständig ist.';
      return;
    }
    speichert = true;
    try {
      await speichern(f.typ, f.eintrag?.id ?? null, daten);
      haushalt.formular = null;
    } catch (e) {
      fehler = e.message;
    } finally {
      speichert = false;
    }
  }

  async function weg() {
    const e = f.eintrag;
    if (!confirm(`„${e.name}“ wirklich löschen? Der Verlauf bleibt gespeichert, der Eintrag erscheint aber nicht mehr.`)) return;
    try {
      await loeschen(e);
      haushalt.formular = null;
    } catch (err) {
      fehler = err.message;
    }
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} {titel}>
  {#if f}
    <form class="ws-stack" onsubmit={absenden} novalidate>
      <div class="ws-field">
        <label class="ws-label" for="hh-name">Name</label>
        <input
          class="ws-input"
          id="hh-name"
          bind:this={namensFeld}
          bind:value={name}
          maxlength="80"
          required
          autocomplete="off"
          placeholder={pflanze ? 'z. B. Zitronenbaum' : 'z. B. Fenster putzen'}
        />
      </div>
      <div class="ws-field">
        <label class="ws-label" for="hh-ort">{pflanze ? 'Standort' : 'Raum'}</label>
        <input
          class="ws-input"
          id="hh-ort"
          list="hh-orte"
          bind:value={ort}
          maxlength="40"
          required
          autocomplete="off"
          placeholder={pflanze ? 'z. B. Wohnzimmer' : 'z. B. Küche'}
        />
        <datalist id="hh-orte">
          {#each orte() as o (o)}<option value={o}></option>{/each}
        </datalist>
      </div>
      <div class="ws-field">
        <label class="ws-label" for="hh-intervall">{pflanze ? 'Wie oft gießen?' : 'Wie oft?'}</label>
        <div class="hn-inline">
          <span>alle</span>
          <input class="ws-input ws-input--mono hn-zahl" id="hh-intervall" type="number" inputmode="numeric" min="1" max="365" bind:value={intervall} required />
          <span>Tage</span>
        </div>
      </div>
      {#if !pflanze}
        <fieldset class="ws-field hn-fieldset">
          <legend class="ws-label">Zuständig</legend>
          <div class="hn-segment">
            {#each zustand.personen as p (p.id)}
              <button type="button" aria-pressed={zustaendig === p.id} onclick={() => (zustaendig = p.id)}>
                <Avatar person={p} groesse="sm" />{p.name}
              </button>
            {/each}
          </div>
        </fieldset>
      {/if}
      <div class="ws-field">
        <label class="ws-label" for="hh-hinweis">Hinweis <span class="ws-subtle">(optional)</span></label>
        <input
          class="ws-input"
          id="hh-hinweis"
          bind:value={hinweis}
          maxlength="300"
          autocomplete="off"
          placeholder={pflanze ? 'z. B. nur von unten gießen' : 'z. B. Abfluss mit reinigen'}
        />
      </div>

      {#if fehler}
        <div class="ws-alert ws-alert--danger" role="alert">
          <Icon name="circle-x" />
          <div><div class="ws-alert__body">{fehler}</div></div>
        </div>
      {/if}

      <div class="hn-sheet__foot">
        {#if !neu}
          <button type="button" class="ws-btn ws-btn--ghost hn-links" onclick={weg}>Löschen</button>
        {/if}
        <button type="button" class="ws-btn" onclick={() => (haushalt.formular = null)}>Abbrechen</button>
        <button type="submit" class="ws-btn ws-btn--primary" disabled={speichert}>Speichern</button>
      </div>
    </form>
  {/if}
</Sheet>
