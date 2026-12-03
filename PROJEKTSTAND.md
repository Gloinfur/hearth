# Hearth (Familienplaner) – Projektstand

> **Einstieg für jede neue Sitzung:** Diese Datei zuerst lesen. Sie ist die einzige Quelle der Wahrheit
> für Entscheidungen, offene Fragen und den nächsten Schritt. Am Ende jeder Sitzung aktualisieren
> (Abschnitt „Verlauf“ + „Nächster Schritt“).

| | |
| --- | --- |
| **Status** | Phasen 6–8 (Wochenplan, Einkaufsliste, Faire Verteilung, Wetter, Wandtablet) umgesetzt: Hearth **0.8.0** lokal getestet und committet, **noch nicht auf dem Pi**. Auf dem Pi läuft 0.4.0 |
| **Ordner** | `D:\99_claude-workspace\projects\hearth` (eigenes Git-Repo, lokal, ohne Remote) |
| **Design System** | Werkstatt als Submodul `vendor/styleguides`, Tag `werkstatt-v1.1.0` |
| **Zuletzt aktualisiert** | 2026-12-03 (Phase 8) |

---

## 1. Ziel

Eine Planungs-App für die Familie, nutzbar auf Android-Handys, Desktop-PC, Laptop und Tablet.

**Funktionen (Version 1):**

1. **Kalender** – Anbindung an den Google-Kalender der Familie (Termine anzeigen, ggf. anlegen)
2. **Geburtstage** – anstehende Geburtstage (stehen im Google-Kalender)
3. **Gerichte** – Sammlung von Gerichten, die allen schmecken, v. a. Charlotte; optional mit Zutatenliste und Rezept
4. **Haushalt** – wiederkehrende Aufgaben:
   - Pflanzen gießen (welche Pflanze, wo, wie oft)
   - Hauptbad reinigen, Gäste-WC reinigen
   - Wischen
   - (weitere jederzeit ergänzbar)

**Nicht-funktionale Anforderungen:**

- Läuft auf allen Geräten aus **einer** Codebasis
- **Modular:** neue Funktionen hinzufügen, ohne bestehende anzufassen oder zu gefährden
- Gestaltung nach **Werkstatt**

---

## 2. Architektur – Vorschlag (noch nicht entschieden)

### 2.1 App-Form: Progressive Web App (PWA), selbst gehostet

| Option | Pro | Contra |
| --- | --- | --- |
| **PWA (empfohlen)** | Eine Codebasis für alle Geräte; auf Android/Tablet/Desktop „installierbar“ (Icon, Vollbild); kein App-Store; Werkstatt-CSS direkt nutzbar | Push-Benachrichtigungen etwas aufwendiger; braucht HTTPS |
| Native / Flutter | Beste Handy-Integration | Zweite Welt neben dem Web, Werkstatt müsste nachgebaut werden, Overkill für Familien-App |
| Cloud-Baukasten (Firebase/Supabase) | Kein eigener Server | Familiendaten bei Drittanbieter, Abhängigkeit, Werkstatt trotzdem selbst einbauen |

### 2.2 Betrieb

```
 Handy / Tablet / PC / Laptop  (Browser bzw. installierte PWA)
              │  HTTPS
              ▼
   Tailscale (Zugriff von unterwegs, HTTPS-Zertifikat via MagicDNS)
              │
              ▼
   Raspberry Pi (192.168.178.28) – neben FHEM + lwz-dash
   ┌──────────────────────────────────────────────┐
   │  hearth.service (Port z. B. 8091)            │
   │  ├─ Kern: Profile, Navigation, „Heute“, Module-Registry │
   │  ├─ Modul kalender   ──▶ Google Calendar API │
   │  ├─ Modul gerichte                           │
   │  ├─ Modul haushalt                           │
   │  └─ SQLite  /opt/hearth/data.db              │
   └──────────────────────────────────────────────┘
              │ nächtlich
              ▼
        Backup (NAS / anderer Rechner)
```

- **Warum Pi:** läuft schon 24/7, Muster ist durch lwz-dash bekannt (systemd + SQLite).
- **Warum Tailscale:** Zugriff von unterwegs ohne Portfreigabe im Router; liefert gültiges HTTPS, das PWAs brauchen.
- **Gebaut wird auf dem PC**, der Pi liefert nur fertige statische Dateien + API aus (schont den Pi).

### 2.3 Modularität – der Kern der Architektur

Jede Funktion ist ein **Modul** mit festem Vertrag. Der Kern kennt Module nur über diesen Vertrag.

```
modules/
  haushalt/
    module.json        # id, Name, Icon, Position in der Navigation, Version, aktiv ja/nein
    backend/           # API-Router unter /api/haushalt/…, eigene DB-Migrationen
    frontend/          # eigene Seiten + optional ein Widget für die „Heute“-Seite
```

**Regeln:**

1. Ein Modul besitzt **eigene Tabellen** (Präfix `haushalt_…`) und eigene Migrationen. Es greift nie direkt auf Tabellen anderer Module zu.
2. Module sprechen nur über den **Kern** miteinander (z. B. „Profil von Person X“, „Ereignis: Aufgabe erledigt“).
3. Der Kern liest beim Start alle `module.json`, hängt API-Router und Navigationseinträge ein. Ein neues Modul = neuer Ordner, kein Eingriff in bestehende.
4. Jedes Modul lässt sich per Schalter **deaktivieren**, ohne dass die App bricht.
5. Die Startseite „Heute“ setzt sich aus **Widgets** der Module zusammen.

Kandidaten für spätere Module: Einkaufsliste (aus Zutaten der Gerichte), Wochen-Essensplan, Müllabfuhr-Termine, Wärmepumpen-Kachel aus lwz-dash, Charlotte-Ansicht.

---

## 3. Tech-Stack – Vorschlag (noch nicht entschieden)

### Variante A – empfohlen: FastAPI + SvelteKit

| Schicht | Wahl | Begründung |
| --- | --- | --- |
| Backend | **Python 3 + FastAPI** | Wie lwz-dash Python; Router pro Modul passt 1:1 zum Modulvertrag; automatische API-Doku |
| Datenbank | **SQLite** (+ Migrationen je Modul, z. B. Alembic oder einfache SQL-Dateien) | Reicht für eine Familie locker; eine Datei = einfaches Backup |
| Frontend | **SvelteKit** (statischer Build) | Kleine, schnelle Bundles (gut für Handys); Routen pro Modul; wenig Boilerplate |
| PWA | **vite-plugin-pwa** | Manifest, Service Worker, Offline-Cache |
| Styling | **Werkstatt** als Git-Submodul (`vendor/styleguides`), eigene Komponenten mit `ws-`-Klassen | Vorgabe |
| Kalender | **Google Calendar API** über das Backend | Zugangsdaten bleiben auf dem Server, nicht im Browser |
| Betrieb | **Podman rootless** (4.3.1), systemd-User-Dienst per `podman generate systemd --new` | entschieden 2026-11-30; kein Daemon, kaum Mehrverbrauch auf 1 GB; Quadlet erst ab Podman 4.4 |

### Variante B – Alternative: PocketBase + SvelteKit

PocketBase = ein einzelnes Programm mit SQLite, Login, Admin-Oberfläche und Live-Synchronisation zwischen Geräten.
**Pro:** sehr wenig eigener Backend-Code; Admin-Oberfläche zum Pflegen von Rezepten/Pflanzen gratis; Änderungen erscheinen sofort auf allen Geräten.
**Contra:** Modulgrenzen weniger streng; Google-Anbindung als JS-Hook in PocketBase oder kleiner Zusatzdienst; neue Technik statt Python.

---

## 4. Google-Kalender – Anbindung (zu prüfen)

| Weg | Lesen | Schreiben | Aufwand | Anmerkung |
| --- | --- | --- | --- | --- |
| Geheime iCal-Adresse | ✔ | ✘ | sehr gering | Nur lesend; reicht für Anzeige |
| Dienstkonto (Service Account), Familienkalender für dessen E-Mail freigeben | ✔ | ✔ | mittel | Kein Login-Dialog nötig |
| OAuth mit eigenem Google-Konto (Refresh-Token auf dem Server) | ✔ | ✔ | mittel | Nötig für Kalender, die sich nicht freigeben lassen |

