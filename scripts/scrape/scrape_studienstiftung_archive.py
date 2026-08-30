# -*- coding: utf-8 -*-
"""Studienstiftung: Events aus der Live-API (list + archive) nachladen.

Quellen (kein Wayback nötig, Live-Site):
  /kalender/api/calendar/events/list/     -> kommende Events
  /kalender/api/calendar/events/archive/  -> vergangene Events (2020-2026)
  /kalender/programmlinien/detail/{uid}/  -> Beschreibungstext

Jedes Event wird einzeln geführt: Akademien (parent=0) UND ihre
Arbeitsgruppen (parent=1) sind getrennte Veranstaltungen.

Matcht per normalisiertem Titel an bestehende Studienstiftung-Events,
aktualisiert beschreibung/url/datum, legt unbekannte Events neu an.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import json
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

H = {"User-Agent": "Mozilla/5.0"}
WERK = "Studienstiftung des deutschen Volkes"
WORKERS = 4
MIN_INT = 0.3
CACHE = str(paths.STUSTI_LIVE_CACHE)

LIST_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"

BOILER = re.compile(
    r"Barrierearmut|Barrierefreiheit|Übersicht im|Ich möchte teilnehmen|"
    r"Anmeldeschluss|Teilnahmebedingungen|Anmeldebutton|Arbeitsgruppen bei")

_LOCK = threading.Lock()
_NEXT = [0.0]


def wait():
    with _LOCK:
        d = _NEXT[0] - time.time()
        if d > 0:
            time.sleep(d)
        _NEXT[0] = time.time() + MIN_INT


def get_page(url, timeout=45):
    for _ in range(3):
        wait()
        try:
            r = requests.get(url, timeout=timeout, headers=H)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 403, 503, 504):
                time.sleep(60)
        except requests.exceptions.ConnectionError:
            return None
        except Exception:
            time.sleep(3)
    return None


def norm(s):
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("\u00ad", "")
    for a, b in [("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")]:
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def fmt(ts):
    if not ts:
        return ""
    if ts < 10 ** 8:
        return "%s-01-01" % ts
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def parse_detail(html):
    s = BeautifulSoup(html, "html.parser")
    d = s.find("div", class_="event-detail")
    if not d:
        return ""
    parts = []
    h3 = d.find("h3")
    if h3:
        st = h3.get_text(" ", strip=True)
        if st:
            parts.append(st)
    for p in d.find_all("p"):
        t = p.get_text(" ", strip=True)
        if t and not BOILER.search(t):
            parts.append(t)
    return " ".join(parts)


def fetch_api(url):
    r = get_page(url)
    if not r:
        return []
    try:
        return r.json()
    except Exception:
        return []


def load_cache():
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cache(cache):
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)


def main():
    cache = load_cache()

    # 1) Event-Metadaten aus list + archive sammeln (dedupe per uid)
    events = {}
    for ev in fetch_api(LIST_URL) + fetch_api(ARCHIVE_URL):
        uid = ev.get("sdv_uid")
        if not uid:
            continue
        events[uid] = ev
    print("Events aus API (list+archive): %d" % len(events), flush=True)

    # 2) Detailseiten holen (resumable per uid)
    todo = [ev for ev in events.values() if str(ev["sdv_uid"]) not in cache]
    print("Detailseiten zu holen: %d (Cache %d)" % (len(todo), len(cache)),
          flush=True)

    def work(ev):
        uid = str(ev["sdv_uid"])
        url = ev.get("url") or \
            "https://www.studienstiftung.de/kalender/programmlinien/detail/%s/" % uid
        r = get_page(url)
        desc = parse_detail(r.text) if r else ""
        if not desc:
            desc = ev.get("subtitle") or ""
        return uid, desc

    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(work, ev): ev for ev in todo}
        done = 0
        for f in as_completed(futs):
            uid, desc = f.result()
            cache[uid] = desc
            done += 1
            if done % 50 == 0:
                save_cache(cache)
                print("  %d/%d" % (done, len(todo)), flush=True)
    save_cache(cache)

    # 3) In DB schreiben
    conn = sqlite3.connect(str(paths.DB))
    cur = conn.cursor()
    existing = {norm(t): rowid for rowid, t in cur.execute(
        "SELECT rowid, titel FROM events WHERE werk = ?", (WERK,))}

    n_upd = 0
    n_ins = 0
    for uid, ev in events.items():
        titel = (ev.get("title") or "").strip()
        if not titel:
            continue
        desc = cache.get(str(uid), ev.get("subtitle") or "")
        datum = fmt(ev.get("event_start"))
        ende = fmt(ev.get("event_end"))
        url = ev.get("url") or \
            "https://www.studienstiftung.de/kalender/programmlinien/detail/%s/" % uid
        key = norm(titel)
        if key in existing:
            cur.execute(
                "UPDATE events SET beschreibung = ?, url = ?, datum = ?, datum_ende = ?, quelle = 'kalender' WHERE rowid = ?",
                (desc, url, datum, ende, existing[key]))
            n_upd += 1
        else:
            cur.execute(
                "INSERT OR IGNORE INTO events (werk,titel,beschreibung,datum,datum_ende,url,quelle) VALUES (?,?,?,?,?,?,?)",
                (WERK, titel, desc, datum, ende, url, "kalender"))
            existing[key] = cur.lastrowid
            n_ins += 1

    conn.commit()
    conn.close()
    print("committed: %d ergaenzt, %d neu" % (n_upd, n_ins), flush=True)


if __name__ == "__main__":
    main()
