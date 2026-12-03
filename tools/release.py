#!/usr/bin/env python3
"""Выпуск новой версии NeyStore.

    python3 tools/release.py 0.2.0 "Добавил Masterstrap и ярлыки на рабочий стол"

Что делает:
  1. ставит номер версии в neystore/__init__.py;
  2. собирает dist/NeyStore.zip (это же можно кидать друзьям);
  3. пишет dist/update.json — по нему программы у людей узнают об обновлении;
  4. кладёт рядом dist/install.sh — установка NeyStore одной командой;
  5. если установлен GitHub CLI (gh) — сам создаёт релиз на GitHub.

Ту же версию можно пересобрать ещё раз (например, если релиз ещё не выложен).

Без аргументов просто пересобирает архив текущей версии.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT = ROOT / "neystore" / "__init__.py"
DIST = ROOT / "dist"
SKIP_DIRS = {"dist", "tools", "__pycache__", ".git", ".claude"}


def read_setting(name: str) -> str:
    match = re.search(rf'^{name} = "([^"]*)"', INIT.read_text(encoding="utf-8"), re.M)
    return match.group(1) if match else ""


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text))


def set_version(version: str) -> None:
    text = INIT.read_text(encoding="utf-8")
    INIT.write_text(re.sub(r'^__version__ = "[^"]*"', f'__version__ = "{version}"', text, flags=re.M),
                    encoding="utf-8")


def build_zip() -> Path:
    DIST.mkdir(exist_ok=True)
    out = DIST / "NeyStore.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                path = Path(folder) / name
                archive.write(path, Path("neystore") / path.relative_to(ROOT))
    return out


def main() -> int:
    args = sys.argv[1:]
    if not args:
        out = build_zip()
        manifest_path = DIST / "update.json"
        if manifest_path.exists():  # иначе контрольная сумма в update.json устареет
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["sha256"] = hashlib.sha256(out.read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
        print(f"Архив пересобран: {out} (версия {read_setting('__version__')})")
        return 0

    version, notes = args[0], " ".join(args[1:]).strip()
    current = read_setting("__version__")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        print("Версия должна быть вида 0.2.0")
        return 1
    if parse_version(version) < parse_version(current):
        print(f"Новая версия должна быть не меньше текущей ({current})")
        return 1

    set_version(version)
    DIST.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "tools" / "install.sh", DIST / "install.sh")
    archive = build_zip()
    sha256 = hashlib.sha256(archive.read_bytes()).hexdigest()

    repo = read_setting("UPDATE_REPO")
    url = (f"https://github.com/{repo}/releases/download/v{version}/NeyStore.zip" if repo
           else "ВСТАВЬ_ССЫЛКУ_НА/NeyStore.zip")
    manifest = {"version": version, "notes": notes, "url": url, "sha256": sha256}
    (DIST / "update.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")

    print(f"Версия {current} → {version}" if version != current else f"Пересобрана версия {version}")
    for name in ("NeyStore.zip", "update.json", "install.sh"):
        print(f"  {DIST / name}")

    if not repo:
        print("\nUPDATE_REPO в neystore/__init__.py пустой — программы у людей не узнают об обновлении.")
        return 0

    if shutil.which("gh"):
        cmd = ["gh", "release", "create", f"v{version}", str(archive), str(DIST / "update.json"),
               str(DIST / "install.sh"),
               "--repo", repo, "--title", f"NeyStore {version}", "--notes", notes or f"NeyStore {version}"]
        print("\nПубликую релиз на GitHub…")
        if subprocess.run(cmd).returncode == 0:
            print("Готово! У всех, кто откроет NeyStore, появится кнопка «Обновить».")
            return 0
        print("gh не смог создать релиз — загрузи вручную (шаги ниже).")

    print(f"""
Осталось загрузить на GitHub:
  1. Открой https://github.com/{repo}/releases/new
  2. В поле «Choose a tag» впиши v{version} и нажми «Create new tag»
  3. Заголовок: NeyStore {version}
  4. Перетащи в окно все три файла из папки dist: NeyStore.zip, update.json и install.sh
  5. Нажми «Publish release»
У всех, кто откроет NeyStore, появится кнопка «Обновить».

Ставить NeyStore с нуля (кинь другу):
  curl -fsSL https://github.com/{repo}/releases/latest/download/install.sh | bash""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
