// Gemeinsamer Zustand für Seite und Widget des Moduls Essen.
// „zuletzt gekocht“ (tage_seit, gekocht_heute) und das Gewicht für den Zufallsvorschlag rechnet das Backend.

import { api, auffrischen, datum, einmalGleichzeitig, toast } from '$kern';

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

export const laden = einmalGleichzeitig(async () => {
  try {
    essen.gerichte = await api.get('essen/gerichte');
    essen.fehler = null;
  } catch (e) {
    essen.fehler = e.message;
  } finally {
    essen.geladen = true;
  }
});

/** Lädt jetzt und wieder, wenn die App sichtbar wird, alle 10 Minuten und nach Mitternacht. Gibt Aufräumfunktion zurück. */
export const beobachten = () => auffrischen(laden);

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

// ---------- Wochenplan ----------

export const iso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** Montag der Woche von d */
export const wochenStart = (d) => datum.plusTage(d, -((d.getDay() + 6) % 7));

export const WOCHENTAGE = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'];

export const plan = $state({
  /** geplante Tage: { 'JJJJ-MM-TT': { datum, gericht_id, name, text, gericht_geloescht, von } } */
  tage: {},
  /** Montag der gezeigten Woche (Seite /essen/plan) */
  woche: wochenStart(datum.heute()),
  wocheGeladen: false,
  heuteGeladen: false,
  fehler: null,
  /** Tag, dessen Auswahl-Sheet offen ist ('JJJJ-MM-TT') oder null */
  auswahl: null,
  beschaeftigt: false
});

async function zeitraumLaden(von, tage) {
  const liste = await api.get(`essen/plan?von=${iso(von)}&tage=${tage}`);
  for (let i = 0; i < tage; i++) delete plan.tage[iso(datum.plusTage(von, i))];
  for (const e of liste) plan.tage[e.datum] = e;
}

let wochenNummer = 0;
/** Woche der Seite laden (alte Antworten nach schnellem Blättern werden verworfen) */
export async function wocheLaden() {
  const meine = ++wochenNummer;
  const von = plan.woche;
  try {
    const liste = await api.get(`essen/plan?von=${iso(von)}&tage=7`);
    if (meine !== wochenNummer) return;
    for (let i = 0; i < 7; i++) delete plan.tage[iso(datum.plusTage(von, i))];
    for (const e of liste) plan.tage[e.datum] = e;
    plan.fehler = null;
  } catch (e) {
    if (meine === wochenNummer) plan.fehler = e.message;
  } finally {
    if (meine === wochenNummer) plan.wocheGeladen = true;
  }
}

export function wocheSetzen(montag) {
  plan.woche = montag;
  plan.wocheGeladen = false;
  wocheLaden();
}

/** Heute und morgen (für „Heute“ und das Wandtablet) */
export const heuteLaden = einmalGleichzeitig(async () => {
  try {
    await zeitraumLaden(datum.heute(), 2);
    plan.fehler = null;
  } catch (e) {
    plan.fehler = e.message;
  } finally {
    plan.heuteGeladen = true;
  }
});

/** Gerichte und Plan für heute/morgen aktuell halten (Widget, Wandtablet). Gibt Aufräumfunktion zurück. */
export function heuteBeobachten() {
  const a = auffrischen(laden);
  const b = auffrischen(heuteLaden);
  return () => (a(), b());
}

export const geplant = (tagIso) => plan.tage[tagIso] ?? null;

/** Tag planen: { gericht_id } oder { text }. Gibt den neuen Eintrag zurück, wirft ApiFehler. */
export async function planen(tagIso, daten, mitToast = true) {
  const vorher = plan.tage[tagIso] ?? null;
  const neu = await api.put(`essen/plan/${tagIso}`, daten);
  plan.tage[tagIso] = neu;
  if (mitToast) {
    toast(`${tagText(tagIso)}: ${neu.name}`, async () => {
      try {
        await wiederherstellen(tagIso, vorher);
      } catch (f) {
        toast(f.message);
      }
    });
  }
  return neu;
}

async function wiederherstellen(tagIso, vorher) {
  if (vorher) plan.tage[tagIso] = await api.put(`essen/plan/${tagIso}`, vorher.gericht_id != null ? { gericht_id: vorher.gericht_id } : { text: vorher.text });
  else {
    await api.delete(`essen/plan/${tagIso}`);
    delete plan.tage[tagIso];
  }
}

export async function planFreigeben(tagIso) {
  const vorher = plan.tage[tagIso] ?? null;
  if (!vorher) return;
  await api.delete(`essen/plan/${tagIso}`);
  delete plan.tage[tagIso];
  toast(`${tagText(tagIso)} ist wieder frei.`, async () => {
    try {
      await wiederherstellen(tagIso, vorher);
    } catch (f) {
      toast(f.message);
    }
  });
}

/** „Mittwoch“, „heute“, „morgen“ */
export function tagText(tagIso) {
  const n = datum.tageZwischen(datum.ausIso(tagIso), datum.heute());
  if (n === 0) return 'Heute';
  if (n === 1) return 'Morgen';
  return WOCHENTAGE[(datum.ausIso(tagIso).getDay() + 6) % 7];
}

/**
 * Leere Tage der gezeigten Woche ab heute mit gewichteten Zufallsvorschlägen füllen.
 * Gerichte, die in dieser Woche schon geplant sind, kommen nicht doppelt (solange genug da sind).
 */
export async function leereTageFuellen() {
  if (plan.beschaeftigt || !essen.gerichte.length) return;
  plan.beschaeftigt = true;
  const heuteIso = iso(datum.heute());
  const tage = Array.from({ length: 7 }, (_, i) => iso(datum.plusTage(plan.woche, i))).filter((t) => t >= heuteIso);
  const vergeben = new Set(tage.map((t) => plan.tage[t]?.gericht_id).filter((x) => x != null));
  const gefuellt = [];
  try {
    for (const t of tage) {
      if (plan.tage[t]) continue;
      let pool = essen.gerichte.filter((g) => !vergeben.has(g.id));
      if (!pool.length) pool = essen.gerichte;
      const id = vorschlagen(pool);
      if (id == null) break;
      vergeben.add(id);
      await planen(t, { gericht_id: id }, false);
      gefuellt.push(t);
    }
    if (gefuellt.length) {
      toast(gefuellt.length === 1 ? 'Ein Tag gefüllt.' : `${gefuellt.length} Tage gefüllt.`, async () => {
        try {
          for (const t of gefuellt) await wiederherstellen(t, null);
        } catch (f) {
          toast(f.message);
        }
      });
    } else toast('In dieser Woche ist kein Tag mehr frei.');
  } catch (f) {
    toast(f.message);
  } finally {
    plan.beschaeftigt = false;
  }
}

/** Ist das Modul Einkauf eingeschaltet? (Knopf „Auf die Einkaufsliste“) */
export const einkaufAktiv = (module) => module.some((m) => m.id === 'einkauf' && m.aktiv);
