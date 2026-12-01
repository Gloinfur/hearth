<script>
  // Heute: setzt sich aus den Widgets der eingeschalteten Module zusammen (module.json "widget": true).
  import { datum, ichPerson, Icon, zustand } from '$kern';
  import { frontends } from '$kern/module.js';

  const widgets = $derived(
    zustand.module
      .filter((m) => m.aktiv && m.widget && frontends[m.id]?.Widget)
      .map((m) => ({ modul: m, Widget: frontends[m.id].Widget }))
  );
  const geplant = $derived(zustand.module.filter((m) => m.aktiv && m.stand === 'geplant'));
</script>

<div class="hn-page-head">
  <h1 class="ws-text-h1">Hallo {ichPerson()?.name}</h1>
  <p class="ws-muted">{datum.fmtLang(datum.heute())}</p>
</div>

<div class="hn-grid hn-grid--heute">
  {#each widgets as { modul, Widget } (modul.id)}
    <Widget {modul} />
  {/each}

  {#if widgets.length === 0}
    <section class="hn-section hn-span">
      <div class="ws-card ws-empty">
        <Icon name="sun" />
        <h2 class="ws-empty__title">Hier steht bald, was heute ansteht.</h2>
        <p class="ws-empty__text">
          Fällige Haushaltsaufgaben, Pflanzen, Termine, Geburtstage und eine Essensidee erscheinen, sobald die Module
          fertig sind.
        </p>
      </div>
    </section>
  {/if}

  {#if geplant.length}
    <section class="hn-section hn-span">
      <div class="hn-section__head"><h2><Icon name="puzzle" />In Arbeit</h2><span class="ws-count">{geplant.length}</span></div>
      <div class="ws-list">
        {#each geplant as m (m.id)}
          <a class="ws-list-item ws-list-item--plain" href="/{m.id}" style="text-decoration:none">
            <span class="ws-avatar ws-avatar--neutral"><Icon name={m.icon} /></span>
            <span class="ws-list-item__body">
              <span class="ws-list-item__title">{m.name}</span>
              <span class="ws-list-item__meta">{m.beschreibung}</span>
            </span>
            <span class="ws-list-item__side"><span class="ws-badge">geplant</span></span>
          </a>
        {/each}
      </div>
    </section>
  {/if}
</div>
