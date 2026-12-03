// Hält offene Seiten aktuell, ohne Echtzeit-Abgleich (H7):
//   - sobald die App wieder sichtbar wird (Handy aus der Tasche),
//   - alle 10 Minuten, solange sie sichtbar ist (Tablet an der Wand, PC-Tab im Vordergrund),
//   - kurz nach Mitternacht (neuer Tag: neue Fälligkeiten, neue Termine).
//
// Module melden ihr Laden an:  onMount(() => auffrischen(laden));   // ruft laden() sofort und danach bei Bedarf
// uhr.tag ist der heutige Tag als "JJJJ-MM-TT" und ändert sich um Mitternacht (für $derived, die von „heute“ abhängen).

const TAKT_MS = 10 * 60 * 1000;

const isoHeute = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

/** tag: heute als ISO-Text; stand: zählt jedes Auffrischen mit (für Anzeigen, die von der Uhrzeit abhängen) */
export const uhr = $state({ tag: isoHeute(), stand: 0 });

/** @type {Map<() => unknown, number>} Ladefunktion → Anzahl Anmeldungen */
const abnehmer = new Map();
let takt = null;
let mitternacht = null;
let zuletzt = 0;

function alleLaden() {
  zuletzt = Date.now();
  uhr.tag = isoHeute();
  uhr.stand++;
  for (const fn of abnehmer.keys()) {
    try {
      fn();
    } catch (e) {
      console.error(e);
    }
  }
}

function mitternachtStellen() {
  clearTimeout(mitternacht);
  const jetzt = new Date();
  const morgen = new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate() + 1, 0, 0, 5);
  mitternacht = setTimeout(() => {
    if (document.visibilityState === 'visible') alleLaden();
    else uhr.tag = isoHeute();
    mitternachtStellen();
  }, morgen.getTime() - jetzt.getTime());
}

function sichtbarkeit() {
  if (document.visibilityState !== 'visible') return;
  // Kurz hin- und hergewechselt: nicht jedes Mal alles neu holen
  if (Date.now() - zuletzt > 5000 || uhr.tag !== isoHeute()) alleLaden();
}

function starten() {
  document.addEventListener('visibilitychange', sichtbarkeit);
  takt = setInterval(() => document.visibilityState === 'visible' && alleLaden(), TAKT_MS);
  mitternachtStellen();
}

function stoppen() {
  document.removeEventListener('visibilitychange', sichtbarkeit);
  clearInterval(takt);
  clearTimeout(mitternacht);
}

/**
 * Ruft fn sofort auf und danach immer, wenn die Daten veraltet sein könnten.
 * Gibt die Abmeldung zurück (passt direkt als Rückgabe von onMount).
 * @param {() => unknown} fn
 */
export function auffrischen(fn) {
  if (abnehmer.size === 0) starten();
  // Dieselbe Funktion von zwei Stellen (Widget und Kennzahlen) zählt einmal, bleibt aber bis zur letzten Abmeldung
  abnehmer.set(fn, (abnehmer.get(fn) ?? 0) + 1);
  fn();
  let ab = false;
  return () => {
    if (ab) return;
    ab = true;
    const n = (abnehmer.get(fn) ?? 1) - 1;
    if (n > 0) abnehmer.set(fn, n);
    else abnehmer.delete(fn);
    if (abnehmer.size === 0) stoppen();
  };
}

/**
 * Macht aus einer Ladefunktion eine, die nie doppelt gleichzeitig läuft:
 * Widget und Kennzahlen eines Moduls teilen sich so eine Anfrage.
 * @template T
 * @param {() => Promise<T>} fn
 * @returns {() => Promise<T>}
 */
export function einmalGleichzeitig(fn) {
  let laeuft = null;
  return () => (laeuft ??= fn().finally(() => (laeuft = null)));
}
