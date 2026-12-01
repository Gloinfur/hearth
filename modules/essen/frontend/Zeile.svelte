<script>
  // Ein Gericht in der Liste: Name, Merkmale, „zuletzt gekocht“, Bewertungen von Jan und Julia
  import { Icon } from '$kern';
  import Bewertungen from './Bewertungen.svelte';
  import Merkmale from './Merkmale.svelte';
  import { essen, zuletztText } from './daten.svelte.js';

  let { gericht: g } = $props();
</script>

<div class="ws-list-item">
  <span class="ws-avatar ws-avatar--neutral" aria-hidden="true"><Icon name="essen" /></span>
  <button class="ws-list-item__body" aria-label="Details zu {g.name}" onclick={() => (essen.detail = g.id)}>
    <span class="ws-list-item__title">{g.name}</span>
    <span class="ws-list-item__meta">
      <Merkmale gericht={g} />
      <span>{zuletztText(g)}</span>
    </span>
  </button>
  <div class="ws-list-item__side"><Bewertungen gericht={g} /></div>
</div>
