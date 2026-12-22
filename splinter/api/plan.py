"""Plan d'entraînement : les séances prévues, rapprochées des activités Garmin et des corrections faites dans le dashboard.

Fichiers, dans Data/plan (hors dépôt) :

- plan.json  : le plan, écrit une fois. Début (un lundi), semaines et séances, allures, règles :

      {"title", "intro", "start": "AAAA-MM-JJ", "targets": [{"value", "label"}], "pattern", "kinds": {"<type>": "<légende>"},
       "off_plan": {"day": "<jour>", "label"},                    # jour des sorties hors plan (jamais rapprochées)
       "checks": {"morning": {"body_battery_min", "rhr_max", "hrv_bad": [...], "for": [<types>]},
                  "heavy_off": {"day", "z4_minutes", "minutes", "swap": ["<jour qualité>", "<jour facile>"],
                                "footing_minutes", "text"},       # sortie hors plan chargée : séances échangées
                  "easy_hr_max", "long_d_plus_max", "long_d_plus_why"},
       "weeks": [{"label", "kind", "sessions": [{"day": "lun".."dim" | "we", "flex": bool, "type", "minutes", "text",
                                                 "renfo": {"workout", "sets", "note"}}]}],
       "paces": [{"name", "pace", "feel"}], "pace_note", "rules": [{"title", "items": [...]}]}

- renfo.json : les fiches de renforcement (exercices, séances, règles), lues telles quelles par le lanceur ;
- suivi.json : ce que le dashboard enregistre (corrections, séances ajoutées, séances de renfo terminées).

Rapprochement, semaine par semaine : chaque sortie de course va à la séance prévue la plus proche (jour prévu,
durée prévue), au plus une sortie par séance et une séance par sortie, pour le meilleur total. Les sorties du jour
hors plan restent à part. Une séance de renfo est faite si elle a été terminée dans le lanceur, ou si une activité
de renforcement est enregistrée dans la semaine. Les corrections faites à la main passent toujours avant.
"""

import json
import math
import secrets
import threading
from collections import defaultdict
from datetime import date, timedelta

from splinter.api.store import Store, rnd
from splinter.config import DATA_DIR

PLAN_DIR = DATA_DIR / "plan"
PLAN_FILE = PLAN_DIR / "plan.json"
RENFO_FILE = PLAN_DIR / "renfo.json"
TRACK_FILE = PLAN_DIR / "suivi.json"
_lock = threading.Lock()

DAYS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
DAY_NAMES = dict(zip(DAYS, ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]))
RUN_SESSIONS = ("facile", "qualite", "longue", "test", "course")
LABELS = {"renfo": "Renfo", "facile": "Facile", "qualite": "Qualité", "longue": "Sortie longue", "test": "Test",
          "repos": "Repos", "course": "Course", "autre": "Autre"}
# priorité quand deux séances se disputent une sortie : la sortie longue d'abord, puis la qualité, puis le reste
PRIORITY = {"course": 0, "test": 0, "longue": 1, "qualite": 2, "facile": 3}
STRENGTH_TYPES = {"strength_training", "hiit", "indoor_cardio", "fitness_equipment", "pilates", "yoga", "mobility"}
MAX_SHIFT_DAYS = 2           # une séance peut glisser de deux jours dans sa semaine
DURATION_RANGE = (0.45, 2.2)  # durée réelle / durée prévue acceptée pour un rapprochement
MISS_COST = 2.5              # coût d'une séance laissée sans sortie : au-delà, mieux vaut ne pas rapprocher
HRV_TEXT = {"BALANCED": "équilibrée", "UNBALANCED": "déséquilibrée", "LOW": "basse", "POOR": "très basse"}


class PlanError(ValueError):
    """Plan absent, illisible ou demande incohérente avec le plan."""


# --- fichiers -------------------------------------------------------------------------------------

def _read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as e:
        raise PlanError(f"{path.name} est illisible ({e}).") from None


