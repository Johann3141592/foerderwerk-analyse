# -*- coding: utf-8 -*-
"""Sechs kuratierte Analyse-Netzwerke als Gephi-CSVs bauen.

Jedes Netz landet in einem eigenen Unterordner unter output/gephi/analyse/ mit
einer nodes.csv und einer edges.csv (UTF-8, direkt in Gephi importierbar).

  01_werk_werk          Werk <-> Werk           (thematische Ähnlichkeit)
  02_buzzword_buzzword  Buzzword <-> Buzzword   (semantische Ko-Occurrence)
  03_werk_buzzword      Werk -> Buzzword        (Themenprofil, bipartit)
  04_buzzword_zeit      Buzzword <-> Jahr       (zeitliche Entwicklung)
  05_ort_buzzword       Ort <-> Buzzword        (regional, nur Studienstiftung)
  06_event_thema        Event -> Thema          (Stusti-Tags, semantisch fein)

Die Spalte `color` (Hex) ist eine Farb-Empfehlung; `type` dient zum Partitionieren.
Knotengröße -> n_events/n_werke, Kantendicke -> Weight. Details je Netz im README.
"""
import csv
import math
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402
import buzzwords  # noqa: E402

WERK_STUSTI = "Studienstiftung des deutschen Volkes"
LIST_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE_URL = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"
H = {"User-Agent": "Mozilla/5.0"}

LABELS = list(buzzwords.BUZZWORDS.keys())

# Farbempfehlung je Typ (Hex) — `werk` erhält pro Werk eine eigene Farbe.
TYPE_COLOR = {
    "werk": "#4C78A8", "buzzword": "#F58518", "thema": "#54A24B",
    "event": "#B279A2", "ort": "#9C755F", "jahr": "#72B7B2",
}
WERK_COLORS = {
    "Studienstiftung des deutschen Volkes": "#1F77B4",
    "Heinrich-Böll-Stiftung": "#FF7F0E",
    "Friedrich-Naumann-Stiftung": "#2CA02C",
    "Rosa-Luxemburg-Stiftung": "#D62728",
    "Friedrich-Ebert-Stiftung": "#9467BD",
    "Hanns-Seidel-Stiftung": "#8C564B",
    "Hans-Böckler-Stiftung": "#E377C2",
    "Avicenna-Studienwerk": "#7F7F7F",
    "Evangelisches Studienwerk Villigst": "#BCBD22",
    "Ernst-Ludwig-Ehrlich-Studienwerk (ELES)": "#17BECF",
    "Cusanuswerk": "#9C755F",
}


def fetch(url):
    for _ in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            time.sleep(3)
    return []


def uid_of(url):
    m = re.search(r"detail/(\d+)/", str(url or ""))
    return m.group(1) if m else None


def load_df():
    con = sqlite3.connect(str(paths.DB))
    df = pd.read_sql_query(
        "SELECT e.rowid, e.werk, e.titel, e.beschreibung, e.datum, e.url, e.quelle,"
        "       en.buzzwords AS bw, en.themen AS themen "
        "FROM events e LEFT JOIN enrichment en ON en.event_rowid = e.rowid",
        con)
    con.close()
    df["jahr"] = (df["datum"].astype(str)
                  .str.extract(r"(\d{4})", expand=False)
                  .fillna(""))
    df["bw_list"] = (df["bw"].fillna("")
                     .apply(lambda s: [x for x in s.split(",") if x.strip()]))
    df["themen_list"] = (df["themen"].fillna("")
                         .apply(lambda s: [x.strip() for x in s.split(", ") if x.strip()]))
    return df


def write_csv(outdir, name, fieldnames, rows):
    outdir.mkdir(parents=True, exist_ok=True)
    with open(outdir / name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print("  -> %s/%s (%d Zeilen)" % (outdir.name, name, len(rows)))


def werk_profile(df):
    """werk -> {buzzword: anzahl events}."""
    prof = {w: Counter() for w in df["werk"].dropna().unique()}
    for w, bl in zip(df["werk"], df["bw_list"]):
        prof[w].update(bl)
    return prof


def werk_stats(df):
    stats = {}
    for w, g in df.groupby("werk"):
        yrs = pd.to_numeric(g["jahr"], errors="coerce").dropna()
        stats[w] = {
            "n_events": int(len(g)),
            "start_jahr": int(yrs.min()) if len(yrs) else "",
            "end_jahr": int(yrs.max()) if len(yrs) else "",
        }
    return stats


# --------------------------------------------------------------------------- #
def build_werk_werk(df):
    print("[01 werk_werk]")
    werke = sorted(df["werk"].dropna().unique())
    prof = werk_profile(df)
    stats = werk_stats(df)

    nodes = []
    for w in werke:
        nodes.append({
            "Id": "werk|" + w, "Label": w, "type": "werk",
            "color": WERK_COLORS.get(w, TYPE_COLOR["werk"]),
            "n_events": stats[w]["n_events"],
            "n_buzzwords": len([l for l in LABELS if prof[w][l] > 0]),
            "start_jahr": stats[w]["start_jahr"],
            "end_jahr": stats[w]["end_jahr"],
        })
    write_csv(paths.GEPHI_WERK_WERK, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events", "n_buzzwords",
               "start_jahr", "end_jahr"], nodes)

    edges = []
    for i in range(len(werke)):
        for j in range(i + 1, len(werke)):
            a, b = werke[i], werke[j]
            pa, pb = prof[a], prof[b]
            dot_aa = sum(pa[l] * pa[l] for l in LABELS)
            dot_bb = sum(pb[l] * pb[l] for l in LABELS)
            dot_ab = sum(pa[l] * pb[l] for l in LABELS)
            if dot_ab == 0:
                continue
            cos = dot_ab / math.sqrt(dot_aa * dot_bb)
            shared = [l for l in LABELS if pa[l] > 0 and pb[l] > 0]
            edges.append({
                "Source": "werk|" + a, "Target": "werk|" + b,
                "Type": "Undirected", "Weight": round(cos, 4),
                "n_shared": len(shared),
                "shared_buzzwords": ", ".join(shared),
            })
    edges.sort(key=lambda e: -e["Weight"])
    write_csv(paths.GEPHI_WERK_WERK, "edges.csv",
              ["Source", "Target", "Type", "Weight", "n_shared",
               "shared_buzzwords"], edges)


