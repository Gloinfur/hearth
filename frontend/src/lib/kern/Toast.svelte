<script>
  // Einmal im Layout eingebunden. Inhalt kommt über toast() aus toast.svelte.js.
  import Icon from './Icon.svelte';
  import { toastSchliessen, toastZustand } from './toast.svelte.js';

  async function rueckgaengig() {
    const fn = toastZustand.rueckgaengig;
    toastSchliessen();
    await fn?.();
  }
</script>

<div class="hn-toast" role="status" aria-live="polite" hidden={!toastZustand.text}>
  <span>{toastZustand.text}</span>
  {#if toastZustand.rueckgaengig}
    <button class="ws-btn ws-btn--sm" onclick={rueckgaengig}><Icon name="undo" />Rückgängig</button>
  {:else}
    <button class="ws-btn ws-btn--ghost ws-btn--sm ws-btn--icon" aria-label="Meldung schließen" onclick={toastSchliessen}
      ><Icon name="x" /></button
    >
  {/if}
</div>
