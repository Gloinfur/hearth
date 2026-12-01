<script>
  import Icon from './Icon.svelte';

  /** person: {id, name, kuerzel, farbe} oder null (dann neutral „Alle“). groesse: '', 'sm', 'lg' */
  let { person = null, groesse = '' } = $props();

  // Farbe kommt aus der Datenbank (z. B. "chart-3") und wird auf Werkstatt-Diagrammfarben begrenzt
  const farbe = $derived(person && /^chart-[1-5]$/.test(person.farbe) ? person.farbe : 'chart-5');
  const klasse = $derived(groesse ? `ws-avatar--${groesse}` : '');
</script>

{#if person}
  <span
    class="ws-avatar {klasse}"
    data-person={person.id}
    style="--avatar-color: var(--{farbe})"
    title={person.name}
    aria-label={person.name}>{person.kuerzel}</span
  >
{:else}
  <span class="ws-avatar ws-avatar--neutral {klasse}" title="Alle"><Icon name="users" /></span>
{/if}
