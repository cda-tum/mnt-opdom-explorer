"""Theme-related utilities independent of widget construction."""

from __future__ import annotations

from PyQt6.QtGui import QColor

from .palette_detection import is_dark_mode


def get_theme_colors() -> dict[str, QColor]:
    """Return semantic colors for the current application theme.

    The returned colors are derived from the currently active palette mode and
    can be consumed by views and view models without importing from the view
    layer.

    Returns:
        A mapping of semantic color names to ``QColor`` values.
    """
    if is_dark_mode():
        return {
            "background_primary": QColor("#2D333B"),
            "background_secondary": QColor("#3C444D"),
            "background_tertiary": QColor("#4A525A"),
            "text_primary": QColor("#E0E0E0"),
            "text_secondary": QColor("#B0B0B0"),
            "text_disabled": QColor("#777777"),
            "border_primary": QColor("#4A4A4A"),
            "border_secondary": QColor("#5A626A"),
            "accent_main": QColor("#005A9E"),
            "accent_secondary": QColor("#00ADAE"),
            "accent_tertiary": QColor("#FF8C00"),
        }
    return {
        "background_primary": QColor("#FFFFFF"),
        "background_secondary": QColor("#F0F0F0"),
        "background_tertiary": QColor("#E0E0E0"),
        "text_primary": QColor("#222222"),
        "text_secondary": QColor("#555555"),
        "text_disabled": QColor("#AAAAAA"),
        "border_primary": QColor("#C0C0C0"),
        "border_secondary": QColor("#D0D0D0"),
        "accent_main": QColor("#005A9E"),
        "accent_secondary": QColor("#00ADAE"),
        "accent_tertiary": QColor("#FFA500"),
    }
