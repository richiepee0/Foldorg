"""Light and dark colors taken from the logo."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

RESOURCES = Path(__file__).resolve().parents[2] / "resources"
LARGE_FILE_COLOR = "#e5484d"  # readable on both themes

_LIGHT = {
    "window": "#ffffff", "surface": "#f5f6f3", "border": "#dde2dc", "text": "#1f2a24",
    "muted": "#67736b", "accent": "#3f6b50", "accentHover": "#335841", "accentText": "#ffffff",
    "selection": "#dcebdc", "warning": "#9a5b00", "check": "check-light.svg",
}
_DARK = {
    "window": "#171b19", "surface": "#20261f", "border": "#36413a", "text": "#eef2ee",
    "muted": "#9ca9a0", "accent": "#8fbc8b", "accentHover": "#a3cc9f", "accentText": "#11201a",
    "selection": "#2f4537", "warning": "#f0b45c", "check": "check-dark.svg",
}


def apply_theme(dark: bool) -> None:
    app = QApplication.instance()
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    try:
        template = (RESOURCES / "styles.qss").read_text(encoding="utf-8")
    except OSError:
        return
    palette = {**(_DARK if dark else _LIGHT), "resources": RESOURCES.as_posix()}
    app.setStyleSheet(re.sub(r"@(\w+)", lambda match: palette[match.group(1)], template))
