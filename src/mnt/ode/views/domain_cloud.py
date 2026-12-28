"""Interactive OpenGL point cloud with projected physical tick labels."""

from __future__ import annotations

import logging
from math import cos, radians, sin, sqrt
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QFont, QPainter, QVector3D
from PyQt6.QtWidgets import QHBoxLayout, QWidget

from ..utils.colors import parse_color
from .domain_plot import LABELS, Palette, plot_axis

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from ..models import OperationalDomainPlotOptions
    from ..services.operational_domain_plotting_service import DomainPlot

logger = logging.getLogger(__name__)


def coordinate_colors(
    y: NDArray[np.float64], z: NDArray[np.float64], options: OperationalDomainPlotOptions
) -> NDArray[np.float64]:
    """Return one RGB gradient color per operational site from physical Y and Z magnitudes."""
    try:
        start = parse_color(options.three_d_color_start).getRgbF()[:3]
        end = parse_color(options.three_d_color_end).getRgbF()[:3]
    except ValueError:
        logger.warning("Invalid 3D gradient, using default colors.")
        start = parse_color("#801A99").getRgbF()[:3]
        end = parse_color("#FF0000").getRgbF()[:3]
    y, z = np.abs(y), np.abs(z)
    fy = (y - y.min()) / (np.ptp(y) or 1)
    fz = (z - z.min()) / (np.ptp(z) or 1)
    return np.clip((1 - fz[:, None]) * start + fy[:, None] * end, 0, 1)


class DomainCloud(gl.GLViewWidget):
    """Rotate the original samples in a normalized box without changing their physical labels."""

    def __init__(self, data: DomainPlot, palette: Palette) -> None:
        """Upload only sampled points. Ordinary 3D plots show the operational subset."""
        super().__init__()
        o = data.options
        self.options = o
        assert data.z is not None
        assert o.z_param is not None
        self.setBackgroundColor(parse_color(o.background_color))
        self.setCameraPosition(distance=4.9, elevation=30, azimuth=45)
        self.dimensions = (o.x_param, o.y_param, o.z_param)
        columns = (data.x, data.y, data.z)
        self.axes = (
            plot_axis(data.x, o.x_range, log=o.x_log),
            plot_axis(data.y, o.y_range, log=o.y_log),
            plot_axis(data.z, o.z_range, log=o.z_log),
        )
        self._grid = gl.GLLinePlotItem(mode="lines", color=(0.68, 0.7, 0.74, 1.0), glOptions="opaque")
        self.addItem(self._grid)
        self._corner = None
        self._has_temperature = data.kelvin is not None
        self._annotations = []
        show_failed = data.kelvin is not None and o.include_non_operational
        mask = np.where(
            data.operational, o.operational_marker_size > 0, show_failed and o.non_operational_marker_size > 0
        )
        if not mask.any():
            return
        positions = np.empty((mask.sum(), 3), dtype=np.float32)
        for i, (axis, values) in enumerate(zip(self.axes, columns, strict=True)):
            v = values[mask]
            positions[:, i] = ((np.log10(v) if axis.log else v) - axis.low) / (axis.high - axis.low) - 0.5
        positions[:, 2] *= 0.75
        colors = palette.colors[palette.indices[mask]].astype(np.float32) / 255
        if data.kelvin is None and o.three_d_color_by_coords:
            colors[:, :3] = coordinate_colors(data.y[mask], data.z[mask], o)
        sizes = np.where(
            data.operational[mask], sqrt(o.operational_marker_size) + 1, sqrt(o.non_operational_marker_size) + 1
        )
        self.addItem(
            gl.GLScatterPlotItem(
                pos=positions,
                color=colors,
                size=sizes * o.figure_dpi / 72 * self.devicePixelRatioF(),
                pxMode=True,
                glOptions="translucent",
            )
        )

    def _update_axes(self) -> None:
        """Keep grid planes behind the cloud as the camera crosses a quadrant."""
        azimuth = radians(self.opts["azimuth"])
        x = 0.5 if cos(azimuth) >= 0 else -0.5
        y = 0.5 if sin(azimuth) >= 0 else -0.5
        z = -0.375 if self.opts["elevation"] >= 0 else 0.375
        if self._corner == (x, y, z):
            return
        self._corner = (x, y, z)
        lines = []
        self._annotations.clear()
        for i, t in enumerate(np.linspace(-0.5, 0.5, 6)):
            lines.extend(
                [
                    (t, -0.5, z),
                    (t, 0.5, z),
                    (-0.5, t, z),
                    (0.5, t, z),
                    (t, -y, -0.375),
                    (t, -y, 0.375),
                    (-x, t, -0.375),
                    (-x, t, 0.375),
                    (-x, -0.5, t * 0.75),
                    (-x, 0.5, t * 0.75),
                    (-0.5, -y, t * 0.75),
                    (0.5, -y, t * 0.75),
                ]
            )
            for axis, pos in zip(
                self.axes,
                ((t, 1.13 * y, z * 1.1), (1.13 * x, t, z * 1.1), (1.16 * x, -1.16 * y, t * 0.75)),
                strict=True,
            ):
                self._annotations.append((QVector3D(*pos), axis.ticks()[i][1], False))
        for dim, pos in zip(
            self.dimensions, ((0, 1.45 * y, z * 1.2), (1.45 * x, 0, z * 1.2), (1.42 * x, -1.42 * y, 0)), strict=True
        ):
            self._annotations.append((QVector3D(*pos), LABELS[dim], True))
        self._grid.setData(pos=np.asarray(lines))

    def paintGL(self) -> None:  # noqa: N802 - Qt override
        """Render the GPU scene and project its labels through the same camera."""
        self._update_axes()
        self.opts["fov"] = min(85, 30 * max(1.0, 0.75 * self.width() / max(1, self.height())))
        super().paintGL()
        viewport = (0, 0, self.width(), self.height())
        matrix = self.projectionMatrix(viewport, viewport) * self.viewMatrix()
        with QPainter(self) as painter:
            for loc, text, is_label in self._annotations:
                p = matrix.map(loc)
                px, py = (p.x() + 1) * self.width() / 2, (1 - p.y()) * self.height() / 2
                painter.setPen(parse_color(self.options.label_color if is_label else self.options.axes_color))
                font = QFont(self.font())
                font.setBold(is_label)
                painter.setFont(font)
                painter.drawText(QRectF(px - 50, py - 12, 100, 24), Qt.AlignmentFlag.AlignCenter, text)
            if self.options.show_legend and not self._has_temperature and self.options.operational_marker_size:
                painter.setPen(parse_color(self.options.label_color))
                painter.drawText(28, 22, "Operational")
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(parse_color(self.options.operational_marker_color))
                painter.drawEllipse(12, 13, 8, 8)
            if self.options.title:
                painter.setPen(parse_color(self.options.title_color))
                painter.drawText(QRectF(0, 0, self.width(), 30), Qt.AlignmentFlag.AlignCenter, self.options.title)


def cloud_widget(data: DomainPlot) -> QWidget:
    """Return a live 3D canvas and optional temperature scale."""
    palette = Palette(data)
    cloud = DomainCloud(data, palette)
    if palette.levels is None:
        return cloud
    panel = QWidget()
    layout = QHBoxLayout(panel)
    layout.addWidget(cloud, 1)
    key = pg.GraphicsLayoutWidget()
    key.setBackground(parse_color(data.options.background_color))
    key.setFixedWidth(130)
    key.addItem(palette.colorbar())
    layout.addWidget(key)
    return panel
