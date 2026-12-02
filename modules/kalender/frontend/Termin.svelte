<script>
  // Ein Termin in der Agenda (Werkstatt ws-agenda): Zeit links, Titel, Kalender mit Farbpunkt. Antippen öffnet Details.
  import { Icon } from '$kern';
  import { kal, kalenderVon, titel } from './daten.svelte.js';

  /** eintrag: { t, von, bis, ganz, hinweis } aus tage() */
  let { eintrag } = $props();
  const t = $derived(eintrag.t);
  const kalender = $derived(kalenderVon(t, kal.kalender, kal.aus));
</script>

<button type="button" class="ws-agenda hn-termin" onclick={() => (kal.detail = t)}>
  <span class="ws-agenda__time">
    {#if t.geburtstag}
      <span class="hn-termin__geb" title="Geburtstag"><Icon name="gift" /></span>
    {:else if eintrag.von}
      {eintrag.von}{#if eintrag.bis}<small>{eintrag.bis}</small>{/if}
    {:else if eintrag.bis}
      <small class="hn-bis">{eintrag.bis}</small>
    {:else}
      <small class="ws-agenda__allday">ganztägig</small>
    {/if}
  </span>
  <span class="hn-termin__body">
    <span class="ws-agenda__title">{titel(t)}</span>
    <span class="ws-agenda__meta">
      {#each kalender as k (k.id)}<span class="ws-cal-dot" style="--cal-color: var(--{k.farbe})">{k.name}</span>{/each}
      {#if t.geburtstag && !t.geburtstag.name && t.geburtstag.alter}<span>wird {t.geburtstag.alter}</span>{/if}
      {#if eintrag.hinweis}<span>{eintrag.hinweis}</span>{/if}
      {#if t.ort}<span class="hn-termin__ort">{t.ort}</span>{/if}
    </span>
  </span>
</button>
