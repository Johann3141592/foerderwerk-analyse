# -*- coding: utf-8 -*-
"""Heinrich-Böll-Stiftung: Beschreibungen für Wayback-Events nachladen.

Die Wayback-Listings liefern nur Titel+Datum. Die Beschreibungstexte stehen in
der og:description-Meta der archivierten Detailseiten. Dieses Skript holt die
Detailseiten der bereits gespeicherten Böll-Wayback-Events nach und füllt
`beschreibung` in events.db.

Resumable: JSON-Cache pro URL (nur erfolgreiche Fetches werden gespeichert).
"""
import json
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}
CDX = "https://web.archive.org/cdx/search/cdx"
WORKERS = 2
MIN_INTERVAL = 2.0
CACHE = str(paths.BOELL_DESC_CACHE)
WERK = "Heinrich-Böll-Stiftung"

_lock = threading.Lock()
_next = [0.0]


def wait():
    with _lock:
        d = _next[0] - time.time()
        if d > 0:
            time.sleep(d)
        _next[0] = time.time() + MIN_INTERVAL


class ArchiveDown(Exception):
    """archive.org liefert 'Temporarily Offline' - Dienst gerade down."""


def wb_get(ts, url):
    wu = "https://web.archive.org/web/%s/%s" % (ts, url)
    for attempt in range(3):
        wait()
        try:
            r = requests.get(wu, timeout=40, headers=H)
            if r.status_code == 200:
                return r.text
            if r.status_code == 503 and "Temporarily Offline" in r.text:
                raise ArchiveDown()
            if r.status_code in (429, 403, 503):
                ra = r.headers.get("Retry-After", "")
                if ra.isdigit():
                    time.sleep(min(int(ra), 300))
                else:
                    time.sleep(min(30 * (2 ** attempt), 300))
            else:
                return None
        except ArchiveDown:
            raise
        except Exception:
            time.sleep(3 * (attempt + 1))
    return None


def clean(s):
    if not s:
        return ""
    return re.sub(r"\s+", " ", s).strip()


def parse_detail(html):
    s = BeautifulSoup(html, "html.parser")
    ogd = s.find("meta", property="og:description")
    ogt = s.find("meta", property="og:title")
    beschreibung = clean(ogd["content"]) if ogd and ogd.get("content") else ""
    titel = clean(ogt["content"]) if ogt and ogt.get("content") else ""
    if not beschreibung:
        # Fallback: erster laengerer Absatz im Body
        for p in s.select(".field--name-body p, .field--name-field-description p"):
            t = clean(p.get_text())
            if len(t) > 60:
                beschreibung = t
                break
    return titel, beschreibung


def cdx_event_map():
    out = {}
    r = None
    for a in range(4):
        wait()
        try:
            r = requests.get(CDX, params={
                "url": "calendar.boell.de/de/event/",
                "matchType": "prefix", "output": "json",
                "fl": "timestamp,original,statuscode",
                "filter": "statuscode:200", "collapse": "urlkey",
                "limit": "15000"}, timeout=120, headers=H)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(3 * (a + 1))
    if not r or r.status_code != 200:
        return out
    for row in r.json()[1:]:
        ts, orig = row[0], row[1]
        m = re.search(r"/event/([^/?]+)", orig)
        if not m:
            continue
        slug = m.group(1)
        if slug not in out or ts < out[slug][0]:
            out[slug] = (ts, orig)
    return out


def main():
    cache = {}
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}

    conn = sqlite3.connect(str(paths.DB))
    rows = conn.execute(
        "SELECT rowid, url, beschreibung FROM events WHERE werk = ? AND quelle = 'wayback'",
        (WERK,)).fetchall()

    arch = cdx_event_map()
    print("archivierte Böll-Detailseiten:", len(arch), flush=True)

    jobs = []
    for rowid, url, beschreibung in rows:
        m = re.search(r"/event/([^/?]+)/?$", url or "")
        if not m:
            continue
        slug = m.group(1)
        if slug not in arch:
            continue
        if slug in cache and cache[slug].get("beschreibung"):
            continue  # bereits geholt -> ueberspringen
        ts, orig = arch[slug]
        jobs.append((rowid, slug, ts, orig))

    print("zu holen: %d (Cache %d)" % (len(jobs), len(cache)), flush=True)

    if jobs:
        # Pre-flight: pruefe, ob archive.org gerade 'Temporarily Offline' liefert,
        # statt alle Jobs vergeblich zu versuchen.
        try:
            wb_get(jobs[0][2], jobs[0][3])
        except ArchiveDown:
            print("archive.org: 'Temporarily Offline' - Versuch abgebrochen.", flush=True)
            conn.close()
            return

    def work(job):
        rowid, slug, ts, orig = job
        html = wb_get(ts, orig)
        if not html:
            return None
        titel, beschreibung = parse_detail(html)
        if not beschreibung:
            return None
        return (rowid, slug, titel, beschreibung)

    done = 0
    n_upd = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(work, j): j for j in jobs}
        for f in as_completed(futs):
            res = f.result()
            if res:
                rowid, slug, titel, beschreibung = res
                cache[slug] = {"titel": titel, "beschreibung": beschreibung}
                conn.execute("UPDATE events SET beschreibung = ? WHERE rowid = ?",
                             (beschreibung, rowid))
                if titel:
                    conn.execute("UPDATE events SET titel = ? WHERE rowid = ?",
                                 (titel, rowid))
                n_upd += 1
            done += 1
            if done % 25 == 0:
                conn.commit()
                with open(CACHE, "w", encoding="utf-8") as f:
                    json.dump(cache, f, ensure_ascii=False)
                print("  %d/%d (upd %d)" % (done, len(jobs), n_upd), flush=True)

    conn.commit()
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    conn.close()
    print("fertig: %d Beschreibungen ergaenzt" % n_upd, flush=True)


if __name__ == "__main__":
    main()
