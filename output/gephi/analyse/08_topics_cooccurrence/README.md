# 08_topics_cooccurrence — feinere Themen-Ko-Occurrence pro Förderwerk

Wie `07_buzzword_cooccurrence`, aber mit den **~63 feineren Themen-Klassen** aus
`topics.py` statt der 20 groben Buzzwords. Jeder Knoten ist ein Thema
(Äquivalenzklasse), jede Kante bedeutet „die beiden Themen kommen im selben
Event gemeinsam vor". Durch die feinere Aufteilung zeigt das Netz eine deutlich
bessere semantische Struktur — geeignet für Modularity-Cluster à la
SpiegelMining.

Themen werden direkt aus Titel + Beschreibung berechnet (nicht aus der
`enrichment`-Tabelle).

## Dateien (gleiche Struktur wie `07`)

| Datei | Inhalt |
|---|---|
| `nodes.csv` | 63 Themen global + `n_events_total`, `n_werke`, `n_<werk>`-Spalten |
| `per_werk/edges_<werk>.csv` | aggregierte Ko-Occurrence je Werk |
| `temporal/edges_events.csv` | Einzelverbindungen + `jahr`/`datum` + Werk-`Weight`/`jaccard` |
| `temporal/edges_yearly.csv` | nach Werk + Jahr aggregiert |
| `edges_alle_werke.csv` | kombiniertes Netz, Spalte `werk` |
| `edges_alle_werke_jahre_weight.csv` | Aggregat + `jahre`, `Weight` = fraction |
| `edges_alle_werke_jahre_jaccard.csv` | Aggregat + `jahre`, `Weight` = jaccard |
| `edges_union.csv` | Paar → `n_werke` (universell vs. werk-spezifisch) |

## Gewichts-Konventionen (identisch zu `07`)
- `Weight` = `n_cooccur / n_events_werk` — Anteil aller Events des Werks.
- `n_cooccur` = absolute gemeinsame Events.
- `jaccard` = `n_cooccur / (n_a + n_b - n_cooccur)` — Assoziationsstärke,
  unabhängig von der Worthäufigkeit. Für Werk-Vergleiche aussagekräftiger als
  `Weight`.

## Gephi-Workflow
1. **Ein Werk**: `nodes.csv` + `per_werk/edges_<werk>.csv` importieren →
   ForceAtlas2 (LinLog-Modus an) → nach Modularity-Klasse färben.
2. **Zeitliche Entwicklung + Werk-Unterschiede** (dein Fokus):
   `edges_alle_werke_jahre_weight.csv` importieren, `werk` als Partition
   einfärben, nach `werk` filtern, ForceAtlas2. `jahre`-Spalte zeigt, in welchen
   Jahren das Paar auftauchte; `fraction`/`jaccard` geben die Stärke.
3. **Dynamik**: `temporal/edges_events.csv` → Spalte `datum` als Zeitintervall,
   Timeline aktivieren.

## Caveats
- Wenige Themen bleiben breit (`Hochschule & Wissenschaft`, `Arbeit &
  Arbeitsmarkt`, `Geschichte & Erinnerung`) — das sind real dominante Themen,
  kein Regex-Fehler. Bei Bedarf in `topics.py` weiter aufsplitten.
- `Geschichte` matcht auch „story"-Verwendung (kulturelle Events), nicht nur
  Historie.
- Werke mit wenig Daten (Hanns-Seidel, Böckler, ELES, Cusanuswerk) haben
  entsprechend dünne Netze.

## Themen-Klassen ändern
`topics.py` editieren (`TOPICS`-Dict) → `python scripts/export/build_topic_cooccurrence.py`
neu ausführen.
