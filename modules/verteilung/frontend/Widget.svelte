<script>
  // Kleiner Überblick für „Heute“: die letzten 14 Tage als geteilter Balken und ein Satz
  import { onMount } from 'svelte';
  import { auffrischen, Icon } from '$kern';
  import Balken from './Balken.svelte';
  import { satz, uebersichtLaden } from './daten.svelte.js';

  let { modul } = $props();

  const TAGE = 14;
  let daten = $state(null);
  let fehler = $state(null);

  onMount(() =>
    auffrischen(async () => {
      try {
        daten = await uebersichtLaden(TAGE);
        fehler = null;
      } catch (e) {
        fehler = e.message;
      }
    })
  );
</script>

<section class="hn-section">
  <div class="hn-section__head">
    <h2><Icon name="scale" />Wer macht was</h2>
    <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="/{modul.id}">Mehr<Icon name="chevron" /></a>
  </div>
  <div class="ws-card hn-vt-widget">
    {#if fehler}
      <p class="ws-subtle">{modul.name}: {fehler}</p>
    {:else if !daten}
      <p class="ws-muted" aria-busy="true">Lädt …</p>
    {:else}
      <p>{satz(daten.einschaetzung)} <span class="ws-subtle">Letzte {TAGE} Tage.</span></p>
      <Balken je={daten.gesamt} personen={daten.personen} gross label="Letzte {TAGE} Tage" />
    {/if}
  </div>
</section>

<style>
  .hn-vt-widget { display: flex; flex-direction: column; gap: var(--space-3); }
</style>
