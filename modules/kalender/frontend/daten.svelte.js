// Gemeinsamer Zustand und Hilfen für Seite und Widget des Moduls Kalender.
// Termine kommen fertig ausgerechnet vom Backend (Wiederholungen, Ausnahmen, Zeitzone Europe/Berlin);
// hier werden sie nur auf Tage verteilt und gefiltert.

import { api, datum } from '$kern';

const AUS = 'hearth.kalender.aus';

function ausLesen() {
  try {
    const l = JSON.parse(localStorage.getItem(AUS) ?? '[]');
    return Array.isArray(l) ? l.filter((x) => typeof x === 'string') : [];
  } catch {
    return [];
  }
}

/** Montag der Woche von d */
export function wochenStart(d) {
  return datum.plusTage(d, -((d.getDay() + 6) % 7));
}

export const kal = $state({
  /** Kalender mit Name, Farbe, Stand, Fehler (nie die Adressen) */
  kalender: [],
  termine: [],
  geladen: false,
  fehler: null,
  /** auf diesem Gerät ausgeblendete Kalender (ids) */
  aus: ausLesen(),
  /** Montag der gezeigten Woche */
  woche: wochenStart(datum.heute()),
  /** offener Termin im Detail-Sheet */
  detail: null,
  aktualisiert: false
});

export const iso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** "2026-12-08" oder "2026-12-08T16:30" → Date (lokal) */
export function alsDatum(text) {
  const [j, m, t] = text.slice(0, 10).split('-').map(Number);
  const d = new Date(j, m - 1, t);
  if (text.length > 10) d.setHours(Number(text.slice(11, 13)), Number(text.slice(14, 16)));
  return d;
}

// ---------- Laden ----------

let nummer = 0;
let nachladen = null;

/** Termine im Zeitraum holen: { kalender, termine, heute } */
export const zeitraumLaden = (von, bis) => api.get(`kalender/termine?von=${iso(von)}&bis=${iso(bis)}`);

/** Woche der Seite laden. Läuft im Backend gerade ein Abruf, wird kurz danach noch einmal gefragt. */
export async function laden() {
  const meine = ++nummer;
  const von = kal.woche;
  try {
    const r = await zeitraumLaden(von, datum.plusTage(von, 6));
    if (meine !== nummer) return;
    kal.kalender = r.kalender;
    kal.termine = r.termine;
    kal.fehler = null;
    clearTimeout(nachladen);
    if (r.kalender.some((k) => k.laeuft)) nachladen = setTimeout(laden, 4000);
  } catch (e) {
    if (meine === nummer) kal.fehler = e.message;
  } finally {
    if (meine === nummer) kal.geladen = true;
  }
}

/** Lädt neu, sobald die App wieder sichtbar wird. Gibt Aufräumfunktion zurück. */
export function beobachten() {
  laden();
  const sichtbar = () => document.visibilityState === 'visible' && laden();
  document.addEventListener('visibilitychange', sichtbar);
  return () => {
    document.removeEventListener('visibilitychange', sichtbar);
    clearTimeout(nachladen);
  };
}

export function wocheSetzen(montag) {
  kal.woche = montag;
  kal.termine = [];
  kal.geladen = false;
  laden();
}

export async function aktualisieren() {
  kal.aktualisiert = true;
  try {
    kal.kalender = await api.post('kalender/aktualisieren');
    await laden();
  } catch (e) {
    kal.fehler = e.message;
  } finally {
    kal.aktualisiert = false;
  }
}

// ---------- Filter (je Gerät) ----------

export function kalenderUmschalten(id) {
  kal.aus = kal.aus.includes(id) ? kal.aus.filter((x) => x !== id) : [...kal.aus, id];
  try {
    localStorage.setItem(AUS, JSON.stringify(kal.aus));
  } catch {
    /* privates Fenster o. ä. */
  }
}

export const sichtbar = (t, aus = kal.aus) => t.kalender.some((id) => !aus.includes(id));

// ---------- Anzeige ----------

/** Kalender eines Termins in Anzeigereihenfolge, ausgeblendete zuletzt */
export function kalenderVon(t, alle = kal.kalender, aus = kal.aus) {
  const l = t.kalender.map((id) => alle.find((k) => k.id === id)).filter(Boolean);
  return [...l.filter((k) => !aus.includes(k.id)), ...l.filter((k) => aus.includes(k.id))];
}

