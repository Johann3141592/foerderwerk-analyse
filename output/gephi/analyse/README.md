# analyse — abgeleitete Analyse-Netzwerke

Acht kuratierte Netzwerke als Projektionen/Aggregate der Grunddaten
(`alle_foerderwerke`). Jedes in einem eigenen Unterordner mit `nodes.csv` +
`edges.csv` (UTF-8, Gephi-ready).

| Ordner | Netz | Knoten | Kanten | Frage |
|---|---|---|---|---|
| `01_werk_werk` | thematische Ähnlichkeit | 11 Werke | Werk↔Werk (Kosinus) | Welche Stiftungen ähneln sich? |
| `02_buzzword_buzzword` | semantische Ko-Occurrence | 20 Buzzwords | Buzzword↔Buzzword | Welche Themen hängen zusammen? |
| `03_werk_buzzword` | Themenprofil (bipartit) | 11 Werke + 20 Buzzwords | Werk→Buzzword | Worauf fokussiert jedes Werk? |
| `04_buzzword_zeit` | zeitliche Entwicklung | 20 Buzzwords + Jahre | Buzzword↔Jahr | Themenwandel über die Zeit? |
| `05_ort_buzzword` | regional (Stusti) | Orte + Buzzwords | Ort↔Buzzword | Regionale Schwerpunkte? |
| `06_event_thema` | Stusti-Tags (fein) | 51 Themen + Events | Event→Thema, Thema↔Thema | Feinere Themenstruktur? |
| `07_buzzword_cooccurrence` | Co-Word pro Werk | 20 Buzzwords | Buzzword↔Buzzword je Werk | Semantik je Förderwerk (dynamisch) |
| `08_topics_cooccurrence` | Co-Word pro Werk (fein) | 63 Themen | Thema↔Thema je Werk | Feinere Semantik je Förderwerk (dynamisch) |

## Konventionen (für alle)
- **Knotengröße** ∝ `n_events` (bzw. `n_werke`).
- **Kantendicke** ∝ `Weight`.
- **Farbe**: Spalte `color` (Hex) ist eine Empfehlung; `type` dient zum Partitionieren.
  Für unipartite Netze (01, 02, Thema-Cluster in 06) besser nach **Modularity-Klasse** färben.
- Layout: ForceAtlas2 oder Yifan Hu.

Neu erzeugen: `python scripts/export/build_analysis_networks.py`
(nach jeder Daten-Erweiterung, gemeinsam mit `enrich.py` + `export_gephi.py`).

`07` / `08` separat: `python scripts/export/build_buzzword_cooccurrence.py` bzw.
`python scripts/export/build_topic_cooccurrence.py`.
