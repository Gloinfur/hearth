<script>
  // Wandtablet (/wand): große, ruhige Ansicht für den Flur. Uhr und Datum vom Kern, darunter die
  // Wand-Bausteine der Module (frontend/index.js: Wand) in der Reihenfolge von module.json "wand_position".
  // Nur lesen, braucht kein Profil. Hell am Tag, dunkel am Abend (je Gerät umstellbar).
  import { onMount } from 'svelte';
  import { Icon, zustand } from '$kern';
  import { frontends } from '$kern/module.js';
  import { wandModule } from '$kern/heute.svelte.js';

  const SCHLUESSEL = 'hearth-wand-theme';
  const MODI = [
    { id: 'auto', text: 'Automatisch', icon: 'clock' },
    { id: 'light', text: 'Hell', icon: 'sun' },
    { id: 'dark', text: 'Dunkel', icon: 'moon' }
  ];

  let jetzt = $state(new Date());
  let modus = $state('auto');
  let leiste = $state(true);
  let leisteZeit = null;

  const bausteine = $derived(wandModule(zustand.module).map((m) => ({ modul: m, Wand: frontends[m.id].Wand })));
  const uhr = $derived(jetzt.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }));
  const datum = $derived(jetzt.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' }));
  // Automatisch: hell von 7 bis 20:59 Uhr, sonst dunkel
  const theme = $derived(modus === 'auto' ? (jetzt.getHours() >= 7 && jetzt.getHours() < 21 ? 'light' : 'dark') : modus);
  const nacht = $derived(jetzt.getHours() >= 22 || jetzt.getHours() < 6);

  $effect(() => {
    document.documentElement.dataset.theme = theme;
  });

  function leisteZeigen() {
    leiste = true;
    clearTimeout(leisteZeit);
    leisteZeit = setTimeout(() => (leiste = false), 8000);
  }

  function modusSetzen(m) {
    modus = m;
    try {
      localStorage.setItem(SCHLUESSEL, m);
    } catch {
      /* egal */
    }
  }

  async function vollbild() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {
      /* Browser erlaubt es nicht */
    }
  }

  onMount(() => {
    try {
      const m = localStorage.getItem(SCHLUESSEL);
      if (MODI.some((x) => x.id === m)) modus = m;
    } catch {
      /* egal */
    }
    const takt = setInterval(() => (jetzt = new Date()), 5000);
    leisteZeigen();
    return () => {
      clearInterval(takt);
      clearTimeout(leisteZeit);
      document.documentElement.dataset.theme = zustand.theme; // Theme der App wiederherstellen
    };
  });
</script>

<svelte:head><title>Hearth an der Wand</title></svelte:head>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="hn-wand" class:hn-wand--nacht={nacht} onclick={leisteZeigen} onpointermove={leisteZeigen}>
  <header class="hn-wand__kopf">
    <div>
      <div class="hn-wand__uhr ws-mono">{uhr}</div>
      <div class="hn-wand__datum">{datum}</div>
    </div>
    <nav class="hn-wand__leiste" class:hn-wand__leiste--weg={!leiste} aria-label="Wandansicht">
      <div class="hn-segment" role="group" aria-label="Helligkeit">
        {#each MODI as m (m.id)}
          <button type="button" aria-pressed={modus === m.id} onclick={() => modusSetzen(m.id)}><Icon name={m.icon} />{m.text}</button>
        {/each}
      </div>
      <button class="ws-btn" onclick={vollbild}><Icon name="maximize" />Vollbild</button>
      <a class="ws-btn" href="/" style="text-decoration: none"><Icon name="x" />Beenden</a>
    </nav>
  </header>

  <main class="hn-wand__raster">
    {#each bausteine as { modul, Wand } (modul.id)}
      <Wand {modul} />
    {:else}
      <div class="hn-wand-karte"><p>Kein eingeschaltetes Modul hat eine Wandansicht.</p></div>
    {/each}
  </main>
</div>
