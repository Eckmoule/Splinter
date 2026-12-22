"""Page Odyssée : tout ce qui a été fait depuis le début (cumuls, paliers, records, territoire parcouru)."""

import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from splinter.api.store import Store, connect, monday, parse_day, rnd

# --- ceintures : rang selon les kilomètres cumulés ---------------------------------------------

BELTS = [(0, "blanche", "#f4f7fb"), (100, "jaune", "#ffd94a"), (250, "orange", "#ff9a3c"), (500, "verte", "#3ddc84"),
         (1000, "bleue", "#3fa9ff"), (2000, "marron", "#b0713d"), (3000, "noire", "#1b2230"),
         (4000, "noire, 2e dan", "#1b2230"), (5500, "noire, 3e dan", "#1b2230"), (7500, "noire, 4e dan", "#1b2230"),
         (10000, "noire, 5e dan", "#1b2230")]


def belt(km: float) -> dict:
    i = max(i for i, (limit, _, _) in enumerate(BELTS) if km >= limit)
    current = BELTS[i]
    out = {"name": current[1], "color": current[2], "from_km": current[0], "rank": i,
           "all": [{"km": b[0], "name": b[1], "color": b[2]} for b in BELTS]}
    if i + 1 < len(BELTS):
        nxt = BELTS[i + 1]
        out["next"] = {"name": nxt[1], "color": nxt[2], "km": nxt[0], "left": rnd(nxt[0] - km),
                       "progress": rnd(100 * (km - current[0]) / (nxt[0] - current[0]), 1)}
    return out


# --- cumuls -------------------------------------------------------------------------------------

EVEREST_M, MONT_BLANC_M, EARTH_KM = 8849, 4806, 40075


def heartbeats(s: Store) -> dict | None:
    """Battements depuis le premier jour (FC moyenne de chaque journée x 1440 min) et gain au repos."""
    if "intraday" not in s.tables:
        return None
    means = []
    with connect() as db:
        for r in db.execute("SELECT hr FROM intraday WHERE hr IS NOT NULL"):
            values = [v for v in r["hr"] if v != 255]
            if len(values) >= 144:  # au moins une demi-journée mesurée
                means.append(sum(values) / len(values))
    if len(means) < 30:
        return None
    days = (s.today - s.first_day).days + 1
    rhr = [d["rhr"] for _, d in sorted(s.days.items()) if d["rhr"]]
    start, now = statistics.fmean(rhr[:56]), statistics.fmean(rhr[-56:])
    return {"total": round(statistics.fmean(means) * 1440 * days), "per_day": round(statistics.fmean(means) * 1440),
            "rhr_start": rnd(start, 1), "rhr_now": rnd(now, 1), "saved_per_day": round((start - now) * 1440)}


def totals(s: Store) -> dict:
    total = lambda key, rs=s.runs: sum(r[key] or 0 for r in rs)  # noqa: E731
    days = list(s.days.values())
    nights = [d["sleep_s"] for d in days if d["sleep_s"]]
    km, climb = total("km"), total("d_plus")
    walked = sum(d.get("distance_m") or 0 for d in days) / 1000
    return {
        "since": s.first_day.isoformat(), "days": (s.today - s.first_day).days + 1,
        "runs": len(s.runs), "km": rnd(km, 1), "d_plus": rnd(climb), "d_minus": rnd(total("d_minus")),
        "hours": rnd(total("moving_s") / 3600, 1), "kcal": rnd(total("kcal")),
        "others": [{"type": t, "count": c} for t, c in Counter(a["type"] for a in s.activities if not a["run"]).most_common()],
        "steps": sum(d["steps"] or 0 for d in days), "steps_km": rnd(walked), "floors": rnd(sum(d.get("floors") or 0 for d in days)),
        "active_kcal": rnd(sum(d["active_kcal"] or 0 for d in days)),
        "nights": len(nights), "sleep_hours": rnd(sum(nights) / 3600),
        "everest": rnd(climb / EVEREST_M, 2), "mont_blanc": rnd(climb / MONT_BLANC_M, 1),
        "marathons": rnd(km / 42.195, 1), "earth_pct": rnd(100 * km / EARTH_KM, 2), "earth_steps_pct": rnd(100 * walked / EARTH_KM, 1),
        "heart": heartbeats(s),
    }


# --- rayon d'action -----------------------------------------------------------------------------

