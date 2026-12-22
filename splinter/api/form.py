"""État de forme : radar personnel, niveau et paliers, indice du jour, phase d'entraînement.

Le radar compare l'utilisateur à lui-même. Sur chaque axe, 0 = le niveau de ses 5 % de semaines les plus
faibles, 100 = celui de ses 5 % de meilleures semaines. Cette échelle est figée dans les réglages dès que
l'historique est assez long : le passé ne bouge plus, et battre ses records fait dépasser 100.

Le niveau, lui, mesure le chemin vers un objectif long terme : sur chaque axe, 0 = le même plus bas niveau,
200 = la valeur visée (réglage scale.goal, voir splinter.api.settings ; sans objectif enregistré, 200 = deux fois
l'écart entre ses pires et ses meilleures semaines). Le niveau est la moyenne pondérée des huit axes, l'entraînement
(endurance, volume, dénivelé) comptant pour 60 %. Linéaire et sans plafond ; un palier tous les 10 points.
"""

import statistics
from datetime import date, timedelta

from splinter.api import settings
from splinter.api.stats import clamp
from splinter.api.store import Store, mean, parse_day, rnd

WARMUP_DAYS = 42            # premières semaines ignorées : fenêtres encore incomplètes
TRAINING_WINDOW = 42        # volume et dénivelé : moyenne par semaine sur 6 semaines
HEALTH_WINDOW = 28
ENGINE_WINDOW = 56          # distance par battement : peu de sorties mesurables par semaine
DAILY_DAYS = 365            # niveau jour par jour sur la dernière année (courbe du Cockpit)
SCALE_MIN_WEEKS = 26        # en dessous, l'échelle n'est pas figée : l'historique est trop court

# --- radar ------------------------------------------------------------------------------------

LEVEL_TOP = 200            # niveau de l'objectif long terme

