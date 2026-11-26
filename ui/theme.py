from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from core.app_theme import DEFAULT_THEME, normalize_theme
from core.paths import resource_path

THEME_DARK = DEFAULT_THEME

COLOR_BG = "#15171C"
COLOR_PANEL = "#1E2128"
COLOR_PANEL_HOVER = "#262A33"
COLOR_TEXT = "#E6E6E6"
COLOR_TEXT_MUTED = "#9BA1A6"
COLOR_ACCENT = "#E5A00D"
COLOR_ACCENT_HOVER = "#F0B429"
COLOR_ERROR = "#E5484D"
COLOR_SUCCESS = "#30A46C"
COLOR_BORDER = "#2C313A"

RADIUS_MD = "8px"
SPACE_SM = "8px"
SPACE_MD = "12px"
SPACE_LG = "16px"

_GROUP = QPalette.ColorGroup.All


def style_path() -> Path:
    return resource_path("ui/style.qss")


def load_stylesheet() -> str:
    path = style_path()
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def icon_path(name: str) -> Path:
    return resource_path(f"ui/icons/{name}.svg")


def _repolish_app(app: QApplication) -> None:
    style = app.style()
    if style is None:
        return
    for widget in app.allWidgets():
        style.unpolish(widget)
        style.polish(widget)
        widget.update()


def apply_theme(app: QApplication, theme: str) -> None:
    _ = normalize_theme(theme)
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(_GROUP, QPalette.ColorRole.Window, QColor(COLOR_BG))
    palette.setColor(_GROUP, QPalette.ColorRole.WindowText, QColor(COLOR_TEXT))
    palette.setColor(_GROUP, QPalette.ColorRole.Base, QColor(COLOR_BG))
    palette.setColor(_GROUP, QPalette.ColorRole.AlternateBase, QColor(COLOR_PANEL_HOVER))
    palette.setColor(_GROUP, QPalette.ColorRole.Text, QColor(COLOR_TEXT))
    palette.setColor(_GROUP, QPalette.ColorRole.Button, QColor(COLOR_PANEL))
    palette.setColor(_GROUP, QPalette.ColorRole.ButtonText, QColor(COLOR_TEXT))
    palette.setColor(_GROUP, QPalette.ColorRole.Highlight, QColor(COLOR_ACCENT))
    palette.setColor(_GROUP, QPalette.ColorRole.HighlightedText, QColor(COLOR_BG))
    palette.setColor(_GROUP, QPalette.ColorRole.PlaceholderText, QColor(COLOR_TEXT_MUTED))
    app.setPalette(palette)
    app.setStyleSheet(load_stylesheet())
    _repolish_app(app)