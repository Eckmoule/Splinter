"""Page Santé : aujourd'hui et cette semaine, sentinelle, sommeil, calendrier récent, et les constantes depuis le premier jour.
Les calculs sont dans `body`."""

import json
from datetime import date, timedelta

from splinter.api import body
from splinter.api.store import Store, connect, each_day, rnd
from splinter.intraday import MISSING

SERIES = {  # constantes depuis le premier jour : clé -> décimales
    "sleep_s": 0, "sleep_score": 0, "hrv_night": 0, "rhr": 0, "stress_avg": 0, "bb_wake": 0, "steps": 0, "active_kcal": 0,
    "moderate_min": 0, "vigorous_min": 0, "respiration": 1, "spo2": 1, "skin_temp_dev_c": 1,
}
NIGHTS = 14


def _sleep_details(s: Store, count: int) -> list[tuple[str, dict]]:
    """Phases et FC minute par minute des dernières nuits connues, de la plus récente à la plus ancienne."""
    if "sleep_detail" not in s.tables:
        return []
    with connect() as db:
        return [(r["date"], json.loads(r["value"])) for r in
                db.execute("SELECT date, value FROM sleep_detail WHERE date <= ? ORDER BY date DESC LIMIT ?", (s.today.isoformat(), count))]


def last_night(s: Store, details: dict[str, dict]) -> dict | None:
    """Dernière nuit : durées, phases minute par minute si elles sont connues, comparaison à ta normale."""
    day = next((s.ago(i) for i in range(5) if (s.days.get(s.ago(i).isoformat()) or {}).get("sleep_s")), None)
    if not day:
        return None
    h, i = s.days[day.isoformat()], (day - s.first_day).days
    _, cols = body._columns(s)
    usual = {k: body.normal(cols[k], i) for k in ("sleep_s", "sleep_score", "deep_s", "rem_s")}
    keys = ("sleep_s", "deep_s", "light_s", "rem_s", "awake_s", "sleep_score", "bed_min", "wake_min")
    return {"date": day.isoformat(), **{k: h.get(k) for k in keys}, "detail": details.get(day.isoformat()),
            "normal": {k: rnd(v[0]) if v else None for k, v in usual.items()}}


def build(s: Store) -> dict:
    days = list(each_day(s.first_day, s.today))
    series = {k: [rnd((s.days.get(d.isoformat()) or {}).get(k), digits) for d in days] for k, digits in SERIES.items()}
    details = _sleep_details(s, NIGHTS)
    nights = []
    for iso, detail in details:
        h = s.days.get(iso) or {}
        nights.append({"date": iso, "start_local_ms": detail["start_local_ms"], "minutes": detail["minutes"], "stages": detail["stages"],
                       "score": h.get("sleep_score"), "sleep_s": h.get("sleep_s")})
    return {"today": s.today.isoformat(), "start": s.first_day.isoformat(), "n": len(days), "series": series,
            "night": last_night(s, dict(details)), "counters": body.counters(s), "sentinel": body.sentinel(s),
            "clock": body.clock(s), "nights": nights, "calendar": body.calendar(s)}


def day(s: Store, iso: str) -> dict | None:
    """Une journée heure par heure : FC, stress et Body Battery (tranches de 5 min), sommeil, sorties, récupération."""
    d = date.fromisoformat(iso)
    if not s.first_day <= d <= s.today:
        return None
    h, i = s.days.get(iso) or {}, (d - s.first_day).days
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
    return {"date": iso, "recovery": body.recovery(s)[i], "summary": {k: h.get(k) for k in keys},
            "bed_min": h.get("bed_min"), "wake_min": h.get("wake_min"), "next_bed_min": nxt.get("bed_min"),
            "hr": curve(row["hr"]) if row else None, "stress": curve(row["stress"]) if row else None, "bb": curve(row["bb"]) if row else None,
            "night": stages, "activities": acts, "signals": body.night_flags(s, i)}
