"""Page Santé, les calculs : météo intérieure, sentinelle, réservoir d'énergie, horloge biologique,
minutes d'activité, et ce qui t'aide ou te nuit. Tout est comparé à toi-même, jamais à une norme."""

import math
import statistics
from datetime import date, timedelta

from splinter.api.store import Store, each_day, mean, rnd
from splinter.intraday import BINS, MISSING

# --- outils ---------------------------------------------------------------------------------------

BASELINE_DAYS = 60       # « ta normale » : les 60 jours précédents
BASELINE_MIN = 14        # au moins 14 mesures pour parler de normale


def _columns(s: Store) -> tuple[list[date], dict]:
    """Jours depuis le premier, et accès aux mesures quotidiennes par clé (None si absente)."""
    days = list(each_day(s.first_day, s.today))
    cache: dict[str, list] = {}

    def col(key: str) -> list:
        if key not in cache:
            cache[key] = [(s.days.get(d.isoformat()) or {}).get(key) for d in days]
        return cache[key]
    return days, col


def _normal(values: list, i: int, days: int = BASELINE_DAYS, floor: float = 1.0, least: int = BASELINE_MIN):
    """Médiane et écart robuste des `days` mesures qui précèdent le jour i ; None s'il y en a trop peu."""
    window = [v for v in values[max(0, i - days):i] if v is not None]
    if len(window) < least:
        return None
    mid = statistics.median(window)
    spread = statistics.median(abs(v - mid) for v in window) * 1.4826
    return mid, max(spread, floor)


def _z(values: list, i: int, floor: float) -> float | None:
    v = values[i]
    base = _normal(values, i, floor=floor)
    return None if v is None or base is None else max(-3.0, min(3.0, (v - base[0]) / base[1]))


def _clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


# --- météo intérieure -----------------------------------------------------------------------------

WEATHER = [  # (score minimal, code, nom)
    (75, "soleil", "Grand soleil"),
    (63, "eclaircies", "Éclaircies"),
    (52, "nuageux", "Nuageux"),
    (0, "orage", "Orage"),
]
WEATHER_WEIGHTS = {"sleep": 0.3, "battery": 0.25, "calm": 0.2, "recovery": 0.25}


def _code(score: float) -> str:
    return next(code for low, code, _ in WEATHER if score >= low)


def weather(s: Store) -> dict:
    """Météo de chaque jour, de 0 (orage) à 100 (grand soleil), depuis le sommeil, l'énergie au réveil,
    le stress et la récupération (HRV et FC repos comparées à ta normale). Calculée une fois par version des données."""
    def build() -> dict:
        days, col = _columns(s)
        sleep, battery, stress, hrv, rhr = col("sleep_score"), col("bb_wake"), col("stress_avg"), col("hrv_night"), col("rhr")
        signals = sentinel_flags(s)
        out = []
        for i, d in enumerate(days):
            parts = {}
            if sleep[i] is not None:
                parts["sleep"] = sleep[i]
            if battery[i] is not None:
                parts["battery"] = battery[i]
            if stress[i] is not None:
                parts["calm"] = _clamp(120 - 2 * stress[i])  # stress moyen 25 -> 70, 45 -> 30
            zh, zr = _z(hrv, i, 4), _z(rhr, i, 1.5)  # FC repos : plus basse = mieux récupéré
            zs = [z for z in (zh, None if zr is None else -zr) if z is not None]
            if zs:
                parts["recovery"] = _clamp(50 + 14 * mean(zs))
            if len(parts) < 2 or not ({"sleep", "battery"} & parts.keys()):
                out.append(None)
                continue
            score = sum(WEATHER_WEIGHTS[k] * v for k, v in parts.items()) / sum(WEATHER_WEIGHTS[k] for k in parts)
            out.append({"score": rnd(score), "code": _code(score), "parts": {k: rnd(v) for k, v in parts.items()},
                        "signal": len(signals.get(d.isoformat(), ()))})
        return {"start": days[0].isoformat(), "days": out}
    return s.memo("weather", build)


