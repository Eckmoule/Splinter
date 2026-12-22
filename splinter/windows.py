"""Intégration à Windows : fenêtre dédiée, icône du bureau, démarrage avec la session, pare-feu.

Rien ici ne s'exécute tout seul : chaque fonction répond à une commande (`python -m splinter.dashboard
--install`) ou à un clic dans le dashboard (« Autoriser l'accès » du téléphone).
"""

import ctypes
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from splinter.config import REPO_DIR

ICON = REPO_DIR / "web" / "public" / "splinter.ico"
PYTHONW = Path(sys.prefix) / "Scripts" / "pythonw.exe"  # sans console
TITLE_END = "· Splinter"  # fin du titre des fenêtres du dashboard
TASK = "Splinter - dashboard"
RULE = "Splinter (dashboard)"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# --- fenêtre --------------------------------------------------------------------------------------

def _registry(root: str, path: str, value: str = "") -> str | None:
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, root), path) as key:
            return winreg.QueryValueEx(key, value)[0]
    except OSError:
        return None


def _app_browser() -> str | None:
    """Navigateur capable d'ouvrir une page comme une application : celui par défaut si possible."""
    default = _registry("HKEY_CURRENT_USER", r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice",
                        "ProgId") or ""
    names = ["msedge.exe", "chrome.exe"] if default.startswith("MSEdge") else ["chrome.exe", "msedge.exe"]
    for name in names:
        for root in ("HKEY_LOCAL_MACHINE", "HKEY_CURRENT_USER"):
            path = _registry(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}")
            if path and Path(path).is_file():
                return path
    return None


def _focus_window() -> bool:
    """Ramène au premier plan une fenêtre du dashboard déjà ouverte."""
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def visit(handle, _):
        title = ctypes.create_unicode_buffer(200)
        user32.GetWindowTextW(ctypes.c_void_p(handle), title, 200)
        if title.value.endswith(TITLE_END) and user32.IsWindowVisible(ctypes.c_void_p(handle)):
            found.append(handle)
        return True

    user32.EnumWindows(visit, None)
    if not found:
        return False
    window = ctypes.c_void_p(found[0])
    if user32.IsIconic(window):
        user32.ShowWindow(window, 9)  # SW_RESTORE
    if not user32.SetForegroundWindow(window):
        # Windows refuse le premier plan à un programme lancé en arrière-plan : une pression sur Alt le débloque
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(window)
    user32.BringWindowToTop(window)
    return True


def open_window(url: str) -> None:
    """Ouvre le dashboard dans sa propre fenêtre, ou dans le navigateur à défaut."""
    if os.name == "nt":
        if _focus_window():
            return
        browser = _app_browser()
        if browser:
            subprocess.Popen([browser, f"--app={url}"], close_fds=True)
            return
    webbrowser.open(url)


def alert(text: str) -> None:
    """Message visible même sans console."""
    ctypes.windll.user32.MessageBoxW(None, text, "Splinter", 0x40010)  # icône d'erreur, au premier plan


# --- icône du bureau et démarrage avec la session -------------------------------------------------

def _powershell(script: str, **values: object) -> subprocess.CompletedProcess:
    """Exécute un script fixe ; les valeurs passent par l'environnement, jamais dans le texte du script."""
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        env={**os.environ, **{f"SPLINTER_{k.upper()}": str(v) for k, v in values.items()}},
        capture_output=True, text=True, encoding="cp850", errors="replace", timeout=60, creationflags=NO_WINDOW,
    )


def create_shortcut() -> Path:
    """Crée (ou met à jour) l'icône « Splinter » sur le bureau."""
    done = _powershell(
        "$f = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Splinter.lnk';"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($f);"
        "$s.TargetPath = $env:SPLINTER_EXE; $s.Arguments = '-m splinter.dashboard';"
        "$s.WorkingDirectory = $env:SPLINTER_DIR; $s.IconLocation = $env:SPLINTER_ICON;"
        "$s.Description = 'Tableau de bord sport et santé'; $s.Save(); $f",
        exe=PYTHONW, dir=REPO_DIR, icon=ICON)
    path = Path(done.stdout.strip())
    if done.returncode or not path.is_file():
        raise RuntimeError(f"Icône non créée : {done.stderr.strip()[:300]}")
    return path


def set_autostart(enabled: bool) -> bool:
    """Lance (ou non) le serveur sans fenêtre à l'ouverture de session. Renvoie True si le changement est fait."""
    if os.name != "nt":
        return False
    if not enabled:
        _powershell("Unregister-ScheduledTask -TaskName $env:SPLINTER_TASK -Confirm:$false", task=TASK)
        return True
    done = _powershell(
        "$ErrorActionPreference = 'Stop'; $u = \"$env:USERDOMAIN\\$env:USERNAME\";"
        "$a = New-ScheduledTaskAction -Execute $env:SPLINTER_EXE -Argument '-m splinter.dashboard --no-browser' -WorkingDirectory $env:SPLINTER_DIR;"
        "$t = New-ScheduledTaskTrigger -AtLogOn -User $u;"
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries"
        " -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Priority 5;"
        "$p = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Limited;"
        "Register-ScheduledTask -TaskName $env:SPLINTER_TASK -Action $a -Trigger $t -Settings $s -Principal $p"
        " -Description 'Garde le dashboard Splinter joignable depuis le téléphone.' -Force | Out-Null",
        exe=PYTHONW, dir=REPO_DIR, task=TASK)
    return done.returncode == 0


# --- pare-feu -------------------------------------------------------------------------------------

def _rule_args(port: int) -> str:
    """Un seul port, et seulement pour les appareils du même réseau local."""
    return (f'advfirewall firewall add rule name="{RULE}" dir=in action=allow protocol=TCP '
            f"localport={port} remoteip=localsubnet profile=any")


def firewall_open(port: int) -> bool:
    """La règle existe-t-elle déjà pour ce port ? (lecture, sans droits particuliers)"""
    if os.name != "nt":
        return True
    done = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={RULE}"],
                          capture_output=True, text=True, encoding="cp850", errors="replace", timeout=20, creationflags=NO_WINDOW)
    return done.returncode == 0 and any(str(port) in line.split() for line in done.stdout.splitlines())


def allow_firewall(port: int, wait_s: float = 8) -> bool:
    """Ajoute la règle : Windows affiche sa demande d'autorisation, l'utilisateur accepte ou refuse."""
    if firewall_open(port):
        return True
    answer = ctypes.windll.shell32.ShellExecuteW(None, "runas", "netsh.exe", _rule_args(port), None, 0)
    if answer <= 32:  # demande refusée
        return False
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        if firewall_open(port):
            return True
        time.sleep(0.5)
    return False
