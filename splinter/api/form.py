"""État de forme : radar personnel, indice du jour, phase d'entraînement, points à travailler.

Le radar compare l'utilisateur à lui-même : pour chaque axe, 0 = sa pire période, 100 = sa meilleure
période depuis le début des données (fenêtres glissantes de 4 à 8 semaines). Aucune norme extérieure.
"""

import statistics
from datetime import date, timedelta

from splinter.api.stats import clamp
from splinter.api.store import Store, mean, parse_day, rnd

WARMUP_DAYS = 42            # premières semaines ignorées : fenêtres encore incomplètes
TRAINING_WINDOW = 42        # volume et dénivelé : moyenne par semaine sur 6 semaines
HEALTH_WINDOW = 28
ENGINE_WINDOW = 56          # distance par battement : peu de sorties mesurables par semaine

# --- radar ------------------------------------------------------------------------------------

AXES = [
    {"key": "fond", "label": "Endurance", "unit": "", "digits": 0,
     "help": "Charge de fond : moyenne sur 42 jours de l'effort de tes séances, calculé depuis la FC."},
    {"key": "volume", "label": "Volume", "unit": "km/sem", "digits": 0,
     "help": "Kilomètres par semaine, moyenne sur 6 semaines."},
    {"key": "grimpe", "label": "Dénivelé", "unit": "m/sem", "digits": 0,
     "help": "Dénivelé positif par semaine, moyenne sur 6 semaines."},
    {"key": "vo2", "label": "VO2max", "unit": "", "digits": 1,
     "help": "Estimation Garmin, moyenne sur 4 semaines."},
    {"key": "moteur", "label": "Rendement", "unit": "m/batt.", "digits": 2,
     "help": "Mètres parcourus à chaque battement de cœur sur le plat, médiane sur 8 semaines."},
    {"key": "coeur", "label": "FC repos", "unit": "bpm", "digits": 0, "lower": True,
     "help": "Fréquence cardiaque au repos, moyenne sur 4 semaines. Plus elle est basse, plus le score monte."},
    {"key": "hrv", "label": "HRV", "unit": "ms", "digits": 0,
     "help": "Variabilité cardiaque nocturne, moyenne sur 4 semaines. Elle monte avec la récupération."},
    {"key": "sommeil", "label": "Sommeil", "unit": "/100", "digits": 0,
     "help": "Score de sommeil, moyenne sur 4 semaines."},
]


def _axis_values(s: Store, d: date, engine: list[tuple[str, float]]) -> dict[str, float | None]:
    """Valeur brute de chaque axe à la date d."""
    iso = d.isoformat()
    week_runs = s.runs_between(d - timedelta(days=TRAINING_WINDOW - 1), d)
    since_engine = (d - timedelta(days=ENGINE_WINDOW)).isoformat()
    eng = [v for day, v in engine if since_engine < day <= iso]
    since_vo2 = (d - timedelta(days=HEALTH_WINDOW)).isoformat()
    vo2 = [v for day, v in s.vo2 if since_vo2 < day <= iso] or [v for day, v in s.vo2 if day <= iso][-1:]

    def health(key: str):
        values = s.health_values(key, d, HEALTH_WINDOW)
        return mean(values) if len(values) >= 10 else None

    weeks = TRAINING_WINDOW / 7
    fit = s.fitness_by_day.get(iso)
    return {
        "fond": fit["ctl"] if fit else None,
        "volume": sum(r["km"] for r in week_runs) / weeks,
        "grimpe": sum(r["d_plus"] for r in week_runs) / weeks,
        "vo2": mean(vo2),
        "moteur": statistics.median(eng) if len(eng) >= 3 else None,
        "coeur": health("rhr"), "hrv": health("hrv_night"), "sommeil": health("sleep_score"),
    }


def engine_points(s: Store) -> list[tuple[str, float]]:
    """Distance par battement des sorties continues d'au moins 30 min (les fractionnés faussent le calcul)."""
    return [(r["date"], r["ef"]) for r in s.runs if r["ef"] and not r["structured"] and r["moving_s"] >= 1800]


