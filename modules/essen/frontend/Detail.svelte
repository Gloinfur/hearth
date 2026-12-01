<script>
  // Details eines Gerichts: Merkmale, eigene Bewertung, Zutaten, Rezept, „zuletzt gekocht“ mit Verlauf
  import { Avatar, datum, Icon, person, Sheet, zustand } from '$kern';
  import Merkmale from './Merkmale.svelte';
  import { alsDatum, bewerten, essen, favoritSetzen, finden, gekocht, verlauf, wertung, WERTUNGEN } from './daten.svelte.js';

  const g = $derived(essen.detail != null ? finden(essen.detail) : null);
  const meine = $derived(g ? (g.bewertungen[zustand.ich] ?? null) : null);
  const andere = $derived(zustand.personen.filter((p) => p.id !== zustand.ich));

  let eintraege = $state([]);
  let verlaufFehler = $state(null);

  const offenLesen = () => !!g;
  const offenSetzen = (v) => {
    if (!v) essen.detail = null;
  };

  // Verlauf neu laden, wenn sich „zuletzt gekocht“ ändert
  $effect(() => {
    if (!g) return;
    g.zuletzt_gekocht; // Abhängigkeit
    g.anzahl_gekocht;
    verlauf(g)
      .then((v) => ((eintraege = v), (verlaufFehler = null)))
      .catch((f) => (verlaufFehler = f.message));
  });

  function bearbeiten() {
    const gericht = g;
    essen.detail = null;
    essen.formular = { gericht };
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel={g?.name ?? ''}>
  {#if g}
    <div class="ws-row">
      <button
        class="ws-btn ws-btn--sm hn-fav"
        aria-pressed={g.charlotte_favorit}
        onclick={() => favoritSetzen(g, !g.charlotte_favorit)}
        ><Icon name="star" />{g.charlotte_favorit ? 'Charlotte-Favorit' : 'Als Charlotte-Favorit markieren'}</button
      >
      <Merkmale gericht={g} favorit={false} />
    </div>
    {#if g.beschreibung}<p>{g.beschreibung}</p>{/if}

    <fieldset class="ws-field hn-fieldset">
      <legend class="ws-label">Wie schmeckt es dir?</legend>
      <div class="hn-segment">
        {#each WERTUNGEN as w (w.wert)}
          <button type="button" aria-pressed={meine === w.wert} onclick={() => bewerten(g, meine === w.wert ? null : w.wert)}>
            <Icon name={w.icon} />{w.text}
          </button>
        {/each}
      </div>
      {#each andere as p (p.id)}
        {@const w = wertung(g.bewertungen[p.id])}
        <div class="ws-row ws-subtle">
          <Avatar person={p} groesse="sm" />
          {#if w}{p.name}: <span class="ws-badge hn-status {w.klasse}"><Icon name={w.icon} />{w.text}</span>{:else}{p.name} hat noch nicht bewertet.{/if}
        </div>
      {/each}
    </fieldset>

    <div class="ws-label">Zutaten</div>
    {#if g.zutaten.length}
      <ul class="hn-zutaten">
        {#each g.zutaten as z, i (i)}
          <li><span class="ws-mono">{z.menge}</span><span>{z.name}</span></li>
        {/each}
      </ul>
    {:else}
      <p class="ws-subtle">Keine Zutaten eingetragen.</p>
    {/if}

    {#if g.rezept}
      <div class="ws-label">Rezept</div>
      <p class="hn-rezept">{g.rezept}</p>
    {/if}

    <div class="ws-label">Gekocht {#if g.anzahl_gekocht}<span class="ws-count">{g.anzahl_gekocht}×</span>{/if}</div>
    {#if verlaufFehler}
      <p class="ws-subtle">{verlaufFehler}</p>
    {:else if eintraege.length === 0}
      <p class="ws-subtle">Noch nie gekocht.</p>
    {:else}
      <ul class="hn-log">
        {#each eintraege as l, i (i)}
          <li>
            <Avatar person={person(l.person)} groesse="sm" />{person(l.person)?.name ?? l.person} hat gekocht
            <time datetime={l.datum}>{datum.fmtDatum(alsDatum(l.datum))}</time>
          </li>
        {/each}
      </ul>
    {/if}

    <div class="hn-sheet__foot">
      <button type="button" class="ws-btn ws-btn--ghost" onclick={bearbeiten}>Bearbeiten</button>
      <button type="button" class="ws-btn ws-btn--primary" disabled={essen.beschaeftigt} onclick={() => gekocht(g)}>
        <Icon name={g.gekocht_heute ? 'undo' : 'check'} />{g.gekocht_heute ? 'Zurücknehmen' : 'Heute gekocht'}
      </button>
    </div>
  {/if}
</Sheet>

<style>
  .hn-zutaten { margin: 0; padding: 0; list-style: none; display: grid; grid-template-columns: auto 1fr; gap: var(--space-1) var(--space-3); }
  .hn-zutaten li { display: contents; }
  .hn-zutaten .ws-mono { text-align: right; color: var(--ink-muted); font-size: 13px; }
  .hn-rezept { white-space: pre-line; }
</style>
