"""Widget for displaying SiDB layout visualizations and navigating input combinations."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSlot
from PyQt6.QtGui import QPixmap, QResizeEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..utils import IconLoader
from ..utils.pixmap_conversion import svg_to_pixmap
from ..viewmodels.layout_preview import MAX_INPUT_INDEX
from .widgets import SectionHeaderWidget

if TYPE_CHECKING:
    from ..viewmodels.layout_preview import LayoutPreviewViewModel

logger = logging.getLogger(__name__)


class LayoutVisualizationWidget(QWidget):
    """Displays SiDB layout visualizations and allows navigation through input combinations."""

    def __init__(self, view_model: LayoutPreviewViewModel, parent: QWidget | None = None) -> None:
        """Bind the preview and input slider to the selection model."""
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._vm = view_model
        self._icon_loader = IconLoader()
        self._pixmap = QPixmap()
        self._message = ""
        self._init_ui()
        logger.debug("LayoutVisualization widget initialized.")

    def _init_ui(self) -> None:
        """Set up the user interface components."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(0)

        # --- Header ---
        header_widget = SectionHeaderWidget(self._icon_loader.load_chip_icon(), "Layout")
        main_layout.addWidget(header_widget)

        self.pixmap_label = QLabel()
        self.pixmap_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pixmap_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        main_layout.addWidget(self.pixmap_label, 1)

        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(10)

        # TODO(marcel): style the slider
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
        self._message = message
        self._pixmap = svg_to_pixmap(svg) if svg else QPixmap()
        self._update_pixmap_label()

    def resizeEvent(self, event: QResizeEvent | None) -> None:  # noqa: N802
        """Scale the selected preview when the widget changes size."""
        super().resizeEvent(event)
        self._update_pixmap_label()

    def _update_pixmap_label(self) -> None:
        area = self.pixmap_label.contentsRect()
        if self._pixmap.isNull() or area.isEmpty():
            # QLabel.setText("") can leave its previous pixmap visible.
            self.pixmap_label.clear()
            self.pixmap_label.setText(self._message)
        else:
            self.pixmap_label.setPixmap(
                self._pixmap.scaled(
                    area.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
