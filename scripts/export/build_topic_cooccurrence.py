# -*- coding: utf-8 -*-
"""Feinere Themen-Ko-Occurrence pro Förderwerk (Co-Word-Analyse).

Gleiche Struktur wie 07_buzzword_cooccurrence, aber mit den ~65 feineren
Themen-Klassen aus topics.py statt der 20 groben Buzzwords. Knoten sind
Themen; eine Kante entsteht, wenn zwei Themen im selben Event gemeinsam
vorkommen.

Die Themen werden hier direkt aus Titel + Beschreibung berechnet (topics.py),
nicht aus der `enrichment`-Tabelle.

Ausgaben (output/gephi/analyse/08_topics_cooccurrence/):
    nodes.csv                           Themen global, inkl. n_<werk>-Spalten
    per_werk/edges_<werk>.csv           aggregierte Ko-Occurrence je Werk
    temporal/edges_events.csv           Einzelverbindungen + jahr/datum + Werk-Weight/jaccard
    temporal/edges_yearly.csv           nach Werk + Jahr aggregiert
    edges_alle_werke.csv                kombiniert (Spalte `werk`)
    edges_alle_werke_jahre_weight.csv   Aggregat + `jahre`, Weight = fraction
    edges_alle_werke_jahre_jaccard.csv  Aggregat + `jahre`, Weight = jaccard
    edges_union.csv                     Paar -> in wie vielen Werken

Gewichts-Konventionen:
    Weight   = n_cooccur / n_events_werk   (Anteil ALLER Events des Werks)
    n_cooccur = absolute gemeinsame Events
    jaccard  = n_cooccur / (n_a + n_b - n_cooccur)  (Assoziationsstärke, 0..1)
"""
import csv
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402
import topics  # noqa: E402

LABELS = list(topics.TOPICS.keys())
TYPE_COLOR = {"topic": "#54A24B"}


def slug(s):
    s = str(s).lower()
    for a, b in [("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")]:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def load_df():
    con = sqlite3.connect(str(paths.DB))
    df = pd.read_sql_query(
        "SELECT rowid, werk, titel, beschreibung, datum, url, quelle FROM events",
        con)
    con.close()
    df["jahr"] = (df["datum"].astype(str)
                  .str.extract(r"(\d{4})", expand=False)
                  .fillna(""))
    df["topic_list"] = df.apply(
        lambda r: topics.match_topics(
            (r["titel"] or "") + " " + (r["beschreibung"] or "")),
        axis=1)
    return df