CITIES = [
    ("Paris", 48.857, 2.352), ("Barcelone", 41.387, 2.170), ("Londres", 51.507, -0.128), ("Rome", 41.903, 12.496),
    ("Madrid", 40.417, -3.704), ("Berlin", 52.520, 13.405), ("Vienne", 48.208, 16.373), ("Alger", 36.754, 3.059),
    ("Copenhague", 55.676, 12.568), ("Dublin", 53.350, -6.260), ("Budapest", 47.498, 19.040), ("Lisbonne", 38.722, -9.139),
    ("Varsovie", 52.230, 21.012), ("Oslo", 59.914, 10.752), ("Stockholm", 59.329, 18.069), ("Athènes", 37.984, 23.728),
    ("Marrakech", 31.629, -7.981), ("Istanbul", 41.008, 28.978), ("Kiev", 50.450, 30.523), ("Helsinki", 60.170, 24.938),
    ("Reykjavik", 64.147, -21.943), ("Moscou", 55.756, 37.617), ("Tromsø", 69.649, 18.956), ("Le Caire", 30.044, 31.236),
    ("Jérusalem", 31.768, 35.214), ("Îles Canaries", 28.291, -16.629), ("Bagdad", 33.315, 44.366), ("Téhéran", 35.689, 51.389),
    ("Dakar", 14.717, -17.467), ("Dubaï", 25.205, 55.271), ("Tombouctou", 16.767, -3.008), ("Halifax", 44.649, -63.575),
    ("Montréal", 45.502, -73.567), ("New York", 40.713, -74.006), ("Delhi", 28.614, 77.209), ("Nairobi", -1.292, 36.822),
    ("Katmandou", 27.717, 85.324), ("Chicago", 41.878, -87.630), ("Pékin", 39.904, 116.407), ("Los Angeles", 34.052, -118.244),
    ("Tokyo", 35.676, 139.650), ("Rio de Janeiro", -22.907, -43.173), ("Le Cap", -33.925, 18.424), ("Hong Kong", 22.319, 114.169),
    ("Singapour", 1.352, 103.820), ("Buenos Aires", -34.604, -58.382), ("Sydney", -33.869, 151.209), ("Auckland", -36.848, 174.763),
]


def home(s: Store) -> tuple[float, float] | None:
    """Point de départ habituel : médiane des départs dans la commune la plus fréquente."""
    with connect() as db:
        rows = db.execute("""SELECT json_extract(raw_json, '$.locationName') AS place, json_extract(raw_json, '$.startLatitude') AS lat,
                                    json_extract(raw_json, '$.startLongitude') AS lon FROM activities""").fetchall()
    rows = [r for r in rows if r["place"] and r["lat"]]
    if not rows:
        return None
    top = Counter(r["place"] for r in rows).most_common(1)[0][0]
    return (statistics.median(r["lat"] for r in rows if r["place"] == top), statistics.median(r["lon"] for r in rows if r["place"] == top))


def reach(s: Store, t: dict) -> dict | None:
    """Jusqu'où mènerait la distance cumulée, en ligne droite depuis chez soi."""
    from splinter.tracks import haversine
    origin = home(s)
    if not origin:
        return None
    cities = sorted(({"name": n, "lat": lat, "lon": lon, "km": round(haversine(*origin, lat, lon) / 1000)} for n, lat, lon in CITIES),
                    key=lambda c: c["km"])

    def status(km: float) -> dict:
        reached = [c for c in cities if c["km"] <= km]
        ahead = [c for c in cities if c["km"] > km]
        return {"km": rnd(km), "last": reached[-1] if reached else None, "next": ahead[0] if ahead else None, "count": len(reached)}

    return {"home": {"lat": rnd(origin[0], 3), "lon": rnd(origin[1], 3)}, "cities": cities,
            "runs": status(t["km"]), "steps": status(t["steps_km"])}


# --- paliers ------------------------------------------------------------------------------------

KM_STEPS = [100, 250, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 7500, 10000]
RUN_STEPS = [10, 50, 100, 150, 200, 250, 300, 400, 500, 750, 1000]
HOUR_STEPS = [24, 50, 100, 200, 300, 400, 500, 750, 1000]
STEP_STEPS = [1_000_000, 2_500_000, 5_000_000, 7_500_000, 10_000_000, 12_500_000, 15_000_000, 20_000_000]
SINGLE_KM = [(10, "Premier 10 km"), (15, "Premier 15 km"), (21.0975, "Premier semi-marathon"), (30, "Premier 30 km"),
             (42.195, "Première distance marathon"), (50, "Premier 50 km")]
SINGLE_CLIMB = [(500, "500 m de D+ en une sortie"), (1000, "1 000 m de D+ en une sortie"), (2000, "2 000 m de D+ en une sortie")]


def fr(n: float) -> str:
    return f"{n:,.0f}".replace(",", "\u202f")


