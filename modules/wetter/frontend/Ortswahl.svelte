<script>
  // Ort suchen (Open-Meteo Geocoding) und für die Familie festlegen
  import { Icon, Sheet, toast } from '$kern';
  import { ortSetzen, suchen, wetter } from './daten.svelte.js';

  let q = $state('');
  let treffer = $state(null);
  let fehler = $state(null);
  let laeuft = $state(false);
  let feld = $state();

  $effect(() => {
    if (!wetter.ortWaehlen) return;
    q = '';
    treffer = null;
    fehler = null;
    queueMicrotask(() => feld?.focus());
  });

  const offenLesen = () => wetter.ortWaehlen;
  const offenSetzen = (v) => (wetter.ortWaehlen = v);

  async function los(ev) {
    ev.preventDefault();
    if (q.trim().length < 2 || laeuft) return;
    laeuft = true;
    fehler = null;
    try {
      treffer = await suchen(q.trim());
    } catch (e) {
      fehler = e.message;
    } finally {
      laeuft = false;
    }
  }

  async function waehlen(t) {
    try {
      await ortSetzen(t);
      wetter.ortWaehlen = false;
      toast(`Wetter für ${t.name}.`);
    } catch (e) {
      fehler = e.message;
    }
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel="Ort fürs Wetter">
  {#if wetter.ortWaehlen}
    <form class="hn-ort-suche" onsubmit={los}>
      <input class="ws-input" bind:this={feld} bind:value={q} maxlength="80" autocomplete="off" placeholder="Ort, z. B. Hildesheim" aria-label="Ort suchen" />
      <button type="submit" class="ws-btn ws-btn--primary" disabled={laeuft || q.trim().length < 2}><Icon name="search" />Suchen</button>
    </form>
    {#if fehler}
      <div class="ws-alert ws-alert--danger" role="alert">
        <Icon name="circle-x" />
        <div><div class="ws-alert__body">{fehler}</div></div>
      </div>
    {/if}
    {#if treffer}
      <div class="ws-list">
        {#each treffer as t, i (i)}
          <button class="ws-list-item hn-ort-treffer" onclick={() => waehlen(t)}>
            <span class="ws-avatar ws-avatar--neutral" aria-hidden="true"><Icon name="map-pin" /></span>
            <span class="ws-list-item__body">
              <span class="ws-list-item__title">{t.name}</span>
              <span class="ws-list-item__meta">{t.region}</span>
            </span>
          </button>
        {:else}
          <div class="ws-empty ws-empty--inline"><Icon name="search" /><div class="ws-empty__title">Nichts gefunden.</div></div>
        {/each}
      </div>
    {/if}
    <p class="ws-subtle">Gesucht wird bei Open-Meteo. Gespeichert werden nur Name und Koordinaten des Orts, für alle Geräte.</p>
  {/if}
</Sheet>

<style>
  .hn-ort-suche { display: flex; gap: var(--space-2); }
  .hn-ort-suche .ws-input { flex: 1; }
  .hn-ort-treffer { width: 100%; background: none; border: 0; border-bottom: 1px solid var(--border); color: inherit; font: inherit; text-align: left; cursor: pointer; padding-left: var(--space-3); }
  .hn-ort-treffer:hover { background: var(--surface-2); }
</style>
