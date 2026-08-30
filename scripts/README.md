# scripts/ — die Daten-Pipeline (scrapen → aufbereiten → exportieren)

Drei Stufen, gespiegelt in drei Unterordnern:

```
scrape/   Rohdaten beschaffen (Web-Scraping → data/events.db + data/events.csv)
process/  bereinigen + anreichern (Duplikate, Buzzwords, Stusti-Netz)
export/   Gephi-CSVs + Plots erzeugen (output/gephi/, output/plots/)
```

Alle Scripte importieren `paths.py` (im Projekt-Root) über den Trick
`sys.path.insert(0, parents[2])` — sie funktionieren also unabhängig davon, von wo
sie gestartet werden. `paths.py` ist die **einzige** Stelle, an der Pfade definiert
sind (`data/`, `output/`, Caches). Das gemeinsame Vokabular der Buzzwords steht in
`buzzwords.py` (20 breite Begriffe), die feineren Themenklassen in `topics.py` (~65).

## scrape/ — Datenbeschaffung

| Script | Quelle | Beschreibung |
|---|---|---|
| `scrape_foerderwerke.py` | Live (11 Quellen) | Haupt-Scraper. JSON-APIs (Naumann, ELES, Villigst, Avicenna) + HTML (Böll, FES, Rosa-Lux, HSS, Böckler, Cusanus) + Stusti-PDFs. `python scripts/scrape/scrape_foerderwerke.py [quelle …]` |
| `scrape_wayback.py` | Wayback | Rekonstruiert vergangene Events aus archivierten Listen (`boell`, `fes`, `rosalux`). `python scripts/scrape/scrape_wayback.py boell` |
| `scrape_wayback_small.py` | Wayback | Die „kleinen" Werke (ELES, Böckler, Villigst, Cusanus, HSS) über archivierte Detailseiten. |
| `scrape_studienstiftung_archive.py` | Stusti Live-API | Events aus `list` + `archive`, lädt Beschreibungen der Detailseiten (resumable). |
| `scrape_studienstiftung_kalender.py` | Stusti Live + Wayback | Beschreibungstexte aus dem öffentlichen Kalender nachladen/matcht auf bestehende Events. |
| `scrape_studienstiftung_match.py` | — | Fuzzy-Match der PDF-Titel an die Archiv-Events (füllt `beschreibung`/`datum`). |
| `scrape_avicenna_categories.py` | Avicenna WP-API | Avicenna-Events kategoriebasiert statt per Titelfilter (ersetzt den Altbestand). |
| `scrape_boell_descriptions.py` | Wayback | Böll-Wayback-Events: Beschreibungen aus den `og:description` der Detailseiten nachladen. |
| `boell_retry_loop.py` | — | Wrapper: startet `scrape_boell_descriptions.py` immer wieder, bis archive.org nicht mehr rate-limitiert. |

Alle Scraper sind **idempotent**: `INSERT OR IGNORE` + URL/Titel-Dedup, sodass man sie
beliebig oft laufen lassen kann. Die Böll/FES/Rosa-Lux-Wayback-Scraper sind zusätzlich
**resumable** (JSON-Cache in `data/cache/`).

## process/ — bereinigen + anreichern

| Script | Was es tut |
|---|---|
| `consolidate.py` | Echte Duplikate (gleiches Werk + Titel + Datum + URL) aus `events.db` entfernen. |
| `enrich.py` | Buzzwords (Titel+Beschreibung), Stusti-Tags (ID→Label) und `disziplin` je Event in die Tabelle `enrichment` + `data/enrichment.csv` schreiben. |
| `stusti_network.py` | Studienstiftung-Netzwerk (Orte ↔ Programmlinien) → `output/gephi/akademieorte/`. |
| `stusti_akademieorte.py` | Attribut-Tabelle `stusti_akademieorte.csv` (eine Zeile pro Ort). |

## export/ — Gephi + Plots

| Script | Ausgabe |
|---|---|
| `export_gephi.py` | `output/gephi/alle_foerderwerke/gephi_nodes.csv` + `gephi_edges.csv` (Werk–Event–Buzzword/Thema). |
| `build_analysis_networks.py` | `output/gephi/analyse/01…06/` (Werk↔Werk, Buzzword↔Buzzword, …). |
| `build_buzzword_cooccurrence.py` | `output/gephi/analyse/07_buzzword_cooccurrence/` (Co-Word je Werk). |
| `build_topic_cooccurrence.py` | `output/gephi/analyse/08_topics_cooccurrence/` (feinere Themen, je Werk). |
| `plot_buzzwords.py` | `output/plots/*.png` (Heatmap, Themen-Balken, Zeitreihe, Abdeckung). |

Typische Reihenfolge nach neuem Scrapen:

```bash
python scripts/scrape/scrape_foerderwerke.py       # oder scrape_wayback.py …
python scripts/process/consolidate.py
python scripts/process/enrich.py
python scripts/process/stusti_network.py
python scripts/process/stusti_akademieorte.py
python scripts/export/export_gephi.py
python scripts/export/build_analysis_networks.py
python scripts/export/build_buzzword_cooccurrence.py
python scripts/export/build_topic_cooccurrence.py
python scripts/export/plot_buzzwords.py
```

## Abhängigkeiten

Alle Pakete (Notebooks + Pipeline) stehen in `pyproject.toml` bzw. `requirements.txt` —
ein einziges `uv sync` (oder `pip install -r requirements.txt`) installiert alles,
inklusive `requests`, `beautifulsoup4`, `matplotlib` und `PyMuPDF` für die
Scrape-/Process-/Export-Scripte. (`PyMuPDF` nur für die Studienstiftung-PDF-Titel in
`scrape_foerderwerke.py`.)

## Stand & offene Punkte (weiter scrapen)

Aktueller Datenstand (aus `events_per_werk.csv`): Naumann ~2546, Studienstiftung ~1846,
Böll ~1383, Rosa-Lux ~802, FES ~249, Villigst ~203, Avicenna ~219; HSS/Böckler/ELES/Cusanus
je <10 (zu klein für belastbare Analysen).

Noch offen (Details in `scrape_wayback.py`-Docstrings):

1. **Böll-Lücken füllen** (2019, 2022, 2023, 2025 fehlen teils):
   `python scripts/scrape/scrape_wayback.py boell` — der Parser ist verifiziert, die
   Lücken lagen am Rate-Limit der Wayback CDX (mit VPN stabiler).
2. **Rosa-Lux nachholen**: `python scripts/scrape/scrape_wayback.py rosalux`
   (war komplett rate-limitiert; ~600 archivierte Detailseiten zu erwarten).
3. **Kleine Werke** (ELES, Böckler, Villigst, Cusanus, HSS):
   `python scripts/scrape/scrape_wayback_small.py` — sehr sanft (WORKERS=2, 0.6 s).
4. **Beschreibungen nachladen**: `python scripts/scrape/scrape_boell_descriptions.py`
   (bzw. `boell_retry_loop.py` für den Dauerlauf bei 429).

Hinweise: `web.archive.org` rate-limitiert ohne VPN hart (CDX 60/min, `/web/` ~600/min,
1 h Firewall bei 429). Studienstiftung-Detailseiten sind öffentlich, aber auch dort
sind Pausen eingebaut (`MIN_INT` in den Scripten).

**Plot-Kosmetik** (in `plot_buzzwords.py` offen): Zeitreihen an Jahreslücken brechen
(NaN einfügen statt durchverbinden) + eine Datenabdeckungs-Matrix (Werk × Jahr)
visualisieren, damit Lücken nicht als Kontinuität erscheinen.
