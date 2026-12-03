"""Modul Einkauf: eine gemeinsame Einkaufsliste für alle Geräte.

Routen (unter /api/einkauf/). Jede Änderung antwortet mit der ganzen Liste ``{stand, eintraege}``::

    GET    /liste?stand=…                 Liste; ist ``stand`` noch aktuell: {stand, unveraendert: true}
    POST   /eintraege                     einen oder mehrere Einträge hinzufügen (gleiche Namen werden zusammengelegt)
    PUT    /eintraege/{id}                Name und Menge ändern
    DELETE /eintraege/{id}                von der Liste nehmen
    POST   /eintraege/{id}/wiederherstellen  Entfernen rückgängig machen
    POST   /eintraege/{id}/erledigt       abhaken (liegt im Wagen)
    DELETE /eintraege/{id}/erledigt       Abhaken zurücknehmen
    POST   /aufraeumen                    alle abgehakten entfernen
    GET    /vorschlaege?von=…&bis=…       Zutaten aus dem Wochenplan (Dienst ``einkauf.zutaten`` anderer Module)
    GET    /haeufig                       oft gekaufte Namen, für Vorschläge beim Tippen

„Live“ ohne offene Verbindung: Geräte fragen alle paar Sekunden mit ihrem ``stand`` nach. Der Stand
ändert sich bei jeder Änderung und um Mitternacht (dann fallen die gestern abgehakten Einträge weg).

Dienst, den dieses Modul nutzt: ``einkauf.zutaten(von, bis)`` → ``[{"name", "menge", "quelle"}, …]``.
Dienst, den es anbietet: ``verteilung.beitraege(von, bis)`` (wer war einkaufen).
"""

# Ohne ``from __future__ import annotations``, damit FastAPI die Eingabe-Klassen direkt sieht.
import re
import sqlite3
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from hearth.modul_api import Dienstzugang, anbieten, db, dienste, heute, ich, jetzt

router = APIRouter()

MAX_JE_MAL = 80
# Was meist im Haus ist: aus dem Wochenplan nur auf Wunsch übernehmen
GRUNDVORRAT = {"salz", "pfeffer", "wasser", "öl", "olivenöl", "rapsöl", "sonnenblumenöl", "salz und pfeffer", "salz, pfeffer"}

# ---------- Menge und Name: „2 l Milch“ → („2 l“, „Milch“) ----------

_ZAHL = r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s*[-–]\s*\d+(?:[.,]\d+)?)?|[½¼¾⅓⅔]"
_EINHEIT = (
    r"kg|g|mg|ml|cl|dl|l|Liter|Gramm|EL|TL|Msp\.?|Prisen?|Pck\.?|Päckchen|Dosen?|Becher|Bund|Flaschen?|Packungen?|Netz|"
    r"Stücke?|Stk\.?|Zehen?|Scheiben?|Tassen?|Handvoll|Glas|Gläser|Kopf|Köpfe|Zweige?|Rollen?|Tüten?|Kisten?"
)
_EINTRAG = re.compile(rf"^({_ZAHL})(?:\s*({_EINHEIT})(?=\s))?\s+(\S.*)$", re.IGNORECASE)
_NUR_EINHEIT = re.compile(rf"^(?:{_EINHEIT})$", re.IGNORECASE)
_EINFACHE_MENGE = re.compile(r"^(\d+(?:[.,]\d+)?)(?:\s+(\S.*))?$")


def zerlegen(text: str) -> tuple[str, str]:
    """Trennt „2 l Milch“ in (Menge, Name). Ohne erkennbare Menge ist die Menge leer."""
    text = " ".join(text.split())
    m = _EINTRAG.match(text)
    if not m or (not m.group(2) and _NUR_EINHEIT.match(m.group(3))):
        return "", text
    zahl = re.sub(r"\s+", "", m.group(1))
    return (f"{zahl} {m.group(2)}" if m.group(2) else zahl), m.group(3)


def _zahl_text(x: float) -> str:
    return str(int(x)) if x == int(x) else f"{x:.2f}".rstrip("0").replace(".", ",")


def mengen_addieren(a: str, b: str) -> str:
    """„200 g“ + „300 g“ = „500 g“, „2“ + „1“ = „3“; sonst „1 Dose + 400 g“."""
    if not a:
        return b
    if not b:
        return a
    ma, mb = _EINFACHE_MENGE.match(a), _EINFACHE_MENGE.match(b)
    if ma and mb and (ma.group(2) or "").casefold() == (mb.group(2) or "").casefold():
        summe = float(ma.group(1).replace(",", ".")) + float(mb.group(1).replace(",", "."))
        return f"{_zahl_text(summe)} {ma.group(2)}" if ma.group(2) else _zahl_text(summe)
    return f"{a} + {b}"


def _schluessel(name: str) -> str:
    return " ".join(name.split()).casefold()


def _quellen(a: str, b: str) -> str:
    teile = [q for q in dict.fromkeys([*a.split(", "), *b.split(", ")]) if q]
    text = ", ".join(teile)
    return text if len(text) <= 200 else text[:199] + "…"


