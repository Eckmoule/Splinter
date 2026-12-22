"""Page Territoire : tous les tracés, les cases explorées et les lieux parcourus."""

import json
from collections import Counter, defaultdict

from splinter.api.store import Store, connect, rnd
from splinter.tracks import CELL_ZOOM


def build(s: Store) -> dict:
    with connect() as db:
        rows = {r["activity_id"]: r for r in db.execute("SELECT activity_id, line, cells, west, south, east, north FROM tracks WHERE n > 0")}
    runs, first_seen, visits = [], {}, Counter()
    growth: dict[str, int] = defaultdict(int)
    for a in s.activities:
        r = rows.get(a["id"])
        if not r or not a["foot"]:
            continue
        cells = json.loads(r["cells"])
        fresh = [c for c in cells if c not in first_seen]
        for c in fresh:
            first_seen[c] = len(runs)
        visits.update(cells)
        growth[a["date"][:7]] += len(fresh)
        runs.append({"id": a["id"], "date": a["date"], "name": a["name"], "place": a["place"], "km": rnd(a["km"], 1), "d_plus": rnd(a["d_plus"]),
                     "race": a["race"], "run": a["run"], "new_cells": len(fresh), "line": json.loads(r["line"]),
                     "bbox": [r["west"], r["south"], r["east"], r["north"]]})

    places: dict[str, dict] = {}
    for x in runs:
        key = x["place"] or "Ailleurs"
        p = places.setdefault(key, {"name": key, "count": 0, "km": 0.0, "d_plus": 0, "bbox": x["bbox"][:]})
        p["count"] += 1
        p["km"] += x["km"]
        p["d_plus"] += x["d_plus"]
        b = p["bbox"]
        p["bbox"] = [min(b[0], x["bbox"][0]), min(b[1], x["bbox"][1]), max(b[2], x["bbox"][2]), max(b[3], x["bbox"][3])]

    total, timeline = 0, []
    for month in sorted(growth):
        total += growth[month]
        timeline.append([month, total])
    cell_list = []
    for c, first in first_seen.items():
        x, y = c.split("/")
        cell_list.append([int(x), int(y), visits[c], first])
    return {
        "today": s.today.isoformat(), "runs": runs,
        "places": sorted(({**p, "km": rnd(p["km"], 1)} for p in places.values()), key=lambda p: -p["count"]),
        "cells": {"zoom": CELL_ZOOM, "list": cell_list, "timeline": timeline, "total": len(first_seen),
                  "max_visits": max(visits.values(), default=0)},
        "best_explorer": sorted(({"id": x["id"], "name": x["name"], "date": x["date"], "new": x["new_cells"]} for x in runs),
                                key=lambda x: -x["new"])[:5],
    }
