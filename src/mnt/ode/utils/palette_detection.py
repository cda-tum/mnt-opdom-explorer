"""Helpers for detecting the current palette mode."""

from __future__ import annotations

from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import QApplication


def is_dark_mode() -> bool:
    """Return whether the current application uses a dark window background."""
    app = QApplication.instance()
    return isinstance(app, QApplication) and app.palette().color(QPalette.ColorRole.Window).lightness() < 128