def radar_history(s: Store) -> dict:
    """Valeurs et scores de chaque axe, semaine par semaine, plus aujourd'hui, il y a un mois et un an."""
    engine = engine_points(s)
    start = s.first_day + timedelta(days=WARMUP_DAYS)
    days = []
    d = s.today
    while d >= start:
        days.append(d)
        d -= timedelta(days=7)
    days.reverse()
    marks = {"now": s.today, "month": s.ago(28), "year": s.ago(365)}
    raw = {d: _axis_values(s, d, engine) for d in {*days, *[m for m in marks.values() if m >= start]}}

    # valeurs manquantes (montre non portée, trop peu de sorties) : dernière valeur connue
    last: dict[str, float] = {}
    for d in sorted(raw):
        for a in AXES:
            v = raw[d][a["key"]]
            if v is None:
                raw[d][a["key"]] = last.get(a["key"])
            else:
                last[a["key"]] = v

    bounds = {}
    for a in AXES:
        known = [(v[a["key"]], d) for d, v in raw.items() if v[a["key"]] is not None]
        lo, hi = min(known), max(known)
        bounds[a["key"]] = (hi, lo) if a.get("lower") else (lo, hi)  # (pire, meilleure)

    def score(key: str, v: float | None) -> float:
        (worst, _), (best, _) = bounds[key]
        return clamp(100 * (v - worst) / (best - worst)) if v is not None and best != worst else 0.0

    def slice_at(d: date) -> dict:
        scores = [round(score(a["key"], raw[d][a["key"]]), 1) for a in AXES]
        return {"date": d.isoformat(), "scores": scores, "level": round(statistics.fmean(scores), 1),
                "values": [rnd(raw[d][a["key"]], a["digits"] or 0) for a in AXES]}

    return {
        "axes": [{**a, "best": rnd(bounds[a["key"]][1][0], a["digits"]), "best_date": bounds[a["key"]][1][1].isoformat(),
                  "worst": rnd(bounds[a["key"]][0][0], a["digits"])} for a in AXES],
        "slices": [slice_at(d) for d in days],
        "marks": {k: slice_at(d) for k, d in marks.items() if d in raw},
    }


# --- indice du jour ---------------------------------------------------------------------------

HRV_BASELINE, RHR_BASELINE = 60, 60


def _z(value: float, base: list[float]) -> float | None:
    if len(base) < 20:
        return None
    sd = statistics.pstdev(base)
    return (value - statistics.fmean(base)) / sd if sd else 0.0


def today_index(s: Store) -> dict:
    """Indice de forme du jour (0-100) : HRV, FC repos, sommeil, énergie et fraîcheur, chacun noté sur 100.
    50 = ta normale. La dernière nuit connue sert de référence si celle d'aujourd'hui manque."""
    day = next((s.ago(i) for i in range(7) if (s.days.get(s.ago(i).isoformat()) or {}).get("sleep_s")), s.today)
    h = s.days.get(day.isoformat()) or {}
    before = day - timedelta(days=1)
    parts = []

    def add(key, label, weight, score, value, detail):
        if score is not None:
            parts.append({"key": key, "label": label, "weight": weight, "score": round(clamp(score)),
                          "value": value, "detail": detail})

    hrv_base = s.health_values("hrv_night", before, HRV_BASELINE)
    if h.get("hrv_night") and (z := _z(h["hrv_night"], hrv_base)) is not None:
        add("hrv", "HRV", 25, 50 + 25 * z, f"{h['hrv_night']} ms", f"ta normale : {mean(hrv_base):.0f} ms")
    rhr_base = s.health_values("rhr", before, RHR_BASELINE)
    if h.get("rhr") and (z := _z(h["rhr"], rhr_base)) is not None:
        add("rhr", "FC repos", 20, 50 - 25 * z, f"{h['rhr']} bpm", f"ta normale : {mean(rhr_base):.0f} bpm")
    if h.get("sleep_score"):
        hours = h["sleep_s"] / 3600
        add("sleep", "Sommeil", 25, h["sleep_score"], f"{int(hours)} h {round(hours % 1 * 60):02d}",
            f"score {h['sleep_score']}")
    if h.get("bb_wake"):
        add("energy", "Énergie au réveil", 15, h["bb_wake"], f"{h['bb_wake']} %", "Body Battery")
    fit = s.fitness[-1]
    if fit["ctl"] >= 1:
        add("fresh", "Fraîcheur", 15, 50 + 2 * fit["tsb"], f"{fit['tsb']:+.0f}".replace("-", "−"),
            "fond moins fatigue")
    total = sum(p["weight"] for p in parts)
    score = round(sum(p["score"] * p["weight"] for p in parts) / total) if total else None
    label = None if score is None else ("au top" if score >= 80 else "en forme" if score >= 65
                                        else "correct" if score >= 50 else "à ménager" if score >= 35 else "au repos")
    return {"score": score, "label": label, "date": day.isoformat(), "parts": parts}


# --- phase d'entraînement ---------------------------------------------------------------------

RATIO_PEAK = 1.5
RECOVERY_DAYS = 28          # après une course : phase de récupération
PAUSE_DAYS = 10
PEAK_SHARE = 0.85           # part du meilleur fond de l'année pour parler de pic de forme
CTL_STEP = 4                # variation sur 28 jours considérée comme nette

PHASES = {
    "surcharge": ("Surcharge", "alerte"), "recuperation": ("Récupération", "info"), "pause": ("Pause", "info"),
    "pic": ("Pic de forme", "ok"), "construction": ("Construction", "ok"), "reprise": ("Reprise", "ok"),
    "decharge": ("Décharge", "attention"), "maintien": ("Maintien", "info"),
}


