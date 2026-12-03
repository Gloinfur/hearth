// Gemeinsamer Zustand für Seite, Kennzahl und Wandtablet des Moduls Einkauf.
// Abgleich zwischen Geräten: solange die Seite offen und sichtbar ist, alle 4 Sekunden „hat sich seit Stand X etwas getan?“.

import { api, auffrischen, einmalGleichzeitig, toast } from '$kern';

export const TAKT_MS = 4000;

export const einkauf = $state({
  /** @type {{id:number,name:string,menge:string,quelle:string,von:string,erledigt:boolean,erledigt_von:string|null}[]} */
  eintraege: [],
  /** Stand des Servers ("Version-Tag"), für den Abgleich */
  stand: null,
  geladen: false,
  fehler: null,
  /** oft gekaufte Namen (Vorschläge beim Tippen) */
  haeufig: [],
  /** offene Sheets: bearbeiten = id, plan = { von, bis } */
  bearbeiten: null,
  plan: null,
  /** Einträge, deren Abhaken gerade unterwegs ist */
  beschaeftigt: {}
});

const teile = (stand) => {
  const [v, ...t] = String(stand ?? '').split('-');
  return { v: Number(v) || 0, t: t.join('-') };
};

/** Antwort übernehmen, aber nie einen älteren Stand über einen neueren schreiben (Abfrage und Änderung gleichzeitig) */
function uebernehmen(r) {
  if (!r || r.unveraendert) return;
  if (einkauf.stand) {
    const alt = teile(einkauf.stand);
    const neu = teile(r.stand);
    if (neu.t === alt.t && neu.v < alt.v) return;
  }
  einkauf.stand = r.stand;
  einkauf.eintraege = r.eintraege;
}

export const laden = einmalGleichzeitig(async () => {
  try {
    const q = einkauf.stand && einkauf.geladen ? `?stand=${encodeURIComponent(einkauf.stand)}` : '';
    uebernehmen(await api.get(`einkauf/liste${q}`));
    einkauf.fehler = null;
  } catch (e) {
    einkauf.fehler = e.message;
  } finally {
    einkauf.geladen = true;
  }
});

/** Lädt jetzt und wieder, wenn die App sichtbar wird, alle 10 Minuten und nach Mitternacht. */
export const beobachten = () => auffrischen(laden);

/** Zusätzlich alle paar Sekunden abgleichen (nur auf der Einkaufsseite und dem Wandtablet). Gibt Aufräumfunktion zurück. */
export function liveHalten(takt = TAKT_MS) {
  const ab = auffrischen(laden);
  const t = setInterval(() => document.visibilityState === 'visible' && laden(), takt);
  return () => {
    ab();
    clearInterval(t);
  };
}

export const offen = () => einkauf.eintraege.filter((e) => !e.erledigt);
export const imWagen = () => einkauf.eintraege.filter((e) => e.erledigt);
export const finden = (id) => einkauf.eintraege.find((e) => e.id === id) ?? null;

export async function haeufigLaden() {
  try {
    einkauf.haeufig = await api.get('einkauf/haeufig');
  } catch {
    /* nur Komfort */
  }
}

// ---------- Aktionen ----------

/** Freitext („2 l Milch“) hinzufügen. Gibt true zurück, wenn es geklappt hat. */
export async function hinzufuegen(text) {
  try {
    const r = await api.post('einkauf/eintraege', { eintraege: [{ name: text }] });
    uebernehmen(r);
    if (r.zusammengelegt) toast('Stand schon auf der Liste, Menge ergänzt.');
    return true;
  } catch (f) {
    toast(f.message);
    return false;
  }
}

/** Mehrere Einträge (aus dem Wochenplan) übernehmen */
export async function uebernehmenAusPlan(liste) {
  const r = await api.post('einkauf/eintraege', { eintraege: liste });
  uebernehmen(r);
  const teil = [r.neu ? `${r.neu} neu` : null, r.zusammengelegt ? `${r.zusammengelegt} ergänzt` : null].filter(Boolean).join(', ');
  toast(`Auf der Einkaufsliste: ${teil}.`);
}

export async function abhaken(e) {
  if (einkauf.beschaeftigt[e.id]) return;
  einkauf.beschaeftigt[e.id] = true;
  const url = `einkauf/eintraege/${e.id}/erledigt`;
  // sofort zeigen, Server bestätigt
  const vorher = e.erledigt;
  e.erledigt = !vorher;
  try {
    uebernehmen(vorher ? await api.delete(url) : await api.post(url));
  } catch (f) {
    e.erledigt = vorher;
    toast(f.message);
    if (f.status === 404) laden();
  } finally {
    delete einkauf.beschaeftigt[e.id];
  }
}

export async function entfernen(e) {
  try {
    uebernehmen(await api.delete(`einkauf/eintraege/${e.id}`));
    toast(`${e.name} von der Liste genommen.`, async () => {
      try {
        uebernehmen(await api.post(`einkauf/eintraege/${e.id}/wiederherstellen`));
      } catch (f) {
        toast(f.message);
      }
    });
  } catch (f) {
    toast(f.message);
  }
}

/** Wirft ApiFehler, damit das Formular offen bleiben kann */
export async function aendern(id, daten) {
  uebernehmen(await api.put(`einkauf/eintraege/${id}`, daten));
}

export async function aufraeumen() {
  try {
    const n = imWagen().length;
    uebernehmen(await api.post('einkauf/aufraeumen'));
    toast(n === 1 ? 'Ein Eintrag entfernt.' : `${n} Einträge entfernt.`);
  } catch (f) {
    toast(f.message);
  }
}

export const vorschlaegeLaden = (von, bis) => api.get(`einkauf/vorschlaege?von=${von}&bis=${bis}`);