def weather_page(s: Store) -> dict:
    """Pour le haut de la page : météo de chaque jour (compacte) et le détail du jour."""
    w = weather(s)
    days = w["days"]
    today_i = next((i for i in range(len(days) - 1, -1, -1) if days[i]), None)
    today = None
    if today_i is not None:
        d = (s.first_day + timedelta(days=today_i)).isoformat()
        h = s.days.get(d) or {}
        _, col = _columns(s)
        base = lambda key, floor: _normal(col(key), today_i, floor=floor)  # noqa: E731
        hrv_n, rhr_n = base("hrv_night", 4), base("rhr", 1.5)
        today = {"date": d, **days[today_i], "name": next(n for low, c, n in WEATHER if c == days[today_i]["code"]),
                 "sleep_score": h.get("sleep_score"), "sleep_s": h.get("sleep_s"), "bb_wake": h.get("bb_wake"),
                 "stress_avg": h.get("stress_avg"), "hrv": h.get("hrv_night"), "rhr": h.get("rhr"),
                 "hrv_normal": rnd(hrv_n[0]) if hrv_n else None, "rhr_normal": rnd(rhr_n[0], 1) if rhr_n else None}
    return {"start": w["start"], "scores": [d and d["score"] for d in days], "codes": [d and d["code"] for d in days],
            "signals": [d["signal"] if d else 0 for d in days], "today": today,
            "names": {c: n for _, c, n in WEATHER}, "levels": [{"code": c, "name": n, "from": low} for low, c, n in WEATHER]}


# --- sentinelle -----------------------------------------------------------------------------------

SENTINEL_DAYS = 30       # normale de la sentinelle : 30 nuits précédentes
SENSORS = [  # clé, libellé, unité, chiffres, sens qui inquiète (+1 : en hausse), écart minimal, écart en multiples de la dispersion
    ("skin_temp_dev_c", "Température cutanée", "°C", 1, +1, 0.6, 2.5),
    ("respiration", "Respiration", "/min", 1, +1, 1.0, 2.5),
    ("spo2", "Oxygène (SpO2)", "%", 1, -1, 2.0, 2.5),
    ("rhr", "FC repos", "bpm", 0, +1, 4.0, 2.5),
    ("hrv_night", "HRV nocturne", "ms", 0, -1, None, 2.5),  # HRV : au moins 15 % sous la normale
]
HRV_DROP = 0.15
ALERT_SENSORS = 2        # la sentinelle s'allume quand au moins deux capteurs s'écartent ensemble
SENTINEL_HISTORY = 365
SENTINEL_SPARK = 60


def _sensor_state(values: list, i: int, sensor: tuple) -> dict | None:
    key, _, _, digits, way, least, k = sensor
    v = values[i]
    base = _normal(values, i, days=SENTINEL_DAYS, floor=0.1, least=10)
    if v is None or base is None:
        return None
    mid, spread = base
    gap = (v - mid) * way  # positif : dans le sens qui inquiète
    limit = max(least if least is not None else HRV_DROP * mid, k * spread)
    return {"value": rnd(v, digits), "normal": rnd(mid, digits), "dev": rnd(v - mid, digits), "flag": gap >= limit,
            "level": rnd(max(0.0, gap) / limit, 2)}


def sentinel_flags(s: Store) -> dict[str, list[str]]:
    """Capteurs qui s'écartent de leur normale, nuit par nuit (seulement les nuits concernées)."""
    def build() -> dict:
        days, col = _columns(s)
        out: dict[str, list[str]] = {}
        for sensor in SENSORS:
            values = col(sensor[0])
            for i in range(len(days)):
                st = _sensor_state(values, i, sensor)
                if st and st["flag"]:
                    out.setdefault(days[i].isoformat(), []).append(sensor[0])
        return out
    return s.memo("sentinel", build)


