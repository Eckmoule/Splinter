"""Séances du plan envoyées sur la montre : un entraînement Garmin Connect par séance, posé au calendrier à sa date.

C'est le seul endroit de Splinter qui écrit dans Garmin Connect. Il ne modifie que les entraînements qu'il a créés
(retrouvés dans montre_envois.json) et ne supprime rien d'autre que ses propres dates au calendrier.

Fichiers, dans Data/plan (hors dépôt) :

- montre.json : le découpage des séances, par identifiant de séance du plan (« s2-mer » = semaine 2, mercredi) :

      {"s2-mer": {"name": "6 x 1 min", "steps": [
          {"warmup": "15:00"},
          {"repeat": 6, "steps": [{"run": "1:00", "pace": ["5:20", "5:30"]}, {"recover": "1:30"}]},
          {"cooldown": "reste"}]}}

  Durées en min:s, allures en min:s par km. « reste » complète jusqu'à la durée prévue dans le plan.
- montre_envois.json : ce qui a été envoyé (écrit par ce module).

    python -m splinter.watch s2-mer          # montre le découpage, n'envoie rien
    python -m splinter.watch s2-mer --send   # crée ou met à jour l'entraînement et sa date
"""

import argparse
import json
import sys
from datetime import date

from garminconnect import workout as gw

from splinter.api import plan as training
from splinter.config import DATA_DIR

STEPS_FILE = DATA_DIR / "plan" / "montre.json"
SENT_FILE = DATA_DIR / "plan" / "montre_envois.json"
RUNNING = {"sportTypeId": gw.SportType.RUNNING, "sportTypeKey": "running", "displayOrder": 1}
REST = "reste"
KINDS = {"warmup": "Échauffement", "run": "Course", "recover": "Récup", "cooldown": "Retour au calme"}


class WatchError(ValueError):
    """Séance absente, découpage illisible ou envoi incohérent."""


def _seconds(text: str) -> int:
    try:
        minutes, seconds = text.split(":")
        out = int(minutes) * 60 + int(seconds)
    except (AttributeError, ValueError):
        raise WatchError(f"durée ou allure illisible : {text!r} (attendu min:s)") from None
    if out <= 0:
        raise WatchError(f"durée ou allure nulle : {text!r}")
    return out


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _kind(step: dict) -> str:
    found = [k for k in KINDS if k in step]
    if len(found) != 1:
        raise WatchError(f"étape illisible : {step}")
    return found[0]


def _total(steps: list[dict]) -> int:
    """Durée des étapes, sans celle qui vaut « reste »."""
    out = 0
    for x in steps:
        if "repeat" in x:
            out += x["repeat"] * _total(x["steps"])
        elif x[_kind(x)] != REST:
            out += _seconds(x[_kind(x)])
    return out


def resolve(steps: list[dict], minutes: int) -> list[dict]:
    """Remplace « reste » par le temps qui manque pour atteindre la durée du plan, et contrôle le total."""
    holes = [x for x in steps if "repeat" not in x and x[_kind(x)] == REST]
    left = minutes * 60 - _total(steps)
    if len(holes) > 1 or (holes and left <= 0) or (not holes and left):
        raise WatchError(f"le découpage ne tombe pas sur les {minutes} min du plan (écart : {left} s)")
    return [{**x, _kind(x): _clock(left)} if x in holes else x for x in steps]


def _garmin_steps(steps: list[dict], order: int = 1) -> tuple[list, int]:
    """Étapes au format Garmin. L'ordre est continu, y compris dans les répétitions."""
    out = []
    for x in steps:
        if "repeat" in x:
            inner, after = _garmin_steps(x["steps"], order + 1)
            out.append(gw.create_repeat_group(x["repeat"], inner, order))
            order = after
            continue
        kind = _kind(x)
        seconds = float(_seconds(x[kind]))
        if kind == "warmup":
            out.append(gw.create_warmup_step(seconds, order))
        elif kind == "cooldown":
            out.append(gw.create_cooldown_step(seconds, order))
        elif kind == "recover":
            out.append(gw.create_recovery_step(seconds, order))
        elif x.get("pace"):
            slow, fast = sorted((1000 / _seconds(p) for p in x["pace"]))
            out.append(gw.create_targeted_interval_step(seconds, order, gw.PaceTarget(lower_limit=slow, upper_limit=fast)))
        else:
            out.append(gw.create_interval_step(seconds, order))
        order += 1
    return out, order


