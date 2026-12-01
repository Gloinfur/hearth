/* Hearth – Klick-Entwurf. Nur Beispieldaten im Speicher, kein Backend.
   Neu laden setzt alles zurück (außer Profil und Theme, die merkt sich das Gerät). */
(function () {
  "use strict";

  // ---------- Hilfen ----------
  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (id, cls = "") => `<svg class="ws-icon ${cls}" aria-hidden="true"><use href="#i-${id}"/></svg>`;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* egal */ } },
  };
  const HEUTE = new Date(); HEUTE.setHours(0, 0, 0, 0);
  const tag = (offset) => { const d = new Date(HEUTE); d.setDate(d.getDate() + offset); return d; };
  const plus = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const diff = (a, b) => Math.round((a - b) / 86400000);
  const fmtLang = (d) => d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  const fmtKurz = (d) => d.toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" }).replace(".,", ",");
  const fmtDatum = (d) => d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  const tageText = (n) => (n === 1 ? "1 Tag" : `${n} Tagen`);
  const relTag = (n) => (n === 0 ? "heute" : n === 1 ? "morgen" : n === -1 ? "gestern" : n > 0 ? `in ${tageText(n)}` : `vor ${tageText(-n)}`);

  // ---------- Personen ----------
  const PERSONEN = {
    jan: { id: "jan", name: "Jan", kurz: "Ja" },
    julia: { id: "julia", name: "Julia", kurz: "Ju" },
  };
  const avatar = (pid, size = "") => {
    if (!pid) return `<span class="ws-avatar ws-avatar--neutral ${size}" title="Alle">${icon("users")}</span>`;
    const p = PERSONEN[pid];
    return `<span class="ws-avatar ${size}" data-person="${p.id}" title="${esc(p.name)}" aria-label="${esc(p.name)}">${p.kurz}</span>`;
  };
  let ich = store.get("hearth-profil");
  if (!PERSONEN[ich]) ich = null;

  // ---------- Beispieldaten ----------
  let nextId = 1;
  function eintrag(typ, name, ort, intervall, vorTagen, wer, hinweis) {
    const last = tag(-vorTagen);
    const log = [];
    for (let i = 0, d = last; i < 4; i++, d = plus(d, -intervall)) log.push({ p: wer || (i % 2 ? "julia" : "jan"), d });
    return { id: nextId++, typ, name, ort, intervall, last, wer: wer || null, hinweis: hinweis || "", log };
  }
  const items = [
    eintrag("aufgabe", "Hauptbad reinigen", "Hauptbad", 7, 9, "julia"),
    eintrag("aufgabe", "Handtücher wechseln", "Hauptbad", 4, 4, "jan"),
    eintrag("aufgabe", "Gäste-WC reinigen", "Gäste-WC", 7, 7, "julia"),
    eintrag("aufgabe", "Wischen", "Ganzes Haus", 7, 5, "jan"),
    eintrag("aufgabe", "Staubsaugen", "Ganzes Haus", 3, 4, "jan"),
    eintrag("aufgabe", "Kühlschrank auswischen", "Küche", 30, 12, "julia"),
    eintrag("aufgabe", "Backofen reinigen", "Küche", 60, 20, "jan"),
    eintrag("pflanze", "Monstera", "Wohnzimmer", 7, 7, null, "Nur gießen, wenn die Erde 2 cm tief trocken ist."),
    eintrag("pflanze", "Basilikum", "Küche, Fensterbank", 2, 3, null, "Von unten in den Untersetzer gießen."),
    eintrag("pflanze", "Orchidee", "Hauptbad", 10, 4, null, "Tauchen statt gießen, 10 Minuten."),
    eintrag("pflanze", "Ficus", "Flur", 7, 6, null),
    eintrag("pflanze", "Bogenhanf", "Schlafzimmer", 21, 9, null),
  ];
  const TERMINE = [
    { tag: 0, zeit: "16:30", bis: "17:30", titel: "Kinderturnen Charlotte", kal: "familie" },
    { tag: 0, zeit: "19:30", bis: "21:00", titel: "Elternabend Kita", kal: "familie" },
    { tag: 1, zeit: null, titel: "Oma zu Besuch", kal: "familie" },
    { tag: 1, zeit: "08:15", bis: "09:00", titel: "Zahnarzt Jan", kal: "familie" },
  ];
  const GEBURTSTAGE = [
    { tag: 3, name: "Tante Ute", alter: 58 },
    { tag: 9, name: "Jonas", alter: 6 },
    { tag: 13, name: "Opa Heinz", alter: 81 },
  ];
  const GERICHTE = [
    { name: "Nudeln mit Tomatensoße", min: 20, fav: true, tags: ["schnell", "vegetarisch"] },
    { name: "Pfannkuchen mit Apfelmus", min: 30, fav: true, tags: ["vegetarisch"] },
    { name: "Fischstäbchen mit Kartoffelpüree", min: 25, fav: true, tags: ["schnell"] },
    { name: "Gemüsecurry mit Reis", min: 40, fav: false, tags: ["vegetarisch"] },
    { name: "Hähnchen-Gemüse-Pfanne", min: 30, fav: false, tags: [] },
  ];
  let ideeIndex = 0;

  // ---------- Status ----------
  const faellig = (it) => plus(it.last, it.intervall);
  const tageBis = (it) => diff(faellig(it), HEUTE);
  const heuteErledigt = (it) => it.justDone && diff(it.last, HEUTE) === 0;
  function status(it) {
    if (heuteErledigt(it)) return { rang: 3, html: `<span class="ws-badge ws-badge--success hn-status">${icon("circle-check")}erledigt</span>` };
    const n = tageBis(it);
    if (n < 0) return { rang: 0, html: `<span class="ws-badge ws-badge--danger hn-status">${icon("alert")}überfällig · ${tageText(-n).replace("Tagen", "Tage")}</span>` };
    if (n === 0) return { rang: 1, html: `<span class="ws-badge ws-badge--info hn-status">${icon("clock")}heute fällig</span>` };
    return { rang: 2, html: `<span class="ws-badge hn-status">${relTag(n)}</span>` };
  }
  const sortiert = (liste) => liste.slice().sort((a, b) => status(a).rang - status(b).rang || tageBis(a) - tageBis(b) || a.name.localeCompare(b.name));

  // ---------- Bausteine ----------
  const A = (n) => (zeigeAnnahmen ? `<a class="hn-annahme" href="#mehr" title="Annahme ${n}, siehe Mehr">A${n}</a>` : "");
  let zeigeAnnahmen = store.get("hearth-annahmen") !== "aus";

  function zeile(it, opts = {}) {
    const done = heuteErledigt(it);
    const st = status(it);
    const pflanze = it.typ === "pflanze";
    const label = done ? `${it.name}: Erledigt zurücknehmen` : `${it.name} als ${pflanze ? "gegossen" : "erledigt"} markieren`;
    const meta = [];
    if (opts.ort !== false) meta.push(esc(it.ort));
    if (done) meta.push(`von ${esc(PERSONEN[it.log[0].p].name)}`);
    else meta.push(`alle ${it.intervall} Tage`);
    const wer = !pflanze ? avatar(it.wer, "ws-avatar--sm") : "";
    return `<div class="ws-list-item" data-done="${done}">
      <button class="ws-check ${pflanze ? "ws-check--round" : ""}" role="checkbox" aria-checked="${done}" aria-label="${esc(label)}" data-check="${it.id}">
        <span class="ws-check__box">${icon("check")}</span></button>
      <button class="ws-list-item__body" data-detail="${it.id}" aria-label="Details zu ${esc(it.name)}">
        <span class="ws-list-item__title">${esc(it.name)}</span>
        <span class="ws-list-item__meta">${st.html}<span>${meta.join(" · ")}</span></span>
      </button>
      <div class="ws-list-item__side">${wer}</div>
    </div>`;
  }

  function leer(text, sub) {
    return `<div class="ws-empty ws-empty--inline ws-empty--success">${icon("circle-check")}<div><div class="ws-empty__title">${text}</div>${sub ? `<div class="ws-empty__text">${sub}</div>` : ""}</div></div>`;
  }

  // ---------- Seiten ----------
  const seiten = {
    heute() {
      const aufgaben = sortiert(items.filter((i) => i.typ === "aufgabe" && (tageBis(i) <= 0 || heuteErledigt(i))));
      const pflanzen = sortiert(items.filter((i) => i.typ === "pflanze" && (tageBis(i) <= 0 || heuteErledigt(i))));
      const offen = items.filter((i) => !heuteErledigt(i));
      const ueber = offen.filter((i) => tageBis(i) < 0).length;
      const heute = offen.filter((i) => tageBis(i) === 0).length;
      const termineHeute = TERMINE.filter((t) => t.tag === 0).length;
      const g = GERICHTE[ideeIndex % GERICHTE.length];

      const termine = [0, 1].map((t) => {
        const liste = TERMINE.filter((x) => x.tag === t).sort((a, b) => (a.zeit || "") .localeCompare(b.zeit || ""));
        return `<div class="ws-agenda-day">${t === 0 ? "Heute" : "Morgen"}, ${fmtKurz(tag(t))}</div>` +
          (liste.length ? liste.map((x) => `<div class="ws-agenda">
            <div class="ws-agenda__time">${x.zeit ? `${x.zeit}<small>${x.bis}</small>` : `<small class="ws-agenda__allday">ganztägig</small>`}</div>
            <div><div class="ws-agenda__title">${esc(x.titel)}</div><div class="ws-agenda__meta"><span class="ws-cal-dot hn-kal--${x.kal}">Familie</span></div></div>
          </div>`).join("") : `<div class="ws-agenda"><div></div><div class="ws-muted">Keine Termine</div></div>`);
      }).join("");

      const geb = GEBURTSTAGE.filter((x) => x.tag <= 14).map((x) => `<div class="ws-list-item ws-list-item--plain">
          <span class="ws-avatar ws-avatar--neutral">${icon("gift")}</span>
          <div class="ws-list-item__body" style="cursor:default"><span class="ws-list-item__title">${esc(x.name)} wird ${x.alter}</span>
            <span class="ws-list-item__meta">${fmtKurz(tag(x.tag))}</span></div>
          <div class="ws-list-item__side">${x.tag <= 3 ? `<span class="ws-badge ws-badge--highlight">bald</span>` : ""}<span class="ws-count">${relTag(x.tag)}</span></div>
        </div>`).join("");

      return `
        <div class="hn-page-head">
          <h1 class="ws-text-h1">Hallo ${esc(PERSONEN[ich].name)}</h1>
          <p class="ws-muted">${fmtLang(HEUTE)}</p>
        </div>
        <div class="hn-grid hn-grid--heute">
          <div class="hn-metrics hn-span">
            <a class="ws-card ws-metric" href="#haushalt"><span class="ws-metric__label">${icon("alert")}Überfällig</span><span class="ws-metric__value">${ueber}</span></a>
            <a class="ws-card ws-metric" href="#haushalt"><span class="ws-metric__label">${icon("clock")}Heute fällig</span><span class="ws-metric__value">${heute}</span></a>
            <a class="ws-card ws-metric" href="#kalender"><span class="ws-metric__label">${icon("calendar")}Termine</span><span class="ws-metric__value">${termineHeute}</span></a>
          </div>

          <section class="hn-section">
            <div class="hn-section__head"><h2>${icon("broom")}Haushalt fällig ${A(3)}</h2><span class="ws-count">${aufgaben.filter((i) => !heuteErledigt(i)).length}</span>
              <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="#haushalt">Alle${icon("chevron")}</a></div>
            <div class="ws-list">${aufgaben.length ? aufgaben.map((i) => zeile(i)).join("") : leer("Alles erledigt.", "Nächste Aufgabe: " + naechste("aufgabe"))}</div>
          </section>

          <section class="hn-section">
            <div class="hn-section__head"><h2>${icon("droplet")}Pflanzen gießen</h2><span class="ws-count">${pflanzen.filter((i) => !heuteErledigt(i)).length}</span>
              <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="#haushalt/pflanzen">Alle${icon("chevron")}</a></div>
            <div class="ws-list">${pflanzen.length ? pflanzen.map((i) => zeile(i)).join("") : leer("Alle Pflanzen versorgt.", "Nächste: " + naechste("pflanze"))}</div>
          </section>

          <section class="hn-section">
            <div class="hn-section__head"><h2>${icon("calendar")}Termine ${A(4)}</h2>
              <a class="ws-btn ws-btn--ghost ws-btn--sm hn-more" href="#kalender">Kalender${icon("chevron")}</a></div>
            <div class="ws-list">${termine}</div>
          </section>

          <section class="hn-section">
            <div class="hn-section__head"><h2>${icon("gift")}Geburtstage</h2><span class="ws-subtle">nächste 14 Tage</span></div>
            <div class="ws-list">${geb}</div>
          </section>

          <section class="hn-section hn-span">
            <div class="hn-section__head"><h2>${icon("essen")}Essensidee ${A(8)}</h2></div>
            <div class="ws-card hn-idee">
              <div class="hn-idee__name">${esc(g.name)}</div>
              <div class="hn-idee__foot">
                ${g.fav ? `<span class="ws-badge ws-badge--highlight">${icon("star", "hn-status")}Charlotte-Favorit</span>` : ""}
                <span class="ws-badge"><span class="ws-mono">${g.min}</span>&nbsp;Min.</span>
                ${g.tags.map((t) => `<span class="ws-badge">${esc(t)}</span>`).join("")}
                <button class="ws-btn" data-idee>${icon("dice")}Andere Idee</button>
              </div>
            </div>
          </section>
        </div>`;
    },

    haushalt(tab) {
      const typ = tab === "pflanzen" ? "pflanze" : "aufgabe";
      let liste = items.filter((i) => i.typ === typ);
      if (typ === "aufgabe" && nurMeine) liste = liste.filter((i) => i.wer === ich);
      const orte = [...new Set(liste.map((i) => i.ort))].sort((a, b) => a.localeCompare(b));
      const nA = items.filter((i) => i.typ === "aufgabe" && !heuteErledigt(i) && tageBis(i) <= 0).length;
      const nP = items.filter((i) => i.typ === "pflanze" && !heuteErledigt(i) && tageBis(i) <= 0).length;
      const gruppen = orte.map((o) => {
        const g = sortiert(liste.filter((i) => i.ort === o));
        return `<div class="ws-list__group">${icon(typ === "pflanze" ? "plant" : "home")}${esc(o)}<span class="ws-count">${g.length}</span></div>` +
          g.map((i) => zeile(i, { ort: false })).join("");
      }).join("");
      return `
        <div class="ws-tabs" role="tablist" aria-label="Haushalt">
          <a class="ws-tab" role="tab" href="#haushalt" aria-selected="${typ === "aufgabe"}">${icon("broom")}Aufgaben ${nA ? `<span class="ws-badge ws-badge--accent">${nA}</span>` : ""}</a>
          <a class="ws-tab" role="tab" href="#haushalt/pflanzen" aria-selected="${typ === "pflanze"}">${icon("plant")}Pflanzen ${nP ? `<span class="ws-badge ws-badge--accent">${nP}</span>` : ""}</a>
        </div>
        <div class="hn-toolbar">
          ${typ === "aufgabe" ? `<button class="ws-btn" aria-pressed="${nurMeine}" data-nurmeine>${avatar(ich, "ws-avatar--sm")}Nur meine</button> ${A(2)}` : `<span class="ws-subtle">Abhaken = heute gegossen</span>`}
          <button class="ws-btn ws-btn--primary" data-neu="${typ}">${icon("plus")}${typ === "pflanze" ? "Pflanze" : "Aufgabe"} hinzufügen</button>
        </div>
        <div class="ws-list">${gruppen || `<div class="ws-empty">${icon(typ === "pflanze" ? "plant" : "broom")}<div class="ws-empty__title">Noch nichts angelegt.</div><div class="ws-empty__text">Leg die erste ${typ === "pflanze" ? "Pflanze" : "Aufgabe"} an.</div></div>`}</div>
        <p class="ws-subtle" style="margin-top:var(--space-3)">Sortierung je Raum: überfällig, heute fällig, demnächst. Antippen öffnet Details. ${A(3)}</p>`;
    },

    kalender() { return platzhalter("calendar", "Kalender", "Agenda-Liste aus Familien- und Geburtstagskalender (nur lesen). Kommt in Phase 4, nicht Teil dieses Entwurfs."); },
    essen() { return platzhalter("essen", "Essen", "Gerichte-Sammlung mit Charlotte-Favoriten und Zufallsvorschlag. Kommt in Phase 3, nicht Teil dieses Entwurfs."); },

    mehr() {
      const annahmen = [
        ["Personen", "Jan und Julia (geklärt). Kürzel Ja und Ju, weil beide mit J beginnen."],
        ["Zuständigkeit", "Jede Aufgabe gehört genau einer Person, Jan oder Julia (geklärt). „Nur meine“ zeigt die eigenen. Pflanzen gehören allen, abhaken darf jeder. Erledigen darf jeder jede Aufgabe, der Verlauf zeigt, wer es war."],
        ["Abhaken", "Setzt „zuletzt erledigt“ auf heute, der nächste Termin ist heute plus Intervall. Erledigtes bleibt bis Mitternacht durchgestrichen sichtbar. Ein Tipp auf den Haken nimmt es zurück, zusätzlich gibt es „Rückgängig“ für 6 Sekunden."],
        ["Heute-Seite", "Zeigt Aufgaben und Pflanzen fällig bis heute (überfällig zuerst), Termine von heute und morgen, Geburtstage der nächsten 14 Tage, eine Essensidee."],
        ["Status", "Überfällig = Gefahr-Rot mit Dreieck, heute fällig = Info-Blau mit Uhr, erledigt = Grün mit Haken. Gelb (Warnung) bleibt frei, damit es nicht mit Bernstein verwechselt wird."],
        ["Touch-Dichte", "Auf Touch-Geräten werden Werkstatt-Buttons und Eingaben 44 px hoch (Dichte „komfortabel“), lokal in Hearth, Werkstatt bleibt unverändert."],
        ["Personenfarben", "Jan Türkis, Julia Rosé (Werkstatt-Diagrammfarben 3 und 4), damit Lila und Bernstein frei bleiben."],
        ["Essensidee", "Zufällig, mit Bernstein-Badge für Charlotte-Favoriten. „Andere Idee“ würfelt neu."],
        ["Kalender, Essen", "Nur Platzhalter in diesem Entwurf."],
        ["Profil merken", "Die Auswahl „Wer bist du?“ merkt sich jedes Gerät, bis man über den Avatar wechselt."],
      ];
      return `
        <div class="hn-page-head"><h1 class="ws-text-h1">Mehr</h1></div>
        <div class="hn-grid">
          <section class="hn-section">
            <div class="hn-section__head"><h2>Profil</h2></div>
            <div class="ws-list"><button class="ws-list-item ws-list-item--plain ws-list-item__body" style="display:grid;width:100%" data-wechseln>
              ${avatar(ich)}<span class="ws-list-item__title">Angemeldet als ${esc(PERSONEN[ich].name)}</span><span class="ws-btn ws-btn--sm" aria-hidden="true">Wechseln</span>
            </button></div>
          </section>
          <section class="hn-section">
            <div class="hn-section__head"><h2>Darstellung</h2></div>
            <div class="hn-segment" role="group" aria-label="Theme">
              <button type="button" data-theme-set="dark" aria-pressed="${theme() === "dark"}">Dunkel</button>
              <button type="button" data-theme-set="light" aria-pressed="${theme() === "light"}">Hell</button>
            </div>
          </section>
          <section class="hn-section" id="annahmen">
            <div class="hn-section__head"><h2>Annahmen im Entwurf</h2>
              <button class="ws-btn ws-btn--sm hn-more" aria-pressed="${zeigeAnnahmen}" data-annahmen>Marker zeigen</button></div>
            <div class="ws-card"><ol class="hn-annahmen">
              ${annahmen.map(([t, x], i) => `<li><span class="hn-annahme">A${i + 1}</span><span><b>${t}.</b> ${x}</span></li>`).join("")}
            </ol></div>
          </section>
          <div class="ws-alert ws-alert--info">${icon("info")}<div><div class="ws-alert__title">Klick-Entwurf</div>
            <div class="ws-alert__body">Beispieldaten im Browser, nichts wird gespeichert. Neu laden setzt alles zurück.</div></div></div>
        </div>`;
    },
  };
  function platzhalter(ic, titel, text) {
    return `<div class="ws-empty">${icon(ic)}<h1 class="ws-text-h2">${titel}</h1><p class="ws-empty__text">${text}</p>
      <a class="ws-btn" href="#heute">Zurück zu Heute</a></div>`;
  }
  function naechste(typ) {
    const n = sortiert(items.filter((i) => i.typ === typ && !heuteErledigt(i)))[0];
    return n ? `${n.name}, ${relTag(tageBis(n))}` : "–";
  }

  // ---------- Router ----------
  let nurMeine = false;
  const TITEL = { heute: "Heute", kalender: "Kalender", essen: "Essen", haushalt: "Haushalt", mehr: "Mehr" };
  function route() {
    const [r, sub] = (location.hash.slice(1) || "heute").split("/");
    return { r: TITEL[r] ? r : "heute", sub };
  }
  function render(keepFocus) {
    if (!ich) { $("#app").hidden = true; zeigeWer(); return; }
    $("#wer").hidden = true; $("#app").hidden = false;
    const { r, sub } = route();
    const fokus = keepFocus && document.activeElement && (document.activeElement.dataset.check || document.activeElement.dataset.detail);
    $("#main").innerHTML = seiten[r](sub);
    $("#top-titel").textContent = TITEL[r];
    document.title = `${TITEL[r]} – Hearth (Entwurf)`;
    document.querySelectorAll(".ws-nav__item").forEach((a) => {
      if (a.dataset.route === r) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    $("#profil-btn").innerHTML = avatar(ich);
    if (fokus) { const el = document.querySelector(`[data-check="${fokus}"]`); if (el) el.focus(); }
  }
  window.addEventListener("hashchange", () => { render(); window.scrollTo(0, 0); });

  // ---------- Wer bist du? ----------
  function zeigeWer() {
    $("#wer").hidden = false; $("#app").hidden = true;
    $("#wer-liste").innerHTML = Object.values(PERSONEN).map((p) => `
      <button class="hn-profil" data-waehle="${p.id}" aria-current="${p.id === ich}">
        ${avatar(p.id, "ws-avatar--lg")}<span>${esc(p.name)}</span>${icon("chevron")}
      </button>`).join("");
    $("#wer-liste button").focus();
  }

  // ---------- Theme ----------
  const theme = () => document.documentElement.dataset.theme;
  function setTheme(t) { document.documentElement.dataset.theme = t; store.set("hearth-theme", t); }
  if (store.get("hearth-theme") === "light") setTheme("light");

  // ---------- Toast ----------
  let toastTimer, undoFn;
  function toast(text, undo) {
    $("#toast-text").textContent = text; undoFn = undo; $("#toast").hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => ($("#toast").hidden = true), 6000);
  }
  $("#toast-undo").addEventListener("click", () => { if (undoFn) undoFn(); $("#toast").hidden = true; });

  // ---------- Abhaken ----------
  function abhaken(id) {
    const it = items.find((i) => i.id === id);
    if (heuteErledigt(it)) { zuruecknehmen(it); toast(`${it.name} wieder offen.`); render(true); return; }
    it.prev = { last: it.last, justDone: it.justDone };
    it.last = new Date(HEUTE); it.justDone = true;
    it.log.unshift({ p: ich, d: new Date(HEUTE) });
    const naechstes = fmtKurz(faellig(it));
    toast(`${it.name} ${it.typ === "pflanze" ? "gegossen" : "erledigt"}. Nächstes Mal ${naechstes}`, () => { zuruecknehmen(it); render(); });
    render(true);
  }
  function zuruecknehmen(it) {
    if (!it.prev) return;
    it.last = it.prev.last; it.justDone = it.prev.justDone; it.prev = null; it.log.shift();
  }

  // ---------- Detail ----------
  function detail(id) {
    const it = items.find((i) => i.id === id);
    $("#detail-titel").textContent = it.name;
    const pflanze = it.typ === "pflanze";
    $("#detail-body").innerHTML = `
      <dl class="hn-dl">
        <dt>${pflanze ? "Standort" : "Raum"}</dt><dd>${esc(it.ort)}</dd>
        <dt>Intervall</dt><dd>alle <span class="ws-mono">${it.intervall}</span> Tage</dd>
        <dt>Fällig</dt><dd>${heuteErledigt(it) ? `${fmtKurz(faellig(it))} (${relTag(tageBis(it))})` : `${fmtKurz(faellig(it))} · ${status(it).html}`}</dd>
        ${!pflanze ? `<dt>Zuständig</dt><dd class="ws-row">${avatar(it.wer, "ws-avatar--sm")}${esc(PERSONEN[it.wer].name)}</dd>` : ""}
        ${it.hinweis ? `<dt>Hinweis</dt><dd>${esc(it.hinweis)}</dd>` : ""}
      </dl>
      <div class="ws-label">Verlauf</div>
      <ul class="hn-log">${it.log.slice(0, 4).map((l) => `<li>${avatar(l.p, "ws-avatar--sm")}${esc(PERSONEN[l.p].name)} hat ${pflanze ? "gegossen" : "erledigt"}<time datetime="${l.d.toISOString().slice(0, 10)}">${fmtDatum(l.d)}</time></li>`).join("")}</ul>
      <div class="hn-sheet__foot">
        <button class="ws-btn ws-btn--ghost" disabled title="Nicht im Entwurf">Bearbeiten</button>
        <button class="ws-btn ws-btn--primary" value="ok" data-detail-check="${it.id}">${icon("check")}${heuteErledigt(it) ? "Zurücknehmen" : pflanze ? "Gegossen" : "Erledigt"}</button>
      </div>`;
    $("#sheet-detail").showModal();
  }

  // ---------- Hinzufügen ----------
  let neuTyp = "aufgabe", neuWer = null;
  function neu(typ) {
    neuTyp = typ; neuWer = ich;
    const pflanze = typ === "pflanze";
    $("#neu-titel").textContent = pflanze ? "Pflanze hinzufügen" : "Aufgabe hinzufügen";
    $("#f-ort-label").textContent = pflanze ? "Standort" : "Raum";
    $("#f-name").placeholder = pflanze ? "z. B. Zitronenbaum" : "z. B. Fenster putzen";
    $("#f-ort").placeholder = pflanze ? "z. B. Terrasse" : "z. B. Küche";
    $("#f-intervall").value = pflanze ? 4 : 7;
    $("#f-wer-feld").hidden = pflanze; $("#f-hinweis-feld").hidden = !pflanze;
    $("#f-orte").innerHTML = [...new Set(items.filter((i) => i.typ === typ).map((i) => i.ort))].map((o) => `<option value="${esc(o)}">`).join("");
    segment();
    $("#form-neu").reset(); $("#f-intervall").value = pflanze ? 4 : 7;
    $("#sheet-neu").showModal(); $("#f-name").focus();
  }
  function segment() {
    $("#f-wer").innerHTML = ["jan", "julia"].map((p) => `<button type="button" data-wer="${p || ""}" aria-pressed="${neuWer === p}">${avatar(p, "ws-avatar--sm")}${p ? esc(PERSONEN[p].name) : "Alle"}</button>`).join("");
  }
  $("#form-neu").addEventListener("submit", (e) => {
    if (e.submitter && e.submitter.value !== "speichern") return;
    const name = $("#f-name").value.trim(), ort = $("#f-ort").value.trim(), iv = parseInt($("#f-intervall").value, 10);
    if (!name || !ort || !(iv > 0)) { e.preventDefault(); return; }
    const it = { id: nextId++, typ: neuTyp, name, ort, intervall: iv, last: tag(-iv), wer: neuTyp === "aufgabe" ? neuWer : null, hinweis: $("#f-hinweis").value.trim(), log: [] };
    items.push(it);
    toast(`${name} angelegt. Fällig ab heute.`, () => { items.splice(items.indexOf(it), 1); render(); });
    setTimeout(render);
  });

  // ---------- Klicks ----------
  document.addEventListener("click", (e) => {
    const t = e.target.closest("button, a");
    if (!t) return;
    const d = t.dataset;
    if (d.waehle) { ich = d.waehle; store.set("hearth-profil", ich); if (!location.hash) location.hash = "#heute"; render(); $("#main").focus(); }
    else if (t.id === "profil-btn" || "wechseln" in d) zeigeWer();
    else if (t.id === "theme-btn") { setTheme(theme() === "dark" ? "light" : "dark"); render(); }
    else if (d.themeSet) { setTheme(d.themeSet); render(); }
    else if (d.check) abhaken(+d.check);
    else if (d.detail) detail(+d.detail);
    else if (d.detailCheck) { abhaken(+d.detailCheck); }
    else if ("idee" in d) { ideeIndex++; render(); $("[data-idee]").focus(); }
    else if ("nurmeine" in d) { nurMeine = !nurMeine; render(); $("[data-nurmeine]").focus(); }
    else if (d.neu) neu(d.neu);
    else if ("wer" in d && t.closest("#f-wer")) { neuWer = d.wer || null; segment(); }
    else if ("annahmen" in d) { zeigeAnnahmen = !zeigeAnnahmen; store.set("hearth-annahmen", zeigeAnnahmen ? "an" : "aus"); render(); }
  });

  render();
})();
