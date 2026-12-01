-- Modul Essen: Gerichte mit Charlotte-Favorit, Zutaten, Rezept, Bewertung je Person und „zuletzt gekocht“.
--
-- Personen (person) sind ids aus dem Kern (jan, julia). Bewusst ohne Fremdschlüssel auf kern_personen,
-- geprüft wird in der API (wie im Modul Haushalt).
-- „schnell“ wird nicht gespeichert, sondern aus dauer_min berechnet (bis 30 Minuten).
-- Gelöschte Gerichte bleiben mit Zeitstempel in "geloescht" erhalten.

CREATE TABLE essen_gericht (
    id                INTEGER PRIMARY KEY,
    name              TEXT    NOT NULL,
    beschreibung      TEXT    NOT NULL DEFAULT '',
    dauer_min         INTEGER CHECK (dauer_min IS NULL OR dauer_min BETWEEN 1 AND 1440),
    vegetarisch       INTEGER NOT NULL DEFAULT 0 CHECK (vegetarisch IN (0, 1)),
    charlotte_favorit INTEGER NOT NULL DEFAULT 0 CHECK (charlotte_favorit IN (0, 1)),
    rezept            TEXT    NOT NULL DEFAULT '',
    zuletzt_gekocht   TEXT,
    angelegt          TEXT    NOT NULL,
    geloescht         TEXT
);

-- Eine Zeile je Zutat in der eingegebenen Reihenfolge. menge = erkannte Menge mit Einheit („200 g“), sonst ''.
CREATE TABLE essen_zutat (
    id         INTEGER PRIMARY KEY,
    gericht_id INTEGER NOT NULL REFERENCES essen_gericht(id),
    position   INTEGER NOT NULL,
    menge      TEXT    NOT NULL DEFAULT '',
    name       TEXT    NOT NULL
);

CREATE INDEX essen_zutat_gericht ON essen_zutat (gericht_id, position);

-- Wie schmeckt es Jan bzw. Julia: ja (mag ich), geht (geht so), nein (mag ich nicht). Keine Zeile = nicht bewertet.
CREATE TABLE essen_bewertung (
    gericht_id INTEGER NOT NULL REFERENCES essen_gericht(id),
    person     TEXT    NOT NULL,
    wertung    TEXT    NOT NULL CHECK (wertung IN ('ja', 'geht', 'nein')),
    geaendert  TEXT    NOT NULL,
    PRIMARY KEY (gericht_id, person)
);

-- Wer hat wann gekocht. "vorher" ist der alte Wert von zuletzt_gekocht, damit Zurücknehmen ihn wiederherstellt.
CREATE TABLE essen_gekocht (
    id         INTEGER PRIMARY KEY,
    gericht_id INTEGER NOT NULL REFERENCES essen_gericht(id),
    person     TEXT    NOT NULL,
    datum      TEXT    NOT NULL,
    zeitpunkt  TEXT    NOT NULL,
    vorher     TEXT
);

CREATE INDEX essen_gekocht_gericht ON essen_gekocht (gericht_id, id);
