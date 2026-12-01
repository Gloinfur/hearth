-- Modul Haushalt: wiederkehrende Aufgaben (je Raum, gehören Jan oder Julia) und Pflanzen (je Standort, gehören allen).
--
-- Fälligkeit wird nicht gespeichert, sondern berechnet: zuletzt + intervall_tage.
-- zuletzt ist NULL, solange nie erledigt; dann ist der Eintrag ab dem Tag des Anlegens fällig.
-- Personen (zustaendig, person) sind ids aus dem Kern (jan, julia). Bewusst ohne Fremdschlüssel
-- auf kern_personen: Module greifen nicht auf Tabellen des Kerns zu, geprüft wird in der API.
-- Gelöschte Einträge bleiben mit Zeitstempel in "geloescht" erhalten, damit der Verlauf nicht verloren geht.

CREATE TABLE haushalt_aufgabe (
    id             INTEGER PRIMARY KEY,
    name           TEXT    NOT NULL,
    raum           TEXT    NOT NULL,
    intervall_tage INTEGER NOT NULL CHECK (intervall_tage BETWEEN 1 AND 365),
    zustaendig     TEXT    NOT NULL,
    hinweis        TEXT    NOT NULL DEFAULT '',
    zuletzt        TEXT,
    angelegt       TEXT    NOT NULL,
    geloescht      TEXT
);

CREATE TABLE haushalt_pflanze (
    id             INTEGER PRIMARY KEY,
    name           TEXT    NOT NULL,
    standort       TEXT    NOT NULL,
    intervall_tage INTEGER NOT NULL CHECK (intervall_tage BETWEEN 1 AND 365),
    hinweis        TEXT    NOT NULL DEFAULT '',
    zuletzt        TEXT,
    angelegt       TEXT    NOT NULL,
    geloescht      TEXT
);

-- Wer hat wann erledigt bzw. gegossen. "vorher" ist der alte Wert von zuletzt, damit Rückgängig ihn wiederherstellt.
CREATE TABLE haushalt_log (
    id        INTEGER PRIMARY KEY,
    typ       TEXT    NOT NULL CHECK (typ IN ('aufgabe', 'pflanze')),
    ref_id    INTEGER NOT NULL,
    person    TEXT    NOT NULL,
    datum     TEXT    NOT NULL,
    zeitpunkt TEXT    NOT NULL,
    vorher    TEXT
);

CREATE INDEX haushalt_log_ref ON haushalt_log (typ, ref_id, id);
