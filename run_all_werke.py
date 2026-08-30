# -*- coding: utf-8 -*-
"""
Run the BERTopic pipeline once per Foerderwerk (all years aggregated) and
build a side-by-side comparison HTML.

- Embeds every event exactly ONCE (cached to artifacts/embeddings_all.npy),
  then slices the embeddings per werk so nothing is embedded twice.
- Werke with fewer than MIN_TOPIC_SIZE events are skipped (BERTopic cannot
  form topics below that threshold) but are noted in the aggregate.
"""
import html
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = "data/events.csv"
EMBED_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
MIN_TOPIC_SIZE = 15
RANDOM_STATE = 42

ROOT = Path("results")
AGGREGATE = ROOT / "aggregate.html"

# Optional subcategory distributions, keyed by werk name. Only the
# Studienstiftung ships a programmlinien breakdown; others have none.
SUBCAT_FILES = {
    "Studienstiftung des deutschen Volkes":
        "data/studienstiftung_programmlinien.csv",
}


def load_subcats(werk: str) -> list:
    """Return [(category, count), ...] for a werk, or [] if unavailable."""
    path = SUBCAT_FILES.get(werk)
    if not path or not Path(path).exists():
        return []
    df = pd.read_csv(path)
    cat_col = "kategorie" if "kategorie" in df.columns else df.columns[0]
    val_col = "events" if "events" in df.columns else df.columns[1]
    df = df[df[cat_col].str.lower() != "total"]
    df = df.sort_values(val_col, ascending=False)
    return [(r[cat_col], int(r[val_col]))
            for r in df.to_dict("records")]

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)
TAG_RE = re.compile(r"<[^>]+>")
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss",
                          "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})


def _safe(s: str) -> str:
    s = s.translate(_UMLAUTS)
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()


def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = TAG_RE.sub(" ", text)
    text = URL_RE.sub("{URL}", text)
    return re.sub(r"\s+", " ", text).strip()


GERMAN_STOPWORDS = [
    "aber", "als", "am", "an", "auch", "auf", "aus", "bei", "bin", "bis",
    "bist", "da", "dadurch", "daher", "darum", "das", "dass", "dein", "deine",
    "dem", "den", "der", "des", "dessen", "die", "dies", "diese", "diesem",
    "dieser", "dieses", "doch", "dort", "du", "durch", "ein", "eine", "einem",
    "einen", "einer", "eines", "er", "es", "euer", "eure", "fuer", "für",
    "gegen", "habe", "haben", "hat", "hatte", "hatten", "hier", "hin", "hinter",
    "ich", "ihr", "ihre", "im", "in", "indem", "ins", "ist", "jede", "jedem",
    "jeden", "jeder", "jedes", "jener", "jenes", "jetzt", "kann", "kannst",
    "können", "könnte", "machen", "man", "mein", "meine", "mit", "muss",
    "musste", "nach", "nicht", "nichts", "noch", "nun", "nur", "ob", "oder",
    "ohne", "sehr", "sein", "seine", "selbst", "sich", "sie", "sind", "so",
    "solche", "soll", "sollte", "sondern", "sonst", "über", "um", "und", "uns",
    "unser", "unsere", "unter", "viel", "vom", "von", "vor", "wann", "war",
    "waren", "warst", "was", "weg", "weil", "weiter", "welche", "welchem",
    "welchen", "welcher", "welches", "wenn", "werde", "werden", "wie", "wieder",
    "will", "wir", "wird", "wirst", "wo", "wollen", "wollte", "während", "würde",
    "würden", "zu", "zum", "zur", "zwar", "zwischen",
]


def load_all() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, parse_dates=["datum"])
    df["jahr"] = df["datum"].dt.year
    df["text"] = (df["titel"].fillna("").str.strip()
                  + ". "
                  + df["beschreibung"].fillna("").str.strip()).str.strip(". ")
    df["text_clean"] = df["text"].map(clean_text)
    df = df[df["text_clean"].str.len() > 0].reset_index(drop=True)
    return df


