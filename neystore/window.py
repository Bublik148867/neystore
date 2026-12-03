"""Главное окно NeyStore."""

from __future__ import annotations

import html
import sys
import zlib
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QProcess, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QToolButton, QVBoxLayout, QWidget,
)

from . import __version__, system, theme
from .catalog import FLATPAK, App, CatalogError, default_catalog_path, load_catalog
from .icons import IconLoader
from .updater import APP_ROOT, Updater
from .worker import CANCELLED, START_FAILED, CommandWorker

ALL = "__all__"
INSTALLED = "__installed__"
ICON_SIZE = 56
CARD_MIN_WIDTH = 240
CARD_HEIGHT = 230
GRID_SPACING = 16
ASSETS = Path(__file__).resolve().parent / "assets"


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (32, 64, 128, 256, 512):
        icon.addFile(str(ASSETS / f"icon-{size}.png"))
    return icon


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def apps_word(n: int) -> str:
    return f"{n} {plural(n, 'приложение', 'приложения', 'приложений')}"


@dataclass
class Task:
    kind: str           # "install" | "remove" | "setup"
    title: str          # «Установка Discord»
    argv: list[str]
    app: App | None = None
    shortcut: bool = False  # положить ярлык на рабочий стол после установки


class AppCard(QFrame):
    action_clicked = Signal(object)

    def __init__(self, app: App, parent=None):
        super().__init__(parent)
        self.app = app
        self.installed = False
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFixedHeight(CARD_HEIGHT)
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 120))
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(6)

        top = QHBoxLayout()
        self.icon = QLabel()
        self.icon.setFixedSize(ICON_SIZE, ICON_SIZE)
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._set_letter_icon()
        self.badge = QLabel("✓ Установлено")
        self.badge.setObjectName("badge")
        self.badge.hide()
        top.addWidget(self.icon)
        top.addStretch()
        top.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)
        layout.addSpacing(10)

        name = QLabel(app.name)
        name.setObjectName("appName")
        layout.addWidget(name)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        chip = QLabel(app.category)
        chip.setObjectName("chip")
        source = QLabel(app.source_label)
        source.setObjectName("source")
        meta.addWidget(chip)
        meta.addWidget(source)
        meta.addStretch()
        layout.addLayout(meta)

        desc = QLabel(app.description)
        desc.setObjectName("desc")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        desc.setToolTip(app.description)
        desc.setFixedHeight(desc.fontMetrics().lineSpacing() * 2 + 4)  # всегда 2 строки
        layout.addWidget(desc)
        layout.addStretch(1)

        self.button = QPushButton()
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setMinimumHeight(38)
        self.button.clicked.connect(lambda: self.action_clicked.emit(self.app))
        layout.addWidget(self.button)

        self.set_state("missing")

    def _set_letter_icon(self) -> None:
        a, b = theme.AVATAR_GRADIENTS[zlib.crc32(self.app.name.encode()) % len(theme.AVATAR_GRADIENTS)]
        self.icon.setText(self.app.name[:1].upper())
        self.icon.setStyleSheet(
            "color: white; font-size: 22pt; font-weight: 800; border-radius: 14px;"
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {a}, stop:1 {b});")

    def set_pixmap(self, pixmap: QPixmap) -> None:
        dpr = self.devicePixelRatioF()
        scaled = pixmap.scaled(int(ICON_SIZE * dpr), int(ICON_SIZE * dpr),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        self.icon.setStyleSheet("")
        self.icon.setText("")
        self.icon.setPixmap(scaled)

    def set_state(self, state: str, percent: int = -1) -> None:
        extra = ""
        if state == "installed":
            text, role, enabled = "Удалить", "remove", True
        elif state == "missing":
            text, role, enabled = "Установить", "install", True
        elif state == "queued":
            text, role, enabled = "В очереди…", "busy", False
        elif state == "installing":
            text = f"Установка… {percent}%" if percent >= 0 else "Установка…"
            role, enabled = "busy", False
            extra = theme.busy_button_style(percent)
        elif state == "removing":
            text, role, enabled = "Удаление…", "busy", False
        else:
            raise ValueError(state)
        self.badge.setVisible(self.installed and state == "installed")
        self.button.setText(text)
        self.button.setEnabled(enabled)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor if enabled
                              else Qt.CursorShape.ArrowCursor)
        changed = self.button.property("role") != role
        if changed:
            self.button.setProperty("role", role)
        if changed or self.button.styleSheet() != extra:
            self.button.setStyleSheet(extra)
            self.button.style().unpolish(self.button)
            self.button.style().polish(self.button)


