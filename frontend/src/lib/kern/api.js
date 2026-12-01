// Zugriff auf das Backend. Schickt das gewählte Profil als Header X-Hearth-Person mit.
import { zustand } from './zustand.svelte.js';

export class ApiFehler extends Error {
  constructor(status, text) {
    super(text);
    this.status = status;
  }
}

async function anfrage(methode, pfad, daten) {
  const headers = { Accept: 'application/json' };
  if (zustand.ich) headers['X-Hearth-Person'] = zustand.ich;
  if (daten !== undefined) headers['Content-Type'] = 'application/json';
  let antwort;
  try {
    antwort = await fetch(`/api/${pfad.replace(/^\/+/, '')}`, {
      method: methode,
      headers,
      body: daten === undefined ? undefined : JSON.stringify(daten)
    });
  } catch {
    throw new ApiFehler(0, 'Hearth ist nicht erreichbar. Bist du im Heimnetz?');
  }
  if (!antwort.ok) {
    let text = `Fehler ${antwort.status}. Bitte noch einmal versuchen.`;
    try {
      const j = await antwort.json();
      if (typeof j.detail === 'string') text = j.detail;
    } catch {
      /* keine JSON-Antwort */
    }
    throw new ApiFehler(antwort.status, text);
  }
  return antwort.status === 204 ? null : antwort.json();
}

export const api = {
  get: (pfad) => anfrage('GET', pfad),
  post: (pfad, daten = {}) => anfrage('POST', pfad, daten),
  put: (pfad, daten = {}) => anfrage('PUT', pfad, daten),
  patch: (pfad, daten = {}) => anfrage('PATCH', pfad, daten),
  delete: (pfad) => anfrage('DELETE', pfad)
};

/** Lädt Profile und Module neu in den Zustand. */
export async function kernLaden() {
  try {
    const [personen, module] = await Promise.all([api.get('kern/personen'), api.get('kern/module')]);
    zustand.personen = personen;
    zustand.module = module;
    zustand.fehler = null;
    if (zustand.ich && !personen.some((p) => p.id === zustand.ich)) zustand.ich = null;
  } catch (e) {
    zustand.fehler = e.message;
  } finally {
    zustand.geladen = true;
  }
}
