# results/ — Topic-Analysis-Ergebnisse (BERTopic)

Ergebnisse der **Topic-Analysis** auf den Förderwerk-Events, erzeugt von
`run_all_werke.py` und `run_stusti_smp.py` (Top-Level). Diese Ordner sind
**generiert** — nach einem erneuten Lauf werden sie überschrieben.

## Was hier liegt

| Ordner/Datei | Erzeugt von | Inhalt |
|---|---|---|
| `year-all_werk-all/` | `run_all_werke.py` | BERTopic über **alle** Werke & Jahre zusammen. |
| `year-all_werk-<werk>/` | `run_all_werke.py` | Ein Ordner pro Förderwerk (aggregiert über alle Jahre). |
| `stusti-smp/` | `run_stusti_smp.py` | Studienstiftung, nur „SmP/gemeinsam"-Events. |
| `stusti-sonstige/` | `run_stusti_smp.py` | Studienstiftung, alle übrigen Programmlinien. |
| `aggregate.html` | `run_all_werke.py` | Übersichtsseite: alle Werke untereinander mit eingebetteten Documents-Maps. |
| `stusti_smp_vs_sonstige.html` | `run_stusti_smp.py` | Side-by-side-Vergleich SmP vs. sonstige Programme. |
| `aggregate_summary.json` / `stusti_smp_vs_sonstige.json` | dito | Maschinenlesbare Zusammenfassung (Topic-Zahlen, Noise-Anteil). |

Jeder `year-all_werk-*`-Ordner enthält pro Lauf:

- `topic_info.csv` — Tabelle der gefundenen Topics (Topic-ID, Name, Größe, Top-Wörter).
- `documents_map.html` — alle Events als Punkte im 2-D-Embedding-Raum, eingefärbt nach Topic.
- `barchart.html` — Top-c-TF-IDF-Wörter je Topic.
- `hierarchy.html` — Dendrogramm der Topic-Ähnlichkeit.
- `heatmap.html` — Topic↔Topic-Ähnlichkeitsmatrix.

## Hinweise / Caveats

- Dateien mit `*_backup*` bzw. `*_broad*` im Namen sind **manuelle Sicherungen** bzw.
  experimentelle Varianten des jeweiligen HTML — sie werden von den Scripten nicht
  überschrieben, sind aber nicht „kanonisch".
- Die HTML-Seiten laden ihre Plotly-Plots **aus den jeweiligen Unterordnern**; die
  `aggregate.html` bettet die `documents_map.html` per `<iframe>` ein. Beides am besten
  über einen lokalen Webserver öffnen (sonst blockiert manche Browser die iframes):
  ```bash
  python -m http.server
  ```
- Topic-Labels sind per Default c-TF-IDF-Keywords. Für menschenlesbare Labels setzt man
  einen **eigenen** LLM-Key als Env-Var. Es ist **kein Anbieter festgelegt** — jede
  OpenAI-kompatible API geht (DeepSeek als Default, OpenAI, oder ein lokal gehostetes
  Open-Weight-LLM via Ollama). Konfiguration über `LLM_API_KEY` / `LLM_BASE_URL` /
  `LLM_MODEL` (Details im Kopf von `run_all_werke.py`); zusätzlich `pip install openai`.
- Die Embeddings aller Events werden **einmal** in `artifacts/embeddings_all.npy`
  gecacht (eine Zeile je Event, in derselben Reihenfolge wie `load_all()`).
