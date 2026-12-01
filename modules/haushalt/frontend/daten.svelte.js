// Gemeinsamer Zustand für Seite und Widget des Moduls Haushalt.
// Fälligkeit (faellig_am, tage_bis, erledigt_heute) rechnet das Backend, damit alle Geräte denselben „heute“ haben.

import { api, datum, toast } from '$kern';

export const PFAD = { aufgabe: 'aufgaben', pflanze: 'pflanzen' };
const SCHLUESSEL_NUR_MEINE = 'hearth-haushalt-nur-meine';

function nurMeineLesen() {
  try {
    return localStorage.getItem(SCHLUESSEL_NUR_MEINE) === '1';
  } catch {
    return false;
  }
}

export const haushalt = $state({
  /** @type {any[]} */ aufgaben: [],
  /** @type {any[]} */ pflanzen: [],
  geladen: false,
  fehler: null,
  nurMeine: nurMeineLesen(),
  /** Einträge, deren Abhaken gerade unterwegs ist: { 'aufgabe-3': true } */
  beschaeftigt: {},
  /** offene Sheets: Detail zeigt {typ,id}, Formular {typ, eintrag|null} */
  detail: null,
  formular: null
});

export function nurMeineSetzen(wert) {
  haushalt.nurMeine = wert;
  try {
    localStorage.setItem(SCHLUESSEL_NUR_MEINE, wert ? '1' : '0');
  } catch {
    /* egal */
  }
}

export async function laden() {
  try {
    const [aufgaben, pflanzen] = await Promise.all([api.get('haushalt/aufgaben'), api.get('haushalt/pflanzen')]);
    haushalt.aufgaben = aufgaben;
    haushalt.pflanzen = pflanzen;
    haushalt.fehler = null;
  } catch (e) {
    haushalt.fehler = e.message;
  } finally {
    haushalt.geladen = true;
  }
}

/** Lädt neu, sobald die App wieder sichtbar wird (anderes Gerät hat abgehakt, neuer Tag). Gibt Aufräumfunktion zurück. */
export function beobachten() {
  laden();
  const sichtbar = () => document.visibilityState === 'visible' && laden();
  document.addEventListener('visibilitychange', sichtbar);
  return () => document.removeEventListener('visibilitychange', sichtbar);
}

export const liste = (typ) => (typ === 'pflanze' ? haushalt.pflanzen : haushalt.aufgaben);
export const finden = (typ, id) => liste(typ).find((e) => e.id === id) ?? null;

function ersetzen(e) {
  const l = liste(e.typ);
  const i = l.findIndex((x) => x.id === e.id);
  if (i >= 0) l[i] = e;
  else l.push(e);
}

function entfernen(typ, id) {
  const l = liste(typ);
  const i = l.findIndex((x) => x.id === id);
  if (i >= 0) l.splice(i, 1);
}

/** "2026-12-08" → Date (lokale Mitternacht) */
export function alsDatum(iso) {
  const [j, m, t] = iso.split('-').map(Number);
  return new Date(j, m - 1, t);
}

// ---------- Status: Rot überfällig, Blau heute, Grün erledigt (Farbe + Icon + Text) ----------

export function status(e) {
  if (e.erledigt_heute) return { rang: 3, klasse: 'ws-badge--success', icon: 'circle-check', text: 'erledigt' };
  const n = e.tage_bis;
  if (n < 0) return { rang: 0, klasse: 'ws-badge--danger', icon: 'alert', text: `überfällig · ${n === -1 ? '1 Tag' : `${-n} Tage`}` };
  if (n === 0) return { rang: 1, klasse: 'ws-badge--info', icon: 'clock', text: 'heute fällig' };
  return { rang: 2, klasse: '', icon: null, text: datum.relTag(n) };
}

/** überfällig, heute fällig, demnächst, erledigt; innerhalb nach Tagen und Name */
export const sortiert = (l) =>
  l.slice().sort((a, b) => status(a).rang - status(b).rang || a.tage_bis - b.tage_bis || a.name.localeCompare(b.name, 'de'));

export const offenFaellig = (e) => !e.erledigt_heute && e.tage_bis <= 0;

/** Alle bekannten Räume und Standorte, für die Vorschlagsliste im Formular */
export function orte() {
  return [...new Set([...haushalt.aufgaben, ...haushalt.pflanzen].map((e) => e.ort))].sort((a, b) => a.localeCompare(b, 'de'));
}

/** nach Ort gruppiert, Gruppen alphabetisch, Einträge nach Status */
export function gruppiert(l) {
  const g = new Map();
  for (const e of l) g.set(e.ort, [...(g.get(e.ort) ?? []), e]);
  return [...g.entries()].sort(([a], [b]) => a.localeCompare(b, 'de')).map(([ort, eintraege]) => ({ ort, eintraege: sortiert(eintraege) }));
}

// ---------- Aktionen ----------

const erledigtWort = (typ) => (typ === 'pflanze' ? 'gegossen' : 'erledigt');

export async function abhaken(e) {
  const schluessel = `${e.typ}-${e.id}`;
  if (haushalt.beschaeftigt[schluessel]) return;
  haushalt.beschaeftigt[schluessel] = true;
  const url = `haushalt/${PFAD[e.typ]}/${e.id}/erledigt`;
  try {
    if (e.erledigt_heute) {
      ersetzen(await api.delete(url));
      toast(`${e.name} wieder offen.`);
    } else {
      const neu = await api.post(url);
      ersetzen(neu);
      toast(`${e.name} ${erledigtWort(e.typ)}. Nächstes Mal ${datum.fmtKurz(alsDatum(neu.faellig_am))}`, async () => {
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
    delete haushalt.beschaeftigt[schluessel];
  }
}

/** Anlegen (eintrag null) oder ändern. Wirft ApiFehler, damit das Formular offen bleiben kann. */
export async function speichern(typ, id, daten) {
  if (id == null) {
    const neu = await api.post(`haushalt/${PFAD[typ]}`, daten);
    ersetzen(neu);
    toast(`${neu.name} angelegt. Fällig ab heute.`, async () => {
      try {
        await api.delete(`haushalt/${PFAD[typ]}/${neu.id}`);
        entfernen(typ, neu.id);
      } catch (f) {
        toast(f.message);
      }
    });
    return neu;
  }
  const geaendert = await api.put(`haushalt/${PFAD[typ]}/${id}`, daten);
  ersetzen(geaendert);
  toast(`${geaendert.name} gespeichert.`);
  return geaendert;
}

export async function loeschen(e) {
  await api.delete(`haushalt/${PFAD[e.typ]}/${e.id}`);
  entfernen(e.typ, e.id);
  toast(`${e.name} gelöscht.`);
}

export const verlauf = (e) => api.get(`haushalt/${PFAD[e.typ]}/${e.id}/verlauf`);
