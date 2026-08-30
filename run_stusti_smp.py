# -*- coding: utf-8 -*-
"""
StuSti-only comparison: SMP vs. alle anderen Programme.

Reuses the already-computed embeddings (artifacts/embeddings_all.npy, one row
per event in the same order as run_all_werke.load_all()) and the uid->category
map (artifacts/stusti_uid_category.json, fetched from the calendar API).

Fits BERTopic (with optional DeepSeek labels) on two subsets of Studienstiftung
events and writes a dedicated side-by-side HTML.
"""
import html
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

from run_all_werke import (  # reuse cleaning + stopwords + constants
    clean_text, GERMAN_STOPWORDS, DATA_PATH, MIN_TOPIC_SIZE, RANDOM_STATE,
)

ROOT = Path("results")
CAT_MAP = "artifacts/stusti_uid_category.json"
EMBEDS = "artifacts/embeddings_all.npy"
WERK = "Studienstiftung des deutschen Volkes"

# Finer clustering for the SMP subset: smaller min_topic_size lets HDBSCAN
# form more (smaller) clusters, then BERTopic reduces/merges them toward the
# nr_topics target.
MIN_TOPIC_SIZE = 5
NR_TOPICS = 15


def load_docs() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, parse_dates=["datum"])
    df["text"] = (df["titel"].fillna("").str.strip()
                  + ". "
                  + df["beschreibung"].fillna("").str.strip()).str.strip(". ")
    df["text_clean"] = df["text"].map(clean_text)
    df = df[df["text_clean"].str.len() > 0].reset_index(drop=True)
    return df


def fit_save(wdocs, wemb, tag, title, representation_model):
    from bertopic import BERTopic
    from umap import UMAP
    from sklearn.feature_extraction.text import CountVectorizer, ENGLISH_STOP_WORDS

    stop_words = list(set(GERMAN_STOPWORDS) | set(ENGLISH_STOP_WORDS))
    umap_model = UMAP(n_neighbors=15, n_components=5, min_dist=0.0,
                      metric="cosine", random_state=RANDOM_STATE)

    out = ROOT / tag
    out.mkdir(parents=True, exist_ok=True)
    n = len(wdocs)
    print(f"\n===== {title}  ({n} events) -> {out} =====")

    model = BERTopic(
        embedding_model=None,
        umap_model=umap_model,
        min_topic_size=MIN_TOPIC_SIZE,
        nr_topics=NR_TOPICS,
        vectorizer_model=CountVectorizer(stop_words=stop_words),
        representation_model=representation_model,
        verbose=True,
    )
    topics, probs = model.fit_transform(wdocs, embeddings=wemb)

    info = model.get_topic_info()
    info.to_csv(out / "topic_info.csv", index=False)
    n_topics = len(info[info["Topic"] != -1])
    noise = float(np.mean(np.array(topics) == -1))
    print(f"[fit] {n_topics} topics, {noise:.1%} noise")

    model.visualize_documents(
        wdocs, reduced_embeddings=UMAP(
            n_neighbors=15, n_components=2, min_dist=0.1, metric="cosine",
            random_state=RANDOM_STATE).fit_transform(wemb).astype("float32"),
        hide_annotations=True, custom_labels=False, width=1100, height=750,
    ).write_html(str(out / "documents_map.html"))

    model.visualize_barchart(
        top_n_topics=12, n_words=8, width=280, height=280,
    ).write_html(str(out / "barchart.html"))

    model.visualize_hierarchy(
        top_n_topics=30, width=1000, height=800,
    ).write_html(str(out / "hierarchy.html"))

    if n_topics >= 3:
        model.visualize_heatmap(
            top_n_topics=30, n_clusters=min(6, n_topics - 1),
            width=900, height=900,
        ).write_html(str(out / "heatmap.html"))

    top_topics = []
    for row in info[info["Topic"] != -1].head(12).itertuples():
        top_topics.append({"topic": row.Topic, "name": row.Name,
                           "count": int(row.Count)})

    return {"title": title, "events": n, "n_topics": n_topics,
            "noise": round(noise, 4), "top_topics": top_topics, "folder": tag}


