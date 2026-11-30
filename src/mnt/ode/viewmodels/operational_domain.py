"""View model for an operational-domain simulation and its selected point."""

from __future__ import annotations

from typing import TYPE_CHECKING

from matplotlib.figure import Figure
from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal, pyqtSlot

from ..models import OperationalDomainPlotOptions, SweepDimension
from ..simulation_process import NativeSimulationProcess
from ..tasks import PlotOperationalDomainTask

if TYPE_CHECKING:
    from ..models import ApplicationSettingsModel, LayoutModel


class OperationalDomainViewModel(QObject):
    """Own the simulation, plotting and point-inspection state of one results page."""

    simulation_started = pyqtSignal()
    simulation_finished = pyqtSignal()
    plot_ready = pyqtSignal(Figure)
    error_occurred = pyqtSignal(str)
    highlight_point_changed = pyqtSignal(float, float, OperationalDomainPlotOptions)
    highlight_cleared = pyqtSignal()
    single_point_layout_svgs_ready = pyqtSignal(list)
    layout_visualization_reset_requested = pyqtSignal()
    status_message_requested = pyqtSignal(str)
    status_progress_requested = pyqtSignal(int, str)
    status_clear_requested = pyqtSignal(str)
    settings_navigation_requested = pyqtSignal()

    def __init__(
        self,
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
        plot_options: OperationalDomainPlotOptions,
        parent: QObject | None = None,
        thread_pool: QThreadPool | None = None,
    ) -> None:
        """Bind one layout and settings snapshot to the simulation session."""
        super().__init__(parent)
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
    def is_clickable(self) -> bool:
        """A completed 2D plot accepts a new point once the previous inspection finishes."""
        return (
            self._plot_ready and self._plot_options.z_param is None and not self._point_running and not self._disposed
        )

    @pyqtSlot()
    def run_operational_domain(self) -> None:
        """Calculate the operational domain and then prepare its figure."""
        if self._disposed or self._running or self._plot_ready:
            return
        self._running = True
        self.simulation_started.emit()
        self._process.start_domain(self._layout_model, self._settings)

    @pyqtSlot(object)
    def _on_domain_ready(self, csv: bytes) -> None:
        if self._disposed or not self._running:
            return
        self.status_message_requested.emit("Generating operational domain plot...")
        task = PlotOperationalDomainTask(csv, self._plot_options)
        task.signals.finished.connect(self._on_plot_task_finished)
        self._thread_pool.start(task)

    @pyqtSlot(object, str)
    def _on_plot_task_finished(self, fig: Figure | None, error: str) -> None:
        if self._disposed:
            return
        self._running = False
        self.simulation_finished.emit()
        if error or fig is None:
            self.error_occurred.emit(error or "No operational domain plot was returned.")
            return
        self._plot_ready = True
        self.plot_ready.emit(fig)

    @pyqtSlot(float, float)
    def on_plot_clicked(self, raw_x: float, raw_y: float) -> None:
        """Inspect the physical parameters at the clicked coordinates."""
        if not self.is_clickable:
            return
        self._point_running = True
        self.layout_visualization_reset_requested.emit()
        self.highlight_point_changed.emit(raw_x, raw_y, self._plot_options)
        self.status_progress_requested.emit(0, "Simulating selected point...")
        physical = self._settings.physical_simulation
        point = {
            SweepDimension.EPSILON_R: physical.epsilon_r,
            SweepDimension.LAMBDA_TF: physical.lambda_tf,
            SweepDimension.MU_MINUS: physical.mu_minus,
        }
        point[self._plot_options.x_param] = raw_x
        point[self._plot_options.y_param] = raw_y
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
        """Clear the selected point from the displayed figure."""
        self.highlight_cleared.emit()

    @pyqtSlot()
    def return_to_settings(self) -> None:
        """Return to the simulation settings with the original layout preview."""
        self.settings_navigation_requested.emit()

    def dispose(self) -> None:
        """Ignore completions and progress after leaving this results page."""
        self._disposed = True
        self._process.cancel()
