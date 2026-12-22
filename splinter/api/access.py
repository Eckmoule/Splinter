"""Accès au dashboard : libre depuis ce PC, réservé aux appareils appairés depuis le réseau local.

- Ce PC (127.0.0.1) : aucun contrôle d'identité.
- Autre appareil du réseau : refusé sauf si l'accès est activé ET si l'appareil a scanné le QR code
  affiché sur le PC. Le jeton voyage dans l'ancre de l'adresse (jamais envoyée au serveur ni gardée
  dans un journal), puis devient un cookie inaccessible aux scripts. Couper l'accès annule le jeton.
- Dans tous les cas : l'en-tête Host doit désigner ce PC (protection contre le « DNS rebinding ») et
  les modifications doivent venir du dashboard lui-même (pas d'un autre site ouvert dans le navigateur).
"""

import ipaddress
import secrets
import socket
import time
from collections import defaultdict
from urllib.parse import urlsplit

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from splinter.api import settings

COOKIE = "splinter"
COOKIE_AGE_S = 365 * 24 * 3600
LOCAL_CLIENTS = {"127.0.0.1", "::1", "testclient"}
MAX_FAILURES, FAILURE_WINDOW_S = 8, 600
_failures: dict[str, list[float]] = defaultdict(list)
# visibles sans appairage : la page d'accueil des nouveaux appareils et les icônes
PUBLIC = {"/pair", "/pair.js", "/api/pair", "/manifest.webmanifest", "/favicon.svg", "/apple-touch-icon.png",
          "/icon-192.png", "/icon-512.png", "/icon-maskable.png"}

# Seuls serveurs extérieurs autorisés : fonds de carte et relief. Rien d'autre ne peut sortir de la page.
MAP_HOSTS = "https://tiles.openfreemap.org https://s3.amazonaws.com"
CSP = "; ".join([
    "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'", "font-src 'self' data:",
    f"img-src 'self' data: blob: {MAP_HOSTS}", f"connect-src 'self' blob: data: {MAP_HOSTS}",
    "worker-src 'self' blob:", "child-src 'self' blob:", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'",
])

PAIR_PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Splinter</title>
<meta name="theme-color" content="#03060c"><link rel="icon" href="/favicon.svg"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#03060c;color:#eef8ff;
font:17px/1.5 system-ui,sans-serif;text-align:center;padding:24px;box-sizing:border-box}img{width:104px}h1{font-weight:500;margin:14px 0 4px}
p{color:#a9c0d2;max-width:32ch}</style>
</head><body><main><img src="/icon-192.png" alt=""><h1>Splinter</h1><p id="m">Sur ton PC, ouvre le dashboard, clique sur l'icône du téléphone
et scanne le QR code avec cet appareil.</p></main><script src="/pair.js"></script></body></html>"""

PAIR_SCRIPT = """(async () => {
  const token = location.hash.slice(1); if (!token) return;
  const m = document.getElementById('m'); m.textContent = 'Connexion…';
  history.replaceState(null, '', '/pair');
  const r = await fetch('/api/pair', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) });
  if (r.ok) location.replace('/'); else m.textContent = 'Code refusé. Affiche un nouveau QR code sur ton PC et réessaie.';
})();"""


def lan_addresses() -> list[str]:
    """Adresses IPv4 de ce PC sur le réseau local, la plus probable en premier."""
    out = []
    try:  # aucune donnée envoyée : choisit seulement l'interface de sortie
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            out.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        out += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return list(dict.fromkeys(a for a in out if not a.startswith("127.")))


def lan_address() -> str | None:
    """Adresse à partager avec le téléphone ; jamais une adresse publique."""
    return next((a for a in lan_addresses() if ipaddress.ip_address(a).is_private and not a.startswith("169.254.")), None)


def _allowed_hosts() -> set[str]:
    name = socket.gethostname().lower()
    return {"localhost", "127.0.0.1", "::1", name, f"{name}.local", *lan_addresses()}


_hosts: tuple[float, set[str]] = (0.0, set())


def _host_ok(request: Request) -> bool:
    global _hosts
    host = (urlsplit(f"//{request.headers.get('host', '')}").hostname or "").lower()
    if host in _hosts[1]:
        return True
    if time.monotonic() - _hosts[0] > 5:  # l'adresse du PC a pu changer (autre réseau)
        _hosts = (time.monotonic(), _allowed_hosts())
    return host in _hosts[1]


def is_local(request: Request) -> bool:
    return bool(request.client) and request.client.host in LOCAL_CLIENTS


def _paired(request: Request) -> bool:
    lan = settings.load()["lan"]
    return bool(lan.get("enabled")) and _same(request.cookies.get(COOKIE), lan.get("token"))


def _same(given: str | None, token: str | None) -> bool:
    return bool(given and token) and secrets.compare_digest(given.encode(), token.encode())


def _same_origin(request: Request) -> bool:
    """Modification demandée par le dashboard lui-même, pas par un autre site."""
    site = request.headers.get("sec-fetch-site")
    if site:
        return site in ("same-origin", "none")
    origin = request.headers.get("origin")
    return origin is None or urlsplit(origin).netloc == request.headers.get("host")


async def guard(request: Request, call_next) -> Response:
    """Intergiciel appliqué à toutes les requêtes."""
    path = request.url.path
    if not _host_ok(request):
        return JSONResponse({"detail": "Adresse refusée."}, status_code=421)
    if request.method not in ("GET", "HEAD") and not _same_origin(request):
        return JSONResponse({"detail": "Requête refusée."}, status_code=403)
    if not is_local(request) and path not in PUBLIC and not _paired(request):
        if path.startswith("/api/"):
            return JSONResponse({"detail": "Appareil non appairé."}, status_code=401)
        response: Response = HTMLResponse(PAIR_PAGE, status_code=401)
    else:
        response = await call_next(request)
    response.headers.setdefault("Content-Security-Policy", CSP)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def pair(request: Request, token: str) -> Response:
    """Échange le jeton du QR code contre un cookie. Essais limités par appareil."""
    who = request.client.host if request.client else "?"
    now = time.monotonic()
    _failures[who] = [t for t in _failures[who] if now - t < FAILURE_WINDOW_S]
    if len(_failures[who]) >= MAX_FAILURES:
        return JSONResponse({"detail": "Trop d'essais, réessaie dans dix minutes."}, status_code=429)
    lan = settings.load()["lan"]
    if not (lan.get("enabled") and _same(token, lan.get("token"))):
        _failures[who].append(now)
        return JSONResponse({"detail": "Code refusé."}, status_code=403)
    response = JSONResponse({"paired": True})
    response.set_cookie(COOKIE, lan["token"], max_age=COOKIE_AGE_S, httponly=True, samesite="strict", path="/")
    return response


def lan_state(port: int) -> dict:
    """État de l'accès réseau, avec l'adresse à scanner. Réservé à ce PC."""
    lan = settings.load()["lan"]
    address = lan_address()
    url = f"http://{address}:{port}/pair#{lan['token']}" if lan.get("enabled") and address and lan.get("token") else None
    return {"enabled": bool(lan.get("enabled")), "url": url, "address": address, "port": port}
