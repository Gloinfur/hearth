-- Modul Einkauf: eine gemeinsame Einkaufsliste.
--
-- Personen (von, erledigt_von) sind ids aus dem Kern, geprüft in der API.
-- Ein Eintrag ist offen, im Wagen (erledigt gesetzt) oder weg (entfernt gesetzt). Abgehakte Einträge
-- verschwinden am nächsten Tag von selbst aus der Liste, bleiben aber in der Datenbank (Vorschläge, Verteilung).

CREATE TABLE einkauf_eintrag (
    id           INTEGER PRIMARY KEY,
    name         TEXT    NOT NULL,
    menge        TEXT    NOT NULL DEFAULT '',
    quelle       TEXT    NOT NULL DEFAULT '',   -- z. B. „Lasagne (Mi)“, wenn aus dem Wochenplan übernommen
    von          TEXT    NOT NULL,
    angelegt     TEXT    NOT NULL,
    erledigt     TEXT,                          -- Zeitpunkt des Abhakens
    erledigt_von TEXT,
    entfernt     TEXT
);

CREATE INDEX einkauf_eintrag_offen ON einkauf_eintrag (entfernt, erledigt);

-- Zähler für den Abgleich zwischen Geräten: jede Änderung erhöht ihn, Geräte fragen „hat sich seit N etwas getan?“
CREATE TABLE einkauf_stand (
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL
);

INSERT INTO einkauf_stand (id, version) VALUES (1, 0);
