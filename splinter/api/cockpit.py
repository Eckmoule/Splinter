"""Page Cockpit : où j'en suis à l'instant T, mon niveau, toi contre toi, et les prochaines missions."""

import math
import statistics
from datetime import date, timedelta

from splinter.api import body, form
from splinter.api.store import Store, each_day, monday, parse_day, rnd


def week(s: Store) -> dict:
    """Semaine en cours, jour par jour, comparée à la moyenne des quatre précédentes."""
    start = monday(s.today)
    days = []
    for i in range(7):
        d = start + timedelta(days=i)
        rs = [r for r in s.runs if r["date"] == d.isoformat()]
        days.append({"date": d.isoformat(), "km": rnd(sum(r["km"] for r in rs), 1), "d_plus": rnd(sum(r["d_plus"] for r in rs)),
                     "load": rnd(s.loads.get(d.isoformat(), 0)), "future": d > s.today})
    cur = s.runs_between(start, s.today)
    prev = s.runs_between(start - timedelta(days=28), start - timedelta(days=1))
    total = lambda rs, key: sum(r[key] for r in rs)  # noqa: E731
    return {"start": start.isoformat(), "days": days, "runs": len(cur), "km": rnd(total(cur, "km"), 1),
            "d_plus": rnd(total(cur, "d_plus")), "minutes": rnd(total(cur, "moving_s") / 60),
            "usual": {"runs": rnd(len(prev) / 4, 1), "km": rnd(total(prev, "km") / 4, 1),
                      "d_plus": rnd(total(prev, "d_plus") / 4), "minutes": rnd(total(prev, "moving_s") / 240)}}


# --- prochaines missions ----------------------------------------------------------------------

COMPARE_WINDOW = 42


def _state_at(s: Store, d: date) -> dict:
    rs = s.runs_between(d - timedelta(days=COMPARE_WINDOW - 1), d)
    fit = s.fitness_by_day.get(d.isoformat())
    return {"ctl": rnd(fit["ctl"], 1) if fit else None, "km": rnd(sum(r["km"] for r in rs) / 6, 1),
            "d_plus": rnd(sum(r["d_plus"] for r in rs) / 6), "longest": rnd(max((r["km"] for r in rs), default=0), 1)}


def mission(s: Store, goal: dict) -> dict:
    """Objectif à venir : compte à rebours, référence passée (temps à battre) et comparaison avec la
    préparation de l'époque, au même nombre de jours de la course."""
    day = parse_day(goal["date"])
    left = (day - s.today).days
    out = {**goal, "days_left": left}
    ref = s.by_id.get(goal.get("reference"))
    if ref:
        out["ref"] = {"id": ref["id"], "name": ref["name"], "date": ref["date"], "km": rnd(ref["km"], 1), "d_plus": rnd(ref["d_plus"]),
                      "elapsed_s": rnd(ref["elapsed_s"]), "avg_hr": rnd(ref["avg_hr"])}
        then = parse_day(ref["date"]) - timedelta(days=left)
        if left > 0 and then >= s.first_day:
            out["ghost"] = {"then_date": then.isoformat(), "now": _state_at(s, s.today), "then": _state_at(s, then)}
    return out


def missions(s: Store) -> list[dict]:
    """Objectifs à venir. Sans objectif principal choisi (ou s'il est passé), c'est le plus long."""
    goals = [g for g in s.settings["goals"] if parse_day(g["date"]) >= s.today]
    if goals and not any(g.get("main") for g in goals):
        longest = max(goals, key=lambda g: g["distance_km"])
        goals = [{**g, "main": g is longest} for g in goals]
    return [mission(s, g) for g in goals]


# --- toi contre toi : aux mêmes dates l'an dernier ----------------------------------------------

YEAR = timedelta(days=364)   # 52 semaines : on compare aussi les mêmes jours de la semaine
MIRROR_PAST = 120            # jours d'historique sur la courbe
MIRROR_AHEAD = (60, 240)     # la courbe de l'an dernier continue jusqu'à l'objectif principal, dans ces limites

# critère, nom, unité, décimales, sens du progrès, écart en dessous duquel c'est une égalité
DUEL = [("volume", "Volume", "km", 1, "up", 0.5), ("climb", "Dénivelé", "m", 0, "up", 20),
        ("engine", "Rendement", "m/batt.", 2, "up", 0.01), ("rhr", "FC repos", "bpm", 0, "down", 0.5),
        ("sleep", "Sommeil", "/100", 0, "up", 1)]


def _period(s: Store, start: date, end: date) -> dict:
    """Valeurs des critères du duel sur une période (la moitié des jours au moins mesurés pour la santé)."""
    rs = s.runs_between(start, end)
    days = [s.days.get(d.isoformat()) or {} for d in each_day(start, end)]
    need = max(1, math.ceil(len(days) / 2))

    def health(key):
        values = [h[key] for h in days if h.get(key) is not None]
        return statistics.fmean(values) if len(values) >= need else None

    ef = [r["ef"] for r in rs if r["ef"] and not r["structured"] and r["moving_s"] >= 1800]
    return {"volume": sum(r["km"] for r in rs), "climb": sum(r["d_plus"] for r in rs),
            "engine": statistics.fmean(ef) if ef else None, "rhr": health("rhr"), "sleep": health("sleep_score")}


