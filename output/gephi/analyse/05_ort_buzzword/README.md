# 05_ort_buzzword — regionale Themenschwerpunkte (Studienstiftung)

Bipartites Netz: **Ort-Knoten** (Veranstaltungsstadt) und **Buzzword-Knoten**; jede
Kante = ein Ort diskutiert ein Buzzword.

## Knoten (`nodes.csv`)
| Spalte | Bedeutung |
|---|---|
| `type` | `ort` (braun) oder `buzzword` (orange) |
| `n_events` | Ort: Events mit ≥1 Buzzword; Buzzword: Erwähnungen |

## Kanten (`edges.csv`)
| Spalte | Bedeutung |
|---|---|
| `Weight` | Anzahl Events des Orts, die das Buzzword erwähnen |

- Typ: **Undirected**. Kantendicke ∝ `Weight`.

## Was man sieht
Welche Orte welche Themenschwerpunkte haben (Akademieorte als regionale Profile).

## Wichtige Einschränkungen
- **Nur Studienstiftung** — einzige Quelle mit Ortsdaten (Stadt aus der Live-API).
- 1845/1846 Stusti-Events an einen API-Ort verknüpft; ältere Wayback-Events ohne
  Stadt entfallen.
- **`Online` dominiert** (1397 Events) — für ein geographisches Bild diesen Knoten
  in Gephi ausblenden.
