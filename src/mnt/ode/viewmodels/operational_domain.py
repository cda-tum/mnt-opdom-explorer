"""View model for an operational-domain simulation and its selected point."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import floor
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal, pyqtSlot

from ..models import OperationalDomainPlotOptions, SweepDimension
from ..simulation_process import NativeSimulationProcess
from ..tasks import PlotOperationalDomainTask

if TYPE_CHECKING:
    from ..models import ApplicationSettingsModel, LayoutModel, ParameterRangeModel
    from ..services.operational_domain_plotting_service import DomainPlot


def _snap_to_grid(value: float, sweep: ParameterRangeModel) -> float:
    """Return the nearest in-range sweep coordinate, choosing the higher one at a midpoint."""
    minimum, maximum, step = sweep.min_val, sweep.max_val, sweep.step_size
    # Match pyfiction's num_steps and ERROR_MARGIN when the last step overshoots.
    last_index = floor((maximum - minimum) / step + 0.5)
    if minimum + last_index * step - maximum > 1e-6:
        last_index -= 1
    # Decimal input preserves midpoint ties from the settings controls.
    offset = (Decimal(str(value)) - Decimal(str(minimum))) / Decimal(str(step))
    index = int(offset.to_integral_value(rounding=ROUND_HALF_UP))
    return minimum + min(max(index, 0), last_index) * step


def _label_decimals(sweep: ParameterRangeModel) -> int:
    """Return the number of decimal places needed for the grid's origin and spacing."""
    decimals = (f"{Decimal(str(value)):f}".partition(".")[2] for value in (sweep.min_val, sweep.step_size))
    return max(2, *(len(fraction) for fraction in decimals))


class OperationalDomainViewModel(QObject):
    """Own the simulation, plotting and point-inspection state of one results page."""

    simulation_started = pyqtSignal(arguments=[])
    simulation_finished = pyqtSignal(arguments=[])
    plot_ready = pyqtSignal(object, arguments=[])
    error_occurred = pyqtSignal(str, arguments=[])
    highlight_point_changed = pyqtSignal(float, float, OperationalDomainPlotOptions, arguments=[])
    highlight_cleared = pyqtSignal(arguments=[])
    single_point_layout_svgs_ready = pyqtSignal(list, arguments=[])
    layout_visualization_reset_requested = pyqtSignal(arguments=[])
    status_message_requested = pyqtSignal(str, arguments=[])
    status_progress_requested = pyqtSignal(int, str, arguments=[])
    status_clear_requested = pyqtSignal(str, arguments=[])
    settings_navigation_requested = pyqtSignal(arguments=[])

    def __init__(
        self,
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
        plot_options: OperationalDomainPlotOptions,
        parent: QObject | None = None,
        thread_pool: QThreadPool | None = None,
    ) -> None:
        """Bind one layout and settings snapshot to the simulation session."""
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._layout_model = layout_model
        self._settings = settings
        self._plot_options = plot_options
        pool = thread_pool or QThreadPool.globalInstance()
        assert pool is not None
        self._thread_pool = pool
        self._disposed = False
        self._running = False
        self._point_running = False
        self._plot_ready = False
        self._process = NativeSimulationProcess(self)
        self._process.domain_ready.connect(self._on_domain_ready)
        self._process.point_ready.connect(self._on_point_ready)
        self._process.progress.connect(self._on_progress)
        self._process.failed.connect(self._on_process_failed)

    @property
    def point_label_decimals(self) -> tuple[int, int]:
        """Decimal places needed to label a selected point on each axis."""
        sweep = self._settings.operational_domain
        return _label_decimals(sweep.x_sweep.parameter_range), _label_decimals(sweep.y_sweep.parameter_range)

    @property
    def is_clickable(self) -> bool:
        """A completed 2D plot accepts a new point once the previous inspection finishes."""
        return (
            self._plot_ready and self._plot_options.z_param is None and not self._point_running and not self._disposed
        )

    @pyqtSlot()
    def run_operational_domain(self) -> None:
        """Calculate the operational domain and then prepare its plot."""
        if self._disposed or self._running or self._plot_ready:
            return
        self._running = True
        self.simulation_started.emit()
        self._process.start_domain(self._layout_model, self._settings)

    @pyqtSlot(object)
    def _on_domain_ready(self, payload: bytes) -> None:
        if self._disposed or not self._running:
            return
        self.status_message_requested.emit("Generating operational domain plot...")
        task = PlotOperationalDomainTask(payload, self._plot_options)
        task.signals.finished.connect(self._on_plot_task_finished)
        self._thread_pool.start(task)

    @pyqtSlot(object, str)
    def _on_plot_task_finished(self, plot: DomainPlot | None, error: str) -> None:
        if self._disposed:
            return
        self._running = False
        self.simulation_finished.emit()
        if error or plot is None:
            self.error_occurred.emit(error or "No operational domain plot was returned.")
            return
        self._plot_ready = True
        self.plot_ready.emit(plot)

    def plot_failed(self, message: str) -> None:
        """Disable point inspection and allow a retry if Qt cannot build the plot."""
        self._plot_ready = False
        self.error_occurred.emit(f"Could not display the domain plot. {message}")

    @pyqtSlot(float, float)
    def on_plot_clicked(self, raw_x: float, raw_y: float) -> None:
        """Inspect the physical parameters at the clicked coordinates."""
        if not self.is_clickable:
            return
        sweep = self._settings.operational_domain
        x = _snap_to_grid(raw_x, sweep.x_sweep.parameter_range)
        y = _snap_to_grid(raw_y, sweep.y_sweep.parameter_range)
        self._point_running = True
        self.layout_visualization_reset_requested.emit()
        self.highlight_point_changed.emit(x, y, self._plot_options)
        self.status_progress_requested.emit(0, "Simulating selected point...")
        physical = self._settings.physical_simulation
        point = {
            SweepDimension.EPSILON_R: physical.epsilon_r,
            SweepDimension.LAMBDA_TF: physical.lambda_tf,
            SweepDimension.MU_MINUS: physical.mu_minus,
        }
        point[sweep.x_sweep.dimension] = x
        point[sweep.y_sweep.dimension] = y
        self._process.start_point(self._layout_model, self._settings, point)

    @pyqtSlot(int, str)
    def _on_progress(self, percent: int, message: str) -> None:
        if not self._disposed:
            self.status_progress_requested.emit(percent, message)

    @pyqtSlot(str)
    def _on_process_failed(self, error: str) -> None:
        if self._disposed:
            return
        if self._point_running:
            self._point_running = False
            self.status_clear_requested.emit(error)
        elif self._running:
            self._running = False
            self.simulation_finished.emit()
            self.error_occurred.emit(error)

    @pyqtSlot(list)
    def _on_point_ready(self, svgs: list[bytes | None]) -> None:
        if self._disposed or not self._point_running:
            return
        self._point_running = False
        if not any(svgs):
            self.status_clear_requested.emit("No charge distributions are available for the selected point.")
            return
        self.single_point_layout_svgs_ready.emit(svgs)
        self.status_clear_requested.emit("Visualizations for selected point are ready.")

    def clear_highlight(self) -> None:
        """Clear the selected point from the displayed plot."""
        self.highlight_cleared.emit()

    @pyqtSlot()
    def return_to_settings(self) -> None:
        """Return to the simulation settings with the original layout preview."""
        self.settings_navigation_requested.emit()

    def dispose(self) -> None:
        """Ignore completions and progress after leaving this results page."""
        self._disposed = True
        self._process.cancel()
