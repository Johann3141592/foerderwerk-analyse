# 01_werk_werk — thematische Ähnlichkeit der Förderwerke

Unipartites Netz: **jeder Knoten ist ein Förderwerk**, jede Kante drückt aus, wie
ähnlich sich zwei Werke thematisch sind.

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `Id` / `Label` | `werk|NAME` / Name |
| `color` | eigene Farbe je Werk (Hex) |
| `n_events` | Anzahl Events des Werks |
| `n_buzzwords` | wie viele der 20 Buzzwords es mind. einmal erwähnt |
| `start_jahr` / `end_jahr` | Zeitraum der Events |

## Kanten (`edges.csv`)
| Spalte | Bedeutung |
|---|---|
| `Weight` | **Kosinus-Ähnlichkeit** der Buzzword-Zählvektoren (0..1) |
| `n_shared` | Anzahl gemeinsam erwähnter Buzzwords |
| `shared_buzzwords` | Liste der gemeinsamen Buzzwords |

- Typ: **Undirected**. Kantendicke ∝ `Weight`.
- Farbe/Layout: `color` übernehmen oder nach Modularity färben.

## Was man sieht
Cluster von Werken, die ähnliche Themenspektren anbieten (z. B. FES ↔ Rosa ↔ Naumann
nahe beieinander, konfessionelle Werke separat).

## Hinweis (Normalisierung)
Weil die Buzzwords `Arbeit`, `Bildung` und `Kultur` von praktisch **allen** Werken
erwähnt werden, ist `n_shared` fast immer 20 und alle Kosinus-Werte sind hoch
(~0.9). Der eigentliche Unterschied steckt in der **Verteilung der Häufigkeiten**
(Kosinus). Für schärferen Kontrast diese drei Breitband-Buzzwords in `buzzwords.py`
temporär auskommentieren und neu erzeugen.
