<script>
  // Karte „Essensidee“ (Hearth-eigen hn-idee): Vorschlag mit Merkmalen, „Andere Idee“ würfelt neu.
  // children: weitere Knöpfe vor „Andere Idee“ (z. B. „Für heute planen“ auf „Heute“)
  import { Icon } from '$kern';
  import Merkmale from './Merkmale.svelte';
  import { essen, zuletztText } from './daten.svelte.js';

  let { gericht: g, andere, anzahl = 2, kopf = null, children } = $props();
</script>

<div class="ws-card hn-idee">
  {#if kopf}<div class="ws-subtle">{kopf}</div>{/if}
  <button class="hn-idee__name" onclick={() => (essen.detail = g.id)}>{g.name}</button>
  {#if g.beschreibung}<p class="ws-muted">{g.beschreibung}</p>{/if}
  <div class="hn-idee__foot">
    <Merkmale gericht={g} />
    <span class="ws-subtle">{zuletztText(g)}</span>
    <span class="hn-idee__knoepfe">
      {@render children?.()}
      {#if anzahl > 1}
        <button class="ws-btn" onclick={andere}><Icon name="dice" />Andere Idee</button>
      {/if}
    </span>
  </div>
</div>
