"""View for displaying the operational domain plot."""

from __future__ import annotations

import logging
import sys
from functools import cache
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QOffscreenSurface, QOpenGLContext
from PyQt6.QtWidgets import (
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from ..models import OperationalDomainPlotOptions
from ..services import PlottingError
from ..utils import IconLoader
from ..utils.theme import get_theme_colors
from .theme import (
    BUTTON_BG_COLOR,
    BUTTON_TEXT_COLOR,
)
from .widgets import SectionHeaderWidget

if TYPE_CHECKING:
    from ..services.operational_domain_plotting_service import DomainPlot
    from ..viewmodels import OperationalDomainViewModel
    from .domain_plot import Domain2D


logger = logging.getLogger(__name__)


@cache
def _supports_opengl(shared: QOpenGLContext) -> bool:
    """Check once per Qt share group whether PyOpenGL sees the same current context."""
    if not shared.isValid() or shared.format().version() < (2, 1):
        return False

    from OpenGL import platform  # noqa: PLC0415 - Only needed for 3D rendering.

    # Qt on Windows can load opengl32sw.dll while PyOpenGL uses opengl32.dll.
    # A valid Qt version alone would still leave PyOpenGL without a current context.
    probe = QOpenGLContext()
    probe.setFormat(shared.format())
    probe.setShareContext(shared)
    if not probe.create():
        return False
    surface = QOffscreenSurface()
    surface.setFormat(probe.format())
    surface.create()
    if not surface.isValid() or not probe.makeCurrent(surface):
        return False
    try:
        return bool(platform.GetCurrentContext())  # ty: ignore[missing-attribute] (installed by PyOpenGL at runtime)
    finally:
        probe.doneCurrent()


def opengl_available() -> bool:
    """Return whether the current Qt session can display a 3D plot."""
    try:
        context = QOpenGLContext.globalShareContext()
        return context is not None and _supports_opengl(context)
    except Exception:
        logger.exception("Could not check the OpenGL context.")
        return False


def show_opengl_warning(parent: QWidget) -> None:
    """Explain how to restore 3D plotting while keeping 2D available."""
    update = "Check for macOS updates" if sys.platform == "darwin" else "Install or update your graphics driver"
    QMessageBox.warning(
        parent,
        "3D plot unavailable",
        "3D plots require OpenGL 2.1 or later, which is unavailable in this session.\n\n"
        f"{update}, then restart the Explorer. "
        "If you are using a remote desktop, try a local desktop session.\n\n"
        "You can still run a 2D sweep by setting the Z axis to None.",
    )


def _three_dimensional_plot(data: DomainPlot) -> QWidget:
    if not opengl_available():
        msg = "OpenGL is unavailable for 3D plotting."
        raise PlottingError(msg)
    from .domain_cloud import cloud_widget  # noqa: PLC0415 - 2D plotting does not require OpenGL.

    return cloud_widget(data)


class OperationalDomainView(QWidget):
    """View for displaying the operational domain plot."""

    plot_clicked = pyqtSignal(float, float, arguments=[])  # (x, y)

    def __init__(
        self,
        view_model: OperationalDomainViewModel,
        parent: QWidget | None = None,
    ) -> None:
        """Initializes the OperationalDomainView.

        Args:
            view_model: The ViewModel for operational domain logic.
            parent: Optional parent widget.
        """
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._vm = view_model
        self._icon_loader = IconLoader()
        self._canvas: QWidget | None = None
        self._plane: Domain2D | None = None

        self._init_ui()
        self._connect_signals()

    def _init_ui(self) -> None:
        """Initializes the UI layout and widgets."""
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(5, 5, 5, 5)
        self._layout.setSpacing(0)

        # --- Header ---
        header_widget = SectionHeaderWidget(self._icon_loader.load_icon("chart-scatter-plot"), "Operational Domain")
        self._layout.addWidget(header_widget)

        # Top spacer for vertical centering
        self._top_spacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout.addItem(self._top_spacer)

        # Bottom spacer for vertical centering (between plot and button)
        self._bottom_spacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout.addItem(self._bottom_spacer)

        # Bottom area: rerun button (always at the bottom)
        self._rerun_button = QPushButton("Run Another Simulation", self)
        self._rerun_button.setEnabled(False)
        self._rerun_button.setObjectName("runButton")
        self._rerun_button.setIcon(self._icon_loader.load_icon("refresh"))
        self._rerun_button.setMinimumHeight(40)
        self._rerun_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._layout.addWidget(self._rerun_button, alignment=Qt.AlignmentFlag.AlignBottom)

        # Use theme colors for styling
        theme_colors = get_theme_colors()
        button_bg = BUTTON_BG_COLOR.name()
        button_text = BUTTON_TEXT_COLOR.name()
        button_hover = BUTTON_BG_COLOR.lighter(120).name()
        button_pressed = BUTTON_BG_COLOR.darker(120).name()
        button_disabled_bg = BUTTON_BG_COLOR.darker(120).name()
        button_disabled_text = theme_colors["text_disabled"].name()

        self.setStyleSheet(
            f"""
            QPushButton#runButton {{
                background-color: {button_bg};
                color: {button_text};
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 11pt;
                font-weight: bold;
            }}
            QPushButton#runButton:hover:enabled {{
                background-color: {button_hover};
            }}
            QPushButton#runButton:pressed:enabled {{
                background-color: {button_pressed};
            }}
            QPushButton#runButton:disabled {{
                background-color: {button_disabled_bg};
                color: {button_disabled_text};
            }}
            """
        )

    def _connect_signals(self) -> None:
        """Connects ViewModel and UI signals to their respective slots."""
        self._vm.simulation_started.connect(self._on_simulation_started)
        self._vm.simulation_finished.connect(self._on_simulation_finished)
        self._vm.plot_ready.connect(self._on_plot_ready)
        self._vm.error_occurred.connect(self._on_error)
        self._rerun_button.clicked.connect(self._vm.return_to_settings)
        self._vm.highlight_point_changed.connect(self._on_highlight_point_changed)
        self._vm.highlight_cleared.connect(self._clear_highlight_artists)
        self.plot_clicked.connect(self._vm.on_plot_clicked)

    @pyqtSlot()
    def _on_simulation_started(self) -> None:
        """Handles UI updates when simulation starts."""
        self._rerun_button.setEnabled(False)

    @pyqtSlot()
    def _on_simulation_finished(self) -> None:
        """Handles UI updates when simulation finishes."""
        self._rerun_button.setEnabled(True)

    @pyqtSlot(object)
    def _on_plot_ready(self, data: DomainPlot) -> None:
        """Attach the prepared arrays to Qt widgets on the GUI thread."""
        if self._canvas is not None:
            self._layout.removeWidget(self._canvas)
            self._canvas.deleteLater()
            self._canvas = None
        self._plane = None
        try:
            if data.z is None:
                from .domain_plot import Domain2D  # noqa: PLC0415 - Load only for a completed plot.

                self._plane = Domain2D(data)
                self._plane.selected.connect(self.plot_clicked)
                self._canvas = self._plane
            else:
                self._canvas = _three_dimensional_plot(data)
        except Exception as exc:
            logger.exception("Could not display the domain plot.")
            if data.z is not None and isinstance(exc, (PlottingError, ImportError, RuntimeError)):
                show_opengl_warning(self)
            self._vm.plot_failed(str(exc))
            return
        self._canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._layout.insertWidget(self._layout.indexOf(self._top_spacer) + 1, self._canvas, stretch=1)

    @pyqtSlot()
    def _clear_highlight_artists(self) -> None:
        if self._plane is not None:
            self._plane.highlight(None)

    @pyqtSlot(float, float, OperationalDomainPlotOptions)
    def _on_highlight_point_changed(self, x: float, y: float, _options: OperationalDomainPlotOptions) -> None:
        if self._plane is not None:
            xd, yd = self._vm.point_label_decimals
            self._plane.highlight((x, y, f"({x:.{xd}f}, {y:.{yd}f})"))

    @pyqtSlot(str)
    def _on_error(self, message: str) -> None:
        """Displays an error message on the rerun button.

        Args:
            message: The error message to display.
        """
        self._rerun_button.setText(f"Error: {message}")
        self._rerun_button.setEnabled(True)
