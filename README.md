# Unsupervised Topic Analysis (from scratch)

Two notebooks on the same dataset:

| notebook | what it is |
|----------|------------|
| `topic_analysis.ipynb` | the pipeline built **by hand**, step by step — the main one |
| `topic_analysis_bertopic.ipynb` | the same job in ~5 cells via **BERTopic**, for comparison |

## The hand-built pipeline

`topic_analysis.ipynb` builds a topic-modeling pipeline for social-media data
**by hand** — no BERTopic — so every step is explicit and controllable:

```
load & clean  →  embeddings  →  UMAP  →  HDBSCAN  →  c-TF-IDF + LLM labeling  →  viz  →  evaluation
```

- **Embeddings:** `all-MiniLM-L6-v2` via `sentence-transformers`, MPS-accelerated on Apple Silicon.
- **Clustering:** UMAP (5D for clustering, 2D for viz) + HDBSCAN.
- **Labeling:** class-based TF-IDF (c-TF-IDF) for keywords, then a local **Ollama** LLM
  (`gemma3:12b`) turns keywords + representative tweets into a human label via structured JSON output.
- **Caching:** expensive steps (embeddings, UMAP) are written to `artifacts/` so a kernel
  restart doesn't recompute them.

## Setup

Requires [`uv`](https://docs.astral.sh/uv/) and a running [Ollama](https://ollama.com).

```bash
# 1. Install dependencies (creates .venv with Python 3.12)
uv sync

# 2. Pull the LLM used for topic labeling
ollama pull gemma3:12b

# 3. Launch Jupyter
uv run jupyter lab topic_analysis.ipynb
```

Then **Run All**. Thanks to `artifacts/` caching, only the first run pays the full
embedding + UMAP cost; subsequent runs after a kernel restart are fast.

## Running on a JupyterHub

For hubs that clone this repo and install with plain pip (no `uv`), use `requirements.txt`:

```bash
pip install -r requirements.txt
```

It targets **Python 3.12** and pins **CPU-only torch**, which is what keeps the image
buildable. A plain `torch` requirement resolves to the CUDA build on Linux and drags in
~2 GB of `nvidia-*` runtime packages that a GPU-less hub never uses:

| | packages | download |
|---|---:|---:|
| plain `torch` | 104 | ~2975 MB |
| `torch==2.13.0+cpu` | 85 | **~444 MB** |

The `+cpu` tag is load-bearing — a bare `torch` alongside `--extra-index-url` lets pip take
the CUDA wheel from PyPI anyway. See the comments in `requirements.txt` for the details and
for the numpy/Python-version caveat.

Three things behave differently there than on a local machine:

- **No Ollama.** `topic_analysis.ipynb` §5 falls back to the committed
  `artifacts/cluster_labels.json` and never calls the LLM, so it runs fine.
  `topic_analysis_bertopic.ipynb` needs no LLM at all — prefer it on a hub.
- **Precomputed embeddings.** `topic_analysis_bertopic.ipynb` ships with its embeddings,
  its 2-D projection and the corpus itself (~19 MB in `artifacts/`), so a hub run does no
  encoding and no dataset download. Only the UMAP inside BERTopic still fits, which takes
  seconds. The hand-built notebook's caches are *not* committed — run that one locally.
- **Thread oversubscription.** torch and OpenBLAS size their thread pools from the host's
  core count, not the container's cgroup quota, so dozens of threads end up fighting over a
  fraction of a core. Measured effect: ~3 documents/second on a hub against ~96 on a single
  laptop core. Both notebooks now detect the real limit and cap the pools — the setup cell
  prints `usable cores: N`, which is worth a glance if anything still runs slowly.

### Troubleshooting: `LookupError: ContextVar 'shell_parent'`

If a cell dies mid-download with a `LookupError` on `shell_parent` or `parent_header`, that is
not a download failure — it is the progress bar crashing. `huggingface_hub`'s Xet transfer
reports progress from a background thread; `tqdm`'s widget bars try to send a comm message from
there, and ipykernel's context variables are only bound on the main thread.

Both notebooks now set these at the top of the setup cell, before any HF import:

```python
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
```

If you hit the same crash from another library's bars, `TQDM_DISABLE=1` in the kernel
environment turns off all of them.

> ⚠️ `cluster_labels.json` maps **cluster ids** to labels, with nothing tying it to the run that
> produced them. UMAP and HDBSCAN are only deterministic for a fixed platform and library set, so
> after a cold recompute on different hardware the ids may not line up and labels can silently
> attach to the wrong clusters. If §5's labels look implausible, delete the file and either
> relabel with Ollama or read the c-TF-IDF terms directly. The BERTopic notebook is immune —
> it derives its names from the keywords of the run in front of you.

## The BERTopic comparison

`topic_analysis_bertopic.ipynb` runs the identical dataset through BERTopic, which packages
exactly the same steps (embeddings → UMAP → HDBSCAN → c-TF-IDF) behind one `fit_transform`.
It exists to show the trade-off — and for its four built-in Plotly views, which would each be
an afternoon of hand-written charting:

```python
model.visualize_documents()   # every tweet as a point, colored by topic
model.visualize_barchart()    # top c-TF-IDF terms per topic
model.visualize_hierarchy()   # dendrogram over topic embeddings
model.visualize_heatmap()     # topic-to-topic similarity matrix
```

No Ollama needed — BERTopic names topics from their keywords instead of via an LLM.

```bash
uv run jupyter lab topic_analysis_bertopic.ipynb
```

## Notes

- **Hardware:** tuned for a Mac M1 (32 GB). `sentence-transformers` uses the MPS backend
  automatically when available; falls back to CPU otherwise.
- **Model swap:** the Ollama model is a variable (`OLLAMA_MODEL`) at the top of the notebook.
- **Clearing the cache:** delete `artifacts/` to force a full recompute.

## Layout

```
pyproject.toml                   # uv-managed project + deps
topic_analysis.ipynb             # the hand-built pipeline (sectioned by Markdown headers)
topic_analysis_bertopic.ipynb    # the same job via BERTopic + its four visualizations
artifacts/                       # cached embeddings (*.npy) and intermediate frames (*.parquet)
```

Both notebooks share `artifacts/raw.parquet`; their embedding caches are separate files
(different models), so neither invalidates the other.