# ---------- Eingaben ----------

class EintragEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=120, description="„Milch“ oder mit Menge „2 l Milch“")
    menge: str = Field(default="", max_length=40)
    quelle: str = Field(default="", max_length=200)

    @field_validator("name", "menge", "quelle", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class EintraegeEingabe(BaseModel):
    eintraege: list[EintragEingabe] = Field(min_length=1, max_length=MAX_JE_MAL)


class AendernEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    menge: str = Field(default="", max_length=40)

    @field_validator("name", "menge", mode="before")
    @classmethod
    def _trimmen(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


# ---------- Liste und Stand ----------

def _version(con: sqlite3.Connection) -> int:
    return con.execute("SELECT version FROM einkauf_stand WHERE id = 1").fetchone()["version"]


def _stand(con: sqlite3.Connection) -> str:
    # Der Tag gehört zum Stand: um Mitternacht fallen die abgehakten Einträge von gestern weg
    return f"{_version(con)}-{heute().isoformat()}"


def _geaendert(con: sqlite3.Connection) -> None:
    con.execute("UPDATE einkauf_stand SET version = version + 1 WHERE id = 1")


def _sichtbar_sql() -> str:
    return "entfernt IS NULL AND (erledigt IS NULL OR substr(erledigt, 1, 10) >= ?)"


def _eintrag(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "name": r["name"],
        "menge": r["menge"],
        "quelle": r["quelle"],
        "von": r["von"],
        "angelegt": r["angelegt"],
        "erledigt": r["erledigt"] is not None,
        "erledigt_um": r["erledigt"],
        "erledigt_von": r["erledigt_von"],
    }


def _liste(con: sqlite3.Connection) -> dict:
    zeilen = con.execute(
        f"SELECT * FROM einkauf_eintrag WHERE {_sichtbar_sql()} ORDER BY erledigt IS NOT NULL, erledigt, id",
        (heute().isoformat(),),
    )
    return {"stand": _stand(con), "eintraege": [_eintrag(r) for r in zeilen]}


def _zeile(con: sqlite3.Connection, eid: int) -> sqlite3.Row:
    r = con.execute(f"SELECT * FROM einkauf_eintrag WHERE id = ? AND {_sichtbar_sql()}", (eid, heute().isoformat())).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Diesen Eintrag gibt es nicht mehr auf der Liste.")
    return r


def _offen_nach_name(con: sqlite3.Connection) -> dict[str, sqlite3.Row]:
    zeilen = con.execute("SELECT * FROM einkauf_eintrag WHERE entfernt IS NULL AND erledigt IS NULL ORDER BY id")
    return {_schluessel(r["name"]): r for r in zeilen}


def _zeitpunkt() -> str:
    return jetzt().isoformat(timespec="seconds")


# ---------- Routen ----------

@router.get("/liste")
def liste(stand: str | None = None, con: sqlite3.Connection = Depends(db)) -> dict:
    aktuell = _stand(con)
    if stand == aktuell:
        return {"stand": aktuell, "unveraendert": True}
    return _liste(con)


@router.post("/eintraege", status_code=201)
def hinzufuegen(daten: EintraegeEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    """Fügt Einträge hinzu. Steht ein Name schon offen auf der Liste, werden die Mengen zusammengelegt."""
    offen = _offen_nach_name(con)
    neu = zusammen = 0
    for e in daten.eintraege:
        menge, name = (e.menge, e.name) if e.menge else zerlegen(e.name)
        if not name:
            continue
        vorhanden = offen.get(_schluessel(name))
        if vorhanden is not None:
            menge_neu = mengen_addieren(vorhanden["menge"], menge)[:40] if e.quelle or menge else vorhanden["menge"]
            con.execute(
                "UPDATE einkauf_eintrag SET menge = ?, quelle = ? WHERE id = ?",
                (menge_neu, _quellen(vorhanden["quelle"], e.quelle), vorhanden["id"]),
            )
            zusammen += 1
        else:
            cur = con.execute(
                "INSERT INTO einkauf_eintrag (name, menge, quelle, von, angelegt) VALUES (?, ?, ?, ?, ?)",
                (name[:120], menge[:40], e.quelle, person["id"], _zeitpunkt()),
            )
            neu += 1
            vorhanden = con.execute("SELECT * FROM einkauf_eintrag WHERE id = ?", (cur.lastrowid,)).fetchone()
        offen[_schluessel(name)] = con.execute("SELECT * FROM einkauf_eintrag WHERE id = ?", (vorhanden["id"],)).fetchone()
    _geaendert(con)
    con.commit()
    return _liste(con) | {"neu": neu, "zusammengelegt": zusammen}


@router.put("/eintraege/{eid}")
def aendern(eid: int, daten: AendernEingabe, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _zeile(con, eid)
    con.execute("UPDATE einkauf_eintrag SET name = ?, menge = ? WHERE id = ?", (daten.name, daten.menge, eid))
    _geaendert(con)
    con.commit()
    return _liste(con)


@router.delete("/eintraege/{eid}")
def entfernen(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    _zeile(con, eid)
    con.execute("UPDATE einkauf_eintrag SET entfernt = ? WHERE id = ?", (_zeitpunkt(), eid))
    _geaendert(con)
    con.commit()
    return _liste(con)


@router.post("/eintraege/{eid}/wiederherstellen")
def wiederherstellen(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    r = con.execute("SELECT * FROM einkauf_eintrag WHERE id = ?", (eid,)).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Diesen Eintrag gibt es nicht.")
    con.execute("UPDATE einkauf_eintrag SET entfernt = NULL WHERE id = ?", (eid,))
    _geaendert(con)
    con.commit()
    return _liste(con)


@router.post("/eintraege/{eid}/erledigt")
def abhaken(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    r = _zeile(con, eid)
    if r["erledigt"] is None:
        con.execute("UPDATE einkauf_eintrag SET erledigt = ?, erledigt_von = ? WHERE id = ?", (_zeitpunkt(), person["id"], eid))
        _geaendert(con)
        con.commit()
    return _liste(con)


@router.delete("/eintraege/{eid}/erledigt")
def zuruecknehmen(eid: int, person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    r = _zeile(con, eid)
    if r["erledigt"] is not None:
        con.execute("UPDATE einkauf_eintrag SET erledigt = NULL, erledigt_von = NULL WHERE id = ?", (eid,))
        _geaendert(con)
        con.commit()
    return _liste(con)


@router.post("/aufraeumen")
def aufraeumen(person: dict = Depends(ich), con: sqlite3.Connection = Depends(db)) -> dict:
    con.execute("UPDATE einkauf_eintrag SET entfernt = ? WHERE entfernt IS NULL AND erledigt IS NOT NULL", (_zeitpunkt(),))
    _geaendert(con)
    con.commit()
    return _liste(con)


@router.get("/vorschlaege")
def vorschlaege(
    von: date | None = None, bis: date | None = None, zugang: Dienstzugang = Depends(dienste)
) -> dict:
    """Zutaten aus dem Wochenplan, gleiche Namen zusammengelegt. ``schon_drauf``: steht offen auf der Liste;
    ``vorrat``: meist im Haus (Salz, Öl …), daher nicht vorausgewählt."""
    start = von or heute()
    ende = bis or start + timedelta(days=6)
    if ende < start or (ende - start).days > 41:
        raise HTTPException(status_code=422, detail="Zeitraum ungültig (höchstens 6 Wochen).")
    gesammelt: dict[str, dict] = {}
    for antwort in zugang.alle("einkauf.zutaten", start, ende).values():
        for z in antwort or []:
            name = " ".join(str(z.get("name", "")).split())
            if not name:
                continue
            k = _schluessel(name)
            menge, quelle = str(z.get("menge") or ""), str(z.get("quelle") or "")
            if k in gesammelt:
                g = gesammelt[k]
                g["menge"] = mengen_addieren(g["menge"], menge)
                if quelle and quelle not in g["quellen"]:
                    g["quellen"].append(quelle)
            else:
                gesammelt[k] = {"name": name, "menge": menge, "quellen": [quelle] if quelle else []}
    offen = _offen_nach_name(zugang.con)
    zutaten = [
        g | {"schon_drauf": k in offen, "vorrat": k in GRUNDVORRAT} for k, g in gesammelt.items()
    ]
    return {
        "von": start.isoformat(),
        "bis": ende.isoformat(),
        "anbieter": zugang.gibt_es("einkauf.zutaten"),
        "zutaten": zutaten,
    }


@router.get("/haeufig")
def haeufig(con: sqlite3.Connection = Depends(db)) -> list[str]:
    """Bis zu 60 Namen, die im letzten halben Jahr auf der Liste standen, häufigste zuerst."""
    seit = (heute() - timedelta(days=183)).isoformat()
    zeilen = con.execute(
        "SELECT name FROM einkauf_eintrag WHERE angelegt >= ? ORDER BY id DESC", (seit,)
    ).fetchall()
    zaehler: dict[str, list] = {}
    for r in zeilen:
        k = _schluessel(r["name"])
        if k in zaehler:
            zaehler[k][1] += 1
        else:
            zaehler[k] = [r["name"], 1]  # neueste Schreibweise
    return [n for n, _ in sorted(zaehler.values(), key=lambda x: (-x[1], x[0].casefold()))[:60]]


# ---------- Dienst für andere Module ----------

@anbieten("verteilung.beitraege")
def beitraege(con: sqlite3.Connection, von: date, bis: date) -> list[dict]:
    """Einkäufe = Tage, an denen jemand mindestens einen Eintrag abgehakt hat."""
    zeilen = con.execute(
        "SELECT erledigt_von AS person, COUNT(DISTINCT substr(erledigt, 1, 10)) AS n FROM einkauf_eintrag"
        " WHERE erledigt IS NOT NULL AND substr(erledigt, 1, 10) BETWEEN ? AND ? GROUP BY erledigt_von",
        (von.isoformat(), bis.isoformat()),
    )
    return [{"bereich": "Eingekauft", "icon": "cart", "person": r["person"], "anzahl": r["n"]} for r in zeilen]
