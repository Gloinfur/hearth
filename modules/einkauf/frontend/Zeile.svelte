<script>
  // Ein Eintrag: Abhak-Feld, Menge + Name, Herkunft (Wochenplan) bzw. wer es in den Wagen gelegt hat
  import { Avatar, Icon, person } from '$kern';
  import { abhaken, einkauf } from './daten.svelte.js';

  let { eintrag: e } = $props();

  const meta = $derived(
    [e.erledigt && e.erledigt_von ? `im Wagen · ${person(e.erledigt_von)?.name ?? ''}` : null, e.quelle ? `für ${e.quelle}` : null]
      .filter(Boolean)
      .join(' · ')
  );
</script>

<div class="ws-list-item" data-done={e.erledigt}>
  <button
    class="ws-check"
    role="checkbox"
    aria-checked={e.erledigt}
    aria-label={e.erledigt ? `${e.name}: wieder auf die Liste` : `${e.name} in den Wagen`}
    aria-busy={einkauf.beschaeftigt[e.id] ? 'true' : undefined}
    onclick={() => abhaken(e)}
  >
    <span class="ws-check__box"><Icon name="check" /></span>
  </button>
  <button class="ws-list-item__body" aria-label="{e.name} ändern" onclick={() => (einkauf.bearbeiten = e.id)}>
    <span class="ws-list-item__title">{#if e.menge}<span class="ws-mono hn-menge">{e.menge}</span>{' '}{/if}{e.name}</span>
    {#if meta}<span class="ws-list-item__meta">{meta}</span>{/if}
  </button>
  <div class="ws-list-item__side">
    {#if !e.erledigt}<Avatar person={person(e.von)} groesse="sm" />{/if}
  </div>
</div>

<style>
  .hn-menge { color: var(--ink-muted); font-size: 13px; }
</style>
