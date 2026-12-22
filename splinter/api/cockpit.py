"""Page Cockpit : où j'en suis à l'instant T, quoi travailler, et les prochaines missions."""

import json
import statistics
from datetime import date, timedelta

from splinter.api import form
from splinter.api.store import Store, connect, mean, monday, parse_day, rnd

FOCUS_MIN_GAP = 92          # au-delà de 92 % de la cible, le point n'est pas signalé
BASELINE_DAYS = 60
SPARK_DAYS = 45
FLOW_DAYS = 2               # courbes 24 h : aujourd'hui et hier
MISSING = 255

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


def flow(s: Store) -> dict:
    """FC, stress et Body Battery des dernières 48 h (une valeur par tranche de 5 min), avec les activités."""
    out = {"start": s.ago(FLOW_DAYS - 1).isoformat(), "bins": 288, "hr": [], "stress": [], "bb": [], "activities": []}
    rows = {}
    if "intraday" in s.tables:
        with connect() as db:
            rows = {r["date"]: r for r in db.execute("SELECT date, hr, stress, bb FROM intraday WHERE date >= ?", (out["start"],))}
    for i in range(FLOW_DAYS - 1, -1, -1):
        r = rows.get(s.ago(i).isoformat())
        for key in ("hr", "stress", "bb"):
            blob = r[key] if r else None
            out[key] += [None if v == MISSING else v for v in blob] if blob else [None] * 288
    for a in s.activities:
        if a["date"] >= out["start"]:
            hh, mm = int(a["start"][11:13]), int(a["start"][14:16])
            offset = (parse_day(a["date"]) - parse_day(out["start"])).days * 288 + (hh * 60 + mm) // 5
            out["activities"].append({"name": a["name"], "from": offset, "to": offset + max(1, round(a["elapsed_s"] / 300)),
                                      "km": rnd(a["km"], 1)})
    return out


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

GHOST_DAYS = 200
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
            if goal.get("main"):
                race_day = parse_day(ref["date"])
                curve = lambda origin, stop: [[-i, rnd(s.fitness_by_day[(origin - timedelta(days=i)).isoformat()]["ctl"], 1)]  # noqa: E731
                                              for i in range(GHOST_DAYS, stop - 1, -1)
                                              if (origin - timedelta(days=i)).isoformat() in s.fitness_by_day]
                out["ghost"].update(then_curve=curve(race_day, 0), now_curve=curve(day, max(0, left)))
    return out


def missions(s: Store) -> list[dict]:
    """Objectifs à venir. Sans objectif principal choisi (ou s'il est passé), c'est le plus long."""
    goals = [g for g in s.settings["goals"] if parse_day(g["date"]) >= s.today]
    if goals and not any(g.get("main") for g in goals):
        longest = max(goals, key=lambda g: g["distance_km"])
        goals = [{**g, "main": g is longest} for g in goals]
    return [mission(s, g) for g in goals]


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
    history = form.radar_history(s)
    index, ph = form.today_index(s), form.phase(s)
    focus = [f for f in form.focus(s) if f["progress"] < FOCUS_MIN_GAP]
    ahead = missions(s)
    best = max(history["slices"], key=lambda x: x["level"])
    return {
        "date": s.today.isoformat(), "index": index, "phase": ph,
        "radar": {"axes": history["axes"], "marks": history["marks"], "best": best,
                  "levels": [[x["date"], x["level"]] for x in history["slices"]]},
        "focus": focus, "strengths": form.strengths(s, history)[:3],
        "fitness": [[f["date"], rnd(f["ctl"], 1), rnd(f["atl"], 1)] for f in s.fitness[-120:]],
        "vitals": [v for v in (_vital(s, spec) for spec in VITALS) if v],
        "night": night(s), "flow": flow(s), "week": week(s), "missions": ahead,
        "sensei": sensei(index, ph, focus, ahead[0] if ahead else None),
        "last_run": (lambda r: {"id": r["id"], "name": r["name"], "date": r["date"], "km": rnd(r["km"], 1),
                                "minutes": rnd(r["moving_s"] / 60), "avg_hr": rnd(r["avg_hr"]), "d_plus": rnd(r["d_plus"])})(s.runs[-1])
        if s.runs else None,
    }
