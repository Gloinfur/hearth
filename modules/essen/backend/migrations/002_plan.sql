-- Wochenplan: was es an welchem Tag gibt. Ein Eintrag je Tag (Hauptmahlzeit).
-- Entweder ein Gericht aus der Sammlung oder ein freier Text („Reste“, „Pizza bestellen“, „bei Oma“).
-- "von" = wer zuletzt geplant hat (Person aus dem Kern, geprüft in der API).

CREATE TABLE essen_plan (
    datum      TEXT    PRIMARY KEY,
    gericht_id INTEGER REFERENCES essen_gericht(id),
    text       TEXT    NOT NULL DEFAULT '',
    von        TEXT    NOT NULL,
    geaendert  TEXT    NOT NULL,
    CHECK (gericht_id IS NOT NULL OR text <> '')
);