# span : largeur minimale entre 0 et 100, pour que les axes à plage étroite ne s'affolent pas
# weight : poids dans le niveau (total 1)
AXES = [
    {"key": "fond", "label": "Endurance", "unit": "", "digits": 0, "span": 15, "weight": 0.2,
     "help": "Charge de fond : moyenne sur 42 jours de l'effort de tes séances, calculé depuis la FC."},
    {"key": "volume", "label": "Volume", "unit": "km/sem", "digits": 0, "span": 10, "weight": 0.2,
     "help": "Kilomètres par semaine, moyenne sur 6 semaines."},
    {"key": "grimpe", "label": "Dénivelé", "unit": "m/sem", "digits": 0, "span": 150, "weight": 0.2,
     "help": "Dénivelé positif par semaine, moyenne sur 6 semaines."},
    {"key": "vo2", "label": "VO2max", "unit": "", "digits": 1, "span": 3, "weight": 0.1,
     "help": "Estimation Garmin, moyenne sur 4 semaines."},
    {"key": "moteur", "label": "Rendement", "unit": "m/batt.", "digits": 2, "span": 0.08, "weight": 0.1,
     "help": "Mètres parcourus à chaque battement de cœur sur le plat, médiane sur 8 semaines."},
    {"key": "coeur", "label": "FC repos", "unit": "bpm", "digits": 0, "lower": True, "span": 5, "weight": 0.07,
     "help": "Fréquence cardiaque au repos, moyenne sur 4 semaines. Plus elle est basse, plus le score monte."},
    {"key": "hrv", "label": "HRV", "unit": "ms", "digits": 0, "span": 10, "weight": 0.07,
     "help": "Variabilité cardiaque nocturne, moyenne sur 4 semaines. Elle monte avec la récupération."},
    {"key": "sommeil", "label": "Sommeil", "unit": "/100", "digits": 0, "span": 10, "weight": 0.06,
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


def _bounds(weekly: list[dict]) -> dict[str, tuple[float, float]]:
    """(valeur qui vaut 0, valeur qui vaut 100) pour chaque axe : 5e et 95e percentiles des valeurs
    hebdomadaires, écartés au besoin jusqu'à la largeur minimale (du côté du 0 : le 100 reste ton meilleur niveau)."""
    out = {}
    for a in AXES:
        known = [v[a["key"]] for v in weekly if v[a["key"]] is not None]
        if len(known) < 2:
            continue
        cuts = statistics.quantiles(known, n=20, method="inclusive")
        low, high = cuts[0], cuts[-1]
        worst, best = (high, low) if a.get("lower") else (low, high)
        if abs(best - worst) < a["span"]:
            worst = best + a["span"] if a.get("lower") else best - a["span"]
        out[a["key"]] = (round(worst, 3), round(best, 3))
    return out


def scale(s: Store, weekly: list[dict]) -> dict:
    """Échelle de chaque axe. Calculée une fois sur l'historique, puis figée dans les réglages."""
    frozen = s.settings.get("scale") or {}
    axes = frozen.get("axes") or {}
    if all(a["key"] in axes for a in AXES):
        return {"frozen_on": frozen.get("frozen_on"), "axes": {k: (v["worst"], v["best"]) for k, v in axes.items()}}
    bounds = _bounds(weekly)
    if len(weekly) >= SCALE_MIN_WEEKS and len(bounds) == len(AXES):
        try:
            settings.set_scale({"frozen_on": s.today.isoformat(),
                                "axes": {k: {"worst": w, "best": b} for k, (w, b) in bounds.items()}})
            return {"frozen_on": s.today.isoformat(), "axes": bounds}
        except OSError:
            pass
    return {"frozen_on": None, "axes": bounds}


def score(bounds: dict[str, tuple[float, float]], key: str, v: float | None) -> float:
    """Score d'un axe : linéaire, 0 au minimum, sans plafond (au-delà de 100 : mieux que tes meilleures semaines)."""
    if v is None or key not in bounds:
        return 0.0
    worst, best = bounds[key]
    return max(0.0, 100 * (v - worst) / (best - worst)) if best != worst else 0.0


def goal(s: Store, bounds: dict[str, tuple[float, float]]) -> dict:
    """Valeur visée sur chaque axe (= 200 de niveau) : l'objectif enregistré, sinon deux fois l'écart pire / meilleur."""
    saved = (s.settings.get("scale") or {}).get("goal") or {}
    values = saved.get("axes") or {}
    out = {}
    for key, (worst, best) in bounds.items():
        v = values.get(key)
        out[key] = v if isinstance(v, (int, float)) and v != worst else worst + 2 * (best - worst)
    return {"label": saved.get("label") if values else None, "axes": out}


def goal_score(bounds: dict[str, tuple[float, float]], targets: dict[str, float], key: str, v: float | None) -> float:
    """Score d'un axe vers l'objectif : 0 au plus bas niveau, 200 à la valeur visée, sans plafond."""
    if v is None or key not in bounds or key not in targets:
        return 0.0
    worst = bounds[key][0]
    return max(0.0, LEVEL_TOP * (v - worst) / (targets[key] - worst))


def radar_history(s: Store) -> dict:
    """Valeurs et scores de chaque axe : semaine par semaine depuis le début, jour par jour sur la
    dernière année, plus aujourd'hui, il y a un mois et il y a un an."""
    engine = engine_points(s)
    start = s.first_day + timedelta(days=WARMUP_DAYS)
    weeks = []
    d = s.today
    while d >= start:
        weeks.append(d)
        d -= timedelta(days=7)
    weeks = weeks[::-1] or [s.today]
    daily = [d for d in (s.ago(i) for i in range(DAILY_DAYS - 1, -1, -1)) if d >= start] or [s.today]
    marks = {"now": s.today, "month": s.ago(28), "year": s.ago(365)}
    days = sorted({*weeks, *daily, *[m for m in marks.values() if m >= start]})
    raw = {d: _axis_values(s, d, engine) for d in days}

    # valeurs manquantes (montre non portée, trop peu de sorties) : dernière valeur connue
    last: dict[str, float] = {}
    for d in days:
        for a in AXES:
            v = raw[d][a["key"]]
            if v is None:
                raw[d][a["key"]] = last.get(a["key"])
            else:
                last[a["key"]] = v

    sc = scale(s, [raw[d] for d in weeks])
    bounds = sc["axes"]
    target = goal(s, bounds)

    def slice_at(d: date) -> dict:
        scores = [round(score(bounds, a["key"], raw[d][a["key"]]), 1) for a in AXES]
        towards = [goal_score(bounds, target["axes"], a["key"], raw[d][a["key"]]) for a in AXES]
        return {"date": d.isoformat(), "scores": scores, "goal_scores": [round(x, 1) for x in towards],
                "level": round(sum(a["weight"] * x for a, x in zip(AXES, towards)), 1),
                "values": [rnd(raw[d][a["key"]], a["digits"] or 0) for a in AXES]}

    slices = {d: slice_at(d) for d in days}
    return {
        "axes": [{**{k: v for k, v in a.items() if k != "span"},
                  "zero": rnd(bounds[a["key"]][0], a["digits"]) if a["key"] in bounds else None,
                  "hundred": rnd(bounds[a["key"]][1], a["digits"]) if a["key"] in bounds else None,
                  "goal": rnd(target["axes"][a["key"]], a["digits"]) if a["key"] in target["axes"] else None} for a in AXES],
        "frozen_on": sc["frozen_on"], "goal_label": target["label"], "top": LEVEL_TOP,
        "slices": [slices[d] for d in weeks],
        "daily": [[slices[d]["date"], slices[d]["level"]] for d in daily],
        "marks": {k: slices[d] for k, d in marks.items() if d in slices},
        "best": max(slices.values(), key=lambda x: x["level"]),
    }


def history(s: Store) -> dict:
    """`radar_history`, calculé une fois et partagé entre les pages."""
    return s.memo("radar", lambda: radar_history(s))


# --- paliers : un personnage de la mythologie grecque tous les 10 points de niveau, de 0 à 200 ------

# (niveau, clé, nom, famille, couleur, devise, qui est-ce)
TIERS = [
    (0, "sisyphe", "Sisyphe", "mortels", "#8a95a6", "Tout commence par un rocher à pousser, encore et encore.",
     "Roi de Corinthe, condamné par les dieux à pousser un rocher jusqu'au sommet d'une colline, d'où il redescend toujours."),
    (10, "icare", "Icare", "mortels", "#9eabbd", "Celui qui ose s'élever, même avec des ailes toutes neuves.",
     "Fils de l'inventeur Dédale, il s'évade de Crète avec des ailes de plumes et de cire, et vole trop près du soleil."),
    (20, "ladas", "Ladas", "mortels", "#b3bfcf", "La foulée du fond, celle qui dure.",
     "Coureur de Sparte, vainqueur de la course de fond aux Jeux d'Olympie. Sa statue semblait prête à s'élancer."),
    (30, "phidippides", "Phidippidès", "mortels", "#c9d3e0", "Le messager dont la course a inspiré le marathon.",
     "Messager athénien. Selon Hérodote, il court d'Athènes à Sparte, près de 240 km, en deux jours ; la légende "
     "le fait courir de Marathon à Athènes pour annoncer la victoire."),
    (40, "ulysse", "Ulysse", "mortels", "#e1e8f1", "L'endurance du très long voyage.",
     "Roi d'Ithaque, il met dix ans à rentrer chez lui après la guerre de Troie, malgré les tempêtes, les sirènes et le cyclope."),
    (50, "persee", "Persée", "heros", "#4c9dff", "Les sandales ailées : la foulée devient légère.",
     "Fils de Zeus, il vainc la Méduse avec les sandales ailées d'Hermès, le bouclier d'Athéna et le casque d'Hadès."),
    (60, "atalante", "Atalante", "heros", "#35d7ff", "La coureuse que personne ne rattrapait.",
     "Chasseresse élevée par une ourse, la plus rapide des mortels. Elle n'épouse que celui qui la bat à la course : "
     "Hippomène gagne en semant trois pommes d'or."),
    (70, "achille", "Achille", "heros", "#35f0b8", "« Aux pieds légers » : le plus rapide des héros.",
     "Le plus grand guerrier de la guerre de Troie, plongé enfant dans le Styx : invulnérable, sauf au talon."),
    (80, "talos", "Talos", "heros", "#d0915a", "Un vrai ultra, chaque jour.",
     "Géant de bronze forgé par Héphaïstos pour garder la Crète. Il en faisait trois fois le tour chaque jour."),
    (90, "heracles", "Héraclès", "heros", "#ff8a4a", "Douze travaux, aucun abandon.",
     "Fils de Zeus, le plus fort des héros. Il accomplit douze travaux impossibles, du lion de Némée aux pommes d'or "
     "des Hespérides, et finit par rejoindre l'Olympe."),
    (100, "pan", "Pan", "dieux", "#a6e36b", "Le dieu des sentiers : te voilà parmi les Dieux.",
     "Dieu des bergers, des montagnes et des lieux sauvages, mi-homme mi-bouc. Il court les crêtes en jouant de la syrinx."),
    (110, "artemis", "Artémis", "dieux", "#d4ec78", "Les forêts et les montagnes, à grandes foulées.",
     "Déesse de la chasse et de la nature sauvage, sœur jumelle d'Apollon. Elle parcourt forêts et montagnes avec son arc d'argent."),
    (120, "apollon", "Apollon", "dieux", "#ffe066", "La lumière et la mesure : l'allure juste.",
     "Dieu de la lumière, de la musique et de la poésie, à la lyre d'or. Les Jeux pythiques de Delphes étaient donnés en son honneur."),
    (130, "hermes", "Hermès", "dieux", "#ffc35a", "Le plus rapide de l'Olympe.",
     "Messager des dieux aux sandales ailées, dieu des voyageurs et des routes. Il porte le caducée."),
    (140, "zeus", "Zeus", "dieux", "#fff0b0", "Le sommet de l'Olympe.",
     "Roi des dieux, maître du ciel et de la foudre. Les Jeux olympiques étaient célébrés en son honneur."),
    (150, "promethee", "Prométhée", "titans", "#ff8f70", "Le feu sacré : la flamme qui ne s'éteint plus.",
     "Titan qui vole le feu aux dieux pour le donner aux hommes. Zeus le fait enchaîner sur le Caucase."),
    (160, "hyperion", "Hypérion", "titans", "#ff9fd0", "Celui qui marche en haut.",
     "Titan de la lumière céleste, « celui qui marche en haut ». Père du Soleil, de la Lune et de l'Aurore."),
    (170, "ocean", "Océan", "titans", "#8fa8ff", "Faire le tour du monde, sans jamais s'arrêter.",
     "L'aîné des Titans, fleuve immense qui encercle la Terre. Tous les fleuves et toutes les sources naissent de lui."),
    (180, "atlas", "Atlas", "titans", "#a488ff", "Porter le ciel, sans jamais poser la charge.",
     "Titan condamné par Zeus à porter le ciel sur ses épaules, aux confins du monde, là où le soleil se couche."),
    (190, "cronos", "Cronos", "titans", "#d68cff", "Le maître du temps : les heures ne te font plus peur.",
     "Roi des Titans avant Zeus. Il détrône son père Ouranos avec une faucille et règne sur l'âge d'or."),
    (200, "ouranos", "Ouranos", "sommet", "#eaf6ff", "Le ciel tout entier : ton objectif long terme est atteint.",
     "Le Ciel lui-même, premier roi de l'univers et père des Titans. Au-dessus de lui, il n'y a plus rien."),
]


def _tier_at(level: float) -> int:
    return max(i for i, t in enumerate(TIERS) if level >= t[0])


def tiers(history: dict) -> dict:
    """Palier du jour (selon le niveau actuel), palier débloqué (selon le record, jamais perdu) et étapes suivantes."""
    now, best = history["marks"]["now"]["level"], history["best"]
    earned = _tier_at(best["level"])
    out = {"all": [{"level": t[0], "key": t[1], "name": t[2], "group": t[3], "color": t[4], "text": t[5], "who": t[6]} for t in TIERS],
           "earned": earned, "today": _tier_at(now), "level": now, "record": {"level": best["level"], "date": best["date"]},
           "goal": history.get("goal_label")}
    # date où chaque palier débloqué a été atteint pour la première fois (semaines, puis jours de la dernière année)
    points = sorted([(x["date"], x["level"]) for x in history["slices"]] + [tuple(p) for p in history["daily"]])
    for t in out["all"][: earned + 1]:
        t["reached"] = next((d for d, lv in points if lv >= t["level"]), None)
    today = out["today"]
    if today + 1 < len(TIERS):  # le palier au-dessus du niveau du jour
        out["climb"] = {"index": today + 1, "level": TIERS[today + 1][0], "gap": rnd(TIERS[today + 1][0] - now, 1)}
    if earned + 1 < len(TIERS):
        target = TIERS[earned + 1][0]
        out["next"] = {"index": earned + 1, "level": target, "from_record": rnd(target - best["level"], 1), "from_today": rnd(target - now, 1)}
    return out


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


# Zones de fraîcheur (fond moins fatigue), de la plus chargée à la plus reposée
ZONES = {
    "surcharge": ("Surcharge", "sous −30", "La fatigue dépasse largement ton fond : risque de blessure. Lève le pied quelques jours."),
    "construction": ("Construction", "de −30 à −10", "Tu charges plus que d'habitude : c'est là que tu progresses, à condition de récupérer ensuite."),
    "entretien": ("Entretien", "de −10 à 0", "Charge stable : tu entretiens ton fond sans vraiment le faire monter."),
    "pret": ("Prêt à courir", "de 0 à +10", "Fatigue tombée, fond intact : tu es frais pour une course."),
    "repos": ("Repos", "de +10 à +15", "Tu récupères : la fatigue a disparu, le fond tient encore."),
    "desentrainement": ("Désentraînement", "au-delà de +15", "Si ça dure, ton fond commence à baisser. Quelques sorties régulières suffisent à relancer."),
}


def zone_of(tsb: float) -> str:
    t = round(tsb)
    return ("surcharge" if t < -30 else "construction" if t < -10 else "entretien" if t < 0
            else "pret" if t <= 10 else "repos" if t <= 15 else "desentrainement")


def zone(s: Store) -> dict:
    """Zone de fraîcheur du jour, et depuis combien de jours elle dure."""
    key = zone_of(s.fitness[-1]["tsb"])
    days = 0
    for f in reversed(s.fitness):
        if zone_of(f["tsb"]) != key:
            break
        days += 1
    label, span, text = ZONES[key]
    return {"key": key, "label": label, "span": span, "text": text, "days": days,
            "all": [{"key": k, "label": v[0], "span": v[1], "text": v[2]} for k, v in ZONES.items()]}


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
        "zone": zone(s),
    }


# --- points à travailler (pour le mot du maître) ----------------------------------------------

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
