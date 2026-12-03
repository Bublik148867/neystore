"""Тёмная сине-фиолетовая тема NeyStore."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

BG = "#0c0d21"
SURFACE = "#12132f"
CARD = "#181a3f"
CARD_HOVER = "#1f2154"
BORDER = "#272a5e"
BORDER_HOVER = "#5546c9"
ACCENT = "#7c5cff"       # фиолетовый
ACCENT_2 = "#4d7dff"     # синий
TEXT = "#eceaff"
MUTED = "#9896c8"
DANGER = "#ff5c8a"
SUCCESS = "#3ddc97"
TRACK = "#23255a"

# Пары цветов для аватарок-заглушек (когда нет иконки).
AVATAR_GRADIENTS = [
    ("#7c5cff", "#4d7dff"), ("#ff7a59", "#ff3d7f"), ("#2bd4a4", "#2f86ff"),
    ("#ffb547", "#ff6a3d"), ("#b45cff", "#ff5cc8"), ("#4dd0ff", "#5b5cff"),
]

STYLE = f"""
* {{ outline: none; }}
QWidget {{ color: {TEXT}; }}
QMainWindow, QWidget#central, QWidget#content {{ background: {BG}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}

/* ---- боковая панель ---- */
QFrame#sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QLabel#logo {{ font-size: 16pt; font-weight: 800; }}
QLabel#logoSub {{ color: {MUTED}; font-size: 8pt; }}
QLabel#sideHeader {{ color: {MUTED}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#sideFooter {{ color: {MUTED}; font-size: 8pt; }}
QListWidget#categories {{ background: transparent; border: none; font-size: 10pt; }}
QListWidget#categories::item {{ color: {MUTED}; padding: 9px 12px; margin: 1px 0; border-radius: 10px; }}
QListWidget#categories::item:hover {{ background: rgba(255, 255, 255, 0.04); color: {TEXT}; }}
QListWidget#categories::item:selected {{
    color: white; font-weight: 600;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 rgba(124, 92, 255, 0.55), stop:1 rgba(77, 125, 255, 0.18));
}}

/* ---- верхняя строка ---- */
QLineEdit#search {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 9px 14px; font-size: 10pt; selection-background-color: {ACCENT};
}}
QLineEdit#search:focus {{ border-color: {ACCENT}; background: #15173a; }}

QPushButton#ghost, QToolButton#ghost {{
    background: #1a1c46; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 8px 14px; font-weight: 600;
}}
QPushButton#ghost:hover, QToolButton#ghost:hover {{ border-color: {ACCENT}; background: #20235a; }}
QToolButton#ghost:checked {{ border-color: {ACCENT}; background: rgba(124, 92, 255, 0.25); }}

/* ---- баннер «нет Flatpak» ---- */
QFrame#banner {{ background: rgba(255, 184, 77, 0.10); border: 1px solid rgba(255, 184, 77, 0.45);
                 border-radius: 12px; }}
QFrame#banner QLabel {{ color: #ffd59a; background: transparent; }}

QFrame#updateBanner {{ border-radius: 12px; border: 1px solid rgba(124, 92, 255, 0.6);
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 rgba(124, 92, 255, 0.28), stop:1 rgba(77, 125, 255, 0.14)); }}
QFrame#updateBanner QLabel {{ background: transparent; }}

/* ---- шапка ---- */
QFrame#hero {{
    border-radius: 18px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #2a1f78, stop:0.5 #4b34c4, stop:1 #2453c9);
}}
QFrame#hero QLabel {{ background: transparent; color: white; }}
QLabel#heroTitle {{ font-size: 20pt; font-weight: 800; }}
QLabel#heroText {{ color: rgba(255, 255, 255, 0.80); font-size: 10pt; }}
QLabel#heroStat {{ font-size: 22pt; font-weight: 800; }}
QLabel#heroStatLabel {{ color: rgba(255, 255, 255, 0.70); font-size: 8pt; }}
QFrame#heroStats {{ background: rgba(255, 255, 255, 0.10); border-radius: 14px; }}

QLabel#sectionTitle {{ font-size: 14pt; font-weight: 700; }}
QLabel#sectionCount {{ color: {MUTED}; font-size: 10pt; }}
QLabel#empty {{ color: {MUTED}; font-size: 11pt; padding: 60px; }}