def load_plan() -> dict | None:
    return _read(PLAN_FILE, None)


def load_renfo() -> dict | None:
    return _read(RENFO_FILE, None)


def load_track() -> dict:
    data = _read(TRACK_FILE, {}) or {}
    for key, empty in (("sessions", {}), ("free", []), ("extra", []), ("renfo", [])):
        data.setdefault(key, empty)
    return data


def _save_track(data: dict) -> None:
    TRACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = TRACK_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(TRACK_FILE)  # remplacement atomique


# --- séances prévues ------------------------------------------------------------------------------

def _sessions(plan: dict) -> list[dict]:
    """Toutes les séances du plan, datées, avec leur identifiant (s<semaine>-<jour>)."""
    start = date.fromisoformat(plan["start"])
    out = []
    for n, week in enumerate(plan["weeks"], 1):
        monday = start + timedelta(days=7 * (n - 1))
        seen = set()
        for i, spec in enumerate(week["sessions"]):
            sid = f"s{n}-{spec['day']}"
            if sid in seen:
                sid = f"{sid}-{i}"
            seen.add(sid)
            if spec.get("flex"):
                weekdays, first, last = list(range(7)), monday, monday + timedelta(days=6)
            elif spec["day"] == "we":
                weekdays, first, last = [5, 6], monday + timedelta(days=5), monday + timedelta(days=6)
            else:
                d = DAYS.index(spec["day"])
                weekdays, first, last = [d], monday + timedelta(days=d), monday + timedelta(days=d)
            out.append({"id": sid, "week": n, "day": spec["day"], "flex": bool(spec.get("flex")), "type": spec["type"],
                        "label": LABELS.get(spec["type"], spec["type"]), "minutes": spec.get("minutes") or 0,
                        "text": spec.get("text", ""), "renfo": spec.get("renfo"), "weekdays": weekdays,
                        "window": [first.isoformat(), last.isoformat()], "date": first.isoformat()})
    return out


def session_ids(plan: dict) -> set[str]:
    return {x["id"] for x in _sessions(plan)}


# --- activités ------------------------------------------------------------------------------------

def _act(a: dict) -> dict:
    km = a["km"]
    seconds = a["moving_s"] if a["run"] else (a["timer_s"] or a["moving_s"])
    return {"id": a["id"], "date": a["date"], "time": a["start"][11:16], "weekday": DAYS[date.fromisoformat(a["date"]).weekday()],
            "name": a["name"], "type": a["type"], "run": a["run"], "strength": a["type"] in STRENGTH_TYPES,
            "minutes": rnd(seconds / 60), "km": rnd(km, 1) if km >= 0.1 else None,
            "pace": rnd(a["moving_s"] / km) if a["run"] and km >= 0.3 else None, "hr": rnd(a["avg_hr"]),
            "d_plus": rnd(a["d_plus"]) if a["run"] else None, "z4": rnd(sum(a["zones_s"][3:]) / 60), "track": a["track"]}


def _minutes(a: dict) -> float:
    return (a["moving_s"] if a["run"] else (a["timer_s"] or a["moving_s"])) / 60


def _cost(sess: dict, run: dict) -> float | None:
    """Écart entre une séance prévue et une sortie : jours de décalage et durée. None : incompatibles."""
    weekday = date.fromisoformat(run["date"]).weekday()
    shift = 0 if sess["flex"] else min(abs(weekday - d) for d in sess["weekdays"])
    if shift > MAX_SHIFT_DAYS:
        return None
    ratio = _minutes(run) / sess["minutes"] if sess["minutes"] else 1.0
    if not DURATION_RANGE[0] <= ratio <= DURATION_RANGE[1]:
        return None
    return 0.5 * shift + 2 * abs(math.log(ratio))


