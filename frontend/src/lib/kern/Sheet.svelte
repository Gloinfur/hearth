<script>
  /** Bottom Sheet (Handy) bzw. Dialog (ab 600 px), Hearth-eigener Baustein hn-sheet.
      <Sheet bind:offen titel="…"> Inhalt </Sheet>. Escape, ✕ und Tipp neben das Sheet schließen. */
  import Icon from './Icon.svelte';

  let { offen = $bindable(false), titel, children } = $props();

  let dialog = $state();
  const id = `sheet-${Math.random().toString(36).slice(2, 9)}`;

  $effect(() => {
    if (!dialog) return;
    if (offen && !dialog.open) dialog.showModal();
    else if (!offen && dialog.open) dialog.close();
  });

  function klick(e) {
    // Klick auf den abgedunkelten Hintergrund (das dialog-Element selbst, nicht sein Inhalt)
    if (e.target === dialog) offen = false;
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog class="hn-sheet" bind:this={dialog} aria-labelledby={id} onclose={() => (offen = false)} onclick={klick}>
  {#if offen}
    <div class="ws-stack">
      <div class="hn-sheet__head">
        <h2 class="ws-text-h2" {id}>{titel}</h2>
        <button type="button" class="ws-btn ws-btn--ghost ws-btn--icon" aria-label="Schließen" onclick={() => (offen = false)}
          ><Icon name="x" /></button
        >
      </div>
      {@render children?.()}
    </div>
  {/if}
</dialog>
