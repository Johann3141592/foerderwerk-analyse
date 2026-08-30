# -*- coding: utf-8 -*-
"""Enrichment: Buzzwords, Themen (Stusti-Tags), Disziplin für alle Events.

- Buzzwords: aus Titel + Beschreibung (alle Förderwerke) via buzzwords.py.
- Themen:    Studienstiftung-Tags (ID -> Label), Labels stehen auf den
             Detailseiten (span.btn.primary2). Mapping wird einmal gebaut und
             in data/cache/stusti_tag_map.json gecacht.
- Disziplin: rohes `discipline`-Feld der Stusti-API (meist "Offen für alle",
             d. h. Zielgruppe, keine Fachdisziplin).

Ausgabe: Tabelle `enrichment` in events.db (Spalten: event_rowid, buzzwords,
themen, disziplin) + data/enrichment.csv zum Ansehen.
"""
import csv
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402
import buzzwords  # noqa: E402

H = {"User-Agent": "Mozilla/5.0"}
LIST = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"
WERK = "Studienstiftung des deutschen Volkes"
TAGMAP_CACHE = paths.CACHE_DIR / "stusti_tag_map.json"


def fetch_json(url):
    for _ in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            time.sleep(3)
    return []


def load_events():
    evs = fetch_json(LIST) + fetch_json(ARCHIVE)
    seen = {}
    for e in evs:
        if e.get("sdv_uid") and e["sdv_uid"] not in seen:
            seen[e["sdv_uid"]] = e
    return seen  # sdv_uid -> Event


def detail_labels(uid):
    url = "https://www.studienstiftung.de/kalender/programmlinien/detail/%s/" % uid
    try:
        r = requests.get(url, headers=H, timeout=60)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    s = BeautifulSoup(r.text, "html.parser")
    return [x.get_text(strip=True) for x in s.select("span.btn.primary2")]


def build_tag_map(events):
    tagmap = {}
    if TAGMAP_CACHE.exists():
        try:
            with open(TAGMAP_CACHE, encoding="utf-8") as f:
                tagmap = json.load(f)
        except Exception:
            tagmap = {}

    unique_ids = {str(t) for e in events.values() for t in (e.get("tags") or [])}
    unmapped = unique_ids - set(tagmap)
    if not unmapped:
        print("Tag-Map vollständig (%d Labels)" % len(tagmap))
        return tagmap

    # Events mit möglichst vielen offenen Tags zuerst holen
    ordered = sorted(
        events.values(),
        key=lambda e: -len({str(t) for t in (e.get("tags") or [])} & unmapped))

    fetched = 0
    for e in ordered:
        tags = e.get("tags") or []
        if not (unmapped & {str(t) for t in tags}):
            continue  # nur Seiten holen, die noch offene Tags haben
        labels = detail_labels(e["sdv_uid"])
        if len(labels) == len(tags):
            # DOM-Reihenfolge entspricht der API-tags-Reihenfolge (verifiziert).
            for tid, lab in zip(tags, labels):
                k = str(tid)
                lab = lab.strip()
                if not lab:
                    continue  # leeres Label nicht mappen
                if k in tagmap and tagmap[k] and tagmap[k] != lab:
                    print("  ! Konflikt Tag %s: %r vs %r" % (tid, tagmap[k], lab))
                tagmap[k] = lab
        fetched += 1
        unmapped = unique_ids - set(tagmap)
        if not unmapped or fetched >= 600:
            break
        time.sleep(0.15)

    with open(TAGMAP_CACHE, "w", encoding="utf-8") as f:
        json.dump(tagmap, f, ensure_ascii=False)
    print("Tag-Map: %d/%d IDs (aus %d Detailseiten)"
          % (len(tagmap), len(unique_ids), fetched))
    return tagmap


def main():
    events = load_events()
    print("Stusti Events aus API:", len(events))
    tagmap = build_tag_map(events)

    conn = sqlite3.connect(str(paths.DB))
    conn.execute("CREATE TABLE IF NOT EXISTS enrichment ("
                 "event_rowid INTEGER PRIMARY KEY, buzzwords TEXT, "
                 "themen TEXT, disziplin TEXT)")
    conn.execute("DELETE FROM enrichment")

    rows = conn.execute(
        "SELECT rowid, werk, titel, beschreibung, url FROM events").fetchall()
    print("Events in DB:", len(rows))

    n_themen = 0
    out = []
    for rowid, werk, titel, desc, url in rows:
        text = (titel or "") + " " + (desc or "")
        bws = buzzwords.match_buzzwords(text)
        themen = ""
        disziplin = ""
        if werk == WERK:
            m = re.search(r"detail/(\d+)/", url or "")
            if m:
                uid = int(m.group(1))
                if uid in events:
                    ev = events[uid]
                    labs = [tagmap.get(str(t)) for t in (ev.get("tags") or [])]
                    themen = ", ".join(x for x in labs if x)
                    disziplin = (ev.get("discipline") or "").strip()
                    if themen:
                        n_themen += 1
        conn.execute("INSERT INTO enrichment VALUES (?,?,?,?)",
                     (rowid, ",".join(bws), themen, disziplin))
        out.append((rowid, ",".join(bws), themen, disziplin))

    conn.commit()
    conn.close()

    with open(paths.DATA_DIR / "enrichment.csv", "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["event_rowid", "buzzwords", "themen", "disziplin"])
        w.writerows(out)

    total = len(rows)
    n_bw = sum(1 for _, b, _, _ in out if b)
    print("Buzzwords: %d/%d Events mit >=1 Buzzword" % (n_bw, total))
    print("Themen:    %d Stusti-Events mit >=1 Tag" % n_themen)
    print("Geschrieben: enrichment-Tabelle + data/enrichment.csv")


if __name__ == "__main__":
    main()
