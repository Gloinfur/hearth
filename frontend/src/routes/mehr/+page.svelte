<script>
  import { onMount } from 'svelte';
  import { api, Avatar, Icon, ichPerson, themeSetzen, zustand } from '$kern';
  import {
    heuteAngepasst,
    heuteZuruecksetzen,
    widgetModule,
    widgetSichtbar,
    widgetUmschalten,
    widgetVerschieben
  } from '$kern/heute.svelte.js';
  import Sicherung from '$kern/Sicherung.svelte';

  const heuteModule = $derived(widgetModule(zustand.module));

  let status = $state(null);
  let meldung = $state(null);
  let laeuft = $state(null);

  onMount(async () => {
    try {
      status = await api.get('kern/status');
    } catch {
      /* Anzeige bleibt leer, Fehlerhinweis kommt aus dem Layout */
    }
  });

  async function schalten(m) {
    laeuft = m.id;
    meldung = null;
    try {
      const neu = await api.put(`kern/module/${m.id}`, { aktiv: !m.eingeschaltet });
      zustand.module = zustand.module.map((x) => (x.id === m.id ? neu : x));
      meldung = `${m.name} ${neu.eingeschaltet ? 'eingeschaltet' : 'ausgeschaltet'}.`;
    } catch (e) {
      meldung = `${m.name} ließ sich nicht umschalten: ${e.message}`;
    } finally {
      laeuft = null;
    }
  }
</script>

<div class="hn-page-head"><h1 class="ws-text-h1">Mehr</h1></div>

