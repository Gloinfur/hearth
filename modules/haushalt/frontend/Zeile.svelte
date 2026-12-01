<script>
  // Ein Listeneintrag: Abhak-Feld (eckig = Aufgabe, rund = Pflanze), Name, Status, Zuständige(r)
  import { Avatar, Icon, person } from '$kern';
  import { abhaken, haushalt, status } from './daten.svelte.js';

  let { eintrag: e, ortZeigen = true } = $props();

  const st = $derived(status(e));
  const pflanze = $derived(e.typ === 'pflanze');
  const label = $derived(
    e.erledigt_heute ? `${e.name}: Erledigt zurücknehmen` : `${e.name} als ${pflanze ? 'gegossen' : 'erledigt'} markieren`
  );
  const meta = $derived(
    [ortZeigen ? e.ort : null, e.erledigt_heute ? `von ${person(e.erledigt_von)?.name ?? 'jemandem'}` : `alle ${e.intervall_tage} Tage`]
      .filter(Boolean)
      .join(' · ')
  );
</script>

<div class="ws-list-item" data-done={e.erledigt_heute}>
  <button
    class="ws-check"
    class:ws-check--round={pflanze}
    role="checkbox"
    aria-checked={e.erledigt_heute}
    aria-label={label}
    aria-busy={haushalt.beschaeftigt[`${e.typ}-${e.id}`] ? 'true' : undefined}
    onclick={() => abhaken(e)}
  >
    <span class="ws-check__box"><Icon name="check" /></span>
  </button>
  <button class="ws-list-item__body" aria-label="Details zu {e.name}" onclick={() => (haushalt.detail = { typ: e.typ, id: e.id })}>
    <span class="ws-list-item__title">{e.name}</span>
    <span class="ws-list-item__meta">
      <span class="ws-badge hn-status {st.klasse}">{#if st.icon}<Icon name={st.icon} />{/if}{st.text}</span>
      <span>{meta}</span>
    </span>
  </button>
  <div class="ws-list-item__side">
    {#if !pflanze}<Avatar person={person(e.zustaendig)} groesse="sm" />{/if}
  </div>
</div>
