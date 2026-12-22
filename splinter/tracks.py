"""Tracés GPS compacts des activités, pour les cartes et les vues 3D du dashboard.

Les fichiers .fit contiennent un point par seconde : trop lourds à relire à chaque affichage. On en
garde une version réduite dans la table `tracks` (recalculée si TRACKS_VERSION change) :

- `data`     : points rééchantillonnés (position, altitude, distance, FC, vitesse, cadence, puissance) ;
- `line`     : tracé simplifié, pour afficher toutes les sorties sur une même carte ;
- `cells`    : cases d'environ 200 m traversées (exploration du territoire) ;
- `hr_hist`  : secondes passées à chaque FC (part d'endurance quelle que soit la zone choisie).

Traitement local : aucune requête à Garmin.
"""

import json
import math
import os
import sqlite3
import zlib
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import fitdecode

from splinter.config import FIT_DIR

TRACKS_VERSION = 2        # 2 : altitude et FC sur le tracé simplifié
MAX_POINTS = 3000        # points gardés par sortie (une sortie d'1 h : un point toutes les 2 s)
MAX_SPEED_MS = 15.0      # au-delà, saut du GPS : point ignoré (une sortie à pied ne dépasse pas 10 m/s)
MAX_DT_S = 10            # écart au-delà duquel on considère une pause
MOVING_SPEED = 0.5       # m/s
LINE_TOLERANCE_M = 4.0   # précision du tracé simplifié
CELL_ZOOM = 17           # cases = tuiles web au zoom 17 (environ 210 m de côté en France)
POOL_FROM = 12           # à partir de ce nombre de fichiers, traitement en parallèle
EARTH_M = 6371008.8
SEMICIRCLE = 180.0 / 2**31

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
    activity_id  INTEGER PRIMARY KEY,
    version      INTEGER NOT NULL,
    n            INTEGER NOT NULL,   -- nombre de points gardés (0 : pas de GPS)
    west REAL, south REAL, east REAL, north REAL,
    data         BLOB,               -- JSON compressé (zlib) : t, lat, lon, alt, dist, hr, speed, cad, power
    line         TEXT,               -- JSON [[lon, lat, altitude, fc], ...] simplifié (0 : pas de mesure)
    cells        TEXT,               -- JSON ["x/y", ...] au zoom CELL_ZOOM
    hr_hist      TEXT                -- JSON {"fc": secondes en mouvement}
);
"""


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance en mètres entre deux points (degrés)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_M * math.asin(min(1.0, math.sqrt(a)))


def _read(path) -> list[dict]:
    """Points de mesure du fichier .fit, GPS ou non, sans les sauts de position."""
    points = []
    t0 = prev = last_fix = None
    with fitdecode.FitReader(str(path), check_crc=fitdecode.CrcCheck.DISABLED) as fr:
        for frame in fr:
            if not isinstance(frame, fitdecode.FitDataMessage) or frame.name != "record":
                continue
            v = {f.name: f.value for f in frame.fields}
            ts = v.get("timestamp")
            if ts is None:
                continue
            t0 = t0 or ts
            t = (ts - t0).total_seconds()
            speed = v.get("enhanced_speed")
            if speed is None:
                speed = v.get("speed")
            dt = 0.0 if prev is None else t - prev
            prev = t
            if dt > MAX_DT_S or (speed is not None and speed < MOVING_SPEED):
                dt = 0.0
            lat, lon = v.get("position_lat"), v.get("position_long")
            if lat is not None and lon is not None:
                lat, lon = lat * SEMICIRCLE, lon * SEMICIRCLE
                if last_fix:
                    gap = haversine(last_fix[1], last_fix[2], lat, lon)
                    if gap > MAX_SPEED_MS * max(1.0, t - last_fix[0]) + 30:
                        lat = lon = None
                if lat is not None:
                    last_fix = (t, lat, lon)
            else:
                lat = lon = None
            cad = v.get("cadence")
            if cad is not None:
                cad = 2 * (cad + (v.get("fractional_cadence") or 0))  # FIT : foulées/min par jambe
            alt = v.get("enhanced_altitude")
            points.append({
                "t": t, "dt": dt, "lat": lat, "lon": lon, "alt": alt if alt is not None else v.get("altitude"),
                "dist": v.get("distance"), "hr": v.get("heart_rate") or None, "speed": speed,
                "cad": cad or None, "power": v.get("power") or None,
            })
    return points


def _resample(points: list[dict]) -> list[dict]:
    """Au plus MAX_POINTS points, moyennés par fenêtres de temps régulières (position : le premier)."""
    if len(points) <= MAX_POINTS:
        step = 0.0
    else:
        step = (points[-1]["t"] - points[0]["t"]) / MAX_POINTS
    if step <= 1:
        return points
    out, bucket, limit = [], [], points[0]["t"] + step

    def flush():
        first = bucket[0]
        row = {k: first[k] for k in ("t", "lat", "lon", "alt", "dist")}
        for key in ("hr", "speed", "cad", "power"):
            values = [p[key] for p in bucket if p[key] is not None]
            row[key] = sum(values) / len(values) if values else None
        out.append(row)

    for p in points:
        if p["t"] >= limit and bucket:
            flush()
            bucket = []
            while p["t"] >= limit:
                limit += step
        bucket.append(p)
    if bucket:
        flush()
        last = {**out[-1], **{k: bucket[-1][k] for k in ("t", "lat", "lon", "alt", "dist")}}
        out.append(last)
    return out


def simplify(coords: list[tuple[float, float]], tolerance_m: float = LINE_TOLERANCE_M) -> list[int]:
    """Douglas-Peucker (itératif) sur des points (lon, lat) : indices à garder, tolérance en mètres."""
    if len(coords) < 3:
        return list(range(len(coords)))
    kx = math.cos(math.radians(coords[0][1])) * math.pi * EARTH_M / 180
    ky = math.pi * EARTH_M / 180
    xy = [(lon * kx, lat * ky) for lon, lat in coords]
    keep = [False] * len(xy)
    keep[0] = keep[-1] = True
    stack = [(0, len(xy) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = xy[a], xy[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best, idx = 0.0, None
        for i in range(a + 1, b):
            px, py = xy[i]
            if norm:
                # distance au segment, pas à la droite (boucles : départ et arrivée confondus)
                u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (norm * norm)))
                d = math.hypot(px - ax - u * dx, py - ay - u * dy)
            else:
                d = math.hypot(px - ax, py - ay)
            if d > best:
                best, idx = d, i
        if idx is not None and best > tolerance_m:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [i for i, k in enumerate(keep) if k]


def cell_of(lat: float, lon: float, zoom: int = CELL_ZOOM) -> tuple[int, int]:
    """Tuile web (x, y) contenant le point."""
    n = 2**zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def _cells(fixes: list[tuple[float, float]]) -> list[str]:
    """Cases traversées, en comblant les écarts entre deux points (interpolation tous les 50 m)."""
    seen: dict[tuple[int, int], None] = {}
    for i, (lat, lon) in enumerate(fixes):
        if i:
            plat, plon = fixes[i - 1]
            gap = haversine(plat, plon, lat, lon)
            steps = int(gap // 50)
            if 0 < steps < 40:  # au-delà de 2 km : coupure du GPS, on n'invente pas le trajet
                for k in range(1, steps + 1):
                    u = k / (steps + 1)
                    seen[cell_of(plat + (lat - plat) * u, plon + (lon - plon) * u)] = None
        seen[cell_of(lat, lon)] = None
    return [f"{x}/{y}" for x, y in seen]


def build(path) -> dict:
    """Version compacte d'un fichier .fit (voir la table `tracks`)."""
    points = _read(path)
    hist: dict[int, float] = {}
    for p in points:
        if p["hr"] and p["dt"]:
            hist[int(p["hr"])] = hist.get(int(p["hr"]), 0.0) + p["dt"]
    fixes = [p for p in points if p["lat"] is not None]
    result = {"hr_hist": json.dumps({str(k): round(v) for k, v in sorted(hist.items())}), "n": 0}
    if len(fixes) < 20:
        return result
    kept = _resample(fixes)
    col = lambda key, nd: [None if p[key] is None else round(p[key], nd) if nd else int(round(p[key])) for p in kept]  # noqa: E731
    data = {
        "t": col("t", 0), "lat": col("lat", 6), "lon": col("lon", 6), "alt": col("alt", 1), "dist": col("dist", 0),
        "hr": col("hr", 0), "speed": col("speed", 2), "cad": col("cad", 0), "power": col("power", 0),
    }
    coords = [(p["lon"], p["lat"]) for p in fixes]
    lons, lats = [c[0] for c in coords], [c[1] for c in coords]
    result.update(
        n=len(kept), west=min(lons), south=min(lats), east=max(lons), north=max(lats),
        data=zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9),
        line=json.dumps([[round(fixes[i]["lon"], 5), round(fixes[i]["lat"], 5), round(fixes[i]["alt"] or 0),
                          round(fixes[i]["hr"] or 0)] for i in simplify(coords)], separators=(",", ":")),
        cells=json.dumps(_cells([(p["lat"], p["lon"]) for p in fixes]), separators=(",", ":")),
    )
    return result