<div class="hn-grid">
  <section class="hn-section">
    <div class="hn-section__head"><h2>Profil</h2></div>
    <div class="ws-list">
      <div class="ws-list-item ws-list-item--plain">
        <Avatar person={ichPerson()} />
        <span class="ws-list-item__body"><span class="ws-list-item__title">Angemeldet als {ichPerson()?.name}</span></span>
        <span class="ws-list-item__side">
          <button class="ws-btn ws-btn--sm" onclick={() => (zustand.wechseln = true)}>Wechseln</button>
        </span>
      </div>
    </div>
  </section>

  <section class="hn-section">
    <div class="hn-section__head"><h2>Darstellung</h2></div>
    <div class="hn-segment" role="group" aria-label="Design">
      <button type="button" aria-pressed={zustand.theme === 'dark'} onclick={() => themeSetzen('dark')}>Dunkel</button>
      <button type="button" aria-pressed={zustand.theme === 'light'} onclick={() => themeSetzen('light')}>Hell</button>
    </div>
  </section>

  <section class="hn-section" id="heute">
    <div class="hn-section__head">
      <h2>Heute anpassen</h2>
      {#if heuteAngepasst()}
        <button class="ws-btn ws-btn--ghost ws-btn--sm hn-more" onclick={heuteZuruecksetzen}><Icon name="undo" />Zurücksetzen</button>
      {/if}
    </div>
    <div class="ws-list">
      {#each heuteModule as m, i (m.id)}
        {@const an = widgetSichtbar(m.id)}
        <div class="ws-list-item ws-list-item--plain" data-done={!an}>
          <span class="ws-avatar ws-avatar--neutral"><Icon name={m.icon} /></span>
          <span class="ws-list-item__body" style="cursor: default">
            <span class="ws-list-item__title">{m.name}</span>
            <span class="ws-list-item__meta">{an ? `Platz ${i + 1}` : 'ausgeblendet'}</span>
          </span>
          <span class="ws-list-item__side hn-heute-knoepfe">
            <button class="ws-btn ws-btn--ghost ws-btn--icon" aria-label="{m.name} nach oben" disabled={i === 0} onclick={() => widgetVerschieben(m.id, -1)}
              ><Icon name="arrow-up" /></button
            >
            <button
              class="ws-btn ws-btn--ghost ws-btn--icon"
              aria-label="{m.name} nach unten"
              disabled={i === heuteModule.length - 1}
              onclick={() => widgetVerschieben(m.id, 1)}><Icon name="arrow-down" /></button
            >
            <button class="ws-btn ws-btn--icon" aria-pressed={an} aria-label="{m.name} auf „Heute“ {an ? 'ausblenden' : 'einblenden'}" onclick={() => widgetUmschalten(m.id)}
              ><Icon name={an ? 'eye' : 'eye-off'} /></button
            >
          </span>
        </div>
      {:else}
        <div class="ws-empty ws-empty--inline"><Icon name="sun" /><div class="ws-empty__title">Kein eingeschaltetes Modul hat einen Heute-Abschnitt.</div></div>
      {/each}
    </div>
    <p class="ws-subtle">Reihenfolge und Ausblenden gelten nur für dieses Gerät. Die Kennzahlen oben auf „Heute“ folgen der Reihenfolge.</p>
  </section>

  <section class="hn-section" id="wand">
    <div class="hn-section__head"><h2><Icon name="tablet" />Wandtablet</h2></div>
    <div class="ws-card hn-wand-info">
      <p>Große, ruhige Ansicht für den Flur: Uhr, Wetter, Termine, Essen, Einkauf und Haushalt. Braucht kein Profil, ist am Tag hell und abends dunkel.</p>
      <a class="ws-btn ws-btn--primary" href="/wand" style="text-decoration: none"><Icon name="maximize" />Wandansicht öffnen</a>
      <p class="ws-subtle">
        Auf dem Tablet <span class="ws-mono">{location.origin}/wand</span> öffnen und über das Browsermenü „Zum Startbildschirm“ hinzufügen. Damit der
        Bildschirm anbleibt, in den Einstellungen des Tablets die Bildschirm-Abschaltung ausschalten (oder „Bildschirm anlassen beim Laden“).
      </p>
    </div>
  </section>

  <Sicherung />

  <section class="hn-section">
    <div class="hn-section__head"><h2>Module</h2><span class="ws-count">{zustand.module.length}</span></div>
    <div class="ws-list">
      {#each zustand.module as m (m.id)}
        <div class="ws-list-item ws-list-item--plain">
          <span class="ws-avatar ws-avatar--neutral"><Icon name={m.icon} /></span>
          <a class="ws-list-item__body" href="/{m.id}">
            <span class="ws-list-item__title">{m.name}</span>
            <span class="ws-list-item__meta hn-modul-meta">
              {#if m.fehler}
                <span class="ws-badge ws-badge--danger hn-status"><Icon name="circle-x" />Fehler</span>
                <span>{m.fehler}</span>
              {:else if m.stand === 'geplant'}
                <span class="ws-badge">geplant</span>
              {:else}
                <span class="ws-mono">v{m.version}</span>
              {/if}
            </span>
          </a>
          <span class="ws-list-item__side">
            <button
              class="ws-btn ws-btn--sm"
              aria-pressed={m.eingeschaltet}
              aria-label="{m.name} {m.eingeschaltet ? 'ausschalten' : 'einschalten'}"
              disabled={laeuft === m.id}
              onclick={() => schalten(m)}>{m.eingeschaltet ? 'An' : 'Aus'}</button
            >
          </span>
        </div>
      {:else}
        <div class="ws-empty ws-empty--inline"><Icon name="puzzle" /><div class="ws-empty__title">Noch keine Module.</div></div>
      {/each}
    </div>
    {#if meldung}<p class="ws-subtle" role="status">{meldung}</p>{/if}
  </section>

  <section class="hn-section">
    <div class="hn-section__head"><h2>Über Hearth</h2></div>
    <div class="ws-card">
      <dl class="hn-dl">
        <dt>Version</dt>
        <dd class="ws-mono">{status?.version ?? '–'}</dd>
        <dt>Serverzeit</dt>
        <dd class="ws-mono">
          {status ? new Date(status.zeit).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) : '–'}
        </dd>
        <dt>Design</dt>
        <dd>Werkstatt <span class="ws-mono">v1.1.0</span></dd>
        <dt>Schnittstelle</dt>
        <dd><a class="ws-link" href="/api/docs" rel="external">API-Doku</a></dd>
      </dl>
    </div>
  </section>
</div>
