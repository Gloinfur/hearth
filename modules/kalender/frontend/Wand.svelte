<script>
  // Wandtablet: Termine heute und morgen, Geburtstage der nächsten 3 Tage (eingeblendete Kalender dieses Geräts)
  import { onMount } from 'svelte';
  import { datum, Icon, uhr } from '$kern';
  import { alsDatum, heute, heuteBeobachten, kal, kalenderVon, tage, titel } from './daten.svelte.js';

  let { modul } = $props();

  onMount(heuteBeobachten);

  const zwei = $derived(tage(datum.ausIso(uhr.tag), 2, heute.termine, kal.aus));
  const bald = $derived((heute.geburtstage ?? []).filter((g) => g.tage_bis <= 3));
  const farbe = (t) => kalenderVon(t, kal.kalender, kal.aus)[0]?.farbe ?? 'chart-1';
  const zeitText = (e) => (e.t.geburtstag ? '' : e.von ? e.von : e.bis ? `bis ${e.bis}` : 'ganztags');
</script>

{#if heute.geladen && !heute.fehler && kal.kalender.length}
  <section class="hn-wand-karte" aria-label="Termine">
    {#each zwei as x, i (x.tag)}
      <div class="hn-wand-karte__kopf"><Icon name="calendar" />{i === 0 ? 'Heute' : `Morgen, ${datum.fmtKurz(x.d)}`}</div>
      {#if x.eintraege.length}
        <ul class="hn-wand-liste">
          {#each x.eintraege as e (e.t.id)}
            <li>
              <span class="hn-wand-zeit">{zeitText(e)}</span>
              <span class="ws-cal-dot" style="--cal-color: var(--{farbe(e.t)})" aria-hidden="true"></span>
              <span class:hn-wand-zeile={i === 0}>{titel(e.t)}</span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="hn-wand-leer">{i === 0 ? 'Keine Termine' : 'Nichts geplant'}</p>
      {/if}
    {/each}
    {#each bald as g (g.id)}
      <div class="hn-wand-zeile hn-wk-geb">
        <Icon name="gift" />
        {g.name ? (g.alter ? `${g.name} wird ${g.alter}` : `${g.name} hat Geburtstag`) : g.titel}
        <span class="hn-wand-klein">{g.tage_bis === 0 ? 'heute' : `${datum.relTag(g.tage_bis)}, ${datum.fmtKurz(alsDatum(g.datum))}`}</span>
      </div>
    {/each}
  </section>
{:else if heute.fehler}
  <section class="hn-wand-karte"><div class="hn-wand-karte__kopf"><Icon name="calendar" />{modul.name}</div><p class="hn-wand-leer">{heute.fehler}</p></section>
{/if}

<style>
  .hn-wk-geb { display: flex; flex-wrap: wrap; align-items: baseline; gap: var(--space-2); color: var(--highlight-text); }
  .hn-wk-geb :global(.ws-icon) { width: 1em; height: 1em; align-self: center; }
  .hn-wand-liste .ws-cal-dot { align-self: center; flex: none; }
</style>
