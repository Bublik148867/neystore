"""Асинхронная загрузка иконок приложений с кешем в ~/.cache/neystore/icons."""

from __future__ import annotations

import os
import re
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "neystore" / "icons"


class IconLoader(QObject):
    loaded = Signal(str, QPixmap)  # ключ приложения, иконка

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nam = QNetworkAccessManager(self)
        self._dir = cache_dir()

    def _path(self, key: str) -> Path:
        return self._dir / (re.sub(r"[^\w.-]", "_", key) + ".png")

    def cached(self, key: str) -> QPixmap | None:
        path = self._path(key)
        if path.exists():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                return pixmap
        return None

    def fetch(self, key: str, url: str) -> None:
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(15000)
        reply = self._nam.get(request)
        reply.finished.connect(lambda: self._on_finished(reply, key))

    def _on_finished(self, reply: QNetworkReply, key: str) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            return
        data = bytes(reply.readAll())
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            return
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            self._path(key).write_bytes(data)
        except OSError:
            pass
        self.loaded.emit(key, pixmap)
