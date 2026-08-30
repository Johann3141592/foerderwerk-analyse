# 03_werk_buzzword — Themenprofil je Förderwerk (bipartit)

Bipartites Netz: **Werk-Knoten** und **Buzzword-Knoten**; jede Kante = ein Werk
erwähnt ein Buzzword in seinen Events.

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `type` | `werk` (je eigene `color`) oder `buzzword` (orange) |
| `n_events` | Werk: Events gesamt; Buzzword: Events, die es erwähnen |
| `n_werke` | nur bei Buzzwords: in wie vielen Werken erwähnt |

## Kanten (`edges.csv`)
| Spalte | Bedeutung |
|---|---|
| `Weight` | Anzahl Events (absolut) |
| `share_pct` | Anteil an den Events des Werks in Prozent (normalisiert) |

- Typ: **Directed** (Werk → Buzzword).
- **Wichtig:** absolute `Weight` verzerrt durch die sehr unterschiedlichen
  Werkgrößen (2546 vs. 2 Events). Für einen fairen Vergleich **`share_pct`** als
  Kantengewicht/Filter nutzen.

## Was man sieht
Das Themenprofil jedes Werks: Worauf legt die FES, worauf die Rosa-Luxemburg-Stiftung
ihren Schwerpunkt?
