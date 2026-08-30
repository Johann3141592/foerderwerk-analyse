# -*- coding: utf-8 -*-
"""Gephi-Export: tripartites Netzwerk (Werk - Event - Buzzword/Thema).

Erzeugt zwei CSVs (UTF-8), die Gephi direkt importieren kann:
  - gephi_nodes.csv : Id, Label, type, ... Attribute
  - gephi_edges.csv : Source, Target, Type, Weight, edge_type, jahr, jahre

Knotentypen:
  werk      -> n_events, start_jahr, end_jahr, je Buzzword die Anzahl der
               Events (= "Occurrences" je Werk)
  event     -> werk, datum, jahr, buzzwords, themen, disziplin, n_buzzwords
  buzzword  -> n_events (in wie vielen Events genannt), n_werke
  thema     -> Studienstiftung-Themen (Tags), n_events

Kantentypen:
  hosts           Werk -> Event (gerichtete)
  mentions        Event -> Buzzword (gerichtete)
  mentions_thema  Event -> Thema (gerichtete, nur Studienstiftung)
  cooccurs        Buzzword <-> Buzzword (ungerichtet, Weight = gemeinsame Events)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402
import buzzwords  # noqa: E402

import re
import sqlite3
from collections import defaultdict

import pandas as pd

BUZZWORDS = buzzwords.BUZZWORDS
COMPILED = buzzwords.COMPILED
norm_text = buzzwords.norm_text


def main():
    con = sqlite3.connect(str(paths.DB))
    df = pd.read_sql_query(
        "SELECT rowid, werk, titel, beschreibung, datum FROM events", con)
    themen_map = {}
    disziplin_map = {}
    try:
        for rid, _bw, th, di in con.execute(
                "SELECT event_rowid, buzzwords, themen, disziplin FROM enrichment"):
            themen_map[rid] = th or ""
            disziplin_map[rid] = di or ""
    except Exception:
        pass
    con.close()

    df = df[df["werk"].notna()].reset_index(drop=True)
    df["titel"] = df["titel"].astype(str)
    df["beschreibung"] = df["beschreibung"].astype(str)
    df["text"] = (df["titel"] + " " + df["beschreibung"]).apply(norm_text)

    labels = list(BUZZWORDS.keys())
    for label in labels:
        rx = COMPILED[label]
        df["bw_" + label] = df["text"].apply(lambda t: bool(rx.search(t)))

    # Enrichment (Themen/Disziplin) an Events anhängen
    df["themen"] = df["rowid"].map(themen_map).fillna("")
    df["disziplin"] = df["rowid"].map(disziplin_map).fillna("")

    df["datum_s"] = df["datum"].astype(str)
    df["jahr"] = df["datum_s"].str.extract(r"(\d{4})", expand=False).fillna("")

    # ---------------- Nodes ----------------
    all_cols = (["Id", "Label", "type", "werk", "datum", "jahr", "buzzwords",
                 "themen", "disziplin", "n_buzzwords", "n_events", "start_jahr",
                 "end_jahr", "n_werke"] + labels)

    def blank():
        return {c: "" for c in all_cols}

    node_rows = []

    # Werk-Knoten: Buzzword-Occurrences je Werk
    for w in sorted(df["werk"].unique()):
        g = df[df["werk"] == w]
        yrs = pd.to_numeric(g["jahr"], errors="coerce").dropna()
        d = blank()
        d.update({
            "Id": "werk|" + w,
            "Label": w,
            "type": "werk",
            "n_events": int(len(g)),
            "start_jahr": int(yrs.min()) if len(yrs) else "",
            "end_jahr": int(yrs.max()) if len(yrs) else "",
        })
        for label in labels:
            d[label] = int(g["bw_" + label].sum())
        node_rows.append(d)

    # Buzzword-Knoten
    for label in labels:
        col = "bw_" + label
        g = df[df[col]]
        d = blank()
        d.update({
            "Id": "buzzword|" + label,
            "Label": label,
            "type": "buzzword",
            "n_events": int(g[col].sum()),
            "n_werke": int(g["werk"].nunique()),
        })
        node_rows.append(d)

    # Thema-Knoten (Studienstiftung-Tags)
    thema_counts = defaultdict(int)
    for t in df["themen"]:
        for th in str(t).split(", "):
            if th:
                thema_counts[th] += 1
    for th in sorted(thema_counts):
        d = blank()
        d.update({
            "Id": "thema|" + th,
            "Label": th,
            "type": "thema",
            "n_events": int(thema_counts[th]),
            "n_werke": 1,
        })
        node_rows.append(d)

    # Event-Knoten: Label = Buzzwords (kein Titel)
    event_id = {}
    for i, row in df.iterrows():
        hits = [l for l in labels if row["bw_" + l]]
        eid = "event|%d" % i
        event_id[i] = eid
        d = blank()
        d.update({
            "Id": eid,
            "Label": (" | ".join(hits) if hits else "(kein Buzzword)"),
            "type": "event",
            "werk": row["werk"],
            "datum": row["datum_s"],
            "jahr": row["jahr"],
            "buzzwords": " | ".join(hits),
            "themen": row["themen"],
            "disziplin": row["disziplin"],
            "n_buzzwords": len(hits),
        })
        node_rows.append(d)

    nodes = pd.DataFrame(node_rows, columns=all_cols)
    num_cols = ["jahr", "n_buzzwords", "n_events", "start_jahr", "end_jahr",
                "n_werke"] + labels
    for c in num_cols:
        nodes[c] = pd.to_numeric(nodes[c], errors="coerce")
    nodes.to_csv(paths.GEPHI_ALLE / "gephi_nodes.csv", index=False, na_rep="")
    print("Knoten gespeichert: gephi_nodes.csv (%d Zeilen)" % len(nodes))

    # ---------------- Edges ----------------
    edge_rows = []

    for i, row in df.iterrows():
        eid = event_id[i]
        wid = "werk|" + row["werk"]
        j = row["jahr"] if row["jahr"] else ""
        edge_rows.append({"Source": wid, "Target": eid, "Type": "Directed",
                          "Weight": 1, "edge_type": "hosts", "jahr": j,
                          "jahre": ""})
        for l in labels:
            if row["bw_" + l]:
                edge_rows.append({"Source": eid, "Target": "buzzword|" + l,
                                  "Type": "Directed", "Weight": 1,
                                  "edge_type": "mentions", "jahr": j,
                                  "jahre": ""})
        for th in str(row["themen"]).split(", "):
            if th:
                edge_rows.append({"Source": eid, "Target": "thema|" + th,
                                  "Type": "Directed", "Weight": 1,
                                  "edge_type": "mentions_thema", "jahr": j,
                                  "jahre": ""})

    # Co-Occurrence: Buzzword-Paare im selben Event (über alle Werke)
    pair_counts = defaultdict(lambda: [0, set()])
    for i, row in df.iterrows():
        hits = [l for l in labels if row["bw_" + l]]
        j = row["jahr"]
        for a in range(len(hits)):
            for b in range(a + 1, len(hits)):
                key = tuple(sorted([hits[a], hits[b]]))
                pair_counts[key][0] += 1
                if j:
                    pair_counts[key][1].add(j)

    for (a, b), (cnt, yrs) in sorted(pair_counts.items()):
        edge_rows.append({"Source": "buzzword|" + a, "Target": "buzzword|" + b,
                          "Type": "Undirected", "Weight": cnt,
                          "edge_type": "cooccurs", "jahr": "",
                          "jahre": ",".join(sorted(yrs))})

    edges = pd.DataFrame(edge_rows, columns=[
        "Source", "Target", "Type", "Weight", "edge_type", "jahr", "jahre"])
    edges.to_csv(paths.GEPHI_ALLE / "gephi_edges.csv", index=False)
    print("Kanten gespeichert: gephi_edges.csv (%d Zeilen)" % len(edges))

    # ---------------- Kurzbericht ----------------
    print("\nKnoten je Typ:")
    print(nodes["type"].value_counts().to_string())
    print("\nKanten je Typ:")
    print(edges["edge_type"].value_counts().to_string())
    print("\nTop-Co-Occurrence (Weight):")
    co = edges[edges["edge_type"] == "cooccurs"].sort_values(
        "Weight", ascending=False)
    for _, r in co.head(10).iterrows():
        print("  %-22s <-> %-22s %d" %
              (r["Source"].split("|", 1)[1], r["Target"].split("|", 1)[1],
               r["Weight"]))


if __name__ == "__main__":
    main()
