# 06_event_thema — Studienstiftung-Tags (semantisch fein)

Bipartites Netz aus den offiziellen Studienstiftung-Tags: **Thema-Knoten** (51 Tags)
und **Event-Knoten** (nur Stusti-Events mit ≥1 Tag).

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `type` | `thema` (grün) oder `event` (grau) |
| `n_events` | nur Thema: Anzahl Events mit diesem Tag |
| `jahr` / `n_themen` | nur Event: Jahr / Anzahl Tags |

## Kanten (`edges.csv`)
| `edge_type` | Richtung | Weight |
|---|---|---|
| `mentions_thema` | Event → Thema (Directed) | 1 |
| `cooccurs` | Thema ↔ Thema (Undirected) | gemeinsame Events |

## Was man sieht
Die feinere Themenstruktur der Studienstiftung (51 Tags statt 20 Buzzwords).
- Für ein Tag-Netzwerk die `event`-Knoten ausblenden und nur `cooccurs`-Kanten
  anzeigen, dann nach **Modularity** färben → Themencluster.

## Hinweis
3 der 54 Tags haben im CMS kein Label und fehlen daher (51 statt 54).
