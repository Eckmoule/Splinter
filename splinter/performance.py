"""Scores de performance, records, équipement, profil et détail des dernières nuits (Garmin Connect).

- `garmin_series` : séries datées (endurance, côte, temps prédits, âge de forme) ;
- `profile`       : dernières valeurs connues (records, chaussures, seuil, profil), table créée par health ;
- `sleep_detail`  : phases, FC et HRV minute par minute des dernières nuits.

Chaque famille est récupérée séparément : une donnée indisponible n'empêche pas les autres.
"""

import json
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone

from garminconnect import Garmin, GarminConnectConnectionError, GarminConnectTooManyRequestsError

from splinter import health

REQUEST_PAUSE_S = 0.25
MAX_RANGE_DAYS = 360     # limite d'un an par requête
FITNESS_AGE_STEP = 7     # âge de forme : un relevé par semaine
SLEEP_NIGHTS = 14        # nuits détaillées

SCHEMA = """
CREATE TABLE IF NOT EXISTS garmin_series (
    kind   TEXT NOT NULL,   -- endurance, hill, prediction, fitness_age
    date   TEXT NOT NULL,
    value  TEXT NOT NULL,   -- JSON
    PRIMARY KEY (kind, date)
);
CREATE TABLE IF NOT EXISTS sleep_detail (
    date        TEXT PRIMARY KEY,   -- jour du réveil
    value       TEXT NOT NULL,      -- JSON : début, fin, phases, FC, HRV
    fetched_at  TEXT NOT NULL
);
"""

SLEEP_STAGES = {0: "deep", 1: "light", 2: "rem", 3: "awake"}


def _put(db: sqlite3.Connection, kind: str, day: str, value: dict) -> None:
    db.execute("INSERT OR REPLACE INTO garmin_series (kind, date, value) VALUES (?, ?, ?)",
               (kind, day, json.dumps(value, separators=(",", ":"))))


def _put_profile(db: sqlite3.Connection, key: str, value) -> None:
    db.execute("INSERT OR REPLACE INTO profile (key, raw_json, fetched_at) VALUES (?, ?, ?)",
               (key, json.dumps(value, ensure_ascii=False), datetime.now().isoformat(timespec="seconds")))


def _start(db: sqlite3.Connection, kind: str, since: date, overlap_days: int) -> date:
    last = db.execute("SELECT MAX(date) FROM garmin_series WHERE kind=?", (kind,)).fetchone()[0]
    return max(since, date.fromisoformat(last) - timedelta(days=overlap_days)) if last else since


def _ranges(start: date, end: date):
    while start <= end:
        stop = min(start + timedelta(days=MAX_RANGE_DAYS), end)
        yield start.isoformat(), stop.isoformat()
        start = stop + timedelta(days=1)


