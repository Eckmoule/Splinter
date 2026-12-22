"""Page Évolution : la progression dans le temps (radar semaine par semaine, avant / maintenant, analyses)."""

import math
import statistics
from collections import defaultdict
from datetime import date, timedelta

from splinter.api import form
from splinter.api.stats import ols
from splinter.api.store import Store, parse_day, rnd

TREND_DAYS = 21              # largeur du lissage : environ deux mois de sorties comptent
COMPARE_DAYS = 56           # avant / maintenant : deux fenêtres de 8 semaines
REFERENCE_TEMP_C = 15       # FC à allure fixe ramenée à cette température
HR_FLOOR = 125              # en dessous : erreur manifeste du capteur à 6:00-6:30/km
MIN_T = 2.5                 # une relation n'est affichée que si elle est nette
FIXED_PACE = "6:00-6:30"


def trend(points: list[tuple[str, float]], digits: int = 1) -> list:
    """Tendance, un point par semaine : moyenne locale où les mesures proches pèsent le plus et où
    les valeurs aberrantes ne pèsent presque rien."""
    if not points:
        return []
    xs, ys = [parse_day(d).toordinal() for d, _ in points], [v for _, v in points]
    weight = [1.0] * len(xs)

    def at(x: int) -> float:
        w = [math.exp(-0.5 * ((x - xi) / TREND_DAYS) ** 2) * k for xi, k in zip(xs, weight)]
        return sum(a * b for a, b in zip(w, ys)) / sum(w)

    for _ in range(2):
        gaps = [abs(y - at(x)) for x, y in zip(xs, ys)]
        scale = 6 * statistics.median(gaps) or 1.0
        weight = [max(1e-3, (1 - min(1.0, g / scale) ** 2) ** 2) for g in gaps]
    days = sorted({*range(xs[-1], xs[0], -7), xs[0]})
    return [[date.fromordinal(x).isoformat(), rnd(at(x), digits)] for x in days]


def weekly(s: Store, key: str, digits: int = 1) -> list:
    """Moyenne par semaine d'un indicateur santé (au moins 3 jours mesurés)."""
    acc: dict[str, list] = defaultdict(list)
    for d, h in s.days.items():
        if h.get(key) is not None:
            day = parse_day(d)
            acc[(day - timedelta(days=day.weekday())).isoformat()].append(h[key])
    return [[w, rnd(statistics.fmean(v), digits)] for w, v in sorted(acc.items()) if len(v) >= 3]


# --- FC à allure fixe, corrigée de la température ------------------------------------------------

def fixed_pace(s: Store) -> dict:
    """FC sur le plat à 6:00-6:30/km. La chaleur la fait monter : son effet est mesuré sur l'ensemble
    des sorties (à charge de fond égale), puis retiré pour comparer les saisons entre elles."""
    runs = [r for r in s.runs if r["hr_fixed_pace"] and r["hr_fixed_pace"] >= HR_FLOOR]
    with_temp = [r for r in runs if r["weather"].get("temp_c") is not None]
    ctl = lambda r: s.fitness_by_day[r["date"]]["ctl"]  # noqa: E731
    model = ols([r["hr_fixed_pace"] for r in with_temp], [r["weather"]["temp_c"] for r in with_temp], [ctl(r) for r in with_temp])
    per_degree = model["b"][1] if model and abs(model["t"][1]) >= MIN_T else 0.0
    points, adjusted = [], []
    for r in runs:
        t = r["weather"].get("temp_c")
        fix = r["hr_fixed_pace"] - per_degree * ((t if t is not None else REFERENCE_TEMP_C) - REFERENCE_TEMP_C)
        points.append({"date": r["date"], "hr": rnd(r["hr_fixed_pace"], 1), "temp": rnd(t), "adjusted": rnd(fix, 1), "id": r["id"]})
        adjusted.append((r["date"], fix))
    return {"pace": FIXED_PACE, "points": points, "trend": trend(adjusted), "per_degree": rnd(per_degree, 3),
            "reference_temp": REFERENCE_TEMP_C, "model": model, "adjusted": adjusted}


# --- avant / maintenant --------------------------------------------------------------------------

