<script>
  // Kurzanzeige: wem schmeckt es? Je bewertender Person Avatar + Daumen (Farbe + Icon + Text im Tooltip/Screenreader)
  import { Avatar, Icon, person } from '$kern';
  import { wertung } from './daten.svelte.js';

  let { gericht: g } = $props();

  const eintraege = $derived(
    Object.entries(g.bewertungen)
      .map(([pid, w]) => ({ p: person(pid), w: wertung(w) }))
      .filter((e) => e.p && e.w)
  );
</script>

{#each eintraege as { p, w } (p.id)}
  <span class="hn-wertung" data-wertung={w.wert} title="{p.name}: {w.text}">
    <Avatar person={p} groesse="sm" /><Icon name={w.icon} /><span class="hn-sr">{p.name}: {w.text}</span>
  </span>
{/each}

<style>
  .hn-wertung { display: inline-flex; align-items: center; gap: 2px; color: var(--ink-subtle); }
  .hn-wertung :global(.ws-icon) { width: 14px; height: 14px; }
  .hn-wertung[data-wertung='ja'] { color: var(--success); }
  .hn-wertung[data-wertung='nein'] { color: var(--danger); }
  .hn-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
