<script>
  // Geteilter Balken Jan | Julia mit Zahlen, Farben aus den Profilen (Farbe + Name + Zahl, nie nur Farbe)
  import { Avatar } from '$kern';
  import { anteile, farbe } from './daten.svelte.js';

  /** je: { jan: 3, julia: 5 }, personen: [{id,…}], gross: dicker Balken mit Prozent */
  let { je, personen, gross = false, label = '' } = $props();

  const ids = $derived(personen.map((p) => p.id));
  const pz = $derived(anteile(je, ids));
  const summe = $derived(ids.reduce((s, id) => s + (je[id] ?? 0), 0));
  const text = $derived(personen.map((p) => `${p.name} ${je[p.id] ?? 0}`).join(', '));
</script>

<div class="hn-vt" class:hn-vt--gross={gross}>
  <div class="hn-vt__namen">
    {#each personen as p, i (p.id)}
      <span class="hn-vt__name" class:hn-vt__name--rechts={i === personen.length - 1 && i > 0}>
        {#if gross}<Avatar person={p} groesse="sm" />{/if}
        <span>{gross ? p.name : ''}</span>
        <span class="ws-mono">{je[p.id] ?? 0}{#if gross && summe}{' '}<small>({pz[p.id]} %)</small>{/if}</span>
      </span>
    {/each}
  </div>
  <div class="hn-vt__balken" role="img" aria-label="{label ? `${label}: ` : ''}{summe ? text : 'noch nichts'}">
    {#if summe}
      {#each personen as p (p.id)}
        {#if pz[p.id] > 0}<span style="width: {pz[p.id]}%; background: {farbe(p)}"></span>{/if}
      {/each}
    {/if}
  </div>
</div>

<style>
  .hn-vt { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .hn-vt__namen { display: flex; justify-content: space-between; gap: var(--space-2); font-size: 13px; }
  .hn-vt__name { display: inline-flex; align-items: center; gap: var(--space-1); }
  .hn-vt__name--rechts { flex-direction: row-reverse; }
  .hn-vt__name small { color: var(--ink-subtle); font-size: 12px; }
  .hn-vt__balken { display: flex; gap: 2px; height: 6px; border-radius: 3px; overflow: hidden; background: var(--surface-2); }
  .hn-vt__balken span { display: block; height: 100%; }
  .hn-vt--gross .hn-vt__namen { font-size: 14px; font-weight: 500; }
  .hn-vt--gross .hn-vt__balken { height: 12px; border-radius: 6px; }
</style>
