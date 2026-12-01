// Gemeinsamer Zustand für Seite und Widget des Moduls Essen.
// „zuletzt gekocht“ (tage_seit, gekocht_heute) und das Gewicht für den Zufallsvorschlag rechnet das Backend.

import { api, datum, toast } from '$kern';

export const essen = $state({
  /** @type {any[]} */ gerichte: [],
  geladen: false,
  fehler: null,
  /** Filter der Seite (nicht gespeichert, gelten bis zum Neuladen der App) */
  filter: { favorit: false, schnell: false, vegetarisch: false, suche: '' },
  /** id des Vorschlags auf der Seite („Was kochen wir?“), null = zu */
  idee: null,
  /** offene Sheets: Detail zeigt id, Formular { gericht | null } */
  detail: null,
  formular: null,
  beschaeftigt: false
});

export async function laden() {
  try {
    essen.gerichte = await api.get('essen/gerichte');
    essen.fehler = null;
  } catch (e) {
    essen.fehler = e.message;
  } finally {
    essen.geladen = true;
  }
}

/** Lädt neu, sobald die App wieder sichtbar wird. Gibt Aufräumfunktion zurück. */
export function beobachten() {
  laden();
  const sichtbar = () => document.visibilityState === 'visible' && laden();
  document.addEventListener('visibilitychange', sichtbar);
  return () => document.removeEventListener('visibilitychange', sichtbar);
}

export const finden = (id) => essen.gerichte.find((g) => g.id === id) ?? null;

function ersetzen(g) {
  const i = essen.gerichte.findIndex((x) => x.id === g.id);
  if (i >= 0) essen.gerichte[i] = g;
  else {
    essen.gerichte.push(g);
    essen.gerichte.sort((a, b) => a.name.localeCompare(b.name, 'de', { sensitivity: 'base' }));
  }
}

function entfernen(id) {
  const i = essen.gerichte.findIndex((x) => x.id === id);
  if (i >= 0) essen.gerichte.splice(i, 1);
  if (essen.idee === id) essen.idee = null;
}

// ---------- Filter ----------

export const filterAktiv = () => {
  const f = essen.filter;
  return f.favorit || f.schnell || f.vegetarisch || f.suche.trim() !== '';
};

export function filterZuruecksetzen() {
  essen.filter = { favorit: false, schnell: false, vegetarisch: false, suche: '' };
}

const klein = (s) => s.toLocaleLowerCase('de');

export function gefiltert(l = essen.gerichte, f = essen.filter) {
  const suche = klein(f.suche.trim());
  return l.filter(
    (g) =>
      (!f.favorit || g.charlotte_favorit) &&
      (!f.schnell || g.schnell) &&
      (!f.vegetarisch || g.vegetarisch) &&
      (!suche || [g.name, g.beschreibung, ...g.zutaten.map((z) => z.name)].some((t) => klein(t).includes(suche)))
  );
}

// ---------- Zufallsvorschlag ----------

/** Gewichteter Zufall (Gewicht aus dem Backend). Heute Gekochtes und der bisherige Vorschlag nur, wenn nichts anderes bleibt. */
export function vorschlagen(kandidaten, bisher = null) {
  let pool = kandidaten.filter((g) => g.id !== bisher && !g.gekocht_heute);
  if (!pool.length) pool = kandidaten.filter((g) => g.id !== bisher);
  if (!pool.length) pool = kandidaten;
  if (!pool.length) return null;
  const summe = pool.reduce((s, g) => s + g.gewicht, 0);
  let r = Math.random() * summe;
  for (const g of pool) {
    r -= g.gewicht;
    if (r < 0) return g.id;
  }
  return pool[pool.length - 1].id;
}

// ---------- Anzeige ----------

export const WERTUNGEN = [
  { wert: 'ja', text: 'Mag ich', icon: 'thumb-up', klasse: 'ws-badge--success' },
  { wert: 'geht', text: 'Geht so', icon: 'minus', klasse: '' },
  { wert: 'nein', text: 'Mag ich nicht', icon: 'thumb-down', klasse: 'ws-badge--danger' }
];
export const wertung = (w) => WERTUNGEN.find((x) => x.wert === w) ?? null;

export function zuletztText(g) {
  if (g.gekocht_heute) return 'heute gekocht';
  if (g.tage_seit == null) return 'noch nie gekocht';
  return `zuletzt ${datum.relTag(-g.tage_seit)}`;
}

export const dauerText = (min) => (min >= 90 && min % 60 === 0 ? `${min / 60} Std.` : `${min} Min.`);

/** "2026-12-08" → Date (lokale Mitternacht) */
export function alsDatum(iso) {
  const [j, m, t] = iso.split('-').map(Number);
  return new Date(j, m - 1, t);
}

/** Zutaten als Text für das Formular, eine pro Zeile */
export const zutatenText = (g) => g.zutaten.map((z) => [z.menge, z.name].filter(Boolean).join(' ')).join('\n');

// ---------- Aktionen ----------

export async function gekocht(g) {
  if (essen.beschaeftigt) return;
  essen.beschaeftigt = true;
  const url = `essen/gerichte/${g.id}/gekocht`;
  try {
    if (g.gekocht_heute) {
      ersetzen(await api.delete(url));
      toast(`${g.name}: „heute gekocht“ zurückgenommen.`);
    } else {
      ersetzen(await api.post(url));
      toast(`${g.name} heute gekocht. Guten Appetit!`, async () => {
        try {
          ersetzen(await api.delete(url));
        } catch (f) {
          toast(f.message);
        }
      });
    }
  } catch (f) {
    toast(f.message);
    if (f.status === 404 || f.status === 409) laden();
  } finally {
    essen.beschaeftigt = false;
  }
}

export async function bewerten(g, wert) {
  try {
    ersetzen(await api.put(`essen/gerichte/${g.id}/bewertung`, { wertung: wert }));
  } catch (f) {
    toast(f.message);
  }
}

export async function favoritSetzen(g, an) {
  try {
    ersetzen(await api.put(`essen/gerichte/${g.id}/favorit`, { charlotte_favorit: an }));
    toast(an ? `${g.name} ist jetzt Charlotte-Favorit.` : `${g.name} ist kein Charlotte-Favorit mehr.`);
  } catch (f) {
    toast(f.message);
  }
}

/** Anlegen (id null) oder ändern. Wirft ApiFehler, damit das Formular offen bleiben kann. */
export async function speichern(id, daten) {
  if (id == null) {
    const neu = await api.post('essen/gerichte', daten);
    ersetzen(neu);
    toast(`${neu.name} angelegt.`, async () => {
      try {
        await api.delete(`essen/gerichte/${neu.id}`);
        entfernen(neu.id);
      } catch (f) {
        toast(f.message);
      }
    });
    return neu;
  }
  const geaendert = await api.put(`essen/gerichte/${id}`, daten);
  ersetzen(geaendert);
  toast(`${geaendert.name} gespeichert.`);
  return geaendert;
}

export async function loeschen(g) {
  await api.delete(`essen/gerichte/${g.id}`);
  entfernen(g.id);
  toast(`${g.name} gelöscht.`);
}

export const verlauf = (g) => api.get(`essen/gerichte/${g.id}/verlauf`);
