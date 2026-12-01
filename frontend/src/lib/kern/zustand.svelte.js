// Gemeinsamer Zustand der App (Svelte 5 Runes). Profil und Theme merkt sich jedes Gerät (localStorage).

const SCHLUESSEL_PROFIL = 'hearth-profil';
const SCHLUESSEL_THEME = 'hearth-theme';

function lesen(k) {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}
function schreiben(k, v) {
  try {
    if (v == null) localStorage.removeItem(k);
    else localStorage.setItem(k, v);
  } catch {
    /* privates Fenster o. Ä.: dann eben nicht merken */
  }
}

export const zustand = $state({
  /** id des gewählten Profils (jan, julia) oder null */
  ich: lesen(SCHLUESSEL_PROFIL),
  /** true, solange „Wer bist du?“ bewusst geöffnet ist */
  wechseln: false,
  /** @type {{id:string,name:string,kuerzel:string,farbe:string,rolle:string}[]} */
  personen: [],
  /** @type {{id:string,name:string,icon:string,position:number,stand:string,beschreibung:string,widget:boolean,aktiv:boolean,eingeschaltet:boolean,fehler:string|null,version:string}[]} */
  module: [],
  theme: lesen(SCHLUESSEL_THEME) === 'light' ? 'light' : 'dark',
  geladen: false,
  /** Text, wenn das Backend nicht erreichbar ist */
  fehler: null
});

export function profilWaehlen(id) {
  zustand.ich = id;
  zustand.wechseln = false;
  schreiben(SCHLUESSEL_PROFIL, id);
}

export function profilVergessen() {
  zustand.ich = null;
  schreiben(SCHLUESSEL_PROFIL, null);
}

export function themeSetzen(theme) {
  zustand.theme = theme;
  document.documentElement.dataset.theme = theme;
  schreiben(SCHLUESSEL_THEME, theme);
}

export function person(id) {
  return zustand.personen.find((p) => p.id === id) ?? null;
}

export function ichPerson() {
  return person(zustand.ich);
}
