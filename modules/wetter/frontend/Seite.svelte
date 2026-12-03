<script>
  // /wetter: jetzt, die nächsten 24 Stunden, 7 Tage; Ort wählen
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import Ortswahl from './Ortswahl.svelte';
  import { beobachten, grad, hinweis, neuLaden, tagName, uhrzeit, wetter, zustand } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const d = $derived(wetter.daten);
  const jetzt = $derived(d?.aktuell ? zustand(d.aktuell.code, d.aktuell.tag) : null);
  const tipp = $derived(hinweis(d));
  const stand = $derived(d?.abgerufen ? new Date(d.abgerufen).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) : null);
</script>

{#if !wetter.geladen}
  <p class="ws-muted" aria-busy="true">Lädt …</p>
{:else if wetter.fehler}
  <div class="ws-alert ws-alert--danger" role="alert">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">{modul.name} lässt sich nicht laden</div>
      <div class="ws-alert__body">{wetter.fehler}</div>
    </div>
  </div>
{:else if !d?.ort}
  <div class="ws-card ws-empty">
    <Icon name="map-pin" />
    <div class="ws-empty__title">Noch kein Ort gewählt.</div>
    <div class="ws-empty__text">Für welchen Ort soll Hearth das Wetter zeigen? Der Ort gilt für alle Geräte.</div>
    <button class="ws-btn ws-btn--primary" onclick={() => (wetter.ortWaehlen = true)}><Icon name="search" />Ort wählen</button>
  </div>
{:else}
  <div class="hn-toolbar">
    <button class="ws-btn" onclick={() => (wetter.ortWaehlen = true)}><Icon name="map-pin" />{d.ort.name}</button>
    <span class="ws-subtle">{stand ? `Stand ${stand} Uhr` : ''}</span>
    <button class="ws-btn ws-btn--ghost ws-btn--icon" aria-label="Aktualisieren" onclick={neuLaden} style="margin-left: auto"><Icon name="refresh" /></button>
  </div>

  {#if d.fehler}
    <div class="ws-alert ws-alert--warning" role="status" style="margin-bottom: var(--space-4)">
      <Icon name="alert" />
      <div><div class="ws-alert__body">{d.fehler} {d.aktuell ? 'Angezeigt wird der letzte Stand.' : ''}</div></div>
    </div>
  {/if}

  {#if d.aktuell}
    <div class="hn-grid">
      <section class="ws-card hn-wetter-jetzt" aria-label="Wetter jetzt">
        <Icon name={jetzt.icon} klasse="hn-wetter-jetzt__icon" />
        <div>
          <div class="hn-wetter-jetzt__temp ws-mono">{grad(d.aktuell.temperatur)}</div>
          <div>{jetzt.text}</div>
          <div class="ws-subtle">
            gefühlt {grad(d.aktuell.gefuehlt)}
            {#if d.tage?.[0]} · {grad(d.tage[0].min)} bis {grad(d.tage[0].max)}{/if}
            {#if d.aktuell.wind != null} · Wind {Math.round(d.aktuell.wind)} km/h{/if}
          </div>
          {#if tipp}<span class="ws-badge ws-badge--warning hn-status" style="margin-top: var(--space-2)"><Icon name="info" />{tipp}</span>{/if}
        </div>
      </section>

      <section class="hn-section">
        <div class="hn-section__head"><h2><Icon name="clock" />Nächste Stunden</h2></div>
        <div class="ws-card hn-wetter-stunden">
          {#each d.stunden as s (s.zeit)}
            {@const z = zustand(s.code, s.tag)}
            <div class="hn-wetter-stunde" title={z.text}>
              <span class="ws-subtle ws-mono">{uhrzeit(s.zeit)}</span>
              <Icon name={z.icon} />
              <span class="ws-mono">{grad(s.temperatur)}</span>
              <span class="hn-wetter-regen ws-mono">{s.regen ? `${s.regen} %` : ''}</span>
            </div>
          {/each}
        </div>
      </section>

      <section class="hn-section">
        <div class="hn-section__head"><h2><Icon name="calendar" />7 Tage</h2></div>
        <div class="ws-list">
          {#each d.tage as t, i (t.datum)}
            {@const z = zustand(t.code)}
            <div class="ws-list-item ws-list-item--plain hn-wetter-tag">
              <span class="hn-wetter-tag__name">{tagName(t.datum, i)}</span>
              <span class="hn-wetter-tag__mitte"><Icon name={z.icon} /><span>{z.text}</span></span>
              <span class="hn-wetter-tag__werte ws-mono">
                {#if t.regen}<span class="hn-wetter-regen">{t.regen} %</span>{/if}
                <span class="ws-subtle">{grad(t.min)}</span>
                <span>{grad(t.max)}</span>
              </span>
            </div>
          {/each}
        </div>
        {#if d.tage?.[0]}
          <p class="ws-subtle">Sonnenaufgang {uhrzeit(d.tage[0].aufgang)} Uhr, Sonnenuntergang {uhrzeit(d.tage[0].untergang)} Uhr.</p>
        {/if}
      </section>
    </div>
  {:else}
    <p class="ws-muted">Noch keine Vorhersage abgerufen.</p>
  {/if}
  <p class="ws-subtle" style="margin-top: var(--space-4)">
    Wetterdaten von <a class="ws-link" href="https://open-meteo.com/" rel="external noreferrer" target="_blank">Open-Meteo</a> (CC BY 4.0), abgerufen höchstens alle 30 Minuten.
  </p>
{/if}

<Ortswahl />

<style>
  .hn-wetter-jetzt { display: flex; align-items: center; gap: var(--space-4); }
  .hn-wetter-jetzt :global(.hn-wetter-jetzt__icon) { width: 64px; height: 64px; color: var(--accent-text); flex: none; }
  .hn-wetter-jetzt__temp { font-size: 40px; line-height: 44px; font-weight: 500; }
  .hn-wetter-stunden { display: flex; gap: var(--space-3); overflow-x: auto; padding: var(--space-3); }
  .hn-wetter-stunde { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 44px; font-size: 13px; }
  .hn-wetter-stunde :global(.ws-icon) { width: 22px; height: 22px; color: var(--ink-muted); }
  .hn-wetter-regen { color: var(--info); font-size: 12px; min-height: 16px; }
  .hn-wetter-tag { grid-template-columns: 64px 1fr auto; padding-right: var(--space-4); min-height: 48px; }
  .hn-wetter-tag__name { font-weight: 500; }
  .hn-wetter-tag__mitte { display: flex; align-items: center; gap: var(--space-2); color: var(--ink-muted); min-width: 0; }
  .hn-wetter-tag__mitte span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .hn-wetter-tag__mitte :global(.ws-icon) { width: 20px; height: 20px; flex: none; }
  .hn-wetter-tag__werte { display: flex; gap: var(--space-3); align-items: baseline; }
</style>
