<script>
  // Gericht anlegen oder bearbeiten (essen.formular = { gericht | null }). Nur der Name ist Pflicht.
  import { Icon, Sheet } from '$kern';
  import { essen, loeschen, speichern, zutatenText } from './daten.svelte.js';

  const f = $derived(essen.formular);
  const neu = $derived(!f?.gericht);

  let name = $state('');
  let beschreibung = $state('');
  let dauer = $state('');
  let vegetarisch = $state(false);
  let favorit = $state(false);
  let zutaten = $state('');
  let rezept = $state('');
  let fehler = $state(null);
  let speichert = $state(false);
  let namensFeld = $state();

  $effect(() => {
    if (!f) return;
    const g = f.gericht;
    name = g?.name ?? '';
    beschreibung = g?.beschreibung ?? '';
    dauer = g?.dauer_min ?? '';
    vegetarisch = g?.vegetarisch ?? false;
    favorit = g?.charlotte_favorit ?? false;
    zutaten = g ? zutatenText(g) : '';
    rezept = g?.rezept ?? '';
    fehler = null;
    queueMicrotask(() => namensFeld?.focus());
  });

  const offenLesen = () => !!f;
  const offenSetzen = (v) => {
    if (!v) essen.formular = null;
  };

  async function absenden(ev) {
    ev.preventDefault();
    if (speichert) return;
    const min = dauer === '' || dauer == null ? null : Number(dauer);
    const daten = {
      name: name.trim(),
      beschreibung: beschreibung.trim(),
      dauer_min: min,
      vegetarisch,
      charlotte_favorit: favorit,
      zutaten: zutaten.split('\n').map((z) => z.trim()).filter(Boolean),
      rezept: rezept.trim()
    };
    if (!daten.name) {
      fehler = 'Bitte einen Namen eingeben.';
      return;
    }
    if (min != null && !(Number.isInteger(min) && min >= 1 && min <= 1440)) {
      fehler = 'Die Dauer bitte in ganzen Minuten angeben (1 bis 1440) oder leer lassen.';
      return;
    }
    speichert = true;
    try {
      await speichern(f.gericht?.id ?? null, daten);
      essen.formular = null;
    } catch (e) {
      fehler = e.message;
    } finally {
      speichert = false;
    }
  }

  async function weg() {
    const g = f.gericht;
    if (!confirm(`„${g.name}“ wirklich löschen? Es erscheint dann nicht mehr in der Sammlung.`)) return;
    try {
      await loeschen(g);
      essen.formular = null;
    } catch (err) {
      fehler = err.message;
    }
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel={neu ? 'Gericht hinzufügen' : 'Gericht bearbeiten'}>
  {#if f}
    <form class="ws-stack" onsubmit={absenden} novalidate>
      <div class="ws-field">
        <label class="ws-label" for="es-name">Name</label>
        <input class="ws-input" id="es-name" bind:this={namensFeld} bind:value={name} maxlength="80" required autocomplete="off" placeholder="z. B. Nudeln mit Tomatensoße" />
      </div>
      <div class="ws-field">
        <label class="ws-label" for="es-beschreibung">Kurzbeschreibung <span class="ws-subtle">(optional)</span></label>
        <input class="ws-input" id="es-beschreibung" bind:value={beschreibung} maxlength="300" autocomplete="off" placeholder="z. B. mit Reibekäse, Charlotte ohne Basilikum" />
      </div>
      <div class="ws-field">
        <label class="ws-label" for="es-dauer">Dauer <span class="ws-subtle">(optional, bis 30 Min. gilt als schnell)</span></label>
        <div class="hn-inline">
          <input class="ws-input ws-input--mono hn-zahl" id="es-dauer" type="number" inputmode="numeric" min="1" max="1440" bind:value={dauer} />
          <span>Minuten</span>
        </div>
      </div>
      <div class="ws-row">
        <button type="button" class="ws-btn" aria-pressed={vegetarisch} onclick={() => (vegetarisch = !vegetarisch)}><Icon name="leaf" />Vegetarisch</button>
        <button type="button" class="ws-btn hn-fav" aria-pressed={favorit} onclick={() => (favorit = !favorit)}><Icon name="star" />Charlotte-Favorit</button>
      </div>
      <div class="ws-field">
        <label class="ws-label" for="es-zutaten">Zutaten <span class="ws-subtle">(optional, eine pro Zeile)</span></label>
        <textarea class="ws-input hn-textarea" id="es-zutaten" rows="5" bind:value={zutaten} placeholder={'500 g Nudeln\n1 Dose Tomaten\n1 Zwiebel\nSalz, Pfeffer'}></textarea>
      </div>
      <div class="ws-field">
        <label class="ws-label" for="es-rezept">Rezept <span class="ws-subtle">(optional)</span></label>
        <textarea class="ws-input hn-textarea" id="es-rezept" rows="6" maxlength="10000" bind:value={rezept} placeholder="So geht’s …"></textarea>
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
        <button type="button" class="ws-btn" onclick={() => (essen.formular = null)}>Abbrechen</button>
        <button type="submit" class="ws-btn ws-btn--primary" disabled={speichert}>Speichern</button>
      </div>
    </form>
  {/if}
</Sheet>