def main() -> None:
    import torch
    from sentence_transformers import SentenceTransformer

    DEVICE = ("cuda" if torch.cuda.is_available()
              else "mps" if torch.backends.mps.is_available() else "cpu")
    print(f"[setup] device={DEVICE}")

    df = load_all()
    docs = df["text_clean"].tolist()
    werke = df["werk"].fillna("(kein werk)").astype(str).tolist()
    print(f"[data] {len(docs):,} events total")

    # ---- embed once, cache ----
    embed_cache = Path("artifacts") / "embeddings_all.npy"
    if embed_cache.exists():
        print("[embed] loading cached embeddings")
        embeddings = np.load(embed_cache)
    else:
        embedder = SentenceTransformer(EMBED_MODEL, device=DEVICE)
        batch_size = 256 if DEVICE == "cuda" else 64
        embeddings = embedder.encode(
            docs, batch_size=batch_size, show_progress_bar=True,
            convert_to_numpy=True, normalize_embeddings=True).astype("float32")
        embed_cache.parent.mkdir(exist_ok=True)
        np.save(embed_cache, embeddings)
        print(f"[embed] cached -> {embed_cache}")

    from bertopic import BERTopic
    from umap import UMAP
    from sklearn.feature_extraction.text import CountVectorizer, ENGLISH_STOP_WORDS

    STOP_WORDS = list(set(GERMAN_STOPWORDS) | set(ENGLISH_STOP_WORDS))

    # ---------------------------------------------------------------------------
    # Optional: human-readable topic labels via an LLM. Without a key the topics
    # are named by their c-TF-IDF keywords (always works, no API needed).
    #
    # Works with ANY OpenAI-compatible chat API — you are NOT limited to DeepSeek.
    # Set your OWN key; none is committed here. Examples (env vars before running):
    #
    #   DeepSeek (defaults below):
    #       export LLM_API_KEY=sk-...              # your key
    #       # LLM_BASE_URL / LLM_MODEL already default to DeepSeek
    #
    #   OpenAI:
    #       export LLM_API_KEY=sk-... LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=gpt-4o-mini
    #
    #   Local open-weight LLM (e.g. Ollama's OpenAI-compatible endpoint):
    #       export LLM_API_KEY=ollama LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3.1
    #       (Ollama ignores the key value, but the client needs a non-empty string)
    #
    # Requires the `openai` package:  pip install openai
    # ---------------------------------------------------------------------------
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
    else:
        print("[labels] c-TF-IDF (set LLM_API_KEY to enable LLM labels)")

    umap_model = UMAP(n_neighbors=15, n_components=5, min_dist=0.0,
                      metric="cosine", random_state=RANDOM_STATE)

    def fit_one(wdocs: list, wemb, tag: str, title: str) -> dict:
        """Fit BERTopic on one subset and write all outputs; return summary dict."""
        out = ROOT / tag
        out.mkdir(parents=True, exist_ok=True)
        n = len(wdocs)
        print(f"\n===== {title}  ({n} events) -> {out} =====")

        if n < MIN_TOPIC_SIZE:
            print(f"[skip] fewer than {MIN_TOPIC_SIZE} events, no topics possible")
            return {"werk": title, "events": n, "skipped": True, "folder": tag}

        model = BERTopic(
            embedding_model=None,  # use precomputed embeddings only
            umap_model=umap_model,
            min_topic_size=MIN_TOPIC_SIZE,
            vectorizer_model=CountVectorizer(stop_words=STOP_WORDS),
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
            hide_annotations=True, custom_labels=False,
            width=1100, height=750,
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
            top_topics.append({
                "topic": row.Topic,
                "name": row.Name,
                "count": int(row.Count),
            })

        return {
            "werk": title,
            "events": n,
            "skipped": False,
            "n_topics": n_topics,
            "noise": round(noise, 4),
            "top_topics": top_topics,
            "folder": tag,
        }

    summary = []  # for the aggregate + JSON

    # ---- combined corpus first (all werke, all years) ----
    combined = fit_one(docs, embeddings, "year-all_werk-all", "COMBINED (alle)")
    summary.append(combined)

    # ---- then one run per werk (largest first) ----
    order = sorted(set(werke), key=lambda w: -werke.count(w))
    for werk in order:
        mask = np.array([w == werk for w in werke])
        wdocs = [d for d, m in zip(docs, mask) if m]
        wemb = embeddings[mask]
        summary.append(fit_one(wdocs, wemb, f"year-all_werk-{_safe(werk)}", werk))

    (ROOT / "aggregate_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    build_aggregate(summary)
    print(f"\n[done] aggregate -> {AGGREGATE}")


def build_aggregate(summary: list) -> None:
    """Vertically stacked cards: one per werk, showing its documents map."""
    cards = []
    for s in summary:
        # subcategory distribution, if any data source exists for this werk
        subcats = load_subcats(s["werk"])
        if subcats:
            total = sum(c for _, c in subcats)
            bars = "".join(
                f"<div class='srow'><span class='sname'>{cat}</span>"
                f"<span class='sbar'><span class='sfill' "
                f"style='width:{100 * c / total:.1f}%'></span></span>"
                f"<span class='sval'>{c}</span></div>"
                for cat, c in subcats)
            sub_html = (f"<div class='subcats'><div class='subhead'>"
                        f"Unterkategorien ({total})</div>{bars}</div>")
        else:
            sub_html = ""

        if s.get("skipped"):
            body = (f"<p class='skip'>{s['events']} events &mdash; below "
                    f"{MIN_TOPIC_SIZE}, no topics fit.</p>")
        else:
            meta = (f"<div class='meta'>{s['events']} events &middot; "
                    f"{s['n_topics']} topics &middot; {s['noise']:.1%} noise</div>")
            body = (meta
                    + f"<iframe src='{s['folder']}/documents_map.html'></iframe>")

        cards.append(
            f"<div class='card'><h3>{s['werk']}</h3>{sub_html}{body}</div>")

    html = f"""<!DOCTYPE html>
<html lang='de'><head><meta charset='utf-8'>
<title>Documents map per Foerderwerk (all years)</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px; background:#111; color:#eee; }}
  h1 {{ font-size: 22px; }}
  h2 {{ font-size: 14px; color:#999; font-weight: 400; }}
  .card {{ background:#1d1d1d; border:1px solid #333; border-radius:8px; padding:12px; margin-bottom: 20px; }}
  .card h3 {{ margin: 0 0 4px; font-size: 17px; }}
  .meta {{ color:#bbb; font-size: 12px; margin-bottom: 8px; }}
  .skip {{ color:#c77; font-style: italic; font-size: 13px; }}
  .subcats {{ margin: 6px 0 10px; font-size: 12px; }}
  .subhead {{ color:#9cf; margin-bottom: 4px; font-weight: 600; }}
  .srow {{ display: flex; align-items: center; gap: 6px; margin: 2px 0; }}
  .sname {{ width: 110px; color:#ccc; flex: 0 0 auto; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .sbar {{ flex: 1 1 auto; background:#2a2a2a; height: 10px; border-radius: 3px; overflow: hidden; }}
  .sfill {{ display: block; height: 100%; background:#4a9eff; }}
  .sval {{ width: 30px; text-align: right; color:#bbb; flex: 0 0 auto; }}
  iframe {{ width:100%; height: 780px; border: none; background:#fff; border-radius:4px; }}
</style></head><body>
<h1>BERTopic &mdash; documents map per Foerderwerk</h1>
<h2>All years aggregated &middot; generated {pd.Timestamp.now():%Y-%m-%d %H:%M}</h2>
{''.join(cards)}
</body></html>"""
    AGGREGATE.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--aggregate-only":
        summary = json.loads((ROOT / "aggregate_summary.json").read_text(encoding="utf-8"))
        build_aggregate(summary)
        print(f"[done] aggregate rebuilt -> {AGGREGATE}")
    else:
        main()
