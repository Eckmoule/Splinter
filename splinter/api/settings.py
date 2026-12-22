"""Réglages personnels du dashboard : courses mises en avant, noms, objectifs, accès depuis le téléphone.

Stockés dans Data/dashboard.json (hors dépôt) et modifiés depuis l'interface :

    {
      "races":  {"<activity_id>": {"name": "..."}},          # sorties mises en avant comme courses
      "goals":  [{"id", "name", "date", "distance_km", "d_plus_m", "main", "reference"}],
      "lan":    {"enabled": false, "token": "..."},           # voir splinter.api.access
      "scale":  {"frozen_on", "axes": {"<axe>": {"worst", "best"}},   # échelle du radar, voir splinter.api.form
                 "goal": {"label", "axes": {"<axe>": valeur}}}         # objectif long terme : 200 de niveau
    }

Supprimer "scale.axes" recalcule l'échelle (puis la fige de nouveau) au prochain affichage, l'objectif est gardé.
Sans "scale.goal", le 200 de chaque axe vaut deux fois l'écart entre ses pires et ses meilleures semaines.
"""

import json
import secrets
import threading
from datetime import date

from splinter.config import DATA_DIR

SETTINGS_FILE = DATA_DIR / "dashboard.json"
_lock = threading.Lock()

NAME_MAX = 80


def load() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("races", {})
    data.setdefault("goals", [])
    data.setdefault("lan", {"enabled": False, "token": None})
    return data


def save(data: dict) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(SETTINGS_FILE)  # remplacement atomique : jamais de fichier à moitié écrit


def mtime() -> int:
    try:
        return SETTINGS_FILE.stat().st_mtime_ns
    except OSError:
        return 0


def set_race(activity_id: int, starred: bool, name: str | None) -> dict:
    """Met une sortie en avant (ou la retire), avec un nom facultatif."""
    with _lock:
        data = load()
        key = str(activity_id)
        if starred:
            entry = data["races"].get(key, {})
            if name is not None:
                entry["name"] = name.strip()[:NAME_MAX]
            data["races"][key] = {k: v for k, v in entry.items() if v}
        else:
            data["races"].pop(key, None)
        save(data)
        return data["races"]


def put_goal(goal: dict) -> list[dict]:
    """Ajoute un objectif, ou remplace celui qui a le même identifiant."""
    clean = {
        "id": goal.get("id") or secrets.token_hex(4),
        "name": goal["name"].strip()[:NAME_MAX],
        "date": date.fromisoformat(goal["date"]).isoformat(),
        "distance_km": float(goal["distance_km"]),
        "d_plus_m": float(goal["d_plus_m"]) if goal.get("d_plus_m") else None,
        "main": bool(goal.get("main")),
        "reference": int(goal["reference"]) if goal.get("reference") else None,
    }
    with _lock:
        data = load()
        goals = [g for g in data["goals"] if g["id"] != clean["id"]]
        if clean["main"]:  # un seul objectif principal
            for g in goals:
                g["main"] = False
        data["goals"] = sorted([*goals, clean], key=lambda g: g["date"])
        save(data)
        return data["goals"]


def delete_goal(goal_id: str) -> list[dict]:
    with _lock:
        data = load()
        data["goals"] = [g for g in data["goals"] if g["id"] != goal_id]
        save(data)
        return data["goals"]


def set_scale(scale: dict) -> None:
    """Fige l'échelle du radar : les valeurs qui valent 0 et 100 sur chaque axe ne bougent plus ensuite.
    L'objectif long terme déjà enregistré (scale.goal) est gardé."""
    with _lock:
        data = load()
        kept = (data.get("scale") or {}).get("goal")
        data["scale"] = {**scale, **({"goal": kept} if kept else {})}
        save(data)


def set_lan(enabled: bool) -> dict:
    """Autorise ou coupe l'accès depuis le réseau local. Couper annule le jeton : les téléphones devront rescanner."""
    with _lock:
        data = load()
        token = data["lan"].get("token")
        data["lan"] = {"enabled": enabled, "token": (token or secrets.token_urlsafe(24)) if enabled else None}
        save(data)
        return data["lan"]
