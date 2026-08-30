# akademieorte — Studienstiftung-Netzwerk (Ort – Programmlinie)

Netzwerk der **Studienstiftung**: Veranstaltungsorte (Städte) und
Programmlinien, aggregiert über alle Events (2020–2027).

## Dateien

| Datei | Inhalt |
|---|---|
| `stusti_netz_nodes.csv` | 261 Knoten: 245 Orte + 16 Programmlinien |
| `stusti_netz_edges.csv` | 8793 Kanten: `bietet_an` + `ko_occ` |
| `stusti_akademieorte.csv` | Attribut-Tabelle (eine Zeile pro Ort, kein Graph) |

## Knoten (`type`-Spalte)

| type | Id-Format | Bedeutung / Attribute |
|---|---|---|
| `ort` | `ort\|STADT` | Ein Veranstaltungsort (Stadt). `n_events`, `n_programmlinien`, `erste_veranstaltung`, `letzte_veranstaltung` |
| `programmlinie` | `pl\|NAME` | Eine Programmlinie (Akademie, Kolleg, Sprachkurs, SmP/gemeinsam, …). `n_events`, `n_orte` |

## Kanten (`edge_type`-Spalte)

| edge_type | Richtung | Bedeutung | Weight |
|---|---|---|---|
| `bietet_an` | `ort` ↔ `programmlinie` (ungerichtet) | Eine Stadt bietet Events einer Programmlinie an | Anzahl Events |
| `ko_occ` | `ort` ↔ `ort` (ungerichtet) | Zwei Städte teilen Programmlinien | Anzahl geteilter Programmlinien (Liste in Spalte `jahr`) |

> **Hinweis**: Bei `ko_occ` steht in der Spalte `jahr` (leider) die Liste der
> gemeinsam geteilten Programmlinien — nicht ein Jahr. Das Netz ist sehr dicht;
> in Gephi am besten nach `Weight ≥ 2` filtern.

## `stusti_akademieorte.csv` (Attribut-Tabelle)

Eine Zeile pro Ort: `events_gesamt`, `events_2020` … `events_2027`,
`programmlinien` (mit Zählern), `n_programmlinien`, `durchschnitt_dauer_tage`,
`erste_veranstaltung`, `letzte_veranstaltung`, `beispiel_titel`.

## Gephi-Import

- Nodes: `stusti_netz_nodes.csv` (Spalte `Id`).
- Edges: `stusti_netz_edges.csv` (Weight als Gewicht).
- Färbe Nodes nach `type`, Größe nach `n_events`.

## Ideen für alternative Ausprägungen (gleiche Grunddaten)

1. **Ort ↔ Jahr** (bipartit, zeitlich): Städte mit Jahren verbinden,
   `Weight` = Anzahl Events im jeweiligen Jahr (zeigt zeitliche Abdeckung).
2. **Programmlinie ↔ Programmlinie**: PLs über gemeinsame Orte verbinden.
3. **Ort ↔ Event** (ungeaggreiert): jede einzelne Veranstaltung als Knoten
   (wie im `smp/`-Ordner, aber für alle Programmlinien).
4. **Ort ↔ Ort über gemeinsame Events** statt Programmlinien (andere Projektion).
5. **Themen als zusätzliche Knoten**: die Studienstiftung-Tags (siehe
   `alle_foerderwerke/`) auch hier als `thema`-Knoten mit
   `event → thema`-Kanten ergänzen.