**Geklärt 2026-11-30:** Familien- und Geburtstagskalender haben beide eine private iCal-Adresse → Anbindung in V1 nur per iCal, kein OAuth, kein Dienstkonto. Die Adressen sind geheim: sie kommen **nicht** in Dateien im Workspace, sondern direkt in die Konfiguration auf dem Pi.

**Umgesetzt 2026-12-02 (Phase 4):** beliebig viele Kalender (Wunsch Jan: Julias, seiner, Familie, Geburtstage in einer Ansicht), je Kalender eine Zeile `HEARTH_ICAL_<KENNUNG>=<Adresse>` in `/opt/hearth/hearth.env`. Anleitung: `INSTALLATION.md`, Abschnitt 5a; Regeln für Namen und Farben: Annahme K1.

---

## 5. UI/UX – Konzept

### Leitidee
„Was steht heute an?“ in **einem Blick**, abhaken mit **einem Tipp**.

### Navigation
- **Handy:** untere Leiste mit 4–5 Einträgen: **Heute · Kalender · Essen · Haushalt · Mehr**
- **Tablet/Desktop:** Seitenleiste links, Inhalt breiter (z. B. Kalender + Aufgaben nebeneinander)
- **Tablet als Wandanzeige (optional):** Kiosk-Modus der „Heute“-Seite, große Schrift, automatische Aktualisierung

### Seiten
| Seite | Inhalt |
| --- | --- |
| **Heute** | Termine heute/morgen · fällige Haushaltsaufgaben (überfällig zuerst) · Pflanzen, die Wasser brauchen · nächste Geburtstage (14 Tage) · Essensidee |
| **Kalender** | Agenda-Liste (Handy), Wochenansicht (Tablet/Desktop) |
| **Essen** | Kartenliste der Gerichte, Filter (Charlotte-Favorit, schnell, vegetarisch …), Detail mit Zutaten + Rezept, „Was kochen wir?“-Zufallsvorschlag |
| **Haushalt** | Aufgaben gruppiert nach Raum; Pflanzen mit Standort, Gieß-Intervall, „zuletzt gegossen“; Abhaken setzt den nächsten Termin automatisch |
| **Mehr** | Profile, Einstellungen, Module an/aus, Theme |

### Werkstatt-Anwendung
- **Lila (`accent`):** Aktionen – Abhaken, Hinzufügen, aktive Navigation
- **Bernstein (`highlight`):** sparsam für „angepinnt“ → passt für **Charlotte-Favorit** bei Gerichten und „Geburtstag bald“
- **Status dreifach** (Farbe + Icon + Text): „überfällig“, „heute fällig“, „erledigt“
- **Dark-first**, Hell-Theme für tagsüber/Wandtablet
- **Abweichung prüfen:** Werkstatt ist für dichte Dashboards gebaut; für Touch braucht es größere Trefferflächen (min. 44 px) → ggf. Dichte-Variante „komfortabel“
- **Komponenten aus dem Entwurf** sind seit `werkstatt-v1.1.0` in Werkstatt: Avatar, App-Rahmen mit unterer Navigation/Seitenleiste, Liste und Listeneintrag, Abhak-Feld, Agenda-Eintrag, Tabs, Leerzustand, Umschalt-Button, Dichte „komfortabel“ (`data-density="auto"`). Hearth-eigen (`hn-`) bleiben: Profilauswahl, Segment-Auswahl, Bottom Sheet, Toast, Kennzahlen-Leiste, Essensidee.

### Profile
Kein Passwort-Login innerhalb der Familie: Profilauswahl („Wer bist du?“) – Schutz nach außen übernimmt Tailscale. Profile werden für „erledigt von“ und Vorlieben genutzt.

---

## 6. Datenmodell – erste Skizze

```
kern_personen        id, name, kuerzel, farbe, rolle   -- Jan, Julia; Charlotte nur als Bezug für Favoriten
essen_gericht        id, name, beschreibung, dauer_min, vegetarisch, charlotte_favorit, rezept, zuletzt_gekocht, angelegt, geloescht
essen_zutat          id, gericht_id, position, menge („200 g“), name
essen_bewertung      gericht_id, person, wertung (ja/geht/nein), geaendert
essen_gekocht        id, gericht_id, person, datum, zeitpunkt, vorher
haushalt_aufgabe     id, name, raum, intervall_tage, zustaendig (Pflicht), hinweis, zuletzt, angelegt, geloescht
haushalt_pflanze     id, name, standort, intervall_tage, hinweis, zuletzt, angelegt, geloescht
haushalt_log         id, typ (aufgabe/pflanze), ref_id, person, datum, zeitpunkt, vorher
kalender_stand       quelle, fingerabdruck, abgerufen, versucht, fehler, ereignisse (JSON)  -- nur Zwischenspeicher, nie die Adressen
essen_plan           datum (PK), gericht_id ODER text, von, geaendert              -- ein Eintrag je Tag (Phase 6)
einkauf_eintrag      id, name, menge, quelle, von, angelegt, erledigt, erledigt_von, entfernt
einkauf_stand        id=1, version                                                  -- zählt jede Änderung, für den Live-Abgleich
wetter_ort           id=1, gewählter Ort (Name, Koordinaten, Zeitzone)              -- ein Ort für alle Geräte
wetter_stand         Zwischenspeicher der Vorhersage (JSON, Abrufzeit, Fehler)
```

Haushalt umgesetzt in Phase 2 (`modules/haushalt/backend/migrations/001_haushalt.sql`); Fälligkeit wird nicht gespeichert, sondern berechnet (siehe 7.2).
Gerichte umgesetzt in Phase 3 (`modules/essen/backend/migrations/001_essen.sql`); Präfix `essen_`, weil das Modul seit Phase 1 die id `essen` hat; „schnell“ wird aus der Dauer berechnet, statt freier Tags gibt es `vegetarisch` (siehe 7.3).

---

## 7. Entscheidungen

| Datum | Entscheidung | Begründung |
| --- | --- | --- |
| 2026-11-30 | Stack Variante A: Backend Python + FastAPI (Frontend SvelteKit, SQLite) | Router und Tabellen je Modul erzwingen die Modulgrenzen; Python wie lwz-dash; Google-Anbindung im Backend einfach |
| 2026-11-30 | Version 1 nur im Heimnetz, kein Tailscale | Zugriff von unterwegs vorerst nicht nötig; später Fritzbox-VPN oder Tailscale |
| 2026-11-30 | Kalender in V1 nur anzeigen, keine Termine anlegen | Reicht für den Zweck; einfachste Anbindung (iCal, ggf. OAuth nur lesend) |
| 2026-11-30 | Nutzer: Gloin und Frau, Charlotte nicht | Charlotte zu jung |
| 2026-11-30 | Profile heißen **Jan** und **Julia** (Kürzel Ja/Ju, Farben Türkis/Rosé) | Von Jan festgelegt |
| 2026-11-30 | Jede Haushaltsaufgabe gehört genau einer Person (Jan oder Julia); Pflanzen gehören allen; erledigen darf jeder | Von Jan festgelegt |
| 2026-11-30 | Klick-Entwurf: Statusfarben (überfällig rot, heute fällig blau, erledigt grün) und Haushaltsansicht (Tabs Aufgaben/Pflanzen, Gruppierung nach Raum/Standort) bestätigt | Von Jan bestätigt |
| 2026-11-30 | Klick-Entwurf `hearth/entwurf/` (Heute + Haushalt) **freigegeben**, inkl. Annahmen A3–A10 wie im Entwurf unter „Mehr“ beschrieben | Von Jan freigegeben |
| 2026-11-30 | Kalender: Familienkalender + Geburtstage, beide über private iCal-Adressen (kein OAuth) | Nur Anzeige nötig; beide Adressen vorhanden; Adressen nur in der Pi-Konfiguration |
| 2026-11-30 | Betrieb mit Podman rootless, Dienst per `podman generate systemd --new` (Pi hat 4.3.1, kein Quadlet) | Container ohne Daemon; RAM-Mehrbedarf nur wenige MB |
| 2026-11-30 | Projektname „Hearth“ | Gewählt von Gloin |
| 2026-11-30 | V1 ohne HTTPS: HTTP im Heimnetz + Startbildschirm-Verknüpfung (zuvor kurz eigene CA erwogen, verworfen) | Weniger Einrichtungsaufwand; mkcert bleibt spätere Option |

