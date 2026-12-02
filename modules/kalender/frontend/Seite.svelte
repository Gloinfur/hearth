<script>
  // /kalender: Woche aus allen Kalendern in einer Ansicht. Handy: Agenda-Liste, ab 900 px: sieben Spalten.
  import { onMount } from 'svelte';
  import { datum, Icon } from '$kern';
  import Detail from './Detail.svelte';
  import Termin from './Termin.svelte';
  import {
    aktualisieren,
    beobachten,
    kal,
    kalenderUmschalten,
    KW,
    laden,
    standText,
    tage,
    wochenStart,
    wocheSetzen
  } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const liste = $derived(tage(kal.woche, 7, kal.termine, kal.aus));
  const ende = $derived(datum.plusTage(kal.woche, 6));
  const dieseWoche = $derived(datum.tageZwischen(wochenStart(datum.heute()), kal.woche) === 0);
  const kaputt = $derived(kal.kalender.filter((k) => k.fehler));
  const fmtTag = (d) => d.toLocaleDateString('de-DE', { day: 'numeric', month: 'numeric' });
  const tagKopf = (x) =>
    `${x.heute ? 'Heute, ' : ''}${x.d.toLocaleDateString('de-DE', { weekday: x.heute ? 'short' : 'long' })} ${fmtTag(x.d)}`;
  const stand = $derived(
    kal.kalender.reduce((alt, k) => (k.abgerufen && (!alt || k.abgerufen < alt) ? k.abgerufen : alt), null)
  );
</script>

{#if kal.geladen && !kal.fehler && kal.kalender.length === 0}
  <div class="ws-card ws-empty">
    <Icon name="calendar" />
    <h2 class="ws-empty__title">Noch kein Kalender eingerichtet.</h2>
    <p class="ws-empty__text">
      Die privaten iCal-Adressen aus Google Kalender kommen auf dem Pi in die Datei
      <code class="ws-mono">/opt/hearth/hearth.env</code>, je Kalender eine Zeile wie
      <code class="ws-mono">HEARTH_ICAL_FAMILIE=…</code>. Danach Hearth neu starten. Beliebig viele Kalender sind möglich
      (Familie, Jan, Julia, Geburtstage …).
    </p>
  </div>
{:else}
  <div class="hn-toolbar hn-kal-toolbar">
    <div class="hn-kal-nav">
      <button class="ws-btn ws-btn--icon" aria-label="Vorige Woche" onclick={() => wocheSetzen(datum.plusTage(kal.woche, -7))}
        ><Icon name="chevron-left" /></button
      >
      <button class="ws-btn" disabled={dieseWoche} onclick={() => wocheSetzen(wochenStart(datum.heute()))}>Heute</button>
      <button class="ws-btn ws-btn--icon" aria-label="Nächste Woche" onclick={() => wocheSetzen(datum.plusTage(kal.woche, 7))}
        ><Icon name="chevron" /></button
      >
    </div>
    <h1 class="hn-kal-titel">
      {fmtTag(kal.woche)} – {datum.fmtDatum(ende)} <span class="ws-subtle">KW {KW(kal.woche)}</span>
    </h1>
    <button
      class="ws-btn ws-btn--ghost hn-kal-neu"
      onclick={aktualisieren}
      disabled={kal.aktualisiert}
      aria-busy={kal.aktualisiert}
      title={stand ? `Stand: ${standText(stand)}` : ''}><Icon name="refresh" />{kal.aktualisiert ? 'Holt …' : 'Aktualisieren'}</button
    >
  </div>

  {#if kal.kalender.length > 1}
    <div class="hn-kal-filter" role="group" aria-label="Kalender ein- und ausblenden">
      {#each kal.kalender as k (k.id)}
        <button class="ws-btn ws-btn--sm" aria-pressed={!kal.aus.includes(k.id)} onclick={() => kalenderUmschalten(k.id)}>
          <span class="ws-cal-dot" style="--cal-color: var(--{k.farbe})">{k.name}</span>
        </button>
      {/each}
    </div>
  {/if}

  {#if kal.fehler}
    <div class="ws-alert ws-alert--danger" role="alert">
      <Icon name="circle-x" />
      <div>
        <div class="ws-alert__title">Kalender lässt sich nicht laden</div>
        <div class="ws-alert__body">{kal.fehler}</div>
      </div>
      <button class="ws-btn ws-btn--sm" onclick={laden}><Icon name="refresh" />Erneut</button>
    </div>
  {/if}
  {#each kaputt as k (k.id)}
    <div class="ws-alert ws-alert--warning" role="status">
      <Icon name="alert" />
      <div>
        <div class="ws-alert__title">{k.name}: {k.abgerufen ? `Stand ${standText(k.abgerufen)}` : 'noch keine Termine'}</div>
        <div class="ws-alert__body">{k.fehler}</div>
      </div>
    </div>
  {/each}

  {#if !kal.geladen}
    <p class="ws-muted" aria-busy="true">Lädt …</p>
  {:else}
    <div class="hn-woche">
      {#each liste as x (x.tag)}
        <div class="ws-list hn-woche__tag" class:hn-woche__tag--heute={x.heute}>
          <div class="ws-agenda-day">{tagKopf(x)}</div>
          {#each x.eintraege as e (e.t.id)}
            <Termin eintrag={e} />
          {:else}
            <div class="ws-agenda hn-termin--leer"><span></span><span class="ws-muted">Keine Termine</span></div>
          {/each}
        </div>
      {/each}
    </div>
    <p class="ws-subtle" style="margin-top: var(--space-3)">
      {modul.name} zeigt nur an, Termine ändern geht im Google-Kalender.{stand ? ` Stand: ${standText(stand)}.` : ''}
    </p>
  {/if}
{/if}

<Detail />
