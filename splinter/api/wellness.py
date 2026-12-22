"""Page Santé : météo intérieure, constantes, sentinelle, énergie, sommeil, activité, constats, courbes sur 24 h.
Les calculs sont dans `body`."""

import base64
import json
from datetime import date, timedelta

from splinter.api import body
from splinter.api.store import Store, connect, each_day, rnd
from splinter.intraday import BINS, MISSING, RECALL_TRIES

SERIES = {
    "sleep_s": 0, "deep_s": 0, "light_s": 0, "rem_s": 0, "awake_s": 0, "sleep_score": 0, "bed_min": 0, "wake_min": 0,
    "hrv_night": 0, "rhr": 0, "stress_avg": 0, "steps": 0, "active_kcal": 0, "bb_wake": 0,
    "respiration": 1, "spo2": 1, "skin_temp_dev_c": 1, "moderate_min": 0, "vigorous_min": 0,
}
WORN_STEPS = 2000     # en dessous, la montre n'a sans doute pas été portée de la journée
QUARTERS = 96         # courbes sur 24 h : un point par quart d'heure
MIN_MEASURED = 0.35   # part minimale de la journée pour être affichée


def _facts(s: Store) -> list[dict]:
    """Quelques chiffres marquants, sur les journées où la montre a été portée."""
    worn = [(d, h) for d, h in sorted(s.days.items()) if h.get("sleep_s") and (h.get("steps") or 0) >= WORN_STEPS]
    out = []

    def best(key, label, field, unit, pick, show=rnd):
        values = [(d, h[field]) for d, h in worn if h.get(field) is not None]
        if values:
            d, v = pick(values, key=lambda x: x[1])
            out.append({"key": key, "label": label, "value": show(v), "unit": unit, "date": d})

    best("night", "Plus longue nuit", "sleep_s", "s", max)
    best("score", "Meilleur score de sommeil", "sleep_score", "/100", max)
    best("hrv", "HRV la plus haute", "hrv_night", "ms", max)
    best("rhr", "FC de repos la plus basse", "rhr", "bpm", min)
    best("calm", "Journée la plus calme", "stress_avg", "de stress", min)
    best("active", "Journée la plus active", "active_kcal", "kcal", max)
    return out


def _run_slot(s: Store, r: dict) -> list:
    """[jour depuis le début, km, minute de départ, durée en minutes, identifiant]"""
    hour, minute = r["start"][11:16].split(":")
    return [(date.fromisoformat(r["date"]) - s.first_day).days, rnd(r["km"], 1), int(hour) * 60 + int(minute), rnd(r["elapsed_s"] / 60), r["id"]]


def build(s: Store) -> dict:
    days = list(each_day(s.first_day, s.today))
    series = {k: [rnd((s.days.get(d.isoformat()) or {}).get(k), digits) for d in days] for k, digits in SERIES.items()}
    nights = []
    if "sleep_detail" in s.tables:
        with connect() as db:
            for r in db.execute("SELECT date, value FROM sleep_detail ORDER BY date DESC LIMIT 14"):
                h, detail = s.days.get(r["date"]) or {}, json.loads(r["value"])
                nights.append({"date": r["date"], "start_local_ms": detail["start_local_ms"], "minutes": detail["minutes"],
                               "stages": detail["stages"], "score": h.get("sleep_score"), "sleep_s": h.get("sleep_s")})
    return {"today": s.today.isoformat(), "start": s.first_day.isoformat(), "n": len(days), "series": series, "nights": nights,
            "facts": _facts(s), "runs": [_run_slot(s, r) for r in s.runs],
            "weather": body.weather_page(s), "sentinel": body.sentinel(s), "energy": body.energy(s, _recent_curves(s)),
            "clock": body.clock(s), "activity": body.activity(s), "insights": body.insights(s)}


