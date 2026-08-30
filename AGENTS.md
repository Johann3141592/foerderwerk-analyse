# AGENTS.md

Projekt: **Topic- und Netzwerk-Analyse der Veranstaltungen der deutschen
Begabtenförderungswerke** (Studienstiftung, Böll, Naumann, FES, Rosa-Lux, u. a.).

Zwei Analyse-Stränge, dieselben Rohdaten:

1. **Topic-Analysis (BERTopic)** — `topic_analysis_bertopic.ipynb`, `run_all_werke.py`,
   `run_stusti_smp.py`, `fetch_stusti_categories.py`. Ergebnisse in `results/`.
2. **Netzwerk-Analyse (Gephi)** — Pipeline in `scripts/`, Exporte in `output/gephi/`
   (+ Buzzword-Plots in `output/plots/`).

## Wichtige Konventionen

- **Rohdaten:** `data/events.csv` (zum Analysieren) bzw. `data/events.db` (die Scraper
  schreiben in die SQLite-DB und exportieren danach die CSV). Details: `data/README.md`.
- **Pfade:** `paths.py` im Root ist die *einzige* Stelle für Daten-/Ausgabepfade der
  Pipeline. Die Scripte in `scripts/` importieren sie über
  `sys.path.insert(0, parents[2])` und laufen dadurch unabhängig vom Startverzeichnis.
- **Keine hartcodierten absoluten Pfade** in Scripten/Notebooks — Pfade sind relativ zum
  Repo-Root (z. B. `data/events.csv`).
- **Buzzwords:** `buzzwords.py` (20 breite Begriffe) und `topics.py` (~65 feine
  Themenklassen, Regex auf normalisiertem Text). Neue Themen → hier erweitern.
- **Scraper sind idempotent** (`INSERT OR IGNORE`, Dedup) und teils resumable (Caches in
  `data/cache/`). Sie dürfen mehrfach laufen, ohne zu verdoppeln.

## Workflow (üblich)

```bash
# Daten beschaffen / erweitern (siehe scripts/README.md „offene Punkte")
python scripts/scrape/scrape_foerderwerke.py
python scripts/process/consolidate.py
python scripts/process/enrich.py
python scripts/export/export_gephi.py          # + build_*_cooccurrence.py
python scripts/export/plot_buzzwords.py

# Topic-Analysis
python run_all_werke.py                         # BERTopic je Förderwerk -> results/
```

## Setup & Befehle

- `uv sync` (oder `pip install -r requirements.txt` für CPU-only/JupyterHub).
- Topic-Analysis-Notebook: `uv run jupyter lab topic_analysis_bertopic.ipynb`.
- Pipeline-Pakete (`requests`, `beautifulsoup4`, `matplotlib`, `PyMuPDF`) sind in
  `pyproject.toml`/`requirements.txt` enthalten (siehe `scripts/README.md`).
- Es gibt **keine Test-Suite**; Scripte werden einzeln ausgeführt und über ihre
  Konsolenausgabe geprüft.

## Hinweise für Agenten

- Beim Bearbeiten von Scripten die `parents[2]`-Importstruktur **nicht** aufbrechen
  (sonst findet `paths.py` nicht mehr).
- Änderungen an `buzzwords.py`/`topics.py` erfordern einen Neu-Lauf von
  `enrich.py` + `export_gephi.py`/`build_*.py`, sonst sind die Gephi-Exporte veraltet.
- Ergebnisse in `results/` und Exporte in `output/` sind **generiert** und dürfen
  überschrieben werden; `data/` und `scripts/` nicht ohne Absprache.
- **Keine Geheimnisse/API-Keys committen.** Der LLM-Key wird nur als Env-Var gelesen.
  Jede Nutzerin/jeder Nutzer setzt einen **eigenen** Key (`LLM_API_KEY`), und es ist
  bewusst **kein fester Anbieter** eingebaut: `LLM_BASE_URL`/`LLM_MODEL` machen es zu
  jeder OpenAI-kompatiblen API — z. B. DeepSeek (Default), OpenAI, oder ein **lokal
  gehostetes Open-Weight-LLM** (z. B. via Ollama, `LLM_BASE_URL=http://localhost:11434/v1`).
