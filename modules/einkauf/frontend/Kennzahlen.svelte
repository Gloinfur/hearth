<script>
  // Kennzahl für „Heute“: wie viel noch auf der Einkaufsliste steht
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import { beobachten, einkauf, offen } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const liste = $derived(offen());
  const bereit = $derived(einkauf.geladen && !einkauf.fehler);
</script>

<a class="ws-card ws-metric hn-kennzahl" href="/{modul.id}" aria-label="Einkaufsliste: {bereit ? liste.length : 'unbekannt'} offen">
  <span class="ws-metric__label"><Icon name="cart" />Einkauf</span>
  <span class="ws-metric__value">{bereit ? liste.length : '–'}</span>
  <span class="ws-metric__delta">
    {#if !einkauf.geladen}&nbsp;{:else if einkauf.fehler}nicht erreichbar{:else if liste.length}{liste.at(-1).name}{:else}nichts offen{/if}
  </span>
</a>
