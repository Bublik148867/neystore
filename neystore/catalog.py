"""Загрузка списка приложений из apps.json."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

FLATPAK = "flatpak"
SCRIPT = "script"


class CatalogError(Exception):
    pass


@dataclass(frozen=True)
class App:
    name: str
    description: str
    category: str
    type: str = FLATPAK
    flatpak_id: str = ""
    remote: str = "flathub"
    install: str = ""
    uninstall: str = ""
    check: str = ""
    icon: str = ""  # URL иконки; для Flatpak по умолчанию берётся с Flathub
    desktop: str = ""  # для script: путь к .desktop-файлу, который создаёт установщик
    requires: tuple[str, ...] = ()  # что поставить заранее (flatpak_id или название)

    @property
    def icon_url(self) -> str:
        if self.icon:
            return self.icon
        if self.type == FLATPAK and self.remote == "flathub":
            return f"https://dl.flathub.org/repo/appstream/x86_64/icons/128x128/{self.flatpak_id}.png"
        return ""

    @property
    def key(self) -> str:
        return self.flatpak_id if self.type == FLATPAK else f"script:{self.name}"

    @property
    def source_label(self) -> str:
        return "Flatpak" if self.type == FLATPAK else "Скрипт"


def default_catalog_path() -> Path:
    env = os.environ.get("NEYSTORE_APPS")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parent.parent / "apps.json"


def load_catalog(path: Path) -> tuple[list[App], list[str]]:
    """Возвращает (приложения, предупреждения). Битые записи пропускаются."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CatalogError(f"Файл не найден: {path}")
    except json.JSONDecodeError as e:
        raise CatalogError(f"Ошибка в {path.name}, строка {e.lineno}: {e.msg}")

    entries = data.get("apps") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise CatalogError(f"В {path.name} нет списка \"apps\"")

    apps: list[App] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for i, raw in enumerate(entries, 1):
        label = raw.get("name", f"#{i}") if isinstance(raw, dict) else f"#{i}"
        if not isinstance(raw, dict):
            warnings.append(f"{label}: запись должна быть объектом")
            continue
        missing = [f for f in ("name", "description", "category") if not raw.get(f)]
        app_type = raw.get("type", FLATPAK)
        if app_type == FLATPAK:
            missing += [] if raw.get("flatpak_id") else ["flatpak_id"]
        elif app_type == SCRIPT:
            missing += [f for f in ("install", "uninstall", "check") if not raw.get(f)]
        else:
            warnings.append(f"{label}: неизвестный type \"{app_type}\"")
            continue
        if missing:
            warnings.append(f"{label}: нет полей {', '.join(missing)}")
            continue

        known = App.__dataclass_fields__.keys()
        fields = {k: str(v) for k, v in raw.items() if k in known and k != "requires"}
        requires = raw.get("requires", [])
        if isinstance(requires, str):
            requires = [requires]
        fields["requires"] = tuple(str(r) for r in requires)
        app = App(**fields)
        if app.key in seen:
            warnings.append(f"{label}: дубликат, пропущено")
            continue
        seen.add(app.key)
        apps.append(app)
    return apps, warnings
