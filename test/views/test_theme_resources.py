"""Rendering of the packaged logos and icons under Qt's active palette."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from PyQt6.QtGui import QColor, QPalette

from mnt.ode.utils.icon_loader import IconLoader
from mnt.ode.utils.theme import get_theme_colors

if TYPE_CHECKING:
    from pathlib import Path

    from PyQt6.QtWidgets import QApplication


def test_icon_loader_refreshes_when_system_theme_changes(qapp: QApplication) -> None:
    """The logo and text contrast follow a running application's palette change."""
    original = qapp.palette()
    palette = QPalette(original)
    loader = IconLoader()
    try:
        for window_color, theme in (("white", "light"), ("black", "dark")):
            palette.setColor(QPalette.ColorRole.Window, QColor(window_color))
            qapp.setPalette(palette)
            loader.refresh_mode()
            assert loader.load_mnt_logo_path().name == f"nanotech-toolkit-{theme}-mode.svg"
            assert loader.get_icon_color().lightness() != QColor(window_color).lightness()
            colors = get_theme_colors()
            assert (colors["text_primary"].lightness() > colors["background_primary"].lightness()) == (theme == "dark")
            assert not loader.svg_to_icon(loader.load_mnt_logo_path()).isNull()
    finally:
        qapp.setPalette(original)


@pytest.mark.usefixtures("qapp")
def test_svg_icon_rejects_missing_and_invalid_files(tmp_path: Path) -> None:
    """Distinguish a missing asset from an existing file that Qt cannot render."""
    path = tmp_path / "icon.svg"
    with pytest.raises(FileNotFoundError) as missing:
        IconLoader.svg_to_icon(path)
    assert str(path) in str(missing.value)
    path.write_text("<svg", encoding="utf-8")
    with pytest.raises(RuntimeError) as malformed:
        IconLoader.svg_to_icon(path)
    assert str(path) in str(malformed.value)
