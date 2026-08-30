# -*- coding: utf-8 -*-
"""Studienstiftung: PDF-Titel per Fuzzy-Match an die Archiv-Events anbinden.

Die PDF-Titel sind oft "Titel. Untertitel" oder "Titel – Untertitel" (mit
En-Dash/Anfuehrungszeichen). Die Archiv-API hat Titel und Untertitel getrennt.
Dieses Skript matcht die verbliebenen PDF-Events (ohne Beschreibung) an die
Archiv-Events und fuellt beschreibung/url/datum.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import json
import re
import sqlite3
import time

import requests

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
WERK = "Studienstiftung des deutschen Volkes"
LIST_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"
CACHE = str(paths.STUSTI_LIVE_CACHE)


def norm(s):
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("\u00ad", "")
    for a, b in [("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss"),
                 ("–", "-"), ("—", "-"), ("‐", "-"), ("‑", "-"),
                 ("„", '"'), ("“", '"'), ("”", '"'), ("‚", "'"), ("‘", "'"), ("’", "'"),
                 ("…", "..."), (" ", " ")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def fmt(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts)) if ts else ""


def main():
    # Archiv-Metadaten laden
    events = {}
    for u in (LIST_URL, ARCHIVE_URL):
        try:
            r = requests.get(u, timeout=60, headers=H)
            for e in r.json():
                if e.get("sdv_uid"):
                    events[e["sdv_uid"]] = e
        except Exception as ex:
            print("! API", u, ex)

    cache = {}
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        cache = {}

    # Index: norm(titel) -> uid ; norm(titel untertitel) -> uid ; prefix
    by_title = {}
    by_combined = {}
    for uid, e in events.items():
        t = e.get("title") or ""
        st = e.get("subtitle") or ""
        by_title.setdefault(norm(t), uid)
        if st:
            by_combined.setdefault(norm(t + " " + st), uid)
            by_combined.setdefault(norm(t + ". " + st), uid)
            by_combined.setdefault(norm(t + " - " + st), uid)

    conn = sqlite3.connect(str(paths.DB))
    cur = conn.cursor()
    pdf_rows = cur.execute(
        "SELECT rowid, titel FROM events WHERE werk = ? AND quelle = 'pdf' "
        "AND (beschreibung IS NULL OR beschreibung = '')", (WERK,)).fetchall()
    print("PDF-Events ohne Beschreibung:", len(pdf_rows), flush=True)

    # Vorab: alle archiv-titel-norms als liste fuer prefix-match
    titles = sorted(by_title.keys(), key=len, reverse=True)

    n = 0
    for rowid, titel in pdf_rows:
        nt = norm(titel)
        uid = by_title.get(nt) or by_combined.get(nt)
        if not uid:
            # prefix-match: pdf-titel beginnt mit archiv-titel (Titel. / Titel: / Titel - ...)
            for at in titles:
                if len(at) <= 6:
                    continue
                if nt == at:
                    uid = by_title[at]
                    break
                if nt.startswith(at) and len(nt) > len(at) and nt[len(at)] in ". :-–—/":
                    uid = by_title[at]
                    break
        if not uid:
            continue
        e = events[uid]
        desc = cache.get(str(uid), e.get("subtitle") or "")
        url = e.get("url") or \
            "https://www.studienstiftung.de/kalender/programmlinien/detail/%s/" % uid
        cur.execute(
            "UPDATE events SET beschreibung = ?, url = ?, datum = ?, datum_ende = ?, quelle = 'kalender' WHERE rowid = ?",
            (desc, url, fmt(e.get("event_start")), fmt(e.get("event_end")), rowid))
        n += 1

    conn.commit()
    conn.close()
    print("gematcht & aktualisiert: %d" % n, flush=True)


if __name__ == "__main__":
    main()
