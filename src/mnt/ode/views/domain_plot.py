"""PyQtGraph display of a prepared domain and its selected parameter point."""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import log10, sqrt
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QComboBox, QGraphicsItem, QLabel, QVBoxLayout, QWidget

from ..models import SweepDimension
from ..utils.colors import parse_color

if TYPE_CHECKING:
    from numpy.typing import NDArray
    from PyQt6.QtGui import QMouseEvent, QPaintEvent

    from ..services.operational_domain_plotting_service import DomainPlot

LABELS = {
    SweepDimension.EPSILON_R: "εᵣ",
    SweepDimension.LAMBDA_TF: "λTF [nm]",
    SweepDimension.MU_MINUS: "μ₋ [eV]",
}


@dataclass(frozen=True)
class PlotAxis:
    """Map physical sweep coordinates to the linear space of the view."""

    low: float
    high: float
    log: bool

    def project(self, value: float) -> float:
        """Return the display position of a physical value."""
        return log10(value) if self.log else value

    def physical(self, position: float) -> float:
        """Return the physical value at a display position."""
        return 10**position if self.log else position

    def ticks(self) -> list[tuple[float, str]]:
        """Return axis ticks labelled in physical units."""
        return [(p, f"{self.physical(p):.6g}") for p in np.linspace(self.low, self.high, 6)]


def plot_axis(values: NDArray[np.float64], bounds: tuple[float, float] | None, *, log: bool) -> PlotAxis:
    """Return a non-degenerate display range, including for single-point searches."""
    if bounds is not None:
        low, high = bounds
    elif values.size:
        low, high = float(np.min(values)), float(np.max(values))
    else:
        low, high = 1.0, 10.0
    if log:
        low, high = log10(low), log10(high)
    if low == high:
        margin = max(abs(low) * 0.05, 0.001)
        low, high = low - margin, high + margin
    return PlotAxis(low, high, log)


class Palette:
    """Share the status and Kelvin colors between image, scatter and OpenGL plots."""

    def __init__(self, data: DomainPlot) -> None:
        """Reserve index zero for failed points, independently of their stored temperature."""
        options = data.options
        self.failed = parse_color(options.non_operational_marker_color)
        self.failed.setAlphaF(options.non_operational_marker_alpha if options.include_non_operational else 0)
        self.passed = parse_color(options.operational_marker_color)
        self.label_color = options.label_color
        self.levels = data.temperature_range
        self.cmap = pg.colormap.get("viridis")
        self.colors = np.array([self.failed.getRgb(), self.passed.getRgb()], dtype=np.uint8)
        self.indices = data.operational.astype(np.uint8)
        if self.levels is not None and data.kelvin is not None:
            low, high = self.levels
            ramp = self.cmap.getLookupTable(nPts=256, alpha=True)
            self.colors = np.vstack((self.colors[:1], ramp))
            self.indices = np.zeros(data.x.size, dtype=np.uint16)
            scale = (data.kelvin[data.operational] - low) / (high - low)
            self.indices[data.operational] = 1 + np.clip(scale * 256, 0, 255).astype(np.uint16)

    def colorbar(self) -> pg.ColorBarItem:
        """Build the read-only temperature key in kelvin."""
        bar = pg.ColorBarItem(values=self.levels, colorMap=self.cmap, interactive=False, colorMapMenu=False)
        bar.getAxis("left").setLabel("Critical temperature (K)", color=self.label_color)
        bar.axis.setTextPen(parse_color(self.label_color))
        bar.axis.setPen(parse_color(self.label_color))
        return bar


