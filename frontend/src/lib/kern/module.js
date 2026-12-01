// Findet die Frontends der Module zur Build-Zeit: modules/<id>/frontend/index.js
//
// Vertrag für modules/<id>/frontend/index.js:
//   import Seite from './Seite.svelte';      // Pflicht, wenn das Modul eine eigene Seite hat
//   import Widget from './Widget.svelte';    // optional, Kachel für „Heute“ (module.json: "widget": true)
//   export default { Seite, Widget };
//
// Seite bekommt die Props { modul, pfad } (pfad = Rest der URL, z. B. "pflanzen" bei /haushalt/pflanzen).
// Widget bekommt { modul }. Gemeinsame Bausteine kommen aus '$kern' (siehe index.js hier).
// Ein neues Modul braucht also nur einen neuen Ordner unter modules/, hier ändert sich nichts.

const gefunden = import.meta.glob('../../../../modules/*/frontend/index.js', { eager: true });

/** @type {Record<string, {Seite?: any, Widget?: any}>} */
export const frontends = Object.fromEntries(
  Object.entries(gefunden).map(([pfad, m]) => {
    const id = pfad.split('/').at(-3);
    return [id, m.default ?? m];
  })
);

/** Navigationseinträge: Heute, dann die eingeschalteten Module nach Position, dann Mehr */
export function navigation(module) {
  return [
    { id: 'heute', name: 'Heute', icon: 'sun', href: '/' },
    ...module.filter((m) => m.aktiv).map((m) => ({ id: m.id, name: m.name, icon: m.icon, href: `/${m.id}` })),
    { id: 'mehr', name: 'Mehr', icon: 'dots', href: '/mehr' }
  ];
}