class MainWindow(QMainWindow):
    def __init__(self, apps: list[App]):
        super().__init__()
        self.apps = apps
        self.cards: dict[str, AppCard] = {}
        self.queue: deque[Task] = deque()
        self.current: Task | None = None
        self.worker: CommandWorker | None = None
        self.flatpak_ok = False
        self.flathub_ok = False
        self._columns = 0
        self._visible_cards: list[AppCard] = []
        self.icons = IconLoader(self)
        self.icons.loaded.connect(self.on_icon_loaded)
        self.by_ref = {a.key: a for a in apps} | {a.flatpak_id: a for a in apps if a.flatpak_id}
        self.by_ref |= {a.name.lower(): a for a in apps}

        self.setWindowTitle("NeyStore")
        self.setWindowIcon(app_icon())
        self.resize(1120, 760)
        self.setMinimumSize(780, 560)
        self._build_ui()
        self.load_icons()
        self.check_environment()
        self.refresh_states()

        self.updater = Updater(self)
        self.updater.available.connect(self.on_update_available)
        self.updater.progress.connect(self.on_update_progress)
        self.updater.installed.connect(self.on_update_installed)
        self.updater.failed.connect(self.on_update_failed)
        QTimer.singleShot(1500, self.updater.check)

    # ---------- интерфейс ----------

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName("content")
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)

        main = QVBoxLayout()
        main.setContentsMargins(28, 22, 20, 0)
        main.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("🔍  Поиск по названию или категории…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.apply_filter)
        refresh = QPushButton("⟳  Обновить")
        refresh.setObjectName("ghost")
        refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh.setToolTip("Перепроверить, какие приложения установлены")
        refresh.clicked.connect(self.on_refresh_clicked)
        top.addWidget(self.search, 1)
        top.addWidget(refresh)
        main.addLayout(top)

        main.addWidget(self._build_banner())
        main.addWidget(self._build_update_banner())

        # Прокручиваемая область: шапка + заголовок раздела + сетка карточек
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 4, 12, 24)
        inner_layout.setSpacing(18)
        inner_layout.addWidget(self._build_hero())

        section = QHBoxLayout()
        section.setSpacing(10)
        self.section_title = QLabel("Все приложения")
        self.section_title.setObjectName("sectionTitle")
        self.section_count = QLabel()
        self.section_count.setObjectName("sectionCount")
        section.addWidget(self.section_title)
        section.addWidget(self.section_count, 0, Qt.AlignmentFlag.AlignBottom)
        section.addStretch()
        inner_layout.addLayout(section)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(GRID_SPACING)
        for app in self.apps:
            card = AppCard(app, self.grid_host)
            card.action_clicked.connect(self.on_card_clicked)
            card.hide()
            self.cards[app.key] = card
        inner_layout.addWidget(self.grid_host)

        self.empty_label = QLabel("Ничего не найдено 🙁\nПопробуйте другой запрос")
        self.empty_label.setObjectName("empty")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner_layout.addWidget(self.empty_label)
        inner_layout.addStretch()
        self.scroll.setWidget(inner)
        self.scroll.viewport().installEventFilter(self)
        main.addWidget(self.scroll, 1)

        column.addLayout(main, 1)
        column.addWidget(self._build_bottom_bar())
        outer.addWidget(content, 1)

        self.setCentralWidget(central)
        self.rebuild_categories()

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 16)
        layout.setSpacing(8)

        brand = QHBoxLayout()
        brand.setSpacing(12)
        mark = QLabel()
        mark.setFixedSize(46, 46)
        mark.setPixmap(app_icon().pixmap(46, 46))
        names = QVBoxLayout()
        names.setSpacing(0)
        logo = QLabel("NeyStore")
        logo.setObjectName("logo")
        sub = QLabel("Магазин приложений")
        sub.setObjectName("logoSub")
        names.addWidget(logo)
        names.addWidget(sub)
        brand.addWidget(mark)
        brand.addLayout(names)
        brand.addStretch()
        layout.addLayout(brand)
        layout.addSpacing(18)

        header = QLabel("КАТЕГОРИИ")
        header.setObjectName("sideHeader")
        layout.addWidget(header)
        self.categories = QListWidget()
        self.categories.setObjectName("categories")
        self.categories.setCursor(Qt.CursorShape.PointingHandCursor)
        self.categories.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.categories.currentItemChanged.connect(self.apply_filter)
        layout.addWidget(self.categories, 1)

        self.side_footer = QLabel()
        self.side_footer.setObjectName("sideFooter")
        self.side_footer.setWordWrap(True)
        layout.addWidget(self.side_footer)
        return sidebar

    def _build_banner(self) -> QFrame:
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        layout = QHBoxLayout(self.banner)
        layout.setContentsMargins(14, 10, 10, 10)
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        self.banner_button = QPushButton()
        self.banner_button.setProperty("role", "install")
        self.banner_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.banner_button.clicked.connect(self.start_setup)
        layout.addWidget(self.banner_text, 1)
        layout.addWidget(self.banner_button)
        self.banner.hide()
        return self.banner

    def _build_update_banner(self) -> QFrame:
        self.update_banner = QFrame()
        self.update_banner.setObjectName("updateBanner")
        layout = QHBoxLayout(self.update_banner)
        layout.setContentsMargins(16, 10, 10, 10)
        layout.setSpacing(10)
        self.update_text = QLabel()
        self.update_text.setWordWrap(True)
        self.update_button = QPushButton("Обновить")
        self.update_button.setProperty("role", "install")
        self.update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_button.clicked.connect(self.start_update)
        later = QPushButton("Позже")
        later.setObjectName("ghost")
        later.setCursor(Qt.CursorShape.PointingHandCursor)
        later.clicked.connect(self.update_banner.hide)
        self.update_later = later
        layout.addWidget(self.update_text, 1)
        layout.addWidget(self.update_button)
        layout.addWidget(later)
        self.update_banner.hide()
        return self.update_banner

    # ---------- обновление самого NeyStore ----------

    def on_update_available(self, manifest: dict) -> None:
        notes = str(manifest.get("notes", "")).strip()
        text = f"🎉  <b>Вышла новая версия NeyStore {html.escape(str(manifest['version']))}</b>"
        if notes:
            text += f"<br><span style='color:{theme.MUTED}'>{html.escape(notes)}</span>"
        self.update_text.setText(text)
        self.update_banner.show()

    def start_update(self) -> None:
        if self.worker or self.queue:
            QMessageBox.information(self, "Обновление",
                                    "Сначала дождись, пока закончится установка программ.")
            return
        self.update_button.setEnabled(False)
        self.update_button.setText("Скачиваю…")
        self.update_later.hide()
        self.updater.download_and_install()

    def on_update_progress(self, percent: int) -> None:
        self.update_button.setText(f"Скачиваю… {percent}%")

    def on_update_installed(self, version: str) -> None:
        self.update_button.setText("Готово")
        self.update_text.setText(f"✓  <b>NeyStore обновлён до версии {html.escape(version)}.</b> Перезапускаю…")
        QTimer.singleShot(1200, self.restart)

    def on_update_failed(self, message: str) -> None:
        self.update_button.setEnabled(True)
        self.update_button.setText("Повторить")
        self.update_later.show()
        QMessageBox.warning(self, "Обновление", message)

    def restart(self) -> None:
        QProcess.startDetached(sys.executable, [str(APP_ROOT / "main.py")])
        QApplication.quit()

    def _build_hero(self) -> QFrame:
        self.hero = QFrame()
        self.hero.setObjectName("hero")
        layout = QHBoxLayout(self.hero)
        layout.setContentsMargins(28, 24, 24, 24)
        layout.setSpacing(20)

        text = QVBoxLayout()
        text.setSpacing(6)
        title = QLabel("Приложения для Linux в один клик")
        title.setObjectName("heroTitle")
        title.setWordWrap(True)
        sub = QLabel("Discord, Steam, OBS и другие — без терминала и ручной возни с пакетами. "
                     "Нажмите «Установить», остальное NeyStore сделает сам.")
        sub.setObjectName("heroText")
        sub.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(sub)
        layout.addLayout(text, 1)

        stats = QFrame()
        stats.setObjectName("heroStats")
        stats_layout = QHBoxLayout(stats)
        stats_layout.setContentsMargins(20, 12, 20, 12)
        stats_layout.setSpacing(24)
        self.stat_total = QLabel()
        self.stat_installed = QLabel()
        for value, caption in ((self.stat_total, "в каталоге"), (self.stat_installed, "установлено")):
            box = QVBoxLayout()
            box.setSpacing(0)
            value.setObjectName("heroStat")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label = QLabel(caption)
            label.setObjectName("heroStatLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(value)
            box.addWidget(label)
            stats_layout.addLayout(box)
        layout.addWidget(stats, 0, Qt.AlignmentFlag.AlignVCenter)
        return self.hero

    def _build_bottom_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("bottomBar")
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(28, 10, 20, 10)
        layout.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(12)
        self.status = QLabel("Готово")
        self.status.setObjectName("status")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(240)
        self.progress.hide()
        self.cancel_button = QPushButton("Отмена")
        self.cancel_button.setObjectName("ghost")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.clicked.connect(self.cancel_current)
        self.cancel_button.hide()
        self.log_toggle = QToolButton()
        self.log_toggle.setObjectName("ghost")
        self.log_toggle.setText("Журнал")
        self.log_toggle.setCheckable(True)
        self.log_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(self.status, 1)
        row.addWidget(self.progress)
        row.addWidget(self.cancel_button)
        row.addWidget(self.log_toggle)
        layout.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(3000)
        self.log.setFixedHeight(170)
        self.log.hide()
        self.log_toggle.toggled.connect(self.log.setVisible)
        layout.addWidget(self.log)
        return bar

    # ---------- категории, поиск, сетка ----------

    def selected_category(self) -> str:
        item = self.categories.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ALL

    def rebuild_categories(self) -> None:
        selected = self.selected_category() if self.categories.count() else ALL
        self.categories.blockSignals(True)
        self.categories.clear()
        installed = sum(card.installed for card in self.cards.values())
        rows = [("✦  Все приложения", ALL), (f"✓  Установленные · {installed}", INSTALLED)]
        rows += [(f"     {cat}", cat) for cat in sorted({a.category for a in self.apps})]
        for label, key in rows:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.categories.addItem(item)
            if key == selected:
                self.categories.setCurrentItem(item)
        if not self.categories.currentItem():
            self.categories.setCurrentRow(0)
        self.categories.blockSignals(False)

        self.stat_total.setText(str(len(self.apps)))
        self.stat_installed.setText(str(installed))
        self.apply_filter()

    def apply_filter(self, *_args) -> None:
        query = self.search.text().strip().lower()
        category = self.selected_category()
        visible = []
        for card in self.cards.values():
            app = card.app
            ok = (category == ALL
                  or (category == INSTALLED and card.installed)
                  or app.category == category)
            if ok and query:
                ok = query in app.name.lower() or query in app.category.lower()
            if ok:
                visible.append(card)

        if query:
            title = f"Результаты поиска «{self.search.text().strip()}»"
        elif category == ALL:
            title = "Все приложения"
        elif category == INSTALLED:
            title = "Установленные"
        else:
            title = category
        self.section_title.setText(title)
        self.section_count.setText(apps_word(len(visible)))
        self.hero.setVisible(category == ALL and not query)
        self.empty_label.setVisible(not visible)
        if not visible and category == INSTALLED and not query:
            self.empty_label.setText("Пока ничего не установлено\nВыберите приложение в каталоге")
        else:
            self.empty_label.setText("Ничего не найдено 🙁\nПопробуйте другой запрос")

        self._visible_cards = visible
        self.relayout(force=True)

    def relayout(self, force: bool = False) -> None:
        width = self.scroll.viewport().width() - 12
        columns = max(1, (width + GRID_SPACING) // (CARD_MIN_WIDTH + GRID_SPACING))
        if not force and columns == self._columns:
            return
        self._columns = columns
        while self.grid.count():
            self.grid.takeAt(0)
        for card in self.cards.values():
            card.setVisible(card in self._visible_cards)
        for i, card in enumerate(self._visible_cards):
            self.grid.addWidget(card, i // columns, i % columns)
        filled = len(self._visible_cards)
        for c in range(max(self.grid.columnCount(), columns)):
            self.grid.setColumnStretch(c, 1 if c < columns else 0)
            # Пустые колонки держат место, чтобы 1–2 карточки не растягивались на всю ширину
            self.grid.setColumnMinimumWidth(c, CARD_MIN_WIDTH if filled <= c < columns else 0)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            self.relayout()
        return super().eventFilter(obj, event)

    # ---------- иконки ----------

    def load_icons(self) -> None:
        for app in self.apps:
            cached = self.icons.cached(app.key)
            if cached:
                self.cards[app.key].set_pixmap(cached)
            elif app.icon_url:
                self.icons.fetch(app.key, app.icon_url)

    def on_icon_loaded(self, key: str, pixmap: QPixmap) -> None:
        if key in self.cards:
            self.cards[key].set_pixmap(pixmap)

    # ---------- состояние системы ----------

    def check_environment(self) -> None:
        self.flatpak_ok = system.has_flatpak()
        self.flathub_ok = self.flatpak_ok and "flathub" in system.flatpak_remotes()
        if not self.flatpak_ok:
            self.banner_text.setText("⚠  <b>Flatpak не установлен.</b> Без него большинство "
                                     "приложений установить не получится.")
            self.banner_button.setText("Установить Flatpak")
            self.banner.show()
        elif not self.flathub_ok:
            self.banner_text.setText("⚠  <b>Репозиторий Flathub не подключён.</b> "
                                     "Приложения из Flatpak берутся оттуда.")
            self.banner_button.setText("Подключить Flathub")
            self.banner.show()
        else:
            self.banner.hide()
        flatpak = "Flatpak ✓" if self.env_ready() else "Flatpak ✗"
        self.side_footer.setText(f"v{__version__}  ·  {flatpak}")

    def env_ready(self) -> bool:
        return self.flatpak_ok and self.flathub_ok

    def refresh_states(self) -> None:
        flatpaks = system.installed_flatpaks() if self.flatpak_ok else set()
        busy = self.busy_keys()
        for card in self.cards.values():
            app = card.app
            card.installed = (app.flatpak_id in flatpaks if app.type == FLATPAK
                              else system.script_installed(app))
            if app.key not in busy:
                card.set_state("installed" if card.installed else "missing")
        self.rebuild_categories()

    def on_refresh_clicked(self) -> None:
        self.check_environment()
        self.refresh_states()
        if not self.worker:
            self.status.setText("Список обновлён")

    def prompt_setup_on_start(self) -> None:
        if self.env_ready():
            return
        what = "Flatpak не установлен" if not self.flatpak_ok else "Репозиторий Flathub не подключён"
        answer = QMessageBox.question(
            self, "NeyStore", f"{what}. Сделать это сейчас?\n\n"
            "Потребуется пароль администратора.")
        if answer == QMessageBox.StandardButton.Yes:
            self.start_setup()

    # ---------- очередь задач ----------

    def busy_keys(self) -> set[str]:
        tasks = list(self.queue) + ([self.current] if self.current else [])
        return {t.app.key for t in tasks if t.app}

    def setup_pending(self) -> bool:
        return any(t.kind == "setup" for t in [*self.queue, self.current] if t)

    def start_setup(self) -> None:
        if self.setup_pending():
            return
        if not self.flatpak_ok:
            distro = system.detect_distro()
            if not distro:
                QMessageBox.information(
                    self, "NeyStore",
                    "Не удалось определить дистрибутив. Установите Flatpak вручную "
                    "по инструкции: https://flathub.org/setup")
                return
            task = Task("setup", f"Установка Flatpak ({system.DISTRO_NAMES[distro]})",
                        system.setup_flatpak_argv(distro))
        else:
            task = Task("setup", "Подключение Flathub", system.add_flathub_argv())
        self.banner_button.setEnabled(False)
        self.enqueue(task, front=True)

    def on_card_clicked(self, app: App) -> None:
        if app.key in self.busy_keys():
            return
        card = self.cards[app.key]
        if card.installed:
            answer = QMessageBox.question(self, "Удаление", f"Удалить {app.name}?")
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.enqueue(Task("remove", f"Удаление {app.name}", system.uninstall_argv(app), app))
            return
        deps = self.missing_deps(app)
        needs_flatpak = any(a.type == FLATPAK for a in [app, *deps])
        if needs_flatpak and not self.env_ready() and not self.setup_pending():
            answer = QMessageBox.question(
                self, "Нужен Flatpak",
                f"Для установки {app.name} нужен Flatpak с репозиторием Flathub. "
                "Настроить сейчас?")
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.start_setup()

        shortcut = False
        if system.supports_shortcut(app):
            text = f"Добавить {app.name} на рабочий стол?"
            if deps:
                text += f"\n\nВместе с ним установится: {', '.join(d.name for d in deps)}."
            shortcut = self.ask("Ярлык на рабочем столе", text, "Добавить", "Не надо")

        for dep in deps:
            self.enqueue(Task("install", f"Установка {dep.name}", system.install_argv(dep), dep))
        self.enqueue(Task("install", f"Установка {app.name}", system.install_argv(app), app, shortcut))

    def missing_deps(self, app: App) -> list[App]:
        deps = []
        for ref in app.requires:
            dep = self.by_ref.get(ref) or self.by_ref.get(ref.lower())
            if dep and dep is not app and not self.cards[dep.key].installed \
                    and dep.key not in self.busy_keys():
                deps.append(dep)
        return deps

    def ask(self, title: str, text: str, yes: str, no: str) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(QMessageBox.Icon.Question)
        box.setText(text)
        yes_button = box.addButton(yes, QMessageBox.ButtonRole.YesRole)
        box.addButton(no, QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(yes_button)
        box.exec()
        return box.clickedButton() is yes_button

    def enqueue(self, task: Task, front: bool = False) -> None:
        if front:
            self.queue.appendleft(task)
        else:
            self.queue.append(task)
        if task.app:
            self.cards[task.app.key].set_state("queued")
        self.start_next()

    def start_next(self) -> None:
        if self.worker or not self.queue:
            return
        task = self.queue.popleft()
        if task.kind == "install" and task.app and task.app.type == FLATPAK and not self.env_ready():
            self.log.appendPlainText(f"— Пропущено: {task.title} (Flatpak не настроен)")
            self.cards[task.app.key].set_state("missing")
            self.start_next()
            return

        self.current = task
        self.log.appendPlainText(f"\n▶ {task.title}\n$ {' '.join(task.argv)}")
        self.status.setText(f"{task.title}…")
        self.progress.setRange(0, 0)  # «бегущая» полоса, пока нет процентов
        self.progress.show()
        self.cancel_button.setVisible(task.kind != "setup")
        if task.app:
            self.cards[task.app.key].set_state("installing" if task.kind == "install" else "removing")

        self.worker = CommandWorker(task.argv, self)
        self.worker.output.connect(self.log.appendPlainText)
        self.worker.progress.connect(self.on_progress)
        self.worker.completed.connect(self.on_completed)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.start()

    def on_progress(self, percent: int) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(percent)
        task = self.current
        if task:
            self.status.setText(f"{task.title}… {percent}%")
            if task.app and task.kind == "install":
                self.cards[task.app.key].set_state("installing", percent)

    def cancel_current(self) -> None:
        if self.worker:
            self.status.setText("Отмена…")
            self.worker.cancel()

    def on_completed(self, code: int, tail: str) -> None:
        task, self.current, self.worker = self.current, None, None
        self.cancel_button.hide()
        self.progress.hide()

        if task.kind == "setup":
            self.banner_button.setEnabled(True)
            self.check_environment()
        if code == 0 and task.app:
            self.update_shortcut(task)
        self.refresh_states()

        if code == 0:
            done = {"install": "установлено", "remove": "удалено", "setup": "готово"}[task.kind]
            message = f"{task.app.name}: {done}" if task.app else f"{task.title}: {done}"
            if task.kind == "setup" and self.env_ready():
                message += ". Ярлыки Flatpak-приложений появятся в меню после перезахода в систему."
            self.status.setText(f"✓  {message}")
            self.log.appendPlainText(f"✔ {message}")
        elif code == CANCELLED:
            self.status.setText(f"{task.title}: отменено")
            self.log.appendPlainText("✖ Отменено")
        else:
            if code == START_FAILED:
                reason = f"Не удалось запустить команду: {tail}"
            elif task.argv[0] == "pkexec" and code in (126, 127):
                reason = "Авторизация отменена или не разрешена."
            else:
                reason = f"Код выхода {code}.\n\n{tail}" if tail else f"Код выхода {code}."
            self.status.setText(f"✗  {task.title}: ошибка")
            self.log.appendPlainText(f"✖ Ошибка (код {code})")
            QMessageBox.warning(self, "Ошибка", f"{task.title} не удалась.\n\n{reason}")

        self.start_next()

    def update_shortcut(self, task: Task) -> None:
        try:
            if task.kind == "install" and task.shortcut:
                path = system.create_shortcut(task.app)
                if path:
                    self.log.appendPlainText(f"★ Ярлык на рабочем столе: {path}")
                else:
                    self.log.appendPlainText("— Ярлык не найден, на рабочий стол не добавлен")
            elif task.kind == "remove":
                path = system.remove_shortcut(task.app)
                if path:
                    self.log.appendPlainText(f"— Ярлык убран с рабочего стола: {path}")
        except OSError as e:
            self.log.appendPlainText(f"— Не удалось изменить ярлык: {e}")

    def closeEvent(self, event) -> None:
        if self.worker:
            answer = QMessageBox.question(
                self, "NeyStore", "Идёт установка. Прервать и закрыть?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.queue.clear()
            self.worker.cancel()
            self.worker.wait(5000)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("NeyStore")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("neystore")
    app.setWindowIcon(app_icon())
    theme.apply(app)

    path = default_catalog_path()
    try:
        apps, warnings = load_catalog(path)
    except CatalogError as e:
        QMessageBox.critical(None, "NeyStore", f"Не удалось загрузить список приложений.\n\n{e}")
        return 1

    window = MainWindow(apps)
    window.show()
    if warnings:
        QMessageBox.warning(window, "apps.json", "Некоторые записи пропущены:\n\n" + "\n".join(warnings))
    QTimer.singleShot(300, window.prompt_setup_on_start)
    return app.exec()
