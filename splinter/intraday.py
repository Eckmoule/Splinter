"""Courbes sur 24 h (FC, stress, Body Battery), une ligne compacte par jour.

Garmin renvoie une mesure toutes les 2 à 3 minutes ; on garde la moyenne par tranches de 5 minutes,
soit 288 valeurs par jour et par courbe, stockées sur un octet chacune (255 : pas de mesure).
Deux requêtes par jour : l'historique est rempli une fois, puis seuls les derniers jours sont relus.

Garmin archive ces courbes après quelques mois : elles reviennent vides tant qu'on n'a pas demandé leur
rappel (ce que fait aussi le site Garmin Connect quand on ouvre une ancienne journée). Garmin n'accepte
qu'une trentaine de rappels par jour : l'historique se complète donc un peu à chaque synchro.
"""

import sqlite3
import time
from datetime import date, datetime, timedelta, timezone

from garminconnect import Garmin, GarminConnectConnectionError, GarminConnectTooManyRequestsError

BINS = 288
BIN_MS = 5 * 60 * 1000
MISSING = 255
RECENT_DAYS = 3          # jours récents toujours relus (la montre complète la journée à chaque synchro)
REQUEST_PAUSE_S = 0.2
MAX_CONSECUTIVE_ERRORS = 10
RECALL_WAIT_S = 12       # délai de mise à disposition d'une journée rappelée
RECALL_TRIES = 3         # au-delà, la journée est considérée sans mesure
RECALL_PER_SYNC = 40     # journées archivées demandées au plus par synchro (le quota Garmin arrête avant)

SCHEMA = """
CREATE TABLE IF NOT EXISTS intraday (
    date        TEXT PRIMARY KEY,   -- 'YYYY-MM-DD', heure locale
    hr          BLOB,               -- 288 octets (tranches de 5 min), 255 = pas de mesure
    stress      BLOB,
    bb          BLOB,               -- Body Battery
    fetched_at  TEXT NOT NULL,
    tries       INTEGER NOT NULL DEFAULT 0   -- rappels demandés pour une journée archivée
);
"""


def init_schema(db: sqlite3.Connection) -> None:
    db.executescript(SCHEMA)
    if "tries" not in {r[1] for r in db.execute("PRAGMA table_info(intraday)")}:
        db.execute("ALTER TABLE intraday ADD COLUMN tries INTEGER NOT NULL DEFAULT 0")


def _epoch_ms(stamp: str) -> int:
    """'2026-01-31T23:00:00.0' (GMT) -> millisecondes."""
    return int(datetime.fromisoformat(stamp[:19]).replace(tzinfo=timezone.utc).timestamp() * 1000)


def to_bins(values: list, start_ms: int, index: int = 1) -> bytes | None:
    """[[horodatage ms, ..., valeur], ...] -> 288 octets ; None si aucune mesure valide."""
    sums, counts = [0.0] * BINS, [0] * BINS
    for row in values or []:
        v = row[index] if len(row) > index else None
        if v is None or v < 0:  # valeurs négatives : mouvement ou montre non portée
            continue
        i = (row[0] - start_ms) // BIN_MS
        if 0 <= i < BINS:
            sums[i] += v
            counts[i] += 1
    if not any(counts):
        return None
    return bytes(min(MISSING - 1, round(s / c)) if c else MISSING for s, c in zip(sums, counts))


def _bb_index(payload: dict) -> int:
    for d in payload.get("bodyBatteryValueDescriptorsDTOList") or []:
        if d.get("bodyBatteryValueDescriptorKey") == "bodyBatteryLevel":
            return d["bodyBatteryValueDescriptorIndex"]
    return 2


