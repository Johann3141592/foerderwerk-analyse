# 07_buzzword_cooccurrence — Co-Word-Analyse pro Förderwerk

Unipartites Netz pro Werk: **jeder Knoten ist ein Buzzword**, jede Kante bedeutet
„die beiden Buzzwords kommen im selben Event gemeinsam vor". Standard-Methode der
Co-Word-/Co-Occurrence-Analyse (Callon et al. 1983). Anders als `02` wird hier
**pro Werk** ein eigenes Netz gebaut, damit man die semantische Struktur
zwischen den Förderwerken vergleichen kann.

## Dateien

| Datei | Inhalt |
|---|---|
| `nodes.csv` | 20 Buzzwords global + `n_events_total`, `n_werke`, `n_<werk>`-Spalten |
| `per_werk/edges_<werk>.csv` | aggregierte Ko-Occurrence je Werk (Gephi-Graph je Werk) |
| `temporal/edges_events.csv` | Einzelverbindungen mit `jahr` + `datum` + Werk-`Weight`/`jaccard` (dynamisch) |
| `temporal/edges_yearly.csv` | nach Werk + Jahr aggregiert |
| `edges_alle_werke.csv` | ein kombiniertes Netz, Spalte `werk` zum Filtern/Färben |
| `edges_alle_werke_jahre_weight.csv` | kombiniert + `jahre`-Spalte, `Weight` = fraction |
| `edges_alle_werke_jahre_jaccard.csv` | kombiniert + `jahre`-Spalte, `Weight` = jaccard |
| `edges_union.csv` | Paar → `n_werke` (universell vs. werk-spezifisch) |

## Gewichts-Konventionen
- `Weight` = `n_cooccur / n_events_werk` — **Anteil aller Events** des Werks,
  in denen beide Buzzwords gemeinsam auftauchen (deine „fraction of events").
  Achtung: Werte sind klein (meist < 0.1); für die Kantendicke in Gephi ggf.
  „Ranking → Max-Max" nutzen.
- `n_cooccur` = absolute Anzahl gemeinsamer Events.
- `jaccard` = `n_cooccur / (n_a + n_b - n_cooccur)` — Assoziationsstärke
  unabhängig von der allgemeinen Häufigkeit der Wörter. **Für Aussagen über
  echten Zusammenhang ist `jaccard` meist aussagekräftiger als `Weight`.**

In `temporal/edges_events.csv` sind `Weight` und `jaccard` pro Zeile das
**Werk-Aggregat** des jeweiligen Paares (also über alle Events des Werks
konstant, nicht pro Event) — so kann man beim zeitlichen Durchspielen jede
Einzelverbindung zusätzlich nach ihrer aggregierten Stärke filtern/färben.

### `edges_alle_werke_jahre_*.csv` — Aggregat + Zeit
Pro Paar und Werk **eine** Kante (keine Parallelen pro Event), mit:
- `jahre` = sortierte Liste der Jahre, in denen das Paar bei diesem Werk
  gemeinsam vorkam (z. B. `2020,2021,2022`).
- `fraction` = `n_cooccur / n_events_werk`, `jaccard` = Assoziationsstärke.
- Zwei Varianten, die sich nur in `Weight` unterscheiden:
  - `_weight.csv` → `Weight` = `fraction`
  - `_jaccard.csv` → `Weight` = `jaccard`

Da jede Kante ein eigenes `werk` hat und ihr `Weight` **schon auf dieses Werk
normiert** ist, reicht Filtern nach `werk` in Gephi: es werden nur die Kanten
des gewählten Werks angezeigt, und deren Gewichte sind bereits korrekt — es
wird nichts neu berechnet (Gephi aggregiert/renormiert beim Filtern nicht).
Willst du dagegen Paare über alle Werke **zusammenfassen**, musst du das vorher
selbst rechnen (Gephi macht das nicht).

## Wie man in Gephi vorgeht
1. **Einzelnes Werk**: `nodes.csv` + `per_werk/edges_<werk>.csv` importieren
   (die 20 Knoten-IDs sind identisch, also ist jeder Werk-Graph direkt
   vergleichbar). Layout: ForceAtlas2. Färben nach Modularity-Klasse.
2. **Alle Werke übereinander**: `edges_alle_werke.csv` importieren und `werk`
   als Partition einfärben → man sieht, welche Kanten (Begriffspaare) bei
   welchem Werk besonders stark sind.
3. **Dynamik**: `temporal/edges_events.csv` enthält die Einzelverbindungen mit
   `jahr`/`datum`. In Gephi: Spalte `datum` als **Zeitintervall**/„Timestamp"
   definieren und die Timeline aktivieren (Overview → „Enable Timeline"), um
   die semantische Entwicklung abzuspielen. Alternativ in Python/pandas nach
   `jahr` gruppieren und Jahr-für-Jahr-Netze bauen.

## Ideen zur Auswertung
- **Community/Modularity**: welche Buzzwords clustern pro Werk zusammen
  (z. B. {Klima, Energie, Nachhaltigkeit} vs. {Demokratie, Europa, Recht})?
  Cluster-Unterschiede = unterschiedliche thematische Rahmung je Werk.
- **Zentralität**: Grad (welche Begriffe verbinden viele Themen) und
  Betweenness (welche Begriffe „brücken" sonst getrennte Cluster, z. B.
  `Wirtschaft` oder `Verantwortung`).
- **Netzwerk-Metriken pro Werk** (kleine Tabelle): Dichte, mittlerer
  Clustering-Koeffizient, Komponentenzahl, Modularity Q, Durchmesser →
  „wie eng verzahnt ist das Begriffsnetz eines Werks?"
- **Werk-Ähnlichkeit**: `edges_union.csv` (n_werke) zeigt, welche Paare
  universal (n_werke ≈ 11) vs. werk-spezifisch (n_werke = 1) sind. Aus den
  Gewichts-Vektoren (z. B. `jaccard` je Paar) lässt sich eine Distanzmatrix /
  ein Dendrogramm der Werke rechnen.
- **Zeitliche Entwicklung**: aus `edges_yearly.csv` den Verlauf einzelner Paare
  plotten (steigt/ fällt z. B. `Klima–Energie` über die Jahre?) oder kumulativ
  neue Kanten zählen (Entstehung neuer semantischer Verbindungen).
- **Weight vs. jaccard**: ein Paar kann oft gemeinsam vorkommen, weil beide
  Wörter einfach häufig sind — erst der Vergleich von `Weight` (marginal) und
  `jaccard` (konditional) zeigt echten thematischen Zusammenhang.

## Caveats
- Breite Buzzwords (`Arbeit`, `Bildung`, `Kultur`, `Wirtschaft`) dominieren:
  ihre Kanten sind fast überall stark. Für feinere Kontraste diese in
  `buzzwords.py` temporär deaktivieren und neu erzeugen.
- Werke mit wenig Daten (ELES, Hanns-Seidel) haben nur wenige Kanten — dort ist
  das Netz statistisch dünn.
- `Weight` (Anteil aller Events) ist stark von der Event-Zahl des Werks
  abhängig; für Quervergleiche eher `jaccard` verwenden.

Neu erzeugen: `python scripts/export/build_buzzword_cooccurrence.py`