def sentinel(s: Store) -> dict:
    days, col = _columns(s)
    flags = sentinel_flags(s)
    last = len(days) - 1
    sensors = []
    for sensor in SENSORS:
        key, label, unit, digits = sensor[:4]
        values = col(key)
        # dernière nuit mesurée pour ce capteur (souvent aujourd'hui)
        i = next((j for j in range(last, max(-1, last - 4), -1) if values[j] is not None), None)
        state = _sensor_state(values, i, sensor) if i is not None else None
        spark = []
        for j in range(max(0, last - SENTINEL_SPARK + 1), last + 1):
            base = _normal(values, j, days=SENTINEL_DAYS, floor=0.1, least=10)
            spark.append([days[j].isoformat(), rnd(values[j], digits), rnd(base[0], digits) if base else None])
        sensors.append({"key": key, "label": label, "unit": unit, "digits": digits, "worse": "up" if sensor[4] > 0 else "down",
                        "date": days[i].isoformat() if i is not None else None, **(state or {}), "spark": spark})
    # épisodes : nuits consécutives où au moins deux capteurs s'écartent ensemble
    episodes = []
    since = (s.today - timedelta(days=SENTINEL_HISTORY)).isoformat()
    for d in sorted(flags):
        if d < since or len(flags[d]) < ALERT_SENSORS:
            continue
        if episodes and (date.fromisoformat(d) - date.fromisoformat(episodes[-1]["to"])).days <= 1:
            e = episodes[-1]
            e["to"] = d
            e["sensors"] = sorted(set(e["sensors"]) | set(flags[d]))
            e["peak"] = max(e["peak"], len(flags[d]))
        else:
            episodes.append({"from": d, "to": d, "sensors": sorted(flags[d]), "peak": len(flags[d])})
    latest = max((x["date"] for x in sensors if x["date"]), default=None)  # dernière nuit mesurée
    now = flags.get(latest, []) if latest else []
    return {"sensors": sensors, "episodes": list(reversed(episodes)), "today": {"count": len(now), "sensors": now},
            "measured_from": next((days[i].isoformat() for i, v in enumerate(col("skin_temp_dev_c")) if v is not None), None)}


# --- réservoir d'énergie --------------------------------------------------------------------------

ENERGY_DAYS = 56
ENERGY_WEEKS = 12
CAUSE_DAYS = 28
LOW_STRESS, HIGH_STRESS = 26, 51  # Garmin : 0-25 repos, 26-50 stress léger, 51 et plus stress moyen à élevé


