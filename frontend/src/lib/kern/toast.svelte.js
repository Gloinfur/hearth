// Kurze Rückmeldung unten am Bildschirm (Hearth-eigener Baustein hn-toast), optional mit „Rückgängig“.
// Nutzung: toast('Wischen erledigt.', async () => { … zurücknehmen … });

const DAUER_MS = 6000;

export const toastZustand = $state({ text: '', rueckgaengig: null, nr: 0 });

let timer;

/** Zeigt text für 6 Sekunden. rueckgaengig: Funktion für den Button „Rückgängig“ (oder weglassen). */
export function toast(text, rueckgaengig = null) {
  toastZustand.text = text;
  toastZustand.rueckgaengig = rueckgaengig;
  toastZustand.nr += 1;
  clearTimeout(timer);
  timer = setTimeout(toastSchliessen, DAUER_MS);
}

export function toastSchliessen() {
  clearTimeout(timer);
  toastZustand.text = '';
  toastZustand.rueckgaengig = null;
}
