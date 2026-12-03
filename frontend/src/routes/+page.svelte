<script>
  // Heute: Kennzahlen-Leiste und darunter die Widgets der eingeschalteten Module.
  // Reihenfolge und Sichtbarkeit je Gerät (Mehr › Heute anpassen), Grundreihenfolge aus module.json "widget_position".
  import { datum, ichPerson, Icon, uhr, zustand } from '$kern';
  import { frontends } from '$kern/module.js';
  import { heuteAngepasst, kennzahlenModule, widgetModule, widgetSichtbar } from '$kern/heute.svelte.js';

  const alle = $derived(widgetModule(zustand.module));
  const widgets = $derived(alle.filter((m) => widgetSichtbar(m.id)).map((m) => ({ modul: m, Widget: frontends[m.id].Widget })));
  const kennzahlen = $derived(kennzahlenModule(zustand.module).map((m) => ({ modul: m, Kennzahlen: frontends[m.id].Kennzahlen })));
  const geplant = $derived(zustand.module.filter((m) => m.aktiv && m.stand === 'geplant'));

  const tag = $derived(datum.ausIso(uhr.tag));
  // Begrüßung nach Tageszeit; neu berechnet bei jedem Auffrischen (uhr.stand) und Seitenwechsel
  const gruss = $derived.by(() => {
    uhr.stand;
    const h = new Date().getHours();
    if (h < 5) return 'Hallo';
    if (h < 11) return 'Guten Morgen';
    if (h < 18) return 'Hallo';
    return 'Guten Abend';
  });
</script>

<div class="hn-page-head">
  <h1 class="ws-text-h1">{gruss}, {ichPerson()?.name}</h1>
  <p class="ws-muted">{datum.fmtLang(tag)}</p>
</div>

<div class="hn-grid hn-grid--heute">
  {#if kennzahlen.length}
    <nav class="hn-metrics hn-span" aria-label="Auf einen Blick">
      {#each kennzahlen as { modul, Kennzahlen } (modul.id)}
        <Kennzahlen {modul} />
      {/each}
    </nav>
  {/if}

  {#each widgets as { modul, Widget }, i (modul.id)}
    <!-- display: contents, die Abschnitte eines Moduls stehen direkt im Raster; --hn-order hält sie in dieser Reihenfolge -->
    <div class="hn-widget" style="--hn-order: {i + 1}" data-modul={modul.id}>
      <Widget {modul} />
    </div>
  {/each}

  {#if widgets.length === 0}
    <section class="hn-section hn-span">
      <div class="ws-card ws-empty">
        <Icon name="sun" />
        {#if alle.length}
          <h2 class="ws-empty__title">Alle Abschnitte sind ausgeblendet.</h2>
          <p class="ws-empty__text"><a href="/mehr#heute">Unter „Mehr“ wieder einblenden</a></p>
        {:else}
          <h2 class="ws-empty__title">Hier steht, was heute ansteht.</h2>
          <p class="ws-empty__text">Sobald unter „Mehr“ ein Modul mit Heute-Abschnitt eingeschaltet ist, erscheint es hier.</p>
        {/if}
      </div>
    </section>
  {:else if heuteAngepasst() && widgets.length < alle.length}
    <p class="ws-subtle hn-span hn-heute-hinweis">
      {alle.length - widgets.length === 1 ? 'Ein Abschnitt ist' : `${alle.length - widgets.length} Abschnitte sind`} auf diesem Gerät
      ausgeblendet. <a href="/mehr#heute">Anpassen</a>
    </p>
  {/if}

  {#if geplant.length}
    <section class="hn-section hn-span hn-heute-ende">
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