def energy(s: Store, intraday: dict[str, tuple]) -> dict:
    """Body Battery : rechargée la nuit, dépensée le jour ; bilan par semaine ; ce qui la vide le plus.
    `intraday` : {date: (stress, bb)} des derniers jours (288 tranches de 5 min)."""
    days, col = _columns(s)
    charged, low, wake = col("sleep_bb_change"), col("bb_low"), col("bb_wake")
    rows = []
    for i, d in enumerate(days):
        # dépense du jour : du réveil au coucher, c'est-à-dire le niveau au réveil moins celui du coucher
        # (= réveil du lendemain moins la recharge de la nuit) ; les petites recharges de la journée sont déduites
        nxt = i + 1 < len(days) and wake[i] is not None and wake[i + 1] is not None and charged[i + 1] is not None
        spent = max(0, wake[i] - (wake[i + 1] - charged[i + 1])) if nxt else None
        rows.append({"date": d.isoformat(), "charged": charged[i], "spent": spent, "wake": wake[i], "low": low[i]})
    weeks: dict[str, dict] = {}
    for r in rows:
        d = date.fromisoformat(r["date"])
        w = weeks.setdefault((d - timedelta(days=d.weekday())).isoformat(), {"charged": 0, "spent": 0, "days": 0})
        if r["charged"] is not None and r["spent"] is not None:
            w["charged"] += r["charged"]
            w["spent"] += r["spent"]
            w["days"] += 1
    week_list = [{"monday": k, **v} for k, v in sorted(weeks.items()) if v["days"]][-ENERGY_WEEKS:]

    # causes : chaque baisse de Body Battery (tranche de 5 min) va à une activité enregistrée, sinon selon le stress mesuré
    # à ce moment-là (pas de mesure : tu bougeais)
    slots: dict[str, list[tuple[int, int]]] = {}
    for a in s.activities:
        if a.get("start") and a.get("elapsed_s"):
            m = int(a["start"][11:13]) * 60 + int(a["start"][14:16])
            end = m + a["elapsed_s"] / 60
            slots.setdefault(a["date"], []).append((m, end))
            if end > 1440:  # sortie de nuit : la suite compte le lendemain
                slots.setdefault((date.fromisoformat(a["date"]) + timedelta(days=1)).isoformat(), []).append((0, end - 1440))
    causes = {"activity": 0.0, "motion": 0.0, "stress_high": 0.0, "stress_low": 0.0, "calm": 0.0}
    used = 0
    for d in sorted(intraday)[-CAUSE_DAYS:]:
        stress, bb = intraday[d]
        if not bb:
            continue
        used += 1
        for i in range(1, BINS):
            if bb[i] == MISSING or bb[i - 1] == MISSING or bb[i] >= bb[i - 1]:
                continue
            drop, minute = bb[i - 1] - bb[i], i * 5
            level = stress[i] if stress else MISSING
            if any(a <= minute <= b for a, b in slots.get(d, ())):
                causes["activity"] += drop
            elif level == MISSING:
                causes["motion"] += drop
            elif level >= HIGH_STRESS:
                causes["stress_high"] += drop
            elif level >= LOW_STRESS:
                causes["stress_low"] += drop
            else:
                causes["calm"] += drop
    total = sum(causes.values())
    return {"days": rows[-ENERGY_DAYS:], "weeks": week_list,
            "causes": {k: rnd(v) for k, v in causes.items()} | {"days": used, "total": rnd(total)} if total else None}


# --- horloge biologique ---------------------------------------------------------------------------

CLOCK_NIGHTS = 60
DEBT_NIGHTS = 14
NEED_DEFAULT_S = 8 * 3600
NEED_RANGE_S = (7 * 3600, 9 * 3600)
GOOD_NIGHT = 80          # besoin estimé : durée médiane de tes nuits notées 80 et plus


def clock(s: Store) -> dict:
    nights = [(date.fromisoformat(d), h) for d, h in sorted(s.days.items())
              if h.get("bed_min") is not None and h.get("wake_min") is not None and h.get("sleep_s")]
    recent = nights[-CLOCK_NIGHTS:]
    good = [h["sleep_s"] for _, h in nights[-90:] if (h.get("sleep_score") or 0) >= GOOD_NIGHT]
    need = min(max(statistics.median(good), NEED_RANGE_S[0]), NEED_RANGE_S[1]) if len(good) >= 10 else NEED_DEFAULT_S

    def side(weekend: bool) -> dict | None:
        some = [h for d, h in recent if (d.weekday() >= 5) == weekend]
        if len(some) < 4:
            return None
        bed, wake = mean([h["bed_min"] for h in some]), mean([h["wake_min"] for h in some])
        return {"bed": rnd(bed), "wake": rnd(wake), "mid": rnd((bed + wake) / 2), "sleep_s": rnd(mean([h["sleep_s"] for h in some])), "n": len(some)}

    week, weekend = side(False), side(True)
    last = nights[-DEBT_NIGHTS:]
    debt = sum(need - h["sleep_s"] for _, h in last)
    return {"nights": [{"date": d.isoformat(), "bed": h["bed_min"], "wake": h["wake_min"], "sleep_s": h["sleep_s"], "score": h.get("sleep_score"),
                        "weekend": d.weekday() >= 5} for d, h in recent],
            "need_s": rnd(need), "debt_s": rnd(max(0, debt)), "surplus_s": rnd(max(0, -debt)), "debt_nights": len(last),
            "debt_by_night": [[d.isoformat(), rnd(h["sleep_s"] - need)] for d, h in last],
            "week": week, "weekend": weekend, "jetlag_min": rnd(weekend["mid"] - week["mid"]) if week and weekend else None,
            "regularity_min": rnd(statistics.pstdev([h["bed_min"] for _, h in recent[-30:]])) if len(recent) >= 10 else None}