def _assign(sessions: list[dict], runs: list[dict]) -> dict[str, dict]:
    """Rapprochement au meilleur total (recherche exhaustive : une semaine compte quelques séances)."""
    order = sorted(sessions, key=lambda x: PRIORITY.get(x["type"], 9))
    costs = {(x["id"], r["id"]): _cost(x, r) for x in order for r in runs}
    best: list = [math.inf, {}]

    def search(i: int, used: set, total: float, chosen: dict) -> None:
        if total >= best[0]:
            return
        if i == len(order):
            best[0], best[1] = total, dict(chosen)
            return
        sid = order[i]["id"]
        for r in runs:
            c = costs[(sid, r["id"])]
            if c is None or r["id"] in used:
                continue
            used.add(r["id"])
            chosen[sid] = r
            search(i + 1, used, total + c, chosen)
            used.discard(r["id"])
            del chosen[sid]
        search(i + 1, used, total + MISS_COST, chosen)

    search(0, set(), 0.0, {})
    return best[1]


# --- règles du plan -------------------------------------------------------------------------------

def _heavy_off(rule: dict | None, acts: list[dict]) -> dict | None:
    """Sortie du jour hors plan trop chargée : la qualité de la semaine glisse (voir checks.heavy_off)."""
    if not rule or len(rule.get("swap") or []) != 2:
        return None
    runs = [a for a in acts if a["run"] and date.fromisoformat(a["date"]).weekday() == DAYS.index(rule["day"])]
    if not runs:
        return None
    z4 = sum(sum(r["zones_s"][3:]) for r in runs) / 60
    minutes = sum(_minutes(r) for r in runs)
    if z4 <= rule["z4_minutes"] and minutes <= rule["minutes"]:
        return None
    why = f"{rnd(z4)} min en Z4 et plus" if z4 > rule["z4_minutes"] else f"{rnd(minutes)} min de course"
    return {"z4": rnd(z4), "minutes": rnd(minutes), "why": why, "text": rule["text"], "day": DAY_NAMES[rule["day"]]}


def readiness(s: Store, rule: dict | None) -> dict | None:
    """Feu du matin : body battery au réveil, FC repos et VFC du jour comparées aux seuils du plan."""
    if not rule:
        return None
    d = s.days.get(s.today.isoformat()) or {}
    bb, rhr, hrv = d.get("bb_wake"), d.get("rhr"), d.get("hrv_status")
    checks = [
        {"key": "bb", "label": "Body battery au réveil", "value": bb, "rule": f"≥ {rule['body_battery_min']}",
         "ok": None if bb is None else bb >= rule["body_battery_min"]},
        {"key": "rhr", "label": "FC repos", "value": rhr, "unit": "bpm", "rule": f"≤ {rule['rhr_max']}",
         "ok": None if rhr is None else rhr <= rule["rhr_max"]},
        {"key": "hrv", "label": "VFC", "value": HRV_TEXT.get(hrv, hrv.lower() if hrv else None), "rule": "pas basse",
         "ok": None if not hrv else hrv not in rule.get("hrv_bad", [])},
    ]
    oks = [c["ok"] for c in checks]
    verdict = False if False in oks else (True if all(o is True for o in oks) else None)
    return {"date": s.today.isoformat(), "checks": checks, "ok": verdict, "for": rule.get("for", [])}


def _notes(sess: dict, a: dict, checks: dict) -> list[str]:
    out = []
    if sess["type"] == "facile" and checks.get("easy_hr_max") and a["avg_hr"] and a["avg_hr"] > checks["easy_hr_max"]:
        out.append(f"FC moyenne {rnd(a['avg_hr'])} : au-dessus de {checks['easy_hr_max']} pour une séance facile")
    if sess["type"] == "longue" and checks.get("long_d_plus_max") and a["d_plus"] > checks["long_d_plus_max"]:
        why = checks.get("long_d_plus_why") or "prévus pour une sortie longue"
        out.append(f"{rnd(a['d_plus'])} m de D+ : plus que les {checks['long_d_plus_max']} m {why}")
    return out


# --- page -----------------------------------------------------------------------------------------

