"""Работа с системой: Flatpak, дистрибутив, команды установки."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .catalog import FLATPAK, App

FLATHUB_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"

# Команды установки самого Flatpak (выполняются через pkexec от root).
PACKAGE_INSTALL = {
    "arch": "pacman -S --noconfirm --needed flatpak",
    "debian": "export DEBIAN_FRONTEND=noninteractive; apt-get update && apt-get install -y flatpak",
    "fedora": "dnf install -y flatpak",
}
DISTRO_NAMES = {"arch": "Arch", "debian": "Debian/Ubuntu", "fedora": "Fedora"}


def script_env() -> dict[str, str]:
    """Окружение для скриптов: добавляем ~/.local/bin, куда ставятся CLI-утилиты."""
    env = os.environ.copy()
    local_bin = str(Path.home() / ".local" / "bin")
    if local_bin not in env.get("PATH", "").split(":"):
        env["PATH"] = f"{local_bin}:{env.get('PATH', '')}"
    return env


def _run(argv: list[str], timeout: float = 15) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, env=script_env())
    except (OSError, subprocess.TimeoutExpired):
        return None


def has_flatpak() -> bool:
    return shutil.which("flatpak") is not None


def flatpak_remotes() -> set[str]:
    res = _run(["flatpak", "remotes", "--columns=name"])
    if not res or res.returncode != 0:
        return set()
    return {line.strip() for line in res.stdout.splitlines() if line.strip()}


def installed_flatpaks() -> set[str]:
    res = _run(["flatpak", "list", "--app", "--columns=application"])
    if not res or res.returncode != 0:
        return set()
    return {line.strip() for line in res.stdout.splitlines() if line.strip()}


def script_installed(app: App) -> bool:
    res = _run(["bash", "-c", app.check], timeout=5)
    return bool(res and res.returncode == 0)


def detect_distro() -> str | None:
    """Возвращает 'arch', 'debian', 'fedora' или None."""
    ids: list[str] = []
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            key, _, value = line.partition("=")
            if key in ("ID", "ID_LIKE"):
                ids += value.strip().strip('"').lower().split()
    except OSError:
        return None
    for distro_id in ids:
        if distro_id in ("arch", "archlinux"):
            return "arch"
        if distro_id in ("debian", "ubuntu"):
            return "debian"
        if distro_id in ("fedora", "rhel"):
            return "fedora"
    return None


def setup_flatpak_argv(distro: str) -> list[str]:
    script = f"{PACKAGE_INSTALL[distro]} && flatpak remote-add --if-not-exists flathub {FLATHUB_URL}"
    return ["pkexec", "sh", "-c", script]


def add_flathub_argv() -> list[str]:
    return ["pkexec", "flatpak", "remote-add", "--if-not-exists", "flathub", FLATHUB_URL]


def desktop_dir() -> Path:
    """Папка рабочего стола (у русской системы это «Рабочий стол»)."""
    res = _run(["xdg-user-dir", "DESKTOP"], timeout=3)
    path = res.stdout.strip() if res and res.returncode == 0 else ""
    if path and Path(path) != Path.home():
        return Path(path)
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "user-dirs.dirs"
    try:
        for line in config.read_text().splitlines():
            if line.startswith("XDG_DESKTOP_DIR="):
                value = line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(Path.home()))
                if Path(value) != Path.home():
                    return Path(value)
    except OSError:
        pass
    return Path.home() / "Desktop"


def supports_shortcut(app: App) -> bool:
    return app.type == FLATPAK or bool(app.desktop)


def _shortcut_name(app: App) -> str:
    return f"{app.flatpak_id}.desktop" if app.type == FLATPAK else Path(app.desktop).name


def desktop_entry(app: App) -> Path | None:
    """Где лежит .desktop-файл установленного приложения."""
    if app.type == FLATPAK:
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        for base in (data / "flatpak", Path("/var/lib/flatpak")):
            path = base / "exports" / "share" / "applications" / _shortcut_name(app)
            if path.exists():
                return path
        return None
    if app.desktop:
        path = Path(app.desktop).expanduser()
        return path if path.exists() else None
    return None


def create_shortcut(app: App) -> Path | None:
    """Копирует ярлык приложения на рабочий стол. None — если ярлык не найден."""
    source = desktop_entry(app)
    if not source:
        return None
    target_dir = desktop_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source.name
    shutil.copyfile(source, target)
    target.chmod(0o755)  # KDE и другие запускают только исполняемые ярлыки
    if shutil.which("gio"):  # GNOME: пометить ярлык доверенным
        _run(["gio", "set", str(target), "metadata::trusted", "true"], timeout=5)
    return target


def remove_shortcut(app: App) -> Path | None:
    if not supports_shortcut(app):
        return None
    target = desktop_dir() / _shortcut_name(app)
    if target.exists():
        target.unlink()
        return target
    return None


def install_argv(app: App) -> list[str]:
    if app.type == FLATPAK:
        return ["flatpak", "install", "-y", app.remote, app.flatpak_id]
    return ["bash", "-c", f"set -o pipefail; {app.install}"]


def uninstall_argv(app: App) -> list[str]:
    if app.type == FLATPAK:
        return ["flatpak", "uninstall", "-y", app.flatpak_id]
    return ["bash", "-c", f"set -o pipefail; {app.uninstall}"]
