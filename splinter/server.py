"""Serveur du dashboard.

Toujours ouvert sur ce PC (127.0.0.1). Quand l'accès du téléphone est activé (réglage `lan`, voir
splinter.api.access), il écoute en plus sur l'adresse de ce PC dans le réseau local, et seulement sur
celle-là ; il suit les changements de réseau et se referme dès que le réglage est coupé.
"""

import socket
import threading
from datetime import datetime
from pathlib import Path

import uvicorn

PACKAGE = Path(__file__).resolve().parent
LAN_CHECK_S = 3

_stop = threading.Event()


def code_version() -> str:
    """Dernière modification du code Python : un serveur démarré avant est à relancer."""
    return str(max(f.stat().st_mtime_ns for f in PACKAGE.rglob("*.py")))


VERSION = code_version()  # figée au démarrage


def request_stop() -> None:
    _stop.set()


def bind(host: str, port: int) -> socket.socket:
    """Réserve l'adresse pour ce seul processus. Lève OSError si elle est déjà prise."""
    sock = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((host, port))
    except OSError:
        sock.close()
        raise
    return sock


def _log(text: str) -> None:
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} — {text}", flush=True)


def _server(app, **options) -> uvicorn.Server:
    return uvicorn.Server(uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=3, proxy_headers=False, **options))


def _follow_lan(app, port: int) -> None:
    """Ouvre, déplace ou ferme l'écoute sur le réseau local selon le réglage et l'adresse du PC."""
    from splinter.api import access, settings

    server = thread = address = refused = None
    while not _stop.wait(LAN_CHECK_S):
        wanted = access.lan_address() if settings.load()["lan"].get("enabled") else None
        if wanted == address and (thread is None or thread.is_alive()):
            continue
        if server:
            server.should_exit = True
            thread.join(10)
            _log("accès depuis le réseau local fermé")
        server = thread = address = None
        if not wanted:
            continue
        try:
            sock = bind(wanted, port)
        except OSError as e:  # adresse pas encore prête (sortie de veille) : nouvel essai au prochain tour
            if refused != str(e):
                _log(f"réseau local indisponible ({e})")
            refused = str(e)
            continue
        server, address, refused = _server(app, lifespan="off"), wanted, None
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True, name="reseau-local")
        thread.start()
        _log("accès depuis le réseau local ouvert")


def serve(sockets: list[socket.socket], port: int, *, lan: bool = True, on_ready=None) -> None:
    """Sert le dashboard jusqu'à l'arrêt (Ctrl+C, fermeture de session ou request_stop)."""
    from splinter.api.app import app  # après la compilation de l'interface, qu'il monte à l'import

    app.state.lan = lan
    server = _server(app)

    def watch() -> None:
        while not server.started and not _stop.wait(0.05):
            pass
        if on_ready and server.started:
            on_ready()
        _stop.wait()
        server.should_exit = True

    threading.Thread(target=watch, daemon=True, name="arret").start()
    if lan:
        threading.Thread(target=_follow_lan, args=(app, port), daemon=True, name="suivi-reseau").start()
    try:
        server.run(sockets=sockets)
    finally:
        _stop.set()