def then_now(s: Store, fixed: list[tuple[str, float]], engine: list[tuple[str, float]]) -> list[dict]:
    """Chaque indicateur sur les 8 premières semaines, il y a un an et sur les 8 dernières semaines."""
    windows = {"start": (s.first_day, s.first_day + timedelta(days=COMPARE_DAYS - 1)),
               "year": (s.ago(365 + COMPARE_DAYS - 1), s.ago(365)), "now": (s.ago(COMPARE_DAYS - 1), s.today)}

    def between(points, w, stat=statistics.fmean, minimum=2):
        a, b = (x.isoformat() for x in windows[w])
        values = [v for d, v in points if a <= d <= b and v is not None]
        return stat(values) if len(values) >= minimum else None

    health = lambda key: [(d, h[key]) for d, h in s.days.items() if h.get(key) is not None]  # noqa: E731
    per_week = lambda key: (lambda w: sum(r[key] for r in s.runs_between(*windows[w])) / (COMPARE_DAYS / 7))  # noqa: E731
    specs = [
        ("fixed", f"FC à {FIXED_PACE}/km", "bpm", 0, "down", lambda w: between(fixed, w, statistics.median)),
        ("engine", "Distance par battement", "m", 2, "up", lambda w: between(engine, w, statistics.median)),
        ("vo2", "VO2max", "", 1, "up", lambda w: between(s.vo2, w)),
        ("rhr", "FC au repos", "bpm", 1, "down", lambda w: between(health("rhr"), w, minimum=20)),
        ("hrv", "HRV nocturne", "ms", 0, "up", lambda w: between(health("hrv_night"), w, minimum=20)),
        ("km", "Volume hebdomadaire", "km", 1, "up", per_week("km")),
        ("climb", "Dénivelé hebdomadaire", "m", 0, "up", per_week("d_plus")),
        ("longest", "Plus longue sortie", "km", 1, "up", lambda w: max((r["km"] for r in s.runs_between(*windows[w])), default=None)),
        ("sleep", "Score de sommeil", "/100", 0, "up", lambda w: between(health("sleep_score"), w, minimum=20)),
        ("stress", "Stress moyen", "", 0, "down", lambda w: between(health("stress_avg"), w, minimum=20)),
    ]
    out = []
    for key, label, unit, digits, better, value in specs:
        row = {"key": key, "label": label, "unit": unit, "digits": digits, "better": better,
               **{w: rnd(value(w), digits) for w in windows}}
        if row["start"] and row["now"]:
            change = row["now"] - row["start"]
            row["change"] = rnd(change, digits)
            row["change_pct"] = rnd(100 * change / row["start"])
            row["improved"] = change != 0 and (change > 0) == (better == "up")
        out.append(row)
    return out


# --- ce que disent les données -------------------------------------------------------------------

def insights(s: Store, fixed_model: dict | None) -> list[dict]:
    """Relations mesurées sur les données de l'utilisateur. Seules les relations nettes sont gardées."""
    out = []

    def add(key, title, value, text, n, t, scatter=None, axes=None):
        if abs(t) >= MIN_T:
            out.append({"key": key, "title": title, "value": value, "text": text, "n": n, "strength": min(5, round(abs(t) / 2)),
                        "scatter": scatter, "axes": axes})

    comma = lambda v, d=1: f"{v:+.{d}f}".replace(".", ",").replace("-", "−")  # noqa: E731
    if fixed_model:
        heat, base = fixed_model["b"][1] * 10, fixed_model["b"][2] * 10
        runs = [r for r in s.runs if r["hr_fixed_pace"] and r["hr_fixed_pace"] >= HR_FLOOR and r["weather"].get("temp_c") is not None]
        add("chaleur", "La chaleur te coûte", f"{comma(heat)} bpm", "de plus pour chaque tranche de 10 °C, à la même allure sur le plat.",
            fixed_model["n"], fixed_model["t"][1],
            [[r["weather"]["temp_c"], rnd(r["hr_fixed_pace"], 1)] for r in runs], ["Température (°C)", "FC à 6:00-6:30/km"])
        add("fond", "Ton fond te fait gagner", f"{comma(base)} bpm",
            "à la même allure quand ta charge de fond monte de 10 points. C'est la régularité qui paie.",
            fixed_model["n"], fixed_model["t"][2],
            [[rnd(s.fitness_by_day[r["date"]]["ctl"], 1), rnd(r["hr_fixed_pace"], 1)] for r in runs], ["Charge de fond", "FC à 6:00-6:30/km"])

    days = sorted(s.days)
    pair = lambda a, b, shift=0: [  # noqa: E731
        (s.days[d][a], s.days[e][b]) for d in days
        if (e := (parse_day(d) + timedelta(days=shift)).isoformat()) in s.days
        and s.days[d].get(a) is not None and s.days[e].get(b) is not None]

    def simple(key, title, a, b, scale, unit, digits, text, axes, shift=0, show=lambda x: x):
        xy = pair(a, b, shift)
        model = ols([y for _, y in xy], [x for x, _ in xy])
        if model:
            add(key, title, f"{comma(model['b'][1] * scale, digits)} {unit}", text, model["n"], model["t"][1],
                [[rnd(show(x), 2), y] for x, y in xy], axes)

    hours = lambda v: v / 3600  # noqa: E731
    simple("sommeil_hrv", "Une heure de sommeil en plus", "sleep_s", "hrv_night", 3600, "ms de HRV", 1,
           "la même nuit : ton système nerveux récupère mieux quand tu dors plus.", ["Sommeil (h)", "HRV (ms)"], show=hours)
    simple("sommeil_stress", "Bien dormir te détend", "sleep_s", "stress_avg", 3600, "points de stress", 1,
           "dans la journée pour chaque heure de sommeil supplémentaire.", ["Sommeil (h)", "Stress du jour"], show=hours)
    simple("coucher", "Te coucher une heure plus tard", "bed_min", "sleep_score", 60, "points de sommeil", 1,
           "sur le score de la nuit, en moyenne.", ["Heure de coucher (0 = minuit)", "Score de sommeil"], show=lambda v: v / 60)
    simple("stress_nuit", "Une journée stressante", "stress_avg", "sleep_score", 10, "points de sommeil", 1,
           "sur la nuit suivante quand ton stress moyen monte de 10 points.", ["Stress du jour", "Score de la nuit suivante"], shift=1)
    simple("pas_sommeil", "5 000 pas de plus", "steps", "sleep_score", 5000, "points de sommeil", 1,
           "sur la nuit suivante.", ["Pas du jour", "Score de la nuit suivante"], shift=1)
    return sorted(out, key=lambda i: -i["strength"])


