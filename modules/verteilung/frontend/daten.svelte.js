// Modul Verteilung: Übersicht laden und den Satz fürs Bauchgefühl bilden.

import { api, person } from '$kern';

/** Zahlen für einen Zeitraum holen ({ tage }) */
export const uebersichtLaden = (tage) => api.get(`verteilung/uebersicht?tage=${tage}`);

/** Freundlicher Satz zur Einschätzung aus dem Backend */
export function satz(e) {
  const name = e.person ? (person(e.person)?.name ?? e.person) : '';
  switch (e.art) {
    case 'leer':
      return 'In dieser Zeit wurde noch nichts abgehakt.';
    case 'wenig':
      return 'Noch zu wenig abgehakt für ein Bild.';
    case 'ausgeglichen':
      return 'Ziemlich ausgeglichen.';
    case 'mehr':
      return `${name} hat zuletzt etwas mehr übernommen.`;
    default:
      return `${name} hat zuletzt deutlich mehr übernommen.`;
  }
}

/** Anteile in Prozent, gerundet so, dass sie 100 ergeben */
export function anteile(je, ids) {
  const summe = ids.reduce((s, id) => s + (je[id] ?? 0), 0);
  if (!summe) return Object.fromEntries(ids.map((id) => [id, 0]));
  const roh = ids.map((id) => ((je[id] ?? 0) * 100) / summe);
  const rund = roh.map(Math.floor);
  let rest = 100 - rund.reduce((a, b) => a + b, 0);
  roh
    .map((r, i) => [r - rund[i], i])
    .sort((a, b) => b[0] - a[0])
    .forEach(([, i]) => {
      if (rest-- > 0) rund[i]++;
    });
  return Object.fromEntries(ids.map((id, i) => [id, rund[i]]));
}

/** CSS-Farbe einer Person (Werkstatt-Diagrammfarbe aus dem Profil) */
export const farbe = (p) => `var(--${/^chart-[1-5]$/.test(p?.farbe ?? '') ? p.farbe : 'chart-5'})`;
