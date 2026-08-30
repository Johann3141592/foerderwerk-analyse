# -*- coding: utf-8 -*-
"""Böll-Beschreibungen nach und nach holen: wiederholt den Scraper in
Intervallen, solange web.archive.org rate-limitiert (429) ist.

Der Scraper (scrape_boell_descriptions.py) ist resumable; dieses Wrapperchen
startet ihn wieder, bis wirklich alle Beschreibungen da sind. Es beendet nur,
wenn der CDX-Index erreichbar war UND nichts mehr zu holen ist.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

INTERVAL = 300  # Sekunden zwischen Versuchen

# Scraper liegt im selben Ordner wie dieser Wrapper -> Pfad absolut aufloesen,
# damit der Loop unabhaengig vom Startverzeichnis funktioniert.
SCRAPER = str(Path(__file__).resolve().parent / "scrape_boell_descriptions.py")


def main():
    for attempt in range(1, 1000):
        print("==> Versuch %d (%s)" % (attempt, time.strftime("%H:%M:%S")),
              flush=True)
        r = subprocess.run([sys.executable, SCRAPER],
                           capture_output=True, text=True)
        out = r.stdout + r.stderr

        arch = re.search(r"archivierte B.ll-Detailseiten:\s*(\d+)", out)
        zuholen = re.search(r"zu holen:\s*(\d+)", out)
        fertig = re.search(r"fertig:\s*(\d+)", out)
        n_arch = int(arch.group(1)) if arch else 0
        n_zu = int(zuholen.group(1)) if zuholen else 0
        n_done = int(fertig.group(1)) if fertig else 0

        for line in out.splitlines():
            if any(k in line for k in ("archivierte", "zu holen", "fertig", "429")):
                print("   ", line.strip(), flush=True)

        if n_arch > 0 and n_zu == 0:
            print("Alles geholt (archivierte=%d, offen=0). Beende." % n_arch,
                  flush=True)
            return

        print("   warte %d s ..." % INTERVAL, flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