def build(s: Store) -> dict:
    plan = load_plan()
    if plan is None:
        return {"missing": True}
    track = load_track()
    checks = plan.get("checks", {})
    today = s.today.isoformat()
    sessions = _sessions(plan)
    start = date.fromisoformat(plan["start"])
    n_weeks = len(plan["weeks"])
    end = start + timedelta(days=7 * n_weeks - 1)
    off_day = DAYS.index(plan["off_plan"]["day"]) if plan.get("off_plan") else None

    manual = track["sessions"]
    free = set(track["free"])
    linked = {o["activity"] for o in manual.values() if o.get("activity")}
    logs = defaultdict(list)
    for log in track["renfo"]:
        logs[log.get("session")].append(log)
    in_plan = [a for a in s.activities if start.isoformat() <= a["date"] <= end.isoformat()]
    week_of = lambda iso: (date.fromisoformat(iso) - start).days // 7 + 1  # noqa: E731

    weeks = []
    for n in range(1, n_weeks + 1):
        spec = plan["weeks"][n - 1]
        monday = start + timedelta(days=7 * (n - 1))
        mine = [x for x in sessions if x["week"] == n]
        acts = [a for a in in_plan if week_of(a["date"]) == n]
        off = {a["id"] for a in acts if a["run"] and off_day is not None and date.fromisoformat(a["date"]).weekday() == off_day
               and a["id"] not in linked}

        # sortie hors plan chargée : la qualité prend le jour de la séance facile, qui devient un footing
        rule = checks.get("heavy_off")
        moved = _heavy_off(rule, acts)
        if moved:
            q_day, e_day = rule["swap"]
            quality = next((x for x in mine if x["type"] == "qualite" and x["day"] == q_day), None)
            easy = next((x for x in mine if x["type"] == "facile" and x["day"] == e_day), None)
            if quality and easy:
                qi, ei = DAYS.index(q_day), DAYS.index(e_day)
                quality["weekdays"], easy["weekdays"] = [ei], [qi]
                quality["date"] = quality["window"][0] = quality["window"][1] = (monday + timedelta(days=ei)).isoformat()
                easy["date"] = easy["window"][0] = easy["window"][1] = (monday + timedelta(days=qi)).isoformat()
                easy["minutes"] = rule.get("footing_minutes", easy["minutes"])
                quality["moved"] = easy["moved"] = f"Sortie du {moved['day']} chargée ({moved['why']}) : {moved['text']}."

        # séances corrigées à la main
        result: dict[str, dict] = {}
        for x in mine:
            o = manual.get(x["id"])
            if not o:
                continue
            a = s.by_id.get(o.get("activity")) if o.get("activity") else None
            if a:
                result[x["id"]] = {"status": "done", "source": "manuel", "activity": a}
            elif o.get("status") in ("done", "skipped"):
                result[x["id"]] = {"status": o["status"], "source": "manuel"}

        # rapprochement automatique
        pool = [a for a in acts if a["run"] and a["id"] not in free and a["id"] not in linked and a["id"] not in off]
        auto_runs = [x for x in mine if x["type"] in RUN_SESSIONS and x["id"] not in result]
        for sid, a in _assign(auto_runs, pool).items():
            result[sid] = {"status": "done", "source": "auto", "activity": a}
        used = {r["activity"]["id"] for r in result.values() if r.get("activity")}
        strength = [a for a in acts if a["type"] in STRENGTH_TYPES and a["id"] not in free and a["id"] not in linked]
        for x in mine:
            if x["type"] != "renfo" or x["id"] in result:
                continue
            if logs.get(x["id"]):
                result[x["id"]] = {"status": "done", "source": "lanceur", "log": logs[x["id"]][-1]}
                continue
            left = [a for a in strength if a["id"] not in used]
            if left:
                a = min(left, key=lambda a: min(abs(date.fromisoformat(a["date"]).weekday() - d) for d in x["weekdays"]))
                used.add(a["id"])
                result[x["id"]] = {"status": "done", "source": "auto", "activity": a}

        out_sessions = []
        for x in mine:
            r = result.get(x["id"])
            first, last = x["window"]
            if r:
                status = r["status"]
            elif x["type"] == "repos" and last < today:
                ran = [a for a in acts if a["run"] and a["date"] == x["date"]]
                status = "missed" if ran else "done"
            else:
                status = "missed" if last < today else ("open" if first <= today else "upcoming")
            a = r.get("activity") if r else None
            item = {k: x[k] for k in ("id", "week", "day", "flex", "type", "label", "minutes", "text", "renfo", "window", "date")}
            item.update(status=status, source=r["source"] if r else ("auto" if x["type"] == "repos" and status in ("done", "missed") else None),
                        activity=_act(a) if a else None, log=r.get("log") if r else None,
                        notes=_notes(x, a, checks) if a and a["run"] else [], moved=x.get("moved"))
            if x["type"] == "repos" and status == "missed" and not r:
                item["notes"] = ["Une sortie ce jour-là"]
            out_sessions.append(item)
            if a:
                used.add(a["id"])

        # tout ce qui n'est pas dans une séance : hors plan, en plus, autres activités, séances ajoutées
        extras = []
        for a in acts:
            if a["id"] in used:
                continue
            kind = "off" if a["id"] in off else ("extra" if a["run"] or a["type"] in STRENGTH_TYPES else "other")
            extras.append({"kind": kind, "free": a["id"] in free, "activity": _act(a)})
        for x in track["extra"]:
            if week_of(x["date"]) == n and start.isoformat() <= x["date"] <= end.isoformat():
                extras.append({"kind": "added", "added": x})
        for log in logs.get(None, []):
            if week_of(log["date"]) == n and start.isoformat() <= log["date"] <= end.isoformat():
                extras.append({"kind": "added", "added": {"id": None, "date": log["date"], "type": "renfo", "minutes": log.get("minutes"),
                                                          "title": "Renfo en plus, fait dans le lanceur"}})
        extras.sort(key=lambda e: (e.get("activity") or e["added"])["date"])

        planned = sum(x["minutes"] for x in mine if x["type"] in RUN_SESSIONS)
        ran = sum(_minutes(a) for a in acts if a["run"] and a["id"] not in off)
        added_min = sum(e["added"]["minutes"] or 0 for e in extras if e["kind"] == "added" and e["added"]["type"] in RUN_SESSIONS)
        weeks.append({
            "n": n, "start": monday.isoformat(), "end": (monday + timedelta(days=6)).isoformat(),
            "label": spec.get("label"), "kind": spec.get("kind", "normal"),
            "planned_min": planned, "done_min": rnd(ran + added_min), "off_min": rnd(sum(_minutes(a) for a in acts if a["id"] in off)),
            "sessions": out_sessions, "extras": extras, "moved": moved,
        })

    flat = [x for w in weeks for x in w["sessions"]]
    past = [x for x in flat if x["window"][1] < today]
    current = next((w["n"] for w in weeks if w["start"] <= today <= w["end"]), None)
    upcoming = [x for x in flat if x["status"] in ("open", "upcoming") and x["type"] != "repos"]
    return {
        "title": plan.get("title"), "intro": plan.get("intro"), "start": plan["start"], "end": end.isoformat(), "today": today,
        "targets": plan.get("targets", []), "pattern": plan.get("pattern"), "kinds": plan.get("kinds", {}),
        "off_plan": plan.get("off_plan"), "checks": checks, "paces": plan.get("paces", []), "pace_note": plan.get("pace_note"),
        "rules": plan.get("rules", []), "weeks": weeks, "current": current,
        "days_to_start": max(0, (start - s.today).days),
        "totals": {
            "sessions": len(flat), "done": sum(x["status"] == "done" for x in flat), "past": len(past),
            "missed": sum(x["status"] in ("missed", "skipped") for x in flat),
            "planned_min": sum(w["planned_min"] for w in weeks), "done_min": sum(w["done_min"] for w in weeks),
            "planned_to_date": sum(x["minutes"] for x in past if x["type"] in RUN_SESSIONS),
        },
        "next": upcoming[0]["id"] if upcoming else None,
        "readiness": readiness(s, checks.get("morning")),
    }


