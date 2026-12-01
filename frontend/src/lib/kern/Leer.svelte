<script>
  /** Leerzustand (Werkstatt ws-empty). Weitere Inhalte (z. B. ein Button) als Kinder. */
  import Icon from './Icon.svelte';

  let { icon = 'info', titel, text = '', children } = $props();
</script>

<div class="ws-empty">
  <Icon name={icon} />
  <h1 class="ws-text-h2">{titel}</h1>
  {#if text}<p class="ws-empty__text">{text}</p>{/if}
  {@render children?.()}
</div>