### 7.1 Annahmen aus Phase 1 (2026-12-01, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

| Nr. | Annahme | Warum |
| --- | --- | --- |
| P1 | `hearth` ist jetzt ein eigenes Git-Repo (lokal, zwei Commits, **kein Remote, nicht gepusht**). Werkstatt als Submodul über `https://github.com/Gloinfur/my_styleguides.git` | Submodul braucht ein Repo; https klappt auch ohne SSH-Schlüssel (z. B. auf dem Pi) |
| P2 | Schriften lokal über `@fontsource` statt Google Fonts; daher wird nicht `werkstatt.css` eingebunden, sondern `tokens.css` + `components.css` plus die drei Basiszeilen | Keine Anfragen der Familiengeräte an Google, funktioniert ohne Internet; Werkstatt bleibt unverändert |
| P3 | Modul-Frontends liegen in `modules/<id>/frontend/` und werden beim Build per `import.meta.glob` gefunden; gemeinsame Bausteine über den Alias `$kern` | Ein Modul = ein Ordner, wie in 2.3 geplant |
| P4 | Module ohne fertige Funktion (Kalender, Essen, Haushalt) sind mit `"stand": "geplant"` eingetragen und zeigen eine Platzhalterseite | Navigation steht schon wie im Entwurf |
| P5 | Module an/aus schaltet jedes Profil unter „Mehr“, gespeichert in `kern_einstellungen`, wirkt ohne Neustart (API des Moduls antwortet dann 404) | Regel 4 aus 2.3 |
| P6 | Migrationen sind SQL-Dateien `NNN_name.sql` je Modul (kein Alembic); der Kern lehnt Migrationen ab, die Tabellen ohne `<id>_`-Präfix anfassen | Erzwingt Regel 1 aus 2.3, keine Zusatzbibliothek |
| P7 | Charlotte steht als Person mit Rolle `bezug` in `kern_personen` (nicht wählbar) | Für „Charlotte-Favorit“ in Phase 3 |
| P8 | Handy-Navigation: Heute + die ersten 3 Module + Mehr; weitere Module nur in der Seitenleiste (Desktop) und unter „Mehr“ | Untere Leiste bleibt bei 5 Einträgen |
| P9 | Pi: eigener Benutzer `hearth` für rootless Podman, Port **8091**, Daten `/opt/hearth/daten/hearth.db`, Konfiguration `/opt/hearth/hearth.env` (600) | Trennung von root/FHEM; 8090 hat lwz-dash |
| P10 | Frontend wird auf dem PC gebaut, das Container-Image (`python:3.13-slim`, nur fastapi/uvicorn/tzdata) auf dem Pi | Ohne Podman/QEMU auf dem PC gibt es kein arm64-Image; Pi installiert nur fertige Wheels |
| P11 | Speichergrenze 256 MB für den Container, nur wenn der Pi den cgroup-Speichercontroller an Benutzer delegiert | Schützt FHEM und lwz-dash; fällt sonst still weg |
| P12 | Vor jedem Update sichert das Skript die Datenbank nach `/opt/hearth/sicherung/` (letzte 10), die letzten 3 Versionen bleiben für ein Zurück | Einfaches Zurück bis zum Backup-Konzept in Phase 5 |

### 7.2 Annahmen aus Phase 2 (2026-12-01, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

| Nr. | Annahme | Warum |
| --- | --- | --- |
| H1 | Nächster Termin = zuletzt erledigt + Intervall, berechnet vom Backend in Europe/Berlin. Neu Angelegtes ist **ab heute fällig**. Intervall ändern verschiebt den Termin sofort | Wie im Entwurf (A3); ein „heute“ für alle Geräte |
| H2 | Abhaken zählt einmal pro Tag; ein zweiter Tipp am selben Tag (Haken oder „Rückgängig“, 6 s) nimmt es zurück und stellt den alten Stand wieder her. Zurücknehmen geht nur am selben Tag | Wie im Entwurf; verhindert doppelte Einträge im Verlauf |
| H3 | Raum (Aufgabe) und Standort (Pflanze) sind freier Text mit Vorschlägen aus **allen** bisherigen Räumen und Standorten, damit Pflanzen und Aufgaben dieselben Raumnamen nutzen | Raumzuordnung der Pflanzen; keine eigene Raumverwaltung nötig |
| H4 | „Bearbeiten“ (im Entwurf noch ausgegraut) und „Löschen“ sind eingebaut. Gelöschtes verschwindet aus der App, bleibt aber mit Zeitstempel in der Datenbank, der Verlauf geht nicht verloren | Fehler müssen korrigierbar sein |
| H5 | Hinweis-Feld gibt es auch bei Aufgaben (optional), nicht nur bei Pflanzen | z. B. „Abfluss mit reinigen“ |
| H6 | „Nur meine“ merkt sich jedes Gerät | Wer es einschaltet, will es meist dauerhaft |
| H7 | Die App lädt die Haushaltsdaten neu, sobald sie wieder in den Vordergrund kommt (kein Echtzeit-Abgleich) | Julia hakt am Handy ab, Jan sieht es beim nächsten Öffnen |
| H8 | Start **ohne** Beispieldaten: Aufgaben und Pflanzen legen Jan und Julia selbst an | Zuständigkeiten und Pflanzen kennt nur ihr |
| H9 | Die Kennzahlen-Leiste aus dem Entwurf (Überfällig, Heute fällig, Termine) kommt erst in Phase 5, weil „Termine“ das Kalendermodul braucht. „Heute“ zeigt jetzt die Kacheln „Haushalt fällig“ und „Pflanzen gießen“ | Modulgrenzen: Kennzahlen über mehrere Module gehören zur Heute-Seite |
| H10 | `Sheet` (Bottom Sheet) und `toast()` liegen im Kern (`$kern`), damit Gerichte und andere Module sie mitbenutzen | Hearth-eigene Bausteine laut Abschnitt 5 |

### 7.3 Annahmen aus Phase 3 (2026-12-01, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

| Nr. | Annahme | Warum |
| --- | --- | --- |
| G1 | Das Modul behält die id `essen` (Navigation „Essen“), Tabellen heißen `essen_…` statt `gerichte_…` wie in der Skizze | Die id steht seit Phase 1 auf dem Pi (Einstellung an/aus); Präfix muss zur id passen |
| G2 | Pflicht ist nur der Name. Kurzbeschreibung, Dauer, Zutaten und Rezept sind optional | „optional mit Zutatenliste und Rezept“ |
| G3 | Filter sind feste Merkmale statt freier Tags: **Charlotte-Favorit** (Schalter), **vegetarisch** (Schalter), **schnell** = Dauer bis 30 Minuten (berechnet). Dazu eine Suche über Name, Beschreibung und Zutaten. Filter merkt sich das Gerät nicht | Weniger Pflegeaufwand, Filter funktionieren ohne Tippfehler |
| G4 | Zutaten werden als Text eingegeben, eine pro Zeile. Eine führende Menge mit Einheit („200 g“, „2 Zehen“, „½ Bund“) wird erkannt und getrennt gespeichert | Schnell auf dem Handy; Menge und Name getrennt helfen einer späteren Einkaufsliste |
| G5 | Bewertung: Jan und Julia bewerten **jeweils nur für sich** mit „Mag ich“, „Geht so“ oder „Mag ich nicht“ (nochmal tippen = keine Bewertung). Charlotte bewertet nicht, für sie gibt es den Charlotte-Favorit, den jeder setzen darf | Charlotte nutzt die App nicht; eigene Meinung soll niemand für den anderen eintragen |
| G6 | „Zuletzt gekocht“ setzt der Knopf **„Heute gekocht“** im Gericht (mit Rückgängig, zurücknehmen nur am selben Tag, einmal pro Tag), mit Verlauf „wer hat wann“. Ein anderes Datum lässt sich nicht nachtragen | Wie Abhaken im Haushalt (H2) |
| G7 | „Was kochen wir?“ wählt gewichtet zufällig aus den gerade gefilterten Gerichten: Charlotte-Favorit ×2, je „Mag ich“ ×1,5, je „Mag ich nicht“ ×0,4, in den letzten 7 Tagen gekocht ×0,1, in den letzten 14 Tagen ×0,5. Heute Gekochtes und der letzte Vorschlag kommen nur, wenn nichts anderes übrig ist | Favoriten öfter, Abwechslung trotzdem; nichts wird ganz ausgeschlossen |
| G8 | Widget „Essensidee“ auf „Heute“ (wie im Entwurf, unter den Haushalt-Kacheln). Wurde heute schon etwas gekocht, steht dort „Heute gekocht: …“; „Andere Idee“ würfelt trotzdem neu | Essensidee war im freigegebenen Entwurf vorgesehen |
| G9 | Gerichtsnamen sind eindeutig (Groß-/Kleinschreibung egal); Löschen wie im Haushalt: verschwindet, bleibt mit Zeitstempel in der Datenbank. Start ohne Beispielgerichte | Keine Doppelten in der Sammlung; eure Gerichte kennt nur ihr |
| G10 | Neu im Kern: Icons (Blatt, Lupe, Daumen hoch/runter, Flamme, Minus), `hn-textarea` (Werkstatt hat kein mehrzeiliges Feld), `hn-fav` (gedrückter Schalter in Bernstein) und `hn-idee` in `app.css` | Für Werkstatt v1.1.1 vormerken: Textfeld mehrzeilig, Umschalter in highlight |

