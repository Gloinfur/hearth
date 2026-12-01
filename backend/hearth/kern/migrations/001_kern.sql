-- Kern: Personen und Einstellungen.
-- rolle: 'nutzer' = wählbares Profil, 'bezug' = nur als Bezug (z. B. Charlotte für Favoriten)

CREATE TABLE kern_personen (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    kuerzel     TEXT NOT NULL,
    farbe       TEXT NOT NULL,
    rolle       TEXT NOT NULL DEFAULT 'nutzer' CHECK (rolle IN ('nutzer', 'bezug')),
    reihenfolge INTEGER NOT NULL DEFAULT 0
);

INSERT INTO kern_personen (id, name, kuerzel, farbe, rolle, reihenfolge) VALUES
    ('jan',       'Jan',       'Ja', 'chart-3', 'nutzer', 1),
    ('julia',     'Julia',     'Ju', 'chart-4', 'nutzer', 2),
    ('charlotte', 'Charlotte', 'Ch', 'chart-2', 'bezug',  3);

-- Schlüssel/Wert, z. B. 'modul.haushalt.aktiv' = '0'
CREATE TABLE kern_einstellungen (
    schluessel TEXT PRIMARY KEY,
    wert       TEXT NOT NULL,
    geaendert  TEXT NOT NULL,
    von        TEXT REFERENCES kern_personen(id)
);