def build(session: dict, spec: dict) -> tuple[dict, list[dict]]:
    """(entraînement à envoyer, étapes lisibles)."""
    steps = resolve(spec["steps"], session["minutes"])
    items, _ = _garmin_steps(steps)
    out = gw.RunningWorkout(
        workoutName=f"S{session['week']} {spec['name']}", sportType=RUNNING, estimatedDurationInSecs=session["minutes"] * 60,
        description=session["text"],
        workoutSegments=[gw.WorkoutSegment(segmentOrder=1, sportType=RUNNING, workoutSteps=items)])
    return out.to_dict(), steps


def describe(steps: list[dict], indent: str = "  ") -> list[str]:
    out = []
    for x in steps:
        if "repeat" in x:
            out += [f"{indent}{x['repeat']} fois :", *describe(x["steps"], indent + "  ")]
        else:
            pace = f", entre {x['pace'][0]} et {x['pace'][1]}/km" if x.get("pace") else ""
            out.append(f"{indent}{KINDS[_kind(x)]} {x[_kind(x)]}{pace}")
    return out


def _read(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _remember(sid: str, entry: dict) -> None:
    sent = {**_read(SENT_FILE), sid: entry}
    tmp = SENT_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(sent, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(SENT_FILE)


def _shape(steps: list[dict]) -> list:
    """Ce qui compte dans un entraînement relu chez Garmin : type, durée, allure, répétitions."""
    out = []
    for x in steps:
        if x.get("numberOfIterations"):
            out.append((x["numberOfIterations"], _shape(x["workoutSteps"])))
        else:
            out.append((x["stepType"]["stepTypeKey"], round(x["endConditionValue"]),
                        *(round(x[k], 2) if x.get(k) else None for k in ("targetValueOne", "targetValueTwo"))))
    return out


def send(api, sid: str, session: dict, workout: dict) -> dict:
    """Crée (ou met à jour) l'entraînement, le pose à sa date, puis relit ce que Garmin a gardé."""
    known = _read(SENT_FILE).get(sid) or {}
    wid = known.get("workout_id")
    if wid:
        api.update_workout(wid, workout)
    else:
        wid = api.upload_workout(workout)["workoutId"]
        known = {"workout_id": wid}
        _remember(sid, known)  # noté tout de suite : un nouvel essai ne crée pas de doublon
    if known.get("date") != session["date"]:
        if known.get("schedule_id"):
            api.unschedule_workout(known["schedule_id"])
            known = {"workout_id": wid}
            _remember(sid, known)
        placed = api.schedule_workout(wid, session["date"])
        known = {"workout_id": wid, "schedule_id": placed["workoutScheduleId"], "date": session["date"]}
        _remember(sid, known)
    back = api.get_workout_by_id(wid)
    want = _shape(workout["workoutSegments"][0]["workoutSteps"])
    got = _shape(back["workoutSegments"][0]["workoutSteps"])
    if want != got:
        raise WatchError(f"Garmin n'a pas gardé les mêmes étapes.\n  envoyé : {want}\n  relu : {got}")
    return known


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Envoie des séances du plan sur la montre, via Garmin Connect")
    parser.add_argument("sessions", nargs="+", help="identifiants des séances, par exemple s2-mer")
    parser.add_argument("--send", action="store_true", help="envoie vraiment (sinon : affiche seulement)")
    args = parser.parse_args()

    plan = training.load_plan()
    if not plan:
        raise WatchError("pas de plan (Data/plan/plan.json)")
    planned = {x["id"]: x for x in training._sessions(plan)}
    specs = _read(STEPS_FILE)
    ready = []
    for sid in args.sessions:
        if sid not in planned or sid not in specs:
            raise WatchError(f"{sid} : absente {'du plan' if sid not in planned else 'de ' + STEPS_FILE.name}")
        session = planned[sid]
        if session["date"] < date.today().isoformat():
            raise WatchError(f"{sid} : la date ({session['date']}) est passée")
        workout, steps = build(session, specs[sid])
        print(f"\n{session['date']}  {workout['workoutName']}  ({session['minutes']} min)\n  plan : {session['text']}")
        print("\n".join(describe(steps)))
        ready.append((sid, session, workout))
    if not args.send:
        print("\nRien n'a été envoyé (ajouter --send).")
        return

    from splinter.garmin_client import connect

    api = connect()
    for sid, session, workout in ready:
        known = send(api, sid, session, workout)
        print(f"Envoyée : {workout['workoutName']}, au calendrier le {known['date']}, relue sans différence.")


if __name__ == "__main__":
    try:
        main()
    except (WatchError, training.PlanError) as e:
        sys.exit(f"Erreur : {e}")
