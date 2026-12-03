<script>
  // /essen: Sammlung der Gerichte mit Suche, Filtern (Charlotte-Favorit, schnell, vegetarisch) und „Was kochen wir?“
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import Detail from './Detail.svelte';
  import Formular from './Formular.svelte';
  import Idee from './Idee.svelte';
  import Plan from './Plan.svelte';
  import Zeile from './Zeile.svelte';
  import { beobachten, essen, filterAktiv, filterZuruecksetzen, finden, gefiltert, laden, vorschlagen } from './daten.svelte.js';

  let { modul, pfad = '' } = $props();

  onMount(beobachten);

  const planSeite = $derived(pfad.startsWith('plan'));

  const liste = $derived(gefiltert());
  const idee = $derived(essen.idee != null ? finden(essen.idee) : null);

  const FILTER = [
    { key: 'favorit', text: 'Charlotte-Favorit', icon: 'star', klasse: 'hn-fav' },
    { key: 'schnell', text: 'Schnell', icon: 'flame', klasse: '' },
    { key: 'vegetarisch', text: 'Vegetarisch', icon: 'leaf', klasse: '' }
  ];

  // Vorschlag schließen, wenn er nach einer Filteränderung nicht mehr dazu passt
  $effect(() => {
    if (essen.idee != null && !liste.some((g) => g.id === essen.idee)) essen.idee = null;
  });

  function wuerfeln() {
    essen.idee = vorschlagen(liste, essen.idee);
  }
</script>

<div class="ws-tabs" role="tablist" aria-label={modul.name}>
  <a class="ws-tab" role="tab" href="/essen" aria-selected={!planSeite}><Icon name="essen" />Gerichte</a>
  <a class="ws-tab" role="tab" href="/essen/plan" aria-selected={planSeite}><Icon name="calendar" />Wochenplan</a>
</div>

{#if planSeite}
  <Plan />
{:else}
<div class="hn-toolbar">
  <button class="ws-btn" onclick={wuerfeln} disabled={!liste.length}><Icon name="dice" />Was kochen wir?</button>
  <button class="ws-btn ws-btn--primary" onclick={() => (essen.formular = { gericht: null })}><Icon name="plus" />Neues Gericht</button>
</div>

<div class="hn-filter">
  <label class="hn-suche">
    <Icon name="search" />
    <input class="ws-input" type="search" placeholder="Gericht oder Zutat suchen" aria-label="Gericht oder Zutat suchen" bind:value={essen.filter.suche} />
  </label>
  <div class="ws-row" role="group" aria-label="Filter">
    {#each FILTER as f (f.key)}
      <button class="ws-btn ws-btn--sm {f.klasse}" aria-pressed={essen.filter[f.key]} onclick={() => (essen.filter[f.key] = !essen.filter[f.key])}
        ><Icon name={f.icon} />{f.text}</button
      >
    {/each}
  </div>
</div>

{#if essen.fehler}
  <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">{modul.name} lässt sich nicht laden</div>
      <div class="ws-alert__body">{essen.fehler}</div>
    </div>
    <button class="ws-btn ws-btn--sm" onclick={laden}><Icon name="refresh" />Erneut</button>
  </div>
{/if}

{#if idee}
  <section class="hn-section" style="margin-bottom: var(--space-4)" aria-live="polite">
    <div class="hn-section__head">
      <h2><Icon name="dice" />Was kochen wir?</h2>
      {#if filterAktiv()}<span class="ws-subtle">aus den gefilterten Gerichten</span>{/if}
      <button class="ws-btn ws-btn--ghost ws-btn--sm ws-btn--icon hn-more" aria-label="Vorschlag schließen" onclick={() => (essen.idee = null)}
        ><Icon name="x" /></button
      >
    </div>
    <Idee gericht={idee} andere={wuerfeln} anzahl={liste.length} />
  </section>
{/if}

{#if !essen.geladen}
  <p class="ws-muted" aria-busy="true">Lädt …</p>
{:else}
  <div class="ws-list">
    {#if liste.length}
      <div class="ws-list__group">
        <Icon name="essen" />{filterAktiv() ? 'Gefunden' : 'Alle Gerichte'}<span class="ws-count">{liste.length}</span>
      </div>
    {/if}
    {#each liste as g (g.id)}
      <Zeile gericht={g} />
    {:else}
      <div class="ws-empty">
        <Icon name="essen" />
        {#if essen.gerichte.length}
          <div class="ws-empty__title">Kein Gericht passt zu den Filtern.</div>
          <button class="ws-btn ws-btn--sm" onclick={filterZuruecksetzen}>Filter zurücksetzen</button>
        {:else}
          <div class="ws-empty__title">Noch keine Gerichte gesammelt.</div>
          <div class="ws-empty__text">Leg die Gerichte an, die allen schmecken. Zutaten und Rezept kannst du später ergänzen.</div>
        {/if}
      </div>
    {/each}
  </div>
  {#if liste.length}
    <p class="ws-subtle" style="margin-top: var(--space-3)">
      „Was kochen wir?“ schlägt Charlotte-Favoriten und Gerichte, die euch schmecken, öfter vor, kürzlich Gekochtes seltener.
    </p>
  {/if}
{/if}
{/if}

<Detail />
<Formular />

<style>
  .hn-filter { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-3); margin-bottom: var(--space-4); }
  .hn-suche { position: relative; flex: 1 1 220px; max-width: 360px; }
  .hn-suche :global(.ws-icon) { position: absolute; left: var(--space-2); top: 50%; transform: translateY(-50%); width: 16px; height: 16px; color: var(--ink-subtle); pointer-events: none; }
  .hn-suche .ws-input { padding-left: 30px; }
</style>
