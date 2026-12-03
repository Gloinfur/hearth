// Datumshilfen im deutschen Format (Werkstatt: Datum 30.11.2026, relative Zeiten mit absolutem Tooltip)

export function heute() {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
}

/** "2026-12-08" → Date (lokale Mitternacht) */
export function ausIso(text) {
  const [j, m, t] = text.slice(0, 10).split('-').map(Number);
  return new Date(j, m - 1, t);
}

export function plusTage(d, n) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

/** Ganze Tage von b bis a (a − b), unabhängig von Sommer-/Winterzeit */
export function tageZwischen(a, b) {
  const utc = (d) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  return Math.round((utc(a) - utc(b)) / 86400000);
}

export const fmtLang = (d) => d.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
export const fmtKurz = (d) =>
  d.toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'numeric' }).replace('.,', ',');
export const fmtDatum = (d) => d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });

export const tageText = (n) => (n === 1 ? '1 Tag' : `${n} Tagen`);

export function relTag(n) {
  if (n === 0) return 'heute';
  if (n === 1) return 'morgen';
  if (n === -1) return 'gestern';
  return n > 0 ? `in ${tageText(n)}` : `vor ${tageText(-n)}`;
}