# --- corrections ----------------------------------------------------------------------------------

def _check_session(sid: str) -> dict:
    plan = load_plan()
    if plan is None:
        raise PlanError("Aucun plan.")
    found = next((x for x in _sessions(plan) if x["id"] == sid), None)
    if not found:
        raise PlanError("Séance inconnue.")
    return found


def set_session(sid: str, status: str, activity: int | None) -> None:
    """Corrige une séance : faite (avec ou sans activité), pas faite, ou retour au rapprochement automatique."""
    _check_session(sid)
    with _lock:
        data = load_track()
        if activity:  # une activité ne compte que pour une séance, et n'est plus « hors plan »
            for other in data["sessions"].values():
                if other.get("activity") == activity:
                    other.pop("activity")
            data["free"] = [a for a in data["free"] if a != activity]
            data["sessions"][sid] = {"status": "done", "activity": activity}
        elif status in ("done", "skipped"):
            data["sessions"][sid] = {"status": status}
        else:
            data["sessions"].pop(sid, None)
        data["sessions"] = {k: v for k, v in data["sessions"].items() if v.get("activity") or v.get("status") in ("done", "skipped")}
        _save_track(data)


def set_free(activity: int, free: bool) -> None:
    """Laisse une activité hors plan (jamais rapprochée), ou la rend au rapprochement automatique."""
    with _lock:
        data = load_track()
        data["free"] = [a for a in data["free"] if a != activity] + ([activity] if free else [])
        if free:
            data["sessions"] = {k: v for k, v in data["sessions"].items() if v.get("activity") != activity}
        _save_track(data)


