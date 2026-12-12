"""Widget for displaying SiDB layout visualizations and navigating input combinations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QByteArray, QEvent, QSignalBlocker, Qt, pyqtSlot
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..utils import IconLoader
from ..utils.pixmap_conversion import render_pixmap
from ..viewmodels.layout_preview import MAX_INPUT_INDEX
from .widgets import SectionHeaderWidget

if TYPE_CHECKING:
    from ..viewmodels.layout_preview import LayoutPreviewViewModel


class _PreviewLabel(QLabel):
    """Keep the selected vector image sharp at the current screen resolution."""

    def __init__(self) -> None:
        super().__init__()
        self.renderer = QSvgRenderer()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

    def set_preview(self, svg: bytes | None, message: str) -> None:
        self.clear()
        if self.renderer.load(QByteArray(svg or b"")):
            self._render()
        else:
            self.setText(message)

    def event(self, event: QEvent | None) -> bool:
        handled = super().event(event)
        if event is not None and event.type() in {QEvent.Type.Resize, QEvent.Type.DevicePixelRatioChange}:
            self._render()
        return handled

    def _render(self) -> None:
        if self.renderer.isValid() and not self.contentsRect().isEmpty():
            size = self.renderer.defaultSize().scaled(self.contentsRect().size(), Qt.AspectRatioMode.KeepAspectRatio)
            self.setPixmap(render_pixmap(self.renderer, size, self.devicePixelRatioF()))


class LayoutVisualizationWidget(QWidget):
    """Displays SiDB layout visualizations and allows navigation through input combinations."""

    def __init__(self, view_model: LayoutPreviewViewModel, parent: QWidget | None = None) -> None:
        """Bind the preview and input slider to the selection model."""
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._vm = view_model
        self._init_ui()

    def _init_ui(self) -> None:
        """Set up the user interface components."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(0)

        header_widget = SectionHeaderWidget(IconLoader().load_icon("chip"), "Layout")
        main_layout.addWidget(header_widget)

        self.pixmap_label = _PreviewLabel()
        main_layout.addWidget(self.pixmap_label, 1)

        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(10)

        self.input_slider = QSlider(Qt.Orientation.Horizontal)
        self.input_slider.setMinimum(0)
        self.input_slider.setMaximum(0)
        self.input_slider.setValue(0)
        self.input_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.input_slider.setTickInterval(1)
        self.input_slider.setEnabled(False)
        self.input_slider.valueChanged.connect(self._vm.select)
        self._vm.selection_changed.connect(self._show_selection)
        controls_layout.addWidget(self.input_slider, 1)

        main_layout.addLayout(controls_layout)
        self.setLayout(main_layout)

    @pyqtSlot(int, object, object, str)
    def _show_selection(self, index: int, count: int, svg: bytes | None, message: str) -> None:
        """Rasterize just the selected pattern, on the GUI thread."""
        maximum = min(max(0, count - 1), MAX_INPUT_INDEX)
        with QSignalBlocker(self.input_slider):
            self.input_slider.setMaximum(maximum)
            self.input_slider.setTickInterval(max(1, maximum // 10))
            self.input_slider.setEnabled(count > 0)
            self.input_slider.setValue(index)
        self.input_slider.setToolTip(
            f"The layout has {count} patterns. The BDL iterator supports indices through {MAX_INPUT_INDEX}."
            if count - 1 > MAX_INPUT_INDEX
            else ""
        )
        self.pixmap_label.set_preview(svg, message)
