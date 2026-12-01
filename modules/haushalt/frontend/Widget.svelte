<script>
  // Kacheln für „Heute“: fällige Aufgaben und Pflanzen (bis heute, überfällig zuerst), heute Erledigtes bleibt sichtbar
  import { onMount } from 'svelte';
  import { datum, Icon } from '$kern';
  import Detail from './Detail.svelte';
  import Formular from './Formular.svelte';
  import Zeile from './Zeile.svelte';
  import { beobachten, haushalt, offenFaellig, sortiert } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const heuteRelevant = (l) => sortiert(l.filter((e) => e.tage_bis <= 0 || e.erledigt_heute));
  const naechste = (l) => {
    const n = sortiert(l.filter((e) => !e.erledigt_heute))[0];
    return n ? `${n.name}, ${datum.relTag(n.tage_bis)}` : null;
  };

  const abschnitte = $derived([
    { typ: 'aufgabe', titel: 'Haushalt fällig', icon: 'broom', href: '/haushalt', alle: haushalt.aufgaben, leer: 'Alles erledigt.', naechsteText: 'Nächste Aufgabe' },
    { typ: 'pflanze', titel: 'Pflanzen gießen', icon: 'droplet', href: '/haushalt/pflanzen', alle: haushalt.pflanzen, leer: 'Alle Pflanzen versorgt.', naechsteText: 'Nächste' }
  ]);
</script>

{#each abschnitte as a (a.typ)}
  {@const liste = heuteRelevant(a.alle)}
  {@const n = naechste(a.alle)}
  <section class="hn-section">
    <div class="hn-section__head">
      <h2><Icon name={a.icon} />{a.titel}</h2>
      <span class="ws-count">{a.alle.filter(offenFaellig).length}</span>
      <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href={a.href}>Alle<Icon name="chevron" /></a>
    </div>
    <div class="ws-list">
      {#if !haushalt.geladen}
        <p class="ws-muted" aria-busy="true">Lädt …</p>
      {:else if haushalt.fehler}
        <p class="ws-subtle">{modul.name}: {haushalt.fehler}</p>
      {:else if liste.length}
        {#each liste as e (e.id)}<Zeile eintrag={e} />{/each}
      {:else if a.alle.length === 0}
        <div class="ws-empty ws-empty--inline">
          <Icon name={a.typ === 'pflanze' ? 'plant' : 'broom'} />
          <div>
            <div class="ws-empty__title">Noch nichts angelegt.</div>
            <div class="ws-empty__text"><a href={a.href}>{a.typ === 'pflanze' ? 'Pflanzen' : 'Aufgaben'} anlegen</a></div>
          </div>
        </div>
      {:else}
        <div class="ws-empty ws-empty--inline ws-empty--success">
          <Icon name="circle-check" />
          <div>
            <div class="ws-empty__title">{a.leer}</div>
            {#if n}<div class="ws-empty__text">{a.naechsteText}: {n}</div>{/if}
          </div>
        </div>
      {/if}
    </div>
  </section>
{/each}

<Detail />
<Formular />
