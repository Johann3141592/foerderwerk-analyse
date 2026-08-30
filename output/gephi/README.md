# output/gephi/ — Netzwerk-Analyse (Gephi-Exporte)

Ergebnisse der **Netzwerk-Analyse** der Förderwerk-Veranstaltungen. Alle CSVs sind
UTF-8 und lassen sich direkt in [Gephi](https://gephi.org) importieren (Nodes-Tabelle
mit Spalte `Id`, Edges-Tabelle mit `Source`/`Target`/`Weight`).

Jeder Unterordner hat eine eigene `README.md` mit Knoten-/Kantenschema, Gephi-Import-
Anleitung und Ideen für alternative Ausprägungen. Hier nur die Übersicht:

| Ordner | Netz | Kurzbeschreibung |
|---|---|---|
| `alle_foerderwerke/` | Werk – Event – Buzzword/Thema | **Hauptnetz**, multi-relational (4 Knotentypen, 4 Kantentypen) über alle 11 Werke. |
| `akademieorte/` | Orte ↔ Programmlinien | Studienstiftung: Veranstaltungsorte und Programmlinien (aggregiert). |
| `smp/` | Orte ↔ SmP-Events | „Stipendiaten machen Programm" (SmP): Einzel-Events statt Aggregate. |
| `analyse/` | 8 kuratierte Projektionen | Abgeleitete Netze (siehe unten). |

## analyse/ — die acht Projektionen

| Ordner | Netz | Frage |
|---|---|---|
| `01_werk_werk` | Werk↔Werk (Kosinus) | Welche Stiftungen ähneln sich thematisch? |
| `02_buzzword_buzzword` | Buzzword↔Buzzword | Welche Themen hängen zusammen? |
| `03_werk_buzzword` | Werk→Buzzword (bipartit) | Worauf fokussiert jedes Werk? |
| `04_buzzword_zeit` | Buzzword↔Jahr | Themenwandel über die Zeit? |
| `05_ort_buzzword` | Ort↔Buzzword | Regionale Schwerpunkte (Stusti)? |
| `06_event_thema` | Event→Thema (Stusti-Tags) | Feinere Themenstruktur? |
| `07_buzzword_cooccurrence` | Buzzword↔Buzzword je Werk | Semantik je Förderwerk (dynamisch). |
| `08_topics_cooccurrence` | Thema↔Thema je Werk | Feinere Semantik je Förderwerk (dynamisch). |

## Neu erzeugen

Die Netze werden aus `data/events.db` (+ `enrichment`-Tabelle) gebaut. Nach neuem
Scrapen (siehe `scripts/README.md`):

```bash
python scripts/export/export_gephi.py                 # alle_foerderwerke/
python scripts/export/build_analysis_networks.py      # analyse/01…06
python scripts/export/build_buzzword_cooccurrence.py  # analyse/07
python scripts/export/build_topic_cooccurrence.py     # analyse/08
```

`smp/` und `akademieorte/` entstehen über `scripts/process/stusti_network.py`
bzw. `stusti_akademieorte.py`.

`output/plots/` (daneben) enthält die Buzzword-Diagramme aus `scripts/export/plot_buzzwords.py`.
