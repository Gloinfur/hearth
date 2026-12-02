-- Modul Kalender: nur ein Zwischenspeicher der abgerufenen iCal-Kalender.
-- Die Adressen selbst stehen NIE in der Datenbank, nur in /opt/hearth/hearth.env (HEARTH_ICAL_…).
-- quelle = Kennung aus dem Variablennamen (HEARTH_ICAL_FAMILIE → familie),
-- fingerabdruck = gekürzter SHA-256 der Adresse: ändert sich die Adresse, gilt der alte Stand nicht mehr.

CREATE TABLE kalender_stand (
    quelle         TEXT PRIMARY KEY,
    fingerabdruck  TEXT NOT NULL,
    abgerufen      TEXT,              -- letzter erfolgreicher Abruf (ISO, Zeitzone der Familie)
    versucht       TEXT,              -- letzter Versuch
    fehler         TEXT,              -- Fehlertext des letzten Versuchs, NULL = ok
    ereignisse     TEXT NOT NULL DEFAULT '[]'   -- JSON, siehe ical.Ereignis.als_dict
);