def fetch_day(api: Garmin, day: str) -> tuple[bytes | None, bytes | None, bytes | None]:
    hr = stress = bb = None
    h = api.get_heart_rates(day) or {}
    if h.get("heartRateValues") and h.get("startTimestampGMT"):
        hr = to_bins(h["heartRateValues"], _epoch_ms(h["startTimestampGMT"]))
    time.sleep(REQUEST_PAUSE_S)
    s = api.get_all_day_stress(day) or {}
    if s.get("startTimestampGMT"):
        start = _epoch_ms(s["startTimestampGMT"])
        stress = to_bins(s.get("stressValuesArray"), start)
        bb = to_bins(s.get("bodyBatteryValuesArray"), start, _bb_index(s))
    return hr, stress, bb


def sync(api: Garmin, db: sqlite3.Connection, since: date) -> int:
    """Complète les jours manquants depuis `since`, du plus récent au plus ancien."""
    init_schema(db)
    today = date.today()
    known = {r[0] for r in db.execute("SELECT date FROM intraday")}
    recent = (today - timedelta(days=RECENT_DAYS - 1)).isoformat()
    days = [(today - timedelta(days=i)).isoformat() for i in range((today - since).days + 1)]
    todo = [d for d in days if d not in known or d >= recent]
    if len(todo) > RECENT_DAYS:
        print(f"Courbes 24 h : {len(todo)} jours à récupérer ...")
    done = errors = 0
    for d in todo:
        try:
            hr, stress, bb = fetch_day(api, d)
            errors = 0
        except GarminConnectTooManyRequestsError:
            print("Limite de requêtes Garmin atteinte : les courbes seront complétées à la prochaine synchro.")
            break
        except GarminConnectConnectionError as e:
            errors += 1
            print(f"  {d} : courbes indisponibles ({e})")  # non enregistré : retenté la prochaine fois
            if errors >= MAX_CONSECUTIVE_ERRORS:
                print("Trop d'erreurs consécutives, arrêt.")
                break
            continue
        db.execute("INSERT OR REPLACE INTO intraday (date, hr, stress, bb, fetched_at) VALUES (?, ?, ?, ?, ?)",
                   (d, hr, stress, bb, _now()))
        done += 1
        if done % 25 == 0:
            db.commit()
        if done % 100 == 0:
            print(f"  {done}/{len(todo)}")
        time.sleep(REQUEST_PAUSE_S)
    db.commit()
    return done + recall(api, db)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def recall(api: Garmin, db: sqlite3.Connection, limit: int = RECALL_PER_SYNC) -> int:
    """Rappelle puis relit les journées archivées : vides, alors que la montre a bien mesuré la FC ce jour-là."""
    init_schema(db)
    todo = [r[0] for r in db.execute(
        """SELECT i.date FROM intraday i JOIN daily_health h USING (date)
           WHERE i.hr IS NULL AND i.tries < ? AND h.max_hr IS NOT NULL AND i.date < date('now', '-5 day')
           ORDER BY i.date DESC LIMIT ?""", (RECALL_TRIES, limit))]
    accepted, found = [], 0
    try:
        for d in todo:
            if (api.request_reload(d) or {}).get("status") == "DENIED":  # quota du jour atteint
                break
            accepted.append(d)
            time.sleep(REQUEST_PAUSE_S)
        if not accepted:
            return 0
        time.sleep(RECALL_WAIT_S)
        for d in accepted:
            hr, stress, bb = fetch_day(api, d)
            db.execute("UPDATE intraday SET hr=?, stress=?, bb=?, fetched_at=?, tries=tries+1 WHERE date=?",
                       (hr, stress, bb, _now(), d))
            found += hr is not None
            time.sleep(REQUEST_PAUSE_S)
    except (GarminConnectTooManyRequestsError, GarminConnectConnectionError) as e:
        print(f"  rappel des archives interrompu ({e}) : suite à la prochaine synchro")
    finally:
        db.commit()
    left = db.execute("""SELECT COUNT(*) FROM intraday i JOIN daily_health h USING (date)
                         WHERE i.hr IS NULL AND i.tries < ? AND h.max_hr IS NOT NULL""", (RECALL_TRIES,)).fetchone()[0]
    print(f"Courbes 24 h archivées : {found} jour(s) retrouvé(s), {left} restant(s) pour les prochaines synchros")
    return found
