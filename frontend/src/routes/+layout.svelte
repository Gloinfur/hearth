<script>
  // Schriften lokal (keine Anfragen an Google), danach Werkstatt v1.1.0 aus dem Submodul, dann Hearth-Ergänzungen
  import '@fontsource/ibm-plex-sans/400.css';
  import '@fontsource/ibm-plex-sans/500.css';
  import '@fontsource/ibm-plex-sans/600.css';
  import '@fontsource/ibm-plex-mono/400.css';
  import '@fontsource/ibm-plex-mono/500.css';
  import '../../../vendor/styleguides/werkstatt/css/tokens.css';
  import '../../../vendor/styleguides/werkstatt/css/components.css';
  import '../app.css';

  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { kernLaden } from '$kern/api.js';
  import { navigation } from '$kern/module.js';
  import { ichPerson, themeSetzen, zustand } from '$kern/zustand.svelte.js';
  import Avatar from '$kern/Avatar.svelte';
  import Icon from '$kern/Icon.svelte';
  import Icons from '$kern/Icons.svelte';
  import Leer from '$kern/Leer.svelte';
  import Toast from '$kern/Toast.svelte';
  import WerBistDu from '$kern/WerBistDu.svelte';

  let { children } = $props();

  onMount(kernLaden);

  const nav = $derived(navigation(zustand.module));
  const aktuell = $derived(page.url.pathname.split('/')[1] || 'heute');
  const titel = $derived(nav.find((n) => n.id === aktuell)?.name ?? 'Hearth');
  // Handy: Heute + 4 Module + Mehr in der unteren Leiste, weitere Module nur unter „Mehr“
  const extra = (i) => i > 4 && i < nav.length - 1;

  let main = $state();
  let ersterWechsel = true;
  $effect(() => {
    page.url.pathname; // bei Seitenwechsel Fokus auf den Inhalt (Screenreader, Tastatur)
    if (ersterWechsel) ersterWechsel = false;
    else main?.focus({ preventScroll: true });
  });
</script>

<svelte:head><title>{titel === 'Hearth' ? 'Hearth' : `${titel} – Hearth`}</title></svelte:head>

<Icons />

{#if !zustand.geladen}
  <div class="hn-mitte" aria-busy="true"><p class="ws-muted">Hearth lädt …</p></div>
{:else if zustand.fehler && zustand.personen.length === 0}
  <div class="hn-mitte">
    <Leer icon="alert" titel="Hearth ist nicht erreichbar" text={zustand.fehler}>
      <button class="ws-btn ws-btn--primary" onclick={kernLaden}><Icon name="refresh" />Erneut versuchen</button>
    </Leer>
  </div>
{:else if aktuell === 'wand'}
  <!-- Wandtablet: Vollbild ohne Navigation, nur lesen, daher auch ohne Profil -->
  {@render children()}
{:else if !ichPerson() || zustand.wechseln}
  <WerBistDu />
{:else}
  <div class="ws-app">
    <nav class="ws-nav" aria-label="Hauptnavigation">
      <div class="ws-nav__brand"><Icon name="home" />Hearth</div>
      {#each nav as eintrag, i (eintrag.id)}
        <a
          class="ws-nav__item"
          class:hn-nav-extra={extra(i)}
          href={eintrag.href}
          aria-current={eintrag.id === aktuell ? 'page' : undefined}
          ><Icon name={eintrag.icon} /><span>{eintrag.name}</span></a
        >
      {/each}
    </nav>

    <header class="ws-app__top">
      <div class="ws-app__title">{titel}</div>
      <button
        class="ws-btn ws-btn--ghost ws-btn--icon"
        aria-label={zustand.theme === 'dark' ? 'Helles Design' : 'Dunkles Design'}
        onclick={() => themeSetzen(zustand.theme === 'dark' ? 'light' : 'dark')}
        ><Icon name={zustand.theme === 'dark' ? 'sun' : 'moon'} /></button
      >
      <button class="ws-avatar-btn" aria-label="Profil wechseln" onclick={() => (zustand.wechseln = true)}>
        <Avatar person={ichPerson()} />
      </button>
    </header>

    <main class="ws-app__main" tabindex="-1" bind:this={main}>
      {#if zustand.fehler}
        <div class="ws-alert ws-alert--danger" role="alert" style="margin-bottom: var(--space-4)">
          <Icon name="circle-x" />
          <div>
            <div class="ws-alert__title">Verbindung unterbrochen</div>
            <div class="ws-alert__body">{zustand.fehler}</div>
          </div>
        </div>
      {/if}
      {@render children()}
    </main>
  </div>
  <Toast />
{/if}