def load(db: sqlite3.Connection, activity_id: int) -> dict | None:
    """Points compacts d'une activité, ou None si elle n'a pas de GPS."""
    row = db.execute("SELECT data FROM tracks WHERE activity_id=? AND n>0", (activity_id,)).fetchone()
    return json.loads(zlib.decompress(row[0])) if row else None


def _build_one(activity_id: int) -> tuple[int, dict | None, str | None]:
    """Traite un fichier (dans un autre processus si besoin) : (id, résultat, erreur)."""
    try:
        return activity_id, build(FIT_DIR / f"{activity_id}.fit"), None
    except (OSError, fitdecode.FitError) as e:
        return activity_id, None, str(e)


def _build_all(ids: list[int]):
    """Résultats au fil de l'eau, en parallèle quand il y a beaucoup de fichiers."""
    if len(ids) < POOL_FROM:
        yield from map(_build_one, ids)
        return
    done: set[int] = set()
    try:
        with ProcessPoolExecutor(max_workers=max(2, min(8, (os.cpu_count() or 4) - 4))) as pool:
            for result in pool.map(_build_one, ids, chunksize=4):
                done.add(result[0])
                yield result
    except (BrokenProcessPool, OSError):  # parallélisme indisponible : on termine un par un
        yield from map(_build_one, [i for i in ids if i not in done])


