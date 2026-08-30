# 02_buzzword_buzzword — semantische Ko-Occurrence

Unipartites Netz: **jeder Knoten ist ein Buzzword**, jede Kante bedeutet „kommen im
selben Event gemeinsam vor".

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `Id` / `Label` | `buzzword|LABEL` / Label |
| `n_events` | in wie vielen Events erwähnt |
| `n_werke` | in wie vielen Förderwerken erwähnt |

## Kanten (`edges.csv`)
| Spalte | Bedeutung |
|---|---|
| `Weight` | Anzahl gemeinsamer Events |
| `jaccard` | Jaccard-Index (shared / union), 0..1 |

- Typ: **Undirected**. Kantendicke ∝ `Weight`.
- Farbe: **Modularity-Klasse** (Cluster erkennen); Größe ∝ `n_events`.

## Was man sieht
Themencluster: z. B. Klima ↔ Energie ↔ Nachhaltigkeit, Krieg ↔ Demokratie ↔ Europa.
`jaccard` normalisiert für sehr häufige vs. seltene Buzzwords.
