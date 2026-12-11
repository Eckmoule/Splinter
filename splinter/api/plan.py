"""Plan d'entraînement : lu dans Data/SplinterDrive/plan_entrainement/*.json (déposé sur Google Drive,
par exemple préparé avec Claude) et confronté aux sorties réellement faites.

Les séances du plan n'ont pas de jour imposé : chaque semaine, les sorties sont associées aux séances
par type (voir _match_week). Le fichier du plan est lu tel quel, sans être modifié. Son format évolue
avec les versions (durées en nombre ou en fourchette [min, max], champs facultatifs) : la lecture
est tolérante, les champs inconnus sont renvoyés tels quels à l'interface.
"""

import json
import sqlite3
from datetime import date, timedelta

from splinter.config import EXPORT_DIR
from splinter.export import RUN_TYPES

PLAN_DIR = EXPORT_DIR / "plan_entrainement"

LONG_RUN_MIN_SHARE = 0.75   # une sortie longue compte si elle fait au moins 75 % de la durée prévue...
LONG_RUN_SHORT_MARGIN = 1.2  # ... sinon « raccourcie » si elle dépasse de 20 % les autres séances prévues
QUALITY_EFFECTS = {"LACTATE_THRESHOLD", "VO2MAX", "ANAEROBIC_CAPACITY", "SPEED"}
QUALITY_TYPES = {"seuil", "seuil_optionnel"}
EASY_TYPES = {"ef", "ef_lignes_droites"}

# Règles d'adaptation du plan actuel (voir « regles » dans le fichier) ; valeurs reprises du plan
WAKE_BODY_BATTERY_MIN = 70
HRV_BAD_STATUSES = {"LOW", "UNBALANCED", "POOR"}
HRV_BAD_DAYS = 3
LOAD_RATIO_TARGET = (1.0, 1.2)   # cible par défaut, remplacée par « ratio_charge_vise » de la semaine
LOAD_RATIO_PEAK = 1.5            # au-delà : pic de charge


def _bounds(value) -> tuple[float, float]:
    """Durée ou valeur du plan : nombre, fourchette [min, max] ou absente -> (min, max)."""
    if isinstance(value, (int, float)):
        return float(value), float(value)
    if isinstance(value, (list, tuple)) and value and all(isinstance(v, (int, float)) for v in value):
        return float(min(value)), float(max(value))
    return 0.0, 0.0