def process(db: sqlite3.Connection) -> int:
    """Traite les activités dont le .fit n'a pas encore de tracé compact (ou une ancienne version)."""
    db.executescript(SCHEMA)
    todo = [r[0] for r in db.execute(
        """SELECT a.activity_id FROM activities a LEFT JOIN tracks t USING (activity_id)
           WHERE a.fit_status = 'ok' AND (t.version IS NULL OR t.version < ?) ORDER BY a.start_time""",
        (TRACKS_VERSION,),
    )]
    if not todo:
        return 0
    print(f"Tracés GPS : {len(todo)} activité(s) ...")
    cols = ("n", "west", "south", "east", "north", "data", "line", "cells", "hr_hist")
    for i, (aid, row, error) in enumerate(_build_all(todo), 1):
        if row is None:
            print(f"  {aid} : lecture impossible ({error})")
            continue
        db.execute(
            f"INSERT OR REPLACE INTO tracks (activity_id, version, {', '.join(cols)}) "
            f"VALUES (?, ?, {', '.join('?' * len(cols))})",
            (aid, TRACKS_VERSION, *[row.get(c) for c in cols]),
        )
        if i % 50 == 0 or i == len(todo):
            db.commit()
            print(f"  {i}/{len(todo)}")
    db.commit()
    return len(todo)