def _recent_curves(s: Store) -> dict[str, tuple]:
    """Stress et Body Battery des derniers jours mesurés, tranche par tranche (pour savoir ce qui vide la batterie)."""
    if "intraday" not in s.tables:
        return {}
    since = (s.today - timedelta(days=body.CAUSE_DAYS + 7)).isoformat()
    with connect() as db:
        return {r["date"]: (r["stress"], r["bb"]) for r in db.execute("SELECT date, stress, bb FROM intraday WHERE date >= ? AND bb IS NOT NULL", (since,))}


def day(s: Store, iso: str) -> dict | None:
    """Une journée heure par heure : FC, stress et Body Battery (tranches de 5 min), sommeil, sorties, météo."""
    d = date.fromisoformat(iso)
    if not s.first_day <= d <= s.today:
        return None
    h = s.days.get(iso) or {}
    with connect() as db:
        row = db.execute("SELECT hr, stress, bb FROM intraday WHERE date=?", (iso,)).fetchone() if "intraday" in s.tables else None
        night = db.execute("SELECT value FROM sleep_detail WHERE date=?", (iso,)).fetchone() if "sleep_detail" in s.tables else None
    curve = lambda blob: [None if v == MISSING else v for v in blob] if blob else None  # noqa: E731
    stages = None
    if night:
        detail = json.loads(night["value"])
        stages = {"start_local_ms": detail["start_local_ms"], "minutes": detail["minutes"], "stages": detail["stages"]}
    nxt = s.days.get((d + timedelta(days=1)).isoformat()) or {}
    keys = ("sleep_score", "sleep_s", "deep_s", "rem_s", "stress_avg", "bb_wake", "bb_high", "bb_low", "rhr", "hrv_night",
            "steps", "active_kcal", "moderate_min", "vigorous_min", "respiration", "spo2", "skin_temp_dev_c")
    acts = [{"id": a["id"], "name": a["name"], "run": a["run"], "km": rnd(a["km"], 1), "minutes": rnd(a["elapsed_s"] / 60),
             "start": int(a["start"][11:13]) * 60 + int(a["start"][14:16])} for a in s.activities if a["date"] == iso and a.get("start")]
    return {"date": iso, "weather": body.weather(s)["days"][(d - s.first_day).days], "summary": {k: h.get(k) for k in keys},
            "bed_min": h.get("bed_min"), "wake_min": h.get("wake_min"), "next_bed_min": nxt.get("bed_min"),
            "hr": curve(row["hr"]) if row else None, "stress": curve(row["stress"]) if row else None, "bb": curve(row["bb"]) if row else None,
            "night": stages, "activities": acts, "signals": body.sentinel_flags(s).get(iso, [])}


def landscape(s: Store, metric: str) -> dict:
    """Courbe de chaque journée mesurée (FC, stress ou Body Battery), un octet par quart d'heure, 255 = pas de mesure.

    Les journées sont celles où la FC est connue : les trois mesures partagent donc les mêmes dates.
    `waiting` : journées encore archivées chez Garmin, récupérées peu à peu à chaque synchro."""
    dates, data, waiting = [], bytearray(), 0
    if "intraday" in s.tables:
        per = BINS // QUARTERS
        with connect() as db:
            waiting = db.execute("""SELECT COUNT(*) FROM intraday i JOIN daily_health h USING (date)
                                    WHERE i.hr IS NULL AND i.tries < ? AND h.max_hr IS NOT NULL""", (RECALL_TRIES,)).fetchone()[0]
            for r in db.execute(f"SELECT date, hr, {metric} AS v FROM intraday WHERE hr IS NOT NULL ORDER BY date"):
                if r["date"] != s.today.isoformat() and sum(v != MISSING for v in r["hr"]) < BINS * MIN_MEASURED:
                    continue
                blob = r["v"] or bytes([MISSING]) * BINS
                dates.append(r["date"])
                for i in range(0, BINS, per):
                    known = [v for v in blob[i:i + per] if v != MISSING]
                    data.append(round(sum(known) / len(known)) if known else MISSING)
    return {"metric": metric, "bins": QUARTERS, "dates": dates, "data": base64.b64encode(data).decode(), "waiting": waiting}
