# CLAUDE.md

Projekt-Dokumentation und Konventionen stehen in **`AGENTS.md`** (gleiche Datei, die
auch andere Agenten lesen). Dort findest du Projektüberblick, Ordnerstruktur, Workflow
und Hinweise für Agenten.

Kurzfassung:

- Zwei Analyse-Stränge auf denselben Rohdaten (`data/events.csv` / `data/events.db`):
  Topic-Analysis (BERTopic) und Netzwerk-Analyse (Gephi).
- Pfade zentral in `paths.py`; Scripte in `scripts/` importieren sie über
  `sys.path.insert(0, parents[2])`.
- Buzzwords/Themen: `buzzwords.py` (grob) + `topics.py` (fein).
- Ergebnis-Ordner `results/` und `output/` sind generiert und überschreibbar;
  `data/` und `scripts/` nicht ohne Absprache ändern.

Details: **`AGENTS.md`**.
