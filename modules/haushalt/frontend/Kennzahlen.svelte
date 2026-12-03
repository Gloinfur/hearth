<script>
  // Kennzahlen für „Heute“: offene Aufgaben und Pflanzen, überfällig und heute fällig (wie im Entwurf).
  // Status dreifach: Icon + Text + Farbe der Zahl (rot überfällig, blau heute), nur wenn es etwas zu tun gibt.
  import { onMount } from 'svelte';
  import { Icon, zustand } from '$kern';
  import { beobachten, haushalt } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const offen = $derived([...haushalt.aufgaben, ...haushalt.pflanzen].filter((e) => !e.erledigt_heute));
  const zahlen = $derived(
    [
      { id: 'ueber', titel: 'Überfällig', icon: 'alert', ton: 'danger', liste: offen.filter((e) => e.tage_bis < 0) },
      { id: 'heute', titel: 'Heute fällig', icon: 'clock', ton: 'info', liste: offen.filter((e) => e.tage_bis === 0) }
    ].map((z) => ({ ...z, deine: z.liste.filter((e) => e.typ === 'aufgabe' && e.zustaendig === zustand.ich).length }))
  );
  const bereit = $derived(haushalt.geladen && !haushalt.fehler);
</script>

{#each zahlen as z (z.id)}
  <a
    class="ws-card ws-metric hn-kennzahl"
    class:hn-kennzahl--danger={bereit && z.ton === 'danger' && z.liste.length > 0}
    class:hn-kennzahl--info={bereit && z.ton === 'info' && z.liste.length > 0}
    href="/{modul.id}"
    aria-label="{z.titel}: {bereit ? z.liste.length : 'unbekannt'}{z.deine ? `, davon ${z.deine} deine` : ''}"
  >
    <span class="ws-metric__label"><Icon name={z.icon} />{z.titel}</span>
    <span class="ws-metric__value">{bereit ? z.liste.length : '–'}</span>
    <span class="ws-metric__delta">
      {#if !haushalt.geladen}&nbsp;{:else if haushalt.fehler}nicht erreichbar{:else if z.deine}davon {z.deine} deine{:else if z.liste.length}Aufgaben & Pflanzen{:else}nichts offen{/if}
    </span>
  </a>
{/each}
