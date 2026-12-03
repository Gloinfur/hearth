<script>
  // Kachel für „Heute“: was heute gekocht wurde, sonst was heute geplant ist (Wochenplan), sonst eine Essensidee.
  // Darunter, was morgen geplant ist.
  import { onMount } from 'svelte';
  import { datum, Icon, toast, uhr } from '$kern';
  import Auswahl from './Auswahl.svelte';
  import Detail from './Detail.svelte';
  import Formular from './Formular.svelte';
  import Idee from './Idee.svelte';
  import { essen, finden, gekocht, heuteBeobachten, iso, plan, planen, vorschlagen } from './daten.svelte.js';

  let { modul } = $props();

  onMount(heuteBeobachten);

  let ideeId = $state(null);
  let heuteZeigen = $state(true); // „Andere Idee“ blendet „Heute gekocht“ aus (z. B. Idee für morgen)
  const gekochtHeute = $derived(heuteZeigen ? (essen.gerichte.find((g) => g.gekocht_heute) ?? null) : null);
  const morgenIso = $derived(iso(datum.plusTage(datum.ausIso(uhr.tag), 1)));
  const heutePlan = $derived(plan.tage[uhr.tag] ?? null);
  const morgenPlan = $derived(plan.tage[morgenIso] ?? null);
  const heuteGericht = $derived(heutePlan?.gericht_id != null ? finden(heutePlan.gericht_id) : null);

  // Ersten Vorschlag würfeln, sobald Gerichte da sind (und neu, falls der Vorschlag gelöscht wurde)
  $effect(() => {
    if (essen.geladen && essen.gerichte.length && (ideeId == null || !finden(ideeId))) {
      ideeId = vorschlagen(essen.gerichte);
    }
  });

  const idee = $derived(ideeId != null ? finden(ideeId) : null);
  const titel = $derived(gekochtHeute ? 'Heute gekocht' : heutePlan ? 'Heute gibt es' : 'Essensidee');
</script>

<!-- Reihenfolge auf „Heute“: module.json "widget_position" (wie im Entwurf unter Haushalt und Kalender), je Gerät änderbar -->
<section class="hn-section hn-span">
  <div class="hn-section__head">
    <h2><Icon name="essen" />{titel}</h2>
    <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="/essen/plan">Wochenplan<Icon name="chevron" /></a>
  </div>
  {#if !essen.geladen || !plan.heuteGeladen}
    <p class="ws-muted" aria-busy="true">Lädt …</p>
  {:else if essen.fehler}
    <p class="ws-subtle">{modul.name}: {essen.fehler}</p>
  {:else if gekochtHeute}
    <Idee gericht={gekochtHeute} andere={() => (heuteZeigen = false)} anzahl={essen.gerichte.length} />
  {:else if heutePlan}
    <div class="ws-card hn-idee">
      {#if heuteGericht}
        <button class="hn-idee__name" onclick={() => (essen.detail = heuteGericht.id)}>{heuteGericht.name}</button>
        {#if heuteGericht.beschreibung}<p class="ws-muted">{heuteGericht.beschreibung}</p>{/if}
      {:else}
        <button class="hn-idee__name" onclick={() => (plan.auswahl = uhr.tag)}>{heutePlan.name}</button>
      {/if}
      <div class="hn-idee__foot">
        <button class="ws-btn ws-btn--ghost ws-btn--sm" onclick={() => (plan.auswahl = uhr.tag)}>Ändern</button>
        {#if heuteGericht}
          <button class="ws-btn ws-btn--primary" disabled={essen.beschaeftigt} onclick={() => gekocht(heuteGericht)}><Icon name="check" />Heute gekocht</button>
        {/if}
      </div>
    </div>
  {:else if idee}
    <Idee gericht={idee} andere={() => (ideeId = vorschlagen(essen.gerichte, ideeId))} anzahl={essen.gerichte.length}>
      <button class="ws-btn ws-btn--sm" onclick={() => planen(uhr.tag, { gericht_id: idee.id }).catch((f) => toast(f.message))}><Icon name="calendar" />Für heute planen</button>
    </Idee>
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
  {#if plan.heuteGeladen && !essen.fehler && essen.gerichte.length + Object.keys(plan.tage).length > 0}
    <p class="ws-subtle">
      Morgen: {#if morgenPlan}<button class="hn-link-knopf" onclick={() => (plan.auswahl = morgenIso)}>{morgenPlan.name}</button>{:else}<button
          class="hn-link-knopf"
          onclick={() => (plan.auswahl = morgenIso)}>noch nichts geplant</button
        >{/if}
    </p>
  {/if}
</section>

<Detail />
<Formular />
<Auswahl />