/* ---- карточки ---- */
QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 16px; }}
QFrame#card:hover {{ background: {CARD_HOVER}; border-color: {BORDER_HOVER}; }}
QFrame#card QLabel {{ background: transparent; }}
QFrame#card QLabel#appName {{ font-size: 12pt; font-weight: 700; }}
QFrame#card QLabel#desc {{ color: {MUTED}; }}
QFrame#card QLabel#chip {{ color: #cfc6ff; background: rgba(124, 92, 255, 0.18); border-radius: 9px;
               padding: 2px 9px; font-size: 8pt; font-weight: 600; }}
QFrame#card QLabel#source {{ color: {MUTED}; font-size: 8pt; }}
QFrame#card QLabel#badge {{ color: {SUCCESS}; background: rgba(61, 220, 151, 0.12); border-radius: 9px;
                padding: 2px 9px; font-size: 8pt; font-weight: 700; }}

QPushButton[role] {{ border-radius: 10px; padding: 9px 12px; font-weight: 700; font-size: 10pt; }}
QPushButton[role="install"] {{
    color: white; border: none;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_2});
}}
QPushButton[role="install"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8f73ff, stop:1 #6690ff);
}}
QPushButton[role="install"]:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6847f0, stop:1 #3d6af0);
}}
QPushButton[role="remove"] {{ color: {DANGER}; background: rgba(255, 92, 138, 0.08);
                              border: 1px solid rgba(255, 92, 138, 0.45); }}
QPushButton[role="remove"]:hover {{ background: rgba(255, 92, 138, 0.18); border-color: {DANGER}; }}
QPushButton[role="busy"] {{ color: {TEXT}; background: {TRACK}; border: none; }}

/* ---- нижняя панель ---- */
QFrame#bottomBar {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
QLabel#status {{ color: {MUTED}; }}
QProgressBar {{ background: {TRACK}; border: none; border-radius: 4px; max-height: 8px; }}
QProgressBar::chunk {{ border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_2}); }}
QPlainTextEdit#log {{ background: #08091a; color: #b9b7e6; border: 1px solid {BORDER};
                      border-radius: 10px; padding: 6px; font-family: "JetBrains Mono", monospace;
                      font-size: 9pt; selection-background-color: {ACCENT}; }}

/* ---- прокрутка, подсказки, диалоги ---- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: #34377a; border-radius: 3px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QToolTip {{ background: #1f2150; color: {TEXT}; border: 1px solid {BORDER}; padding: 5px 8px; }}
QMessageBox {{ background: {SURFACE}; }}
QMessageBox QLabel {{ color: {TEXT}; }}
QMessageBox QPushButton {{ background: #1f2252; color: {TEXT}; border: 1px solid {BORDER};
                           border-radius: 8px; padding: 7px 18px; min-width: 70px; }}
QMessageBox QPushButton:hover {{ border-color: {ACCENT}; }}
QMessageBox QPushButton:default {{ border: none;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_2}); }}
"""


def busy_button_style(percent: int) -> str:
    """Кнопка, которая сама заполняется градиентом по мере установки."""
    if percent < 0:
        return ""
    f = max(0.0, min(percent / 100, 1.0))
    if f <= 0:
        return ""
    if f >= 1:
        bg = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT_2})"
    else:
        bg = (f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:{f:.3f} {ACCENT_2}, "
              f"stop:{f + 0.001:.3f} {TRACK}, stop:1 {TRACK})")
    return f"QPushButton {{ background: {bg}; color: white; }}"


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")

    font = QFont()
    font.setFamilies(["Inter", "Noto Sans", "Cantarell", "Sans Serif"])
    font.setPointSize(10)
    app.setFont(font)

    pal = QPalette()
    colors = {
        QPalette.ColorRole.Window: BG, QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: SURFACE, QPalette.ColorRole.AlternateBase: CARD,
        QPalette.ColorRole.Text: TEXT, QPalette.ColorRole.Button: "#1f2252",
        QPalette.ColorRole.ButtonText: TEXT, QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: "#ffffff", QPalette.ColorRole.ToolTipBase: "#1f2150",
        QPalette.ColorRole.ToolTipText: TEXT, QPalette.ColorRole.PlaceholderText: MUTED,
        QPalette.ColorRole.Link: ACCENT_2, QPalette.ColorRole.Mid: BORDER,
        QPalette.ColorRole.Dark: "#08091a", QPalette.ColorRole.Light: "#2c2f6e",
    }
    for role, color in colors.items():
        pal.setColor(role, QColor(color))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(MUTED))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(MUTED))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
