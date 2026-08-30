# Topic- & Netzwerk-Analyse der Förderwerk-Veranstaltungen

Analyse der Veranstaltungen der deutschen **Begabtenförderungswerke** (Studienstiftung,
Heinrich-Böll, Friedrich-Naumann, Friedrich-Ebert, Rosa-Luxemburg, Villigst, ELES,
Avicenna u. a.) — auf **denselben Rohdaten** in zwei Strängen:

1. **Topic-Analysis** (BERTopic): Welche Themen behandeln die Veranstaltungen der Werke?
2. **Netzwerk-Analyse** (Gephi): Wie hängen Werke, Orte, Themen und Buzzwords zusammen?

## Repository-Layout

```
data/                    Rohdaten (events.csv, events.db, Anreicherung, Caches)  [data/README.md]
scripts/                 Daten-Pipeline: scrape/ + process/ + export/            [scripts/README.md]
  scrape/                Web-Scraper (Live, Wayback, PDF)
  process/               bereinigen (Duplikate, Enrichment, Stusti-Netz)
  export/                Gephi-CSVs + Buzzword-Plots
output/gephi/            Gephi-Exporte (Netzwerke + je README)                    [output/gephi/README.md]
output/plots/            Buzzword-Diagramme
results/                 BERTopic-Ergebnisse (je Förderwerk)                      [results/README.md]
artifacts/               Caches (Embeddings etc.)

topic_analysis_bertopic.ipynb   BERTopic-Pipeline im Notebook (Filter: Jahr/Werk)
run_all_werke.py                BERTopic je Förderwerk + aggregate.html
run_stusti_smp.py               StuSti: SmP vs. sonstige Programme
fetch_stusti_categories.py      StuSti-Kategorien aus der Kalender-API ziehen

paths.py                 zentrale Pfad-Auflösung (von allen Scripten importiert)
buzzwords.py / topics.py Buzzword-/Themen-Definitionen (Regex)
```

Die Daten stammen aus den Websites/APIs der Förderwerke (teils über die Wayback Machine
rekonstruiert). Herkunft, Dateiformate und **wie weitergescraped wird**, steht in
`data/README.md` und `scripts/README.md`.

## Schnellstart — Topic-Analysis

```bash
uv sync                                     # oder: pip install -r requirements.txt
uv run jupyter lab topic_analysis_bertopic.ipynb
```

Oder als Script (ein Lauf pro Förderwerk, aggregiert über alle Jahre):

```bash
python run_all_werke.py
# öffne results/aggregate.html (am besten via: python -m http.server)
```

Topic-Labels sind per Default c-TF-IDF-Keywords (kein Key nötig). Für **menschenlesbare
Labels** setzt du einen **eigenen** LLM-Key — es ist bewusst kein Anbieter festgelegt,
jede OpenAI-kompatible API geht (auch ein lokal gehostetes Open-Weight-LLM):

```bash
# DeepSeek (Default für base_url/model)
export LLM_API_KEY=sk-...

# OpenAI
export LLM_API_KEY=sk-... LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=gpt-4o-mini

# lokales Open-Weight-LLM via Ollama (OpenAI-kompatibler Endpoint)
export LLM_API_KEY=ollama LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3.1
```

Dafür ist zusätzlich das Paket `openai` nötig: `pip install openai`.

## Schnellstart — Netzwerk-Analyse (Gephi)

Die fertigen Netze liegen in `output/gephi/` (Import-Anleitung je Unterordner-`README.md`).
Nach neuem Scrapen neu erzeugen:

```bash
python scripts/process/consolidate.py
python scripts/process/enrich.py
python scripts/export/export_gephi.py
python scripts/export/build_analysis_networks.py
```

Pipeline-Abhängigkeiten sind in `pyproject.toml` / `requirements.txt` enthalten
(`uv sync` bzw. `pip install -r requirements.txt` installiert alles).

## Mitmachen / Konventionen

Siehe `AGENTS.md` (Projektübersicht + Workflow für Agenten) und die `README.md` in den
Unterordnern.
