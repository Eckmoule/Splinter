"""Données communes aux pages du dashboard : lues une fois dans garmin.db, puis gardées en mémoire.

Le cache est refait quand la base ou les réglages changent, et à chaque changement de jour.

Charge d'entraînement : TRIMP de Banister par sortie (seconde par seconde, voir fit_analysis), estimé
pour les activités sans FC fiable, puis lissé en Fond (CTL, 42 j), Fatigue (ATL, 7 j) et
Fraîcheur (TSB = Fond - Fatigue).
"""

import json
import math
import sqlite3
import statistics
import threading
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from splinter.api import settings
from splinter.config import DB_PATH
from splinter.export import RUN_TYPES, terrain
from splinter.fit_analysis import heart_rate_refs, trimp_rate
from splinter.weather import parse as parse_weather

CTL_DAYS, ATL_DAYS = 42, 7
MIN_TRIMP_PER_MIN = 0.2         # en dessous : capteur FC défaillant, charge estimée
EASY_SHARE_OF_THRESHOLD = 0.85  # « facile » : FC sous 85 % du seuil lactique
DEFAULT_THRESHOLD_HR = 170
FOOT_TYPES = {*RUN_TYPES, "hiking", "walking"}


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=15)
    db.row_factory = sqlite3.Row
    return db


def parse_day(s: str) -> date:
    return date.fromisoformat(s[:10])


def each_day(start: date, end: date):
    while start <= end:
        yield start
        start += timedelta(days=1)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def rnd(v, digits: int = 0):
    """Arrondi qui laisse passer None (et rend un entier si digits = 0)."""
    if v is None:
        return None
    return round(v, digits) if digits else round(v)


def _plain_name(name: str, place: str | None) -> str:
    """« Ville Course à pied » devient « Ville » : le type ajouté par Garmin n'apprend rien."""
    return place if place and name in {f"{place} {kind}" for kind in ("Course à pied", "Trail", "Running", "Trail Running")} else name


