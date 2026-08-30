# smp — „Stipendiaten machen Programm“ (SmP)

Eigenes Netzwerk der SmP-Veranstaltungen (Kategorie `SmP/gemeinsam`), die von
Stipendiat:innen selbst organisiert werden.

## Dateien

| Datei | Inhalt |
|---|---|
| `stusti_smp_nodes.csv` | 308 Knoten: 87 Orte + 221 SmP-Events |
| `stusti_smp_edges.csv` | 1464 Kanten: `findet_statt_in` + `ko_occ_jahr` |

## Knoten (`type`-Spalte)

| type | Id-Format | Label | Attribute |
|---|---|---|---|
| `ort` | `ort\|STADT` | Stadt | `n_events` |
| `event` | `smp\|UID` | Veranstaltungstitel | `datum`, `jahr` |

## Kanten (`edge_type`-Spalte)

| edge_type | Richtung | Bedeutung | Weight |
|---|---|---|---|
| `findet_statt_in` | `ort` → `event` (gerichtet) | Eine SmP-Veranstaltung findet in einer Stadt statt | 1 |
| `ko_occ_jahr` | `ort` ↔ `ort` (ungerichtet) | Zwei Städte hatten im selben Jahr SmP-Events | Anzahl gemeinsamer Jahre (Liste in Spalte `jahr`) |

## Gephi-Import

- Nodes: `stusti_smp_nodes.csv` (Spalte `Id`).
- Edges: `stusti_smp_edges.csv`.
- Färbe Nodes nach `type`; Größe der Orte nach `n_events`.

## Ideen für alternative Ausprägungen (gleiche Grunddaten)

1. **Event ↔ Event**: SmP-Events verbinden, die im selben Ort oder selben Jahr
   stattfinden (Ko-Occurrence auf Event-Ebene).
2. **Themen-Netz**: nach dem Enrichment (`alle_foerderwerke/`) die
   Studienstiftung-Tags als `thema`-Knoten ergänzen → `SmP-Event → Thema`.
3. **Ort ↔ Jahr** (bipartit): Städte mit Jahren verbinden, `Weight` = Anzahl
   SmP-Events im Jahr.
4. **Arbeitsgruppen-Hierarchie**: über `sdv_uid` (parent/child) die
   Unterarbeitsgruppen einer Akademie als eigene Ebene einziehen.

## Hinweis zur Datenlage

SmP hat in der Studienstiftung-API keine saubere Fach-/Themen-Dimension
(`discipline` ist meist leer, `tags` sind opake IDs ohne Labels). Die Themen
lassen sich nur über die Buzzword-Analyse (Titel + Beschreibung) bzw. die
Tag-Labels der Detailseiten gewinnen (siehe Enrichment in
`alle_foerderwerke/README.md`).
