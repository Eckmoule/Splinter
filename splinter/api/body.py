"""Page Santé, les calculs : compteurs du jour et de la semaine, sentinelle, horloge du sommeil, récupération.

Tout est comparé à toi-même, jamais à une norme. « Ta normale » n'a qu'une définition sur la page : la médiane
des 60 jours qui précèdent la semaine en cours, avec sa dispersion habituelle. La semaine en cours n'en fait pas
partie : une dérive de quelques jours ne se fond donc pas dans la normale."""

import statistics
from datetime import date, timedelta

from splinter.api import form
from splinter.api.stats import clamp
from splinter.api.store import Store, each_day, mean, monday, rnd

# --- outils ---------------------------------------------------------------------------------------

BASELINE_DAYS = 60
BASELINE_MIN = 20        # au moins 20 mesures pour parler de normale
WEEK = 7
WEEK_MIN = 4             # au moins 4 mesures pour parler de moyenne sur 7 jours

# dispersion minimale de chaque mesure : deux mois très réguliers ne doivent pas rendre la normale trop étroite
FLOOR = {"hrv_night": 3, "rhr": 1.5, "stress_avg": 3, "sleep_s": 1500, "bb_wake": 8, "tsb": 3,
         "respiration": 0.3, "skin_temp_dev_c": 0.2, "spo2": 0.5}
KEYS = [*(k for k in FLOOR if k != "tsb"), "sleep_score", "deep_s", "rem_s", "bed_min", "wake_min"]


def _columns(s: Store) -> tuple[list[date], dict[str, list]]:
    """Jours depuis le premier, et valeurs quotidiennes de chaque mesure (None si absente)."""
    def build():
        days = list(each_day(s.first_day, s.today))
        health = [s.days.get(d.isoformat()) or {} for d in days]
        cols = {k: [h.get(k) for h in health] for k in KEYS}
        cols["stress_avg"][-1] = None  # journée en cours : sa moyenne ne vaut encore que pour la nuit
        cols["tsb"] = [f["tsb"] for f in s.fitness]
        return days, cols
    return s.memo("body-columns", build)


def normal(values: list, i: int, floor: float = 0.0) -> tuple[float, float] | None:
    """Ta normale le jour i : (médiane, dispersion robuste) des 60 jours qui précèdent ses 7 derniers jours."""
    end = max(0, i - WEEK + 1)
    window = [v for v in values[max(0, end - BASELINE_DAYS):end] if v is not None]
    if len(window) < BASELINE_MIN:
        return None
    mid = statistics.median(window)
    return mid, max(floor, 1.4826 * statistics.median(abs(v - mid) for v in window))


def week_mean(values: list, i: int) -> float | None:
    """Moyenne des 7 jours qui se terminent le jour i."""
    window = [v for v in values[max(0, i - WEEK + 1):max(0, i + 1)] if v is not None]
    return statistics.fmean(window) if len(window) >= WEEK_MIN else None


def _latest(values: list, back: int = WEEK) -> int | None:
    """Dernier jour mesuré, s'il date de moins de `back` jours."""
    last = len(values) - 1
    return next((i for i in range(last, max(-1, last - back), -1) if values[i] is not None), None)


# --- compteurs : aujourd'hui, cette semaine, ta normale ---------------------------------------------

COUNTERS = [  # clé, libellé, unité, sens favorable (0 : ni l'un ni l'autre)
    ("hrv_night", "HRV", "ms", +1), ("rhr", "FC repos", "bpm", -1), ("stress_avg", "Stress", "", -1),
    ("sleep_s", "Sommeil", "s", +1), ("bb_wake", "Énergie au réveil", "%", +1), ("tsb", "Fraîcheur", "", 0),
]
SPARK_DAYS = 30
TREND_STEP = 0.5         # tendance : la moyenne sur 7 jours a bougé d'au moins une demi-dispersion en une semaine


