"""Rasterize SVGs on the GUI thread."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QPainter, QPixmap

if TYPE_CHECKING:
    from PyQt6.QtSvg import QSvgRenderer


def render_pixmap(renderer: QSvgRenderer, size: QSize, pixel_ratio: float = 1.0) -> QPixmap:
    """Render directly into the physical pixels for a logical size and device pixel ratio."""
    if not renderer.isValid() or size.isEmpty():
        return QPixmap()
    pixmap = QPixmap(size * pixel_ratio)
    pixmap.setDevicePixelRatio(pixel_ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:
        renderer.render(painter, QRectF(0, 0, size.width(), size.height()))
    return pixmap