### 7.4 Annahmen aus Phase 4 (2026-12-02, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

| Nr. | Annahme | Warum |
| --- | --- | --- |
| K1 | Beliebig viele Kalender: jede Zeile `HEARTH_ICAL_<KENNUNG>=<Adresse>` in `hearth.env` ist ein Kalender. `FAMILIE` → „Familie“ (Farbe 1), `JAN`/`JULIA` → Name und Profilfarbe (Türkis/Rosé), Kennung beginnt mit `GEBURTSTAG` → Geburtstagskalender (Farbe 2), alles andere → Name aus der Kennung (Farbe 5). Optionaler Anzeigename `HEARTH_ICAL_<KENNUNG>_NAME=…`. Reihenfolge: Familie, Personen, weitere, Geburtstage | Wunsch von Jan (mehrere Kalender in einer Ansicht); keine Oberfläche, über die Adressen eingegeben werden, damit sie nur auf dem Pi stehen |
| K2 | Abruf beim Anschauen, höchstens alle 15 Minuten, im Hintergrund (bis dahin gilt der letzte Stand); nur ohne jeden Stand wartet die Seite. „Aktualisieren“ holt sofort. Bei Fehlern bleibt der letzte Stand, der Kalender zeigt eine gelbe Meldung. Der Stand liegt in `kalender_stand` (für Neustarts), mit Fingerabdruck der Adresse statt der Adresse | Pi und Google schonen, nach Neustart sofort Termine; Geheimnis nie in der Datenbank |
| K3 | Eigener kleiner iCal-Leser (`modules/kalender/backend/ical.py`) statt Zusatzpaketen: Wiederholungen täglich/wöchentlich/monatlich/jährlich mit Intervall, Anzahl, Ende, „2. Montag“, „letzter Freitag“, Ausnahmen, geänderte Einzeltermine, Zeitzonen. Nicht: Kalenderwochen-/Jahrestag-Regeln, stündlich | Pi sparsam, Image bleibt klein; Google nutzt die nicht unterstützten Regeln praktisch nie |
| K4 | Kalenderseite zeigt eine Woche (Mo–So) mit Vor/Zurück/Heute: Handy als Agenda-Liste, ab 900 px sieben Spalten. Antippen öffnet Details (Zeit, Ort, Kalender, Beschreibung). Keine Monatsansicht | Wie im Konzept (Agenda Handy, Woche Desktop) |
| K5 | Kalender lassen sich je Gerät ein- und ausblenden (Knöpfe über der Woche), das wirkt auch auf „Heute“ | Wie „Nur meine“ (H6): z. B. Julia blendet Jans Kalender auf ihrem Handy aus |
| K6 | Steht ein Termin in mehreren Kalendern (Einladung: gleiche Termin-ID und Beginn), erscheint er einmal mit allen Kalendernamen | Sonst doppelte Einträge, sobald Jan und Julia beide eingeladen sind |
| K7 | Geburtstage: Alter aus einer Jahreszahl im Titel oder in der Beschreibung („Oma (1948)“, „* 1948“), sonst aus dem Startjahr der jährlichen Serie (Termin am Geburtstag angelegt); gezeigt nur von 1 bis 120 Jahren. Name aus „X hat Geburtstag“, „Geburtstag X“, „X’s birthday“, sonst der Titel | Google-Geburtstage und selbst angelegte Serien haben kein eigenes Feld fürs Geburtsjahr. **Falsches Alter möglich**, wenn eine Serie nicht im Geburtsjahr beginnt: dann Jahreszahl in den Titel schreiben |
| K8 | „Heute“: Abschnitt **Termine** (heute und morgen) und **Geburtstage** (nächste 14 Tage, „bald“ bis 3 Tage, „heute“ mit Geschenk) zwischen Haushalt und Essensidee, wie im Entwurf. Ohne Geburtstagskalender fehlt der Abschnitt | Freigegebener Entwurf; Kennzahlen-Leiste weiter Phase 5 (H9) |
| K9 | Einzeltermine, die mehr als 400 Tage zurückliegen, werden nicht gespeichert; eine Abfrage umfasst höchstens 62 Tage | Speicher auf dem Pi; ältere Wochen braucht man selten |
| K10 | Kern erweitert: `modul_api` um `db_pfad`, `verbinden` (für Hintergrund-Abruf) und `zeitzone`; Icons Pfeil links, Ort, Wiederholung; Agenda-Eintrag als Knopf (`hn-termin` in `app.css`) | Für Werkstatt v1.1.1 vormerken: anklickbarer Agenda-Eintrag |

### 7.5 Annahmen aus Phase 5 (2026-12-03, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