def counters(s: Store) -> list[dict]:
    """Pour chaque compteur : valeur du jour (la veille pour le stress), moyenne des 7 derniers jours et des 7 d'avant,
    ta normale et le sens de la tendance."""
    days, cols = _columns(s)
    out = []
    for key, label, unit, better in COUNTERS:
        values = cols[key]
        i = _latest(values)
        if i is None:
            continue

        def shown(v):
            return None if v is None else 60 * round(v / 60) if unit == "s" else round(v)  # sommeil : à la minute

        now, before, ref = week_mean(values, i), week_mean(values, i - WEEK), normal(values, i, FLOOR[key])
        row = {"key": key, "label": label, "unit": unit, "better": better, "date": days[i].isoformat(), "value": shown(values[i]),
               "week": shown(now), "before": shown(before), "spark": [shown(v) for v in values[max(0, i - SPARK_DAYS + 1):i + 1]]}
        if ref:
            mid, spread = ref
            high = min(100, mid + spread) if unit == "%" else mid + spread
            row.update(normal=shown(mid), low=shown(mid - spread), high=shown(high),
                       side="high" if values[i] > mid + spread else "low" if values[i] < mid - spread else "normal")
            if now is not None and before is not None:
                step = (now - before) / spread
                row["trend"] = "up" if step >= TREND_STEP else "down" if step <= -TREND_STEP else "flat"
        if key == "tsb":
            row["zone"] = form.ZONES[form.zone_of(values[i])][0]
        out.append(row)
    return out


# --- sommeil : besoin et dette ----------------------------------------------------------------------

NEED_DEFAULT_S = 8 * 3600
NEED_RANGE_S = (7 * 3600, 9 * 3600)
NEED_DAYS = 90
GOOD_NIGHT = 80          # besoin estimé : durée médiane de tes nuits notées 80 et plus
DEBT_MIN_NIGHTS = 5      # nuits mesurées sur 7 pour parler de dette


def _need(cols: dict, i: int) -> float:
    """Besoin de sommeil le jour i, estimé depuis tes bonnes nuits des trois derniers mois."""
    window = range(max(0, i - NEED_DAYS + 1), i + 1)
    good = [cols["sleep_s"][j] for j in window if cols["sleep_s"][j] and (cols["sleep_score"][j] or 0) >= GOOD_NIGHT]
    return min(max(statistics.median(good), NEED_RANGE_S[0]), NEED_RANGE_S[1]) if len(good) >= 10 else NEED_DEFAULT_S


def _debt(cols: dict, i: int) -> float | None:
    """Sommeil manquant sur les 7 dernières nuits (négatif : en avance)."""
    nights = [v for v in cols["sleep_s"][max(0, i - WEEK + 1):i + 1] if v]
    return sum(_need(cols, i) - v for v in nights) if len(nights) >= DEBT_MIN_NIGHTS else None


# --- sentinelle -----------------------------------------------------------------------------------

WATCH, SERIOUS = 1, 2
WATCHED = [  # les constantes surveillées : clé, libellé, unité, décimales
    ("hrv_night", "HRV", "ms", 0), ("rhr", "FC repos", "bpm", 0), ("sleep_s", "Sommeil", "s", 0), ("stress_avg", "Stress", "", 0),
    ("respiration", "Respiration", "/min", 1), ("skin_temp_dev_c", "Température de peau", "°C", 1), ("spo2", "Oxygène", "%", 1),
]
# dérives : moyenne des 7 derniers jours contre ta normale. Sens qui inquiète, puis écart « à surveiller » et
# « sérieux », chacun = le plus grand de (écart minimal, nombre de dispersions)
DRIFTS = {
    "hrv_night": (-1, (4.5, 0.8), (7, 1.3)),
    "rhr": (+1, (2.5, 0.8), (4, 1.35)),
    "stress_avg": (+1, (5, 0.8), (8, 1.3)),
}
LAG = {"stress_avg": 1}          # le stress se juge sur des journées entières : jusqu'à la veille
DEBT_S = (5 * 3600, 7 * 3600)   # dette de sommeil sur 7 nuits : à surveiller, sérieuse
RELEASE = 0.7                   # une dérive ne s'éteint que sous 70 % de son seuil, sinon elle clignoterait
# une nuit : écart avec ta normale, dans le sens qui inquiète ; au moins 2,5 fois la dispersion
SENSORS = {"skin_temp_dev_c": (+1, 0.6), "respiration": (+1, 1.0), "spo2": (-1, 2.0), "rhr": (+1, 4.0), "hrv_night": (-1, None)}
SENSOR_SPREADS = 2.5
HRV_DROP = 0.15                 # HRV : au moins 15 % sous la normale
NIGHT_ONLY = ("respiration", "skin_temp_dev_c", "spo2")  # sans dérive suivie : deux nuits sur trois suffisent à alerter
TOGETHER = 3                    # trois alertes en même temps : sérieux, même si chacune reste légère
SENTINEL_HISTORY = 365