def duel(s: Store, start: date, end: date) -> dict:
    """La période contre la même période 52 semaines plus tôt, critère par critère."""
    now, then = _period(s, start, end), _period(s, start - YEAR, end - YEAR)
    rows, me, past = [], 0, 0
    for key, label, unit, digits, better, tie in DUEL:
        a, b = now[key], then[key]
        if a is None or b is None:
            winner = None
        elif abs(a - b) < tie:
            winner = "egal"
        else:
            winner = "toi" if (a > b) == (better == "up") else "passe"
        me += winner == "toi"
        past += winner == "passe"
        rows.append({"key": key, "label": label, "unit": unit, "digits": digits, "now": rnd(a, digits), "then": rnd(b, digits), "winner": winner})
    return {"from": start.isoformat(), "to": end.isoformat(), "then_from": (start - YEAR).isoformat(), "then_to": (end - YEAR).isoformat(),
            "rows": rows, "me": me, "past": past, "result": "win" if me > past else "loss" if past > me else "draw"}


def season(s: Store) -> dict:
    """Bilan des semaines complètes de l'année en cours, chacune contre la même semaine de l'an dernier."""
    week = monday(date(s.today.year, 1, 1))
    if week.year < s.today.year:
        week += timedelta(days=7)
    tally, streak = {"win": 0, "draw": 0, "loss": 0}, 0
    while week + timedelta(days=6) < monday(s.today):
        result = duel(s, week, week + timedelta(days=6))["result"]
        tally[result] += 1
        streak = streak + 1 if result == "win" else 0
        week += timedelta(days=7)
    return {"year": s.today.year, **tally, "streak": streak}


def mirror(s: Store, goals: list[dict]) -> dict | None:
    """Fond actuel et fond aux mêmes dates l'an dernier (la courbe de l'an dernier continue après aujourd'hui),
    courses de l'an dernier et objectifs à venir, duel de la semaine et bilan de l'année."""
    if s.today - s.first_day < YEAR + timedelta(days=MIRROR_PAST):
        return None
    ctl = lambda d: (s.fitness_by_day.get(d.isoformat()) or {}).get("ctl")  # noqa: E731
    main = next((g for g in goals if g.get("main")), None)
    ahead = min(MIRROR_AHEAD[1], max(MIRROR_AHEAD[0], main["days_left"] + 14)) if main else MIRROR_AHEAD[0]
    start, end = s.ago(MIRROR_PAST), s.today + timedelta(days=ahead)
    gap = ctl(s.today) - ctl(s.today - YEAR)
    out = {
        "today": s.today.isoformat(), "start": start.isoformat(), "end": end.isoformat(),
        "now": [[d.isoformat(), rnd(ctl(d), 1)] for d in each_day(start, s.today)],
        "then": [[d.isoformat(), rnd(ctl(d - YEAR), 1)] for d in each_day(start, end) if ctl(d - YEAR) is not None],
        "ctl_now": rnd(ctl(s.today), 1), "ctl_then": rnd(ctl(s.today - YEAR), 1), "gap": rnd(gap, 1),
        "races": [{"date": (parse_day(r["date"]) + YEAR).isoformat(), "real_date": r["date"], "name": r["name"], "id": r["id"],
                   "km": rnd(r["km"], 1), "ctl": rnd(ctl(parse_day(r["date"])), 1)}
                  for r in s.runs if r["race"] and start <= parse_day(r["date"]) + YEAR <= end],
        "goals": [{"date": g["date"], "name": g["name"], "main": bool(g.get("main"))} for g in goals if start <= parse_day(g["date"]) <= end],
        "week": duel(s, monday(s.today), s.today), "season": season(s),
    }
    if main and main.get("ghost") and main.get("ref"):
        out["prep"] = {"goal": main["name"], "days_left": main["days_left"], "ref": main["ref"]["name"], "ref_date": main["ref"]["date"],
                       "now": main["ghost"]["now"]["ctl"], "then": main["ghost"]["then"]["ctl"]}
    return out


def build(s: Store) -> dict:
    history = form.history(s)
    ahead = missions(s)
    weekly = {x["date"]: x["level"] for x in [*history["slices"], history["best"]]}  # avec le jour du record, qui tombe entre deux semaines
    return {
        "date": s.today.isoformat(), "index": form.today_index(s), "phase": form.phase(s), "alert": body.serious_alert(s),
        "radar": {"axes": history["axes"], "marks": history["marks"], "best": history["best"], "frozen_on": history["frozen_on"],
                  "goal_label": history["goal_label"], "top": history["top"]},
        "levels": history["daily"], "levels_weekly": sorted(weekly.items()), "tiers": form.tiers(history),
        "fitness": [[f["date"], rnd(f["ctl"], 1), rnd(f["atl"], 1)] for f in s.fitness[-120:]],
        "week": week(s), "missions": ahead, "mirror": mirror(s, ahead),
        "last_run": (lambda r: {"id": r["id"], "name": r["name"], "date": r["date"], "km": rnd(r["km"], 1),
                                "minutes": rnd(r["moving_s"] / 60), "avg_hr": rnd(r["avg_hr"]), "d_plus": rnd(r["d_plus"])})(s.runs[-1])
        if s.runs else None,
    }