| Nr. | Annahme | Warum |
| --- | --- | --- |
| T1 | Kennzahlen-Leiste oben auf „Heute“ wie im Entwurf: **Überfällig** und **Heute fällig** (Aufgaben und Pflanzen zusammen, heute Erledigtes zählt nicht), **Termine** heute (nur eingeblendete Kalender, K5). Zahl rot bzw. blau nur, wenn es etwas zu tun gibt, sonst neutral. Zusatzzeile: „davon N deine“ (nur Aufgaben, Pflanzen gehören allen), beim Kalender „nächster 14:30“, „keine weiteren“, „morgen N“ oder „freier Tag“. Antippen öffnet das Modul | Freigegebener Entwurf (H9); Zusatzzeile hilft beim schnellen Blick |
| T2 | Kennzahlen sind ein optionaler Baustein im Modulvertrag (`Kennzahlen` in `frontend/index.js`), der Kern sammelt sie nur ein. Haushalt liefert zwei Kacheln, Kalender eine, Essen keine | Regel 5 aus 2.3: „Heute“ setzt sich aus Bausteinen der Module zusammen, der Kern kennt keine Modultabellen |
| T3 | Reihenfolge der Widgets: neues Feld `widget_position` in `module.json` (Haushalt 10, Kalender 20, Essen 30 = Entwurf), unabhängig von der Navigation. Je Gerät änderbar unter **Mehr › Heute anpassen** (hoch, runter, ausblenden, zurücksetzen), gespeichert im Browser wie „Nur meine“ (H6), nicht je Profil. Ausgeblendete Widgets lassen die Kennzahlen stehen | Wandtablet und Handy wollen oft Verschiedenes; ersetzt die festen `order`-Werte aus Phase 3/4 |
| T4 | Auffrischen zentral im Kern (`auffrischen(laden)`): neu laden, wenn die App wieder sichtbar wird, **alle 10 Minuten, solange sie sichtbar ist**, und kurz nach Mitternacht. Widget und Kennzahlen teilen sich eine Anfrage. Kein eigener Kiosk-Modus | Ein Tablet an der Wand zeigte sonst morgens noch den Vortag; Kalenderabruf bleibt durch K2 auf alle 15 Minuten begrenzt |
| T5 | Begrüßung nach Tageszeit: bis 11 Uhr „Guten Morgen“, ab 18 Uhr „Guten Abend“, sonst „Hallo“ | Feinschliff |
| T6 | Nächtliche Sicherung **im Backend selbst** (Thread prüft alle 15 Minuten, ab 3 Uhr, holt verpasste nach) statt cron oder systemd-Timer: SQLite-Online-Backup (konsistent bei laufender App), `integrity_check`, gzip → `/opt/hearth/sicherung/hearth-JJJJ-MM-TT.db.gz`. Aufbewahrung 14 Tage + von jedem der letzten 12 Monate die erste | Keine Einrichtung auf dem Pi nötig, läuft mit dem Container; Monatssicherungen helfen, wenn ein Fehler lange unbemerkt bleibt |
| T7 | Kopie außerhalb der SD-Karte: in der App „Neueste herunterladen“ unter **Mehr › Datensicherung**, Erinnerung nach 30 Tagen ohne Download, dazu `deploy/sicherung_holen.ps1` für die Windows-Aufgabenplanung. Kein NAS eingeplant, weil keins bekannt ist | Gegen Ausfall der SD-Karte hilft nur eine zweite Kopie woanders |
| T8 | Zurückspielen nur per Skript auf dem Pi (`deploy/pi/zuruecksichern.sh`, sichert vorher den aktuellen Stand), nicht per Knopf in der App | Ein Fehltipp auf dem Handy darf nicht die Daten überschreiben |
| T9 | Sicherung enthält die ganze Datenbank inkl. Kalender-Zwischenspeicher (gepackt klein); Download ist wie die übrige API ohne Passwort, nur im Heimnetz | Einfach und vollständig; Schutz nach außen wie in V1 entschieden |
| T10 | Kern neu: `auffrischen`, `einmalGleichzeitig`, `uhr`, `datum.ausIso` in `$kern`; Icons Pfeil hoch/runter, Auge, Download, Datenbank; `hn-metrics`, `hn-kennzahl`, `hn-widget` in `app.css` | Für Werkstatt v1.1.1 vormerken: Kennzahl-Kachel als Link mit Statusfarbe |

### 7.6 Annahmen aus Phase 6–8 (2026-12-03, von Claude ohne Rückfrage getroffen, bitte bestätigen oder ändern)

Auftrag von Jan: Einkaufsliste (geteilt, live, aus den Gerichten), Wochenplan fürs Essen, Faire Verteilung, Wandtablet-Modus. Umgesetzt nacheinander als 0.6.0, 0.7.0 und 0.8.0.

| Nr. | Annahme | Warum |
| --- | --- | --- |
| E1 | Wochenplan im Modul `essen` (Tab „Wochenplan“, `/essen/plan`): **ein Eintrag je Tag** (Abendessen), entweder ein Gericht aus der Sammlung oder freier Text (Schnellwahl „Reste“, „Auswärts essen“, „Pizza bestellen“). Woche Mo–So mit Vor/Zurück. „Leere Tage füllen“ würfelt wie G7 für die freien Tage ab heute, ohne Gerichte doppelt in der Woche | Familie plant ein Essen am Tag; freier Text, weil nicht alles ein Gericht ist |
| E2 | „Heute“: Essens-Kachel zeigt vorrangig „Heute gekocht“, sonst „Heute gibt es“ (aus dem Plan, mit „Heute gekocht“-Knopf), sonst die Essensidee mit „Für heute planen“. Darunter „Morgen: …“ zum Antippen | Plan sichtbar auf Heute, wie gewünscht |
| E3 | Neues Modul `einkauf` (eigene Navigation, Kennzahl „Einkauf“ auf Heute, kein Widget): Einträge mit Menge, Quelle („Lasagne (Mi)“) und wer es eingetragen hat. Gleicher Name schon offen → Mengen werden zusammengezählt („200 g“ + „300 g“ = „500 g“, sonst „1 Dose + 400 g“). Abhaken legt es „in den Wagen“, Abgehaktes verschwindet am nächsten Tag; Löschen mit Rückgängig | Einkaufsliste ohne Pflegeaufwand |
| E4 | **Live ohne WebSocket:** solange die Einkaufsseite sichtbar ist, fragt sie alle 4 Sekunden „hat sich seit Stand X etwas geändert?“ (Antwort meist nur `unveraendert`); Wandtablet alle 30 Sekunden | Pi 3 mit einem uvicorn-Worker; WebSockets wären mehr Aufwand ohne spürbaren Vorteil |
| E5 | „Aus dem Wochenplan“ schlägt die Zutaten der geplanten Gerichte (heute bis Sonntag, umstellbar) zur Auswahl vor. Schon offen auf der Liste → abgewählt, Grundvorrat (Salz, Pfeffer, Öl, Wasser) → abgewählt. Nichts landet ohne Bestätigung auf der Liste | Vorrat kennt Hearth nicht; Haken setzen geht schneller als löschen |
| E6 | Neu im Kern: **Dienste** (`anbieten` / `dienste` in `modul_api`). Ein Modul fragt Daten anderer Module ab, ohne deren Tabellen zu kennen (`einkauf.zutaten`, `verteilung.beitraege`); ausgeschaltete oder kaputte Module antworten nicht | Regel 2 aus 2.3 bleibt gültig, Module bleiben austauschbar |
| E7 | Handy-Navigation unten: Heute + **4** Module + Mehr (statt 3, P8), damit Einkauf direkt erreichbar ist | Einkauf braucht man im Laden mit einer Hand |
| V1 | Neues Modul `verteilung` („Wer macht was“, Seite und Kachel auf Heute über 14 Tage): zählt Abhaken von Aufgaben und Pflanzen, „Heute gekocht“, geplante Essen und Einkaufstage (Tage mit Abgehaktem). **Jedes Abhaken zählt gleich viel**, keine Gewichtung nach Aufwand. Zeiträume 7 Tage, 30 Tage, 3 Monate | Kein Wettbewerb, nur Bauchgefühl; eine Gewichtung wäre ein Streitpunkt |
| V2 | Ton: freundliche Einschätzung statt Punktestand („ziemlich ausgeglichen“ bis 60 %, „… hat etwas mehr gemacht“, ab 70 % „deutlich mehr“), dazu „übernommen“, wenn jemand die Aufgabe des anderen erledigt hat, und ein Dankessatz. Unter 6 Einträgen keine Einschätzung | Wunsch „kein Wettbewerb“ |
| W1 | Neues Modul `wetter` mit **Open-Meteo** (kein Konto, kein Schlüssel). Der Ort wird **in der App gesucht** (Seite Wetter, „Ort wählen“) und gilt für alle Geräte. Vorhersage 30 Minuten zwischengespeichert, nach einem Fehler 5 Minuten Pause; der letzte Stand bleibt sichtbar | Ort war nicht bekannt; so muss niemand eine Datei auf dem Pi ändern |
| W2 | Wandtablet unter **`/wand`** (Link unter Mehr › Wandtablet): große Uhr, Datum, Karten von Wetter, Terminen (heute, morgen, Geburtstage bis 3 Tage), Essen (heute, morgen), Einkaufsliste (bis 12) und Haushalt (Fälliges mit Person, Pflanzen). Nur lesen, braucht **kein Profil**. Hell 7–21 Uhr, sonst dunkel (je Gerät umstellbar), 22–6 Uhr zusätzlich gedimmt, Leiste blendet nach 8 Sekunden aus | Ruhige Flur-Ansicht; Bildschirm anlassen per Wake Lock geht ohne HTTPS nicht, daher Hinweis auf die Tablet-Einstellung |
| W3 | Modulvertrag erweitert: optionaler Baustein `Wand` und `wand_position` in `module.json` | Wie Kennzahlen (T2): der Kern kennt keine Modultabellen |

## 8. Offene Fragen