ALERTS = {  # titre, ce que ça veut dire
    "hrv_night": ("HRV sous ta normale", "Ton système nerveux récupère mal : fatigue, stress, alcool ou début de maladie. "
                  "Garde les prochaines séances faciles et avance le coucher."),
    "rhr": ("FC de repos en hausse", "Ton cœur travaille plus au repos : fatigue, chaleur, déshydratation ou virus qui couve. "
            "Lève le pied tant qu'elle n'est pas redescendue."),
    "stress_avg": ("Stress en hausse", "Tes journées sont plus tendues que d'habitude, et ta récupération en pâtit. "
                   "Une sortie facile, une marche ou dix minutes de respiration aident."),
    "sleep_s": ("Dette de sommeil", "Tes nuits sont trop courtes pour ton besoin : la forme, la HRV et la vigilance suivent. "
                "Avance le coucher de 30 minutes quelques soirs de suite."),
    "respiration": ("Respiration rapide la nuit", "Souvent une chambre chaude, un repas tardif, de l'alcool, ou un rhume qui arrive."),
    "skin_temp_dev_c": ("Peau plus chaude la nuit", "Souvent une chambre chaude ou de l'alcool ; parfois ton corps qui se défend."),
    "spo2": ("Oxygène bas la nuit", "Souvent l'altitude, un nez bouché ou une montre mal serrée."),
    "night": ("Plusieurs signaux la même nuit", "Souvent le début d'un rhume, une grosse fatigue, ou un effet de la chaleur ou de l'alcool. "
              "Vois comment se passe la prochaine nuit avant une séance dure."),
}


def _levels(n: int, reading) -> list[int | None]:
    """Niveau d'une dérive jour par jour : 0 rien, 1 à surveiller, 2 sérieux, None pas assez de mesures.
    `reading(i)` donne (écart, seuil à surveiller, seuil sérieux) ou None."""
    out, on = [], False
    for i in range(n):
        r = reading(i)
        if r is None:
            level = None
        else:
            gap, watch, serious = r
            level = SERIOUS if gap >= serious else WATCH if gap >= (RELEASE * watch if on else watch) else 0
        out.append(level)
        on = bool(level)
    return out


def _signals(s: Store) -> dict:
    """Dérives et capteurs de nuit écartés de leur normale, jour par jour depuis le premier."""
    def build() -> dict:
        days, cols = _columns(s)
        n = len(days)

        def drift(key):
            way, low, high = DRIFTS[key]

            def reading(i):
                i -= LAG.get(key, 0)
                ref, now = normal(cols[key], i, FLOOR[key]), week_mean(cols[key], i)
                if ref is None or now is None:
                    return None
                return (now - ref[0]) * way, max(low[0], low[1] * ref[1]), max(high[0], high[1] * ref[1])
            return _levels(n, reading)

        def debt(i):
            owed = _debt(cols, i)
            return None if owed is None else (owed, *DEBT_S)

        nights: list[list[str]] = [[] for _ in range(n)]
        for key, (way, least) in SENSORS.items():
            for i, v in enumerate(cols[key]):
                ref = normal(cols[key], i, FLOOR[key])
                if v is not None and ref and (v - ref[0]) * way >= max(HRV_DROP * ref[0] if least is None else least, SENSOR_SPREADS * ref[1]):
                    nights[i].append(key)
        return {"drifts": {**{k: drift(k) for k in DRIFTS}, "sleep_s": _levels(n, debt)}, "nights": nights}
    return s.memo("body-signals", build)


