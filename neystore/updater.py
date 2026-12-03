"""Проверка и установка обновлений NeyStore.

Описание версии лежит в update.json:
    {"version": "0.2.0", "notes": "Что нового", "url": ".../NeyStore.zip", "sha256": "..."}
Для GitHub оба файла прикладываются к релизу, а программа читает
https://github.com/<repo>/releases/latest/download/update.json
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import UPDATE_REPO, __version__

APP_ROOT = Path(__file__).resolve().parent.parent  # папка с main.py
ARCHIVE_TOP = "neystore"  # корневая папка внутри NeyStore.zip


def manifest_url() -> str:
    if os.environ.get("NEYSTORE_NO_UPDATE"):
        return ""
    if os.environ.get("NEYSTORE_UPDATE_URL"):
        return os.environ["NEYSTORE_UPDATE_URL"]
    if UPDATE_REPO:
        return f"https://github.com/{UPDATE_REPO}/releases/latest/download/update.json"
    return ""


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:4]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


def install_archive(data: bytes, target: Path = APP_ROOT) -> None:
    """Распаковывает NeyStore.zip поверх установленной программы."""
    with tempfile.TemporaryDirectory(prefix="neystore-update-") as tmp:
        tmp_path = Path(tmp).resolve()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.namelist():
                dest = (tmp_path / member).resolve()
                if not dest.is_relative_to(tmp_path):  # защита от «../» в архиве
                    raise ValueError(f"Подозрительный путь в архиве: {member}")
            archive.extractall(tmp_path)
        root = tmp_path / ARCHIVE_TOP
        if not (root / "main.py").is_file() or not (root / "neystore" / "__init__.py").is_file():
            raise ValueError("В архиве нет NeyStore")

        for src in sorted(root.rglob("*")):
            if src.is_dir() or "__pycache__" in src.parts:
                continue
            dest = target / src.relative_to(root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp = dest.with_name(dest.name + ".new")
            shutil.copyfile(src, temp)
            if src.suffix == ".sh":
                temp.chmod(0o755)
            os.replace(temp, dest)  # каждый файл меняется целиком, без «половинок»


class Updater(QObject):
    available = Signal(dict)     # найдена новая версия (содержимое update.json)
    progress = Signal(int)       # 0..100 — скачивание архива
    installed = Signal(str)      # обновление установлено, версия
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nam = QNetworkAccessManager(self)
        self.manifest: dict | None = None

    def _get(self, url: str, timeout_ms: int) -> QNetworkReply:
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(timeout_ms)
        request.setRawHeader(b"User-Agent", b"NeyStore/" + __version__.encode())
        return self._nam.get(request)

    def check(self) -> None:
        url = manifest_url()
        if not url:
            return
        reply = self._get(url, 15000)
        reply.finished.connect(lambda: self._on_manifest(reply))

    def _on_manifest(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            return  # нет интернета или релиза — молча пропускаем
        try:
            manifest = json.loads(bytes(reply.readAll()).decode("utf-8"))
            version, url = str(manifest["version"]), str(manifest["url"])
        except (ValueError, KeyError, TypeError):
            return
        local = url.startswith(("http://127.0.0.1", "http://localhost"))  # для проверки на своём компьютере
        if (url.startswith("https://") or local) and is_newer(version):
            self.manifest = manifest
            self.available.emit(manifest)

    def download_and_install(self) -> None:
        if not self.manifest:
            return
        reply = self._get(self.manifest["url"], 120000)
        reply.downloadProgress.connect(
            lambda got, total: total > 0 and self.progress.emit(int(got * 100 / total)))
        reply.finished.connect(lambda: self._on_archive(reply))

    def _on_archive(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.failed.emit(f"Не удалось скачать обновление: {reply.errorString()}")
            return
        data = bytes(reply.readAll())
        expected = str(self.manifest.get("sha256", "")).lower()
        if expected and hashlib.sha256(data).hexdigest() != expected:
            self.failed.emit("Скачанный файл повреждён (не совпала контрольная сумма). Попробуй ещё раз.")
            return
        try:
            install_archive(data)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            self.failed.emit(f"Не удалось установить обновление: {e}")
            return
        self.installed.emit(str(self.manifest["version"]))
