# -*- coding: utf-8 -*-
"""Wayback-Machine-Scraper: vergangene Veranstaltungen rekonstruieren.

Die Live-Websites löschen alte Veranstaltungen. Das Internet Archive hat aber
Snapshots der Event-Listen seit ~2013. Wir laden diese Snapshots (parallel) und
extrahieren Titel + Datum + URL.

Quellen:
  boell   -> calendar.boell.de/de        (Datum im Listing)
  fes     -> fes.de/veranstaltungen      (Tag+Monat im Listing, Jahr = Snapshot)
  rosalux -> rosalux.de/veranstaltungen  (Datum auf Detailseite)

Ausgabe: schreibt in events.db (quelle='wayback') und exportiert events.csv.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import argparse
import csv
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

from scrape_foerderwerke import clean, parse_date_de

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "Chrome/120.0 Safari/537.36")
CDX = "https://web.archive.org/cdx/search/cdx"
WORKERS = 4          # moderate Parallelität (Ban-Risiko gering)
MIN_INTERVAL = 0.35  # Sekunden zwischen Requests (global, über alle Threads)

_throttle_lock = threading.Lock()
_next_ok = [0.0]


def _throttle():
    """Globaler Mindestabstand zwischen Requests (verhindert IP-Ban)."""
    with _throttle_lock:
        wait = _next_ok[0] - time.time()
        if wait > 0:
            time.sleep(wait)
        _next_ok[0] = time.time() + MIN_INTERVAL


def _norm(s):
    s = s.lower()
    for a, b in [("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")]:
        s = s.replace(a, b)
    return s


def cdx_snapshots(url_prefix, from_year=2000, to_year=2026, years=None):
    """Monatlich kollabierte Snapshots (timestamp, original) via CDX API."""
    out = []
    for attempt in range(5):
        try:
            _throttle()
            r = requests.get(CDX, params={
                "url": url_prefix, "output": "json",
                "fl": "timestamp,original,statuscode",
                "filter": "statuscode:200",
                "collapse": "timestamp:6",
                "from": str(from_year), "to": str(to_year),
            }, timeout=90)
            if r.status_code == 200:
                for row in r.json()[1:]:
                    if years is None or row[0][:4] in years:
                        out.append((row[0], row[1]))
                return out
        except Exception as e:
            print("  ! cdx %s (attempt %d): %s" % (url_prefix, attempt + 1, e),
                  flush=True)
        time.sleep(3 * (attempt + 1))
    return out


def wb_get(ts, url):
    """Archivierte Version einer URL als HTML-Text laden (sanft + mit Backoff)."""
    wu = "https://web.archive.org/web/%s/%s" % (ts, url)
    for attempt in range(2):
        _throttle()
        try:
            r = requests.get(wu, timeout=30, headers={"User-Agent": UA})
            if r.status_code == 200:
                return r.text
            if r.status_code in (429, 403, 503):
                time.sleep(12 * (attempt + 1))
        except requests.RequestException:
            pass
        time.sleep(3 * (attempt + 1))
    return None


def parallel_fetch(snaps, base_url, label=""):
    """Snapshots parallel laden -> [(ts, html_or_None), ...] in Reihenfolge."""
    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(wb_get, ts, base_url): ts for ts, _ in snaps}
        done = 0
        for fut in as_completed(futs):
            ts = futs[fut]
            results.append((ts, fut.result()))
            done += 1
            if done % 25 == 0:
                print("  %s: %d/%d snapshots" % (label, done, len(snaps)), flush=True)
    return results


# ----------------------------------------------------------------------
# Böll: Datum + Titel direkt im Listing
# ----------------------------------------------------------------------
_BOELL_PREFIX = ("abgesagt", "fallt aus / wird verschoben", "fallt aus",
                 "wird verschoben", "verschoben", "entfallt", "geandert")


def _strip_status(titel):
    low = _norm(titel)
    for p in _BOELL_PREFIX:
        if low.startswith(p):
            return titel[len(p):].lstrip(" -/:–")
    return titel


def scrape_boell():
    rows, seen = [], set()
    # Nur die Jahre nachladen, die noch Lücken haben (Rest ist schon in der DB).
    snaps = cdx_snapshots("calendar.boell.de/de", from_year=2013, to_year=2025,
                          years={"2013", "2014", "2015", "2016", "2019",
                                 "2022", "2023", "2025"})
    print("boell: %d snapshots (nur Lücken-Jahre)" % len(snaps), flush=True)
    for ts, html in parallel_fetch(snaps, "https://calendar.boell.de/de", "boell"):
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            m = re.search(r"/event/([^/\"?#]+)", a["href"])
            if not m:
                continue
            slug = m.group(1)
            url = "https://calendar.boell.de/de/event/" + slug
            if url in seen:
                continue
            node = a
            container = ""
            for _ in range(5):
                node = node.parent
                if node is None:
                    break
                t = clean(node.get_text(" ", strip=True))
                if re.search(r"\d{1,2}\.\s*[A-Za-zÄÖÜäöüß]+\s*\d{4}", t):
                    container = t
                    break
            datum = parse_date_de(container)
            titel = _strip_status(clean(a.get_text(" ", strip=True)))
            if not datum or len(titel) < 4:
                continue
            seen.add(url)
            rows.append(dict(werk="Heinrich-Böll-Stiftung", titel=titel,
                             beschreibung="", datum=datum, datum_ende="",
                             url=url, quelle="wayback"))
    return rows


# ----------------------------------------------------------------------
# FES: Tag+Monat im Listing, Jahr aus Snapshot
# ----------------------------------------------------------------------
_FES_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "mrz": 3, "apr": 4, "mai": 5,
               "jun": 6, "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11,
               "dez": 12}


def scrape_fes():
    rows, seen = [], set()
    snaps = cdx_snapshots("fes.de/veranstaltungen", from_year=2018, to_year=2024)
    print("fes: %d snapshots" % len(snaps), flush=True)
    for ts, html in parallel_fetch(snaps, "https://www.fes.de/veranstaltungen", "fes"):
        if not html:
            continue
        year = ts[:4]
        soup = BeautifulSoup(html, "html.parser")
        for item in soup.select(".digbib-event-item"):
            day_el = item.select_one(".date-numeric")
            month_el = item.select_one(".month-alpha")
            h3 = item.select_one("h3")
            if not (day_el and month_el and h3):
                continue
            day = clean(day_el.get_text()).strip()
            month = _norm(clean(month_el.get_text())).strip()[:3]
            if not day.isdigit() or month not in _FES_MONTHS:
                continue
            datum = "%s-%02d-%02d" % (year, _FES_MONTHS[month], int(day))
            titel = clean(h3.get_text())
            if not titel:
                continue
            beschreibung = ""
            for p in item.select("p"):
                t = clean(p.get_text())
                if len(t) > 40:
                    beschreibung = t
                    break
            url = ""
            a = item.select_one("a[href*='veranstaltungsdetail']")
            if a and a.get("href"):
                m = re.search(r"event%5D=(\d+)", a["href"])
                if m:
                    url = ("https://www.fes.de/veranstaltungen/"
                           "veranstaltungsdetail?event=" + m.group(1))
            key = _norm(titel) + "|" + datum
            if key in seen:
                continue
            seen.add(key)
            rows.append(dict(werk="Friedrich-Ebert-Stiftung", titel=titel,
                             beschreibung=beschreibung, datum=datum,
                             datum_ende="", url=url, quelle="wayback"))
    return rows


# ----------------------------------------------------------------------
# Rosa-Luxemburg: Titel/ID im Listing, Datum auf Detailseite
# ----------------------------------------------------------------------
def _rosalux_original(href):
    m = re.search(r"https?://www\.rosalux\.de.*", href)
    return m.group(0) if m else None


def scrape_rosalux(existing=None):
    snaps = cdx_snapshots("rosalux.de/veranstaltungen", from_year=2015, to_year=2025)
    print("rosalux: %d snapshots" % len(snaps), flush=True)
    events = {}  # event_id -> (original_url, earliest_ts)
    for ts, html in parallel_fetch(snaps, "https://www.rosalux.de/veranstaltungen", "rosalux-list"):
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            m = re.search(r"/veranstaltung/es_detail/([A-Z0-9]+)/", a["href"])
            if not m:
                continue
            eid = m.group(1)
            orig_url = _rosalux_original(a["href"])
            if not orig_url:
                continue
            if eid not in events:
                events[eid] = (orig_url, ts)
            else:
                events[eid] = (events[eid][0], min(events[eid][1], ts))

    print("rosalux: %d unique event ids" % len(events), flush=True)

    # Verfügbarkeit der Detailseiten per CDX-Prefixabfrage ermitteln (schnell).
    # In Jahres-Chunks, weil die große Prefix-Abfrage sonst abgewiesen wird.
    archived = {}  # original_url -> timestamp
    for year in range(2015, 2026):
        for attempt in range(4):
            try:
                _throttle()
                r = requests.get(CDX, params={
                    "url": "rosalux.de/veranstaltung/es_detail",
                    "matchType": "prefix", "output": "json",
                    "fl": "timestamp,original,statuscode",
                    "filter": "statuscode:200", "collapse": "urlkey",
                    "from": str(year), "to": str(year), "limit": 3000,
                }, timeout=60)
                if r.status_code == 200:
                    for row in r.json()[1:]:
                        ts, orig = row[0], row[1]
                        if orig and (orig not in archived or ts < archived[orig]):
                            archived[orig] = ts
                    break
            except Exception as e:
                print("  ! cdx rosalux detail %d (attempt %d): %s"
                      % (year, attempt + 1, e), flush=True)
            time.sleep(3 * (attempt + 1))
    print("rosalux: %d davon archiviert"
          % sum(1 for u, _ in events.values() if u in archived), flush=True)

    # Detailseiten nur für archivierte URLs laden (bereits gespeicherte überspringen)
    items = []
    for eid, (u, _ts) in events.items():
        if u in archived and (existing is None or u not in existing):
            items.append((eid, u, archived[u]))
    url_by_id = {eid: u for eid, u, _ in items}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(wb_get, ts, u): eid for eid, u, ts in items}
        done = 0
        for fut in as_completed(futs):
            eid = futs[fut]
            html = fut.result()
            done += 1
            if done % 50 == 0:
                print("  rosalux: %d/%d detailseiten" % (done, len(items)), flush=True)
            if not html:
                continue
            soup = BeautifulSoup(html, "html.parser")
            ogt = soup.find("meta", property="og:title")
            titel = clean(ogt["content"]) if ogt and ogt.get("content") else ""
            if titel.endswith("- Rosa-Luxemburg-Stiftung"):
                titel = titel[:-len("- Rosa-Luxemburg-Stiftung")].strip()
            intro = soup.select_one(".intro--event")
            datum = parse_date_de(clean(intro.get_text())) if intro else ""
            if not titel or not datum:
                continue
            desc_el = soup.select_one(".textmedia__text") or soup.select_one(".textmedia--news")
            beschreibung = clean(desc_el.get_text()) if desc_el else ""
            yield dict(werk="Rosa-Luxemburg-Stiftung", titel=titel,
                       beschreibung=beschreibung, datum=datum,
                       datum_ende="", url=url_by_id[eid], quelle="wayback")


SOURCES = {"boell": scrape_boell, "fes": scrape_fes, "rosalux": scrape_rosalux}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", nargs="*", default=list(SOURCES.keys()))
    ap.add_argument("--db", default=str(paths.DB))
    ap.add_argument("--csv", default=str(paths.EVENTS_CSV))
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS events (
        werk TEXT, titel TEXT, beschreibung TEXT,
        datum TEXT, datum_ende TEXT, url TEXT, quelle TEXT)""")
    conn.commit()

    existing = set(r[0] for r in cur.execute(
        "SELECT url FROM events WHERE quelle='wayback' AND url!=''"))

    for name in args.sources:
        fn = SOURCES.get(name)
        if not fn:
            continue
        print("==> wayback: %s" % name, flush=True)
        n_total = 0
        n_new = 0
        gen = fn(existing) if name == "rosalux" else fn()
        for row in gen:
            n_total += 1
            if row["url"] and row["url"] in existing:
                continue
            existing.add(row["url"])
            cur.execute(
                "INSERT OR IGNORE INTO events (werk,titel,beschreibung,datum,datum_ende,url,quelle) "
                "VALUES (?,?,?,?,?,?,?)",
                (row["werk"], row["titel"], row["beschreibung"],
                 row["datum"], row["datum_ende"], row["url"], row["quelle"]))
            n_new += 1
            if n_new % 25 == 0:
                conn.commit()
        conn.commit()
        print("    %d events, %d neu eingefuegt" % (n_total, n_new), flush=True)

    cur.execute("SELECT werk, COUNT(*) FROM events GROUP BY werk ORDER BY 2 DESC")
    print("\n=== Zusammenfassung ===", flush=True)
    for werk, cnt in cur.fetchall():
        print("  %-40s %d" % (werk, cnt), flush=True)

    cur.execute("SELECT werk,titel,beschreibung,datum,datum_ende,url,quelle "
                "FROM events ORDER BY werk")
    with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["werk", "titel", "beschreibung", "datum", "datum_ende",
                    "url", "quelle"])
        w.writerows(cur.fetchall())
    print("CSV geschrieben: %s" % args.csv, flush=True)
    conn.close()


if __name__ == "__main__":
    main()