def milestones(s: Store, t: dict) -> dict:
    """Paliers atteints (avec leur date) et prochains paliers (avec l'avancement)."""
    done, ahead = [], []

    def cumulative(family, icon, values, steps, title):
        """values : [(date, quantité)] dans l'ordre ; steps : seuils croissants."""
        total, i, dates = 0.0, 0, {}
        for day, v in values:
            total += v
            while i < len(steps) and total >= steps[i]:
                dates[steps[i]] = day
                i += 1
        for step, day in dates.items():
            done.append({"family": family, "icon": icon, "title": title(step), "date": day})
        if i < len(steps):
            prev = steps[i - 1] if i else 0
            ahead.append({"family": family, "icon": icon, "title": title(steps[i]), "value": rnd(total), "target": steps[i],
                          "left": rnd(steps[i] - total), "progress": rnd(100 * (total - prev) / (steps[i] - prev), 1)})

    runs = [(r["date"], r) for r in s.runs]
    cumulative("distance", "route", [(d, r["km"]) for d, r in runs], KM_STEPS, lambda n: f"{fr(n)} km parcourus")
    climbs = [MONT_BLANC_M, EVEREST_M, *[EVEREST_M * k for k in range(2, 13)]]
    cumulative("denivele", "mont", [(d, r["d_plus"]) for d, r in runs], climbs,
               lambda n: "Le Mont-Blanc" if n == MONT_BLANC_M else "L'Everest" if n == EVEREST_M else f"{n // EVEREST_M} fois l'Everest")
    cumulative("sorties", "pas", [(d, 1) for d, _ in runs], RUN_STEPS, lambda n: f"{fr(n)} sorties")
    cumulative("temps", "temps", [(d, r["moving_s"] / 3600) for d, r in runs], HOUR_STEPS, lambda n: f"{fr(n)} heures de course")
    cumulative("pas", "pas", [(d, h["steps"] or 0) for d, h in sorted(s.days.items())], STEP_STEPS,
               lambda n: f"{n / 1e6:.1f} million{'s' if n >= 2e6 else ''} de pas".replace(".0 ", " ").replace(".", ","))

    def first(title, icon, test):
        r = next((r for _, r in runs if test(r)), None)
        if r:
            done.append({"family": "premiere", "icon": icon, "title": title, "date": r["date"], "id": r["id"]})
        return r

    first("Première sortie", "depart", lambda r: True)
    for dist, title in SINGLE_KM:
        if not first(title, "route", lambda r, d=dist: r["km"] >= d):
            longest = max((r["km"] for r in s.runs), default=0)
            ahead.append({"family": "premiere", "icon": "route", "title": title, "value": rnd(longest, 1), "target": dist,
                          "left": rnd(dist - longest, 1), "progress": rnd(100 * longest / dist, 1)})
            break
    for climb, title in SINGLE_CLIMB:
        first(title, "mont", lambda r, c=climb: r["d_plus"] >= c)
    first("Sortie de nuit", "nuit", lambda r: r["start"][11:13] in ("20", "21", "22", "23", "00", "01", "02", "03", "04"))
    first("Sous zéro", "froid", lambda r: (r["weather"].get("temp_c") is not None and r["weather"]["temp_c"] <= 0))
    first("Plus de 35 °C", "chaud", lambda r: (r["weather"].get("temp_c") or 0) >= 35)
    first("Au-dessus de 2\u202f000\u00a0m", "mont", lambda r: (r["alt_max"] or 0) >= 2000)
    return {"done": sorted(done, key=lambda m: m["date"], reverse=True), "next": sorted(ahead, key=lambda m: -m["progress"])}


# --- records et régularité ----------------------------------------------------------------------

DISTANCES = [(1000, "1 km", 1000), (5000, "5 km", 5000), (10000, "10 km", 10000), (21098, "Semi", 21097.5), (42195, "Marathon", 42195)]


