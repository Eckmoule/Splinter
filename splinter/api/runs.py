"""Page Missions : courses passées et à venir, détail d'une sortie (tracé, profil, temps forts)."""

import json
import math

from splinter import tracks
from splinter.api import cockpit
from splinter.api.store import Store, connect, rnd

THUMB_POINTS = 48           # silhouette des sorties dans la galerie
THUMB_RISE_M = 160          # dénivelé minimal pour occuper toute la hauteur : une sortie plate reste plate
GRADE_WINDOW_M = 60         # pente lissée sur cette distance
PACE_WINDOW_M = 80
CLIMB_WINDOW_M = 500
MOVING_SPEED = 0.6


def _thumb(line: list) -> list[list[int]]:
    """Silhouette du tracé ramenée dans un carré 0-100 (nord en haut), avec l'altitude relative (0-100)."""
    step = max(1, math.ceil(len(line) / THUMB_POINTS))
    pts = [*line[::step], line[-1]]
    k = math.cos(math.radians(pts[0][1]))
    xs, ys, zs = [p[0] * k for p in pts], [p[1] for p in pts], [p[2] for p in pts]
    size = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    ox, oy = (size - (max(xs) - min(xs))) / 2, (size - (max(ys) - min(ys))) / 2
    rise = max(max(zs) - min(zs), THUMB_RISE_M)
    return [[round(100 * (x - min(xs) + ox) / size), round(100 - 100 * (y - min(ys) + oy) / size), round(100 * (z - min(zs)) / rise)]
            for x, y, z in zip(xs, ys, zs)]


def _lines(db) -> dict[int, list]:
    return {r["activity_id"]: json.loads(r["line"]) for r in db.execute("SELECT activity_id, line FROM tracks WHERE n > 0")}


def summary(a: dict) -> dict:
    return {"id": a["id"], "date": a["date"], "start": a["start"], "name": a["name"], "garmin_name": a["garmin_name"], "race": a["race"],
            "run": a["run"], "type": a["type"], "place": a["place"], "km": rnd(a["km"], 2), "d_plus": rnd(a["d_plus"]), "d_minus": rnd(a["d_minus"]),
            "elapsed_s": rnd(a["elapsed_s"]), "moving_s": rnd(a["moving_s"]), "avg_hr": rnd(a["avg_hr"]), "max_hr": rnd(a["max_hr"]),
            "pace_s": rnd(a["moving_s"] / a["km"]) if a["km"] > 0.1 else None, "terrain": a["terrain"], "track": a["track"],
            "load": rnd(a["load"]), "temp_c": rnd(a["weather"].get("temp_c")), "conditions": a["weather"].get("conditions")}


def build(s: Store) -> dict:
    """Toutes les activités à pied avec leur silhouette, les courses et les objectifs."""
    with connect() as db:
        lines = _lines(db) if "tracks" in s.tables else {}
    items = []
    for a in reversed(s.activities):
        if a["foot"] and a["id"] in lines:
            items.append({**summary(a), "thumb": _thumb(lines[a["id"]])})
    return {"today": s.today.isoformat(), "runs": items, "races": [r["id"] for r in items if r["race"]],
            "missions": cockpit.missions(s), "goals": s.settings["goals"]}


# --- détail d'une sortie --------------------------------------------------------------------------

def _smooth(track: dict) -> tuple[list, list]:
    """Pente (%) et allure (s/km) lissées sur une fenêtre de distance centrée sur chaque point."""
    dist, alt, t = track["dist"], track["alt"], track["t"]
    n = len(dist)
    grade, pace = [0.0] * n, [None] * n
    a = b = c = e = 0
    for i in range(n):
        d = dist[i] or 0
        while a < i and d - (dist[a] or 0) > GRADE_WINDOW_M / 2:
            a += 1
        while b < n - 1 and (dist[b] or 0) - d < GRADE_WINDOW_M / 2:
            b += 1
        span = (dist[b] or 0) - (dist[a] or 0)
        if span > 15 and alt[a] is not None and alt[b] is not None:
            grade[i] = max(-60.0, min(60.0, 100 * (alt[b] - alt[a]) / span))
        while c < i and d - (dist[c] or 0) > PACE_WINDOW_M / 2:
            c += 1
        while e < n - 1 and (dist[e] or 0) - d < PACE_WINDOW_M / 2:
            e += 1
        meters, seconds = (dist[e] or 0) - (dist[c] or 0), t[e] - t[c]
        if meters > 15 and seconds > 0 and meters / seconds >= MOVING_SPEED:
            pace[i] = round(1000 * seconds / meters)
    return [round(g, 1) for g in grade], pace


