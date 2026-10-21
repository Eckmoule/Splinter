"""Météo des sorties : relevé Garmin de la station la plus proche, à l'heure du départ.

Garmin renvoie la température en °F et le vent en mph : conversion en °C et km/h à la lecture
(voir `parse`). Les réponses brutes sont gardées dans la table `activity_weather`.
"""

import json
import sqlite3
import time
from datetime import datetime

from garminconnect import Garmin, GarminConnectConnectionError, GarminConnectTooManyRequestsError

from splinter.fit_analysis import RUN_TYPES

REQUEST_PAUSE_S = 0.3

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity_weather (
    activity_id  INTEGER PRIMARY KEY,
    raw_json     TEXT,          -- réponse Garmin (NULL : pas de météo pour cette activité)
    fetched_at   TEXT NOT NULL
);
"""

CONDITIONS = {
    "clear": "dégagé", "sunny": "ensoleillé", "fair": "beau temps", "mostly clear": "plutôt dégagé",
    "partly cloudy": "partiellement nuageux", "mostly cloudy": "très nuageux", "cloudy": "nuageux",
    "overcast": "couvert", "fog": "brouillard", "mist": "brume", "haze": "brume", "drizzle": "bruine",
    "light rain": "pluie faible", "rain": "pluie", "heavy rain": "forte pluie", "showers": "averses",
    "rain showers": "averses", "thunderstorm": "orage", "thunderstorms": "orage", "snow": "neige",
    "light snow": "neige faible", "sleet": "neige fondue", "windy": "venteux", "hail": "grêle", "unknown": "",
}


def init_schema(db: sqlite3.Connection) -> None:
    db.executescript(SCHEMA)


def sync_weather(api: Garmin, db: sqlite3.Connection) -> int:
    """Récupère la météo des sorties qui n'en ont pas encore."""
    init_schema(db)
    placeholders = ",".join("?" * len(RUN_TYPES))
    todo = [r[0] for r in db.execute(
        f"""SELECT a.activity_id FROM activities a LEFT JOIN activity_weather w USING (activity_id)
            WHERE a.type_key IN ({placeholders}) AND w.activity_id IS NULL ORDER BY a.start_time DESC""",
        RUN_TYPES,
    )]
    if not todo:
        return 0
    print(f"Météo : {len(todo)} sortie(s) ...")
    done = 0
    for aid in todo:
        try:
            data = api.get_activity_weather(aid)
        except GarminConnectTooManyRequestsError:
            print("Limite de requêtes Garmin atteinte : la météo sera complétée à la prochaine synchro.")
            break
        except GarminConnectConnectionError as e:
            print(f"  {aid} : météo indisponible ({e})")  # non enregistrée : retentée la prochaine fois
            continue
        db.execute("INSERT OR REPLACE INTO activity_weather (activity_id, raw_json, fetched_at) VALUES (?, ?, ?)",
                   (aid, json.dumps(data) if data else None, datetime.now().isoformat(timespec="seconds")))
        done += 1
        if done % 50 == 0:
            db.commit()
        time.sleep(REQUEST_PAUSE_S)
    db.commit()
    return done


def parse(raw_json: str | None) -> dict:
    """Relevé Garmin -> température, ressenti, point de rosée (°C), humidité (%), vent (km/h), conditions."""
    if not raw_json:
        return {}
    w = json.loads(raw_json) or {}
    c = lambda f: round((f - 32) * 5 / 9, 1) if f is not None else None  # noqa: E731
    kmh = lambda mph: round(mph * 1.609) if mph is not None else None  # noqa: E731
    desc = ((w.get("weatherTypeDTO") or {}).get("desc") or "").strip()
    return {
        "temp_c": c(w.get("temp")),
        "feels_c": c(w.get("apparentTemp")),
        "dew_point_c": c(w.get("dewPoint")),
        "humidity_pct": w.get("relativeHumidity"),
        "wind_kmh": kmh(w.get("windSpeed")),
        "wind_dir": (w.get("windDirectionCompassPoint") or "").upper(),
        "conditions": CONDITIONS.get(desc.lower(), desc.lower()),
        "station": (w.get("weatherStationDTO") or {}).get("name"),
    }
