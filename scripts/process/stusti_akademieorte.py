# -*- coding: utf-8 -*-
"""Studienstiftung: Akademieorte als Nodes.

Baut aus der Live-Kalender-API (list + archive) einen separaten Datensatz,
in dem jeder Veranstaltungsort (Stadt) ein Node ist, mit Eigenschaften
aggregiert ueber die Jahre (Events pro Jahr, Programmlinien, Dauer, ...).

Ausgabe: stusti_akademieorte.csv (eine Zeile pro Ort)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import csv
import time
from collections import Counter, defaultdict

import requests

H = {"User-Agent": "Mozilla/5.0"}
LIST = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"
OUT = paths.GEPHI_AKADEMIEORTE / "stusti_akademieorte.csv"


def fetch(url):
    for _ in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            time.sleep(3)
    return []


def cat_name(ev):
    c = ev.get("category")
    return (c.get("name") or "") if isinstance(c, dict) else ""


def ev_year(ev):
    """Jahr eines Events; toleriert API-Datenfehler (event_start = Jahr statt Timestamp)."""
    es = ev.get("event_start")
    if not es:
        return ""
    if es < 10 ** 8:
        return str(es)
    return time.strftime("%Y", time.gmtime(es))


def main():
    evs = fetch(LIST) + fetch(ARCHIVE)
    seen = {}
    for e in evs:
        if e.get("sdv_uid") and e["sdv_uid"] not in seen:
            seen[e["sdv_uid"]] = e
    evs = list(seen.values())

    # Ort-Key: Stadt (+ Land, falls vorhanden) -> eindeutiger Ort
    orte = defaultdict(list)
    for e in evs:
        stadt = (e.get("city") or "").strip() or "Unbekannt"
        ort = stadt
        orte[ort].append(e)

    years = sorted({ev_year(e) for e in evs if ev_year(e)})

    rows = []
    for ort in sorted(orte, key=lambda o: -len(orte[o])):
        es = orte[ort]
        per_year = Counter(ev_year(e) for e in es if ev_year(e))
        cats = Counter(cat_name(e) for e in es)
        durs = [e.get("duration") for e in es if e.get("duration")]
        land = Counter((e.get("country") or "").strip() for e in es)
        row = {
            "ort": ort,
            "land": land.most_common(1)[0][0] if land else "",
            "events_gesamt": len(es),
        }
        for y in years:
            row["events_" + y] = per_year.get(y, 0)
        row["programmlinien"] = ", ".join(f"{k} ({v})" for k, v in cats.most_common())
        row["n_programmlinien"] = len(cats)
        row["durchschnitt_dauer_tage"] = round(sum(durs) / len(durs), 1) if durs else ""
        if per_year:
            row["erste_veranstaltung"] = min(per_year)
            row["letzte_veranstaltung"] = max(per_year)
        else:
            row["erste_veranstaltung"] = ""
            row["letzte_veranstaltung"] = ""
        row["beispiel_titel"] = " | ".join(
            (e.get("title") or "").strip() for e in es[:3])
        rows.append(row)

    cols = ["ort", "land", "events_gesamt"] + ["events_" + y for y in years] + [
        "programmlinien", "n_programmlinien", "durchschnitt_dauer_tage",
        "erste_veranstaltung", "letzte_veranstaltung", "beispiel_titel"]

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    print("Akademieorte (distinct Orte):", len(rows))
    print("Jahre:", years)
    print("CSV geschrieben: %s" % OUT)


if __name__ == "__main__":
    main()