def records(s: Store) -> dict:
    """Meilleurs temps (segments les plus rapides d'une sortie, hors montagne) et leur progression, plus grandes sorties."""
    times = []
    for key, label, meters in DISTANCES:
        best, steps = None, []
        for r in s.runs:
            v = r["best"].get(key) if r["terrain"] != "montagne" else None
            if v and (best is None or v < best):
                best = v
                steps.append({"date": r["date"], "s": rnd(v), "id": r["id"], "name": r["name"]})
        if steps:
            times.append({"label": label, "s": steps[-1]["s"], "pace_s": rnd(steps[-1]["s"] / (meters / 1000)), "date": steps[-1]["date"],
                          "id": steps[-1]["id"], "first_s": steps[0]["s"], "gain_s": steps[0]["s"] - steps[-1]["s"], "steps": steps})
    top = lambda key: max(s.runs, key=lambda r: r[key] or 0)  # noqa: E731
    pick = lambda label, key, unit, digits=0, scale=1: (lambda r: {  # noqa: E731
        "label": label, "value": rnd((r[key] or 0) / scale, digits), "unit": unit, "date": r["date"], "id": r["id"], "name": r["name"]})(top(key))
    big = [pick("Plus longue sortie", "km", "km", 1), pick("Plus gros dénivelé", "d_plus", "m"),
           pick("Plus long effort", "moving_s", "h", 1, 3600), pick("Point le plus haut", "alt_max", "m")]
    weeks: dict[str, float] = defaultdict(float)
    months: dict[str, float] = defaultdict(float)
    for r in s.runs:
        weeks[monday(parse_day(r["date"])).isoformat()] += r["km"]
        months[r["date"][:7]] += r["km"]
    w, m = max(weeks, key=weeks.get), max(months, key=months.get)
    big += [{"label": "Plus grosse semaine", "value": rnd(weeks[w], 1), "unit": "km", "date": w},
            {"label": "Plus gros mois", "value": rnd(months[m]), "unit": "km", "date": f"{m}-01"}]
    step_day = max((d for d in s.days.items() if d[1]["steps"]), key=lambda d: d[1]["steps"], default=None)
    if step_day:
        big.append({"label": "Record de pas en un jour", "value": step_day[1]["steps"], "unit": "pas", "date": step_day[0]})
    return {"times": times, "big": big, "streak": streak(s, weeks)}


def streak(s: Store, weeks: dict[str, float]) -> dict:
    """Plus longue suite de semaines avec au moins une sortie, et suite en cours."""
    best = run = 0
    best_end = None
    d, last = monday(s.first_day), monday(s.today)
    while d <= last:
        if weeks.get(d.isoformat()):
            run += 1
            if run > best:
                best, best_end = run, d
        elif d != last:  # la semaine en cours n'est pas finie : elle ne casse pas la série
            run = 0
        d += timedelta(days=7)
    active = sum(1 for v in weeks.values() if v)
    return {"current": run, "best": best, "best_end": best_end.isoformat() if best_end else None,
            "active_weeks": active, "weeks": (last - monday(s.first_day)).days // 7 + 1}


# --- années -------------------------------------------------------------------------------------

def years(s: Store) -> list[dict]:
    """Par année : totaux et distance cumulée jour par jour (pour les comparer entre elles)."""
    out = []
    for y in sorted({int(r["date"][:4]) for r in s.runs}):
        rs = [r for r in s.runs if r["date"].startswith(str(y))]
        per_day: dict[str, float] = defaultdict(float)
        climb: dict[str, float] = defaultdict(float)
        for r in rs:
            per_day[r["date"]] += r["km"]
            climb[r["date"]] += r["d_plus"]
        stop = min(date(y, 12, 31), s.today)
        cum, cum_d, km, dp = [], [], 0.0, 0.0
        d = date(y, 1, 1)
        while d <= stop:
            km += per_day.get(d.isoformat(), 0)
            dp += climb.get(d.isoformat(), 0)
            cum.append(round(km, 1))
            cum_d.append(round(dp))
            d += timedelta(days=1)
        out.append({"year": y, "runs": len(rs), "km": rnd(km, 1), "d_plus": rnd(dp), "hours": rnd(sum(r["moving_s"] for r in rs) / 3600, 1),
                    "longest": rnd(max(r["km"] for r in rs), 1), "cum_km": cum, "cum_d_plus": cum_d, "complete": stop.month == 12 and stop.day == 31})
    return out


def helix(s: Store) -> list[dict]:
    """Une entrée par sortie, pour l'hélice et la ville en 3D."""
    return [{"id": r["id"], "date": r["date"], "day": (parse_day(r["date"]) - s.first_day).days, "name": r["name"], "km": rnd(r["km"], 1),
             "d_plus": rnd(r["d_plus"]), "minutes": rnd(r["moving_s"] / 60), "hr": rnd(r["avg_hr"]), "race": r["race"],
             "terrain": r["terrain"], "load": rnd(r["load"]), "track": r["track"], "place": r["place"],
             "until": _end_date(r)} for r in s.runs]


def _end_date(r: dict) -> str:
    """Jour d'arrivée : différent du jour de départ pour une course de nuit."""
    start = datetime.fromisoformat(r["start"].replace(" ", "T"))
    return (start + timedelta(seconds=r["elapsed_s"] or 0)).date().isoformat()


def build(s: Store) -> dict:
    t = totals(s)
    return {"today": s.today.isoformat(), "totals": t, "belt": belt(t["km"]), "reach": reach(s, t), "milestones": milestones(s, t),
            "records": records(s), "years": years(s), "runs": helix(s)}