def add_extra(day: str, kind: str, minutes: int, title: str | None) -> None:
    plan = load_plan()
    if plan is None:
        raise PlanError("Aucun plan.")
    start = date.fromisoformat(plan["start"])
    end = start + timedelta(days=7 * len(plan["weeks"]) - 1)
    if not start <= date.fromisoformat(day) <= end:
        raise PlanError("Date en dehors du plan.")
    with _lock:
        data = load_track()
        data["extra"].append({"id": secrets.token_hex(4), "date": day, "type": kind, "minutes": minutes,
                              "title": (title or "").strip()[:80] or None})
        _save_track(data)


def delete_extra(xid: str) -> None:
    with _lock:
        data = load_track()
        data["extra"] = [x for x in data["extra"] if x["id"] != xid]
        _save_track(data)


def log_renfo(week: int, today: date, minutes: int, done: dict[str, int], upper: str | None) -> None:
    """Séance de renfo terminée dans le lanceur : la séance de la semaine est cochée (jamais une séance à venir)."""
    plan = load_plan()
    if plan is None:
        raise PlanError("Aucun plan.")
    sess = next((x for x in _sessions(plan) if x["week"] == week and x["type"] == "renfo"), None)
    if not sess:
        raise PlanError("Pas de renfo prévu cette semaine-là.")
    if sess["window"][0] > today.isoformat():
        raise PlanError("Cette séance n'est pas encore au programme.")
    renfo = load_renfo() or {}
    known = set(renfo.get("exercises", {}))
    entry = {"date": today.isoformat(), "session": sess["id"], "workout": (sess["renfo"] or {}).get("workout"),
             "sets": (sess["renfo"] or {}).get("sets"), "minutes": minutes,
             "done": {k: int(v) for k, v in done.items() if k in known}, "upper": upper if upper in known else None}
    with _lock:
        data = load_track()
        data["renfo"].append(entry)
        _save_track(data)
