<script>
  // Wandtablet: Aufgaben, die heute fällig oder überfällig sind (mit zuständiger Person), und Pflanzen zum Gießen
  import { onMount } from 'svelte';
  import { Avatar, Icon, person } from '$kern';
  import { beobachten, haushalt, offenFaellig, sortiert } from './daten.svelte.js';

  let { modul } = $props();

  onMount(beobachten);

  const aufgaben = $derived(sortiert(haushalt.aufgaben.filter(offenFaellig)));
  const pflanzen = $derived(sortiert(haushalt.pflanzen.filter(offenFaellig)));
  const spaet = (e) => (e.tage_bis < 0 ? (e.tage_bis === -1 ? 'seit gestern' : `seit ${-e.tage_bis} Tagen`) : '');
</script>

{#if haushalt.geladen && !haushalt.fehler && haushalt.aufgaben.length + haushalt.pflanzen.length > 0}
  <section class="hn-wand-karte" aria-label="Haushalt">
    <div class="hn-wand-karte__kopf"><Icon name="broom" />Haushalt heute</div>
    {#if aufgaben.length}
      <ul class="hn-wand-liste">
        {#each aufgaben as e (e.id)}
          <li>
            <Avatar person={person(e.zustaendig)} groesse="sm" />
            <span>{e.name}{#if spaet(e)}{' '}<span class="hn-wh-spaet">{spaet(e)}</span>{/if}</span>
          </li>
        {/each}
      </ul>
    {:else}
      <p class="hn-wand-leer">Alles erledigt.</p>
    {/if}
    {#if pflanzen.length}
      <div class="hn-wand-karte__kopf"><Icon name="droplet" />Gießen</div>
      <div class="hn-wand-klein hn-wh-pflanzen">{pflanzen.map((p) => p.name).join(', ')}</div>
    {/if}
  </section>
{:else if haushalt.fehler}
  <section class="hn-wand-karte"><div class="hn-wand-karte__kopf"><Icon name="broom" />{modul.name}</div><p class="hn-wand-leer">{haushalt.fehler}</p></section>
{/if}

<style>
  .hn-wh-spaet { color: var(--danger-text, var(--danger)); font-size: 0.85em; }
  .hn-wh-pflanzen { color: var(--ink); }
</style>
