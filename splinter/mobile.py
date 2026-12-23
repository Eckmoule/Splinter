"""Copie en lecture seule du dashboard, publiée sur Cloudflare (Workers, fichiers statiques) pour la consulter hors de chez soi.

Usage (depuis le dossier Splinter) :
    python -m splinter.mobile              # fabrique la copie puis la publie
    python -m splinter.mobile --no-deploy  # fabrique seulement (Data/mobile/site)

La copie = l'interface compilée (web/dist) + toutes les réponses de l'API figées en fichiers JSON
(api/cockpit.json, api/sortie/123.json…). L'interface la reconnaît à sa balise « splinter-snapshot »
et passe en lecture seule.

Réglage, privé : Data/mobile.json = {"project": "<nom du Worker Cloudflare>"}. Sans ce fichier,
rien n'est publié. La publication passe par `npx wrangler deploy` (configuration écrite dans
Data/mobile/wrangler.json), avec la connexion Cloudflare ouverte une fois sur ce PC par
`npx wrangler login`. Le site doit être protégé par Cloudflare Access (réglages du Worker) :
il contient toutes les données.
"""

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from splinter import sync_state
from splinter.config import DATA_DIR, DB_PATH, REPO_DIR

CONFIG = DATA_DIR / "mobile.json"
SITE = DATA_DIR / "mobile" / "site"
WEB_DIST = REPO_DIR / "web" / "dist"
WRANGLER = "wrangler@4"

# page des adresses inconnues : l'API absente de la copie répond 404, pas l'interface
NOT_FOUND = "<!doctype html><meta charset=utf-8><title>Introuvable</title><p>Introuvable.</p>"
HEADERS = """/*
  X-Robots-Tag: noindex, nofollow
  Referrer-Policy: no-referrer
/api/*
  Cache-Control: no-cache
/
  Cache-Control: no-cache
/index.html
  Cache-Control: no-cache
"""


def config() -> dict | None:
    try:
        data = json.loads(CONFIG.read_text("utf-8"))
    except FileNotFoundError:
        return None
    return data if data.get("project") else None


def _dump(path: Path, data) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(body)
    return len(body)


def _sync_status() -> dict:
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=15) as db:
        last_run = db.execute("SELECT MAX(start_time) FROM activities").fetchone()[0]
        last_day = db.execute("SELECT MAX(date) FROM daily_health").fetchone()[0]
    return {**sync_state.read_state(), "running": False, "last_run": last_run, "last_health_day": last_day}


def build(out: Path = SITE) -> Path:
    """Fabrique la copie dans `out` (remplacée en entier)."""
    from splinter.api import cockpit, evolution, odyssey, runs, store, territory, wellness
    from splinter.api import plan as training

    if not (WEB_DIST / "index.html").is_file():
        raise RuntimeError("Interface non compilée : lancer `npm run build` dans web/.")
    s = store.get()
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(WEB_DIST, tmp)

    api = tmp / "api"
    size = 0
    for name, page in [("cockpit", cockpit.build), ("odyssee", odyssey.build), ("evolution", evolution.build),
                       ("missions", runs.build), ("territoire", territory.build), ("sante", wellness.build)]:
        size += _dump(api / f"{name}.json", page(s))
    for metric in ("hr", "stress", "bb"):
        size += _dump(api / "paysage" / f"{metric}.json", wellness.landscape(s, metric))
    for activity_id in s.by_id:
        size += _dump(api / "sortie" / f"{activity_id}.json", runs.detail(s, activity_id))
    day = s.first_day
    while day <= s.today:
        size += _dump(api / "journee" / f"{day.isoformat()}.json", wellness.day(s, day.isoformat()))
        day += timedelta(days=1)
    try:
        size += _dump(api / "plan.json", training.build(s))
        renfo = training.load_renfo()
        if renfo is not None:
            size += _dump(api / "renfo.json", renfo)
    except training.PlanError as e:
        print(f"Copie mobile : plan ignoré ({e})")
    size += _dump(api / "sync.json", _sync_status())

    stamp = datetime.now().isoformat(timespec="minutes")
    index = tmp / "index.html"
    index.write_text(index.read_text("utf-8").replace("<head>", f'<head>\n    <meta name="splinter-snapshot" content="{stamp}">', 1), "utf-8")
    (tmp / "404.html").write_text(NOT_FOUND, "utf-8")
    (tmp / "_headers").write_text(HEADERS, "utf-8")

    count = sum(1 for _ in api.rglob("*.json"))
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    print(f"Copie mobile : {count} fichiers de données ({size / 1e6:.1f} Mo) dans {out}")
    return out


def deploy(site: Path, project: str) -> None:
    """Publie `site` sur Cloudflare (seuls les fichiers modifiés sont envoyés)."""
    npx = shutil.which("npx")
    if not npx:
        raise RuntimeError("npx introuvable : installer Node.js.")
    # configuration explicite, hors du dépôt : sans elle, wrangler « configure » le projet web/ de lui-même
    conf = site.parent / "wrangler.json"
    conf.write_text(json.dumps({
        "name": project, "compatibility_date": "2026-12-01",
        "assets": {"directory": f"./{site.name}", "not_found_handling": "404-page"},
        "workers_dev": True, "preview_urls": False,  # une seule adresse, celle protégée par Access
    }, indent=2), "utf-8")
    cmd = [npx, "--yes", WRANGLER, "deploy", "--config", str(conf)]
    done = subprocess.run(cmd, cwd=site.parent, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=900,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-6:])
    if done.returncode:
        raise RuntimeError(f"échec de la publication :\n{tail}")
    print(f"Copie mobile publiée sur Cloudflare ({project}).")


def publish() -> None:
    """Appelé après chaque synchro : ne fait rien tant que Data/mobile.json n'existe pas."""
    cfg = config()
    if not cfg:
        return
    try:
        deploy(build(), cfg["project"])
    except Exception as e:  # noqa: BLE001 - la synchro elle-même a réussi
        print(f"Copie mobile : {type(e).__name__} : {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-deploy", action="store_true", help="fabriquer la copie sans la publier")
    args = parser.parse_args()
    site = build()
    if args.no_deploy:
        return
    cfg = config()
    if not cfg:
        sys.exit(f"Rien à publier : créer {CONFIG} avec le nom du Worker Cloudflare.")
    deploy(site, cfg["project"])


if __name__ == "__main__":
    main()