class Store:
    """Photographie des données à un instant donné (voir `get`)."""

    def __init__(self) -> None:
        self.today = date.today()
        self.settings = settings.load()
        with connect() as db:
            self.tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.profile = {r["key"]: json.loads(r["raw_json"]) for r in db.execute("SELECT key, raw_json FROM profile")
                            if r["raw_json"]}
            self.series = self._series(db)
            self.threshold_hr = (self.profile.get("lactate_threshold") or {}).get("hr") or DEFAULT_THRESHOLD_HR
            self.easy_hr = round(self.threshold_hr * EASY_SHARE_OF_THRESHOLD)
            self.activities = self._activities(db)
            self.runs = [a for a in self.activities if a["run"]]
            self.days = self._days(db)
            self.loads = self._loads(db)
        self.first_day = parse_day(self.activities[0]["date"]) if self.activities else self.today
        self.fitness = self._fitness()
        self.fitness_by_day = {f["date"]: f for f in self.fitness}
        self.vo2 = self._vo2()
        self.by_id = {a["id"]: a for a in self.activities}
        self._memo: dict = {}

    # --- lecture ------------------------------------------------------------------------------

    def _series(self, db) -> dict[str, list]:
        """Séries Garmin datées : {"endurance": [(date, {...}), ...], ...}."""
        out: dict[str, list] = defaultdict(list)
        if "garmin_series" in self.tables:
            for r in db.execute("SELECT kind, date, value FROM garmin_series ORDER BY date"):
                out[r["kind"]].append((r["date"], json.loads(r["value"])))
        return out

    def _activities(self, db) -> list[dict]:
        has_tracks = "tracks" in self.tables
        rows = db.execute(
            f"""SELECT a.*, f.hr_fixed_pace, f.ef_flat, f.decoupling_pct, f.trimp, w.raw_json AS weather,
                       {"t.hr_hist, t.n AS points" if has_tracks else "NULL AS hr_hist, 0 AS points"},
                       EXISTS (SELECT 1 FROM run_laps l WHERE l.activity_id = a.activity_id
                               AND l.intensity IN ('rest', 'recovery')) AS structured
                FROM activities a
                LEFT JOIN run_fit_metrics f USING (activity_id)
                LEFT JOIN activity_weather w USING (activity_id)
                {"LEFT JOIN tracks t USING (activity_id)" if has_tracks else ""}
                ORDER BY a.start_time""").fetchall()
        names = self.settings["races"]
        out = []
        for r in rows:
            raw = json.loads(r["raw_json"])
            km = (r["distance_m"] or 0) / 1000
            hist = {int(k): v for k, v in json.loads(r["hr_hist"] or "{}").items()}
            star = names.get(str(r["activity_id"]))
            out.append({
                "id": r["activity_id"], "date": r["start_time"][:10], "start": r["start_time"], "type": r["type_key"],
                "run": r["type_key"] in RUN_TYPES, "foot": r["type_key"] in FOOT_TYPES,
                "name": (star or {}).get("name") or _plain_name(r["name"] or "", raw.get("locationName")), "garmin_name": r["name"] or "",
                "race": star is not None, "place": raw.get("locationName"),
                "km": km, "moving_s": r["moving_s"] or r["duration_s"] or 0, "timer_s": r["duration_s"] or 0,
                "elapsed_s": raw.get("elapsedDuration") or r["duration_s"] or 0,
                "d_plus": r["elevation_gain"] or 0, "d_minus": raw.get("elevationLoss") or 0,
                "alt_max": raw.get("maxElevation"), "alt_min": raw.get("minElevation"),
                "avg_hr": r["avg_hr"], "max_hr": r["max_hr"], "kcal": r["calories"] or 0, "steps": raw.get("steps") or 0,
                "cadence": raw.get("averageRunningCadenceInStepsPerMinute"), "power": raw.get("avgPower"),
                "effect": raw.get("trainingEffectLabel"), "vo2max": raw.get("vO2MaxValue"),
                "zones_s": [raw.get(f"hrTimeInZone_{z}") or 0 for z in range(1, 6)],
                "best": {d: raw.get(f"fastestSplit_{d}") for d in (1000, 5000, 10000, 21098, 42195)},
                "terrain": terrain(r["elevation_gain"], km), "structured": bool(r["structured"]),
                "hr_fixed_pace": r["hr_fixed_pace"], "ef": r["ef_flat"], "decoupling": r["decoupling_pct"],
                "trimp": r["trimp"], "weather": parse_weather(r["weather"]), "track": bool(r["points"]),
                "hr_s": sum(hist.values()), "easy_s": sum(v for k, v in hist.items() if k <= self.easy_hr),
            })
        return out

    def _days(self, db) -> dict[str, dict]:
        days = {r["date"]: dict(r) for r in db.execute("SELECT * FROM daily_health ORDER BY date")}
        for r in db.execute("""SELECT date, json_extract(raw_json, '$.floorsAscended') AS floors,
                                      json_extract(raw_json, '$.totalDistanceMeters') AS distance_m,
                                      json_extract(raw_json, '$.bodyBatteryMostRecentValue') AS bb_now
                               FROM health_raw WHERE kind = 'summary'"""):
            if r["date"] in days:
                days[r["date"]].update(floors=r["floors"], distance_m=r["distance_m"], bb_now=r["bb_now"])
        for r in db.execute("""SELECT date, json_extract(raw_json, '$.localSleepStartTimeInMillis') AS s,
                                      json_extract(raw_json, '$.localSleepEndTimeInMillis') AS e
                               FROM health_raw WHERE kind = 'sleep'"""):
            if r["date"] in days and r["s"] and r["e"]:
                midnight = datetime.combine(parse_day(r["date"]), datetime.min.time(), timezone.utc).timestamp()
                # minutes par rapport à minuit, jour du réveil (coucher à 23 h 30 : -30)
                days[r["date"]].update(bed_min=round((r["s"] / 1000 - midnight) / 60),
                                       wake_min=round((r["e"] / 1000 - midnight) / 60))
        # jours sans montre : « FC repos » aberrante calculée par Garmin sur une seule activité
        rhr = sorted(d["rhr"] for d in days.values() if d["rhr"])
        if rhr:
            limit = 1.5 * rhr[len(rhr) // 2]
            for d in days.values():
                if d["rhr"] and d["rhr"] > limit:
                    d["rhr"] = None
        return days

    # --- charge -------------------------------------------------------------------------------

    def _loads(self, db) -> dict[str, float]:
        hr_max, rest_by_day, rest_default = heart_rate_refs(db)
        rates = sorted(a["trimp"] / (a["moving_s"] / 60) for a in self.runs if a["trimp"] and a["moving_s"]
                       and a["trimp"] / (a["moving_s"] / 60) >= MIN_TRIMP_PER_MIN)
        typical = rates[len(rates) // 2] if rates else 1.0
        loads: dict[str, float] = defaultdict(float)
        for a in self.activities:
            minutes = a["moving_s"] / 60
            if a["run"]:
                ok = a["trimp"] and minutes and a["trimp"] / minutes >= MIN_TRIMP_PER_MIN
                a["load"] = a["trimp"] if ok else minutes * typical
            elif a["avg_hr"] and a["timer_s"]:
                rest = rest_by_day.get(a["date"], rest_default)
                a["load"] = a["timer_s"] / 60 * trimp_rate(a["avg_hr"], rest, hr_max)
            else:
                a["load"] = 0.0
            loads[a["date"]] += a["load"]
        return loads

    def _fitness(self) -> list[dict]:
        k_ctl, k_atl = 1 - math.exp(-1 / CTL_DAYS), 1 - math.exp(-1 / ATL_DAYS)
        ctl = atl = 0.0
        out = []
        for d in each_day(self.first_day, self.today):
            tsb = ctl - atl
            load = self.loads.get(d.isoformat(), 0.0)
            ctl += (load - ctl) * k_ctl
            atl += (load - atl) * k_atl
            out.append({"date": d.isoformat(), "load": load, "ctl": ctl, "atl": atl, "tsb": tsb,
                        "ratio": atl / ctl if ctl >= 1 else None})
        return out

    def _vo2(self) -> list[tuple[str, float]]:
        """VO2max : valeur quotidienne dès qu'elle existe, valeur par sortie avant. Les jours sans données
        de sommeil (montre principale non portée), Garmin la recalcule depuis une autre montre : écartés."""
        daily = {d: h["vo2max"] for d, h in self.days.items() if h["vo2max"] and h["sleep_s"]}
        start = min(daily) if daily else "9999"
        per_run = {a["date"]: a["vo2max"] for a in self.runs if a["vo2max"] and a["date"] < start}
        return sorted({**per_run, **daily}.items())

    # --- accès ---------------------------------------------------------------------------------

    def memo(self, key: str, build):
        """Calcul partagé entre les pages (par exemple l'historique du radar), fait une fois par version des données."""
        if key not in self._memo:
            self._memo[key] = build()
        return self._memo[key]

    def ago(self, days: int) -> date:
        return self.today - timedelta(days=days)

    def health_values(self, key: str, end: date, days: int) -> list[float]:
        """Valeurs d'un indicateur santé sur les `days` jours se terminant à `end` (inclus)."""
        out = []
        for i in range(days):
            h = self.days.get((end - timedelta(days=i)).isoformat())
            if h and h.get(key) is not None:
                out.append(h[key])
        return out

    def runs_between(self, start: date, end: date) -> list[dict]:
        a, b = start.isoformat(), end.isoformat()
        return [r for r in self.runs if a <= r["date"] <= b]

    def race_label(self, activity: dict) -> str:
        return activity["name"] or activity["place"] or "Sortie"


_cache: tuple | None = None
_lock = threading.Lock()


def get() -> Store:
    """Données à jour, rechargées seulement si la base, les réglages ou le jour ont changé."""
    global _cache
    key = (DB_PATH.stat().st_mtime_ns, settings.mtime(), date.today())
    with _lock:
        if _cache is None or _cache[0] != key:
            _cache = (key, Store(), {})
        return _cache[1]


def cached(name: str, build):
    """Garde en mémoire le résultat d'une page tant que les données ne changent pas."""
    store = get()
    with _lock:
        pages = _cache[2]
    if name not in pages:
        pages[name] = build(store)
    return pages[name]
