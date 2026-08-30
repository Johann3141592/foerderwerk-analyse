# -*- coding: utf-8 -*-
"""Studienstiftung: Beschreibungstexte aus dem öffentlichen Kalender nachladen.

- live:    /kalender/api/calendar/events/list/ -> Detailseiten (2026)
- wayback: archivierte Detailseiten 2021-2025

Matcht per (normalisiertem) Titel an bestehende Studienstiftung-Events,
füllt `beschreibung`/`url`, legt unbekannte Events (z.B. 2026) neu an.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

H = {"User-Agent": "Mozilla/5.0"}
WERK = "Studienstiftung des deutschen Volkes"
WORKERS = 2
MIN_INT = 0.6

BOILER = re.compile(
    r"Barrierearmut|Barrierefreiheit|Übersicht im|Ich möchte teilnehmen|"
    r"Anmeldeschluss|Teilnahmebedingungen|Anmeldebutton")

_TLOCK = threading.Lock()
_NEXT_OK = [0.0]


def wait():
    with _TLOCK:
        d = _NEXT_OK[0] - time.time()
        if d > 0:
            time.sleep(d)
        _NEXT_OK[0] = time.time() + MIN_INT


def get_page(url, tries=3, timeout=45):
    for a in range(tries):
        wait()
        try:
            r = requests.get(url, timeout=timeout, headers=H)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 403, 503, 504):
                time.sleep(60)
            else:
                return None
        except requests.exceptions.ConnectionError:
            return None  # Host verweigert/blockiert -> kein sinnvoller Retry
        except Exception:
            time.sleep(2 * (a + 1))
    return None


def norm(s):
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("\u00ad", "")
    for a, b in [("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def parse_detail(html):
    s = BeautifulSoup(html, "html.parser")
    d = s.find("div", class_="event-detail")
    if not d:
        return None
    h2 = d.find("h2")
    title = h2.get_text(" ", strip=True) if h2 else None
    if not title:
        return None
    parts = []
    h3 = d.find("h3")
    if h3:
        st = h3.get_text(" ", strip=True)
        if st and st != title:
            parts.append(st)
    for p in d.find_all("p"):
        t = p.get_text(" ", strip=True)
        if t and not BOILER.search(t):
            parts.append(t)
    return {"title": title, "beschreibung": " ".join(parts)}


def fetch_detail(url):
    r = get_page(url)
    if not r:
        return None
    return parse_detail(r.text)


def scrape_live():
    r = get_page("https://www.studienstiftung.de/kalender/api/calendar/events/list/")
    if not r:
        return {}
    try:
        data = r.json()
    except Exception:
        return {}
    jobs = [(e, e.get("url")) for e in data if e.get("url") and e.get("title")]
    out = {}
    done = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fetch_detail, u): e for e, u in jobs}
        for f in as_completed(futs):
            e = futs[f]
            done += 1
            p = f.result()
            if not p:
                continue
            p["title"] = e["title"]
            p["url"] = e["url"]
            es = e.get("event_start")
            if es:
                p["datum"] = time.strftime("%Y-%m-%d", time.gmtime(es))
            ee = e.get("event_end")
            if ee:
                p["datum_ende"] = time.strftime("%Y-%m-%d", time.gmtime(ee))
            p["quelle"] = "kalender"
            out[norm(p["title"])] = p
    return out


def _title_map(cache):
    wb = {}
    for o, p in cache.items():
        key = norm(p.get("title", ""))
        if key and (key not in wb or
                    len(p["beschreibung"]) > len(wb[key]["beschreibung"])):
            wb[key] = p
    return wb


def scrape_wayback_resumable():
    """Wayback mit inkrementellem JSON-Cache (per URL)."""
    import json as _json
    cache = {}
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            cache = _json.load(f)
    except Exception:
        cache = {}

    params = {
        "url": "studienstiftung.de/kalender/programmlinien/detail/",
        "output": "json", "fl": "timestamp,original,statuscode",
        "collapse": "urlkey", "matchType": "prefix", "limit": "10000",
    }
    r = None
    for a in range(3):
        wait()
        try:
            r = requests.get("https://web.archive.org/cdx/search/cdx",
                             params=params, timeout=90, headers=H)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(3 * (a + 1))
    if not r or r.status_code != 200:
        return _title_map(cache)
    try:
        rows = r.json()[1:]
    except Exception:
        return _title_map(cache)

    jobs = []
    for ts, orig, _ in rows:
        o = orig if orig.endswith("/") else orig + "/"
        if o in cache:
            continue
        m = re.search(r"detail/(\d+)/", o)
        if m and m.group(1).endswith("00"):
            continue  # nur Arbeitsgruppen (Kinder), Eltern überspringen
        jobs.append((o, "https://web.archive.org/web/%s/%s" % (ts, o)))

    print("  wayback: %d Seiten zu holen (Cache %d)" % (len(jobs), len(cache)),
          flush=True)

    def work(job):
        o, wb = job
        rp = get_page(wb, timeout=30)
        if not rp:
            return None
        p = parse_detail(rp.text)
        if not p:
            return None
        p["url"] = o
        p["quelle"] = "kalender-wayback"
        return (o, p)

    lock = threading.Lock()
    done = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(work, j): j for j in jobs}
        for f in as_completed(futs):
            res = f.result()
            if res:
                o, p = res
                with lock:
                    cache[o] = p
                    with open(CACHE, "w", encoding="utf-8") as cf:
                        _json.dump(cache, cf, ensure_ascii=False)
            done += 1
            if done % 20 == 0:
                print("  wayback: %d/%d (unique %d)" %
                      (done, len(jobs), len(cache)), flush=True)

    return _title_map(cache)


def commit(desc_map):
    conn = sqlite3.connect(str(paths.DB))
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT rowid, titel FROM events WHERE werk = ?", (WERK,)).fetchall()
    existing = {norm(t) for _, t in rows}

    n_upd = 0
    for rowid, titel in rows:
        v = desc_map.get(norm(titel))
        if not v:
            continue
        cur.execute("UPDATE events SET beschreibung = ?, url = ? WHERE rowid = ?",
                    (v["beschreibung"], v["url"], rowid))
        n_upd += 1

    n_ins = 0
    for k, v in desc_map.items():
        if k in existing:
            continue
        cur.execute(
            "INSERT OR IGNORE INTO events (werk, titel, beschreibung, datum, datum_ende, url, quelle) "
            "VALUES (?,?,?,?,?,?,?)",
            (WERK, v["title"], v["beschreibung"],
             v.get("datum", ""), v.get("datum_ende", ""), v["url"], v["quelle"]))
        n_ins += 1

    conn.commit()
    conn.close()
    return n_upd, n_ins


CACHE = str(paths.STUSTI_WAYBACK_CACHE)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"

    if mode in ("live", "all"):
        print("==> live ...", flush=True)
        live = scrape_live()
        print("  live unique:", len(live), flush=True)
        n_upd, n_ins = commit(live)
        print("  live committed: %d ergänzt, %d neu" % (n_upd, n_ins), flush=True)

    if mode in ("wayback", "all"):
        print("==> wayback ...", flush=True)
        wb = scrape_wayback_resumable()
        print("  wayback unique:", len(wb), flush=True)
        n_upd, n_ins = commit(wb)
        print("  wayback committed: %d ergänzt, %d neu" % (n_upd, n_ins), flush=True)


if __name__ == "__main__":
    main()