- [x] Variante A (FastAPI) oder B (PocketBase)? → **A, entschieden 2026-11-30**
- [x] Hosting auf dem Pi 192.168.178.28 (welches Modell / wie viel RAM?) → **Raspberry Pi 3, 1 GB RAM, Kernel 6.12.62+rpt-rpi-v8 (64-Bit).** Reicht für FastAPI (1 uvicorn-Worker) + SQLite neben FHEM und lwz-dash. Geprüft 2026-11-30: `free -h` → 906 MiB gesamt, **566 MiB verfügbar**, Swap 152 von 511 MiB belegt; `dpkg --print-architecture` → **arm64** (fertige Python-Pakete verfügbar).
- [x] Zugriff von unterwegs nötig? → **Nein, Version 1 nur im Heimnetz, kein Tailscale.** Später als Option: Fritzbox-VPN oder Tailscale.
- [x] HTTPS im Heimnetz? → **Nein, V1 per HTTP** mit Startbildschirm-Verknüpfung (öffnet im Browser, keine PWA-Installation, kein Offline-Cache). Später nachrüstbar: eigene CA per mkcert (Stammzertifikat auf allen Geräten) oder zusammen mit Fernzugriff.
- [x] Kalender: nur lesen oder auch Termine anlegen? → **Nur anzeigen (V1).** Damit reicht die geheime iCal-Adresse je Kalender; für den Geburtstagskalender ggf. OAuth nur mit Lese-Recht.
- [x] Welche Google-Kalender (Familie, persönliche, Geburtstage)? → **Familienkalender und Geburtstage.**
- [x] Wer nutzt die App (Profile)? → **Jan und Julia (2 Profile).** Charlotte ist zu jung, keine eigene Ansicht; sie bleibt als Person für „Charlotte-Favorit“ bei Gerichten.
- [ ] Erinnerungen/Push-Benachrichtigungen schon in Version 1? → Ohne HTTPS technisch nicht möglich, daher faktisch erst mit HTTPS.
- [x] Betrieb per systemd oder Docker Compose? → **Podman (rootless) als systemd-User-Dienst.** Pi hat Podman **4.3.1** (geprüft 2026-11-30) → keine Quadlets; Dienst per `podman generate systemd --new` erzeugen. Bei späterem Umstieg auf Podman ≥ 4.4 (z. B. Raspberry Pi OS Trixie) auf Quadlet wechseln.
- [x] Projektname „familienplaner“ ok? → **Neuer Name: „Hearth“** (entschieden 2026-11-30). Ordner umbenannt in `projects\hearth`, Dienst `hearth.service`, Daten `/opt/hearth/`.

## 9. Roadmap (Entwurf)

| Phase | Inhalt | Status |
| --- | --- | --- |
| 0 | Planung: Architektur, Stack, UI/UX, offene Fragen klären | erledigt |
| 1 | Grundgerüst: Kern, Modul-Registry, Profile, Navigation, Werkstatt eingebunden, Deployment auf Pi (PWA erst mit HTTPS) | erledigt (2026-12-01) |
| 2 | Modul Haushalt (Aufgaben + Pflanzen) – geringste Abhängigkeiten, schneller Nutzen | erledigt (2026-12-01), läuft auf dem Pi |
| 3 | Modul Gerichte | erledigt (2026-12-01), läuft auf dem Pi |
| 4 | Modul Kalender + Geburtstage (Google) | erledigt (2026-12-02), läuft auf dem Pi |
| 5 | „Heute“-Seite mit Widgets, Feinschliff, Backup | umgesetzt (2026-12-03), 0.5.0 noch nicht auf dem Pi |
| 6 | Wochenplan fürs Essen + gemeinsame Einkaufsliste (live) | umgesetzt (2026-12-03), 0.6.0 |
| 7 | Faire Verteilung („Wer macht was“) | umgesetzt (2026-12-03), 0.7.0 |
| 8 | Wetter + Wandtablet-Modus | umgesetzt (2026-12-03), 0.8.0, noch nicht auf dem Pi |
| später | **Push-Erinnerungen** (erst mit HTTPS), **Charlotte-Bereich**, **Verträge/Ablaufdaten** (Kündigungsfristen, TÜV, Ausweise) | vorgemerkt, nicht begonnen |

---

## 10. Verlauf

- **2026-11-30** – Projekt angelegt. Anforderungen erfasst, Architektur (PWA auf dem Pi, Modulvertrag), zwei Stack-Varianten, Kalender-Optionen, UI/UX-Konzept und Datenmodell-Skizze entworfen. Noch nichts entschieden.
- **2026-11-30** – Architektur besprochen: PWA, FastAPI + SvelteKit + SQLite auf dem Pi, Sync per Neuladen (kein Echtzeit), offline nur lesen in V1, Google-Termine im Backend zwischenspeichern, Login nur per Profilauswahl hinter Tailscale, Betrieb per systemd empfohlen. **Entschieden: FastAPI (Variante A).** Hinweis: aktueller Werkstatt-Tag ist `werkstatt-v1.0.1`.
- **2026-11-30** – Pi-Daten erfasst: Raspberry Pi 3, 1 GB RAM, 64-Bit-Kernel. Bewertung: passt, wenn nur ausgeliefert und nicht auf dem Pi gebaut wird, ein Worker, kein Docker, SQLite im WAL-Modus.
- **2026-11-30** – Pi geprüft: 566 MiB verfügbar, arm64. Familienplaner (~50–80 MB) passt. Swap ist mit 152 MiB schon etwas belegt → nach Inbetriebnahme Speicher beobachten.
- **2026-11-30** – Entschieden: V1 nur im Heimnetz, kein Tailscale. Folge: Schutz nach außen übernimmt das Heimnetz (Gäste-WLAN getrennt halten); HTTPS-Frage für die PWA neu offen.
- **2026-11-30** – Entschieden: Kalender in V1 nur anzeigen. Anbindung per geheimer iCal-Adresse; Geburtstagskalender noch prüfen.
- **2026-11-30** – Entschieden: Nutzer Gloin + Frau (Charlotte nicht). HTTPS im Heimnetz per eigener CA (mkcert). Hinweis: Android zeigt nach CA-Installation „Netzwerk wird möglicherweise überwacht“, ist harmlos.
- **2026-11-30** – HTTPS-Entscheidung geändert: V1 ohne HTTPS (HTTP + Verknüpfung), mkcert später. Kalender: Familie + Geburtstage. Folge: keine installierbare PWA, kein Offline, kein Push in V1; Frontend so bauen, dass PWA später nur eingeschaltet wird.
- **2026-11-30** – Entschieden: Podman rootless mit Quadlet. RAM: kein Daemon, nur conmon (~1–2 MB) + Netzwerk-Helfer; App weiter ~50–80 MB. Image (python-slim, arm64) ~150 MB auf der SD-Karte. Für rootless-Dienst nach Neustart: `loginctl enable-linger <user>`.
- **2026-11-30** – Projektname „Hearth“ entschieden. Damit sind alle Architekturfragen aus Abschnitt 8 bis auf Push (erst mit HTTPS) geklärt.
- **2026-11-30** – Pi hat Podman 4.3.1 → Dienst per `podman generate systemd --new` statt Quadlet.
- **2026-11-30** – Ordner umbenannt: `projects\familienplaner` → `projects\hearth`; geplante Namen auf `hearth.service` und `/opt/hearth/` umgestellt.
- **2026-11-30** – Geburtstagskalender hat private iCal-Adresse → beide Kalender per iCal, kein OAuth. Adressen nur auf dem Pi.
- **2026-11-30** – Klick-Entwurf erstellt: `hearth/entwurf/index.html` (direkt im Browser öffnen, bindet Werkstatt unverändert per relativem Pfad ein; Ergänzungen in `entwurf.css` mit Präfix `hn-`). Enthält „Wer bist du?“, „Heute“ (Kennzahlen, Haushalt fällig, Pflanzen, Termine heute/morgen, Geburtstage 14 Tage, Essensidee), „Haushalt“ (Tabs Aufgaben/Pflanzen, nach Raum gruppiert, Abhaken mit Rückgängig, Details mit Verlauf, Hinzufügen, „Nur meine“), Desktop-Seitenleiste, Hell/Dunkel. Kalender/Essen nur Platzhalter. 10 Annahmen (A1–A10) stehen im Entwurf unter „Mehr“. Werkstatt-Kandidaten für v1.1.0 in `entwurf.css` mit [W1.1] markiert: Avatar, untere Navigation, Listeneintrag, Abhak-Feld, Agenda-Eintrag, Tabs, Leerzustand.
- **2026-11-30** – Rückmeldung zum Entwurf eingearbeitet: Namen Jan und Julia statt Gloin/Frau, jede Aufgabe gehört Jan oder Julia (Option „Alle“ entfernt), Farben und Haushaltsansicht bestätigt.
- **2026-11-30** – Klick-Entwurf von Jan freigegeben. Damit ist die UI für „Heute“ und „Haushalt“ die Vorlage für die Umsetzung.
- **2026-11-30** – Werkstatt v1.1.0 erstellt (Repo `my_styleguides`, Commit `ee39784`, Tag `werkstatt-v1.1.0`, gepusht 2026-11-30). Neu: `ws-avatar`, `ws-app`/`ws-nav`, `ws-list`/`ws-list-item`, `ws-check`, `ws-agenda`/`ws-cal-dot`, `ws-tabs`/`ws-tab`, `ws-empty`, `ws-btn[aria-pressed]`, `ws-count`, Dichte per `data-density` (opt-in, v1.0-Seiten unverändert). Doku je Baustein in `werkstatt/docs/components/`, Beispiel `werkstatt/examples/app.html`. Klick-Entwurf auf die `ws-`-Klassen umgestellt (`entwurf.css` von ~16 auf ~7,5 KB), Darstellung auf Handy und Desktop geprüft, unverändert. Personenfarbe jetzt über `--avatar-color`. Live-Referenz-Artefakt von Werkstatt auf v1.1.0 nachgezogen (neue Gruppe „Apps“ mit 8 Bausteinen).