def _highlights(track: dict, grade: list, splits: list[dict]) -> list[dict]:
    """Moments forts, chacun rattaché à un point du tracé."""
    out = []
    dist, alt, hr = track["dist"], track["alt"], track["hr"]
    n = len(dist)
    valid = [i for i in range(n) if alt[i] is not None]
    if valid:
        top = max(valid, key=lambda i: alt[i])
        out.append({"key": "sommet", "label": "Point le plus haut", "value": f"{alt[top]:.0f} m", "i": top})
        best, j = None, 0
        for i in valid:
            while (dist[i] or 0) - (dist[j] or 0) > CLIMB_WINDOW_M:
                j += 1
            span = (dist[i] or 0) - (dist[j] or 0)
            if span > CLIMB_WINDOW_M * 0.9 and alt[j] is not None:
                slope = 100 * (alt[i] - alt[j]) / span
                if best is None or slope > best[0]:
                    best = (slope, i)
        if best and best[0] >= 4:
            out.append({"key": "mur", "label": "500 m les plus raides", "value": f"{best[0]:.0f} %", "i": best[1]})
    beats = [i for i in range(n) if hr[i]]
    if beats:
        m = max(beats, key=lambda i: hr[i])
        out.append({"key": "coeur", "label": "FC maximale", "value": f"{hr[m]} bpm", "i": m})
    full = [k for k in splits if k["m"] > 950 and k["pace_s"]]
    if full:
        fast = min(full, key=lambda k: k["pace_s"])
        i = min(range(n), key=lambda x: abs((dist[x] or 0) - fast["km"] * 1000))
        out.append({"key": "eclair", "label": f"Kilomètre le plus rapide ({'1er' if fast['km'] == 1 else str(fast['km']) + 'e'})", "value": _pace(fast["pace_s"]), "i": i})
    return sorted(out, key=lambda h: h["i"])


def _pace(s: float) -> str:
    return f"{int(s // 60)}:{int(s % 60):02d} /km"


def detail(s: Store, activity_id: int) -> dict | None:
    a = s.by_id.get(activity_id)
    if not a:
        return None
    with connect() as db:
        track = tracks.load(db, activity_id) if "tracks" in s.tables else None
        km = db.execute("SELECT * FROM run_km WHERE activity_id=? ORDER BY km", (activity_id,)).fetchall()
        laps = db.execute("""SELECT lap, start_s, distance_m, timer_s, speed_ms, hr_avg, intensity FROM run_laps
                             WHERE activity_id=? ORDER BY lap""", (activity_id,)).fetchall()
    splits = [{"km": k["km"], "m": rnd(k["distance_m"]), "pace_s": rnd(1000 * k["moving_s"] / k["distance_m"]) if k["distance_m"] and k["moving_s"] else None,
               "hr": rnd(k["hr_avg"]), "up": rnd(k["ascent_m"]), "down": rnd(k["descent_m"])} for k in km]
    out = {**summary(a), "kcal": rnd(a["kcal"]), "steps": a["steps"], "cadence": rnd(a["cadence"]), "power": rnd(a["power"]),
           "alt_min": rnd(a["alt_min"]), "alt_max": rnd(a["alt_max"]), "weather": a["weather"], "zones_s": [rnd(z) for z in a["zones_s"]],
           "easy_pct": rnd(100 * a["easy_s"] / a["hr_s"]) if a["hr_s"] else None, "decoupling": rnd(a["decoupling"], 1),
           "structured": a["structured"], "splits": splits,
           "laps": [dict(x) for x in laps] if a["structured"] else [],
           "reference_for": [g["name"] for g in s.settings["goals"] if g.get("reference") == activity_id]}
    if track:
        grade, pace = _smooth(track)
        out["track"] = {**{k: track[k] for k in ("t", "lat", "lon", "alt", "dist", "hr")}, "grade": grade, "pace": pace}
        out["highlights"] = _highlights(track, grade, splits)
    out["rank"] = _rank(s, a)
    return out


def _rank(s: Store, a: dict) -> dict:
    """Place de la sortie dans l'historique, par distance, dénivelé et effort."""
    place = lambda key: 1 + sum(1 for r in s.runs if (r[key] or 0) > (a[key] or 0))  # noqa: E731
    return {"of": len(s.runs), "km": place("km"), "d_plus": place("d_plus"), "load": place("load")}