# --------------------------------------------------------------------------- #
def build_buzzword_buzzword(df):
    print("[02 buzzword_buzzword]")
    n_events = Counter()
    n_werke = defaultdict(set)
    pair = Counter()
    for _, row in df.iterrows():
        s = set(row["bw_list"])
        if not s:
            continue
        for l in s:
            n_events[l] += 1
            n_werke[l].add(row["werk"])
        ls = sorted(s)
        for a in range(len(ls)):
            for b in range(a + 1, len(ls)):
                pair[(ls[a], ls[b])] += 1

    nodes = [{
        "Id": "buzzword|" + l, "Label": l, "type": "buzzword",
        "color": TYPE_COLOR["buzzword"], "n_events": n_events[l],
        "n_werke": len(n_werke[l]),
    } for l in LABELS]
    write_csv(paths.GEPHI_BUZZ_BUZZ, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events", "n_werke"], nodes)

    edges = []
    for (a, b), c in pair.items():
        union = n_events[a] + n_events[b] - c
        edges.append({
            "Source": "buzzword|" + a, "Target": "buzzword|" + b,
            "Type": "Undirected", "Weight": c,
            "jaccard": round(c / union, 4) if union else 0,
        })
    edges.sort(key=lambda e: -e["Weight"])
    write_csv(paths.GEPHI_BUZZ_BUZZ, "edges.csv",
              ["Source", "Target", "Type", "Weight", "jaccard"], edges)


# --------------------------------------------------------------------------- #
def build_werk_buzzword(df):
    print("[03 werk_buzzword]")
    werke = sorted(df["werk"].dropna().unique())
    stats = werk_stats(df)
    n_werke = defaultdict(set)
    for w, bl in zip(df["werk"], df["bw_list"]):
        for l in set(bl):
            n_werke[l].add(w)

    nodes = [{
        "Id": "werk|" + w, "Label": w, "type": "werk",
        "color": WERK_COLORS.get(w, TYPE_COLOR["werk"]),
        "n_events": stats[w]["n_events"],
        "start_jahr": stats[w]["start_jahr"], "end_jahr": stats[w]["end_jahr"],
    } for w in werke]
    nodes += [{
        "Id": "buzzword|" + l, "Label": l, "type": "buzzword",
        "color": TYPE_COLOR["buzzword"],
        "n_events": int(sum(l in set(bl) for bl in df["bw_list"])),
        "n_werke": len(n_werke[l]),
    } for l in LABELS]
    write_csv(paths.GEPHI_WERK_BUZZ, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events", "n_werke",
               "start_jahr", "end_jahr"], nodes)

    edges = []
    for w, g in df.groupby("werk"):
        nw = len(g)
        per = Counter()
        for bl in g["bw_list"]:
            per.update(bl)
        for l in LABELS:
            if per[l]:
                edges.append({
                    "Source": "werk|" + w, "Target": "buzzword|" + l,
                    "Type": "Directed", "Weight": per[l],
                    "share_pct": round(per[l] / nw * 100, 1),
                })
    write_csv(paths.GEPHI_WERK_BUZZ, "edges.csv",
              ["Source", "Target", "Type", "Weight", "share_pct"], edges)