# --- minutes d'activité ---------------------------------------------------------------------------

WHO_MINUTES = 150        # OMS : 150 min d'activité modérée par semaine (une minute intense compte double)
ACTIVITY_WEEKS = 26
PIZZA_KCAL = 900


def activity(s: Store) -> dict:
    days, col = _columns(s)
    moderate, vigorous, steps, kcal = col("moderate_min"), col("vigorous_min"), col("steps"), col("active_kcal")
    weeks: dict[str, dict] = {}
    for i, d in enumerate(days):
        w = weeks.setdefault((d - timedelta(days=d.weekday())).isoformat(), {"moderate": 0, "vigorous": 0, "days": 0})
        if moderate[i] is not None or vigorous[i] is not None:
            w["moderate"] += moderate[i] or 0
            w["vigorous"] += vigorous[i] or 0
            w["days"] += 1
    ordered = [{"monday": k, **v, "total": v["moderate"] + 2 * v["vigorous"]} for k, v in sorted(weeks.items())]
    current = ordered[-1]
    done = [w["total"] >= WHO_MINUTES for w in ordered]
    streak = 0
    for k in range(len(ordered) - 2, -1, -1):  # semaines complètes, de la plus récente à la plus ancienne
        if not done[k]:
            break
        streak += 1
    if done[-1]:
        streak += 1
    best = run = 0
    for ok in done:
        run = run + 1 if ok else 0
        best = max(best, run)
    monday = date.fromisoformat(current["monday"])
    first = (monday - s.first_day).days
    week_days = [{"date": days[i].isoformat(), "moderate": moderate[i], "vigorous": vigorous[i], "steps": steps[i]}
                 for i in range(max(0, first), len(days))]
    last7 = [v for v in steps[-7:] if v is not None]
    week_kcal = sum(v or 0 for v in kcal[max(0, first):])
    return {"goal": WHO_MINUTES, "weeks": ordered[-ACTIVITY_WEEKS:], "week": current, "week_days": week_days,
            "streak": streak, "best_streak": best, "weeks_done": sum(done[-52:]), "weeks_counted": len(done[-52:]),
            "steps_today": steps[-1], "steps_avg7": rnd(mean(last7)) if last7 else None,
            "kcal_week": rnd(week_kcal), "pizzas_week": rnd(week_kcal / PIZZA_KCAL, 1), "pizza_kcal": PIZZA_KCAL}


# --- ce qui t'aide, ce qui te nuit ----------------------------------------------------------------

MIN_DAYS = 12            # au moins 12 jours de chaque côté
MIN_T = 2.5              # écart net : t de Welch d'au moins 2,5
MAX_FINDINGS = 8
OUTCOMES = {  # clé : (ce qui est mesuré, unité, +1 si plus haut = mieux, écart minimal, conversion)
    "hrv_night": ("de HRV la nuit suivante", "ms", +1, 2, 1),
    "sleep_score": ("de score de sommeil", "points", +1, 2, 1),
    "deep_s": ("de sommeil profond", "min", +1, 8, 1 / 60),
    "bb_wake": ("d'énergie au réveil", "points", +1, 4, 1),
    "rhr": ("de FC repos le lendemain matin", "bpm", -1, 1, 1),
    "stress_avg": ("de stress dans la journée", "points", -1, 2, 1),
}


def _welch(a: list[float], b: list[float]) -> float:
    va, vb = statistics.variance(a), statistics.variance(b)
    return (mean(a) - mean(b)) / math.sqrt(va / len(a) + vb / len(b) or 1e-9)


