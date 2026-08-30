# -*- coding: utf-8 -*-
"""Konsolidierung: echte Duplikate aus events.db entfernen.

Duplikat = gleiches Werk + gleicher normalisierter Titel + gleiches Datum
+ gleiche (normalisierte) URL. Fuer jede Gruppe bleibt die Zeile mit der
laengsten Beschreibung erhalten; der Rest wird geloescht.

Behebt primitiv doppelt angelegte Zeilen (wiederholtes Scrapen, instabile
API-Pagination, Fuzzy-Matcher). Laesst wiederkehrende Events (gleicher Titel,
verschiedene Daten) und verschiedene Arbeitsgruppen mit gleichem Generik-Titel
in Ruhe.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import re
import sqlite3
import unicodedata


def norm(s):
    if not s:
        return ""
    s = str(s).lower().replace("\u00ad", "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def norm_url(u):
    u = norm(u)
    u = re.sub(r"^https?(:|%3a)?( |%2f)?( |%2f)?", "", u)
    return u


def main():
    conn = sqlite3.connect(str(paths.DB))
    rows = conn.execute(
        "SELECT rowid, werk, titel, beschreibung, datum, url FROM events"
    ).fetchall()

    groups = {}
    for rowid, werk, titel, beschreibung, datum, url in rows:
        key = (werk, norm(titel), datum, norm_url(url))
        groups.setdefault(key, []).append(
            (rowid, len(beschreibung or ""), url or ""))

    to_delete = []
    for key, items in groups.items():
        if len(items) < 2:
            continue
        # Beste Zeile behalten: laengste Beschreibung, bei Gleichstand kleinste rowid
        items.sort(key=lambda x: (-x[1], x[0]))
        keep = items[0][0]
        to_delete.extend(it[0] for it in items[1:])

    for rowid in to_delete:
        conn.execute("DELETE FROM events WHERE rowid = ?", (rowid,))
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    print("Geloeschte Duplikat-Zeilen: %d" % len(to_delete))
    print("Events gesamt danach: %d" % total)


if __name__ == "__main__":
    main()
