# -*- coding: utf-8 -*-
"""Wayback-Scraper fuer die kleinen Förderwerke (Restluecken).

Nachdem die Live-Quellen ausgeschoepft sind, rekonstruieren wir vergangene
Events ueber archivierte Detailseiten im Internet Archive.

WICHTIG: erst laufen lassen, NACHDEM der Boell-Loop fertig ist. web.archive.org
rate-limitiert hart (CDX 60/min, /web/ ~600/min, 1h-Firewall bei 429). Deshalb
sehr sanft: WORKERS=2, 0.6s Mindestabstand, 60s Pause bei 429, resumable Cache.

Werke + Detailseiten-Muster (via CDX prefix):
  eles      -> eles-studienwerk.de/event/{slug}/           (WordPress)
  boeckler  -> boeckler.de/de/*-2718-{id}.htm / *-2720-{id}.htm
  villigst  -> evstudienwerk.de/.../jahresprogramm/{slug}/ (WordPress)
  cusanus   -> cusanuswerk.de/sonderprogramme/...          (TYPO3-Listenseiten)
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

from scrape_foerderwerke import clean, parse_date_de

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
CDX = "https://web.archive.org/cdx/search/cdx"
WORKERS = 2
MIN_INTERVAL = 0.6
CACHE = str(paths.WAYBACK_SMALL_CACHE)

_lock = threading.Lock()
_next = [0.0]


def wait():
    with _lock:
        d = _next[0] - time.time()
        if d > 0:
            time.sleep(d)
        _next[0] = time.time() + MIN_INTERVAL


def cdx_prefix(url, extra=""):
    """Archivierte Detailseiten zu einem URL-Prefix: [(ts, original), ...]."""
    out = {}
    for attempt in range(4):
        wait()
        try:
            r = requests.get(CDX, params={
                "url": url, "matchType": "prefix", "output": "json",
                "fl": "timestamp,original,statuscode",
                "filter": "statuscode:200", "collapse": "urlkey",
                "limit": "5000"}, timeout=120, headers={"User-Agent": UA})
            if r.status_code == 200:
                for row in r.json()[1:]:
                    ts, orig = row[0], row[1]
                    if orig and (orig not in out or ts < out[orig]):
                        out[orig] = ts
                return out
        except Exception:
            time.sleep(3 * (attempt + 1))
    return out


def wb_get(ts, url):
    wu = "https://web.archive.org/web/%s/%s" % (ts, url)
    for attempt in range(2):
        wait()
        try:
            r = requests.get(wu, timeout=40, headers={"User-Agent": UA})
            if r.status_code == 200:
                return r.text
            if r.status_code in (429, 403, 503):
                time.sleep(60)
        except requests.RequestException:
            time.sleep(3 * (attempt + 1))
    return None


def _meta(soup, prop):
    m = soup.find("meta", property=prop)
    return clean(m["content"]) if m and m.get("content") else ""


def parse_eles(html):
    s = BeautifulSoup(html, "html.parser")
    titel = _meta(s, "og:title")
    beschreibung = _meta(s, "og:description")
    datum = ""
    for t in s.find_all("time", datetime=True):
        datum = t.get("datetime", "")[:10]
        if datum:
            break
    if not datum:
        datum = parse_date_de(clean(s.get_text()[:2000]))
    return titel, beschreibung, datum


def parse_boeckler(html):
    s = BeautifulSoup(html, "html.parser")
    ttag = s.find("title")
    titel = clean(ttag.get_text()).replace(" - Hans-Böckler-Stiftung", "").strip() if ttag else ""
    desc_el = s.select_one(".hbs-rte") or s.select_one("article.hbs-article")
    beschreibung = clean(desc_el.get_text()) if desc_el else ""
    if not beschreibung:
        body = s.find("main") or s.body
        beschreibung = clean(body.get_text()) if body else ""
    datum, datum_ende = "", ""
    m = re.search(r"vom:\s*(\d{2}\.\d{2}\.\d{4})", beschreibung)
    if m:
        datum = "-".join(reversed(m.group(1).split(".")))
    m2 = re.search(r"bis:\s*(\d{2}\.\d{2}\.\d{4})", beschreibung)
    if m2:
        datum_ende = "-".join(reversed(m2.group(1).split(".")))
    return titel, beschreibung, datum, datum_ende


def parse_villigst(html):
    s = BeautifulSoup(html, "html.parser")
    h = s.select_one("h1")
    titel = clean(h.get_text()) if h else ""
    body = s.find("main") or s.body
    beschreibung = clean(body.get_text()) if body else ""
    datum = ""
    for tm in s.find_all("time", datetime=True):
        datum = tm.get("datetime", "")[:10]
        if datum:
            break
    if not datum:
        datum = parse_date_de(beschreibung)
    return titel, beschreibung, datum


def parse_cusanus(html):
    s = BeautifulSoup(html, "html.parser")
    h = s.select_one("h1")
    titel = clean(h.get_text()) if h else ""
    body = s.find("main") or s.body
    beschreibung = clean(body.get_text()) if body else ""
    datum = ""
    for tm in s.find_all("time", datetime=True):
        datum = tm.get("datetime", "")[:10]
        if datum:
            break
    if not datum:
        datum = parse_date_de(beschreibung)
    return titel, beschreibung, datum


def parse_hss(html):
    s = BeautifulSoup(html, "html.parser")
    h = s.select_one("h1")
    titel = clean(h.get_text()) if h else ""
    body = s.find("main") or s.body
    beschreibung = clean(body.get_text()) if body else ""
    datum = ""
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", beschreibung)
    if m:
        datum = "%s-%s-%s" % (m.group(3), m.group(2), m.group(1))
    return titel, beschreibung, datum


WORKS = {
    "eles": ("Ernst-Ludwig-Ehrlich-Studienwerk (ELES)", "eles-studienwerk.de/event/", "eles"),
    "boeckler": ("Hans-Böckler-Stiftung", "boeckler.de/de/", "boeckler"),
    "villigst": ("Evangelisches Studienwerk Villigst", "evstudienwerk.de/foerderung/ideelle-foerderung/jahresprogramm/", "villigst"),
    "cusanus": ("Cusanuswerk", "cusanuswerk.de/sonderprogramme/", "cusanus"),
    "hss": ("Hanns-Seidel-Stiftung", "hss.de/veranstaltungen/", "hss"),
}


def filter_urls(kind, orig_urls):
    if kind == "eles":
        return [u for u in orig_urls if re.search(r"/event/[^/]+/?$", u)]
    if kind == "boeckler":
        return [u for u in orig_urls if re.search(r"-(2718|2720)-\d+\.htm$", u)]
    if kind == "villigst":
        return [u for u in orig_urls if re.search(r"/jahresprogramm/[^/]+/?$", u)]
    if kind == "cusanus":
        return [u for u in orig_urls if "veranstaltung" in u.lower()]
    if kind == "hss":
        return [u for u in orig_urls if re.search(r"/veranstaltungen/[^/]+-\d+/$", u)]
    return orig_urls


def main():
    cache = {}
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}

    for key, (werk, prefix, kind) in WORKS.items():
        arch = cdx_prefix(prefix)
        urls = filter_urls(kind, list(arch.keys()))
        print("==> %s: %d archivierte Detailseiten" % (werk, len(urls)), flush=True)
        todo = [(u, arch[u]) for u in urls if u not in cache]

        def work(u, ts):
            html = wb_get(ts, u)
            if not html:
                return None
            if kind == "eles":
                return parse_eles(html)
            if kind == "boeckler":
                return parse_boeckler(html)
            if kind == "villigst":
                return parse_villigst(html)
            if kind == "hss":
                return parse_hss(html)
            return parse_cusanus(html)

        conn = sqlite3.connect(str(paths.DB))
        done = n_new = 0
        with ThreadPoolExecutor(WORKERS) as ex:
            futs = {ex.submit(work, u, ts): (u, ts) for u, ts in todo}
            for f in as_completed(futs):
                u, ts = futs[f]
                res = f.result()
                done += 1
                if res is None:
                    continue
                if kind == "boeckler":
                    titel, beschreibung, datum, datum_ende = res
                else:
                    titel, beschreibung, datum = res
                    datum_ende = ""
                if not titel:
                    continue
                cache[u] = {"titel": titel, "beschreibung": beschreibung,
                            "datum": datum, "datum_ende": datum_ende}
                conn.execute(
                    "INSERT OR IGNORE INTO events (werk,titel,beschreibung,datum,datum_ende,url,quelle) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (werk, titel, beschreibung, datum, datum_ende, u, "wayback"))
                n_new += 1
                if done % 25 == 0:
                    conn.commit()
                    with open(CACHE, "w", encoding="utf-8") as f:
                        json.dump(cache, f, ensure_ascii=False)
                    print("   %s: %d/%d (neu %d)" % (werk, done, len(todo), n_new), flush=True)
        conn.commit()
        conn.close()
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        print("   %s: fertig, %d neue Events" % (werk, n_new), flush=True)


if __name__ == "__main__":
    main()
