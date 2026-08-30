# -*- coding: utf-8 -*-
"""Avicenna-Studienwerk: Events ueber WP-Kategorien (statt Titelfilter) nachziehen.

Die Events liegen als normale WP-Posts in den Kategorien
"Ideelles Förderprogramm" (122) und "Aktionen" (127). Der alte Titelfilter
hat nur 72 von ~200 erwischt. Dieses Skript ersetzt die Avicenna-Events
durch den kategoriebasierten Abzug und schreibt in events.db.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import re
import sqlite3
import time

import requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0"}
API = "https://www.avicenna-studienwerk.de/wp-json/wp/v2/posts"
EVENT_CATS = (122, 127)          # Ideelles Förderprogramm, Aktionen
DIGEST = re.compile(r"rg-aktivit", re.I)  # monatliche Rueckblick-Digests ausschliessen


def clean(s):
    if not s:
        return ""
    return re.sub(r"\s+", " ", s).strip()


def fetch_all():
    posts = {}
    for cat in EVENT_CATS:
        page = 1
        while True:
            try:
                r = requests.get(API, headers=H, timeout=40,
                                 params={"categories": str(cat), "per_page": "100",
                                         "page": str(page),
                                         "_fields": "id,date,title,link,content"})
            except requests.RequestException:
                break
            if r.status_code != 200:
                break
            for e in r.json():
                posts[e["id"]] = e
            if page >= int(r.headers.get("X-WP-TotalPages", 1)):
                break
            page += 1
            time.sleep(0.4)
    return posts


def main():
    posts = fetch_all()
    rows = []
    for pid, e in posts.items():
        titel = clean((e.get("title") or {}).get("rendered"))
        if not titel or DIGEST.search(titel):
            continue
        beschreibung = clean((e.get("content") or {}).get("rendered"))
        datum = (e.get("date") or "")[:10]
        rows.append(dict(titel=titel, beschreibung=beschreibung,
                         datum=datum, url=e.get("link", "")))
    rows.sort(key=lambda x: x["datum"])

    conn = sqlite3.connect(str(paths.DB))
    conn.execute("DELETE FROM events WHERE werk = 'Avicenna-Studienwerk'")
    for r in rows:
        conn.execute(
            "INSERT OR IGNORE INTO events (werk,titel,beschreibung,datum,datum_ende,url,quelle) "
            "VALUES (?,?,?,?,?,?,?)",
            ("Avicenna-Studienwerk", r["titel"], r["beschreibung"],
             r["datum"], "", r["url"], "wp-rest"))
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM events WHERE werk = 'Avicenna-Studienwerk'").fetchone()[0]
    conn.close()
    print("Avicenna: %d Events geschrieben" % n)


if __name__ == "__main__":
    main()
