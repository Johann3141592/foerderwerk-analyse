# -*- coding: utf-8 -*-
"""Buzzword-Analyse: Förderwerke pro Thema im Vergleich."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: E402
import buzzwords  # noqa: E402

import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BUZZWORDS = buzzwords.BUZZWORDS
norm_text = buzzwords.norm_text
COMPILED = buzzwords.COMPILED


def main():
    df = pd.read_csv(paths.EVENTS_CSV)
    df["titel"] = df["titel"].astype(str)
    df["beschreibung"] = df["beschreibung"].astype(str)
    df["text"] = (df["titel"] + " " + df["beschreibung"]).apply(norm_text)

    # Buzzword-Treffer je Event (bool)
    for label in BUZZWORDS:
        rx = COMPILED[label]
        df["bw_" + label] = df["text"].apply(lambda t: bool(rx.search(t)))

    bw_cols = ["bw_" + l for l in BUZZWORDS]
    labels = list(BUZZWORDS.keys())

    # Werke mit zu kleinem n ausfiltern (Prozente sonst unzuverlässig).
    MIN_N = 20
    counts = df["werk"].value_counts()
    werke = sorted(w for w in counts.index if counts[w] >= MIN_N)

    # ================= FIG 1: Heatmap (Anteil je Werk) =================
    share = np.zeros((len(werke), len(labels)))
    n = np.zeros(len(werke))
    for i, w in enumerate(werke):
        g = df[df["werk"] == w]
        n[i] = len(g)
        for j, c in enumerate(bw_cols):
            share[i, j] = 100.0 * g[c].mean()

    fig, ax = plt.subplots(figsize=(12, 6.5))
    im = ax.imshow(share, cmap="YlOrRd", aspect="auto")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=40, ha="right")
    ax.set_yticks(range(len(werke)))
    ax.set_yticklabels(["%s  (n=%d)" % (w, n[i]) for i, w in enumerate(werke)])
    for i in range(len(werke)):
        for j in range(len(labels)):
            v = share[i, j]
            ax.text(j, i, "%.0f" % v if v >= 1 else "", ha="center", va="center",
                    fontsize=8, color="black" if v < 55 else "white")
    ax.set_title("Anteil der Veranstaltungen, die ein Buzzword erwähnen [%]\n"
                 "(Studienstiftung: nur Titel, keine Beschreibungstexte)")
    cbar = fig.colorbar(im, ax=ax, fraction=0.02)
    cbar.set_label("% der Events")
    fig.tight_layout()
    fig.savefig(paths.PLOTS_DIR / "buzzword_vergleich.png", dpi=130)
    plt.close(fig)
    print("gespeichert: buzzword_vergleich.png")

    # ================= FIG 2: Ein Panel pro Buzzword =================
    # Anteil je Werk je Buzzword in einem DataFrame sammeln
    rows = []
    for w in werke:
        g = df[df["werk"] == w]
        r = {"werk": w, "n": len(g)}
        for label, c in zip(labels, bw_cols):
            r[label] = 100.0 * g[c].mean()
        rows.append(r)
    share_df = pd.DataFrame(rows)

    ncols = 2
    nrows = int(np.ceil(len(labels) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(15, 3.4 * nrows))
    axes = np.atleast_1d(axes).ravel()

    for ax, label in zip(axes, labels):
        # absteigend sortieren; barh zeichnet von unten -> aufsteigend für oben=größter
        sub = share_df[["werk", "n", label]].sort_values(by=label, ascending=True)
        y = np.arange(len(sub))
        ax.barh(y, sub[label].values, color="#1f77b4", height=0.62)
        for yi, (v, nn) in enumerate(zip(sub[label].values, sub["n"].values)):
            if v >= 0.5:
                ax.text(v + 0.4, yi, "%.0f%%" % v, va="center", fontsize=7.5)
        ax.set_yticks(y)
        ax.set_yticklabels(["%s (n=%d)" % (w, nn) for w, nn in
                            zip(sub["werk"].values, sub["n"].values)], fontsize=8)
        ax.set_xlim(0, sub[label].max() * 1.22)
        ax.set_xlabel("% der Events", fontsize=8)
        ax.set_title(label, fontsize=10, loc="left")
        ax.grid(axis="x", alpha=0.25)

    # leere Panels verstecken (falls ungerade Anzahl)
    for ax in axes[len(labels):]:
        ax.set_visible(False)

    fig.suptitle("Buzzwords: Anteil der Veranstaltungen je Förderwerk [%]\n"
                 "(Studienstiftung: nur Titel, keine Beschreibungstexte)",
                 fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(paths.PLOTS_DIR / "buzzword_themen.png", dpi=130)
    plt.close(fig)
    print("gespeichert: buzzword_themen.png")

    # ================= FIG 3: Zeitreihe je Buzzword (Anteil je Jahr) =================
    df["datum"] = df["datum"].astype(str)
    dfts = df[df["datum"].str.match(r"^\d{4}")].copy()
    dfts["jahr"] = dfts["datum"].str[:4].astype(int)

    MIN_YEAR_N = 5  # mind. Events je Werk-Jahr, damit Anteile nicht verrauschen
    colors = dict(zip(werke, plt.cm.tab10(np.arange(len(werke)))))

    # pro Werk: Jahre mit genügend Daten (für Datenabdeckung + Lücken)
    year_counts = dfts.groupby(["werk", "jahr"]).size().reset_index(name="n")
    year_counts = year_counts[year_counts["n"] >= MIN_YEAR_N]

    ncols = 2
    nrows = int(np.ceil(len(labels) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(15, 3.2 * nrows), sharex=True)
    axes = np.atleast_1d(axes).ravel()

    for ax, label in zip(axes, labels):
        col = "bw_" + label
        for w in werke:
            g = dfts[dfts["werk"] == w]
            grp = g.groupby("jahr")[col].agg(n="sum", total="size")
            grp = grp[grp["total"] >= MIN_YEAR_N]
            if grp.empty:
                continue
            share_y = 100.0 * grp["n"] / grp["total"]
            # Linie an Jahreslücken brechen (NaN) -> keine Schein-Interpolation
            yrs = sorted(grp.index.tolist())
            xs, ys = [], []
            for i, y in enumerate(yrs):
                if i > 0 and yrs[i] - yrs[i - 1] > 1:
                    xs.append(np.nan)
                    ys.append(np.nan)
                xs.append(y)
                ys.append(share_y.loc[y])
            ax.plot(xs, ys, label=w, color=colors[w], lw=1.7,
                    marker="o", markersize=3)
        ax.set_title(label, fontsize=10, loc="left")
        ax.set_ylabel("% der Events", fontsize=8)
        ax.grid(alpha=0.25)
        ax.set_ylim(bottom=0)

    for ax in axes[len(labels):]:
        ax.set_visible(False)

    handles, labs = axes[0].get_legend_handles_labels()
    fig.legend(handles, labs, loc="upper center", ncol=min(len(werke), 4),
               frameon=False, fontsize=8)
    fig.suptitle("Buzzwords im Zeitverlauf: Anteil der Veranstaltungen je Jahr und Förderwerk\n"
                 "(Linien brechen bei Jahren ohne Daten; nur Jahre mit >=%d Events)" % MIN_YEAR_N,
                 fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(paths.PLOTS_DIR / "buzzword_zeitserie.png", dpi=130)
    plt.close(fig)
    print("gespeichert: buzzword_zeitserie.png")

    # ================= FIG 4: Datenabdeckung (wo fehlen uns Daten?) =================
    from matplotlib.colors import ListedColormap
    years = sorted(int(y) for y in dfts["jahr"].unique())
    cov = np.zeros((len(werke), len(years)), dtype=int)
    count_mat = np.zeros((len(werke), len(years)), dtype=int)
    yidx = {y: i for i, y in enumerate(years)}
    for wi, w in enumerate(werke):
        sub = year_counts[year_counts["werk"] == w]
        for _, row in sub.iterrows():
            if row["jahr"] in yidx:
                cov[wi, yidx[row["jahr"]]] = 1
                count_mat[wi, yidx[row["jahr"]]] = row["n"]

    fig, ax = plt.subplots(figsize=(12, max(2.5, 0.42 * len(werke))))
    ax.imshow(cov, cmap=ListedColormap(["#e8e8e8", "#1f77b4"]), aspect="auto",
              vmin=0, vmax=1)
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels(years)
    ax.set_yticks(range(len(werke)))
    ax.set_yticklabels(werke)
    for wi in range(len(werke)):
        for yi in range(len(years)):
            if cov[wi, yi]:
                ax.text(yi, wi, str(count_mat[wi, yi]), ha="center", va="center",
                        fontsize=7, color="white")
            else:
                ax.text(yi, wi, "\u00b7", ha="center", va="center", fontsize=9,
                        color="#999999")
    ax.set_title("Datenabdeckung: Werke mit >=%d Veranstaltungen pro Jahr\n"
                 "(grau = keine/wenige Daten -> 0 %% im Zeitverlauf ist dort "
                 "NICHT interpretierbar)" % MIN_YEAR_N)
    fig.tight_layout()
    fig.savefig(paths.PLOTS_DIR / "buzzword_abdeckung.png", dpi=130)
    plt.close(fig)
    print("gespeichert: buzzword_abdeckung.png")

    # ================= Konsolen-Ausgabe =================
    print("\nTop-Buzzwords gesamt (Anteil der Events):")
    for l, c in zip(labels, bw_cols):
        print("  %-28s %5.1f %%" % (l, 100.0 * df[c].mean()))


if __name__ == "__main__":
    main()