def night_flags(s: Store, i: int) -> list[str]:
    """Capteurs hors de leur normale la nuit du jour i."""
    return _signals(s)["nights"][i]


def _alerts(sig: dict, i: int) -> dict[str, int]:
    """Alertes du jour i : {clé: niveau}. Une dérive légère doit durer deux jours, une nuit isolée ne compte pas."""
    out = {k: lv[i] for k, lv in sig["drifts"].items() if lv[i] == SERIOUS or (lv[i] and i and lv[i - 1])}
    night = sig["nights"][i]
    if len(night) >= 2:
        out["night"] = SERIOUS if len(night) >= 3 else WATCH
    else:
        out.update({k: WATCH for k in night if k in NIGHT_ONLY and any(k in x for x in sig["nights"][max(0, i - 2):i])})
    return out


def _overall(alerts: dict[str, int]) -> int:
    return SERIOUS if SERIOUS in alerts.values() or len(alerts) >= TOGETHER else WATCH if alerts else 0


def _since(sig: dict, key: str, i: int) -> int:
    """Premier jour de l'alerte `key` en cours le jour i."""
    if key in sig["drifts"]:
        on = lambda j: bool(sig["drifts"][key][j])  # noqa: E731
    elif key == "night":
        on = lambda j: len(sig["nights"][j]) >= 2  # noqa: E731
    else:
        on = lambda j: key in sig["nights"][j]  # noqa: E731
    first, j, hole = i, i - 1, 1 if key in sig["drifts"] else 2  # nuits : une nuit calme au milieu ne coupe pas l'alerte
    while j >= 0 and first - j <= hole:
        if on(j):
            first = j
        j -= 1
    return first


def _last_episode(s: Store, sig: dict, now: int) -> dict | None:
    """La dernière période d'alerte terminée, sur un an (deux jours calmes au plus au milieu)."""
    days, _ = _columns(s)
    end = next((j for j in range(now, max(-1, now - SENTINEL_HISTORY), -1) if _alerts(sig, j)), None)
    if end is None:
        return None
    start, j, seen = end, end, {}
    while j >= 0 and start - j <= 3:
        if today := _alerts(sig, j):
            start = j
            for k, lv in today.items():
                seen[k] = max(lv, seen.get(k, 0))
        j -= 1
    level = max(_overall(_alerts(sig, j)) for j in range(start, end + 1))
    return {"from": days[start].isoformat(), "to": days[end].isoformat(), "level": level,
            "titles": [ALERTS[k][0] for k in sorted(seen, key=lambda k: -seen[k])]}


