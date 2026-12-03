<script>
  // Wandtablet: Wetter jetzt (groß), heute min/max, die nächsten Stunden in 3-Stunden-Schritten, Hinweis
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import { beobachten, grad, hinweis, uhrzeit, wetter, zustand } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const d = $derived(wetter.daten);
  const jetzt = $derived(d?.aktuell ? zustand(d.aktuell.code, d.aktuell.tag) : null);
  const heute = $derived(d?.tage?.[0] ?? null);
  const spaeter = $derived((d?.stunden ?? []).filter((_, i) => i > 0 && i % 3 === 0).slice(0, 5));
  const tipp = $derived(hinweis(d));
</script>

{#if d?.ort && d.aktuell}
  <section class="hn-wand-karte" aria-label="Wetter">
    <div class="hn-wand-karte__kopf"><Icon name="map-pin" />{d.ort.name}</div>
    <div class="hn-ww-jetzt">
      <Icon name={jetzt.icon} klasse="hn-ww-icon" />
      <span class="hn-ww-temp ws-mono">{grad(d.aktuell.temperatur)}</span>
      <span class="hn-ww-text">
        <span class="hn-wand-zeile">{jetzt.text}</span>
        {#if heute}<span class="hn-wand-klein">{grad(heute.min)} bis {grad(heute.max)}{#if heute.regen} · Regen {heute.regen} %{/if}</span>{/if}
      </span>
    </div>
    {#if tipp}<div class="hn-wand-zeile hn-ww-tipp"><Icon name="info" />{tipp}</div>{/if}
    {#if spaeter.length}
      <div class="hn-ww-stunden">
        {#each spaeter as s (s.zeit)}
          {@const z = zustand(s.code, s.tag)}
          <div title={z.text}>
            <span class="ws-mono">{uhrzeit(s.zeit)}</span>
            <Icon name={z.icon} />
            <span class="ws-mono">{grad(s.temperatur)}</span>
          </div>
        {/each}
      </div>
    {/if}
  </section>
{:else if wetter.geladen && !d?.ort}
  <section class="hn-wand-karte">
    <div class="hn-wand-karte__kopf"><Icon name="wolke-sonne" />{modul.name}</div>
    <p class="hn-wand-leer">Noch kein Ort gewählt (in der App unter {modul.name}).</p>
  </section>
{/if}

<style>
  .hn-ww-jetzt { display: flex; align-items: center; gap: clamp(12px, 2vw, 24px); flex-wrap: wrap; }
  .hn-ww-jetzt :global(.hn-ww-icon) { width: clamp(56px, 7vw, 96px); height: clamp(56px, 7vw, 96px); color: var(--accent-text); }
  .hn-ww-temp { font-size: clamp(48px, 7vw, 96px); line-height: 1; font-weight: 500; }
  .hn-ww-text { display: flex; flex-direction: column; gap: 4px; }
  .hn-ww-tipp { display: flex; align-items: center; gap: var(--space-2); color: var(--warning); }
  .hn-ww-tipp :global(.ws-icon) { width: 1em; height: 1em; }
  .hn-ww-stunden { display: flex; justify-content: space-between; gap: var(--space-2); font-size: var(--wand-normal); }
  .hn-ww-stunden > div { display: flex; flex-direction: column; align-items: center; gap: 4px; }
  .hn-ww-stunden > div > span:first-child { color: var(--ink-subtle); font-size: 0.8em; }
  .hn-ww-stunden :global(.ws-icon) { width: 1.4em; height: 1.4em; color: var(--ink-muted); }
</style>
