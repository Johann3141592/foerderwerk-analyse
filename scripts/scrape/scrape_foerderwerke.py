# -*- coding: utf-8 -*-
"""Scraper: Veranstaltungen der deutschen Begabtenförderungswerke.

Sammelt Titel, Beschreibung und Datum in eine gemeinsame Datenbank.
Quellen: JSON-APIs (Drupal/WP) und server-gerendertes HTML.
Ausgabe: SQLite (events.db) + CSV (events.csv).

Spalten: werk, titel, beschreibung, datum, datum_ende, url, quelle
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import argparse
import csv
import html as ihtml
import json
import re
import sqlite3
import sys
import time
import unicodedata

import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " \
     "Chrome/120.0 Safari/537.36 (Forschungs-Scraper; Kontakt: siehe Impressum)"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9"})

DELAY = 0.4  # Sekunden zwischen Requests


def clean(text):
    """Entfernt HTML/Entities und normalisiert Whitespace -> Fliesstext."""
    if not text:
        return ""
    text = ihtml.unescape(str(text))
    soup = BeautifulSoup(text, "html.parser")
    for s in soup(["script", "style", "noscript"]):
        s.decompose()
    out = soup.get_text(" ", strip=True)
    out = re.sub(r"\s+", " ", out).strip()
    return out


GERMAN_MONTHS = {
    "januar": 1, "februar": 2, "marz": 3, "maerz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8, "september": 9,
    "oktober": 10, "november": 11, "dezember": 12,
}


def parse_date_de(text):
    """Erstes deutsches Datum (Tag Monat Jahr) als ISO YYYY-MM-DD."""
    if not text:
        return ""
    m = re.search(r"(\d{1,2})\.?\s*([A-Za-zÄÖÜäöüß]+)\s*(\d{4})", text)
    if m:
        month = m.group(2).lower()
        month = month.replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")
        if month in GERMAN_MONTHS:
            return "%04d-%02d-%02d" % (int(m.group(3)), GERMAN_MONTHS[month], int(m.group(1)))
    return ""


def normalize_title(t):
    """Vereinheitlicht Titel fuer Matching (Kleinbuchstaben, ohne Satzzeichen)."""
    t = clean(t).lower()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def fetch(url, **kwargs):
    """GET mit Retry und Delay. Gibt Response oder None zurueck."""
    for attempt in range(4):
        try:
            r = SESSION.get(url, timeout=30, **kwargs)
            if r.status_code == 200:
                head = r.text[:800].lower()
                if "javascript required" in head or "enable javascript" in head:
                    time.sleep(3.0 * (attempt + 1))
                    continue
                return r
            if r.status_code in (403, 404, 410):
                return r
        except requests.RequestException as e:
            sys.stderr.write("  ! request error %s: %s\n" % (url, e))
        time.sleep(1.5 * (attempt + 1))
    return None


# ----------------------------------------------------------------------
# API-Quellen
# ----------------------------------------------------------------------

def scrape_freiheit():
    """Friedrich-Naumann-Stiftung fuer die Freiheit (Drupal JSON:API).

    Die Pagination des Servers ist instabil (ueberlappende Fenster),
    daher folgen wir den 'next'-Links und deduplizieren per Node-ID.
    """
    url = "https://www.freiheit.org/jsonapi/node/event"
    params = {"page[limit]": "50", "sort": "-drupal_internal__nid"}
    seen = {}          # nid -> row
    no_growth = 0
    max_iter = 400
    for _ in range(max_iter):
        r = fetch(url, params=params)
        if r is None:
            break
        try:
            d = r.json()
        except ValueError:
            break
        data = d.get("data") or []
        if not data:
            break
        before = len(seen)
        for item in data:
            a = item.get("attributes", {})
            nid = a.get("drupal_internal__nid")
            if nid is None or nid in seen:
                continue
            titel = clean(a.get("field_event_title") or a.get("title"))
            beschreibung = clean(a.get("field_event_description"))
            start = a.get("field_event_start") or a.get("field_event_date") or ""
            end = a.get("field_event_end") or ""
            url_ = (item.get("links", {}) or {}).get("self", {}).get("href", "")
            if not titel:
                continue
            seen[nid] = dict(werk="Friedrich-Naumann-Stiftung",
                             titel=titel, beschreibung=beschreibung,
                             datum=start[:10] if start else "",
                             datum_ende=end[:10] if end else "",
                             url=url_, quelle="jsonapi")
        if len(seen) == before:
            no_growth += 1
        else:
            no_growth = 0
        nxt = (d.get("links") or {}).get("next")
        if not nxt:
            break
        if no_growth >= 8:
            break
        url = nxt.get("href")
        params = None
        time.sleep(DELAY)
    return list(seen.values())


def scrape_eles():
    """Ernst-Ludwig-Ehrlich-Studienwerk (The Events Calendar REST)."""
    base = "https://www.eles-studienwerk.de/wp-json/tribe/events/v1/events"
    rows = []
    page = 1
    total_pages = 1
    while page <= total_pages:
        r = fetch(base, params={"per_page": "100", "page": str(page)})
        if r is None:
            break
        try:
            d = r.json()
        except ValueError:
            break
        total_pages = d.get("total_pages", 1)
        for e in d.get("events") or []:
            titel = clean(e.get("title"))
            beschreibung = clean(e.get("description") or e.get("excerpt"))
            start = e.get("start_date") or ""
            end = e.get("end_date") or ""
            if not titel:
                continue
            rows.append(dict(werk="Ernst-Ludwig-Ehrlich-Studienwerk (ELES)",
                             titel=titel, beschreibung=beschreibung,
                             datum=start[:10], datum_ende=end[:10],
                             url=e.get("url", ""), quelle="tribe-api"))
        page += 1
        time.sleep(DELAY)
    return rows


def scrape_villigst():
    """Evangelisches Studienwerk Villigst (WP REST 'termin' + Jahresprogramm)."""
    base = "https://www.evstudienwerk.de/wp-json/wp/v2/termin"
    items = {}      # post-id -> row
    title2id = {}   # norm_title -> post-id
    page = 1
    total_pages = 1
    while page <= total_pages:
        r = fetch(base, params={"per_page": "100", "page": str(page)})
        if r is None:
            break
        total_pages = int(r.headers.get("X-WP-TotalPages", 1))
        for e in r.json():
            t = e.get("title") or {}
            c = e.get("content") or {}
            titel = clean(t.get("rendered"))
            beschreibung = clean(c.get("rendered"))
            pubdate = (e.get("date") or "")[:10]
            url = e.get("link", "")
            pid = e.get("id")
            if not titel or pid is None:
                continue
            items[pid] = dict(werk="Evangelisches Studienwerk Villigst",
                              titel=titel, beschreibung=beschreibung,
                              datum=pubdate, datum_ende="", url=url,
                              quelle="wp-rest")
            title2id.setdefault(normalize_title(titel), pid)
        page += 1
        time.sleep(DELAY)

    # Datum aus dem Jahresprogramm (server-gerendert) anreichern.
    jp = fetch("https://www.evstudienwerk.de/foerderung/ideelle-foerderung/jahresprogramm/")
    if jp is not None:
        soup = BeautifulSoup(jp.text, "html.parser")
        year = None
        for hdr in soup.select("h1, h2, h3, h4"):
            m = re.search(r"(20\d{2})", clean(hdr.get_text()))
            if m:
                year = m.group(1)
                break
        for row in soup.select("div.row.gx-3"):
            date_el = row.select_one(".item-date")
            title_el = row.select_one(".item-title")
            more_el = row.select_one("a.item-more")
            title = clean(title_el.get_text() if title_el else "")
            key = normalize_title(title)
            if key in title2id and date_el:
                pid = title2id[key]
                day = clean(date_el.get_text()).rstrip(".")
                m = re.match(r"(\d{2})\.(\d{2})$", day)
                if m:
                    items[pid]["datum"] = "%s-%s-%s" % (year or "2026", m.group(2), m.group(1))
                if more_el and more_el.get("href"):
                    items[pid]["url"] = more_el["href"]
    return list(items.values())


# ----------------------------------------------------------------------
# HTML-Quellen
# ----------------------------------------------------------------------

def _html_events_fes():
    """FES: liefert (titel, datum, kurztext, detail_url) von einer Listen-Seite."""
    pass


def scrape_fes():
    """Friedrich-Ebert-Stiftung (TYPO3, HTML). Folge den Pagination-Links."""
    url = "https://www.fes.de/veranstaltungen"
    rows = []
    seen_detail = set()
    max_pages = 60
    for _ in range(max_pages):
        r = fetch(url)
        if r is None or r.status_code != 200:
            break
        soup = BeautifulSoup(r.text, "html.parser")
        found = 0
        for item in soup.select(".digbib-event-item"):
            time_el = item.select_one("time[datetime]")
            title_el = item.select_one("h3")
            link = item.select_one("a[href*='veranstaltungsdetail']")
            if not (title_el and link and time_el):
                continue
            datum = time_el.get("datetime", "")[:10]
            titel = clean(title_el.get_text())
            detail_url = link["href"]
            if detail_url.startswith("/"):
                detail_url = "https://www.fes.de" + detail_url
            if detail_url in seen_detail:
                continue
            seen_detail.add(detail_url)
            found += 1
            beschreibung = ""
            dr = fetch(detail_url)
            if dr is not None:
                dsoup = BeautifulSoup(dr.text, "html.parser")
                dt = dsoup.select_one("time[datetime]")
                if dt:
                    datum = dt.get("datetime", "")[:10]
                paras = dsoup.select(".digbib-event-detail p")
                if paras:
                    beschreibung = clean(" ".join(p.get_text(" ") for p in paras))
                else:
                    main = dsoup.find("main") or dsoup.body
                    if main:
                        for s in main(["script", "style", "nav", "header", "footer"]):
                            s.decompose()
                        beschreibung = clean(main.get_text())
                time.sleep(DELAY)
            if not titel:
                continue
            rows.append(dict(werk="Friedrich-Ebert-Stiftung",
                             titel=titel, beschreibung=beschreibung,
                             datum=datum, datum_ende="", url=detail_url,
                             quelle="html"))
        # naechste Seite
        nxt = None
        for a in soup.find_all("a", href=True):
            if a.get_text(strip=True) == ">":
                nxt = a["href"]
                break
        if not nxt or found == 0:
            break
        if nxt.startswith("/"):
            nxt = "https://www.fes.de" + nxt
        url = nxt
        time.sleep(DELAY)
    return rows


def scrape_boell():
    """Heinrich-Böll-Stiftung (Drupal, HTML).

    Sammelt Event-URLs aus den Landing-Pages UND der paginierten
    Kalender-Frontpage (`/de/calendar/frontpage?page=N,0`), holt dann
    die Detailseiten (og:title/og:description + Datum).
    """
    seen = set()

    def collect_links(url):
        r = fetch(url)
        if r is None or r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "html.parser")
        out = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/event/" not in href:
                continue
            if href.startswith("/"):
                href = "https://calendar.boell.de" + href
            if href not in seen:
                seen.add(href)
                out.append(href)
        return out

    event_urls = []
    for listing in ["https://www.boell.de/de/veranstaltungen",
                    "https://calendar.boell.de/en"]:
        event_urls.extend(collect_links(listing))
        time.sleep(DELAY)

    # Kalender-Frontpage (de) paginiert durchblaettern.
    for page in range(30):
        url = ("https://calendar.boell.de/de/calendar/frontpage"
               if page == 0 else
               "https://calendar.boell.de/de/calendar/frontpage?page=%d,0" % page)
        new = collect_links(url)
        if not new:
            break
        event_urls.extend(new)
        time.sleep(DELAY)

    rows = []
    for href in event_urls:
        titel = ""
        beschreibung = ""
        datum = ""
        datum_ende = ""
        dr = fetch(href)
        if dr is not None:
            dsoup = BeautifulSoup(dr.text, "html.parser")
            ogt = dsoup.find("meta", property="og:title")
            ogd = dsoup.find("meta", property="og:description")
            if ogt and ogt.get("content"):
                titel = clean(ogt["content"])
            if ogd and ogd.get("content"):
                beschreibung = clean(ogd["content"])
            date_els = dsoup.select(".field--date_date")
            if date_els:
                datum = parse_date_de(clean(date_els[0].get_text()))
                if len(date_els) > 1:
                    datum_ende = parse_date_de(clean(date_els[-1].get_text()))
            time.sleep(DELAY)
        if not titel:
            continue
        rows.append(dict(werk="Heinrich-Böll-Stiftung",
                         titel=titel, beschreibung=beschreibung,
                         datum=datum, datum_ende=datum_ende, url=href,
                         quelle="html"))
    return rows


def scrape_rosalux():
    """Rosa-Luxemburg-Stiftung (TYPO3, HTML)."""
    rows = []
    seen = set()
    for listing in ["https://www.rosalux.de/veranstaltungen",
                    "https://www.rosalux.de/veranstaltungen/dokumentationen"]:
        r = fetch(listing)
        if r is None:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/veranstaltung/" not in href:
                continue
            if href.startswith("/"):
                href = "https://www.rosalux.de" + href
            base_href = href.split("?")[0]
            if base_href in seen:
                continue
            seen.add(base_href)
            titel = clean(a.get_text())
            beschreibung = ""
            datum = ""
            dr = fetch(href)
            if dr is not None:
                dsoup = BeautifulSoup(dr.text, "html.parser")
                ogt = dsoup.find("meta", property="og:title")
                if ogt and ogt.get("content"):
                    titel = clean(ogt["content"].replace("- Rosa-Luxemburg-Stiftung", ""))
                desc_el = (dsoup.select_one(".textmedia__text")
                           or dsoup.select_one(".textmedia--news"))
                if desc_el:
                    beschreibung = clean(desc_el.get_text())
                intro = dsoup.select_one(".intro--event")
                if intro:
                    datum = parse_date_de(clean(intro.get_text()))
                time.sleep(DELAY)
            if not titel:
                continue
            rows.append(dict(werk="Rosa-Luxemburg-Stiftung",
                             titel=titel, beschreibung=beschreibung,
                             datum=datum, datum_ende="", url=base_href,
                             quelle="html"))
        time.sleep(DELAY)
    return rows


def scrape_hss():
    """Hanns-Seidel-Stiftung (TYPO3, HTML + Solr-Pagination).

    Die Event-Liste liegt in `.search-result__container--event`-Karten.
    Pagination laeuft ueber `tx_hssevent_pi1[page]=N` (Link "mehr laden").
    """
    rows = []
    seen = set()
    base = "https://www.hss.de/veranstaltungen/"
    page = 1
    max_pages = 60
    while page <= max_pages:
        if page == 1:
            url = base
        else:
            url = base + ("?tx_hssevent_pi1[page]=%d&tx_hssevent_pi1[sort]=date+asc"
                          % page)
        r = fetch(url)
        if r is None or r.status_code != 200:
            break
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".search-result__container--event")
        if not items:
            break
        for item in items:
            link = item.find("a", href=True)
            if not link:
                continue
            href = link["href"]
            if href.startswith("/"):
                href = "https://www.hss.de" + href
            if href in seen:
                continue
            seen.add(href)
            titel = clean(link.get_text())
            if len(titel) < 10:
                continue
            txt = clean(item.get_text())
            datum = datum_ende = ""
            m = re.search(r"(\d{2}\.\d{2}\.\d{4})\s*-\s*(\d{2}\.\d{2}\.\d{4})", txt)
            if m:
                datum = "-".join(reversed(m.group(1).split(".")))
                datum_ende = "-".join(reversed(m.group(2).split(".")))
            else:
                m2 = re.search(r"(\d{2}\.\d{2}\.\d{4})", txt)
                if m2:
                    datum = "-".join(reversed(m2.group(1).split(".")))
            rows.append(dict(werk="Hanns-Seidel-Stiftung",
                             titel=titel, beschreibung=txt,
                             datum=datum, datum_ende=datum_ende,
                             url=href, quelle="html"))
        # Letzte Seite? -> kein "mehr laden"-Link mehr vorhanden.
        nxt = soup.find("a", href=re.compile(r"tx_hssevent_pi1%5Bpage%5D|\btx_hssevent_pi1\[page\]"))
        if not nxt:
            break
        page += 1
        time.sleep(DELAY)
    return rows


def scrape_boeckler():
    """Hans-Böckler-Stiftung (eigenes CMS, HTML)."""
    rows = []
    seen = set()
    r = fetch("https://www.boeckler.de/de/aktuelle-veranstaltungen-2718.htm")
    if r is None:
        return rows
    soup = BeautifulSoup(r.text, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("https://www.boeckler.de"):
            continue
        if "aktuelle-veranstaltungen-2718-" not in href or "sharer" in href:
            continue
        if href in seen:
            continue
        seen.add(href)
        titel = clean(a.get_text())
        beschreibung = ""
        datum = ""
        datum_ende = ""
        dr = fetch(href)
        if dr is not None:
            dsoup = BeautifulSoup(dr.text, "html.parser")
            ttag = dsoup.find("title")
            if ttag:
                titel = clean(ttag.get_text()).replace(" - Hans-Böckler-Stiftung", "").strip()
            desc_el = (dsoup.select_one(".hbs-rte")
                       or dsoup.select_one("article.hbs-article"))
            if desc_el:
                beschreibung = clean(desc_el.get_text())
                m = re.search(r"vom:\s*(\d{2}\.\d{2}\.\d{4})", beschreibung)
                if m:
                    datum = "-".join(reversed(m.group(1).split(".")))
                m2 = re.search(r"bis:\s*(\d{2}\.\d{2}\.\d{4})", beschreibung)
                if m2:
                    datum_ende = "-".join(reversed(m2.group(1).split(".")))
            if not beschreibung:
                body = dsoup.find("main") or dsoup.body
                if body:
                    for s in body(["script", "style", "nav", "header", "footer"]):
                        s.decompose()
                    beschreibung = clean(body.get_text())
            time.sleep(1.2)  # Boeckler blockt bei zu schnellen Requests
        if not titel:
            continue
        rows.append(dict(werk="Hans-Böckler-Stiftung",
                         titel=titel, beschreibung=beschreibung,
                         datum=datum, datum_ende=datum_ende, url=href,
                         quelle="html"))
    return rows


def scrape_cusanuswerk():
    """Cusanuswerk (TYPO3, HTML)."""
    rows = []
    seen = set()
    listings = [
        "https://www.cusanuswerk.de/sonderprogramme/europakolleg/veranstaltungen",
        "https://www.cusanuswerk.de/sonderprogramme/fuehrungskraefte-helfende-berufe/veranstaltungen",
    ]
    for listing in listings:
        r = fetch(listing)
        if r is None:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "veranstaltung" not in href or href.startswith("http") and "cusanuswerk" not in href:
                continue
            if href.startswith("/"):
                href = "https://www.cusanuswerk.de" + href
            if href in seen:
                continue
            seen.add(href)
            titel = clean(a.get_text())
            if not titel or len(titel) < 5:
                continue
            beschreibung = ""
            datum = ""
            dr = fetch(href)
            if dr is not None:
                dsoup = BeautifulSoup(dr.text, "html.parser")
                t = dsoup.select_one("h1")
                if t:
                    titel = clean(t.get_text())
                body = dsoup.find("main") or dsoup.body
                if body:
                    beschreibung = clean(body.get_text())
                for tm in dsoup.find_all("time", datetime=True):
                    datum = tm.get("datetime", "")[:10]
                    break
                time.sleep(DELAY)
            rows.append(dict(werk="Cusanuswerk",
                             titel=titel, beschreibung=beschreibung,
                             datum=datum, datum_ende="", url=href,
                             quelle="html"))
        time.sleep(DELAY)
    return rows


def scrape_avicenna():
    """Avicenna-Studienwerk (WordPress). Events liegen als Posts vor."""
    base = "https://www.avicenna-studienwerk.de/wp-json/wp/v2/posts"
    kw = re.compile(r"veranstalt|event|seminar|workshop|treffen|tagung|kongress|"
                    r"vortrag|lesung|exkursion|symposium|konferenz|jahrestreffen|"
                    r"itikaf|lections|kochevent|malworkshop", re.I)
    rows = []
    page = 1
    total_pages = 1
    while page <= total_pages:
        r = fetch(base, params={"per_page": "100", "page": str(page)})
        if r is None:
            break
        total_pages = int(r.headers.get("X-WP-TotalPages", 1))
        for e in r.json():
            t = e.get("title") or {}
            c = e.get("content") or {}
            titel = clean(t.get("rendered"))
            if not kw.search(titel):
                continue
            beschreibung = clean(c.get("rendered"))
            datum = (e.get("date") or "")[:10]
            rows.append(dict(werk="Avicenna-Studienwerk",
                             titel=titel, beschreibung=beschreibung,
                             datum=datum, datum_ende="", url=e.get("link", ""),
                             quelle="wp-rest"))
        page += 1
        time.sleep(DELAY)
    return rows


STUDIENSTIFTUNG_PDFS = {
    "2025": "https://www.studienstiftung.de/pool/sdv/public/documents/SERVICE/Publikationen/Jahresbericht/Veranstaltungsverzeichnis-2025__verlinkt_Web.pdf",
    "2024": "https://www.studienstiftung.de/pool/sdv/public/documents/SERVICE/Publikationen/Jahresbericht/Veranstaltungsverzeichnis-2024_Studienstiftung.pdf",
    "2023": "https://www.studienstiftung.de/pool/sdv/public/documents/SERVICE/Publikationen/Jahresbericht/studienstiftung_veranstaltungsverzeichnis_2023.pdf",
    "2022": "https://www.studienstiftung.de/pool/sdv/public/documents/SERVICE/Publikationen/Jahresbericht/studienstiftung_veranstaltungsverzeichnis_2022.pdf",
    "2021": "https://www.studienstiftung.de/pool/sdv/public/documents/SERVICE/Publikationen/Jahresbericht/studienstiftung_jahresbericht_2021_korr.pdf",
}

_PDF_NOISE = re.compile(
    r"^(akademien des max|seminare der .*studienstiftung|akademien der .*studienstiftung|"
    r"übersicht|veranstaltungsverzeichnis|studienstiftung des deutschen|"
    r"arbeitsgruppe der studienstiftung|inhalt|impressum|akademieprogramm|"
    r"begegnung|berufsorientierung|einsteigen|fokus wissenschaft|gesellschaft gestalten|"
    r"künste und musik|promovierendenprogramm|stipendiat:innen machen programm|"
    r"sprachkurse|weltweit|wissenschaftliche und internationale kollegs|"
    r"jubiläumsveranstaltungen|weitere veranstaltungen|vertrauensdozentenexkursionen|"
    r"gemeinsam – programme|alumni-veranstaltungen|max weber-programm bayern|"
    r"\d{2}$|\d{2,3}$|teilnehmende)", re.I)


def _extract_pdf_titles(doc):
    """Arbeitsgruppen-/Veranstaltungstitel aus dem Veranstaltungsverzeichnis."""
    titles = []
    current = []

    def flush():
        if current:
            t = " ".join(current).strip()
            t = re.sub(r"\s+", " ", t)
            if 4 <= len(t) <= 250 and not _PDF_NOISE.search(t):
                titles.append(t)
        current.clear()

    for pno in range(doc.page_count):
        d = doc[pno].get_text("dict")
        for block in d["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                txt = " ".join(s["text"] for s in spans).strip()
                if not txt:
                    flush()
                    continue
                is_bold_title = any(
                    s["font"] == "DINNextLTPro-Bold" and 7.0 < s["size"] < 8.0
                    for s in spans)
                if is_bold_title:
                    current.append(txt)
                else:
                    flush()
        flush()
    return titles


def scrape_studienstiftung():
    """Studienstiftung: Titel aus den Veranstaltungsverzeichnis-PDFs (2021-2025)."""
    import fitz
    rows = []
    for year, url in STUDIENSTIFTUNG_PDFS.items():
        try:
            r = SESSION.get(url, timeout=90)
            if r.status_code != 200:
                continue
            doc = fitz.open(stream=r.content, filetype="pdf")
        except Exception as e:
            sys.stderr.write("  ! pdf %s: %s\n" % (year, e))
            continue
        titles = _extract_pdf_titles(doc)
        for t in titles:
            rows.append(dict(werk="Studienstiftung des deutschen Volkes",
                             titel=t, beschreibung="",
                             datum=year + "-01-01", datum_ende="",
                             url=url, quelle="pdf"))
        doc.close()
    return rows


SOURCES = {
    "freiheit": scrape_freiheit,
    "eles": scrape_eles,
    "villigst": scrape_villigst,
    "fes": scrape_fes,
    "boell": scrape_boell,
    "rosalux": scrape_rosalux,
    "hss": scrape_hss,
    "boeckler": scrape_boeckler,
    "cusanuswerk": scrape_cusanuswerk,
    "avicenna": scrape_avicenna,
    "studienstiftung": scrape_studienstiftung,
}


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
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_events_uniq "
                "ON events(werk, url, titel, datum)")
    conn.commit()

    all_rows = []
    for name in args.sources:
        fn = SOURCES.get(name)
        if not fn:
            continue
        print("==> scrape: %s" % name, flush=True)
        rows = fn()
        print("    %d events" % len(rows), flush=True)
        for row in rows:
            cur.execute(
                "INSERT OR IGNORE INTO events (werk,titel,beschreibung,datum,datum_ende,url,quelle) "
                "VALUES (?,?,?,?,?,?,?)",
                (row["werk"], row["titel"], row["beschreibung"],
                 row["datum"], row["datum_ende"], row["url"], row["quelle"]))
        conn.commit()
        all_rows.extend(rows)

    cur.execute("SELECT werk, COUNT(*) FROM events GROUP BY werk ORDER BY COUNT(*) DESC")
    print("\n=== Zusammenfassung ===", flush=True)
    for werk, cnt in cur.fetchall():
        print("  %-45s %d" % (werk, cnt), flush=True)
    print("  %-45s %d" % ("TOTAL", sum(r[1] for r in cur.execute("SELECT 1, COUNT(*) FROM events"))))

    # CSV aus der GESAMTEN DB exportieren (nicht nur aus diesem Lauf).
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
