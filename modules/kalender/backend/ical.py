"""Kleiner iCalendar-Leser (RFC 5545) ohne Zusatzpakete, für die privaten iCal-Adressen von Google.

Kann, was Google-Kalender liefern:

- Termine (VEVENT) mit Uhrzeit (UTC, TZID oder X-WR-TIMEZONE) oder ganztägig, auch über mehrere Tage
- DTEND oder DURATION, Ort, Beschreibung, abgesagte Termine (STATUS:CANCELLED)
- Wiederholungen (RRULE) täglich, wöchentlich, monatlich, jährlich mit INTERVAL, COUNT, UNTIL,
  BYDAY (auch „2. Montag“, „letzter Freitag“), BYMONTHDAY, BYMONTH, BYSETPOS, WKST
- Ausnahmen (EXDATE), zusätzliche Tage (RDATE) und einzeln geänderte Termine einer Serie (RECURRENCE-ID)

Nicht unterstützt (kommt bei Google praktisch nicht vor): BYYEARDAY, BYWEEKNO, BYHOUR/BYMINUTE,
stündliche Wiederholungen, RDATE als Zeitraum. Solche Regelteile werden ignoriert.

Der Leser arbeitet ohne Netz und ohne Datenbank; ``lesen`` wandelt Text in ``Ereignis``-Objekte,
``termine`` rechnet daraus die einzelnen Termine in einem Zeitraum aus.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
WOCHENTAGE = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
MAX_TEXT = 2000  # Beschreibungen kürzen, damit der Zwischenspeicher klein bleibt

Zeit = date | datetime  # date = ganztägig, datetime immer mit Zeitzone


# ---------- Zeilen und Eigenschaften ----------

def zeilen(text: str) -> Iterator[str]:
    """Logische Zeilen: gefaltete Zeilen (Fortsetzung beginnt mit Leerzeichen/Tab) werden zusammengesetzt."""
    aktuell: str | None = None
    for roh in re.split(r"\r\n|\n|\r", text):
        if roh[:1] in (" ", "\t") and aktuell is not None:
            aktuell += roh[1:]
            continue
        if aktuell:
            yield aktuell
        aktuell = roh
    if aktuell:
        yield aktuell


_PARAM = re.compile(r'(?:[^;"]|"[^"]*")+')


def eigenschaft(zeile: str) -> tuple[str, dict[str, str], str] | None:
    """``NAME;PARAM=wert;PARAM="a:b":Wert`` → (NAME, {PARAM: wert}, Wert)."""
    in_anf = False
    for i, z in enumerate(zeile):
        if z == '"':
            in_anf = not in_anf
        elif z == ":" and not in_anf:
            break
    else:
        return None
    kopf, wert = zeile[:i], zeile[i + 1 :]
    teile = _PARAM.findall(kopf)
    if not teile:
        return None
    params = {}
    for p in teile[1:]:
        k, _, v = p.partition("=")
        params[k.strip().upper()] = v.strip().strip('"')
    return teile[0].strip().upper(), params, wert


def text(wert: str) -> str:
    """Text-Werte entschlüsseln: \\n, \\, \\; \\\\"""
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), wert).strip()


def zone(name: str | None, standard: ZoneInfo) -> ZoneInfo:
    """TZID → Zeitzone. Unbekannte Namen (z. B. Windows-Namen) fallen auf ``standard`` zurück."""
    if not name:
        return standard
    name = name.strip().strip('"')
    for kandidat in (name, "/".join(name.split("/")[-2:])):
        try:
            return ZoneInfo(kandidat)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            pass
    return standard


_DT = re.compile(r"(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})?(Z)?)?")


def zeitwert(wert: str, params: dict[str, str], tz: ZoneInfo) -> Zeit:
    """``20261202`` → date, ``20261202T163000Z`` → UTC, ``20261202T163000`` → in TZID bzw. ``tz``."""
    m = _DT.fullmatch(wert.strip())
    if not m:
        raise ValueError(f"Zeitangabe unlesbar: {wert[:40]!r}")
    j, mo, t = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None or params.get("VALUE", "").upper() == "DATE":
        return date(j, mo, t)
    dt = datetime(j, mo, t, int(m.group(4)), int(m.group(5)), int(m.group(6) or 0))
    if m.group(7):
        return dt.replace(tzinfo=UTC)
    return dt.replace(tzinfo=zone(params.get("TZID"), tz))


_DAUER = re.compile(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")


def dauer(wert: str) -> timedelta:
    m = _DAUER.fullmatch(wert.strip())
    if not m:
        raise ValueError(f"Dauer unlesbar: {wert[:40]!r}")
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    td = timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)
    return -td if m.group(1) == "-" else td


def schluessel(z: Zeit) -> Zeit:
    """Vergleichswert: Tage bleiben Tage, Zeitpunkte werden nach UTC umgerechnet."""
    return z.astimezone(UTC) if isinstance(z, datetime) else z


# ---------- Ereignisse ----------

@dataclass
class Ereignis:
    uid: str
    titel: str
    beginn: Zeit
    dauer: timedelta  # ganztägig: ganze Tage (mind. 1)
    ort: str = ""
    beschreibung: str = ""
    regel: str | None = None  # RRULE als Text
    ausnahmen: set = field(default_factory=set)  # schluessel() der EXDATEs
    zusatz: list = field(default_factory=list)  # RDATEs
    ersetzt: Zeit | None = None  # RECURRENCE-ID (schluessel)
    abgesagt: bool = False

    @property
    def ganztaegig(self) -> bool:
        return not isinstance(self.beginn, datetime)

    # Für den Zwischenspeicher in der Datenbank (JSON)
    def als_dict(self) -> dict:
        return {
            "uid": self.uid,
            "titel": self.titel,
            "beginn": _z_text(self.beginn),
            "dauer": int(self.dauer.total_seconds()),
            "ort": self.ort,
            "beschreibung": self.beschreibung,
            "regel": self.regel,
            "ausnahmen": [_z_text(z) for z in self.ausnahmen],
            "zusatz": [_z_text(z) for z in self.zusatz],
            "ersetzt": _z_text(self.ersetzt) if self.ersetzt is not None else None,
            "abgesagt": self.abgesagt,
        }

    @classmethod
    def aus_dict(cls, d: dict) -> "Ereignis":
        return cls(
            uid=d["uid"],
            titel=d["titel"],
            beginn=_z_lesen(d["beginn"]),
            dauer=timedelta(seconds=d["dauer"]),
            ort=d.get("ort", ""),
            beschreibung=d.get("beschreibung", ""),
            regel=d.get("regel"),
            ausnahmen={_z_lesen(z) for z in d.get("ausnahmen", [])},
            zusatz=[_z_lesen(z) for z in d.get("zusatz", [])],
            ersetzt=_z_lesen(d["ersetzt"]) if d.get("ersetzt") else None,
            abgesagt=bool(d.get("abgesagt")),
        )


def _z_text(z: Zeit) -> str:
    if not isinstance(z, datetime):
        return z.isoformat()
    name = getattr(z.tzinfo, "key", None) or "UTC"
    return f"{z.replace(tzinfo=None).isoformat()}|{name}"


def _z_lesen(s: str) -> Zeit:
    if "|" not in s:
        return date.fromisoformat(s)
    wert, name = s.split("|", 1)
    tz = UTC if name == "UTC" else ZoneInfo(name)
    return datetime.fromisoformat(wert).replace(tzinfo=tz)


def lesen(inhalt: str, tz: ZoneInfo, ab: date | None = None) -> list[Ereignis]:
    """Liest alle Termine. ``ab``: Einzeltermine, die vor diesem Tag enden, werden weggelassen.

    Kaputte Einträge werden übersprungen, damit ein einzelner Fehler nicht den ganzen Kalender kostet.
    """
    kal_tz = tz
    stapel: list[str] = []
    props: list | None = None
    ergebnis: list[Ereignis] = []
    for zeile in zeilen(inhalt):
        e = eigenschaft(zeile)
        if e is None:
            continue
        name, params, wert = e
        if name == "BEGIN":
            stapel.append(wert.strip().upper())
            if stapel[-2:] == ["VCALENDAR", "VEVENT"] and len(stapel) == 2:
                props = []
            continue
        if name == "END":
            if len(stapel) == 2 and stapel[1] == "VEVENT" and props is not None:
                try:
                    ev = _ereignis(props, kal_tz)
                except (ValueError, KeyError, OverflowError):
                    ev = None
                if ev is not None and (ab is None or _relevant(ev, ab, kal_tz)):
                    ergebnis.append(ev)
                props = None
            if stapel:
                stapel.pop()
            continue
        if len(stapel) == 1 and name == "X-WR-TIMEZONE":
            kal_tz = zone(wert, tz)
        elif props is not None and len(stapel) == 2:
            props.append((name, params, wert))
    return ergebnis


def _ereignis(props: list, tz: ZoneInfo) -> Ereignis | None:
    erst: dict[str, tuple[dict, str]] = {}
    exdates: list[Zeit] = []
    rdates: list[Zeit] = []
    for name, params, wert in props:
        if name == "EXDATE":
            exdates += [zeitwert(w, params, tz) for w in wert.split(",") if w.strip()]
        elif name == "RDATE":
            if params.get("VALUE", "").upper() != "PERIOD":
                rdates += [zeitwert(w, params, tz) for w in wert.split(",") if w.strip()]
        else:
            erst.setdefault(name, (params, wert))
    if "DTSTART" not in erst:
        return None
    beginn = zeitwert(erst["DTSTART"][1], erst["DTSTART"][0], tz)
    ganz = not isinstance(beginn, datetime)

    if "DTEND" in erst:
        ende = zeitwert(erst["DTEND"][1], erst["DTEND"][0], tz)
        if ganz:
            ende_tag = ende.date() if isinstance(ende, datetime) else ende
            d = timedelta(days=max(1, (ende_tag - beginn).days))
        else:
            if not isinstance(ende, datetime):
                ende = datetime.combine(ende, time(), beginn.tzinfo)
            d = max(timedelta(0), ende.astimezone(UTC) - beginn.astimezone(UTC))
    elif "DURATION" in erst:
        d = dauer(erst["DURATION"][1])
        d = timedelta(days=max(1, d.days)) if ganz else max(timedelta(0), d)
    else:
        d = timedelta(days=1) if ganz else timedelta(0)

    titel = text(erst["SUMMARY"][1]) if "SUMMARY" in erst else ""
    uid = erst["UID"][1].strip() if "UID" in erst else f"ohne-uid:{_z_text(beginn)}:{titel}"
    ersetzt = None
    if "RECURRENCE-ID" in erst:
        ersetzt = schluessel(zeitwert(erst["RECURRENCE-ID"][1], erst["RECURRENCE-ID"][0], tz))
    regel = erst["RRULE"][1].strip() if "RRULE" in erst and ersetzt is None else None
    if regel:
        regel_lesen(regel, beginn)  # unlesbare Regel → ValueError → Eintrag überspringen

    return Ereignis(
        uid=uid,
        titel=titel or "(ohne Titel)",
        beginn=beginn,
        dauer=d,
        ort=text(erst["LOCATION"][1]) if "LOCATION" in erst else "",
        beschreibung=text(erst["DESCRIPTION"][1])[:MAX_TEXT] if "DESCRIPTION" in erst else "",
        regel=regel,
        ausnahmen={schluessel(x) for x in exdates},
        zusatz=rdates,
        ersetzt=ersetzt,
        abgesagt="STATUS" in erst and erst["STATUS"][1].strip().upper() == "CANCELLED",
    )


def _lokaler_tag(z: Zeit, tz: ZoneInfo) -> date:
    return z.astimezone(tz).date() if isinstance(z, datetime) else z


def _relevant(ev: Ereignis, ab: date, tz: ZoneInfo) -> bool:
    if ev.regel:
        bis = regel_lesen(ev.regel, ev.beginn).bis
        return bis is None or _lokaler_tag(bis, tz) >= ab - timedelta(days=1) or bool(ev.zusatz)
    if ev.zusatz:
        return True
    ende = _ende(ev, ev.beginn)
    if ev.ersetzt is not None and _lokaler_tag(ev.ersetzt, tz) >= ab:
        return True
    return _lokaler_tag(ende, tz) >= ab


def _ende(ev: Ereignis, beginn: Zeit) -> Zeit:
    if isinstance(beginn, datetime):
        return (beginn.astimezone(UTC) + ev.dauer).astimezone(beginn.tzinfo)
    return beginn + timedelta(days=max(1, ev.dauer.days))


# ---------- Wiederholungsregeln ----------

@dataclass
class Regel:
    freq: str
    intervall: int = 1
    anzahl: int | None = None
    bis: Zeit | None = None
    byday: list[tuple[int | None, int]] = field(default_factory=list)
    bymonthday: list[int] = field(default_factory=list)
    bymonth: list[int] = field(default_factory=list)
    bysetpos: list[int] = field(default_factory=list)
    wkst: int = 0


def regel_lesen(text_: str, beginn: Zeit) -> Regel:
    teile = {}
    for teil in text_.split(";"):
        k, _, v = teil.partition("=")
        if k.strip():
            teile[k.strip().upper()] = v.strip()
    freq = teile.get("FREQ", "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        raise ValueError(f"Wiederholung {freq or '?'} wird nicht unterstützt")
    r = Regel(freq=freq, intervall=max(1, int(teile.get("INTERVAL") or 1)))
    if teile.get("COUNT"):
        r.anzahl = max(0, int(teile["COUNT"]))
    if teile.get("UNTIL"):
        tz = beginn.tzinfo if isinstance(beginn, datetime) else UTC
        r.bis = zeitwert(teile["UNTIL"], {}, tz)
    for t in filter(None, teile.get("BYDAY", "").upper().split(",")):
        m = re.fullmatch(r"([+-]?\d{1,2})?(MO|TU|WE|TH|FR|SA|SU)", t.strip())
        if not m:
            raise ValueError(f"BYDAY unlesbar: {t[:10]!r}")
        r.byday.append((int(m.group(1)) if m.group(1) else None, WOCHENTAGE[m.group(2)]))
    r.bymonthday = [int(x) for x in teile.get("BYMONTHDAY", "").split(",") if x.strip()]
    r.bymonth = [int(x) for x in teile.get("BYMONTH", "").split(",") if x.strip()]
    r.bysetpos = [int(x) for x in teile.get("BYSETPOS", "").split(",") if x.strip()]
    r.wkst = WOCHENTAGE.get(teile.get("WKST", "MO").upper(), 0)
    return r


def _setpos(tage: list[date], pos: list[int]) -> list[date]:
    if not pos:
        return tage
    gewaehlt = {tage[p - 1] if p > 0 else tage[p] for p in pos if 0 < abs(p) <= len(tage) and p != 0}
    return sorted(gewaehlt)


def _monatstage(j: int, m: int, r: Regel, start: date) -> list[date]:
    letzter = calendar.monthrange(j, m)[1]
    kand: set[int] | None = None
    if r.bymonthday:
        kand = {d if d > 0 else letzter + 1 + d for d in r.bymonthday}
        kand = {d for d in kand if 1 <= d <= letzter}
    if r.byday:
        bd: set[int] = set()
        for nr, wt in r.byday:
            passend = [d for d in range(1, letzter + 1) if date(j, m, d).weekday() == wt]
            if nr is None:
                bd.update(passend)
            elif 0 < abs(nr) <= len(passend):
                bd.add(passend[nr - 1] if nr > 0 else passend[nr])
        kand = bd if kand is None else kand & bd
    if kand is None:
        kand = {start.day} if start.day <= letzter else set()
    return [date(j, m, d) for d in sorted(kand)]


def _jahrestage_byday(j: int, r: Regel) -> list[date]:
    """Jährlich mit BYDAY ohne BYMONTH: Ordnungszahlen zählen im ganzen Jahr (z. B. 20MO)."""
    alle = [date(j, 1, 1) + timedelta(days=i) for i in range(366 if calendar.isleap(j) else 365)]
    tage: set[date] = set()
    for nr, wt in r.byday:
        passend = [d for d in alle if d.weekday() == wt]
        if nr is None:
            tage.update(passend)
        elif 0 < abs(nr) <= len(passend):
            tage.add(passend[nr - 1] if nr > 0 else passend[nr])
    return sorted(tage)


def _kandidaten(r: Regel, start: date, ab: date, grenze: date) -> Iterator[date]:
    """Tage, an denen die Regel greift, aufsteigend, bis ``grenze``. Ohne COUNT wird bis kurz vor ``ab`` vorgespult."""
    n = r.intervall
    vorspulen = r.anzahl is None

    if r.freq == "DAILY":
        k = max(0, (ab - start).days // n - 1) if vorspulen else 0
        d = start + timedelta(days=k * n)
        wtage = {wt for _, wt in r.byday}
        while d <= grenze:
            if (
                (not r.bymonth or d.month in r.bymonth)
                and (not wtage or d.weekday() in wtage)
                and (not r.bymonthday or any(d.day == (x if x > 0 else calendar.monthrange(d.year, d.month)[1] + 1 + x) for x in r.bymonthday))
            ):
                yield d
            d += timedelta(days=n)

    elif r.freq == "WEEKLY":
        woche = start - timedelta(days=(start.weekday() - r.wkst) % 7)
        if vorspulen:
            woche += timedelta(weeks=max(0, (ab - woche).days // 7 // n - 1) * n)
        wtage = sorted({wt for _, wt in r.byday}) or [start.weekday()]
        while woche <= grenze:
            tage = sorted(woche + timedelta(days=(wt - r.wkst) % 7) for wt in wtage)
            tage = [d for d in tage if not r.bymonth or d.month in r.bymonth]
            yield from _setpos(tage, r.bysetpos)
            woche += timedelta(weeks=n)

    elif r.freq == "MONTHLY":
        j, m = start.year, start.month
        if vorspulen:
            k = max(0, ((ab.year - j) * 12 + ab.month - m) // n - 1) * n
            j, m = j + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1
        while date(j, m, 1) <= grenze:
            if not r.bymonth or m in r.bymonth:
                yield from _setpos(_monatstage(j, m, r, start), r.bysetpos)
            j, m = j + (m - 1 + n) // 12, (m - 1 + n) % 12 + 1

    else:  # YEARLY
        j = start.year
        if vorspulen:
            j += max(0, (ab.year - j) // n - 1) * n
        while date(j, 1, 1) <= grenze:
            if r.byday and not r.bymonth and not r.bymonthday:
                tage = _jahrestage_byday(j, r)
            else:
                tage = [d for mo in (sorted(r.bymonth) or [start.month]) for d in _monatstage(j, mo, r, start)]
            yield from _setpos(tage, r.bysetpos)
            j += n


def beginne(ev: Ereignis, ab: date, grenze: date) -> Iterator[Zeit]:
    """Alle Beginne einer Serie (in der Zeitzone des Termins) mit Tag ≤ ``grenze``.

    ``ab`` erlaubt, ohne COUNT zum gesuchten Zeitraum vorzuspulen; früher liegende Beginne können
    trotzdem kommen und werden vom Aufrufer aussortiert. Ausnahmen (EXDATE) sind schon entfernt.
    """
    b = ev.beginn
    if not ev.regel:
        alle: list[Zeit] = [b]
    else:
        r = regel_lesen(ev.regel, b)
        start = b if ev.ganztaegig else b.date()

        def machen(d: date) -> Zeit:
            return d if ev.ganztaegig else datetime.combine(d, b.time(), b.tzinfo)

        def vor_ende(z: Zeit) -> bool:
            if r.bis is None:
                return True
            if isinstance(r.bis, datetime):
                zz = z if isinstance(z, datetime) else datetime.combine(z, time(), UTC)
                return zz.astimezone(UTC) <= r.bis.astimezone(UTC)
            return (z.date() if isinstance(z, datetime) else z) <= r.bis

        alle = [b]  # DTSTART ist immer der erste Termin (RFC 5545)
        gezaehlt = 1
        for d in _kandidaten(r, start, ab, grenze):
            if d < start:
                continue
            z = machen(d)
            if schluessel(z) <= schluessel(b):
                continue
            if not vor_ende(z) or (r.anzahl is not None and gezaehlt >= r.anzahl):
                break
            gezaehlt += 1
            alle.append(z)
    for z in ev.zusatz:
        if isinstance(z, datetime) and not ev.ganztaegig:
            alle.append(z.astimezone(b.tzinfo))
        elif not isinstance(z, datetime) and ev.ganztaegig:
            alle.append(z)
    ausnahme_tage = {a for a in ev.ausnahmen if not isinstance(a, datetime)}
    for z in alle:
        if schluessel(z) in ev.ausnahmen:
            continue
        if isinstance(z, datetime) and z.date() in ausnahme_tage:
            continue
        yield z


# ---------- Termine in einem Zeitraum ----------

def _beruehrt(ev: Ereignis, beginn: Zeit, von: date, bis: date, tz: ZoneInfo) -> bool:
    """Liegt der Termin ganz oder teilweise in [von, bis] (Tage in ``tz``, bis einschließlich)?"""
    if not isinstance(beginn, datetime):
        return beginn <= bis and beginn + timedelta(days=max(1, ev.dauer.days)) > von
    s = beginn.astimezone(tz)
    e = (beginn.astimezone(UTC) + ev.dauer).astimezone(tz)
    anfang = datetime.combine(von, time(), tz)
    schluss = datetime.combine(bis + timedelta(days=1), time(), tz)
    return s < schluss and (e > anfang or (e == s and s >= anfang))


def _ausgabe(ev: Ereignis, beginn: Zeit, tz: ZoneInfo, serie: Ereignis) -> dict:
    if isinstance(beginn, datetime):
        s = beginn.astimezone(tz)
        e = (beginn.astimezone(UTC) + ev.dauer).astimezone(tz)
        b_text, e_text = s.strftime("%Y-%m-%dT%H:%M"), e.strftime("%Y-%m-%dT%H:%M")
    else:
        b_text, e_text = beginn.isoformat(), (beginn + timedelta(days=max(1, ev.dauer.days))).isoformat()
    return {
        "uid": ev.uid,
        "titel": ev.titel,
        "ort": ev.ort,
        "beschreibung": ev.beschreibung,
        "ganztaegig": not isinstance(beginn, datetime),
        "beginn": b_text,
        "ende": e_text,  # ganztägig: erster Tag NACH dem Termin
        "serie": bool(serie.regel),
        "serie_jahr": _lokaler_tag(serie.beginn, tz).year,
    }


def termine(ereignisse: list[Ereignis], von: date, bis: date, tz: ZoneInfo) -> list[dict]:
    """Alle Termine, die [von, bis] berühren, mit Serien, Ausnahmen und geänderten Einzelterminen."""
    geaendert: dict[tuple[str, Zeit], Ereignis] = {}
    serien: dict[str, Ereignis] = {}
    for ev in ereignisse:
        if ev.ersetzt is not None:
            geaendert[(ev.uid, ev.ersetzt)] = ev
        else:
            serien.setdefault(ev.uid, ev)
    # Puffer: Termine, die vor ``von`` beginnen und hineinreichen, und Zeitzonen-Unterschiede
    ergebnis = []
    for ev in serien.values():
        if ev.abgesagt:
            continue
        ab = von - timedelta(days=ev.dauer.days + 2)
        for b in beginne(ev, ab, bis + timedelta(days=1)):
            if (ev.uid, schluessel(b)) in geaendert:
                continue
            if _beruehrt(ev, b, von, bis, tz):
                ergebnis.append(_ausgabe(ev, b, tz, ev))
    for (uid, _), ev in geaendert.items():
        if not ev.abgesagt and _beruehrt(ev, ev.beginn, von, bis, tz):
            ergebnis.append(_ausgabe(ev, ev.beginn, tz, serien.get(uid, ev)))
    # Je Tag: ganztägige zuerst, dann nach Uhrzeit
    ergebnis.sort(key=lambda t: (t["beginn"][:10], not t["ganztaegig"], t["beginn"], t["titel"].lower()))
    return ergebnis
