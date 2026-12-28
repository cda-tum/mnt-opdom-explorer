"""View for displaying the operational domain plot."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from ..models import OperationalDomainPlotOptions
from ..utils import IconLoader
from ..utils.theme import get_theme_colors
from .theme import (
    BUTTON_BG_COLOR,
    BUTTON_TEXT_COLOR,
)
from .widgets import SectionHeaderWidget

if TYPE_CHECKING:
    from matplotlib.artist import Artist
    from matplotlib.axes import Axes
    from matplotlib.backend_bases import DrawEvent, MouseEvent
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure

    from ..viewmodels import OperationalDomainViewModel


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
        self._canvas: FigureCanvas | None = None
        self._ax: Axes | None = None
        self._highlight_dot: Artist | None = None
        self._highlight_label: Artist | None = None
        self._background: object | None = None
        self._connections: list[int] = []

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

        # Canvas placeholder (inserted dynamically)
        self._canvas = None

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
    def _on_plot_ready(self, fig: Figure) -> None:
        """Displays the generated plot in the view and connects click events.

        Args:
            fig: The matplotlib Figure to display.
        """
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas  # noqa: PLC0415 - Load when a plot is ready.

        if self._canvas is not None:
            for connection in self._connections:
                self._canvas.mpl_disconnect(connection)
            self._connections.clear()
            self._layout.removeWidget(self._canvas)
            self._canvas.deleteLater()
            self._canvas = None

        self._background = None
        self._remove_highlight()

        axes = fig.get_axes()
        self._ax = axes[0] if axes else None
        self._canvas = FigureCanvas(fig)
        self._canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._layout.insertWidget(self._layout.indexOf(self._top_spacer) + 1, self._canvas, stretch=1)
        if self._ax is not None and self._ax.name != "3d":
            self._connections = [
                self._canvas.mpl_connect("button_press_event", self._handle_canvas_click),
                self._canvas.mpl_connect("draw_event", self._on_canvas_draw),
            ]

    def _on_canvas_draw(self, event: DrawEvent) -> None:
        """Refresh the unmarked image after a full draw, including resizes and DPI changes."""
        canvas = self._canvas
        if canvas is None or event.canvas is not canvas or canvas.is_saving():
            return
        # The label can extend beyond the axes, so restore the full figure.
        self._background = canvas.copy_from_bbox(canvas.figure.bbox)
        self._draw_highlight()

    def _draw_highlight(self) -> None:
        if self._ax is not None and self._highlight_dot is not None and self._highlight_label is not None:
            self._ax.draw_artist(self._highlight_dot)
            self._ax.draw_artist(self._highlight_label)

    def _refresh_highlight(self) -> None:
        canvas = self._canvas
        if canvas is None:
            return
        if self._background is None:
            canvas.draw_idle()
            return
        canvas.restore_region(self._background)
        self._draw_highlight()
        canvas.blit()

    def _remove_highlight(self) -> None:
        for artist in (self._highlight_dot, self._highlight_label):
            if artist is not None and artist.axes is not None:
                artist.remove()
        self._highlight_dot = self._highlight_label = None

    @pyqtSlot()
    def _clear_highlight_artists(self) -> None:
        if self._highlight_dot is not None:
            self._remove_highlight()
            self._refresh_highlight()

    @pyqtSlot(float, float, OperationalDomainPlotOptions)
    def _on_highlight_point_changed(self, x: float, y: float, plot_options: OperationalDomainPlotOptions) -> None:
        """Draws or clears the highlight dot and label on the plot."""
        self._remove_highlight()

        if self._ax is not None and self._canvas is not None:
            self._highlight_dot = self._ax.scatter(
                x,
                y,
                s=plot_options.highlight_dot_size,
                color=plot_options.highlight_dot_color,
                edgecolors="black",
                linewidth=0.5,
                animated=True,
                zorder=10,
            )

            # Add text label
            x_decimals, y_decimals = self._vm.point_label_decimals
            label_text = f"({x:.{x_decimals}f}, {y:.{y_decimals}f})"
            self._highlight_label = self._ax.text(
                x,
                y,
                label_text,
                color=plot_options.highlight_label_color,
                fontsize=plot_options.highlight_label_font_size,
                ha="center",
                va="bottom",
                animated=True,
                zorder=11,
                bbox={"facecolor": "white", "alpha": 0.7, "pad": 2, "edgecolor": "none"},
            )
            self._refresh_highlight()

    def _handle_canvas_click(self, event: MouseEvent) -> None:
        """Internal handler for matplotlib canvas click, delegates to ViewModel."""
        if event.inaxes == self._ax and self._ax is not None:
            # Extract coordinates and delegate to ViewModel
            x_data, y_data = event.xdata, event.ydata
            if x_data is not None and y_data is not None:
                self.plot_clicked.emit(x_data, y_data)
            else:  # Click outside data area but inside axes
                self._vm.clear_highlight()

    @pyqtSlot(str)
    def _on_error(self, message: str) -> None:
        """Displays an error message on the rerun button.

        Args:
            message: The error message to display.
        """
        self._rerun_button.setText(f"Error: {message}")
        self._rerun_button.setEnabled(True)
