"""Ouvre le dashboard : python -m splinter.dashboard  (ou l'icône « Splinter » du bureau).

Compile l'interface web (web/) si elle n'existe pas ou si ses sources ont changé, démarre le serveur
local s'il ne tourne pas déjà, puis ouvre le dashboard dans sa propre fenêtre. Un serveur démarré avant
une modification du code est remplacé.

- `pythonw` (icône du bureau, ouverture de session) : sans console, journal dans Data/logs/dashboard.log.
  Le serveur reste en arrière-plan quand on ferme la fenêtre.
- `python` : dans le terminal, Ctrl+C pour arrêter.

Options :
  --install      créer l'icône « Splinter » sur le bureau
  --stop         arrêter le serveur qui tourne en arrière-plan
  --no-browser   démarrer le serveur sans ouvrir de fenêtre
  --no-build     ne pas compiler l'interface
  --local        ne jamais écouter sur le réseau local, même si l'accès du téléphone est activé
  --port 8050
"""

import argparse
import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

from splinter import server, windows
from splinter.config import REPO_DIR
from splinter.sync_state import LOG_DIR

WEB = REPO_DIR / "web"
DIST_INDEX = WEB / "dist" / "index.html"
SOURCES = ["src", "public", "index.html", "package.json", "vite.config.js"]
LOG_FILE = LOG_DIR / "dashboard.log"
MAX_LOG_BYTES = 500_000
CONSOLE = sys.stdout is not None  # None avec pythonw


def _needs_build() -> bool:
    if not DIST_INDEX.exists():
        return True
    built = DIST_INDEX.stat().st_mtime
    for name in SOURCES:
        p = WEB / name
        files = p.rglob("*") if p.is_dir() else [p]
        if any(f.is_file() and f.stat().st_mtime > built for f in files):
            return True
    return False


def build() -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm introuvable : installer Node.js (https://nodejs.org) pour compiler l'interface.")
    out = {} if CONSOLE else {"stdout": sys.stdout, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL,
                              "creationflags": windows.NO_WINDOW}
    try:
        if not (WEB / "node_modules").is_dir():
            print("Installation des dépendances de l'interface (npm install)...", flush=True)
            subprocess.run([npm, "install"], cwd=WEB, check=True, **out)
        print("Compilation de l'interface (npm run build)...", flush=True)
        subprocess.run([npm, "run", "build"], cwd=WEB, check=True, **out)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"La compilation de l'interface a échoué (code {e.returncode}).") from e


def _call(port: int, path: str, method: str = "GET") -> dict | None:
    """Interroge un serveur Splinter déjà lancé ; None s'il n'y en a pas."""
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/{path}", method=method)
    try:
        with urllib.request.urlopen(request, timeout=3) as answer:
            data = json.load(answer)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("app") == "splinter" else None


def _reserve(port: int) -> socket.socket | None:
    """Réserve l'adresse du dashboard ; None si elle est prise (interroger un port fermé prendrait 2 s)."""
    try:
        return server.bind("127.0.0.1", port)
    except OSError:
        return None


def _wait(step, seconds: float):
    """Répète `step` jusqu'à obtenir un résultat, au plus pendant `seconds`."""
    deadline = time.monotonic() + seconds
    while not (result := step()) and time.monotonic() < deadline:
        time.sleep(0.2)
    return result


def stop(port: int) -> socket.socket | None:
    """Arrête le serveur en arrière-plan et reprend son adresse ; None s'il n'y en avait pas."""
    return _wait(lambda: _reserve(port), 10) if _call(port, "arret", "POST") else None


def run(args) -> None:
    url = f"http://localhost:{args.port}/"
    show = None if args.no_browser else lambda: windows.open_window(url)

    if not args.no_build and _needs_build():
        build()  # un serveur déjà lancé sert aussitôt la nouvelle interface

    sock = _reserve(args.port)
    if not sock:
        state = _wait(lambda: _call(args.port, "etat"), 10)  # double clic rapide : l'autre lancement démarre
        if not state:
            raise RuntimeError(f"Le port {args.port} est déjà utilisé par un autre programme.")
        if state["version"] == server.VERSION:
            print(f"Dashboard déjà lancé : {url}")
            if show:
                show()
            return
        print("Le code a changé : le serveur est relancé.", flush=True)
        sock = stop(args.port)
        if not sock:
            raise RuntimeError("L'ancien serveur ne s'arrête pas : redémarre la session.")

    sockets = [sock]
    try:
        sockets.append(server.bind("::1", args.port))  # « localhost » en IPv6
    except OSError:
        pass
    print(f"Dashboard Splinter : {url}" + ("  (Ctrl+C pour arrêter)" if CONSOLE else ""), flush=True)
    server.serve(sockets, args.port, lan=not args.local, on_ready=show)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--install", action="store_true", help="créer l'icône du bureau")
    parser.add_argument("--stop", action="store_true", help="arrêter le serveur en arrière-plan")
    parser.add_argument("--no-browser", action="store_true", help="ne pas ouvrir de fenêtre")
    parser.add_argument("--local", action="store_true", help="ne pas écouter sur le réseau local")
    parser.add_argument("--no-build", action="store_true", help="ne pas compiler l'interface")
    args = parser.parse_args()

    if args.install:
        print(f"Icône créée : {windows.create_shortcut()}")
        return
    if args.stop:
        running = _reserve(args.port) is None and stop(args.port)
        print("Serveur arrêté." if running else "Aucun serveur Splinter en arrière-plan.")
        return
    if CONSOLE:
        try:
            run(args)
        except RuntimeError as e:
            sys.exit(str(e))
        return

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if LOG_FILE.exists() and LOG_FILE.stat().st_size > MAX_LOG_BYTES:
        LOG_FILE.replace(LOG_FILE.with_suffix(".old.log"))
    with LOG_FILE.open("a", encoding="utf-8", buffering=1) as log:
        sys.stdout = sys.stderr = log
        print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} — dashboard =====")
        try:
            run(args)
        except Exception as e:  # noqa: BLE001 - sans console, l'erreur doit rester visible
            print(f"{type(e).__name__} : {e}")
            if not args.no_browser:
                windows.alert(f"{e}\n\nDétail : {LOG_FILE}")
            raise


if __name__ == "__main__":
    main()
