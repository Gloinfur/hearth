<script>
  // /einkauf: gemeinsame Liste. Oben eintippen („2 l Milch“), abhaken legt es in den Wagen,
  // abgehakte verschwinden am nächsten Tag von selbst. Alle Geräte gleichen sich alle paar Sekunden ab.
  import { onMount } from 'svelte';
  import { Icon, replaceState } from '$kern';
  import Bearbeiten from './Bearbeiten.svelte';
  import Vorschlaege from './Vorschlaege.svelte';
  import Zeile from './Zeile.svelte';
  import { aufraeumen, einkauf, haeufigLaden, hinzufuegen, imWagen, laden, liveHalten, offen } from './daten.svelte.js';

  let { modul } = $props();

  let text = $state('');
  let feld = $state();
  let sendet = $state(false);

  onMount(() => {
    haeufigLaden();
    // Aus dem Wochenplan: /einkauf?von=JJJJ-MM-TT&bis=JJJJ-MM-TT öffnet gleich die Übernahme
    const q = new URLSearchParams(window.location.search);
    const muster = /^\d{4}-\d{2}-\d{2}$/;
    if (muster.test(q.get('von') ?? '') && muster.test(q.get('bis') ?? '')) {
      einkauf.plan = { von: q.get('von'), bis: q.get('bis') };
      replaceState('/einkauf', {});
    }
    return liveHalten();
  });

  const offene = $derived(offen());
  const wagen = $derived(imWagen());
  const vorschlagListe = $derived(einkauf.haeufig.filter((n) => !offene.some((e) => e.name.toLocaleLowerCase('de') === n.toLocaleLowerCase('de'))));

  async function absenden(ev) {
    ev.preventDefault();
    const t = text.trim();
    if (!t || sendet) return;
    sendet = true;
    if (await hinzufuegen(t)) text = '';
    sendet = false;
    feld?.focus();
  }

  function ausPlan() {
    const d = new Date();
    const iso = (x) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`;
    const bis = new Date(d);
    bis.setDate(bis.getDate() + 6);
    einkauf.plan = { von: iso(d), bis: iso(bis) };
  }
</script>

<form class="hn-einkauf-eingabe" onsubmit={absenden}>
  <input
    class="ws-input"
    bind:this={feld}
    bind:value={text}
    list="einkauf-haeufig"
    maxlength="120"
    autocomplete="off"
    enterkeyhint="done"
    placeholder="Was fehlt? z. B. 2 l Milch"
    aria-label="Was fehlt?"
  />
  <datalist id="einkauf-haeufig">
    {#each vorschlagListe as n (n)}<option value={n}></option>{/each}
  </datalist>
  <button type="submit" class="ws-btn ws-btn--primary" disabled={sendet || !text.trim()}><Icon name="plus" />Dazu</button>
</form>

<div class="hn-toolbar">
  <button class="ws-btn" onclick={ausPlan}><Icon name="essen" />Aus dem Wochenplan</button>
  <span class="ws-subtle hn-live" title="Änderungen von anderen Geräten erscheinen nach wenigen Sekunden"
    ><span class="hn-live__punkt" class:hn-live__punkt--fehler={!!einkauf.fehler}></span>{einkauf.fehler ? 'Abgleich unterbrochen' : 'Abgleich an'}</span
  >
</div>

{#if einkauf.fehler && !einkauf.eintraege.length}
  <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">{modul.name} lässt sich nicht laden</div>
      <div class="ws-alert__body">{einkauf.fehler}</div>
    </div>
    <button class="ws-btn ws-btn--sm" onclick={laden}><Icon name="refresh" />Erneut</button>
  </div>
{/if}

{#if !einkauf.geladen}
  <p class="ws-muted" aria-busy="true">Lädt …</p>
{:else}
  <div class="ws-list">
    {#if offene.length}
      <div class="ws-list__group"><Icon name="cart" />Fehlt noch<span class="ws-count">{offene.length}</span></div>
    {/if}
    {#each offene as e (e.id)}
      <Zeile eintrag={e} />
    {:else}
      <div class="ws-empty ws-empty--inline ws-empty--success">
        <Icon name="circle-check" />
        <div>
          <div class="ws-empty__title">{wagen.length ? 'Alles im Wagen.' : 'Die Liste ist leer.'}</div>
          <div class="ws-empty__text">Oben eintippen, was fehlt. Mengen davor schreiben, z. B. „500 g Hack“.</div>
        </div>
      </div>
    {/each}
    {#if wagen.length}
      <div class="ws-list__group hn-einkauf-wagen">
        <Icon name="check" />Im Wagen<span class="ws-count">{wagen.length}</span>
        <button class="ws-btn ws-btn--ghost ws-btn--sm" onclick={aufraeumen}>Entfernen</button>
      </div>
      {#each wagen as e (e.id)}
        <Zeile eintrag={e} />
      {/each}
    {/if}
  </div>
  <p class="ws-subtle" style="margin-top: var(--space-3)">Abgehakte verschwinden morgen von selbst. Antippen zum Ändern.</p>
{/if}

<Bearbeiten />
<Vorschlaege />

<style>
  .hn-einkauf-eingabe { display: flex; gap: var(--space-2); margin-bottom: var(--space-3); }
  .hn-einkauf-eingabe .ws-input { flex: 1; }
  @media (pointer: coarse) { .hn-einkauf-eingabe .ws-input { height: 44px; font-size: 16px; } }
  .hn-einkauf-wagen .ws-btn { margin-left: auto; }
  .hn-live { margin-left: auto; display: inline-flex; align-items: center; gap: var(--space-2); }
  .hn-live__punkt { width: 8px; height: 8px; border-radius: 50%; background: var(--success); }
  .hn-live__punkt--fehler { background: var(--warning); }
</style>