def garmin_series(s: Store, kind: str, pick) -> list:
    return [[d, v] for d, value in s.series.get(kind, []) if (v := pick(value)) is not None]


def thin(points: list, step: int = 7) -> list:
    """Un point sur `step`, en gardant toujours le dernier."""
    return points[:: -step][::-1] if points else []


def months(s: Store) -> list[dict]:
    acc: dict[str, dict] = defaultdict(lambda: {"km": 0.0, "d_plus": 0.0, "hours": 0.0, "runs": 0, "longest": 0.0, "easy": 0.0, "hr": 0.0})
    for r in s.runs:
        m = acc[r["date"][:7]]
        m["km"] += r["km"]
        m["d_plus"] += r["d_plus"]
        m["hours"] += r["moving_s"] / 3600
        m["runs"] += 1
        m["longest"] = max(m["longest"], r["km"])
        m["easy"] += r["easy_s"]
        m["hr"] += r["hr_s"]
    out, d = [], s.first_day.replace(day=1)
    while d <= s.today:
        m = acc[d.isoformat()[:7]]
        out.append({"month": d.isoformat()[:7], "km": rnd(m["km"], 1), "d_plus": rnd(m["d_plus"]), "hours": rnd(m["hours"], 1),
                    "runs": m["runs"], "longest": rnd(m["longest"], 1), "easy_pct": rnd(100 * m["easy"] / m["hr"]) if m["hr"] else None})
        d = (d + timedelta(days=32)).replace(day=1)
    return out


def build(s: Store) -> dict:
    history = form.history(s)
    fp = fixed_pace(s)
    engine = form.engine_points(s)
    model = fp.pop("model")
    adjusted = fp.pop("adjusted")
    levels = [x["level"] for x in history["slices"]]
    return {
        "today": s.today.isoformat(), "first_day": s.first_day.isoformat(),
        "radar": {"axes": history["axes"], "slices": history["slices"], "now": history["marks"]["now"],
                  "start_level": levels[0], "best": history["best"], "top": history["top"]},  # même record que le cockpit (meilleur jour)
        "then_now": then_now(s, adjusted, engine),
        "fixed_pace": fp,
        "engine": {"points": [[d, rnd(v, 3)] for d, v in engine], "trend": trend(engine, digits=3)},
        "vo2": thin([[d, rnd(v, 1)] for d, v in s.vo2], 3),
        "fitness": [[f["date"], rnd(f["ctl"], 1), rnd(f["atl"], 1), rnd(f["tsb"], 1)] for f in s.fitness],
        "rhr": weekly(s, "rhr"), "hrv": weekly(s, "hrv_night"),
        "endurance": garmin_series(s, "endurance", lambda v: v.get("avg")),
        "endurance_levels": (s.profile.get("endurance_score") or {}).get("levels"),
        "hill": thin(garmin_series(s, "hill", lambda v: v.get("overall"))),
        "fitness_age": [[d, v["age"], v.get("real")] for d, v in s.series.get("fitness_age", [])],
        "months": months(s),
        "races": [{"date": r["date"], "name": r["name"], "km": rnd(r["km"], 1), "id": r["id"]} for r in s.runs if r["race"]],
        "insights": insights(s, model),
        "easy_hr": s.easy_hr, "threshold_hr": s.threshold_hr,
    }

