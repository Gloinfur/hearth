"""Modul Verteilung: wer hat in letzter Zeit wie viel übernommen (Jan, Julia).

Eigene Tabellen braucht das Modul nicht. Es fragt die anderen Module über den Dienst
``verteilung.beitraege(von, bis)``; jedes liefert ``[{"bereich", "icon", "person", "anzahl", "uebernommen"?}]``
(siehe modules/README.md). Ein neues Modul zählt mit, sobald es den Dienst anbietet.

Routen (unter /api/verteilung/)::

    GET /uebersicht?tage=30     Zahlen je Person und Bereich der letzten ``tage`` Tage (bis heute)

Bewusst einfach gezählt: jedes Abhaken zählt eins, egal ob Bad putzen oder Blumen gießen. Die Seite
zeigt deshalb auch die Bereiche einzeln. Es geht ums Bauchgefühl, nicht um Punkte.
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, Query

from hearth.modul_api import Dienstzugang, dienste, heute, personen

router = APIRouter()

AUSGEGLICHEN_BIS = 0.6  # größerer Anteil bis 60 % gilt als ausgeglichen
DEUTLICH_AB = 0.7
WENIG_UNTER = 6  # darunter ist es zu wenig für eine Aussage


def einschaetzung(gesamt: dict[str, int]) -> dict:
    """Ein Satz fürs Bauchgefühl: leer, wenig, ausgeglichen, mehr oder deutlich (mit Person)."""
    summe = sum(gesamt.values())
    if summe == 0:
        return {"art": "leer", "person": None, "anteil": None}
    pid, n = max(gesamt.items(), key=lambda x: (x[1], x[0]))
    anteil = round(n / summe, 3)
    if summe < WENIG_UNTER:
        return {"art": "wenig", "person": None, "anteil": anteil}
    if anteil <= AUSGEGLICHEN_BIS:
        return {"art": "ausgeglichen", "person": None, "anteil": anteil}
    return {"art": "deutlich" if anteil >= DEUTLICH_AB else "mehr", "person": pid, "anteil": anteil}


@router.get("/uebersicht")
def uebersicht(
    tage: int = Query(default=30, ge=1, le=365),
    zugang: Dienstzugang = Depends(dienste),
) -> dict:
    bis = heute()
    von = bis - timedelta(days=tage - 1)
    leute = personen(zugang.con)
    ids = [p["id"] for p in leute]

    bereiche: dict[str, dict] = {}
    for modul_id, antwort in zugang.alle("verteilung.beitraege", von, bis).items():
        for b in antwort or []:
            pid = b.get("person")
            if pid not in ids:
                continue  # z. B. ein Profil, das es nicht mehr gibt
            name = str(b.get("bereich") or modul_id)
            eintrag = bereiche.setdefault(
                name,
                {"bereich": name, "icon": str(b.get("icon") or "dots"), "modul": modul_id, "je": dict.fromkeys(ids, 0), "uebernommen": dict.fromkeys(ids, 0)},
            )
            eintrag["je"][pid] += int(b.get("anzahl") or 0)
            eintrag["uebernommen"][pid] += int(b.get("uebernommen") or 0)

    liste = sorted((b for b in bereiche.values() if sum(b["je"].values())), key=lambda b: (-sum(b["je"].values()), b["bereich"]))
    gesamt = {pid: sum(b["je"][pid] for b in liste) for pid in ids}
    uebernommen = {pid: sum(b["uebernommen"][pid] for b in liste) for pid in ids}
    return {
        "von": von.isoformat(),
        "bis": bis.isoformat(),
        "tage": tage,
        "personen": leute,
        "gesamt": gesamt,
        "uebernommen": uebernommen,
        "bereiche": liste,
        "einschaetzung": einschaetzung(gesamt),
    }
