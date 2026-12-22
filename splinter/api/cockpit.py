"""Page Cockpit : où j'en suis à l'instant T, mon niveau, toi contre toi, et les prochaines missions."""

import json
import math
import statistics
from datetime import date, timedelta

from splinter.api import form
from splinter.api.store import Store, connect, each_day, mean, monday, parse_day, rnd

FOCUS_MIN_GAP = 92          # au-delà de 92 % de la cible, le point n'est pas cité par le mot du maître
BASELINE_DAYS = 60
SPARK_DAYS = 45

VITALS = [
    {"key": "hrv_night", "label": "HRV nocturne", "unit": "ms", "domain": "recup", "better": "up"},
    {"key": "rhr", "label": "FC repos", "unit": "bpm", "domain": "coeur", "better": "down"},
    {"key": "stress_avg", "label": "Stress", "unit": "", "domain": "coeur", "better": "down", "full_day": True},
    {"key": "bb_wake", "label": "Énergie au réveil", "unit": "%", "domain": "energie", "better": "up"},
    {"key": "respiration", "label": "Respiration", "unit": "/min", "domain": "recup", "better": "none", "digits": 1},
    {"key": "steps", "label": "Pas", "unit": "", "domain": "energie", "better": "up", "full_day": True},
    {"key": "active_kcal", "label": "Calories actives", "unit": "kcal", "domain": "energie", "better": "up", "full_day": True},
]


def _vital(s: Store, spec: dict) -> dict | None:
    """Dernière valeur (jour complet pour les cumuls), comparée à la normale des 60 jours précédents."""
    first = 1 if spec.get("full_day") else 0
    found = next(((s.ago(i), s.days[s.ago(i).isoformat()][spec["key"]]) for i in range(first, 8)
                  if (s.days.get(s.ago(i).isoformat()) or {}).get(spec["key"]) is not None), None)
    if not found:
        return None
    day, value = found
    base = s.health_values(spec["key"], day - timedelta(days=1), BASELINE_DAYS)
    out = {k: spec[k] for k in ("key", "label", "unit", "domain", "better")}
    digits = spec.get("digits", 0)
    out.update(value=rnd(value, digits), date=day.isoformat(),
               spark=[rnd((s.days.get((day - timedelta(days=i)).isoformat()) or {}).get(spec["key"]), digits)
                      for i in range(SPARK_DAYS - 1, -1, -1)])
    if len(base) >= 20:
        m, sd = statistics.fmean(base), statistics.pstdev(base)
        out.update(normal=rnd(m, digits), low=rnd(max(0.0, m - sd), digits), high=rnd(m + sd, digits))
        z = (value - m) / sd if sd else 0
        side = "normal" if abs(z) < 0.6 else "up" if z > 0 else "down"
        out["state"] = ("neutral" if spec["better"] == "none" or side == "normal"
                        else "good" if side == spec["better"] else "watch")
    return out


def night(s: Store) -> dict | None:
    """Dernière nuit : durées, phases minute par minute si elles sont connues, comparaison à la normale."""
    day = next((s.ago(i) for i in range(5) if (s.days.get(s.ago(i).isoformat()) or {}).get("sleep_s")), None)
    if not day:
        return None
    h = s.days[day.isoformat()]
    detail = None
    if "sleep_detail" in s.tables:
        with connect() as db:
            row = db.execute("SELECT value FROM sleep_detail WHERE date=?", (day.isoformat(),)).fetchone()
            detail = json.loads(row[0]) if row else None
    keys = ("sleep_s", "deep_s", "light_s", "rem_s", "awake_s", "sleep_score", "bed_min", "wake_min", "hrv_night", "sleep_hr")
    return {"date": day.isoformat(), **{k: h.get(k) for k in keys}, "detail": detail,
            "normal": {k: rnd(mean(s.health_values(k, day - timedelta(days=1), 28))) for k in ("sleep_s", "deep_s", "rem_s", "sleep_score")}}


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


# --- le mot du maître -------------------------------------------------------------------------

def sensei(index: dict, ph: dict, focus: list[dict], next_goal: dict | None) -> str:
    """Conseil du jour, construit par règles à partir des indicateurs affichés sur la page."""
    score = index["score"]
    parts = {p["key"]: p for p in index["parts"]}
    weakest = min(index["parts"], key=lambda p: p["score"], default=None)
    if score is None:
        first = "Je n'ai pas encore vu ta nuit. Lance une mise à jour et reviens me voir."
    elif ph["key"] == "surcharge":
        first = "Le bambou qui plie ne rompt pas : ta charge a bondi, accorde-toi deux jours faciles."
    elif score >= 75:
        first = "Tous les signaux sont au vert. Si tu as une séance exigeante en tête, c'est aujourd'hui."
    elif score >= 60:
        first = "Bons signaux ce matin. Une sortie facile te fera progresser sans entamer tes réserves."
    elif score >= 45:
        first = "Ton corps est dans sa normale. Reste en endurance et garde l'intensité pour un meilleur jour."
    else:
        first = "Ton corps demande du repos. Marcher, s'étirer, dormir : c'est aussi de l'entraînement."
    second = ""
    if score is not None and weakest and weakest["score"] < 40:
        second = {"hrv": "Ta HRV est basse par rapport à ta normale.", "rhr": "Ta fréquence au repos est plus haute que d'habitude.",
                  "sleep": "La nuit a été courte ou agitée.", "energy": "Tu as peu d'énergie en réserve ce matin.",
                  "fresh": "La fatigue des derniers entraînements est encore là."}[weakest["key"]]
    elif parts.get("fresh") and parts["fresh"]["score"] >= 85 and ph["key"] != "pic":
        second = "Tes jambes sont très fraîches : le moment est bon pour relancer la machine."
    third = ""
    if next_goal and next_goal["days_left"] <= 200:
        weeks = next_goal["days_left"] // 7
        third = f"{next_goal['name']} est dans {weeks} semaines : chaque sortie compte."
    elif focus:
        third = focus[0]["action"]
    return " ".join(x for x in (first, second, third) if x)


def build(s: Store) -> dict:
    history = form.history(s)
    index, ph = form.today_index(s), form.phase(s)
    focus = [f for f in form.focus(s) if f["progress"] < FOCUS_MIN_GAP]
    ahead = missions(s)
    return {
        "date": s.today.isoformat(), "index": index, "phase": ph,
        "radar": {"axes": history["axes"], "marks": history["marks"], "best": history["best"], "frozen_on": history["frozen_on"],
                  "goal_label": history["goal_label"], "top": history["top"]},
        "levels": history["daily"], "tiers": form.tiers(history),
        "fitness": [[f["date"], rnd(f["ctl"], 1), rnd(f["atl"], 1)] for f in s.fitness[-120:]],
        "vitals": [v for v in (_vital(s, spec) for spec in VITALS) if v],
        "night": night(s), "week": week(s), "missions": ahead, "mirror": mirror(s, ahead),
        "sensei": sensei(index, ph, focus, ahead[0] if ahead else None),
        "last_run": (lambda r: {"id": r["id"], "name": r["name"], "date": r["date"], "km": rnd(r["km"], 1),
                                "minutes": rnd(r["moving_s"] / 60), "avg_hr": rnd(r["avg_hr"]), "d_plus": rnd(r["d_plus"])})(s.runs[-1])
        if s.runs else None,
    }
