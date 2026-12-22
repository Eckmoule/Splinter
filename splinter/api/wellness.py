"""Page Santé : historique quotidien complet, nuits détaillées, courbes sur 24 h."""

import base64
import json
import statistics
from datetime import date

from splinter.api.store import Store, connect, each_day, mean, rnd
from splinter.intraday import BINS, MISSING, RECALL_TRIES

SERIES = {
    "sleep_s": 0, "deep_s": 0, "light_s": 0, "rem_s": 0, "awake_s": 0, "sleep_score": 0, "bed_min": 0, "wake_min": 0,
    "hrv_night": 0, "rhr": 0, "stress_avg": 0, "steps": 0, "active_kcal": 0, "bb_wake": 0,
    "respiration": 1, "spo2": 1, "skin_temp_dev_c": 1, "moderate_min": 0, "vigorous_min": 0,
}
WORN_STEPS = 2000     # en dessous, la montre n'a sans doute pas été portée de la journée
RHYTHM_NIGHTS = 90    # nuits comparées pour les horaires de sommeil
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


def _rhythm(s: Store) -> dict:
    """Horaires de sommeil des premières et des dernières nuits : moyenne, régularité, décalage du week-end."""
    nights = [(date.fromisoformat(d), h) for d, h in sorted(s.days.items()) if h.get("bed_min") is not None]

    def stats(some: list) -> dict | None:
        if len(some) < RHYTHM_NIGHTS // 3:
            return None
        # nuit « de week-end » : réveil un samedi ou un dimanche
        bed = lambda weekend: mean([h["bed_min"] for d, h in some if (d.weekday() >= 5) == weekend])  # noqa: E731
        return {"bed": rnd(mean([h["bed_min"] for _, h in some])), "wake": rnd(mean([h["wake_min"] for _, h in some])),
                "bed_week": rnd(bed(False)), "bed_weekend": rnd(bed(True)),
                "spread": rnd(statistics.pstdev([h["bed_min"] for _, h in some])), "n": len(some)}

    enough = len(nights) >= 2 * RHYTHM_NIGHTS
    return {"then": stats(nights[:RHYTHM_NIGHTS]) if enough else None, "now": stats(nights[-RHYTHM_NIGHTS:])}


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
            "facts": _facts(s), "rhythm": _rhythm(s), "runs": [_run_slot(s, r) for r in s.runs]}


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