# --------------------------------------------------------------------------- #
def build_buzzword_zeit(df):
    print("[04 buzzword_zeit]")
    df2 = df[(df["jahr"] != "") & (df["jahr"].str.match(r"^(19|20)\d{2}$"))].copy()
    years = sorted(df2["jahr"].unique())
    year_events = Counter(df2["jahr"])
    year_counts = {l: Counter() for l in LABELS}
    n_events = Counter()
    for _, row in df2.iterrows():
        for l in set(row["bw_list"]):
            year_counts[l][row["jahr"]] += 1
            n_events[l] += 1

    nodes = []
    for l in LABELS:
        d = {
            "Id": "buzzword|" + l, "Label": l, "type": "buzzword",
            "color": TYPE_COLOR["buzzword"], "n_events": n_events[l],
        }
        for y in years:
            d["n_" + y] = year_counts[l].get(y, 0)
        nodes.append(d)
    nodes += [{
        "Id": "jahr|" + y, "Label": y, "type": "jahr",
        "color": TYPE_COLOR["jahr"], "n_events": year_events[y],
    } for y in years]
    write_csv(paths.GEPHI_BUZZ_ZEIT, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events"] + ["n_" + y for y in years],
              nodes)

    edges = []
    for l in LABELS:
        for y in years:
            c = year_counts[l][y]
            if c:
                edges.append({
                    "Source": "buzzword|" + l, "Target": "jahr|" + y,
                    "Type": "Undirected", "Weight": c,
                })
    write_csv(paths.GEPHI_BUZZ_ZEIT, "edges.csv",
              ["Source", "Target", "Type", "Weight"], edges)


# --------------------------------------------------------------------------- #
def build_ort_buzzword(df):
    print("[05 ort_buzzword] (holt Studienstiftung-API für Stadt je Event)")
    evs = fetch(LIST_URL) + fetch(ARCHIVE_URL)
    uid_meta = {str(e["sdv_uid"]): e for e in evs if e.get("sdv_uid")}

    st = df[df["werk"] == WERK_STUSTI].copy()
    st["uid"] = st["url"].apply(uid_of)

    pairs = []
    linked = 0
    for _, row in st.iterrows():
        city = "Unbekannt"
        if row["uid"] and row["uid"] in uid_meta:
            city = (uid_meta[row["uid"]].get("city") or "").strip() or "Unbekannt"
            linked += 1
        for l in row["bw_list"]:
            pairs.append((city, l))
    print("  %d/%d Stusti-Events an API-Ort verknüpft" % (linked, len(st)))

    orte = sorted({c for c, _ in pairs})
    oc = Counter(pairs)
    ort_n = Counter(c for c, _ in pairs)

    nodes = [{
        "Id": "ort|" + c, "Label": c, "type": "ort", "color": TYPE_COLOR["ort"],
        "n_events": ort_n[c],
    } for c in orte]
    nodes += [{
        "Id": "buzzword|" + l, "Label": l, "type": "buzzword",
        "color": TYPE_COLOR["buzzword"],
        "n_events": sum(oc[(c, l)] for c in orte),
    } for l in LABELS if any(oc[(c, l)] for c in orte)]
    write_csv(paths.GEPHI_ORT_BUZZ, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events"], nodes)

    edges = [{
        "Source": "ort|" + c, "Target": "buzzword|" + l,
        "Type": "Undirected", "Weight": v,
    } for (c, l), v in sorted(oc.items(), key=lambda kv: -kv[1])]
    write_csv(paths.GEPHI_ORT_BUZZ, "edges.csv",
              ["Source", "Target", "Type", "Weight"], edges)


# --------------------------------------------------------------------------- #
def build_event_thema(df):
    print("[06 event_thema]")
    st = df[(df["werk"] == WERK_STUSTI) & (df["themen_list"].map(len) > 0)].copy()
    thema_counts = Counter()
    for tl in st["themen_list"]:
        thema_counts.update(tl)

    nodes = [{
        "Id": "thema|" + t, "Label": t, "type": "thema",
        "color": TYPE_COLOR["thema"], "n_events": thema_counts[t],
    } for t in sorted(thema_counts)]
    eid = {}
    for _, row in st.iterrows():
        eid[row["rowid"]] = "event|%d" % row["rowid"]
        nodes.append({
            "Id": eid[row["rowid"]],
            "Label": " | ".join(row["themen_list"]),
            "type": "event", "color": TYPE_COLOR["event"],
            "jahr": row["jahr"], "n_themen": len(row["themen_list"]),
        })
    write_csv(paths.GEPHI_EVENT_THEMA, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events", "jahr", "n_themen"],
              nodes)

    edges = []
    pair = Counter()
    for _, row in st.iterrows():
        sid = eid[row["rowid"]]
        ts = sorted(set(row["themen_list"]))
        for t in ts:
            edges.append({"Source": sid, "Target": "thema|" + t,
                          "Type": "Directed", "Weight": 1,
                          "edge_type": "mentions_thema"})
        for a in range(len(ts)):
            for b in range(a + 1, len(ts)):
                pair[(ts[a], ts[b])] += 1
    for (a, b), c in pair.items():
        edges.append({"Source": "thema|" + a, "Target": "thema|" + b,
                      "Type": "Undirected", "Weight": c,
                      "edge_type": "cooccurs"})
    write_csv(paths.GEPHI_EVENT_THEMA, "edges.csv",
              ["Source", "Target", "Type", "Weight", "edge_type"], edges)


# --------------------------------------------------------------------------- #
def main():
    df = load_df()
    print("Events geladen:", len(df))
    build_werk_werk(df)
    build_buzzword_buzzword(df)
    build_werk_buzzword(df)
    build_buzzword_zeit(df)
    build_ort_buzzword(df)
    build_event_thema(df)


if __name__ == "__main__":
    import csv
    import pandas as pd
    main()