def _plan_file():
    """Parmi les plans dont l'objectif n'est pas encore passé : le plus récent selon « mis_a_jour »,
    puis le numéro de « version », puis la date de modification du fichier."""
    plans = []
    for path in sorted(PLAN_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        goal = (data.get("objectif") or {}).get("date") or "9999"
        version = data.get("version") if isinstance(data.get("version"), (int, float)) else 0
        plans.append(((goal >= date.today().isoformat(), data.get("mis_a_jour") or "", version,
                       path.stat().st_mtime), path.name, data))
    if not plans:
        return None, None
    _, name, data = max(plans, key=lambda p: p[0])
    return name, data


def _runs(db, start: str, end: str) -> list[dict]:
    placeholders = ",".join("?" * len(RUN_TYPES))
    rows = db.execute(
        f"""SELECT a.activity_id, a.start_time, a.name, a.distance_m, a.moving_s, a.elevation_gain, a.avg_hr,
                   json_extract(a.raw_json, '$.trainingEffectLabel') AS effect,
                   json_extract(a.raw_json, '$.hrTimeInZone_1') AS z1, json_extract(a.raw_json, '$.hrTimeInZone_2') AS z2,
                   json_extract(a.raw_json, '$.hrTimeInZone_3') AS z3, json_extract(a.raw_json, '$.hrTimeInZone_4') AS z4,
                   json_extract(a.raw_json, '$.hrTimeInZone_5') AS z5,
                   EXISTS (SELECT 1 FROM run_laps l WHERE l.activity_id = a.activity_id
                           AND l.intensity IN ('rest', 'recovery')) AS structured
            FROM activities a
            WHERE a.type_key IN ({placeholders}) AND substr(a.start_time, 1, 10) BETWEEN ? AND ?
            ORDER BY a.start_time""",
        (*RUN_TYPES, start, end),
    ).fetchall()
    out = []
    for r in rows:
        zones = [r[k] or 0 for k in ("z1", "z2", "z3", "z4", "z5")]
        total = sum(zones)
        out.append({
            "id": r["activity_id"], "date": r["start_time"][:10], "start": r["start_time"], "name": r["name"],
            "km": round((r["distance_m"] or 0) / 1000, 1), "minutes": round((r["moving_s"] or 0) / 60),
            "d_plus": round(r["elevation_gain"] or 0), "avg_hr": r["avg_hr"], "effect": r["effect"],
            "easy_pct": round(100 * (zones[0] + zones[1]) / total) if total else None,
            "structured": bool(r["structured"]),
        })
    return out


def _match_week(week: dict, runs: list[dict], events: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Associe les sorties de la semaine aux séances prévues, par type :
    course / événement = sortie du jour de l'événement ; longue = plus longue sortie restante (faite si
    >= 75 % de la durée prévue, raccourcie si elle reste nettement plus longue que les autres séances) ;
    seuil = sortie structurée (récupérations) ou de bénéfice seuil/VO2max ; EF = sorties restantes.
    Renvoie les séances (avec la sortie associée ou None) et les sorties non associées."""
    free = list(runs)
    matched: dict[str, dict] = {}
    shortened: set[str] = set()

    def take(run):
        free.remove(run)
        return run

    sessions = week["seances"]
    for s in sessions:  # événements datés d'abord
        ev = events.get(s.get("evenement"))
        if ev:
            run = next((r for r in free if r["date"] == ev["date"]), None)
            if run:
                matched[s["id"]] = take(run)
    # plusieurs sorties longues : la plus longue sortie va à la séance la plus longue
    for s in sorted(sessions, key=lambda o: -_bounds(o.get("duree_min"))[0]):
        if s["id"] in matched or s["type"] != "longue":
            continue
        if free:
            run = max(free, key=lambda r: r["minutes"])
            planned = _bounds(s.get("duree_min"))[0]
            others = max((_bounds(o.get("duree_min"))[1] for o in sessions if o["type"] not in ("longue", "course")),
                         default=0)
            if not planned or run["minutes"] >= LONG_RUN_MIN_SHARE * planned:
                matched[s["id"]] = take(run)
            elif run["minutes"] >= LONG_RUN_SHORT_MARGIN * others:
                matched[s["id"]] = take(run)
                shortened.add(s["id"])
    for s in sessions:
        if s["id"] in matched or s["type"] not in QUALITY_TYPES:
            continue
        run = next((r for r in free if r["structured"] or r["effect"] in QUALITY_EFFECTS), None)
        if run:
            matched[s["id"]] = take(run)
    for s in sessions:
        if s["id"] in matched or s["type"] not in EASY_TYPES:
            continue
        if free:
            matched[s["id"]] = take(free[0])
    return [{**s, "run": matched.get(s["id"]), "raccourcie": s["id"] in shortened} for s in sessions], free


def _fr(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _signals(db, today: date, ratio_target: tuple[float, float] | None) -> list[dict]:
    """Règles d'adaptation du plan évaluées sur les dernières données santé."""
    rows = db.execute(
        "SELECT date, bb_wake, hrv_status, acwr FROM daily_health WHERE date <= ? ORDER BY date DESC LIMIT 7",
        (today.isoformat(),),
    ).fetchall()
    signals = []
    wake = next((r for r in rows if r["bb_wake"] is not None), None)
    if wake:
        low = wake["bb_wake"] < WAKE_BODY_BATTERY_MIN
        signals.append({"label": "Body Battery au réveil", "value": str(wake["bb_wake"]), "date": wake["date"],
                        "status": "attention" if low else "ok",
                        "rule": f"Sous {WAKE_BODY_BATTERY_MIN} : alléger la séance de seuil et raccourcir la sortie longue."})
    statuses = [r["hrv_status"] for r in rows if r["hrv_status"]][:HRV_BAD_DAYS]
    if statuses:
        bad = len(statuses) == HRV_BAD_DAYS and all(s in HRV_BAD_STATUSES for s in statuses)
        signals.append({"label": f"HRV ({HRV_BAD_DAYS} dernières nuits)",
                        "value": " · ".join(s.lower() for s in statuses), "date": rows[0]["date"],
                        "status": "attention" if bad else "ok",
                        "rule": f"Statut bas ou déséquilibré {HRV_BAD_DAYS} nuits de suite : alléger la semaine."})
    ratio = next((r for r in rows if r["acwr"] is not None), None)
    if ratio:
        v = ratio["acwr"]
        lo, hi = ratio_target or LOAD_RATIO_TARGET
        status = "alerte" if v > LOAD_RATIO_PEAK else "ok" if lo <= v <= hi else "attention"
        signals.append({"label": "Ratio de charge Garmin", "value": _fr(v), "date": ratio["date"],
                        "status": status,
                        "rule": f"Cible {'de la semaine ' if ratio_target else ''}{_fr(lo)} à {_fr(hi)} ; "
                                f"au-delà de {_fr(LOAD_RATIO_PEAK)} : pic de charge."})
    return signals


def plan(db_path) -> dict:
    name, data = _plan_file()
    if not data:
        return {"plan": None, "folder": str(PLAN_DIR)}
    today = date.today()
    events = {e["id"]: e for e in data.get("evenements", [])}
    weeks = data.get("semaines", [])
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        out_weeks = []
        for w in weeks:
            runs = _runs(db, w["debut"], w["fin"])
            sessions, extra = _match_week(w, runs, events)
            past = w["fin"] < today.isoformat()
            current = w["debut"] <= today.isoformat() <= w["fin"]
            for s in sessions:
                ev = events.get(s.get("evenement"))
                due = ev["date"] if ev else w["fin"]
                if s["run"]:
                    s["status"] = "raccourcie" if s["raccourcie"] else "fait"
                elif due < today.isoformat():
                    s["status"] = "non faite" if s.get("optionnelle") else "manqué"
                else:
                    s["status"] = "à faire"
            out_weeks.append({
                **{k: v for k, v in w.items() if k != "seances"},
                "seances": sessions, "autres_sorties": extra,
                "minutes_faites": sum(r["minutes"] for r in runs), "km_faits": round(sum(r["km"] for r in runs), 1),
                "passee": past, "en_cours": current,
            })
        current = next((w for w in weeks if w["debut"] <= today.isoformat() <= w["fin"]), {})
        target = _bounds(current.get("ratio_charge_vise")) if current.get("ratio_charge_vise") else None
        signals = _signals(db, today, target)
    goal = data.get("objectif") or {}
    return {
        "file": name,
        "plan": {k: v for k, v in data.items() if k != "semaines"},
        "weeks": out_weeks,
        "today": today.isoformat(),
        "days_to_goal": (date.fromisoformat(goal["date"]) - today).days if goal.get("date") else None,
        "signals": signals,
    }