class Domain2D(pg.PlotWidget):
    """Show a complete grid as an image or render only sampled coordinates."""

    selected = pyqtSignal(float, float, arguments=[])

    def __init__(self, data: DomainPlot) -> None:
        """Create the plot on the GUI thread."""
        o = data.options
        self.options = o
        self.selection: tuple[float, float, str] | None = None
        super().__init__(background=parse_color(o.background_color))
        self.x_axis = plot_axis(data.x, o.x_range, log=o.x_log)
        self.y_axis = plot_axis(data.y, o.y_range, log=o.y_log)
        p = self.getPlotItem()
        p.setMenuEnabled(False)
        p.hideButtons()
        p.setMouseEnabled(x=False, y=False)
        p.layout.setContentsMargins(10, 18, 24, 10)
        if o.title:
            p.setTitle(o.title, color=o.title_color)
        for side, dimension, axis in (("bottom", o.x_param, self.x_axis), ("left", o.y_param, self.y_axis)):
            item = p.getAxis(side)
            item.setPen(parse_color(o.axes_color))
            item.setTextPen(parse_color(o.axes_color))
            item.setLabel(text=LABELS[dimension], color=o.label_color)
            item.setTicks([axis.ticks()])
            item.setStyle(hideOverlappingLabels=False)
        p.getViewBox().setBorder(parse_color(o.axes_color))
        p.setRange(xRange=(self.x_axis.low, self.x_axis.high), yRange=(self.y_axis.low, self.y_axis.high), padding=0)
        palette = Palette(data)
        if data.grid is not None:
            image = pg.ImageItem(
                palette.colors[palette.indices[data.grid.rows]],
                axisOrder="row-major",
                autoLevels=False,
                autoDownsample=False,
            )
            x0, x1, y0, y1 = data.grid.extent
            image.setRect(QRectF(x0, y0, x1 - x0, y1 - y0))
            p.addItem(image)
        else:
            x = np.log10(data.x) if o.x_log else data.x
            y = np.log10(data.y) if o.y_log else data.y
            size = o.operational_marker_size
            brush = QBrush(palette.passed)
            if data.kelvin is not None:
                brushes = np.array([QBrush(QColor(*map(int, c))) for c in palette.colors], dtype=object)
                brush = brushes[palette.indices[data.operational]].tolist()
                size = sqrt(size)
            layers = [(data.operational, brush, size)]
            if o.include_non_operational:
                layers.append((~data.operational, QBrush(palette.failed), o.non_operational_marker_size))
            for mask, fill, diameter in layers:
                if not mask.any():
                    continue
                points = pg.ScatterPlotItem(
                    x=x[mask], y=y[mask], brush=fill, pen=None, size=(diameter + 1) * o.figure_dpi / 72
                )
                points.setCacheMode(QGraphicsItem.CacheMode.DeviceCoordinateCache)
                p.addItem(points)
        if palette.levels is not None:
            p.layout.addItem(palette.colorbar(), 2, 5)
        elif o.show_legend and data.kelvin is None:
            legend = p.addLegend(offset=(10, 10), brush=o.background_color, labelTextColor=o.label_color)
            for text, color in (("Operational", palette.passed), ("Non-Operational", palette.failed)):
                if color.alpha():
                    legend.addItem(
                        pg.ScatterPlotItem(pen=None, brush=color, symbol="s" if data.grid else "o", size=8), text
                    )

    def mousePressEvent(self, ev: QMouseEvent | None) -> None:  # noqa: N802 - Qt override
        """Convert a plot click back to physical units before snapping in the view model."""
        if ev is None:
            return
        scene = self.mapToScene(ev.pos())
        box = self.getViewBox()
        if ev.button() == Qt.MouseButton.LeftButton and box.sceneBoundingRect().contains(scene):
            pt = box.mapSceneToView(scene)
            self.selected.emit(self.x_axis.physical(pt.x()), self.y_axis.physical(pt.y()))
            ev.accept()
            return
        super().mousePressEvent(ev)

    def highlight(self, point: tuple[float, float, str] | None) -> None:
        """Refresh the point overlay without rebuilding the sample layers."""
        self.selection = point
        viewport = self.viewport()
        if viewport is not None:
            viewport.update()

    def paintEvent(self, ev: QPaintEvent | None) -> None:  # noqa: N802 - Qt override
        """Draw the selection over the cached points using the current view transform."""
        super().paintEvent(ev)
        if self.selection is None:
            return
        x, y, text = self.selection
        scene = self.getViewBox().mapViewToScene(QPointF(self.x_axis.project(x), self.y_axis.project(y)))
        pos = QPointF(self.mapFromScene(scene))
        o = self.options
        radius = sqrt(o.highlight_dot_size) * o.figure_dpi / 144
        with QPainter(self.viewport()) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(Qt.GlobalColor.black, 0.7))
            painter.setBrush(parse_color(o.highlight_dot_color))
            painter.drawEllipse(pos, radius, radius)
            font = QFont(self.font())
            font.setPointSize(o.highlight_label_font_size)
            painter.setFont(font)
            rect = painter.fontMetrics().boundingRect(text).adjusted(-5, -3, 5, 3)
            rect.moveCenter(pos.toPoint())
            rect.moveBottom(round(pos.y() - radius))
            painter.fillRect(rect, QColor(255, 255, 255, 210))
            painter.setPen(parse_color(o.highlight_label_color))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


class DomainSlices(QWidget):
    """Expose the measured planes of a 3D search when OpenGL is unavailable."""

    def __init__(self, data: DomainPlot) -> None:
        """Allow only sampled Z values and keep the original physical axis order."""
        super().__init__()
        assert data.z is not None
        assert data.options.z_param is not None
        self._data = data
        self._levels = np.unique(data.z)
        self._layout = QVBoxLayout(self)
        self._layout.addWidget(QLabel("OpenGL unavailable. Showing sampled slices."))
        self._plot: Domain2D | None = None
        selector = QComboBox()
        label = LABELS[data.options.z_param]
        selector.addItems([f"{label} = {z:.10g}" for z in self._levels])
        selector.currentIndexChanged.connect(self._show_slice)
        self._layout.addWidget(selector)
        if self._levels.size:
            self._show_slice(0)
        else:
            self._layout.addWidget(QLabel("No sampled points."))

    def _show_slice(self, index: int) -> None:
        data = self._data
        assert data.z is not None
        mask = data.z == self._levels[index]
        plane = replace(
            data,
            x=data.x[mask],
            y=data.y[mask],
            operational=data.operational[mask],
            z=None,
            kelvin=data.kelvin[mask] if data.kelvin is not None else None,
        )
        if self._plot is not None:
            self._layout.removeWidget(self._plot)
            self._plot.deleteLater()
        self._plot = Domain2D(plane)
        self._layout.addWidget(self._plot, 1)
