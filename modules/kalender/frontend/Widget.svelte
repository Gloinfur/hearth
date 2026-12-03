<script>
  // Kacheln für „Heute“: Termine von heute und morgen, Geburtstage der nächsten 14 Tage (wie im Entwurf)
  import { onMount } from 'svelte';
  import { datum, Icon, uhr } from '$kern';
  import Detail from './Detail.svelte';
  import Termin from './Termin.svelte';
  import { alsDatum, heute, heuteBeobachten, kal, tage } from './daten.svelte.js';

  let { modul } = $props();

  onMount(heuteBeobachten);

  const geladen = $derived(heute.geladen);
  const fehler = $derived(heute.fehler);
  const geburtstage = $derived(heute.geburtstage);
  const zwei = $derived(tage(datum.ausIso(uhr.tag), 2, heute.termine, kal.aus));
  const keineKalender = $derived(geladen && !fehler && kal.kalender.length === 0);
  const kaputt = $derived(kal.kalender.filter((k) => k.fehler));
</script>

<section class="hn-section">
  <div class="hn-section__head">
    <h2><Icon name="calendar" />Termine</h2>
    <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="/kalender">Kalender<Icon name="chevron" /></a>
  </div>
  <div class="ws-list">
    {#if !geladen}
      <p class="ws-muted" aria-busy="true">Lädt …</p>
    {:else if fehler}
      <p class="ws-subtle">{modul.name}: {fehler}</p>
    {:else if keineKalender}
      <div class="ws-empty ws-empty--inline">
        <Icon name="calendar" />
        <div>
          <div class="ws-empty__title">Noch kein Kalender eingerichtet.</div>
          <div class="ws-empty__text"><a href="/kalender">So geht’s</a></div>
        </div>
      </div>
    {:else}
      {#each zwei as x, i (x.tag)}
        <div class="ws-agenda-day">{i === 0 ? 'Heute' : 'Morgen'}, {datum.fmtKurz(x.d)}</div>
        {#each x.eintraege as e (e.t.id)}
          <Termin eintrag={e} />
        {:else}
          <div class="ws-agenda hn-termin--leer"><span></span><span class="ws-muted">Keine Termine</span></div>
        {/each}
      {/each}
    {/if}
  </div>
  {#if kaputt.length}
    <p class="ws-subtle">Nicht aktuell: {kaputt.map((k) => k.name).join(', ')}</p>
  {/if}
</section>

{#if geburtstage}
  <section class="hn-section">
    <div class="hn-section__head">
      <h2><Icon name="gift" />Geburtstage</h2>
      <span class="ws-subtle hn-more">nächste 14 Tage</span>
    </div>
    <div class="ws-list">
      {#each geburtstage as g (g.id)}
        <div class="ws-list-item ws-list-item--plain">
          <span class="ws-avatar ws-avatar--neutral"><Icon name="gift" /></span>
          <div class="ws-list-item__body" style="cursor: default">
            <span class="ws-list-item__title"
              >{g.name ? (g.alter ? `${g.name} wird ${g.alter}` : `${g.name} hat Geburtstag`) : g.titel}</span
            >
            <span class="ws-list-item__meta"
              >{datum.fmtKurz(alsDatum(g.datum))}{#if !g.name && g.alter}, wird {g.alter}{/if}</span
            >
          </div>
          <div class="ws-list-item__side">
            {#if g.tage_bis === 0}
              <span class="ws-badge ws-badge--highlight"><Icon name="gift" klasse="hn-status" />heute</span>
            {:else}
              {#if g.tage_bis <= 3}<span class="ws-badge ws-badge--highlight">bald</span>{/if}
              <span class="ws-count">{datum.relTag(g.tage_bis)}</span>
            {/if}
          </div>
        </div>
      {:else}
        <div class="ws-empty ws-empty--inline">
          <Icon name="gift" />
          <div><div class="ws-empty__title">Keine Geburtstage in den nächsten 14 Tagen.</div></div>
        </div>
      {/each}
    </div>
  </section>
{/if}

<Detail />
