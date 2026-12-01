<script>
  // Seiten aller Module: /<modul>/<rest>. Die Seite kommt aus modules/<id>/frontend/index.js.
  import { page } from '$app/state';
  import { Icon, Leer, zustand } from '$kern';
  import { frontends } from '$kern/module.js';

  const id = $derived(page.params.modul);
  const pfad = $derived(page.params.pfad ?? '');
  const modul = $derived(zustand.module.find((m) => m.id === id));
  const Seite = $derived(frontends[id]?.Seite);
</script>

{#if !modul}
  <Leer icon="alert" titel="Seite nicht gefunden" text="Diese Seite gibt es in Hearth nicht.">
    <a class="ws-btn" href="/">Zurück zu Heute</a>
  </Leer>
{:else if modul.fehler}
  <div class="ws-alert ws-alert--danger" role="alert">
    <Icon name="circle-x" />
    <div>
      <div class="ws-alert__title">{modul.name}: Fehler beim Laden</div>
      <div class="ws-alert__body">Das Modul ist gerade nicht verfügbar, der Rest von Hearth läuft weiter. Details unter „Mehr“.</div>
    </div>
  </div>
{:else if !modul.eingeschaltet}
  <Leer icon={modul.icon} titel="{modul.name} ist ausgeschaltet" text="Einschalten kannst du es unter „Mehr“.">
    <a class="ws-btn" href="/mehr">Zu „Mehr“</a>
  </Leer>
{:else if Seite}
  <Seite {modul} {pfad} />
{:else}
  <Leer icon={modul.icon} titel={modul.name} text={modul.beschreibung}>
    <a class="ws-btn" href="/">Zurück zu Heute</a>
  </Leer>
{/if}
