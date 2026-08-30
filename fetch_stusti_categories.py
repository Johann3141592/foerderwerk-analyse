# -*- coding: utf-8 -*-
"""Fetch StuSti event categories from the calendar API and match to events.csv."""
import json
import re
import time

import pandas as pd
import requests

H = {"User-Agent": "Mozilla/5.0"}
LIST = "https://www.studienstiftung.de/kalender/api/calendar/events/list/"
ARCHIVE = "https://www.studienstiftung.de/kalender/api/calendar/events/archive/"
DATA = "data/events.csv"

cat = {}
for url in (LIST, ARCHIVE):
    r = requests.get(url, headers=H, timeout=90)
    data = r.json() if r.status_code == 200 else []
    for e in data:
        if not isinstance(e, dict):
            continue
        uid = e.get("sdv_uid")
        c = e.get("category")
        name = c.get("name") if isinstance(c, dict) else None
        if uid is not None and name:
            cat[str(uid)] = name
    time.sleep(0.5)

print("categories fetched:", len(cat))
from collections import Counter
print(Counter(cat.values()).most_common(20))

df = pd.read_csv(DATA)
s = df[df.werk == "Studienstiftung des deutschen Volkes"].copy()
uids = s["url"].str.extract(r"detail/(\d+)/", expand=False)
print("stusti events:", len(s), "| with uid in url:", uids.notna().sum())

matched = uids.map(lambda u: cat.get(str(u)) if pd.notna(u) else None)
print("matched to category:", matched.notna().sum())
print(Counter(matched.dropna()).most_common(20))

# save the uid -> category map for reuse
with open("artifacts/stusti_uid_category.json", "w", encoding="utf-8") as f:
    json.dump(cat, f, ensure_ascii=False)
print("saved artifacts/stusti_uid_category.json")