- **2026-12-01** – Phase 1 Grundgerüst geschrieben (über Nacht, ohne Rückfragen; Annahmen P1–P12 in 7.1). Backend: FastAPI-Factory `hearth.app:create_app`, SQLite (WAL) mit Migrationen je Modul und Präfix-Prüfung, Modul-Registry über `module.json` (kaputte Module werden markiert, Rest läuft), Profile Jan/Julia, Module an/aus zur Laufzeit, Ereignis-Bus, `hearth.modul_api` als einzige Schnittstelle für Module, Auslieferung des SPA-Frontends. Frontend: SvelteKit 2 / Svelte 5 statisch, „Wer bist du?“, `ws-app`/`ws-nav`, Heute (Widgets der Module, sonst Hinweis), Mehr (Profil, Hell/Dunkel, Module an/aus, Version), Modulseiten `/<id>/…`. Deploy: `deploy/Containerfile`, `paket_bauen.sh`, `aufspielen.sh`, `pi/einrichten.sh`, `pi/aktualisieren.sh` (`podman generate systemd --new`). Doku: `README.md`, `INSTALLATION.md`, `modules/README.md`. **Getestet:** 15 Backend-Tests (Migrationen, Präfix-Regel, Registry, Fehler-Isolation, Einstellungen) grün mit Python 3.14; Shell-Skripte syntaktisch geprüft. **Nicht getestet:** 6 API-Tests (übersprungen) und der Frontend-Build, weil auf dem PC weder Node noch pip vorhanden sind und die Installation in dieser Sitzung nicht erlaubt war; Podman-Teil mangels Pi-Zugriff ebenfalls ungetestet.

- **2026-12-01** – Jan hat in WSL Node und venv eingerichtet. Backend-Tests: 20/21, der Test zur Modul-Reihenfolge hatte eine falsche Erwartung (Code sortiert korrekt nach `position`) → Test korrigiert, Path-Traversal-Test ergänzt, `requirements-dev.txt` auf `httpx2` (Starlette-Warnung). Danach alle 21 Tests grün (fastapi 0.165, starlette 1.10, uvicorn 0.55, Python 3.14). Frontend-Build erfolgreich; lokal mit Backend geprüft (Wer bist du?, Heute, Mehr, Platzhalter; Handy und Desktop, keine Konsolenfehler). **Auf dem Pi mit `./deploy/aufspielen.sh` installiert, läuft und ist erreichbar.** Phase 1 abgeschlossen.

- **2026-12-01** – Phase 2 Modul Haushalt umgesetzt (Annahmen H1–H10 in 7.2), Version **0.2.0**. Backend `modules/haushalt/backend/`: Migration `001_haushalt.sql`, Routen für `aufgaben` und `pflanzen` (Liste, anlegen, ändern, löschen, abhaken, zurücknehmen, Verlauf), Zuständig nur Jan/Julia, Ereignis `haushalt.erledigt`. Frontend `modules/haushalt/frontend/`: Seite mit Tabs Aufgaben/Pflanzen, gruppiert nach Raum/Standort, Status rot/blau/grün mit Icon und Text, Abhaken mit Rückgängig, Details mit Verlauf, Hinzufügen/Bearbeiten/Löschen, „Nur meine“; Widget für „Heute“ (Haushalt fällig, Pflanzen gießen). Kern: `Sheet` und `toast()` neu in `$kern`; Korrektur für 1-px-Überlauf der Werkstatt-Tabs in `app.css` (für Werkstatt v1.1.1 vormerken). **Getestet:** 31 Backend-Tests grün (10 neu für Haushalt), Frontend-Build ok, im Browser lokal geprüft (Handy und Desktop: Abhaken, Rückgängig, Details, Bearbeiten, Anlegen, überfällig rot; keine Konsolenfehler). **Nicht getestet:** auf dem Pi (kein Zugriff).

- **2026-12-01** – Jan hat Hearth **0.2.0 auf den Pi aufgespielt** (Haushalt läuft dort). Projektstand nachgezogen.

- **2026-12-01** – Phase 3 Modul Gerichte umgesetzt (Annahmen G1–G10 in 7.3), Version **0.3.0**, Modul `essen` 1.0.0 (`stand: bereit`, Widget an). Backend `modules/essen/backend/`: Migration `001_essen.sql` (Gericht, Zutat, Bewertung, Kochverlauf), Routen für Gerichte (Liste, anlegen, ändern, löschen), Charlotte-Favorit, eigene Bewertung, „heute gekocht“ mit Zurücknehmen und Verlauf, Gewicht für den Zufallsvorschlag, Ereignis `essen.gekocht`, Zutatenzeilen werden in Menge und Name zerlegt. Frontend `modules/essen/frontend/`: Seite mit Suche, Filtern (Charlotte-Favorit, Schnell, Vegetarisch), „Was kochen wir?“-Karte, Liste mit Merkmalen, „zuletzt gekocht“ und Bewertungen von Jan/Julia; Details mit Bewertung, Zutaten, Rezept, Verlauf; Anlegen/Bearbeiten/Löschen; Widget „Essensidee“ für Heute. **Getestet:** 46 Backend-Tests grün (15 neu für Essen), Frontend-Build ohne Warnungen, im Browser lokal geprüft (Desktop und Handy, dunkel und hell: Filter, Suche über Zutaten, Würfeln, Details, Bewerten, Heute gekocht mit Verlauf, Anlegen mit Zutaten, Widget mit „Andere Idee“; keine Konsolenfehler). **Nicht getestet:** auf dem Pi (kein Zugriff).

- **2026-12-01** – Jan hat Hearth **0.3.0 auf den Pi aufgespielt**, Gerichte laufen dort, Rückmeldung: gefällt ihm.