def sentinel(s: Store) -> dict:
    """État du jour : niveau général (None sans nuit récente), alertes en cours (depuis quand, valeurs, ce que ça veut dire),
    et un voyant par constante."""
    def build() -> dict:
        days, cols = _columns(s)
        sig = _signals(s)
        # la nuit d'aujourd'hui n'est peut-être pas encore synchronisée : on juge alors sur celle d'hier
        i = _latest([a if a is not None else b for a, b in zip(cols["hrv_night"], cols["rhr"])], 2)
        if i is None:  # rien reçu de la montre depuis deux nuits : on ne sait pas, donc on ne rassure pas
            unknown = [{"key": key, "label": label, "unit": unit, "digits": digits, "normal": None, "value": None, "state": "unknown"}
                       for key, label, unit, digits in WATCHED]
            return {"date": days[-1].isoformat(), "level": None, "alerts": [], "lights": unknown, "last": None}
        now = _alerts(sig, i)
        spec = {key: (label, unit, digits) for key, label, unit, digits in WATCHED}

        def reading(key: str, weekly: bool) -> dict:
            """Ce que montre une constante : moyenne sur 7 jours (dérives) ou dernière nuit, et ta normale."""
            label, unit, digits = spec[key]
            if key == "sleep_s":
                owed = _debt(cols, i)
                return {"key": key, "label": label, "unit": unit, "value": rnd(owed), "normal": None, "digits": 0, "need": rnd(_need(cols, i))}
            j = i - LAG.get(key, 0)
            ref = normal(cols[key], j, FLOOR[key])
            return {"key": key, "label": label, "unit": unit, "digits": digits, "normal": rnd(ref[0], digits) if ref else None,
                    "value": rnd(week_mean(cols[key], j) if weekly else cols[key][j], digits)}

        alerts = []
        for key, level in sorted(now.items(), key=lambda kv: -kv[1]):
            first = _since(sig, key, i)
            row = {"key": key, "level": level, "title": ALERTS[key][0], "text": ALERTS[key][1], "since": days[first].isoformat(), "days": i - first + 1}
            if key == "night":
                row["sensors"] = [reading(k, False) for k in sig["nights"][i]]
            else:
                row.update(reading(key, key in DRIFTS))
                j = i - LAG.get(key, 0)
                if key != "sleep_s" and (ref := normal(cols[key], j, FLOOR[key])):
                    digits = spec[key][2]
                    row.update(spark=[rnd(v, digits) for v in cols[key][max(0, j - SPARK_DAYS + 1):j + 1]],
                               low=rnd(ref[0] - ref[1], digits), high=rnd(ref[0] + ref[1], digits))
            alerts.append(row)
        together = set(sig["nights"][i]) if "night" in now else set()
        lights = []
        for key, *_ in WATCHED:
            row = reading(key, key in DRIFTS)
            level = max(now.get(key, 0), now["night"] if key in together else 0)
            judged = row["value"] is not None and (key == "sleep_s" or row["normal"] is not None)
            row["state"] = "serious" if level == SERIOUS else "watch" if level else "ok" if judged else "unknown"
            lights.append(row)
        return {"date": days[i].isoformat(), "level": _overall(now), "alerts": alerts, "lights": lights,
                "last": None if now else _last_episode(s, sig, i)}
    return s.memo("body-sentinel", build)


def serious_alert(s: Store) -> dict | None:
    """Pour le menu et le Cockpit : seulement quand la sentinelle passe au niveau sérieux."""
    now = sentinel(s)
    if now["level"] != SERIOUS:
        return None
    return {"titles": [a["title"] for a in now["alerts"]], "since": min(a["since"] for a in now["alerts"]), "days": max(a["days"] for a in now["alerts"])}


# --- horloge du sommeil -----------------------------------------------------------------------------

CLOCK_NIGHTS = 60
REGULAR_NIGHTS = 14


def clock(s: Store) -> dict | None:
    """Horaires des deux derniers mois, semaine contre week-end, dette des 7 dernières nuits et régularité des 14 dernières."""
    days, cols = _columns(s)
    last = len(days) - 1
    nights = [i for i in range(len(days)) if cols["bed_min"][i] is not None and cols["wake_min"][i] is not None and cols["sleep_s"][i]]
    recent = nights[-CLOCK_NIGHTS:]
    if len(recent) < 2:
        return None

    def side(weekend: bool) -> dict | None:
        some = [i for i in recent if (days[i].weekday() >= 5) == weekend]
        if len(some) < 4:
            return None
        bed, wake = mean([cols["bed_min"][i] for i in some]), mean([cols["wake_min"][i] for i in some])
        return {"bed": rnd(bed), "wake": rnd(wake), "mid": rnd((bed + wake) / 2), "sleep_s": rnd(mean([cols["sleep_s"][i] for i in some]))}

    def spread(some: list[int]) -> dict | None:
        """Écart type des heures de coucher et de lever, en minutes."""
        if len(some) < 5:
            return None
        return {side: rnd(statistics.pstdev([cols[key][i] for i in some])) for side, key in (("bed", "bed_min"), ("wake", "wake_min"))}

    week, weekend = side(False), side(True)
    end = last if cols["sleep_s"][last] else last - 1  # nuit d'aujourd'hui pas encore synchronisée
    need = _need(cols, end)
    return {"nights": [{"date": days[i].isoformat(), "bed": cols["bed_min"][i], "wake": cols["wake_min"][i], "sleep_s": cols["sleep_s"][i],
                        "score": cols["sleep_score"][i], "weekend": days[i].weekday() >= 5} for i in recent],
            "need_s": rnd(need), "debt_s": rnd(_debt(cols, end)),
            "debt_by_night": [[days[i].isoformat(), rnd(cols["sleep_s"][i] - need) if cols["sleep_s"][i] else None]
                              for i in range(max(0, end - WEEK + 1), end + 1)],
            "week": week, "weekend": weekend, "jetlag_min": rnd(weekend["mid"] - week["mid"]) if week and weekend else None,
            "regular": spread(nights[-REGULAR_NIGHTS:]), "regular_nights": REGULAR_NIGHTS,
            "regular_before": spread(nights[-REGULAR_NIGHTS - CLOCK_NIGHTS:-REGULAR_NIGHTS])}


