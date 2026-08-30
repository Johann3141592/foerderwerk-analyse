# -*- coding: utf-8 -*-
"""Studienstiftung: Gephi-Netzwerke bauen.

Erzeugt vier CSVs (UTF-8, direkt in Gephi importierbar):

  1) Hauptnetz (alle Stusti-Events):
     stusti_netz_nodes.csv   -> Orte (Stadt) + Programmlinien
     stusti_netz_edges.csv   -> Ort<->Programmlinie (bipartit, gewichtet)
                                + Ort<->Ort (Ko-Occurrence ueber geteilte
                                Programmlinien)

  2) SmP ("Stipendiaten machen Programm", Kategorie 'SmP/gemeinsam') separat:
     stusti_smp_nodes.csv    -> Orte + SmP-Events
     stusti_smp_edges.csv    -> Ort->SmP-Event (findet statt in)
                                + Ort<->Ort (Ko-Occurrence ueber gemeinsame
                                Jahre)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402

import csv
import time
from collections import Counter, defaultdict

import requests

H = {"User-Agent": "Mozilla/5.0"}
LIST = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"


def fetch(url):
    for _ in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            time.sleep(3)
    return []


def catname(ev):
    c = ev.get("category")
    return (c.get("name") or "") if isinstance(c, dict) else ""


def ev_year(ev):
    es = ev.get("event_start")
    if not es:
        return ""
    if es < 10 ** 8:
        return str(es)
    return time.strftime("%Y", time.gmtime(es))


def ev_date(ev):
    es = ev.get("event_start")
    if not es:
        return ""
    if es < 10 ** 8:
        return "%s-01-01" % es
    return time.strftime("%Y-%m-%d", time.gmtime(es))


def load_events():
    evs = fetch(LIST) + fetch(ARCHIVE)
    seen = {}
    for e in evs:
        if e.get("sdv_uid") and e["sdv_uid"] not in seen:
            seen[e["sdv_uid"]] = e
    return list(seen.values())


def ort_of(ev):
    return (ev.get("city") or "").strip() or "Unbekannt"


def write_csv(outdir, path, fieldnames, rows):
    with open(outdir / path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print("  -> %s (%d Zeilen)" % (path, len(rows)))


def build_main(evs):
    orte = defaultdict(list)
    for e in evs:
        orte[ort_of(e)].append(e)

    # --- Nodes ---
    node_rows = []
    years = sorted({ev_year(e) for e in evs if ev_year(e)})

    for ort, es in sorted(orte.items()):
        per_year = Counter(ev_year(e) for e in es if ev_year(e))
        pls = Counter(catname(e) or "Ohne Kategorie" for e in es)
        node_rows.append({
            "Id": "ort|" + ort, "Label": ort, "type": "ort",
            "n_events": len(es), "n_programmlinien": len(pls),
            "erste_veranstaltung": min(per_year) if per_year else "",
            "letzte_veranstaltung": max(per_year) if per_year else "",
        })

    pl_counts = Counter(catname(e) or "Ohne Kategorie" for e in evs)
    pl_orte = defaultdict(set)
    for e in evs:
        pl_orte[catname(e) or "Ohne Kategorie"].add(ort_of(e))
    for pl in sorted(pl_counts):
        node_rows.append({
            "Id": "pl|" + pl, "Label": pl, "type": "programmlinie",
            "n_events": pl_counts[pl], "n_programmlinien": "",
            "erste_veranstaltung": "", "letzte_veranstaltung": "",
            "n_orte": len(pl_orte[pl]),
        })

    node_fields = ["Id", "Label", "type", "n_events", "n_programmlinien",
                   "erste_veranstaltung", "letzte_veranstaltung", "n_orte"]
    write_csv(paths.GEPHI_AKADEMIEORTE, "stusti_netz_nodes.csv", node_fields, node_rows)

    # --- Edges ---
    edge_rows = []
    # (a) Ort <-> Programmlinie (bipartit)
    for ort, es in orte.items():
        pls = Counter(catname(e) or "Ohne Kategorie" for e in es)
        for pl, cnt in pls.items():
            edge_rows.append({
                "Source": "ort|" + ort, "Target": "pl|" + pl,
                "Type": "Undirected", "Weight": cnt,
                "edge_type": "bietet_an", "jahr": ""})

    # (b) Ort <-> Ort: gemeinsame Programmlinien
    ort_pls = {o: {catname(e) or "Ohne Kategorie" for e in es}
               for o, es in orte.items()}
    seen_pairs = set()
    for a in orte:
        for b in orte:
            if a >= b:
                continue
            shared = ort_pls[a] & ort_pls[b]
            if not shared:
                continue
            key = tuple(sorted([a, b]))
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            edge_rows.append({
                "Source": "ort|" + a, "Target": "ort|" + b,
                "Type": "Undirected", "Weight": len(shared),
                "edge_type": "ko_occ",
                "jahr": "|".join(sorted(shared))})

    edge_fields = ["Source", "Target", "Type", "Weight", "edge_type", "jahr"]
    write_csv(paths.GEPHI_AKADEMIEORTE, "stusti_netz_edges.csv", edge_fields, edge_rows)


def build_smp(evs):
    smp = [e for e in evs if "smp" in catname(e).lower()]

    # --- Nodes ---
    node_rows = []
    orte = defaultdict(list)
    for e in smp:
        orte[ort_of(e)].append(e)
    for ort, es in sorted(orte.items()):
        node_rows.append({
            "Id": "ort|" + ort, "Label": ort, "type": "ort",
            "n_events": len(es), "datum": "", "jahr": ""})
    for e in smp:
        node_rows.append({
            "Id": "smp|%s" % e["sdv_uid"], "Label": (e.get("title") or "").strip(),
            "type": "event", "n_events": "", "datum": ev_date(e),
            "jahr": ev_year(e)})
    write_csv(paths.GEPHI_SMP, "stusti_smp_nodes.csv",
              ["Id", "Label", "type", "n_events", "datum", "jahr"], node_rows)

    # --- Edges ---
    edge_rows = []
    # (a) Ort -> SmP-Event (findet statt in)
    for e in smp:
        edge_rows.append({
            "Source": "ort|" + ort_of(e),
            "Target": "smp|%s" % e["sdv_uid"],
            "Type": "Directed", "Weight": 1, "edge_type": "findet_statt_in",
            "jahr": ev_year(e)})

    # (b) Ort <-> Ort: gemeinsame SmP-Jahre
    ort_years = defaultdict(set)
    for e in smp:
        y = ev_year(e)
        if y:
            ort_years[ort_of(e)].add(y)
    seen = set()
    for a in ort_years:
        for b in ort_years:
            if a >= b:
                continue
            shared = ort_years[a] & ort_years[b]
            if not shared:
                continue
            key = tuple(sorted([a, b]))
            if key in seen:
                continue
            seen.add(key)
            edge_rows.append({
                "Source": "ort|" + a, "Target": "ort|" + b,
                "Type": "Undirected", "Weight": len(shared),
                "edge_type": "ko_occ_jahr", "jahr": ",".join(sorted(shared))})
    write_csv(paths.GEPHI_SMP, "stusti_smp_edges.csv",
              ["Source", "Target", "Type", "Weight", "edge_type", "jahr"],
              edge_rows)

    print("  SmP-Events: %d, SmP-Orte: %d" % (len(smp), len(orte)))


def main():
    evs = load_events()
    print("Stusti Events gesamt: %d" % len(evs))
    print("[Hauptnetz]")
    build_main(evs)
    print("[SmP-Netzwerk]")
    build_smp(evs)


if __name__ == "__main__":
    main()
