-- Modul Wetter: ein Ort für die Familie und der zuletzt abgerufene Stand von Open-Meteo.

-- Höchstens eine Zeile (id = 1). Gewählt in der App über die Ortssuche.
CREATE TABLE wetter_ort (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    name      TEXT    NOT NULL,
    region    TEXT    NOT NULL DEFAULT '',
    breite    REAL    NOT NULL CHECK (breite BETWEEN -90 AND 90),
    laenge    REAL    NOT NULL CHECK (laenge BETWEEN -180 AND 180),
    von       TEXT,
    geaendert TEXT    NOT NULL
);

-- Zwischenspeicher, damit nach einem Neustart sofort Wetter da ist und Open-Meteo geschont wird.
-- ort = "breite,laenge" des Abrufs; daten = Antwort von Open-Meteo als JSON.
CREATE TABLE wetter_stand (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    ort       TEXT    NOT NULL,
    abgerufen TEXT,
    versucht  TEXT    NOT NULL,
    fehler    TEXT,
    daten     TEXT
);
