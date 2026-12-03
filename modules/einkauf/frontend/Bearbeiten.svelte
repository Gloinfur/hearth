<script>
  // Eintrag ändern (Name, Menge) oder von der Liste nehmen
  import { Icon, Sheet } from '$kern';
  import { aendern, einkauf, entfernen, finden } from './daten.svelte.js';

  const e = $derived(einkauf.bearbeiten != null ? finden(einkauf.bearbeiten) : null);

  let name = $state('');
  let menge = $state('');
  let fehler = $state(null);
  let speichert = $state(false);
  let offenFuer = null;

  // Nur beim Öffnen füllen: der Abgleich im Hintergrund darf die Eingabe nicht überschreiben
  $effect(() => {
    const id = einkauf.bearbeiten;
    if (id == null) {
      offenFuer = null;
      return;
    }
    if (id === offenFuer) return;
    offenFuer = id;
    const x = finden(id);
    name = x?.name ?? '';
    menge = x?.menge ?? '';
    fehler = null;
  });

  const offenLesen = () => !!e;
  const offenSetzen = (v) => {
    if (!v) einkauf.bearbeiten = null;
  };

  async function absenden(ev) {
    ev.preventDefault();
    if (speichert) return;
    if (!name.trim()) {
      fehler = 'Bitte einen Namen eingeben.';
      return;
    }
    speichert = true;
    try {
      await aendern(e.id, { name: name.trim(), menge: menge.trim() });
      einkauf.bearbeiten = null;
    } catch (f) {
      fehler = f.message;
    } finally {
      speichert = false;
    }
  }

  async function weg() {
    const x = e;
    einkauf.bearbeiten = null;
    await entfernen(x);
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel="Eintrag ändern">
  {#if e}
    <form class="ws-stack" onsubmit={absenden} novalidate>
      <div class="ws-field">
        <label class="ws-label" for="ek-name">Was</label>
        <input class="ws-input" id="ek-name" bind:value={name} maxlength="120" autocomplete="off" />
      </div>
      <div class="ws-field">
        <label class="ws-label" for="ek-menge">Menge <span class="ws-subtle">(optional)</span></label>
        <input class="ws-input ws-input--mono" id="ek-menge" bind:value={menge} maxlength="40" autocomplete="off" placeholder="z. B. 500 g" />
      </div>
      {#if e.quelle}<p class="ws-subtle">Aus dem Wochenplan: {e.quelle}</p>{/if}
      {#if fehler}
        <div class="ws-alert ws-alert--danger" role="alert">
          <Icon name="circle-x" />
          <div><div class="ws-alert__body">{fehler}</div></div>
        </div>
      {/if}
      <div class="hn-sheet__foot">
        <button type="button" class="ws-btn ws-btn--ghost hn-links" onclick={weg}>Von der Liste nehmen</button>
        <button type="button" class="ws-btn" onclick={() => (einkauf.bearbeiten = null)}>Abbrechen</button>
        <button type="submit" class="ws-btn ws-btn--primary" disabled={speichert}>Speichern</button>
      </div>
    </form>
  {/if}
</Sheet>
