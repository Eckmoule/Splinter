"""Page Missions : toutes les sorties, détail d'une sortie (tracé, profil, temps forts) et sorties sur le même parcours."""

import bisect
import json
import math

from splinter import tracks
from splinter.api.store import Store, connect, rnd

THUMB_POINTS = 48           # silhouette des sorties dans la galerie
THUMB_RISE_M = 160          # dénivelé minimal pour occuper toute la hauteur : une sortie plate reste plate
GRADE_WINDOW_M = 60         # pente lissée sur cette distance
PACE_WINDOW_M = 80
CLIMB_WINDOW_M = 500
MOVING_SPEED = 0.6

ROUTE_POINTS = 64           # tracé ramené à 64 points régulièrement espacés pour comparer deux parcours
ROUTE_GAP_M = 120           # écart moyen maximal entre deux tracés « identiques »
ROUTE_START_M = 400         # départs et arrivées à moins de 400 m
ROUTE_KM = 0.12             # distances à ±12 %
ROUTE_MAX = 12              # sorties comparées au plus (les plus récentes)
GHOST_POINTS = 400          # points envoyés par sortie comparée, pour la rejouer en parallèle
CLIMB_STEP_M = 25
CLIMB_MIN_M = 30            # une montée : au moins 30 m de gain...
CLIMB_GRADE = 0.035         # ... à 3,5 % de moyenne
CLIMB_DIP_M = 10            # une descente de plus de 10 m termine la montée
CLIMB_MAX = 6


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
    return {"today": s.today.isoformat(), "runs": items, "races": [r["id"] for r in items if r["race"]]}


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
        out["hr_zones"] = {"easy": s.easy_hr, "threshold": s.threshold_hr}
        out["route"] = same_route(s, a, track)
    return out


# --- sorties sur le même parcours ----------------------------------------------------------------

def _resample(line: list) -> list[tuple[float, float]] | None:
    """Tracé simplifié [[lon, lat, ...], ...] ramené à ROUTE_POINTS points espacés régulièrement le long du parcours."""
    if len(line) < 2:
        return None
    cum = [0.0]
    for p, q in zip(line, line[1:]):
        cum.append(cum[-1] + tracks.haversine(p[1], p[0], q[1], q[0]))
    total = cum[-1]
    if total < 200:
        return None
    out, j = [], 0
    for k in range(ROUTE_POINTS):
        target = total * k / (ROUTE_POINTS - 1)
        while j < len(cum) - 2 and cum[j + 1] < target:
            j += 1
        f = (target - cum[j]) / ((cum[j + 1] - cum[j]) or 1)
        out.append((line[j][0] + f * (line[j + 1][0] - line[j][0]), line[j][1] + f * (line[j + 1][1] - line[j][1])))
    return out


def _gap(a: list, b: list) -> float:
    """Écart moyen (m) entre deux tracés rééchantillonnés, point à point, dans le même sens."""
    k = math.cos(math.radians(a[0][1]))
    return sum(math.hypot((p[0] - q[0]) * 111_320 * k, (p[1] - q[1]) * 110_540) for p, q in zip(a, b)) / len(a)


