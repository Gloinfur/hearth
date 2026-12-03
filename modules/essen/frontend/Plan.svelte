<script>
  // /essen/plan: Wochenplan Mo–So. Tag antippen = Gericht wählen (oder freier Text), Zufall füllt leere Tage.
  import { onMount } from 'svelte';
  import { auffrischen, Avatar, datum, Icon, person, uhr, zustand } from '$kern';
  import Auswahl from './Auswahl.svelte';
  import Merkmale from './Merkmale.svelte';
  import { einkaufAktiv, essen, finden, iso, leereTageFuellen, plan, wocheLaden, wocheSetzen, wochenStart, WOCHENTAGE } from './daten.svelte.js';

  onMount(() => auffrischen(wocheLaden));

  const tage = $derived(
    Array.from({ length: 7 }, (_, i) => {
      const d = datum.plusTage(plan.woche, i);
      const t = iso(d);
      const e = plan.tage[t] ?? null;
      return { d, t, e, g: e?.gericht_id != null ? finden(e.gericht_id) : null, heute: t === uhr.tag, vorbei: t < uhr.tag };
    })
  );
  const ende = $derived(datum.plusTage(plan.woche, 6));
  const dieseWoche = $derived(iso(plan.woche) === iso(wochenStart(datum.ausIso(uhr.tag))));
  const frei = $derived(tage.filter((x) => !x.vorbei && !x.e).length);
  const vorbei = $derived(tage.every((x) => x.vorbei));
  // Einkaufsliste: ab heute (diese Woche) bzw. die ganze gezeigte Woche
  const einkaufVon = $derived(dieseWoche ? uhr.tag : iso(plan.woche));
  const mitGericht = $derived(tage.filter((x) => x.t >= einkaufVon && x.g).length);
  const zeitraum = $derived(
    `${plan.woche.toLocaleDateString('de-DE', { day: 'numeric', month: plan.woche.getMonth() === ende.getMonth() ? undefined : 'short' })}–${ende.toLocaleDateString('de-DE', { day: 'numeric', month: 'short' })}`
  );
</script>

<div class="hn-toolbar hn-kal-toolbar">
  <div class="hn-kal-nav">
    <button class="ws-btn ws-btn--icon" aria-label="Vorige Woche" onclick={() => wocheSetzen(datum.plusTage(plan.woche, -7))}><Icon name="chevron-left" /></button>
    <button class="ws-btn" disabled={dieseWoche} onclick={() => wocheSetzen(wochenStart(datum.heute()))}>Diese Woche</button>
    <button class="ws-btn ws-btn--icon" aria-label="Nächste Woche" onclick={() => wocheSetzen(datum.plusTage(plan.woche, 7))}><Icon name="chevron" /></button>
  </div>
  <div class="hn-kal-titel">{zeitraum}</div>
</div>

<div class="hn-toolbar">
  <button class="ws-btn" disabled={vorbei || !frei || !essen.gerichte.length || plan.beschaeftigt} onclick={leereTageFuellen}
    ><Icon name="dice" />Leere Tage füllen</button
  >
  {#if einkaufAktiv(zustand.module)}
    <a
      class="ws-btn ws-btn--primary"
      class:hn-aus={!mitGericht}
      aria-disabled={!mitGericht}
      href={mitGericht ? `/einkauf?von=${einkaufVon}&bis=${iso(ende)}` : undefined}
      style="text-decoration: none"><Icon name="cart" />Zutaten auf die Einkaufsliste</a
    >
  {/if}
</div>

{#if plan.fehler}
  <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">Wochenplan lässt sich nicht laden</div>
      <div class="ws-alert__body">{plan.fehler}</div>
    </div>
    <button class="ws-btn ws-btn--sm" onclick={wocheLaden}><Icon name="refresh" />Erneut</button>
  </div>
{/if}

{#if !plan.wocheGeladen}
  <p class="ws-muted" aria-busy="true">Lädt …</p>
{:else}
  <div class="ws-list">
    {#each tage as x (x.t)}
      <div class="ws-list-item hn-plan-tag" class:hn-plan-tag--heute={x.heute} data-done={x.vorbei && !!x.e}>
        <span class="hn-plan-datum" aria-hidden="true">
          <span>{WOCHENTAGE[(x.d.getDay() + 6) % 7].slice(0, 2)}</span>
          <small>{x.d.getDate()}.{x.d.getMonth() + 1}.</small>
        </span>
        <button class="ws-list-item__body" aria-label="{WOCHENTAGE[(x.d.getDay() + 6) % 7]}, {datum.fmtKurz(x.d)}: {x.e ? x.e.name : 'noch frei'}. Ändern" onclick={() => (plan.auswahl = x.t)}>
          {#if x.e}
            <span class="ws-list-item__title">{x.e.name}</span>
            <span class="ws-list-item__meta">
              {#if x.heute}<span class="ws-badge ws-badge--accent">heute</span>{/if}
              {#if x.g}<Merkmale gericht={x.g} />{:else if x.e.gericht_geloescht}<span>nicht mehr in der Sammlung</span>{/if}
            </span>
          {:else}
            <span class="ws-list-item__title ws-muted">{x.vorbei ? '–' : 'Noch frei'}</span>
            {#if x.heute}<span class="ws-list-item__meta"><span class="ws-badge ws-badge--accent">heute</span></span>{/if}
          {/if}
        </button>
        <div class="ws-list-item__side">
          {#if x.e}<Avatar person={person(x.e.von)} groesse="sm" />{/if}
          {#if x.g}
            <button class="ws-btn ws-btn--ghost ws-btn--icon" aria-label="Rezept und Zutaten: {x.g.name}" onclick={() => (essen.detail = x.g.id)}
              ><Icon name="info" /></button
            >
          {/if}
        </div>
      </div>
    {/each}
  </div>
  <p class="ws-subtle" style="margin-top: var(--space-3)">
    Tag antippen, um ein Gericht zu wählen oder etwas anderes einzutragen. „Leere Tage füllen“ würfelt wie „Was kochen wir?“.
  </p>
{/if}

<Auswahl />

<style>
  .hn-plan-datum { width: 44px; display: flex; flex-direction: column; align-items: center; line-height: 1.1; font-weight: 600; }
  .hn-plan-datum small { font: 400 12px/16px var(--font-mono); color: var(--ink-subtle); }
  .hn-plan-tag--heute .hn-plan-datum { color: var(--accent-text); }
  .hn-plan-tag { min-height: 56px; }
  .hn-aus { opacity: 0.5; pointer-events: none; }
</style>
