# -*- coding: utf-8 -*-
"""Zentrale Pfad-Auflösung (CWD-unabhängig).

Jedes Skript legt den Projekt-Root über `Path(__file__).resolve().parents[2]`
auf sys.path und importiert dann `paths`. Alle Daten- und Ausgabepfade laufen
über dieses Modul, damit die Pipeline funktioniert, egal von wo sie gestartet
wird.

Struktur:
    ROOT/
      paths.py
      scripts/{scrape,process,export}/
      data/  events.db, events.csv, cache/
      output/gephi/, output/plots/
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
OUTPUT_DIR = ROOT / "output"
GEPHI_DIR = OUTPUT_DIR / "gephi"
PLOTS_DIR = OUTPUT_DIR / "plots"
LOG_DIR = ROOT / "logs"

DB = DATA_DIR / "events.db"
EVENTS_CSV = DATA_DIR / "events.csv"

# Gephi-Ausgaben, getrennt nach Datensatz
GEPHI_ALLE = GEPHI_DIR / "alle_foerderwerke"
GEPHI_AKADEMIEORTE = GEPHI_DIR / "akademieorte"
GEPHI_SMP = GEPHI_DIR / "smp"

# Analyse-Netzwerke (Projektionen/Aggregate der Grunddaten)
GEPHI_ANALYSE = GEPHI_DIR / "analyse"
GEPHI_WERK_WERK = GEPHI_ANALYSE / "01_werk_werk"
GEPHI_BUZZ_BUZZ = GEPHI_ANALYSE / "02_buzzword_buzzword"
GEPHI_WERK_BUZZ = GEPHI_ANALYSE / "03_werk_buzzword"
GEPHI_BUZZ_ZEIT = GEPHI_ANALYSE / "04_buzzword_zeit"
GEPHI_ORT_BUZZ = GEPHI_ANALYSE / "05_ort_buzzword"
GEPHI_EVENT_THEMA = GEPHI_ANALYSE / "06_event_thema"
GEPHI_BUZZ_COOCC = GEPHI_ANALYSE / "07_buzzword_cooccurrence"
GEPHI_TOPIC_COOCC = GEPHI_ANALYSE / "08_topics_cooccurrence"

# Caches (resumable Scraper)
BOELL_DESC_CACHE = CACHE_DIR / "boell_wayback_descriptions_cache.json"
STUSTI_LIVE_CACHE = CACHE_DIR / "studienstiftung_live_cache.json"
STUSTI_WAYBACK_CACHE = CACHE_DIR / "studienstiftung_wayback_cache.json"
WAYBACK_SMALL_CACHE = CACHE_DIR / "wayback_small_cache.json"
