# data/ — Rohdaten der Förderwerk-Veranstaltungen

Dieser Ordner enthält die **veranstaltungsbezogenen Rohdaten** der 13 deutschen
Begabtenförderungswerke (Studienstiftung, Friedrich-Naumann, Heinrich-Böll,
Friedrich-Ebert, Rosa-Luxemburg, Villigst, Hanns-Seidel, Hans-Böckler, ELES,
Cusanuswerk, Avicenna). Sie sind die Grundlage für **beide** Analyse-Stränge dieses
Projekts: die Topic-Analysis (BERTopic, `topic_analysis_bertopic.ipynb` /
`run_all_werke.py`) und die Netzwerk-Analyse (Gephi, `output/gephi/`).

## Woher die Daten kommen

Alle Events werden per Web-Scraping gesammelt (Scripte in `scripts/scrape/`), und zwar
aus vier Quellentypen:

| Quellentyp | Werke | Beschreibung |
|---|---|---|
| **Live-JSON-APIs** | Studienstiftung, Naumann, ELES, Villigst, Avicenna | offizielle Kalender-/Post-APIs |
| **Live-HTML** | Böll, FES, Rosa-Lux, HSS, Böckler, Cusanus | server-gerendertes HTML, geparst mit BeautifulSoup |
| **Wayback Machine** | Böll, FES, Rosa-Lux (+ kleine Werke) | archivierte alte Listen/Detailseiten via `web.archive.org` |
| **PDFs** | Studienstiftung | Titel aus den „Veranstaltungsverzeichnis"-PDFs 2021–2025 |

Die genaue Herkunft jeder Zeile ist in der Spalte `quelle` kodiert
(`jsonapi`, `tribe-api`, `wp-rest`, `html`, `wayback`, `kalender`, `pdf`).
Wie weitergescraped wird, steht in [`../scripts/README.md`](../scripts/README.md).

## Dateien im Detail

### `events.csv` — die zentrale Event-Tabelle
Eine Zeile = ein Event. Spalten:

| Spalte | Bedeutung |
|---|---|
| `werk` | Name des Förderwerks |
| `titel` | Veranstaltungstitel |
| `beschreibung` | Beschreibungstext (nicht überall vorhanden) |
| `datum` / `datum_ende` | Start-/Enddatum, ISO `YYYY-MM-DD` |
| `url` | Quell-URL der Detailseite |
| `quelle` | Scraping-Quelle (s. o.) |

Derzeit ~7.277 Events. **Das ist die Datei, die beide Notebooks/Scripte laden.**

### `events.db` — die SQLite-Datenbank (kanonischer Speicher)
Dieselben Daten wie `events.csv`, aber als SQLite. Die Scraper schreiben **hierher**
(nicht in die CSV); die CSV wird am Ende jedes Scraper-Laufs neu aus der DB exportiert.
Enthält zusätzlich die Tabelle `enrichment` (siehe unten), die `enrich.py` anlegt.

> Faustregel: Wer nur **lesen/analysieren** will, nimmt `events.csv`. Wer **weiterscrapen**
> will, arbeitet mit `events.db` (die Scraper lesen/schreiben die DB und überschreiben
> danach die CSV).

### `enrichment.csv` — die Anreicherungs-Tabelle
Eine Zeile pro Event (`event_rowid` = `rowid` aus `events.db`). Spalten:
`buzzwords` (welche der 20 Buzzwords im Titel+Beschreibung vorkommen),
`themen` (offizielle Studienstiftung-Tags), `disziplin` (rohes `discipline`-Feld der
Stusti-API, meist „Offen für alle"). Erzeugt von `scripts/process/enrich.py`.
Dient als Input für den Gephi-Export.

### `events_per_werk.csv`
Kompakte Übersicht: wie viele Events jedes Werk hat (`werk,events`). Schnelle
Überprüfung der Datenabdeckung.

### `studienstiftung_programmlinien.csv`
Verteilung der Studienstiftung-Events auf Programmlinien (`kategorie,events`):
Akademie, Sprachkurs, SmP/gemeinsam, Kolleg, Berufsorientierung, … plus `TOTAL`.
Wird von `run_all_werke.py` für die Unterkategorie-Balken im `aggregate.html` genutzt.

### `studienstiftung_gruppen.csv`
Grobere Gruppierung derselben Stusti-Events: Akademien, Kollegs, SMPs, Anderes.

### `cache/` — resumable Scraper-Caches
Damit ein unterbrochener Scrape-Lauf nicht von vorn beginnen muss, speichern die
Scraper bereits geholte Inhalte als JSON. Kann gefahrlos gelöscht werden (erzwingt
dann ein komplettes Neuladen).

| Datei | Wofür |
|---|---|
| `studienstiftung_live_cache.json` | Beschreibungen der Stusti-Live-API, keyed by `sdv_uid` |
| `studienstiftung_wayback_cache.json` | Beschreibungen archivierter Stusti-Detailseiten |
| `stusti_tag_map.json` | Mapping Tag-ID → Label (aus den Detailseiten) |
| `boell_wayback_descriptions_cache.json` | Böll-Wayback-Beschreibungen, keyed by Event-Slug |