/** Titel für die Liste: bei Geburtstagen „Max wird 40“ */
export function titel(t) {
  const g = t.geburtstag;
  if (!g) return t.titel;
  if (g.name) return g.alter ? `${g.name} wird ${g.alter}` : `${g.name} hat Geburtstag`;
  return g.titel;
}

const zeit = (text) => text.slice(11, 16);

/** Letzter Tag, den ein Termin belegt (ISO). Ganztägig: Ende ist exklusiv; um 00:00 endend: Vortag. */
export function letzterTag(t) {
  if (t.ganztaegig || (t.ende.slice(11) === '00:00' && t.ende.slice(0, 10) > t.beginn.slice(0, 10))) {
    return iso(datum.plusTage(alsDatum(t.ende.slice(0, 10)), -1));
  }
  return t.ende.slice(0, 10);
}

/** Verteilt Termine auf die Tage ab ``von`` (n Tage). Mehrtägige stehen an jedem Tag. */
export function tage(von, n, termine, aus = kal.aus) {
  const heute = iso(datum.heute());
  return Array.from({ length: n }, (_, i) => {
    const d = datum.plusTage(von, i);
    const tag = iso(d);
    const eintraege = termine
      .filter((t) => sichtbar(t, aus) && t.beginn.slice(0, 10) <= tag && letzterTag(t) >= tag)
      .map((t) => ({ t, ...zeitAnzeige(t, tag) }))
      .sort((a, b) => a.rang - b.rang || a.sort.localeCompare(b.sort));
    return { d, tag, heute: tag === heute, eintraege };
  });
}

/** Was links in der Zeitspalte steht, je Tag */
function zeitAnzeige(t, tag) {
  const start = t.beginn.slice(0, 10);
  const ende = letzterTag(t);
  if (t.ganztaegig) {
    const mehr = start !== ende;
    return { von: null, bis: null, ganz: true, hinweis: mehr ? `Tag ${datum.tageZwischen(alsDatum(tag), alsDatum(start)) + 1} von ${datum.tageZwischen(alsDatum(ende), alsDatum(start)) + 1}` : '', rang: 0, sort: '' };
  }
  if (start === tag && ende === tag) {
    return { von: zeit(t.beginn), bis: t.ende === t.beginn ? '' : zeit(t.ende), ganz: false, hinweis: '', rang: 1, sort: t.beginn };
  }
  if (start === tag) {
    return { von: zeit(t.beginn), bis: '', ganz: false, hinweis: `bis ${datum.fmtKurz(alsDatum(t.ende))}, ${zeit(t.ende)}`, rang: 1, sort: t.beginn };
  }
  if (ende === tag) {
    return { von: null, bis: `bis ${zeit(t.ende)}`, ganz: false, hinweis: 'Fortsetzung', rang: 0, sort: '' };
  }
  return { von: null, bis: null, ganz: true, hinweis: 'Fortsetzung', rang: 0, sort: '' };
}

/** Zeitraum eines Termins als Text für Details */
export function zeitraumText(t) {
  const b = alsDatum(t.beginn);
  if (t.ganztaegig) {
    const letzter = alsDatum(letzterTag(t));
    return datum.tageZwischen(letzter, b) === 0 ? `${datum.fmtLang(b)}, ganztägig` : `${datum.fmtLang(b)} bis ${datum.fmtLang(letzter)}`;
  }
  const e = alsDatum(t.ende);
  if (t.beginn.slice(0, 10) === letzterTag(t)) {
    return `${datum.fmtLang(b)}, ${zeit(t.beginn)}${t.ende !== t.beginn ? `–${zeit(t.ende)}` : ''} Uhr`;
  }
  return `${datum.fmtLang(b)}, ${zeit(t.beginn)} Uhr bis ${datum.fmtLang(e)}, ${zeit(t.ende)} Uhr`;
}

/** „vor 5 Min.“, „um 14:02“, „am 01.12.“ für den Stand eines Kalenders */
export function standText(abgerufen) {
  if (!abgerufen) return 'noch nie abgerufen';
  const d = new Date(abgerufen);
  const min = Math.round((Date.now() - d.getTime()) / 60000);
  if (min < 1) return 'gerade eben';
  if (min < 60) return `vor ${min} Min.`;
  if (datum.tageZwischen(datum.heute(), d) === 0) return `heute ${d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}`;
  return `am ${datum.fmtDatum(d)}`;
}

export const KW = (d) => {
  const x = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  x.setUTCDate(x.getUTCDate() + 4 - (x.getUTCDay() || 7));
  return Math.ceil(((x - Date.UTC(x.getUTCFullYear(), 0, 1)) / 86400000 + 1) / 7);
};
