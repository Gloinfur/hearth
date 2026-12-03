<script>
  // Kennzahl für „Heute“: Termine heute (nur eingeblendete Kalender, wie das Widget), darunter der nächste.
  import { onMount } from 'svelte';
  import { datum, Icon, uhr } from '$kern';
  import { alsDatum, heute, heuteBeobachten, kal, tage } from './daten.svelte.js';

  let { modul } = $props();

  onMount(heuteBeobachten);

  const zwei = $derived(tage(datum.ausIso(uhr.tag), 2, heute.termine, kal.aus));
  const eingerichtet = $derived(kal.kalender.length > 0);
  const bereit = $derived(heute.geladen && !heute.fehler && eingerichtet);
  const anzahl = $derived(zwei[0]?.eintraege.length ?? 0);
  const unten = $derived.by(() => {
    uhr.stand; // „nächster“ bei jedem Auffrischen neu bestimmen
    if (!heute.geladen) return ' ';
    if (heute.fehler) return 'nicht erreichbar';
    if (!eingerichtet) return 'nicht eingerichtet';
    const jetzt = new Date();
    const naechster = zwei[0].eintraege.find((e) => e.von && alsDatum(e.t.beginn) >= jetzt);
    if (naechster) return `nächster ${naechster.von}`;
    if (anzahl) return 'keine weiteren';
    const morgen = zwei[1]?.eintraege.length ?? 0;
    return morgen ? `morgen ${morgen}` : 'freier Tag';
  });
</script>

<a
  class="ws-card ws-metric hn-kennzahl"
  href="/{modul.id}"
  aria-label="Termine heute: {bereit ? anzahl : 'unbekannt'}, {unten}"
>
  <span class="ws-metric__label"><Icon name="calendar" />Termine</span>
  <span class="ws-metric__value">{bereit ? anzahl : '–'}</span>
  <span class="ws-metric__delta">{unten}</span>
</a>
