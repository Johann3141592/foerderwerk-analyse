# -*- coding: utf-8 -*-
"""Buzzword-Ko-Occurrence pro Förderwerk (Co-Word-Analyse).

Knoten sind Buzzwords. Eine Kante entsteht, wenn zwei Buzzwords im selben Event
gemeinsam vorkommen. Das Gewicht ist der Anteil der Events eines Werks, in dem
die beiden gemeinsam auftauchen (= "fraction of events with co-occurrence").

Ausgaben (output/gephi/analyse/07_buzzword_cooccurrence/):
    nodes.csv                 20 Buzzwords global, inkl. n_<werk>-Spalten
    per_werk/edges_<werk>.csv  aggregierte Ko-Occurrence je Werk (fraction/count/jaccard)
    temporal/edges_events.csv  Einzelverbindungen mit Timestamp (dynamische Analyse)
    temporal/edges_yearly.csv  nach Jahr aggregiert
    edges_alle_werke.csv       kombiniertes Aggregat (Spalte `werk` zum Vergleichen)
    edges_alle_werke_jahre_weight.csv    Aggregat + `jahre`, Weight = fraction
    edges_alle_werke_jahre_jaccard.csv   Aggregat + `jahre`, Weight = jaccard
    edges_union.csv            Paar -> in wie vielen Werken (universell vs. werk-spezifisch)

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
import buzzwords  # noqa: E402

LABELS = list(buzzwords.BUZZWORDS.keys())
TYPE_COLOR = {"buzzword": "#F58518"}


def slug(s):
    s = str(s).lower()
    for a, b in [("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")]:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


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

    # Profile: werk -> {buzzword: n_events}; Paare: werk -> {(a,b): n_cooccur}
    prof = {w: Counter() for w in werke}
    pairs = {w: Counter() for w in werke}
    n_events_total = Counter()
    for _, row in df.iterrows():
        w = row["werk"]
        s = set(row["bw_list"])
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

    # --- nodes.csv (global, 20 Buzzwords + n_<werk>-Spalten) ----------------- #
    nodes = []
    for l in LABELS:
        d = {
            "Id": "buzzword|" + l, "Label": l, "type": "buzzword",
            "color": TYPE_COLOR["buzzword"],
            "n_events_total": n_events_total[l],
            "n_werke": len(n_werke[l]),
        }
        for w in werke:
            d["n_" + slugs[w]] = prof[w][l]
        nodes.append(d)
    write_csv(paths.GEPHI_BUZZ_COOCC, "nodes.csv",
              ["Id", "Label", "type", "color", "n_events_total", "n_werke"]
              + ["n_" + slugs[w] for w in werke], nodes)

    # --- per_werk/edges_<werk>.csv ------------------------------------------ #
    per_werk_dir = paths.GEPHI_BUZZ_COOCC / "per_werk"
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        rows = []
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            rows.append({
                "Source": "buzzword|" + a, "Target": "buzzword|" + b,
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
    # Werk-Aggregat je Paar (Weight = Anteil aller Events, jaccard) als
    # Referenzspalten an jeder Einzelverbindung ergänzen.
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
        s = sorted(set(row["bw_list"]))
        if len(s) < 2 or pd.isna(row["werk"]):
            continue
        w = row["werk"]
        for a in range(len(s)):
            for b in range(a + 1, len(s)):
                key = (w, s[a], s[b])
                rows.append({
                    "Source": "buzzword|" + s[a], "Target": "buzzword|" + s[b],
                    "werk": w, "event_rowid": row["rowid"],
                    "jahr": row["jahr"], "datum": row["datum"],
                    "Weight": pair_weight.get(key, 0),
                    "jaccard": pair_jacc.get(key, 0),
                })
    write_csv(paths.GEPHI_BUZZ_COOCC / "temporal", "edges_events.csv",
              ["Source", "Target", "werk", "event_rowid", "jahr", "datum",
               "Weight", "jaccard"], rows)

    # --- temporal/edges_yearly.csv ------------------------------------------- #
    yearly = []
    for (w, y), g in df.groupby(["werk", "jahr"]):
        if pd.isna(w) or not re.match(r"^(19|20)\d{2}$", str(y)):
            continue
        ny = len(g)
        pc = Counter()
        for bl in g["bw_list"]:
            ls = sorted(set(bl))
            for a in range(len(ls)):
                for b in range(a + 1, len(ls)):
                    pc[(ls[a], ls[b])] += 1
        for (a, b), c in pc.items():
            yearly.append({
                "Source": "buzzword|" + a, "Target": "buzzword|" + b,
                "werk": w, "jahr": y, "n_cooccur": c,
                "Weight": round(c / ny, 4),
            })
    write_csv(paths.GEPHI_BUZZ_COOCC / "temporal", "edges_yearly.csv",
              ["Source", "Target", "werk", "jahr", "n_cooccur", "Weight"], yearly)

    # --- edges_alle_werke.csv (ein Netz, Spalte `werk`) ---------------------- #
    rows = []
    for w in werke:
        nw = n_events_werk.get(w, 0) or 1
        for (a, b), c in pairs[w].items():
            union = prof[w][a] + prof[w][b] - c
            rows.append({
                "Source": "buzzword|" + a, "Target": "buzzword|" + b,
                "werk": w, "Type": "Undirected",
                "Weight": round(c / nw, 4), "n_cooccur": c,
                "jaccard": round(c / union, 4) if union else 0,
            })
    rows.sort(key=lambda e: -e["n_cooccur"])
    write_csv(paths.GEPHI_BUZZ_COOCC, "edges_alle_werke.csv",
              ["Source", "Target", "werk", "Type", "Weight", "n_cooccur",
               "jaccard"], rows)

    # --- Variante 3: Aggregat-Kanten + `jahre`, zwei Weight-Varianten --------- #
    pair_years = defaultdict(set)
    for _, row in df.iterrows():
        s = sorted(set(row["bw_list"]))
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
                "Source": "buzzword|" + a, "Target": "buzzword|" + b,
                "werk": w, "Type": "Undirected",
                "fraction": round(c / nw, 4), "n_cooccur": c,
                "jaccard": round(c / union, 4) if union else 0,
                "jahre": ",".join(sorted(pair_years.get((w, a, b), ()))),
            })
    base.sort(key=lambda e: -e["n_cooccur"])

    cols = ["Source", "Target", "werk", "Type", "Weight", "fraction",
            "n_cooccur", "jaccard", "jahre"]
    write_csv(paths.GEPHI_BUZZ_COOCC, "edges_alle_werke_jahre_weight.csv", cols,
              [dict(e, Weight=e["fraction"]) for e in base])
    write_csv(paths.GEPHI_BUZZ_COOCC, "edges_alle_werke_jahre_jaccard.csv", cols,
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
            "Source": "buzzword|" + a, "Target": "buzzword|" + b,
            "Type": "Undirected", "n_werke": len(pair_werke[(a, b)]),
            "n_cooccur_total": total,
            "jaccard": round(total / union, 4) if union else 0,
        })
    rows.sort(key=lambda e: (-e["n_werke"], -e["n_cooccur_total"]))
    write_csv(paths.GEPHI_BUZZ_COOCC, "edges_union.csv",
              ["Source", "Target", "Type", "n_werke", "n_cooccur_total",
               "jaccard"], rows)


if __name__ == "__main__":
    main()
