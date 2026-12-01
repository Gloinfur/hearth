<script>
  // Kachel „Essensidee“ für „Heute“: gewichteter Zufallsvorschlag; ist heute schon etwas gekocht, steht das hier
  import { onMount } from 'svelte';
  import { Icon } from '$kern';
  import Detail from './Detail.svelte';
  import Formular from './Formular.svelte';
  import Idee from './Idee.svelte';
  import { beobachten, essen, finden, vorschlagen } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  let ideeId = $state(null);
  let heuteZeigen = $state(true); // „Andere Idee“ blendet „Heute gekocht“ aus (z. B. Idee für morgen)
  const heute = $derived(heuteZeigen ? (essen.gerichte.find((g) => g.gekocht_heute) ?? null) : null);

  // Ersten Vorschlag würfeln, sobald Gerichte da sind (und neu, falls der Vorschlag gelöscht wurde)
  $effect(() => {
    if (essen.geladen && essen.gerichte.length && (ideeId == null || !finden(ideeId))) {
      ideeId = vorschlagen(essen.gerichte);
    }
  });

  const idee = $derived(ideeId != null ? finden(ideeId) : null);
</script>

<!-- order: wie im Entwurf unter den Haushalt-Kacheln, obwohl Essen in der Navigation vor Haushalt steht (Reihenfolge der Widgets regelt Phase 5) -->
<section class="hn-section hn-span" style="order: 90">
  <div class="hn-section__head">
    <h2><Icon name="essen" />{heute ? 'Heute gekocht' : 'Essensidee'}</h2>
    <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="/essen">Alle Gerichte<Icon name="chevron" /></a>
  </div>
  {#if !essen.geladen}
    <p class="ws-muted" aria-busy="true">Lädt …</p>
  {:else if essen.fehler}
    <p class="ws-subtle">{modul.name}: {essen.fehler}</p>
  {:else if heute}
    <Idee gericht={heute} andere={() => (heuteZeigen = false)} anzahl={essen.gerichte.length} />
  {:else if idee}
    <Idee gericht={idee} andere={() => (ideeId = vorschlagen(essen.gerichte, ideeId))} anzahl={essen.gerichte.length} />
  {:else}
    <div class="ws-list">
      <div class="ws-empty ws-empty--inline">
        <Icon name="essen" />
        <div>
          <div class="ws-empty__title">Noch keine Gerichte gesammelt.</div>
          <div class="ws-empty__text"><a href="/essen">Gerichte anlegen</a></div>
        </div>
      </div>
    </div>
  {/if}
</section>

<Detail />
<Formular />
