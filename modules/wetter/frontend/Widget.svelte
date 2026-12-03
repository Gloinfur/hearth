<script>
  // Kleine Wetterkarte für „Heute“: jetzt, heute min/max, Regen, ggf. Hinweis (Schirm, Glätte)
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import { beobachten, grad, hinweis, wetter, zustand } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const d = $derived(wetter.daten);
  const jetzt = $derived(d?.aktuell ? zustand(d.aktuell.code, d.aktuell.tag) : null);
  const heute = $derived(d?.tage?.[0] ?? null);
  const tipp = $derived(hinweis(d));
</script>

<section class="hn-section">
  <div class="hn-section__head">
    <h2><Icon name={jetzt?.icon ?? 'wolke-sonne'} />Wetter{#if d?.ort} <span class="ws-subtle">{d.ort.name}</span>{/if}</h2>
    <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="/{modul.id}">7 Tage<Icon name="chevron" /></a>
  </div>
  {#if !wetter.geladen}
    <p class="ws-muted" aria-busy="true">Lädt …</p>
  {:else if wetter.fehler}
    <p class="ws-subtle">{modul.name}: {wetter.fehler}</p>
  {:else if !d?.ort}
    <div class="ws-list">
      <div class="ws-empty ws-empty--inline">
        <Icon name="map-pin" />
        <div>
          <div class="ws-empty__title">Noch kein Ort gewählt.</div>
          <div class="ws-empty__text"><a href="/{modul.id}">Ort wählen</a></div>
        </div>
      </div>
    </div>
  {:else if d.aktuell}
    <a class="ws-card hn-wetter-kurz" href="/{modul.id}">
      <Icon name={jetzt.icon} klasse="hn-wetter-kurz__icon" />
      <span class="hn-wetter-kurz__temp ws-mono">{grad(d.aktuell.temperatur)}</span>
      <span class="hn-wetter-kurz__text">
        <span>{jetzt.text}</span>
        <span class="ws-subtle">
          {#if heute}{grad(heute.min)} bis {grad(heute.max)}{#if heute.regen} · Regen {heute.regen} %{/if}{/if}
        </span>
      </span>
      {#if tipp}<span class="ws-badge ws-badge--warning hn-wetter-kurz__tipp">{tipp}</span>{/if}
    </a>
    {#if d.fehler}<p class="ws-subtle">Letzter Stand, {d.fehler}</p>{/if}
  {:else}
    <p class="ws-subtle">{d.fehler ?? 'Noch keine Vorhersage.'}</p>
  {/if}
</section>

<style>
  .hn-wetter-kurz { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-3); color: inherit; text-decoration: none; }
  .hn-wetter-kurz:hover { background: var(--surface-2); }
  .hn-wetter-kurz :global(.hn-wetter-kurz__icon) { width: 36px; height: 36px; color: var(--accent-text); }
  .hn-wetter-kurz__temp { font-size: 28px; line-height: 32px; }
  .hn-wetter-kurz__text { display: flex; flex-direction: column; }
  .hn-wetter-kurz__tipp { margin-left: auto; }
</style>