def build_html(entries, unmatched):
    cards = []
    for e in entries:
        meta = (f"<div class='meta'>{e['events']} events &middot; "
                f"{e['n_topics']} topics &middot; {e['noise']:.1%} noise</div>")
        cards.append(
            f"<div class='card'><h3>{e['title']}</h3>{meta}"
            f"<iframe src='{e['folder']}/documents_map.html'></iframe></div>")

    html = f"""<!DOCTYPE html>
<html lang='de'><head><meta charset='utf-8'>
<title>StuSti: SMP vs. sonstige Programme</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px; background:#111; color:#eee; }}
  h1 {{ font-size: 22px; }}
  h2 {{ font-size: 14px; color:#999; font-weight: 400; }}
  .card {{ background:#1d1d1d; border:1px solid #333; border-radius:8px; padding:12px; margin-bottom: 20px; }}
  .card h3 {{ margin: 0 0 4px; font-size: 17px; }}
  .meta {{ color:#bbb; font-size: 12px; margin-bottom: 8px; }}
  iframe {{ width:100%; height: 780px; border: none; background:#fff; border-radius:4px; }}
</style></head><body>
<h1>Studienstiftung &mdash; SMP vs. sonstige Programme</h1>
<h2>All years &middot; {unmatched} events ohne Kategorie-Zuordnung ausgeschlossen &middot; generated {pd.Timestamp.now():%Y-%m-%d %H:%M}</h2>
{''.join(cards)}
</body></html>"""
    (ROOT / "stusti_smp_vs_sonstige.html").write_text(html, encoding="utf-8")
    print("saved results/stusti_smp_vs_sonstige.html")


def main():
    df = load_docs()
    embeddings = np.load(EMBEDS)
    assert len(embeddings) == len(df), "embedding/doc length mismatch"

    cat_map = json.load(open(CAT_MAP, encoding="utf-8"))

    is_stusti = (df["werk"] == WERK).to_numpy()
    uids = df["url"].str.extract(r"detail/(\d+)/", expand=False)
    cat = uids.map(lambda u: cat_map.get(str(u)) if pd.notna(u) else None)

    smp_mask = is_stusti & cat.str.contains("smp", case=False, na=False).to_numpy()
    other_mask = is_stusti & cat.notna().to_numpy() & ~smp_mask
    unmatched = int(is_stusti.sum() - smp_mask.sum() - other_mask.sum())

    print(f"stusti events: {is_stusti.sum()}")
    print(f"  SMP (SmP/gemeinsam): {smp_mask.sum()}")
    print(f"  sonstige:            {other_mask.sum()}")
    print(f"  ohne Kategorie:      {unmatched}")

    # Human-readable topic labels via an LLM (optional). Same mechanism and env
    # vars as in run_all_werke.py: any OpenAI-compatible API, or a local
    # open-weight LLM (e.g. Ollama). Set your OWN key — none is committed.
    #
    #   LLM_API_KEY=sk-...                      # your key (required)
    #   LLM_BASE_URL=... (default DeepSeek)     # e.g. https://api.openai.com/v1
    #   LLM_MODEL=...    (default deepseek-chat) # e.g. gpt-4o-mini, llama3.1
    #
    # Local via Ollama:  LLM_API_KEY=ollama LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3.1
    # Requires `pip install openai`. Without a key, topics are named by c-TF-IDF keywords.
    LLM_API_KEY = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("LLM_API_KEY")
    LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com")
    LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")

    representation_model = None
    if LLM_API_KEY:
        import openai
        from bertopic.representation import OpenAI
        client = openai.OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
        representation_model = OpenAI(client, model=LLM_MODEL,
                                      nr_docs=6, diversity=0.25)
        print(f"[labels] LLM ({LLM_MODEL} @ {LLM_BASE_URL})")

    entries = []
    entries.append(fit_save(
        df["text_clean"][smp_mask].tolist(), embeddings[smp_mask],
        "stusti-smp", "SMP (SmP/gemeinsam)", representation_model))
    entries.append(fit_save(
        df["text_clean"][other_mask].tolist(), embeddings[other_mask],
        "stusti-sonstige", "Sonstige Programme (Akademie, Kolleg, ...)",
        representation_model))

    json.dump(entries, open(ROOT / "stusti_smp_vs_sonstige.json", "w",
                            encoding="utf-8"), ensure_ascii=False, indent=2)
    build_html(entries, unmatched)


if __name__ == "__main__":
    main()
