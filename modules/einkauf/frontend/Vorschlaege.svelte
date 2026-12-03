<script>
  // Zutaten aus dem Wochenplan übernehmen: vorausgewählt ist, was noch nicht auf der Liste steht und nicht Grundvorrat ist
  import { datum, Icon, Sheet } from '$kern';
  import { einkauf, uebernehmenAusPlan, vorschlaegeLaden } from './daten.svelte.js';

  let antwort = $state(null);
  let gewaehlt = $state({});
  let fehler = $state(null);
  let laeuft = $state(false);

  $effect(() => {
    const p = einkauf.plan;
    if (!p) return;
    antwort = null;
    fehler = null;
    vorschlaegeLaden(p.von, p.bis)
      .then((r) => {
        if (einkauf.plan !== p) return;
        antwort = r;
        gewaehlt = Object.fromEntries(r.zutaten.map((z, i) => [i, !z.schon_drauf && !z.vorrat]));
      })
      .catch((f) => (fehler = f.message));
  });

  const offenLesen = () => !!einkauf.plan;
  const offenSetzen = (v) => {
    if (!v) einkauf.plan = null;
  };

  const anzahl = $derived(Object.values(gewaehlt).filter(Boolean).length);
  const zeitraum = $derived(
    einkauf.plan ? `${datum.fmtKurz(datum.ausIso(einkauf.plan.von))} bis ${datum.fmtKurz(datum.ausIso(einkauf.plan.bis))}` : ''
  );

  function alle(an) {
    gewaehlt = Object.fromEntries(antwort.zutaten.map((_, i) => [i, an]));
  }

  async function los() {
    if (laeuft || !anzahl) return;
    laeuft = true;
    fehler = null;
    try {
      await uebernehmenAusPlan(
        antwort.zutaten.filter((_, i) => gewaehlt[i]).map((z) => ({ name: z.name, menge: z.menge, quelle: z.quellen.join(', ') }))
      );
      einkauf.plan = null;
    } catch (f) {
      fehler = f.message;
    } finally {
      laeuft = false;
    }
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel="Aus dem Wochenplan">
  {#if einkauf.plan}
    <p class="ws-subtle">Zutaten der geplanten Gerichte, {zeitraum}. Gleiche Zutaten sind zusammengezählt.</p>
    {#if fehler}
      <div class="ws-alert ws-alert--danger" role="alert">
        <Icon name="circle-x" />
        <div><div class="ws-alert__body">{fehler}</div></div>
      </div>
    {/if}
    {#if !antwort && !fehler}
      <p class="ws-muted" aria-busy="true">Lädt …</p>
    {:else if antwort && !antwort.anbieter}
      <p>Der Wochenplan ist ausgeschaltet. Einschalten unter „Mehr“ (Modul Essen).</p>
    {:else if antwort && !antwort.zutaten.length}
      <div class="ws-empty ws-empty--inline">
        <Icon name="essen" />
        <div>
          <div class="ws-empty__title">Keine Zutaten gefunden.</div>
          <div class="ws-empty__text">Im <a href="/essen/plan">Wochenplan</a> ist in dieser Zeit nichts geplant, oder die Gerichte haben keine Zutaten.</div>
        </div>
      </div>
    {:else if antwort}
      <div class="ws-row">
        <button class="ws-btn ws-btn--sm" onclick={() => alle(true)}>Alle</button>
        <button class="ws-btn ws-btn--sm" onclick={() => alle(false)}>Keine</button>
      </div>
      <div class="ws-list hn-vorschlaege">
        {#each antwort.zutaten as z, i (i)}
          <div class="ws-list-item" data-done={!gewaehlt[i]}>
            <button class="ws-check" role="checkbox" aria-checked={!!gewaehlt[i]} aria-label="{z.name} übernehmen" onclick={() => (gewaehlt[i] = !gewaehlt[i])}>
              <span class="ws-check__box"><Icon name="check" /></span>
            </button>
            <button class="ws-list-item__body" onclick={() => (gewaehlt[i] = !gewaehlt[i])}>
              <span class="ws-list-item__title">{#if z.menge}<span class="ws-mono">{z.menge}</span>{' '}{/if}{z.name}</span>
              <span class="ws-list-item__meta">
                {#if z.schon_drauf}<span class="ws-badge ws-badge--info">steht schon drauf</span>{/if}
                {#if z.vorrat}<span class="ws-badge">meist im Haus</span>{/if}
                <span>{z.quellen.join(', ')}</span>
              </span>
            </button>
            <span></span>
          </div>
        {/each}
      </div>
    {/if}
    <div class="hn-sheet__foot">
      <button type="button" class="ws-btn" onclick={() => (einkauf.plan = null)}>Abbrechen</button>
      <button type="button" class="ws-btn ws-btn--primary" disabled={laeuft || !anzahl} onclick={los}
        ><Icon name="cart" />{anzahl === 1 ? '1 Zutat übernehmen' : `${anzahl} Zutaten übernehmen`}</button
      >
    </div>
  {/if}
</Sheet>

<style>
  .hn-vorschlaege { max-height: 50dvh; overflow: auto; }
  .hn-vorschlaege .ws-mono { color: var(--ink-muted); font-size: 13px; }
</style>