def phase(s: Store) -> dict:
    now = s.fitness[-1]
    before = s.fitness[-29] if len(s.fitness) > 28 else s.fitness[0]
    year = s.fitness[-365:]
    top = max(year, key=lambda f: f["ctl"])
    delta = now["ctl"] - before["ctl"]
    last_run = s.runs[-1] if s.runs else None
    idle = (s.today - parse_day(last_run["date"])).days if last_run else 999
    race = next((r for r in reversed(s.runs) if r["race"] and (s.today - parse_day(r["date"])).days <= RECOVERY_DAYS), None)

    if now["ratio"] and now["ratio"] > RATIO_PEAK and now["atl"] > 20:
        key, text = "surcharge", "Ta charge récente dépasse largement ce à quoi ton corps est habitué. Lève le pied quelques jours."
    elif race and delta < CTL_STEP:
        since = (s.today - parse_day(race["date"])).days
        key = "recuperation"
        text = (f"{since} jours après {race['name']}. Ton fond redescend, c'est normal et utile : "
                + ("tes jambes sont reposées, tu peux relancer en douceur." if now["tsb"] > 5 else "laisse encore la fatigue tomber."))
    elif idle >= PAUSE_DAYS:
        key, text = "pause", f"Aucune sortie depuis {idle} jours. Une sortie facile de 30 minutes suffit pour relancer."
    elif now["ctl"] >= PEAK_SHARE * top["ctl"] and now["tsb"] >= 0:
        key, text = "pic", "Fond élevé et jambes fraîches : c'est le moment de courir vite ou de viser une course."
    elif delta >= CTL_STEP:
        key, text = "construction", "Ton fond monte et ton corps suit. Continue, en gardant une semaine plus légère de temps en temps."
    elif delta <= -CTL_STEP and (now["ratio"] or 0) >= 1:
        key, text = "reprise", "La charge remonte après un creux. Augmente progressivement, pas plus de 10 % par semaine."
    elif delta <= -CTL_STEP:
        key, text = "decharge", "Ton fond baisse depuis quatre semaines. Deux ou trois sorties régulières suffisent à inverser la courbe."
    else:
        key, text = "maintien", "Ton niveau est stable. Ajoute un peu de volume ou une séance de qualité pour progresser."
    label, tone = PHASES[key]
    return {
        "key": key, "label": label, "tone": tone, "text": text, "idle_days": idle,
        "ctl": rnd(now["ctl"], 1), "atl": rnd(now["atl"], 1), "tsb": rnd(now["tsb"], 1), "ratio": rnd(now["ratio"], 2),
        "ctl_28d": rnd(before["ctl"], 1), "peak": {"ctl": rnd(top["ctl"], 1), "date": top["date"]},
    }


# --- points à travailler, points forts --------------------------------------------------------

TARGETS = {"runs_per_week": 3, "easy_pct": 75, "sleep_h": 7.0, "bed_spread_min": 45, "decoupling": 5.0}
SHOE_LIMIT_M = 700_000


def _hm(hours: float) -> str:
    total = round(hours * 60)
    return f"{total // 60} h {total % 60:02d}"