def _endurance(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    for a, b in _ranges(_start(db, "endurance", since, 14), date.today()):
        data = api.get_endurance_score(a, b) or {}
        for day, g in (data.get("groupMap") or {}).items():
            if g.get("groupAverage"):
                _put(db, "endurance", day, {"avg": g["groupAverage"], "max": g.get("groupMax")})
        dto = data.get("enduranceScoreDTO") or {}
        if dto.get("overallScore"):
            levels = {k.removeprefix("classificationLowerLimit").lower(): v for k, v in dto.items()
                      if k.startswith("classificationLowerLimit")}
            _put_profile(db, "endurance_score", {"score": dto["overallScore"], "date": dto.get("calendarDate"),
                                                 "levels": levels})
        time.sleep(REQUEST_PAUSE_S)


def _hill(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    for a, b in _ranges(_start(db, "hill", since, 7), date.today()):
        for h in (api.get_hill_score(a, b) or {}).get("hillScoreDTOList") or []:
            if h.get("overallScore"):
                _put(db, "hill", h["calendarDate"], {"overall": h["overallScore"], "strength": h.get("strengthScore"),
                                                     "endurance": h.get("enduranceScore")})
        time.sleep(REQUEST_PAUSE_S)


def _predictions(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    for a, b in _ranges(_start(db, "prediction", since, 7), date.today()):
        for p in api.get_race_predictions(a, b, "daily") or []:
            if p.get("time5K"):
                _put(db, "prediction", p["calendarDate"], {"5k": p["time5K"], "10k": p.get("time10K"),
                                                           "half": p.get("timeHalfMarathon"),
                                                           "marathon": p.get("timeMarathon")})
        time.sleep(REQUEST_PAUSE_S)


def _fitness_age(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    start = _start(db, "fitness_age", since, 0)
    today = date.today()
    days = [start + timedelta(days=i) for i in range(0, (today - start).days + 1, FITNESS_AGE_STEP)]
    for d in days:
        f = api.get_fitnessage_data(d.isoformat()) or {}
        if f.get("fitnessAge"):
            _put(db, "fitness_age", d.isoformat(), {"age": round(f["fitnessAge"], 1), "real": f.get("chronologicalAge"),
                                                    "best": round(f.get("achievableFitnessAge") or 0, 1) or None})
        time.sleep(REQUEST_PAUSE_S)
    latest = api.get_fitnessage_data((today - timedelta(days=1)).isoformat())
    if latest:
        _put_profile(db, "fitness_age", latest)


def _records(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    _put_profile(db, "personal_records", api.get_personal_record() or [])


def _gear(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    social = api.connectapi("/userprofile-service/socialProfile") or {}
    shoes = []
    for g in api.get_gear(str(social.get("profileId"))) or []:
        stats = api.get_gear_stats(g["uuid"]) or {}
        shoes.append({
            "name": g.get("displayName") or g.get("customMakeModel") or g.get("gearModelName"),
            "type": g.get("gearTypeName"), "status": g.get("gearStatusName"), "since": (g.get("dateBegin") or "")[:10],
            "retired": (g.get("dateEnd") or "")[:10] or None, "max_m": g.get("maximumMeters"),
            "distance_m": stats.get("totalDistance"), "runs": stats.get("totalActivities"),
        })
        time.sleep(REQUEST_PAUSE_S)
    _put_profile(db, "gear", shoes)


def _threshold(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    data = api.get_lactate_threshold() or {}
    speed, power = data.get("speed_and_heart_rate") or {}, data.get("power") or {}
    _put_profile(db, "lactate_threshold", {
        "hr": speed.get("heartRate"), "date": (speed.get("calendarDate") or "")[:10],
        # Garmin renvoie une vitesse divisée par 10 (0,31666 pour 3,1666 m/s)
        "speed_ms": round(speed["speed"] * 10, 3) if speed.get("speed") else None,
        "ftp_w": power.get("functionalThresholdPower"),
    })


def _user(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    data = (api.connectapi("/userprofile-service/userprofile/user-settings") or {}).get("userData") or {}
    _put_profile(db, "user", {"height_cm": data.get("height"), "weight_kg": (data.get("weight") or 0) / 1000 or None,
                              "birth_date": data.get("birthDate"), "vo2max": data.get("vo2MaxRunning")})


def _ms(stamp) -> int:
    """Horodatage GMT en millisecondes, donné en texte ou déjà en nombre."""
    if isinstance(stamp, (int, float)):
        return int(stamp)
    return int(datetime.fromisoformat(stamp[:19]).replace(tzinfo=timezone.utc).timestamp() * 1000)


def _night(api: Garmin, day: str) -> dict | None:
    data = api.get_sleep_data(day) or {}
    dto = data.get("dailySleepDTO") or {}
    start, start_local = dto.get("sleepStartTimestampGMT"), dto.get("sleepStartTimestampLocal")
    if not start or not data.get("sleepLevels"):
        return None
    minute = lambda stamp: round((_ms(stamp) - start) / 60000)  # noqa: E731
    stages = [[minute(x["startGMT"]), minute(x["endGMT"]), SLEEP_STAGES.get(int(x["activityLevel"]), "light")]
              for x in data["sleepLevels"]]
    series = lambda key: [[minute(x["startGMT"]), round(x["value"])] for x in data.get(key) or []  # noqa: E731
                          if x.get("value") is not None]
    return {"start_local_ms": start_local, "minutes": stages[-1][1], "stages": stages,
            "hr": series("sleepHeartRate"), "hrv": series("hrvData"), "restless": data.get("restlessMomentsCount")}


def _nights(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    known = {r[0] for r in db.execute("SELECT date FROM sleep_detail")}
    today = date.today()
    for i in range(SLEEP_NIGHTS):
        d = (today - timedelta(days=i)).isoformat()
        if d in known and i > 1:
            continue
        night = _night(api, d)
        if night:
            db.execute("INSERT OR REPLACE INTO sleep_detail (date, value, fetched_at) VALUES (?, ?, ?)",
                       (d, json.dumps(night, separators=(",", ":")), datetime.now().isoformat(timespec="seconds")))
        time.sleep(REQUEST_PAUSE_S)
    # on ne garde que les dernières nuits : le détail est volumineux, les durées par phase sont dans daily_health
    db.execute("DELETE FROM sleep_detail WHERE date < ?", ((today - timedelta(days=SLEEP_NIGHTS * 2)).isoformat(),))


FAMILIES = [
    ("score d'endurance", _endurance), ("score de côte", _hill), ("temps prédits", _predictions),
    ("âge de forme", _fitness_age), ("records", _records), ("chaussures", _gear), ("seuil", _threshold),
    ("profil", _user), ("détail des nuits", _nights),
]


def sync(api: Garmin, db: sqlite3.Connection, since: date) -> None:
    health.init_schema(db)
    db.executescript(SCHEMA)
    ok = []
    for label, fetch in FAMILIES:
        try:
            fetch(api, db, since)
            db.commit()
            ok.append(label)
        except GarminConnectTooManyRequestsError:
            print("Limite de requêtes Garmin atteinte : scores et records complétés à la prochaine synchro.")
            break
        except (GarminConnectConnectionError, KeyError, TypeError, ValueError) as e:
            db.rollback()
            print(f"  {label} : indisponible ({type(e).__name__} {e})")
    print(f"Scores et records : {', '.join(ok) or 'aucun'}")