def _climbs(dist: list, alt: list) -> list[dict]:
    """Montées franches du parcours : [{from_m, to_m, gain}], les plus grosses, dans l'ordre."""
    pts = [(d, h) for d, h in zip(dist, alt) if d is not None and h is not None]
    if len(pts) < 2:
        return []
    xs = [k * CLIMB_STEP_M for k in range(int(pts[-1][0] // CLIMB_STEP_M) + 1)]
    ds = [p[0] for p in pts]
    a = []
    for x in xs:
        i = min(max(1, bisect.bisect_left(ds, x)), len(pts) - 1)
        (d0, h0), (d1, h1) = pts[i - 1], pts[i]
        a.append(h0 + (h1 - h0) * ((x - d0) / ((d1 - d0) or 1)))
    found = []

    def close(lo: int, hi: int) -> None:
        gain = a[hi] - a[lo]
        if gain >= CLIMB_MIN_M and gain / max(1, xs[hi] - xs[lo]) >= CLIMB_GRADE:
            found.append({"from_m": xs[lo], "to_m": xs[hi], "gain": rnd(gain)})

    start = peak = 0
    for i in range(1, len(a)):
        if a[i] > a[peak]:
            peak = i
        elif a[peak] - a[i] > CLIMB_DIP_M:
            close(start, peak)
            start = peak = i
        elif a[i] < a[start]:
            start = peak = i
    close(start, peak)
    return sorted(sorted(found, key=lambda c: -c["gain"])[:CLIMB_MAX], key=lambda c: c["from_m"])


def _segment_hr(track: dict, lo: float, hi: float) -> int | None:
    beats = [h for d, h in zip(track["dist"], track["hr"]) if d is not None and lo <= d <= hi and h]
    return rnd(sum(beats) / len(beats)) if len(beats) >= 10 else None


def _ghost(track: dict) -> dict:
    """Temps, distance et FC allégés : de quoi placer la sortie à chaque instant d'une lecture en parallèle."""
    idx = [i for i, d in enumerate(track["dist"]) if d is not None]
    step = max(1, math.ceil(len(idx) / GHOST_POINTS))
    keep = [*idx[::step], idx[-1]]
    return {"t": [track["t"][i] for i in keep], "d": [rnd(track["dist"][i]) for i in keep], "hr": [track["hr"][i] or 0 for i in keep]}


def same_route(s: Store, a: dict, track: dict) -> dict | None:
    """Les autres sorties à pied sur le même parcours (ou presque), avec la FC dans chaque montée."""
    shapes = s.memo("route-shapes", lambda: _shapes(s))
    mine = shapes.get(a["id"])
    if not mine:
        return None
    found = []
    for b in s.activities:
        other = shapes.get(b["id"])
        if b["id"] == a["id"] or not b["foot"] or not other or abs(b["km"] - a["km"]) > ROUTE_KM * a["km"]:
            continue
        if _gap(mine[:1], other[:1]) > ROUTE_START_M or _gap(mine[-1:], other[-1:]) > ROUTE_START_M:
            continue
        gap = _gap(mine, other)
        if gap <= ROUTE_GAP_M:
            found.append((b, gap))
    if not found:
        return None
    found = sorted(found, key=lambda x: x[0]["date"], reverse=True)[:ROUTE_MAX]
    total = next(d for d in reversed(track["dist"]) if d is not None) or 1
    # tronçons comparés : les montées franches, ou à défaut (parcours plat) les trois tiers du parcours
    sections = [{**c, "kind": "climb"} for c in _climbs(track["dist"], track["alt"])] or \
        [{"from_m": rnd(total * k / 3), "to_m": rnd(total * (k + 1) / 3), "gain": None, "kind": "third"} for k in range(3)]
    with connect() as db:
        others = {b["id"]: tracks.load(db, b["id"]) for b, _ in found}

    def row(b: dict, t: dict, gap: float | None) -> dict:
        end = next((d for d in reversed(t["dist"]) if d is not None), None) or 1
        scale = end / total  # même montée, rapportée à la longueur de cette sortie
        return {"id": b["id"], "date": b["date"], "name": b["name"], "km": rnd(b["km"], 2), "d_plus": rnd(b["d_plus"]),
                "elapsed_s": rnd(b["elapsed_s"]), "avg_hr": rnd(b["avg_hr"]), "gap_m": rnd(gap) if gap is not None else None,
                "hr": [_segment_hr(t, c["from_m"] * scale, c["to_m"] * scale) for c in sections]}

    runs = [{**row(b, others[b["id"]], gap), "replay": _ghost(others[b["id"]])} for b, gap in found if others.get(b["id"])]
    me = row(a, track, None)
    record = min([me, *runs], key=lambda r: r["elapsed_s"] or math.inf)
    return {"sections": sections, "me": me, "runs": runs, "record": {"id": record["id"], "date": record["date"], "elapsed_s": record["elapsed_s"]}}


def _shapes(s: Store) -> dict[int, list]:
    with connect() as db:
        lines = _lines(db) if "tracks" in s.tables else {}
    return {i: shape for i, line in lines.items() if (shape := _resample(line))}
