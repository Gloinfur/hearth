<script>
  // Sheet „Was gibt es am …?“: Gericht aus der Sammlung wählen, würfeln oder freien Text eintragen
  import { datum, Icon, Sheet } from '$kern';
  import { essen, gefiltert, plan, planen, planFreigeben, vorschlagen, WOCHENTAGE } from './daten.svelte.js';

  const tag = $derived(plan.auswahl);
  const eintrag = $derived(tag ? (plan.tage[tag] ?? null) : null);
  const titel = $derived.by(() => {
    if (!tag) return '';
    const d = datum.ausIso(tag);
    return `${WOCHENTAGE[(d.getDay() + 6) % 7]}, ${d.toLocaleDateString('de-DE', { day: 'numeric', month: 'long' })}`;
  });

  let suche = $state('');
  let text = $state('');
  let fehler = $state(null);
  let laeuft = $state(false);

  $effect(() => {
    if (!tag) return;
    suche = '';
    text = plan.tage[tag]?.gericht_id == null ? (plan.tage[tag]?.text ?? '') : '';
    fehler = null;
  });

  const treffer = $derived(gefiltert(essen.gerichte, { favorit: false, schnell: false, vegetarisch: false, suche }));

  const offenLesen = () => !!tag;
  const offenSetzen = (v) => {
    if (!v) plan.auswahl = null;
  };

  async function waehlen(daten) {
    if (laeuft) return;
    laeuft = true;
    fehler = null;
    try {
      await planen(tag, daten);
      plan.auswahl = null;
    } catch (e) {
      fehler = e.message;
    } finally {
      laeuft = false;
    }
  }

  function zufall() {
    const id = vorschlagen(treffer.length ? treffer : essen.gerichte, eintrag?.gericht_id ?? null);
    if (id != null) waehlen({ gericht_id: id });
  }

  function eintragen(ev) {
    ev.preventDefault();
    if (text.trim()) waehlen({ text: text.trim() });
  }

  async function freigeben() {
    try {
      await planFreigeben(tag);
      plan.auswahl = null;
    } catch (e) {
      fehler = e.message;
    }
  }

  const SCHNELL = ['Reste', 'Auswärts essen', 'Pizza bestellen'];
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel="Was gibt es am {titel}?">
  {#if tag}
    {#if essen.gerichte.length}
      <div class="hn-auswahl-kopf">
        <input class="ws-input" type="search" placeholder="Gericht oder Zutat suchen" aria-label="Gericht oder Zutat suchen" bind:value={suche} />
        <button class="ws-btn" disabled={laeuft || !treffer.length} onclick={zufall}><Icon name="dice" />Zufall</button>
      </div>
      <div class="ws-list hn-auswahl-liste">
        {#each treffer as g (g.id)}
          <button class="ws-list-item hn-auswahl-zeile" aria-pressed={eintrag?.gericht_id === g.id} disabled={laeuft} onclick={() => waehlen({ gericht_id: g.id })}>
            <span class="ws-avatar ws-avatar--neutral" aria-hidden="true"><Icon name={eintrag?.gericht_id === g.id ? 'check' : 'essen'} /></span>
            <span class="ws-list-item__body">
              <span class="ws-list-item__title">{g.name}</span>
              <span class="ws-list-item__meta">
                {#if g.charlotte_favorit}<span class="ws-badge ws-badge--highlight hn-status"><Icon name="star" />Charlotte</span>{/if}
                <span>{g.gekocht_heute ? 'heute gekocht' : g.tage_seit == null ? 'noch nie gekocht' : `zuletzt ${datum.relTag(-g.tage_seit)}`}</span>
              </span>
            </span>
          </button>
        {:else}
          <div class="ws-empty ws-empty--inline"><Icon name="search" /><div class="ws-empty__title">Kein Gericht gefunden.</div></div>
        {/each}
      </div>
    {:else}
      <p class="ws-subtle">Noch keine Gerichte gesammelt. <a href="/essen">Gerichte anlegen</a> oder hier etwas eintragen.</p>
    {/if}

    <form class="ws-field" onsubmit={eintragen}>
      <label class="ws-label" for="es-plan-text">Oder etwas anderes</label>
      <div class="hn-auswahl-kopf">
        <input class="ws-input" id="es-plan-text" maxlength="80" autocomplete="off" placeholder="z. B. Reste, bei Oma" bind:value={text} />
        <button type="submit" class="ws-btn" disabled={laeuft || !text.trim()}>Eintragen</button>
      </div>
      <div class="ws-row">
        {#each SCHNELL as s (s)}
          <button type="button" class="ws-btn ws-btn--sm" disabled={laeuft} onclick={() => waehlen({ text: s })}>{s}</button>
        {/each}
      </div>
    </form>

    {#if fehler}
      <div class="ws-alert ws-alert--danger" role="alert">
        <Icon name="circle-x" />
        <div><div class="ws-alert__body">{fehler}</div></div>
      </div>
    {/if}

    <div class="hn-sheet__foot">
      {#if eintrag}
        <button type="button" class="ws-btn ws-btn--ghost hn-links" onclick={freigeben}>Tag freigeben</button>
      {/if}
      <button type="button" class="ws-btn" onclick={() => (plan.auswahl = null)}>Schließen</button>
    </div>
  {/if}
</Sheet>

<style>
  .hn-auswahl-kopf { display: flex; gap: var(--space-2); }
  .hn-auswahl-kopf .ws-input { flex: 1; }
  .hn-auswahl-liste { max-height: 40dvh; overflow: auto; }
  .hn-auswahl-zeile { width: 100%; background: none; border: 0; border-bottom: 1px solid var(--border); color: inherit; font: inherit; text-align: left; cursor: pointer; padding-left: var(--space-3); }
  .hn-auswahl-zeile:hover { background: var(--surface-2); }
  .hn-auswahl-zeile[aria-pressed='true'] { background: var(--accent-bg); }
  .hn-auswahl-zeile .ws-list-item__body { cursor: inherit; }
</style>