def insights(s: Store) -> list[dict]:
    """Constats chiffrés : chaque habitude comparée à son contraire, sur la nuit ou le lendemain.
    On ne garde que les écarts nets (t de Welch >= 2,5) sur assez de jours de chaque côté."""
    days, col = _columns(s)
    n = len(days)
    runs_by_day: dict[str, list] = {}
    for r in s.runs:
        runs_by_day.setdefault(r["date"], []).append(r)
    stress = col("stress_avg")
    known_stress = sorted(v for v in stress if v is not None)
    q1, q3 = (known_stress[len(known_stress) // 4], known_stress[3 * len(known_stress) // 4]) if len(known_stress) >= 40 else (None, None)

    def ran(i: int, test) -> bool | None:
        """La veille (jour i - 1) : une sortie qui passe le test -> True, aucune sortie -> False, autre sortie -> None."""
        if i < 1:
            return None
        rs = runs_by_day.get(days[i - 1].isoformat(), [])
        if not rs:
            return False
        return True if any(test(r) for r in rs) else None

    bed, steps, sleep = col("bed_min"), col("steps"), col("sleep_s")
    habits = [  # clé, cause, comparaison, groupe du jour i (True : la cause, False : son contraire, None : écarté), mesures
        ("early_bed", "Te coucher avant 23 h", "comparé aux couchers après 23 h 30",
         lambda i: None if bed[i] is None else True if bed[i] < -60 else False if bed[i] >= -30 else None,
         ("hrv_night", "sleep_score", "deep_s", "bb_wake")),
        ("evening_run", "Courir le soir (départ après 18 h)", "comparé aux jours sans sortie",
         lambda i: ran(i, lambda r: int(r["start"][11:13]) >= 18), ("deep_s", "sleep_score", "hrv_night", "rhr")),
        ("long_run", "Une sortie longue (1 h 30 et plus)", "comparé aux jours sans sortie",
         lambda i: ran(i, lambda r: r["elapsed_s"] >= 5400), ("rhr", "hrv_night", "bb_wake", "sleep_score")),
        ("busy_day", "Une journée à plus de 12 000 pas", "comparé aux journées sous 6 000 pas",
         lambda i: None if i < 1 or steps[i - 1] is None else True if steps[i - 1] >= 12000 else False if steps[i - 1] < 6000 else None,
         ("sleep_score", "deep_s", "hrv_night")),
        ("stressful_day", "Une journée stressante", "comparé aux journées calmes",
         lambda i: None if i < 1 or q1 is None or stress[i - 1] is None else True if stress[i - 1] >= q3 else False if stress[i - 1] <= q1 else None,
         ("sleep_score", "hrv_night", "deep_s")),
        ("long_night", "Une nuit de 7 h 30 et plus", "comparé aux nuits de moins de 6 h 30",
         lambda i: None if sleep[i] is None else True if sleep[i] >= 27000 else False if sleep[i] < 23400 else None,
         ("stress_avg", "bb_wake")),
    ]
    found = []
    for key, cause, versus, group, outcomes in habits:
        groups = [group(i) for i in range(n)]
        per_habit = []
        for out in outcomes:
            what, unit, better, least, conv = OUTCOMES[out]
            values = col(out)
            a = [values[i] * conv for i in range(n) if groups[i] is True and values[i] is not None]
            b = [values[i] * conv for i in range(n) if groups[i] is False and values[i] is not None]
            if len(a) < MIN_DAYS or len(b) < MIN_DAYS:
                continue
            gap, t = mean(a) - mean(b), _welch(a, b)
            if abs(t) < MIN_T or abs(gap) < least:
                continue
            per_habit.append({"key": f"{key}-{out}", "cause": cause, "versus": versus, "effect": rnd(gap, 1 if abs(gap) < 10 else 0),
                              "unit": unit, "what": what, "good": gap * better > 0, "n": [len(a), len(b)], "strength": rnd(abs(t), 1)})
        found += sorted(per_habit, key=lambda f: -f["strength"])[:2]  # deux constats au plus par habitude
    return sorted(found, key=lambda f: -f["strength"])[:MAX_FINDINGS]
