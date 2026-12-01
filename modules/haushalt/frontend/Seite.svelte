<script>
  // /haushalt (Aufgaben) und /haushalt/pflanzen: nach Raum bzw. Standort gruppiert, wie im freigegebenen Entwurf
  import { onMount } from 'svelte';
  import { Avatar, Icon, ichPerson, zustand } from '$kern';
  import Detail from './Detail.svelte';
  import Formular from './Formular.svelte';
  import Zeile from './Zeile.svelte';
  import { beobachten, gruppiert, haushalt, laden, nurMeineSetzen, offenFaellig } from './daten.svelte.js';

  let { modul, pfad } = $props();

  onMount(beobachten);

  const typ = $derived(pfad.startsWith('pflanzen') ? 'pflanze' : 'aufgabe');
  const pflanze = $derived(typ === 'pflanze');
  const liste = $derived(
    pflanze ? haushalt.pflanzen : haushalt.nurMeine ? haushalt.aufgaben.filter((e) => e.zustaendig === zustand.ich) : haushalt.aufgaben
  );
  const gruppen = $derived(gruppiert(liste));
  const nA = $derived(haushalt.aufgaben.filter(offenFaellig).length);
  const nP = $derived(haushalt.pflanzen.filter(offenFaellig).length);
</script>

<div class="ws-tabs" role="tablist" aria-label={modul.name}>
  <a class="ws-tab" role="tab" href="/haushalt" aria-selected={!pflanze}
    ><Icon name="broom" />Aufgaben {#if nA}<span class="ws-badge ws-badge--accent">{nA}</span>{/if}</a
  >
  <a class="ws-tab" role="tab" href="/haushalt/pflanzen" aria-selected={pflanze}
    ><Icon name="plant" />Pflanzen {#if nP}<span class="ws-badge ws-badge--accent">{nP}</span>{/if}</a
  >
</div>

<div class="hn-toolbar">
  {#if pflanze}
    <span class="ws-subtle">Abhaken = heute gegossen</span>
  {:else}
    <button class="ws-btn" aria-pressed={haushalt.nurMeine} onclick={() => nurMeineSetzen(!haushalt.nurMeine)}>
      <Avatar person={ichPerson()} groesse="sm" />Nur meine
    </button>
  {/if}
  <button class="ws-btn ws-btn--primary" onclick={() => (haushalt.formular = { typ, eintrag: null })}>
    <Icon name="plus" />{pflanze ? 'Pflanze' : 'Aufgabe'} hinzufügen
  </button>
</div>

{#if haushalt.fehler}
  <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">Haushalt lässt sich nicht laden</div>
      <div class="ws-alert__body">{haushalt.fehler}</div>
    </div>
    <button class="ws-btn ws-btn--sm" onclick={laden}><Icon name="refresh" />Erneut</button>
  </div>
{/if}

{#if !haushalt.geladen}
  <p class="ws-muted" aria-busy="true">Lädt …</p>
{:else}
  <div class="ws-list">
    {#each gruppen as g (g.ort)}
      <div class="ws-list__group">
        <Icon name={pflanze ? 'plant' : 'home'} />{g.ort}<span class="ws-count">{g.eintraege.length}</span>
      </div>
      {#each g.eintraege as e (e.id)}
        <Zeile eintrag={e} ortZeigen={false} />
      {/each}
    {:else}
      <div class="ws-empty">
        <Icon name={pflanze ? 'plant' : 'broom'} />
        {#if !pflanze && haushalt.nurMeine && haushalt.aufgaben.length}
          <div class="ws-empty__title">Dir ist noch keine Aufgabe zugeordnet.</div>
          <div class="ws-empty__text">„Nur meine“ ausschalten zeigt alle Aufgaben.</div>
        {:else}
          <div class="ws-empty__title">Noch nichts angelegt.</div>
          <div class="ws-empty__text">
            {pflanze ? 'Leg die erste Pflanze an, mit Standort und wie oft sie Wasser braucht.' : 'Leg die erste Aufgabe an, z. B. Hauptbad reinigen, Gäste-WC reinigen oder Wischen.'}
          </div>
        {/if}
      </div>
    {/each}
  </div>
  {#if gruppen.length}
    <p class="ws-subtle" style="margin-top: var(--space-3)">
      Sortierung je {pflanze ? 'Standort' : 'Raum'}: überfällig, heute fällig, demnächst. Antippen öffnet Details.
    </p>
  {/if}
{/if}

<Detail />
<Formular />