def focus(s: Store) -> list[dict]:
    """Ce qui mérite de l'attention en ce moment, du plus au moins important. `progress` : 0-100 vers la cible."""
    out = []

    def add(key, title, value, target, progress, why, action):
        out.append({"key": key, "title": title, "value": value, "target": target,
                    "progress": round(clamp(progress)), "why": why, "action": action})

    recent = s.runs_between(s.ago(27), s.today)
    per_week = len(recent) / 4
    if per_week < TARGETS["runs_per_week"] - 0.3:
        add("regularite", "Régularité", f"{per_week:.1f} sortie{'s' if per_week >= 2 else ''}/sem.".replace(".", ",", 1),
            f"{TARGETS['runs_per_week']} par semaine", 100 * per_week / TARGETS["runs_per_week"],
            "C'est ce qui pèse le plus sur ton fond : il fond en deux à trois semaines sans régularité.",
            "Bloque trois créneaux courts plutôt qu'une grosse sortie.")

    six_weeks = s.runs_between(s.ago(41), s.today)
    hr_s = sum(r["hr_s"] for r in six_weeks)
    if hr_s > 3600 * 2:
        easy = 100 * sum(r["easy_s"] for r in six_weeks) / hr_s
        if easy < TARGETS["easy_pct"] - 5:
            add("intensite", "Endurance facile", f"{easy:.0f} % du temps", f"{TARGETS['easy_pct']} %",
                100 * easy / TARGETS["easy_pct"],
                f"Courir sous {s.easy_hr} bpm développe l'endurance sans fatiguer. Tu cours souvent au-dessus.",
                f"Sur tes sorties tranquilles, ralentis dès que la FC dépasse {s.easy_hr}.")

    sleep = mean(s.health_values("sleep_s", s.today, 28))
    if sleep and sleep / 3600 < TARGETS["sleep_h"]:
        hours = sleep / 3600
        add("sommeil", "Durée de sommeil", f"{_hm(hours)} par nuit", "7 h", 100 * (hours - 5) / (TARGETS["sleep_h"] - 5),
            "Chez toi, une heure de sommeil en plus se voit dès le lendemain dans la HRV et le stress.",
            "Avance le coucher de 20 à 30 minutes les soirs de semaine.")

    beds = s.health_values("bed_min", s.today, 28)
    if len(beds) >= 14:
        spread = statistics.pstdev(beds)
        if spread > TARGETS["bed_spread_min"]:
            add("rythme", "Horaires de coucher", f"± {spread:.0f} min", f"± {TARGETS['bed_spread_min']} min",
                100 * TARGETS["bed_spread_min"] / spread,
                "Des horaires qui varient beaucoup perturbent la récupération, même à durée égale.",
                "Vise la même heure de coucher à 30 minutes près.")

    hrv7, hrv60 = s.health_values("hrv_night", s.today, 7), s.health_values("hrv_night", s.ago(7), 60)
    if len(hrv7) >= 4 and len(hrv60) >= 20:
        m7, m60, sd = statistics.fmean(hrv7), statistics.fmean(hrv60), statistics.pstdev(hrv60)
        if m7 < m60 - 0.5 * sd:
            add("hrv", "HRV", f"{m7:.0f} ms", f"{m60:.0f} ms", 100 * m7 / m60,
                "Ta HRV des 7 dernières nuits est sous ta normale : ton corps récupère moins bien.",
                "Remplace une séance intense par du facile et soigne le sommeil.")

    stress7, stress60 = mean(s.health_values("stress_avg", s.today, 7)), mean(s.health_values("stress_avg", s.ago(7), 60))
    if stress7 and stress60 and stress7 > stress60 + 4:
        add("stress", "Stress", f"{stress7:.0f}", f"{stress60:.0f}", 100 * stress60 / stress7,
            "Ton stress moyen de la semaine dépasse ta normale des deux derniers mois.",
            "Une sortie facile ou dix minutes de respiration font baisser la courbe.")

    flat = [r["decoupling"] for r in s.runs_between(s.ago(120), s.today)
            if r["decoupling"] is not None and r["terrain"] == "plat" and r["moving_s"] >= 3600]
    if len(flat) >= 3 and (drift := statistics.median(flat)) > TARGETS["decoupling"]:
        add("derive", "Tenue sur la durée", f"{drift:.1f} % de dérive".replace(".", ","), "5 %",
            100 * TARGETS["decoupling"] / drift,
            "Sur tes sorties longues, ton cœur s'emballe en seconde moitié à allure égale.",
            "Allonge une sortie facile par semaine, sans accélérer à la fin.")

    worn = sorted((g for g in s.profile.get("gear") or [] if g.get("status") == "active" and (g.get("distance_m") or 0) > SHOE_LIMIT_M),
                  key=lambda g: -g["distance_m"])
    if worn:
        detail = ", ".join(f"{g['name']} ({g['distance_m'] / 1000:.0f} km)" for g in worn)
        add("chaussures", "Chaussures", f"{worn[0]['distance_m'] / 1000:.0f} km", "700 km", 100 * SHOE_LIMIT_M / worn[0]["distance_m"],
            f"Selon Garmin : {detail}. Au-delà de 600 à 800 km, l'amorti n'est plus garanti.",
            "Change de paire, ou retire les anciennes dans Garmin Connect si c'est déjà fait.")
    return sorted(out, key=lambda f: f["progress"])


def strengths(s: Store, history: dict) -> list[dict]:
    """Ce qui va bien : axes proches du record personnel, et nets progrès sur un an."""
    marks = history["marks"]
    out = []
    for i, a in enumerate(history["axes"]):
        now = marks["now"]
        if now["scores"][i] >= 75:
            out.append({"key": a["key"], "label": a["label"], "value": now["values"][i], "unit": a["unit"],
                        "score": round(now["scores"][i]), "text": f"à {now['scores'][i]:.0f} % de ton meilleur niveau"})
        elif "year" in marks and now["scores"][i] - marks["year"]["scores"][i] >= 20:
            gain = now["scores"][i] - marks["year"]["scores"][i]
            out.append({"key": a["key"], "label": a["label"], "value": now["values"][i], "unit": a["unit"],
                        "score": round(now["scores"][i]), "text": f"+{gain:.0f} points sur un an"})
    return sorted(out, key=lambda x: -x["score"])
