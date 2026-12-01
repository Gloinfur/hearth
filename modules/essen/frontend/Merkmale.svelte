<script>
  // Badges eines Gerichts: Charlotte-Favorit (Bernstein), Dauer, vegetarisch
  import { Icon } from '$kern';
  import { dauerText } from './daten.svelte.js';

  /** favorit = false: Bernstein-Badge weglassen (Detail zeigt stattdessen den Umschalter) */
  let { gericht: g, favorit = true } = $props();
</script>

{#if favorit && g.charlotte_favorit}
  <span class="ws-badge ws-badge--highlight hn-status"><Icon name="star" />Charlotte-Favorit</span>
{/if}
{#if g.dauer_min}
  <span class="ws-badge hn-status" title={g.schnell ? 'schnell: bis 30 Minuten' : undefined}
    ><Icon name={g.schnell ? 'flame' : 'clock'} /><span class="ws-mono">{dauerText(g.dauer_min)}</span></span
  >
{/if}
{#if g.vegetarisch}
  <span class="ws-badge ws-badge--success hn-status"><Icon name="leaf" />vegetarisch</span>
{/if}