- **2026-12-02** – Phase 4 Modul Kalender umgesetzt (Annahmen K1–K10 in 7.4), Version **0.4.0**, Modul `kalender` 1.0.0 (`stand: bereit`, Widget an). Auf Jans Wunsch **beliebig viele Kalender in einer Ansicht** (Familie, Jan, Julia, Geburtstage, weitere), je Kalender eine Zeile `HEARTH_ICAL_<KENNUNG>` in `/opt/hearth/hearth.env`. Backend `modules/kalender/backend/`: eigener iCal-Leser `ical.py` (Wiederholungen, Ausnahmen, geänderte Einzeltermine, Zeitzonen, ganztägig/mehrtägig) ohne Zusatzpakete, Abruf per `urllib` im Hintergrund höchstens alle 15 Minuten, Zwischenspeicher `kalender_stand` (Migration `001_kalender.sql`), Routen `kalender`, `termine`, `geburtstage`, `aktualisieren`; Fehlermeldungen nennen nie die Adresse. Frontend `modules/kalender/frontend/`: Wochenansicht (Handy Liste, Desktop sieben Spalten), Kalender ein-/ausblenden je Gerät, Details, Hinweis bei Abruffehlern, Leerzustand mit Anleitung; Widget „Termine“ (heute, morgen) und „Geburtstage“ (14 Tage) für Heute. Doku: `INSTALLATION.md` Abschnitt 5a, `deploy/hearth.env.beispiel`. **Getestet:** 67 Backend-Tests grün (21 neu: Leser mit Serien, Ausnahmen, Sommerzeit, 29. Februar, Vorspulen; API mit fünf Kalendern, Einladung in zwei Kalendern, Geburtstage mit Alter, Zwischenspeicher und Neustart, geänderte Adresse, Abruffehler ohne Adresse); Messung: 2,3-MB-Kalender in 0,4 s gelesen (PC, Pi ca. 10× langsamer, läuft im Hintergrund), Woche aus 300 Serien in 0,06 s. Frontend-Build ohne Warnungen; im Browser lokal mit vier Testkalendern über einen lokalen Webserver und einem absichtlich fehlerhaften geprüft (Desktop und Handy: Woche, Vor/Zurück, Ausblenden, Details, Heute-Abschnitte, gelbe Fehlermeldung; keine Konsolenfehler). **Nicht getestet:** echte Google-Adressen und der Pi (kein Zugriff).

- **2026-12-03** – Jan hat die iCal-Adressen in `/opt/hearth/hearth.env` eingetragen und **0.4.0 auf den Pi aufgespielt**; Rückmeldung: funktioniert mit den Kalendern. Phase 4 abgeschlossen.

- **2026-12-03** – Phase 5 umgesetzt (Annahmen T1–T10 in 7.5), Version **0.5.0**, Module Haushalt, Kalender und Essen je 1.1.0. **Heute:** Kennzahlen-Leiste (Überfällig, Heute fällig, Termine) als neuer optionaler Baustein `Kennzahlen` im Modulvertrag; Reihenfolge der Widgets über `widget_position` in `module.json`, je Gerät unter „Mehr › Heute anpassen“ verschiebbar und ausblendbar; feste `order`-Werte entfernt. **Feinschliff:** zentrales Auffrischen im Kern (sichtbar, alle 10 Minuten, nach Mitternacht) ersetzt die `visibilitychange`-Abfragen der Module, Widget und Kennzahlen teilen sich eine Anfrage; Kalender-Daten für „Heute“ in `daten.svelte.js` geteilt; Geburtstage werden nachgeladen, wenn beim ersten Blick der Abruf noch läuft (vorher blieb der Abschnitt bis zum nächsten Öffnen leer); Begrüßung nach Tageszeit. **Backup:** `backend/hearth/sicherung.py` (nächtlich ab 3 Uhr, Online-Backup + Prüfung + gzip, 14 Tage + 12 Monate), API `GET/POST /api/kern/sicherungen`, `GET /api/kern/sicherungen/{name|neueste}`, „Mehr › Datensicherung“ (Stand, Fehler, jetzt sichern, herunterladen, Erinnerung nach 30 Tagen), Container bekommt `/opt/hearth/sicherung` als `/sicherung`, neu `deploy/pi/zuruecksichern.sh` und `deploy/sicherung_holen.ps1`; Doku `INSTALLATION.md` 5b, `modules/README.md`. **Getestet:** 76 Backend-Tests grün (9 neu: Sicherung vollständig trotz offenem WAL, Ersetzen am selben Tag, Aufbewahrung über 15 Monate, fremde Dateien bleiben, Fälligkeit ab 3 Uhr, nur gültige Namen, API mit Download und Fehlerstatus); Frontend-Build ohne Warnungen; im Browser lokal mit Testdaten und zwei Testkalendern geprüft (Desktop und Handy: Kennzahlen inkl. Abhaken, Umordnen, Ausblenden mit Hinweis, Sicherung jetzt/automatisch nach Start, Auffrischen lädt jedes Modul genau einmal; keine Konsolenfehler); `sicherung_holen.ps1` gegen den lokalen Server geprüft. **Nicht getestet:** auf dem Pi (Container mit zweitem Volume, `zuruecksichern.sh`), echtes Verhalten über Mitternacht.

- **2026-12-03** – Phasen 6–8 umgesetzt (Annahmen E1–E7, V1–V2, W1–W3 in 7.6), nach Jans Wahl der Ideen 1, 2, 4 und 7; die übrigen Ideen (Push-Erinnerungen, Charlotte-Bereich, Verträge/Ablaufdaten) stehen als „später“ in der Roadmap. **0.6.0** (Commit `29ef4fd`): Wochenplan im Modul `essen` 1.2.0 (Migration `002_plan.sql`, Seite `/essen/plan`, Auswahl-Sheet, „Leere Tage füllen“, Heute-Kachel mit Plan), neues Modul `einkauf` (Liste mit Mengen-Zusammenführung, Live-Abgleich alle 4 s, Vorschläge aus dem Wochenplan, Kennzahl), Kern-Dienste. **0.7.0** (Commit `7317ec4`): Modul `verteilung` 1.0.0 mit Seite und Kachel. **0.8.0** (Commit `1345f92`): Modul `wetter` 1.0.0 (Open-Meteo, Ortssuche in der App, Seite, Kachel), Wandtablet `/wand` mit Wand-Bausteinen von Wetter, Kalender, Essen, Einkauf und Haushalt, Abschnitt „Mehr › Wandtablet“, Doku `modules/README.md` (Dienste, Wand). **Getestet:** 95 Backend-Tests grün (neu: Wochenplan, Einkauf inkl. Zusammenführen und Stand-Abfrage, Dienste, Verteilung, Wetter mit nachgebildetem Open-Meteo); Frontend-Build ohne Warnungen; im Browser lokal mit Testdaten geprüft (Handy: Wochenplan, Füllen, Auswahl, Zutaten übernehmen, Live-Abgleich zwischen zwei Geräten innerhalb von 5 s, Verteilung; Wetter mit echter Ortssuche; Wandtablet 1280×800 hell und dunkel; Heute; keine Konsolenfehler). **Nicht getestet:** Wand-Karte des Kalenders mit echten Terminen (Testdaten ohne Kalender, nur Build), echtes Tablet, Pi.

## 11. Nächster Schritt

1. **Jan:** 0.8.0 aufspielen (`./deploy/aufspielen.sh`; enthält 0.5.0–0.8.0, Migrationen laufen beim Start). Danach unter **Wetter** einmal den Ort wählen und unter „Mehr › Datensicherung“ einmal „Jetzt sichern“ probieren.
2. **Jan:** Wandtablet einrichten: auf dem Tablet `http://192.168.178.28:8091/wand` öffnen, zum Startbildschirm hinzufügen, Bildschirm-Abschaltung in den Tablet-Einstellungen aus.
3. **Jan:** Einkaufsliste und Wochenplan ein paar Tage zu zweit nutzen; melden, ob die Mengen-Zusammenführung und „Wer macht was“ sich richtig anfühlen.
4. **Jan:** Annahmen E1–W3 (7.6), T1–T10 (7.5), K1–K10 (7.4), G1–G10 (7.3), H1–H10 (7.2) und P1–P12 (7.1) bestätigen oder ändern.
5. **Jan:** Bei Gelegenheit prüfen, ob das Alter bei den Geburtstagen stimmt (K7); nach ein paar Tagen Speicher auf dem Pi ansehen (`free -h`, `podman stats --no-stream` als `hearth`).
6. **Werkstatt v1.1.1:** Tab-Markierung `bottom: 0` statt `-1px`; `hn-textarea`, `hn-fav`, `hn-termin`, `hn-kennzahl` und die Wand-Klassen (`hn-wand-*`) prüfen und ggf. übernehmen.
7. **Später:** Push-Erinnerungen (mit HTTPS), Charlotte-Bereich, Verträge/Ablaufdaten.