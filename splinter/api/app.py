"""API locale du dashboard : lit Data/garmin.db (lecture seule) et sert l'interface web compilée.

Une page de l'interface = un point d'accès (cockpit, odyssee, evolution, missions, territoire, sante),
calculé une fois puis gardé en mémoire tant que la base et les réglages ne changent pas.
"""

import json
import mimetypes
import os
import sqlite3
import subprocess
import sys
from datetime import date, datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Path, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware

from splinter import server, sync_state, windows
from splinter.api import access, cockpit, evolution, odyssey, runs, settings, store, territory, wellness
from splinter.api import plan as training
from splinter.config import DB_PATH, REPO_DIR

WEB_DIST = REPO_DIR / "web" / "dist"
DEFAULT_PORT = 8050
# le registre de Windows ignore .mjs et peut associer .js à text/plain : le navigateur refuserait ces scripts
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/manifest+json", ".webmanifest")

app = FastAPI(title="Splinter", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2048, compresslevel=5)
app.add_middleware(BaseHTTPMiddleware, dispatch=access.guard)


def page(name: str, build) -> Response:
    """Réponse JSON d'une page, sérialisée une seule fois par version des données."""
    body = store.cached(name, lambda s: json.dumps(build(s), ensure_ascii=False, separators=(",", ":")).encode())
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})


# --- pages ----------------------------------------------------------------------------------------

@app.get("/api/cockpit")
def get_cockpit() -> Response:
    return page("cockpit", cockpit.build)


@app.get("/api/odyssee")
def get_odyssey() -> Response:
    return page("odyssee", odyssey.build)


@app.get("/api/evolution")
def get_evolution() -> Response:
    return page("evolution", evolution.build)


@app.get("/api/missions")
def get_missions() -> Response:
    return page("missions", runs.build)


@app.get("/api/territoire")
def get_territory() -> Response:
    return page("territoire", territory.build)


@app.get("/api/sante")
def get_wellness() -> Response:
    return page("sante", wellness.build)


@app.get("/api/journee/{iso}")
def get_day(iso: str = Path(pattern=r"^\d{4}-\d{2}-\d{2}$")) -> Response:
    try:
        date.fromisoformat(iso)
    except ValueError:
        raise HTTPException(404, "Date inconnue.") from None
    s = store.get()
    if not s.first_day.isoformat() <= iso <= s.today.isoformat():
        raise HTTPException(404, "Date hors de l'historique.")
    return page(f"journee-{iso}", lambda s: wellness.day(s, iso))


@app.get("/api/paysage/{metric}")
def get_landscape(metric: Literal["hr", "stress", "bb"]) -> Response:
    return page(f"paysage-{metric}", lambda s: wellness.landscape(s, metric))


@app.get("/api/sortie/{activity_id}")
def get_run(activity_id: int) -> Response:
    if activity_id not in store.get().by_id:
        raise HTTPException(404, "Sortie inconnue.")
    return page(f"sortie-{activity_id}", lambda s: runs.detail(s, activity_id))


# --- plan d'entraînement (calculé à chaque demande : les corrections s'affichent tout de suite) ------

def _plan() -> Response:
    try:
        data = training.build(store.get())
    except training.PlanError as e:
        raise HTTPException(500, str(e)) from None
    return Response(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), media_type="application/json",
                    headers={"Cache-Control": "no-store"})


def _edit(change) -> Response:
    """Applique une correction du plan, puis renvoie la page à jour."""
    try:
        change()
    except training.PlanError as e:
        raise HTTPException(422, str(e)) from None
    return _plan()


SESSION_ID = r"^s\d{1,2}-(lun|mar|mer|jeu|ven|sam|dim|we)(-\d{1,2})?$"


class SessionIn(BaseModel):
    status: Literal["auto", "done", "skipped"] = "auto"
    activity: int | None = None


class FreeIn(BaseModel):
    free: bool


class ExtraIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    type: Literal["renfo", "facile", "qualite", "longue", "test", "course", "autre"]
    minutes: int = Field(ge=1, le=600)
    title: str | None = Field(None, max_length=80)


class RenfoIn(BaseModel):
    week: int = Field(ge=1, le=60)
    minutes: int = Field(ge=0, le=300)
    done: dict[str, int] = Field(default_factory=dict, max_length=40)
    upper: str | None = Field(None, max_length=40)


@app.get("/api/plan")
def get_plan() -> Response:
    return _plan()


@app.get("/api/renfo")
def get_renfo() -> dict:
    try:
        data = training.load_renfo()
    except training.PlanError as e:
        raise HTTPException(500, str(e)) from None
    if data is None:
        raise HTTPException(404, "Aucune fiche de renfo.")
    return data


@app.put("/api/plan/seances/{sid}")
def put_plan_session(body: SessionIn, sid: str = Path(pattern=SESSION_ID)) -> Response:
    if body.activity is not None and body.activity not in store.get().by_id:
        raise HTTPException(404, "Activité inconnue.")
    return _edit(lambda: training.set_session(sid, body.status, body.activity))


@app.put("/api/plan/activites/{activity_id}")
def put_plan_activity(activity_id: int, body: FreeIn) -> Response:
    if activity_id not in store.get().by_id:
        raise HTTPException(404, "Activité inconnue.")
    return _edit(lambda: training.set_free(activity_id, body.free))


@app.post("/api/plan/ajouts")
def post_plan_extra(body: ExtraIn) -> Response:
    try:
        date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(422, "Date invalide.") from None
    return _edit(lambda: training.add_extra(body.date, body.type, body.minutes, body.title))


