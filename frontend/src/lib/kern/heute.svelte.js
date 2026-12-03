// Aufbau der Seite „Heute“: welche Module mit Widget und Kennzahlen, in welcher Reihenfolge.
// Grundreihenfolge aus module.json ("widget_position"), je Gerät änderbar unter „Mehr“ (wie „Nur meine“, H6).

import { frontends } from './module.js';
import { zustand } from './zustand.svelte.js';

const SCHLUESSEL = 'hearth-heute';

function lesen() {
  try {
    const j = JSON.parse(localStorage.getItem(SCHLUESSEL) ?? '{}');
    const nurText = (l) => (Array.isArray(l) ? l.filter((x) => typeof x === 'string') : []);
    return { reihenfolge: nurText(j.reihenfolge), aus: nurText(j.aus) };
  } catch {
    return { reihenfolge: [], aus: [] };
  }
}

/** reihenfolge: Modul-ids in gewünschter Reihenfolge (fehlende nach widget_position dahinter); aus: ausgeblendete Widgets */
export const heuteAufbau = $state(lesen());

function speichern() {
  try {
    localStorage.setItem(SCHLUESSEL, JSON.stringify(heuteAufbau));
  } catch {
    /* privates Fenster o. Ä. */
  }
}

/** Eingeschaltete Module mit Widget, in der Reihenfolge dieses Geräts (inkl. ausgeblendeter) */
export function widgetModule(module = zustand.module) {
  const mit = module.filter((m) => m.aktiv && m.widget && frontends[m.id]?.Widget);
  const rang = (m) => {
    const i = heuteAufbau.reihenfolge.indexOf(m.id);
    return i < 0 ? Infinity : i;
  };
  return mit.slice().sort((a, b) => rang(a) - rang(b) || a.widget_position - b.widget_position || a.id.localeCompare(b.id));
}

/** Kennzahlen der eingeschalteten Module, gleiche Reihenfolge wie die Widgets; Module ohne Widget nach Position */
export function kennzahlenModule(module = zustand.module) {
  const reihe = widgetModule(module).map((m) => m.id);
  const rang = (m) => {
    const i = reihe.indexOf(m.id);
    return i < 0 ? Infinity : i;
  };
  return module
    .filter((m) => m.aktiv && frontends[m.id]?.Kennzahlen)
    .sort((a, b) => rang(a) - rang(b) || a.widget_position - b.widget_position);
}

/** Eingeschaltete Module mit Baustein fürs Wandtablet, nach module.json "wand_position" */
export function wandModule(module = zustand.module) {
  return module
    .filter((m) => m.aktiv && frontends[m.id]?.Wand)
    .sort((a, b) => (a.wand_position ?? a.widget_position) - (b.wand_position ?? b.widget_position) || a.id.localeCompare(b.id));
}

export const widgetSichtbar = (id) => !heuteAufbau.aus.includes(id);

export function widgetUmschalten(id) {
  heuteAufbau.aus = widgetSichtbar(id) ? [...heuteAufbau.aus, id] : heuteAufbau.aus.filter((x) => x !== id);
  speichern();
}

/** Widget um eine Stelle nach oben (-1) oder unten (+1) schieben */
export function widgetVerschieben(id, richtung) {
  const ids = widgetModule().map((m) => m.id);
  const i = ids.indexOf(id);
  const j = i + richtung;
  if (i < 0 || j < 0 || j >= ids.length) return;
  [ids[i], ids[j]] = [ids[j], ids[i]];
  heuteAufbau.reihenfolge = ids;
  speichern();
}

export function heuteZuruecksetzen() {
  heuteAufbau.reihenfolge = [];
  heuteAufbau.aus = [];
  speichern();
}

export const heuteAngepasst = () => heuteAufbau.reihenfolge.length > 0 || heuteAufbau.aus.length > 0;
