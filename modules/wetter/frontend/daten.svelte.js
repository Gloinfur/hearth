// Gemeinsamer Zustand für Seite, Widget und Wandtablet des Moduls Wetter.
// Abruf bei Open-Meteo macht das Backend (höchstens alle 30 Minuten), hier wird nur angezeigt.

import { api, auffrischen, einmalGleichzeitig } from '$kern';

export const wetter = $state({
  /** Antwort von /api/wetter/vorhersage: { ort, abgerufen, fehler, aktuell, stunden, tage } */
  daten: null,
  geladen: false,
  fehler: null,
  /** Ortswahl offen? */
  ortWaehlen: false
});

async function holen(neu) {
  try {
    wetter.daten = await api.get(`wetter/vorhersage${neu ? '?neu=true' : ''}`);
    wetter.fehler = null;
  } catch (e) {
    wetter.fehler = e.message;
  } finally {
    wetter.geladen = true;
  }
}

/** Seite, Widget und Wandtablet teilen sich eine laufende Anfrage */
export const laden = einmalGleichzeitig(() => holen(false));

/** „Aktualisieren“: Backend fragt Open-Meteo sofort (höchstens alle 30 Sekunden) */
export const neuLaden = () => holen(true);

/** Lädt jetzt und wieder, wenn die App sichtbar wird, alle 10 Minuten und nach Mitternacht. */
export const beobachten = () => auffrischen(laden);

export const suchen = (q) => api.get(`wetter/suche?q=${encodeURIComponent(q)}`);

export async function ortSetzen(ort) {
  await api.put('wetter/ort', ort);
  wetter.daten = null;
  wetter.geladen = false;
  await laden();
}

// ---------- Anzeige ----------

/** WMO-Wettercode (Open-Meteo) → Text und Icon. tag = false: Mond statt Sonne */
export function zustand(code, tag = true) {
  const c = Number(code);
  const klar = tag ? 'sun' : 'moon';
  const teils = tag ? 'wolke-sonne' : 'wolke-mond';
  if (c === 0) return { text: tag ? 'Sonnig' : 'Klar', icon: klar };
  if (c === 1) return { text: 'Überwiegend klar', icon: klar };
  if (c === 2) return { text: 'Teils bewölkt', icon: teils };
  if (c === 3) return { text: 'Bedeckt', icon: 'wolke' };
  if (c === 45 || c === 48) return { text: 'Nebel', icon: 'nebel' };
  if (c >= 51 && c <= 55) return { text: 'Nieselregen', icon: 'regen' };
  if (c === 56 || c === 57) return { text: 'Gefrierender Niesel', icon: 'regen', glatt: true };
  if (c === 61) return { text: 'Leichter Regen', icon: 'regen' };
  if (c === 63) return { text: 'Regen', icon: 'regen' };
  if (c === 65) return { text: 'Starker Regen', icon: 'regen' };
  if (c === 66 || c === 67) return { text: 'Gefrierender Regen', icon: 'regen', glatt: true };
  if (c === 71) return { text: 'Leichter Schneefall', icon: 'schnee' };
  if (c === 73) return { text: 'Schneefall', icon: 'schnee' };
  if (c === 75) return { text: 'Starker Schneefall', icon: 'schnee' };
  if (c === 77) return { text: 'Schneegriesel', icon: 'schnee' };
  if (c >= 80 && c <= 82) return { text: c === 82 ? 'Heftige Schauer' : 'Regenschauer', icon: 'regen' };
  if (c === 85 || c === 86) return { text: 'Schneeschauer', icon: 'schnee' };
  if (c === 95) return { text: 'Gewitter', icon: 'gewitter' };
  if (c === 96 || c === 99) return { text: 'Gewitter mit Hagel', icon: 'gewitter' };
  return { text: '–', icon: 'wolke' };
}

/** 3,4 → „3°“, -0,4 → „0°“ */
export const grad = (t) => (t == null ? '–' : `${Math.round(t) === 0 ? 0 : Math.round(t)}°`);

/** "2026-12-07T08:12" → "08:12" */
export const uhrzeit = (text) => (text ? text.slice(11, 16) : '–');

/** Wochentag kurz aus "2026-12-07"; i = 0 → „Heute“ */
export function tagName(iso, i) {
  if (i === 0) return 'Heute';
  if (i === 1) return 'Morgen';
  const [j, m, t] = iso.split('-').map(Number);
  return new Date(j, m - 1, t).toLocaleDateString('de-DE', { weekday: 'short' }).replace('.', '');
}

/** Kurzer Hinweis für heute: Regen, Glätte, Frost (oder null) */
export function hinweis(d) {
  if (!d?.tage?.length) return null;
  const heute = d.tage[0];
  const z = zustand(heute.code);
  if (z.glatt || (heute.min != null && heute.min <= 0 && [56, 57, 66, 67, 71, 73, 75, 77, 85, 86].includes(Number(heute.code)))) {
    return 'Vorsicht, glatt';
  }
  if (heute.regen != null && heute.regen >= 60) return 'Schirm mitnehmen';
  if (heute.min != null && heute.min <= 0) return 'Frost, Scheiben kratzen';
  return null;
}
