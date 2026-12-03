<script>
  // Wandtablet: was es heute und morgen zu essen gibt (Wochenplan), heute Gekochtes hat Vorrang
  import { onMount } from 'svelte';
  import { datum, Icon, uhr } from '$kern';
  import { essen, heuteBeobachten, iso, plan } from './daten.svelte.js';

  let { modul } = $props();

  onMount(heuteBeobachten);

  const morgenIso = $derived(iso(datum.plusTage(datum.ausIso(uhr.tag), 1)));
  const gekochtHeute = $derived(essen.gerichte.find((g) => g.gekocht_heute) ?? null);
  const heute = $derived(gekochtHeute?.name ?? plan.tage[uhr.tag]?.name ?? null);
  const morgen = $derived(plan.tage[morgenIso]?.name ?? null);
</script>

{#if plan.heuteGeladen && !plan.fehler}
  <section class="hn-wand-karte" aria-label="Essen">
    <div class="hn-wand-karte__kopf"><Icon name="essen" />{gekochtHeute ? 'Heute gekocht' : 'Heute gibt es'}</div>
    {#if heute}
      <div class="hn-wand-zeile hn-we-heute">{heute}</div>
    {:else}
      <p class="hn-wand-leer">Noch nichts geplant</p>
    {/if}
    <div class="hn-wand-klein">Morgen: {morgen ?? 'noch offen'}</div>
  </section>
{:else if plan.fehler}
  <section class="hn-wand-karte"><div class="hn-wand-karte__kopf"><Icon name="essen" />{modul.name}</div><p class="hn-wand-leer">{plan.fehler}</p></section>
{/if}

<style>
  .hn-we-heute { font-size: clamp(24px, 3vw, 40px); }
</style>
