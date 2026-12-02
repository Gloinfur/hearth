<script>
  // Details eines Termins (nur lesen): Zeitraum, Ort, Kalender, Beschreibung
  import { Icon, Sheet } from '$kern';
  import { kal, kalenderVon, titel, zeitraumText } from './daten.svelte.js';

  const t = $derived(kal.detail);
  const offenLesen = () => !!kal.detail;
  const offenSetzen = (v) => {
    if (!v) kal.detail = null;
  };
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel={t ? titel(t) : ''}>
  {#if t}
    <dl class="hn-dl hn-termin-dl">
      <dt><Icon name={t.geburtstag ? 'gift' : 'clock'} /><span class="hn-sr">Wann</span></dt>
      <dd>{zeitraumText(t)}{#if t.serie}<span class="ws-badge hn-status hn-termin-serie"><Icon name="repeat" />wiederholt sich</span>{/if}</dd>
      {#if t.ort}
        <dt><Icon name="map-pin" /><span class="hn-sr">Ort</span></dt>
        <dd>{t.ort}</dd>
      {/if}
      <dt><Icon name="calendar" /><span class="hn-sr">Kalender</span></dt>
      <dd class="hn-termin-kal">
        {#each kalenderVon(t, kal.kalender, []) as k (k.id)}<span class="ws-cal-dot" style="--cal-color: var(--{k.farbe})">{k.name}</span>{/each}
      </dd>
    </dl>
    {#if t.geburtstag && t.geburtstag.titel !== titel(t)}<p class="ws-subtle">Im Kalender: {t.geburtstag.titel}</p>{/if}
    {#if t.beschreibung}<p class="hn-termin-text">{t.beschreibung}</p>{/if}
    <p class="ws-subtle">Ändern geht im Google-Kalender, Hearth zeigt Termine nur an.</p>
  {/if}
</Sheet>

<style>
  .hn-termin-dl { grid-template-columns: 20px 1fr; align-items: start; }
  .hn-termin-dl dt { display: flex; padding-top: 2px; }
  .hn-termin-dl dt :global(.ws-icon) { width: 16px; height: 16px; }
  .hn-termin-dl dd { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2); }
  .hn-termin-text { white-space: pre-line; overflow-wrap: anywhere; }
  .hn-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