def write_csv(outdir, name, fieldnames, rows):
    outdir.mkdir(parents=True, exist_ok=True)
    with open(outdir / name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print("  -> %s/%s (%d Zeilen)" % (outdir.name, name, len(rows)))


def main():
    df = load_df()
    print("Events geladen:", len(df))
    werke = sorted(df["werk"].dropna().unique())
    slugs = {w: slug(w) for w in werke}

    # Profile: werk -> {topic: n_events}; Paare: werk -> {(a,b): n_cooccur}
    prof = {w: Counter() for w in werke}
    pairs = {w: Counter() for w in werke}
    n_events_total = Counter()
    for _, row in df.iterrows():
        w = row["werk"]
        s = set(row["topic_list"])
        if pd.isna(w) or not s:
            continue
        for l in s:
            n_events_total[l] += 1
            prof[w][l] += 1
        ls = sorted(s)
        for a in range(len(ls)):
            for b in range(a + 1, len(ls)):
                pairs[w][(ls[a], ls[b])] += 1

    n_werke = defaultdict(set)
    for w in werke:
        for l in LABELS:
            if prof[w][l] > 0:
                n_werke[l].add(w)

    n_events_werk = {w: int(len(g)) for w, g in df.groupby("werk")}

    # --- nodes.csv (global, Themen + n_<werk>-Spalten) ------------------------ #
    nodes = []
    for l in LABELS:
        d = {
            "Id": "topic|" + l, "Label": l, "type": "topic",
            "color": TYPE_COLOR["topic"],
            "n_events_total": n_events_total[l],
            "n_werke": len(n_werke[l]),
        }
        for w in werke:
            d["n_" + slugs[w]] = prof[w][l]
        nodes.append(d)
    write_csv(paths.GEPHI_TOPIC_COOCC, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events_total", "n_werke"]
              + ["n_" + slugs[w] for w in werke], nodes)

    # --- per_werk/edges_<werk>.csv ------------------------------------------- #
    per_werk_dir = paths.GEPHI_TOPIC_COOCC / "per_werk"
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        rows = []
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            rows.append({
                "Source": "topic|" + a, "Target": "topic|" + b,
                "Type": "Undirected",
                "Weight": round(c / nw, 4),
                "n_cooccur": c,
                "jaccard": round(c / union, 4) if union else 0,
            })
        rows.sort(key=lambda e: -e["n_cooccur"])
        write_csv(per_werk_dir, "edges_" + slugs[w] + ".csv",
                  ["Source", "Target", "Type", "Weight", "n_cooccur", "jaccard"],
                  rows)

    # --- temporal/edges_events.csv (Einzelverbindungen + Timestamp) ---------- #
    pair_weight = {}
    pair_jacc = {}
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            pair_weight[(w, a, b)] = round(c / nw, 4)
            pair_jacc[(w, a, b)] = round(c / union, 4) if union else 0

    rows = []
    for _, row in df.iterrows():
        s = sorted(set(row["topic_list"]))
        if len(s) < 2 or pd.isna(row["werk"]):
            continue
        w = row["werk"]
        for a in range(len(s)):
            for b in range(a + 1, len(s)):
                key = (w, s[a], s[b])
                rows.append({
                    "Source": "topic|" + s[a], "Target": "topic|" + s[b],
                    "werk": w, "event_rowid": row["rowid"],
                    "jahr": row["jahr"], "datum": row["datum"],
                    "Weight": pair_weight.get(key, 0),
                    "jaccard": pair_jacc.get(key, 0),
                })
    write_csv(paths.GEPHI_TOPIC_COOCC / "temporal", "edges_events.csv",
              ["Source", "Target", "werk", "event_rowid", "jahr", "datum",
               "Weight", "jaccard"], rows)

    # --- temporal/edges_yearly.csv ------------------------------------------- #
    yearly = []
    for (w, y), g in df.groupby(["werk", "jahr"]):
        if pd.isna(w) or not re.match(r"^(19|20)\d{2}$", str(y)):
            continue
        ny = len(g)
        pc = Counter()
        for bl in g["topic_list"]:
            ls = sorted(set(bl))
            for a in range(len(ls)):
                for b in range(a + 1, len(ls)):
                    pc[(ls[a], ls[b])] += 1
        for (a, b), c in pc.items():
            yearly.append({
                "Source": "topic|" + a, "Target": "topic|" + b,
                "werk": w, "jahr": y, "n_cooccur": c,
                "Weight": round(c / ny, 4),
            })
    write_csv(paths.GEPHI_TOPIC_COOCC / "temporal", "edges_yearly.csv",
              ["Source", "Target", "werk", "jahr", "n_cooccur", "Weight"], yearly)

    # --- edges_alle_werke.csv (ein Netz, Spalte `werk`) ---------------------- #
    rows = []
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            rows.append({
                "Source": "topic|" + a, "Target": "topic|" + b,
                "werk": w, "Type": "Undirected",
                "Weight": round(c / nw, 4), "n_cooccur": c,
                "jaccard": round(c / union, 4) if union else 0,
            })
    rows.sort(key=lambda e: -e["n_cooccur"])
    write_csv(paths.GEPHI_TOPIC_COOCC, "edges_alle_werke.csv",
              ["Source", "Target", "werk", "Type", "Weight", "n_cooccur",
               "jaccard"], rows)

    # --- Aggregat-Kanten + `jahre`, zwei Weight-Varianten --------------------- #
    pair_years = defaultdict(set)
    for _, row in df.iterrows():
        s = sorted(set(row["topic_list"]))
        if (len(s) < 2 or pd.isna(row["werk"])
                or not re.match(r"^(19|20)\d{2}$", str(row["jahr"]))):
            continue
        w = row["werk"]
        y = row["jahr"]
        for a in range(len(s)):
            for b in range(a + 1, len(s)):
                pair_years[(w, s[a], s[b])].add(y)

    base = []
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            base.append({
                "Source": "topic|" + a, "Target": "topic|" + b,
                "werk": w, "Type": "Undirected",
                "fraction": round(c / nw, 4), "n_cooccur": c,
                "jaccard": round(c / union, 4) if union else 0,
                "jahre": ",".join(sorted(pair_years.get((w, a, b), ()))),
            })
    base.sort(key=lambda e: -e["n_cooccur"])

    cols = ["Source", "Target", "werk", "Type", "Weight", "fraction",
            "n_cooccur", "jaccard", "jahre"]
    write_csv(paths.GEPHI_TOPIC_COOCC, "edges_alle_werke_jahre_weight.csv", cols,
              [dict(e, Weight=e["fraction"]) for e in base])
    write_csv(paths.GEPHI_TOPIC_COOCC, "edges_alle_werke_jahre_jaccard.csv", cols,
              [dict(e, Weight=e["jaccard"]) for e in base])

    # --- edges_union.csv (universell vs. werk-spezifisch) --------------------- #
    pair_werke = defaultdict(set)
    pair_total = Counter()
    for w in werke:
        for (a, b), c in pairs[w].items():
            pair_werke[(a, b)].add(w)
            pair_total[(a, b)] += c
    rows = []
    for (a, b), total in pair_total.items():
        union = n_events_total[a] + n_events_total[b] - total
        rows.append({
            "Source": "topic|" + a, "Target": "topic|" + b,
            "Type": "Undirected", "n_werke": len(pair_werke[(a, b)]),
            "n_cooccur_total": total,
            "jaccard": round(total / union, 4) if union else 0,
        })
    rows.sort(key=lambda e: (-e["n_werke"], -e["n_cooccur_total"]))
    write_csv(paths.GEPHI_TOPIC_COOCC, "edges_union.csv",
              ["Source", "Target", "Type", "n_werke", "n_cooccur_total",
               "jaccard"], rows)


if __name__ == "__main__":
    main()
