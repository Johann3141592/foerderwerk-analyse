# alle_foerderwerke — Netzwerk über alle Förderwerke (Werk – Event – Buzzword/Thema)

Dieser Ordner enthält das **Gesamtnetz aller Förderwerke**: ein multi-relationales
Netzwerk mit vier Knotentypen und vier Kantentypen. Buzzwords (Themen-Begriffe)
gelten für alle Werke; die `thema`-Knoten sind die offiziellen
Studienstiftung-Tags.

## Dateien

| Datei | Inhalt |
|---|---|
| `gephi_nodes.csv` | 7108 Knoten (11 Werke + 7026 Events + 20 Buzzwords + 51 Themen) |
| `gephi_edges.csv` | 31323 Kanten (hosts + mentions + mentions_thema + cooccurs) |

## Knoten (`type`-Spalte)

| type | Id-Format | Label | Bedeutung / Attribute |
|---|---|---|---|
| `werk` | `werk\|NAME` | Name des Förderwerks | `n_events`, `start_jahr`, `end_jahr`, je Buzzword eine Spalte mit der Anzahl der Events, die es erwähnen (= „Occurrences“) |
| `event` | `event\|INDEX` | die getroffenen Buzzwords (z. B. `Klima \| Energie`), **nicht** der Titel | `werk`, `datum`, `jahr`, `buzzwords`, `themen`, `disziplin`, `n_buzzwords` |
| `buzzword` | `buzzword\|LABEL` | Buzzword-Label | `n_events` (in wie vielen Events erwähnt), `n_werke` |
| `thema` | `thema\|LABEL` | Studienstiftung-Tag (z. B. `Wissenschaft`, `Medizin`) | `n_events`, `n_werke` (= 1) |

> **Warum kein Titel als Event-Label?** Die Events sind bewusst über ihre
> Buzzwords anonymisiert — das Netz soll Themen, nicht Einzelveranstaltungen
> zeigen. Eine Variante mit echten Titeln ist unten beschrieben.

## Kanten (`edge_type`-Spalte)

| edge_type | Richtung | Bedeutung | Weight |
|---|---|---|---|
| `hosts` | `werk` → `event` | Ein Werk richtet ein Event aus | 1 |
| `mentions` | `event` → `buzzword` | Ein Event erwähnt ein Buzzword | 1 |
| `mentions_thema` | `event` → `thema` | Ein Studienstiftung-Event trägt einen offiziellen Tag | 1 |
| `cooccurs` | `buzzword` ↔ `buzzword` (ungerichtet) | Zwei Buzzwords kommen im selben Event gemeinsam vor | Anzahl gemeinsamer Events |

Die Buzzwords: KI / Künstl. Intelligenz, Klima, Krieg / Konflikt, Demokratie,
Europa, Energie, Migration / Flucht, Gender / Feminismus, Digitalisierung,
Nachhaltigkeit / Umwelt, Leistung / Meritokratie, Verantwortung / Ethik, China,
Wirtschaft, Religion / Glaube, Bildung / Universität, Gesundheit / Medizin,
Kultur / Kunst, Recht / Justiz, Arbeit / Arbeitswelt.

## Gephi-Import

- **Nodes-Tabelle**: `gephi_nodes.csv` (Spalte `Id` als Id).
- **Edges-Tabelle**: `gephi_edges.csv` (Source/Target, `Type` = Directed/Undirected, `Weight` als Gewicht).
- Färbe Nodes nach `type`; Größenskalierung z. B. nach `n_events`.

## Ideen für alternative Ausprägungen (gleiche Grunddaten)

1. **Werk ↔ Werk-Netz**: Projektion — zwei Werke verbinden, wenn sie dasselbe
   Buzzword erwähnen (`Weight` = Anzahl gemeinsamer Buzzwords). Macht die
   thematische Nähe der Förderwerke direkt sichtbar.
2. **Event ↔ Event**: Events verbinden, die dasselbe Buzzword teilen (statt der
   Buzzword-Ko-Occurrence die Event-Ko-Occurrence).
3. **Echte Titel als Event-Label**: zusätzlich zur anonymisierten Variante.
4. **Zeitliche Schichtung**: `jahr` als eigenen Knotentyp (`jahr|2024`) mit
   Kanten `werk → jahr` oder `event → jahr`, für dynamische Netzwerkanalyse.
5. **Feinere Buzzword-Liste**: statt 10 grobe Begriffe ein detaillierterer
   Katalog (30–50 Begriffe) für granularere Themen.
