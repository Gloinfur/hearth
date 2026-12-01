<script>
  import { onMount } from 'svelte';
  import Avatar from './Avatar.svelte';
  import Icon from './Icon.svelte';
  import { profilWaehlen, zustand } from './zustand.svelte.js';

  let liste = $state();
  onMount(() => liste?.querySelector('button')?.focus());
</script>

<section class="hn-wer" aria-labelledby="wer-titel">
  <div class="hn-wer__inner">
    <div class="hn-logo" aria-hidden="true"><Icon name="home" /></div>
    <h1 id="wer-titel" class="ws-text-h1">Wer bist du?</h1>
    <p class="ws-muted">Damit Hearth weiß, wer etwas erledigt hat.</p>
    <div class="hn-wer__list" bind:this={liste}>
      {#each zustand.personen as p (p.id)}
        <button class="hn-profil" aria-current={p.id === zustand.ich} onclick={() => profilWaehlen(p.id)}>
          <Avatar person={p} groesse="lg" /><span>{p.name}</span><Icon name="chevron" />
        </button>
      {/each}
    </div>
    <p class="ws-subtle">Kein Passwort. Wechseln geht jederzeit über deinen Avatar oben rechts.</p>
  </div>
</section>