@app.delete("/api/plan/ajouts/{xid}")
def delete_plan_extra(xid: str = Path(pattern=r"^[0-9a-f]{8}$")) -> Response:
    return _edit(lambda: training.delete_extra(xid))


@app.post("/api/plan/renfo")
def post_plan_renfo(body: RenfoIn) -> Response:
    if any(not 0 <= v <= 10 for v in body.done.values()):
        raise HTTPException(422, "Nombre de séries invalide.")
    return _edit(lambda: training.log_renfo(body.week, date.today(), body.minutes, body.done, body.upper))


# --- réglages personnels --------------------------------------------------------------------------

class RaceIn(BaseModel):
    starred: bool
    name: str | None = Field(None, max_length=settings.NAME_MAX)


class GoalIn(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=settings.NAME_MAX)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    distance_km: float = Field(gt=0, le=500)
    d_plus_m: float | None = Field(None, ge=0, le=30000)
    main: bool = False
    reference: int | None = None


@app.put("/api/courses/{activity_id}")
def put_race(activity_id: int, body: RaceIn) -> dict:
    if activity_id not in store.get().by_id:
        raise HTTPException(404, "Sortie inconnue.")
    return {"races": settings.set_race(activity_id, body.starred, body.name)}


@app.put("/api/objectifs")
def put_goal(body: GoalIn) -> dict:
    try:
        return {"goals": settings.put_goal(body.model_dump())}
    except ValueError as e:
        raise HTTPException(422, f"Objectif invalide : {e}") from e


@app.delete("/api/objectifs/{goal_id}")
def remove_goal(goal_id: str) -> dict:
    return {"goals": settings.delete_goal(goal_id)}


# --- accès depuis le téléphone --------------------------------------------------------------------

class PairIn(BaseModel):
    token: str = Field(max_length=200)


class LanIn(BaseModel):
    enabled: bool


def _local_only(request: Request) -> None:
    if not access.is_local(request):
        raise HTTPException(403, "Réservé à ce PC.")


@app.get("/pair", response_class=HTMLResponse, include_in_schema=False)
def pair_page() -> str:
    return access.PAIR_PAGE


@app.get("/pair.js", include_in_schema=False)
def pair_script() -> Response:
    return Response(access.PAIR_SCRIPT, media_type="text/javascript")


@app.post("/api/pair")
def pair(request: Request, body: PairIn) -> Response:
    return access.pair(request, body.token)


@app.get("/api/lan")
def get_lan(request: Request) -> dict:
    _local_only(request)
    return access.lan_state(request.url.port or DEFAULT_PORT)


@app.post("/api/lan")
def set_lan(request: Request, body: LanIn) -> dict:
    """Ouvre ou coupe l'accès du téléphone : pare-feu (Windows demande l'accord), écoute, lancement avec la session."""
    _local_only(request)
    port = request.url.port or DEFAULT_PORT
    if body.enabled:
        if not getattr(app.state, "lan", False):
            raise HTTPException(409, "Ouvre Splinter avec son icône pour activer cet accès.")
        if not windows.allow_firewall(port):
            raise HTTPException(409, "Windows n'a pas reçu ton accord pour ouvrir la connexion. Recommence et accepte sa demande.")
    settings.set_lan(body.enabled)
    windows.set_autostart(body.enabled)
    return access.lan_state(port)


# --- lanceur (splinter.dashboard) -----------------------------------------------------------------

@app.get("/api/etat")
def get_state(request: Request) -> dict:
    """Un serveur Splinter tourne-t-il déjà, et avec quelle version du code ?"""
    _local_only(request)
    return {"app": "splinter", "version": server.VERSION}


@app.post("/api/arret")
def stop_server(request: Request) -> dict:
    _local_only(request)
    server.request_stop()
    return {"app": "splinter"}


# --- synchro Garmin depuis le dashboard -----------------------------------------------------------

@app.get("/api/sync")
def sync_status() -> dict:
    """Dernière synchro (réussie ou non), synchro en cours, données les plus récentes en base."""
    state = sync_state.read_state()
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=15) as db:
        last_run = db.execute("SELECT MAX(start_time) FROM activities").fetchone()[0]
        last_day = db.execute("SELECT MAX(date) FROM daily_health").fetchone()[0]
    return {**state, "running": sync_state.running_pid() is not None, "last_run": last_run, "last_health_day": last_day}


@app.post("/api/sync", status_code=202)
def start_sync() -> dict:
    """Lance `python -m splinter.sync` en arrière-plan (récupération Garmin + export Drive)."""
    if sync_state.running_pid():
        raise HTTPException(409, "Une synchro est déjà en cours.")
    sync_state.LOG_DIR.mkdir(parents=True, exist_ok=True)
    with sync_state.LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} — synchro lancée depuis le dashboard =====\n")
        log.flush()
        subprocess.Popen(  # le processus garde sa propre copie du journal
            [sys.executable, "-m", "splinter.sync"],
            cwd=REPO_DIR, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return {"started": True}


# --- interface compilée (web/dist), routage par ancre (#/page) côté client -------------------------

if (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    target = (WEB_DIST / path).resolve()
    if path and target.is_file() and WEB_DIST.resolve() in target.parents:
        return FileResponse(target)
    if path.startswith("api/"):
        raise HTTPException(404, "Adresse inconnue.")
    index = WEB_DIST / "index.html"
    if index.is_file():
        # toujours revalidé : après une recompilation, le navigateur charge les nouveaux fichiers
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return {"erreur": "Interface non compilée : lancer `python -m splinter.dashboard` (compile web/ au besoin)."}
