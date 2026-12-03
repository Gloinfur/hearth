<script>
  // Abschnitt „Datensicherung“ unter „Mehr“: Stand der nächtlichen Sicherung, jetzt sichern, herunterladen.
  // Die Sicherungen liegen auf dem Pi (gleiche SD-Karte), deshalb erinnert Hearth ans Herunterladen.
  import { onMount } from 'svelte';
  import { api } from './api.js';
  import * as datum from './datum.js';
  import Icon from './Icon.svelte';
  import { toast } from './toast.svelte.js';

  const ERINNERN_NACH_TAGEN = 30;

  let s = $state(null);
  let fehler = $state(null);
  let laeuft = $state(false);

  async function laden() {
    try {
      s = await api.get('kern/sicherungen');
      fehler = null;
    } catch (e) {
      fehler = e.message;
    }
  }

  onMount(laden);

  async function jetzt() {
    laeuft = true;
    try {
      const neu = await api.post('kern/sicherungen');
      toast(`Gesichert: ${neu.name} (${groesse(neu.groesse)}).`);
    } catch (e) {
      toast(e.message);
    } finally {
      laeuft = false;
      laden();
    }
  }

  // Nach dem Herunterladen den Hinweis „zuletzt heruntergeladen“ auffrischen
  const geladen = () => setTimeout(laden, 1500);

  const groesse = (b) => (b < 1024 * 1024 ? `${Math.max(1, Math.round(b / 1024))} KB` : `${(b / 1024 / 1024).toFixed(1).replace('.', ',')} MB`);
  const tageHer = (iso) => datum.tageZwischen(datum.heute(), new Date(iso));
  const wann = (iso) => {
    const d = new Date(iso);
    const n = tageHer(iso);
    const uhrzeit = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
    if (n === 0) return `heute, ${uhrzeit}`;
    if (n === 1) return `gestern, ${uhrzeit}`;
    return `${datum.fmtDatum(d)} (${datum.relTag(-n)})`;
  };

  const neueste = $derived(s?.sicherungen[0] ?? null);
  const veraltet = $derived(neueste ? tageHer(neueste.erstellt) >= 2 : false);
  const runterVorTagen = $derived(s?.heruntergeladen ? tageHer(s.heruntergeladen) : null);
  const erinnern = $derived(!!neueste && (runterVorTagen == null || runterVorTagen >= ERINNERN_NACH_TAGEN));
</script>

<section class="hn-section" id="sicherung">
  <div class="hn-section__head">
    <h2><Icon name="database" />Datensicherung</h2>
    {#if s}<span class="ws-count">{s.sicherungen.length}</span>{/if}
  </div>

  {#if fehler}
    <p class="ws-subtle">{fehler}</p>
  {:else if !s}
    <p class="ws-muted" aria-busy="true">Lädt …</p>
  {:else}
    {#if s.fehler}
      <div class="ws-alert ws-alert--danger" role="alert">
        <Icon name="circle-x" />
        <div>
          <div class="ws-alert__title">Letzte Sicherung fehlgeschlagen</div>
          <div class="ws-alert__body">{s.fehler.text} ({wann(s.fehler.zeit)})</div>
        </div>
      </div>
    {/if}

    <div class="ws-card hn-sicherung">
      <dl class="hn-dl">
        <dt>Letzte</dt>
        <dd>
          {#if neueste}
            <span class="ws-badge hn-status {veraltet ? 'ws-badge--warning' : 'ws-badge--success'}"
              ><Icon name={veraltet ? 'alert' : 'circle-check'} />{veraltet ? 'veraltet' : 'aktuell'}</span
            >
            {wann(neueste.erstellt)} · <span class="ws-mono">{groesse(neueste.groesse)}</span>
          {:else}
            noch keine
          {/if}
        </dd>
        <dt>Automatisch</dt>
        <dd>jede Nacht ab {s.stunde} Uhr, aufbewahrt {s.tage} Tage und je Monat eine für {s.monate} Monate</dd>
        <dt>Ort</dt>
        <dd>auf dem Pi: <span class="ws-mono">/opt/hearth/sicherung</span></dd>
        <dt>Heruntergeladen</dt>
        <dd>
          {#if erinnern}
            <span class="ws-badge ws-badge--warning hn-status"><Icon name="alert" />{runterVorTagen == null ? 'noch nie' : datum.relTag(-runterVorTagen)}</span>
          {:else if runterVorTagen != null}
            {wann(s.heruntergeladen)}
          {:else}
            –
          {/if}
        </dd>
      </dl>
      {#if erinnern}
        <p class="ws-subtle">
          Die Sicherungen liegen auf derselben SD-Karte wie die Daten. Lade die neueste ab und zu auf den PC herunter
          (oder automatisch mit <span class="ws-mono">deploy/sicherung_holen.ps1</span>).
        </p>
      {/if}
      <div class="hn-sicherung__aktionen">
        <button class="ws-btn" onclick={jetzt} disabled={laeuft} aria-busy={laeuft}><Icon name="database" />Jetzt sichern</button>
        {#if neueste}
          <a class="ws-btn ws-btn--primary" href="/api/kern/sicherungen/{neueste.name}" download onclick={geladen}
            ><Icon name="download" />Neueste herunterladen</a
          >
        {/if}
      </div>
    </div>

    {#if s.sicherungen.length > 1}
      <details class="hn-details">
        <summary>Alle Sicherungen ({s.sicherungen.length})</summary>
        <ul class="hn-log">
          {#each s.sicherungen as x (x.name)}
            <li>
              <a class="ws-link" href="/api/kern/sicherungen/{x.name}" download onclick={geladen}>{datum.fmtDatum(datum.ausIso(x.datum))}</a>
              <span class="ws-muted">{datum.fmtKurz(datum.ausIso(x.datum)).split(',')[0]}</span>
              <time datetime={x.erstellt}>{groesse(x.groesse)}</time>
            </li>
          {/each}
        </ul>
      </details>
    {/if}
  {/if}
</section>
