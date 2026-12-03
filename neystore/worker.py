"""Фоновое выполнение команд в QThread с разбором прогресса."""

from __future__ import annotations

import re
import subprocess
from collections import deque

from PySide6.QtCore import QThread, Signal

from .system import script_env

PERCENT_RE = re.compile(rb"(\d{1,3})\s?%")
STEP_RE = re.compile(rb"\b(\d+)/(\d+)\b")
SEPARATOR_RE = re.compile(rb"(\r\n|\r|\n)")

CANCELLED = -1
START_FAILED = -2


class CommandWorker(QThread):
    output = Signal(str)        # законченная строка вывода (для журнала)
    progress = Signal(int)      # 0..100
    completed = Signal(int, str)  # код возврата, последние строки вывода

    def __init__(self, argv: list[str], parent=None):
        super().__init__(parent)
        self.argv = argv
        self._proc: subprocess.Popen | None = None
        self._cancelled = False
        self._percent = -1
        self._tail: deque[str] = deque(maxlen=6)

    def cancel(self) -> None:
        self._cancelled = True
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except OSError:
                pass

    def run(self) -> None:
        try:
            self._proc = subprocess.Popen(
                self.argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, env=script_env())
        except OSError as e:
            self.completed.emit(START_FAILED, str(e))
            return

        buf = b""
        while chunk := self._proc.stdout.read1(4096):
            buf += chunk
            parts = SEPARATOR_RE.split(buf)
            buf = parts.pop()  # незаконченный хвост
            for text, sep in zip(parts[0::2], parts[1::2]):
                self._handle(text, final=sep != b"\r")
        if buf:
            self._handle(buf, final=True)

        code = self._proc.wait()
        self.completed.emit(CANCELLED if self._cancelled else code, "\n".join(self._tail))

    def _handle(self, raw: bytes, final: bool) -> None:
        self._parse_progress(raw)
        # Строки, оканчивающиеся на \r — это перерисовка прогресс-бара, в журнал не пишем.
        if final:
            line = raw.decode("utf-8", errors="replace").strip()
            if line:
                self._tail.append(line)
                self.output.emit(line)

    def _parse_progress(self, raw: bytes) -> None:
        percents = PERCENT_RE.findall(raw)
        if not percents:
            return
        pct = min(int(percents[-1]), 100)
        step = STEP_RE.search(raw)
        if step:  # Flatpak: «Установка 2/3… 45%» — считаем общий прогресс
            cur, total = int(step.group(1)), int(step.group(2))
            if 0 < cur <= total:
                pct = int(((cur - 1) + pct / 100) / total * 100)
        if pct > self._percent:
            self._percent = pct
            self.progress.emit(pct)
