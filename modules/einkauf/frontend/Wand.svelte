<script>
  // Wandtablet: was noch auf der Einkaufsliste steht (Abgleich alle 30 Sekunden reicht an der Wand)
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import { einkauf, liveHalten, offen } from './daten.svelte.js';

  let { modul } = $props();

  const MAX = 12;
  onMount(() => liveHalten(30000));

  const liste = $derived(offen());
</script>

{#if einkauf.geladen && !einkauf.fehler}
  <section class="hn-wand-karte" aria-label="Einkaufsliste">
    <div class="hn-wand-karte__kopf"><Icon name="cart" />Einkaufen{#if liste.length}<span class="ws-count">{liste.length}</span>{/if}</div>
    {#if liste.length}
      <ul class="hn-wand-liste hn-wk-spalten">
        {#each liste.slice(0, MAX) as e (e.id)}
          <li><span>{#if e.menge}<span class="hn-wand-klein">{e.menge}</span>{' '}{/if}{e.name}</span></li>
        {/each}
      </ul>
      {#if liste.length > MAX}<div class="hn-wand-klein">und {liste.length - MAX} weitere</div>{/if}
    {:else}
      <p class="hn-wand-leer">Die Liste ist leer.</p>
    {/if}
  </section>
{:else if einkauf.fehler}
  <section class="hn-wand-karte"><div class="hn-wand-karte__kopf"><Icon name="cart" />{modul.name}</div><p class="hn-wand-leer">{einkauf.fehler}</p></section>
{/if}

<style>
  .hn-wk-spalten { display: grid; grid-template-columns: repeat(auto-fill, minmax(9em, 1fr)); column-gap: var(--space-4); }
</style>
