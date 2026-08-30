# 04_buzzword_zeit — Themenwandel über die Zeit

Bipartites Netz: **Buzzword-Knoten** und **Jahr-Knoten** (2015–2027); jede Kante =
ein Buzzword wird in dem Jahr erwähnt.

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `type` | `buzzword` (orange) oder `jahr` (teal) |
| `n_events` | Gesamtzahl |
| `n_2015` … `n_2027` | **nur Buzzwords:** Events je Jahr — als Größe/Filter nutzbar |

## Kanten (`edges.csv`)
| Spalte | Bedeutung |
|---|---|
| `Weight` | Events, die das Buzzword in dem Jahr erwähnen |

- Typ: **Undirected**.

## Was man sieht
Wann welches Thema auftaucht oder abebbt (z. B. Klima steigt, KI ab 2023). Drei Wege:
1. Nach `jahr`-Knoten filtern (nur ein Jahr zeigen),
2. `n_YYYY`-Spalten als Knotengröße (Animation/Dynamik),
3. Kanten nach Jahr einfärben.

## Hinweis
2015–2017 sind nur dünn besetzt (wenige Events), 2027 sind 5 vorausdatierte Events.