# --- récupération et calendrier ---------------------------------------------------------------------

RECOVERY_WEIGHTS = {"hrv": 0.4, "sleep": 0.35, "calm": 0.25}
RECOVERY_LEVELS = [(70, "top", "Bien récupéré"), (55, "ok", "Correct"), (40, "meh", "Fatigué"), (0, "low", "À plat")]
CALENDAR_WEEKS = 6


def recovery(s: Store) -> list[dict | None]:
    """Récupération de chaque jour, de 0 à 100 : HRV de la nuit et calme de la journée comparés à ta normale
    (60 = dans la normale, 20 points par dispersion), et score de sommeil. None sans HRV ou sans sommeil."""
    def build() -> list:
        days, cols = _columns(s)

        def part(key: str, i: int, way: int) -> float | None:
            v, ref = cols[key][i], normal(cols[key], i, FLOOR[key])
            return None if v is None or ref is None else clamp(60 + 20 * way * (v - ref[0]) / ref[1])

        out = []
        for i in range(len(days)):
            parts = {"hrv": part("hrv_night", i, +1), "sleep": cols["sleep_score"][i], "calm": part("stress_avg", i, -1)}
            parts = {k: v for k, v in parts.items() if v is not None}
            if not {"hrv", "sleep"} <= parts.keys():
                out.append(None)
                continue
            score = rnd(sum(RECOVERY_WEIGHTS[k] * v for k, v in parts.items()) / sum(RECOVERY_WEIGHTS[k] for k in parts))
            _, level, name = next(x for x in RECOVERY_LEVELS if score >= x[0])
            out.append({"score": score, "level": level, "name": name})
        return out
    return s.memo("body-recovery", build)


def calendar(s: Store) -> dict:
    """Les six dernières semaines, jour par jour : récupération, ce qui l'explique, et les sorties."""
    days, cols = _columns(s)
    marks = recovery(s)
    start = max(s.first_day, monday(s.today) - timedelta(weeks=CALENDAR_WEEKS - 1))
    out = []
    for i in range((start - s.first_day).days, len(days)):
        iso = days[i].isoformat()
        runs = [r for r in s.runs if r["date"] == iso]
        hrv = normal(cols["hrv_night"], i)
        stress = normal(cols["stress_avg"], i)
        out.append({"date": iso, **(marks[i] or {}), "hrv": cols["hrv_night"][i], "hrv_normal": rnd(hrv[0]) if hrv else None,
                    "sleep_s": cols["sleep_s"][i], "sleep_score": cols["sleep_score"][i],
                    "stress": cols["stress_avg"][i], "stress_normal": rnd(stress[0]) if stress else None,
                    "run": {"n": len(runs), "km": rnd(sum(r["km"] for r in runs), 1), "d_plus": rnd(sum(r["d_plus"] for r in runs))} if runs else None})
    return {"days": out, "levels": [{"key": key, "name": name, "from": low} for low, key, name in RECOVERY_LEVELS]}
