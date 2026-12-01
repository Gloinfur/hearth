<script>
  // Details eines Eintrags mit Verlauf („wer hat wann“), Bearbeiten und Abhaken
  import { Avatar, datum, Icon, person, Sheet } from '$kern';
  import { abhaken, alsDatum, finden, haushalt, status, verlauf } from './daten.svelte.js';

  const e = $derived(haushalt.detail ? finden(haushalt.detail.typ, haushalt.detail.id) : null);
  const pflanze = $derived(e?.typ === 'pflanze');
  const st = $derived(e ? status(e) : null);

  let eintraege = $state([]);
  let verlaufFehler = $state(null);

  // Sheet folgt haushalt.detail; Schließen setzt es zurück
  const offenLesen = () => !!e;
  const offenSetzen = (v) => {
    if (!v) haushalt.detail = null;
  };

  // Verlauf neu laden, wenn sich der Eintrag ändert (z. B. nach Abhaken)
  $effect(() => {
    if (!e) return;
    e.zuletzt; // Abhängigkeit
    verlauf(e)
      .then((v) => ((eintraege = v), (verlaufFehler = null)))
      .catch((f) => (verlaufFehler = f.message));
  });

  function bearbeiten() {
    const eintrag = e;
    haushalt.detail = null;
    haushalt.formular = { typ: eintrag.typ, eintrag };
  }

  async function knopf() {
    const eintrag = e;
    haushalt.detail = null;
    await abhaken(eintrag);
  }
</script>

<Sheet bind:offen={offenLesen, offenSetzen} titel={e?.name ?? ''}>
  {#if e}
    <dl class="hn-dl">
      <dt>{pflanze ? 'Standort' : 'Raum'}</dt>
      <dd>{e.ort}</dd>
      <dt>Intervall</dt>
      <dd>alle <span class="ws-mono">{e.intervall_tage}</span> {e.intervall_tage === 1 ? 'Tag' : 'Tage'}</dd>
      <dt>Fällig</dt>
      <dd>
        {datum.fmtKurz(alsDatum(e.faellig_am))}
        {#if e.erledigt_heute}({datum.relTag(e.tage_bis)}){:else}·
          <span class="ws-badge hn-status {st.klasse}">{#if st.icon}<Icon name={st.icon} />{/if}{st.text}</span>{/if}
      </dd>
      {#if !pflanze}
        <dt>Zuständig</dt>
        <dd class="ws-row"><Avatar person={person(e.zustaendig)} groesse="sm" />{person(e.zustaendig)?.name ?? e.zustaendig}</dd>
      {/if}
      {#if e.hinweis}
        <dt>Hinweis</dt>
        <dd>{e.hinweis}</dd>
      {/if}
    </dl>

    <div class="ws-label">Verlauf</div>
    {#if verlaufFehler}
      <p class="ws-subtle">{verlaufFehler}</p>
    {:else if eintraege.length === 0}
      <p class="ws-subtle">Noch nie {pflanze ? 'gegossen' : 'erledigt'}.</p>
    {:else}
      <ul class="hn-log">
        {#each eintraege as l, i (i)}
          <li>
            <Avatar person={person(l.person)} groesse="sm" />{person(l.person)?.name ?? l.person} hat {pflanze ? 'gegossen' : 'erledigt'}
            <time datetime={l.datum}>{datum.fmtDatum(alsDatum(l.datum))}</time>
          </li>
        {/each}
      </ul>
    {/if}

    <div class="hn-sheet__foot">
      <button type="button" class="ws-btn ws-btn--ghost" onclick={bearbeiten}>Bearbeiten</button>
      <button type="button" class="ws-btn ws-btn--primary" onclick={knopf}>
        <Icon name={e.erledigt_heute ? 'undo' : 'check'} />{e.erledigt_heute ? 'Zurücknehmen' : pflanze ? 'Gegossen' : 'Erledigt'}
      </button>
    </div>
  {/if}
</Sheet>
