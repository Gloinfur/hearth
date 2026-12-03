<script>
  // /verteilung: wer hat in den letzten 7/30/90 Tagen wie viel übernommen, gesamt und je Bereich
  import { onMount } from 'svelte';
  import { auffrischen, Icon, person } from '$kern';
  import Balken from './Balken.svelte';
  import { satz, uebersichtLaden } from './daten.svelte.js';

  let { modul } = $props();

  const ZEITRAEUME = [
    { tage: 7, text: '7 Tage' },
    { tage: 30, text: '30 Tage' },
    { tage: 90, text: '3 Monate' }
  ];

  let tage = $state(30);
  let daten = $state(null);
  let fehler = $state(null);
  let nummer = 0;

  async function laden() {
    const meine = ++nummer;
    try {
      const r = await uebersichtLaden(tage);
      if (meine !== nummer) return;
      daten = r;
      fehler = null;
    } catch (e) {
      if (meine === nummer) fehler = e.message;
    }
  }

  onMount(() => auffrischen(laden));

  function waehlen(t) {
    tage = t;
    laden();
  }

  const danke = $derived(
    daten ? daten.personen.filter((p) => daten.uebernommen[p.id] > 0).map((p) => ({ p, n: daten.uebernommen[p.id] })) : []
  );
  const andere = (p) => daten.personen.find((x) => x.id !== p.id);
</script>

<div class="hn-segment" role="group" aria-label="Zeitraum" style="margin-bottom: var(--space-4); max-width: 360px">
  {#each ZEITRAEUME as z (z.tage)}
    <button type="button" aria-pressed={tage === z.tage} onclick={() => waehlen(z.tage)}>{z.text}</button>
  {/each}
</div>

{#if fehler}
  <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">{modul.name} lässt sich nicht laden</div>
      <div class="ws-alert__body">{fehler}</div>
    </div>
    <button class="ws-btn ws-btn--sm" onclick={laden}><Icon name="refresh" />Erneut</button>
  </div>
{/if}

{#if !daten}
  {#if !fehler}<p class="ws-muted" aria-busy="true">Lädt …</p>{/if}
{:else}
  <div class="hn-grid">
    <section class="ws-card hn-vt-karte" aria-live="polite">
      <p class="hn-vt-satz">{satz(daten.einschaetzung)}</p>
      <Balken je={daten.gesamt} personen={daten.personen} gross label="Gesamt" />
      {#each danke as { p, n } (p.id)}
        <p class="ws-subtle">
          <Icon name="heart" klasse="hn-vt-herz" />
          {p.name} hat {n === 1 ? 'eine Aufgabe' : `${n} Aufgaben`} von {andere(p)?.name ?? 'jemand anderem'} übernommen.
        </p>
      {/each}
    </section>

    <section class="hn-section">
      <div class="hn-section__head"><h2><Icon name="scale" />Nach Bereich</h2></div>
      <div class="ws-list">
        {#each daten.bereiche as b (b.bereich)}
          <div class="ws-list-item ws-list-item--plain hn-vt-zeile">
            <span class="ws-avatar ws-avatar--neutral" aria-hidden="true"><Icon name={b.icon} /></span>
            <div class="hn-vt-zeile__body">
              <span class="ws-list-item__title">{b.bereich}</span>
              <Balken je={b.je} personen={daten.personen} label={b.bereich} />
            </div>
            <span></span>
          </div>
        {:else}
          <div class="ws-empty ws-empty--inline">
            <Icon name="scale" />
            <div>
              <div class="ws-empty__title">Noch nichts abgehakt.</div>
              <div class="ws-empty__text">Sobald ihr Aufgaben abhakt, kocht, plant oder einkauft, steht es hier.</div>
            </div>
          </div>
        {/each}
      </div>
    </section>
  </div>
  <p class="ws-subtle" style="margin-top: var(--space-4)">
    Gezählt wird, wer etwas abgehakt hat: Haushaltsaufgaben, gegossene Pflanzen, „Heute gekocht“, Tage im Wochenplan und
    Einkäufe (ein Tag mit abgehakten Einträgen zählt als einer). Jedes Abhaken zählt gleich viel, deshalb lieber auf die
    Bereiche schauen als auf die Summe. Kein Wettbewerb, nur fürs Bauchgefühl.
  </p>
{/if}

<style>
  .hn-vt-karte { display: flex; flex-direction: column; gap: var(--space-3); }
  .hn-vt-satz { font: 600 18px/26px var(--font-sans); }
  .hn-vt-karte p.ws-subtle { display: flex; align-items: center; gap: var(--space-2); }
  .hn-vt-karte :global(.hn-vt-herz) { width: 16px; height: 16px; color: var(--highlight-text); flex: none; }
  .hn-vt-zeile { grid-template-columns: auto 1fr; padding-right: var(--space-4); }
  .hn-vt-zeile > span:last-child { display: none; }
  .hn-vt-zeile__body { display: flex; flex-direction: column; gap: var(--space-1); padding: var(--space-2) 0; min-width: 0; }
</style>
