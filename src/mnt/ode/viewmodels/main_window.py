"""Coordinate layout loading, settings, simulations and application navigation."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QMetaObject, QObject, QThreadPool, pyqtSignal, pyqtSlot

from ..models import (
    ApplicationSettingsModel,
    AxisScale,
    BooleanFunction,
    LayoutModel,
    OperationalDomainPlotOptions,
    SweepDimension,
)
from ..tasks import LoadFileTask
from .layout_preview import LayoutPreviewViewModel
from .operational_domain import OperationalDomainViewModel
from .settings import SettingsViewModel
from .welcome import WelcomeViewModel

if TYPE_CHECKING:
    from ..services import LayoutVisualizationService, SQDFileService

OperationalDomainViewModelFactory = Callable[
    [LayoutModel, ApplicationSettingsModel, OperationalDomainPlotOptions],
    OperationalDomainViewModel,
]

_READY_MESSAGE = "Ready. Please load an SQD file."


class MainWindowViewModel(QObject):
    """Own the current layout and the lifetime of its operational domain workflow."""

    status_changed = pyqtSignal(bool, int, str, arguments=[])  # busy, percentage (-1 if indeterminate), message
    can_run_simulation_changed = pyqtSignal(bool, arguments=[])
    welcome_requested = pyqtSignal(arguments=[])
    settings_requested = pyqtSignal(arguments=[])
    operational_domain_vm_ready = pyqtSignal(OperationalDomainViewModel, arguments=[])

    def __init__(
        self,
        sqd_file_service: SQDFileService,
        layout_viz_service: LayoutVisualizationService,
        create_operational_domain_viewmodel: OperationalDomainViewModelFactory,
        thread_pool: QThreadPool | None = None,
        welcome_viewmodel: WelcomeViewModel | None = None,
    ) -> None:
        """Bind the application workflow to its services and worker pool."""
        super().__init__()
        self._sqd_file_service = sqd_file_service
        self._create_operational_domain_viewmodel = create_operational_domain_viewmodel
        self._thread_pool = thread_pool if thread_pool is not None else QThreadPool()

        self._layout: LayoutModel | None = None
        self._load_signals: QObject | None = None
        self._domain: OperationalDomainViewModel | None = None
        self._domain_connections: list[QMetaObject.Connection] = []
        self._closed = False
        self.is_busy = False
        self.status_message = _READY_MESSAGE

        self.welcome_vm = welcome_viewmodel or WelcomeViewModel(self)
        self.preview_vm = LayoutPreviewViewModel(layout_viz_service, self._thread_pool, self)
        self.settings_vm = SettingsViewModel(parent=self)
        self.preview_vm.layout_prepared.connect(self._preview_prepared)
        self.welcome_vm.file_selected.connect(self.load_sqd_file)
        self.welcome_vm.error_occurred.connect(self._show_message)
        self.settings_vm.settings_changed.connect(self._settings_changed)
        self.settings_vm.run_simulation_requested.connect(self.request_operational_domain_simulation)
        self._settings_changed(self.settings_vm.current_settings)

    @property
    def can_run_simulation(self) -> bool:
        """Whether a prepared layout can start a run."""
        return self._layout is not None and not self.is_busy and not self._closed

    @property
    def current_file_name(self) -> str:
        """File name of the active layout."""
        return self._layout.source_file_path.name if self._layout is not None else ""

    @pyqtSlot(ApplicationSettingsModel)
    def _settings_changed(self, settings: ApplicationSettingsModel) -> None:
        self.preview_vm.set_encoding(settings.gate_function.input_signal_encoding)

    def _set_status(self, message: str, *, busy: bool = False, progress: int = -1) -> None:
        self.is_busy = busy
        self.status_message = message
        self.status_changed.emit(busy, progress, message)
        self.can_run_simulation_changed.emit(self.can_run_simulation)

    @pyqtSlot(str)
    def load_sqd_file(self, file_path: str) -> None:
        """Start a new layout and retire the previous layout's results."""
        if self._closed or self._load_signals is not None:
            return
        self._discard_domain()
        self._layout = None
        self.preview_vm.set_layout(None)
        self.welcome_requested.emit()
        message = f"Loading {Path(file_path).name}..."
        self._set_status(message, busy=True)
        self.welcome_vm.set_loading_state(loading=True, message=message)
        task = LoadFileTask(self._sqd_file_service, file_path)
        self._load_signals = task.signals
        task.signals.finished.connect(self._file_loaded)
        self._thread_pool.start(task)

    @pyqtSlot(object, str, str)
    def _file_loaded(self, layout: LayoutModel | None, path: str, error: str) -> None:
        if self._load_signals is None or self.sender() is not self._load_signals:
            return
        if layout is None:
            self._load_failed(f"Error loading {Path(path).name}: {error or 'Unknown error'}")
            return

        self._layout = layout
        message = f"Generating visualizations for {self.current_file_name}..."
        self._set_status(message, busy=True)
        self.welcome_vm.set_loading_state(loading=True, message=message)
        self.preview_vm.set_layout(layout)

    @pyqtSlot(str)
    def _preview_prepared(self, error: str) -> None:
        if error:
            self._load_failed(f"Error generating layout plots: {error}")
            return
        self._load_signals = None
        self.welcome_vm.reset_loading_state()
        tokens = self.current_file_name.partition(".")[0].upper().split("_")
        gate = next((token for token in tokens if token in BooleanFunction.__members__), BooleanFunction.AND.value)
        self.settings_vm.set_boolean_function(gate)
        self._set_status(f"Visualizations ready for {self.current_file_name}.")
        self.settings_requested.emit()

    def _load_failed(self, message: str) -> None:
        self.go_to_welcome()
        self.welcome_vm.report_error(message)

    @pyqtSlot()
    def go_to_welcome(self) -> None:
        """Release the current layout and ignore work belonging to its session."""
        self._discard_domain()
        self._load_signals = None
        self._layout = None
        self.preview_vm.set_layout(None)
        self.welcome_vm.reset_loading_state()
        self._set_status(_READY_MESSAGE)
        self.welcome_requested.emit()

    def _discard_domain(self) -> None:
        if self._domain is not None:
            for connection in self._domain_connections:
                QObject.disconnect(connection)
            self._domain_connections.clear()
            self._domain.dispose()
            self._domain = None

    @pyqtSlot()
    def shutdown(self) -> None:
        """Invalidate queued completions before Qt destroys the window."""
        self._closed = True
        self.preview_vm.set_layout(None)
        self._load_signals = None
        self._discard_domain()

    @pyqtSlot()
    def request_operational_domain_simulation(self) -> None:
        """Create the result session and start it after the view has bound its signals."""
        if not self.can_run_simulation or self._layout is None:
            return
        self._discard_domain()
        self.preview_vm.show_normal_layouts()
        settings = self.settings_vm.current_settings
        sweep = settings.operational_domain
        x, y, z = sweep.x_sweep, sweep.y_sweep, sweep.z_sweep
        has_z = z.dimension != SweepDimension.NONE
        options = OperationalDomainPlotOptions(
            x_param=x.dimension,
            y_param=y.dimension,
            z_param=z.dimension if has_z else None,
            x_log=x.parameter_range.scale == AxisScale.LOGARITHMIC,
            y_log=y.parameter_range.scale == AxisScale.LOGARITHMIC,
            z_log=has_z and z.parameter_range.scale == AxisScale.LOGARITHMIC,
            x_range=(x.parameter_range.min_val, x.parameter_range.max_val),
            y_range=(y.parameter_range.min_val, y.parameter_range.max_val),
            z_range=(z.parameter_range.min_val, z.parameter_range.max_val) if has_z else None,
        )

        domain = self._create_operational_domain_viewmodel(self._layout, settings, options)
        self._domain = domain
        self._domain_connections = [
            domain.simulation_started.connect(self._simulation_started),
            domain.simulation_finished.connect(self._simulation_finished),
            domain.status_progress_requested.connect(self._show_progress),
            domain.status_message_requested.connect(self._show_message),
            domain.status_clear_requested.connect(self._clear_progress),
            domain.error_occurred.connect(self._simulation_error),
            domain.single_point_layout_svgs_ready.connect(self.preview_vm.show_charge_layouts),
            domain.layout_visualization_reset_requested.connect(self.preview_vm.show_normal_layouts),
            domain.settings_navigation_requested.connect(self._return_to_settings),
        ]
        self.operational_domain_vm_ready.emit(domain)
        domain.run_operational_domain()

    def _simulation_started(self) -> None:
        self._set_status("Running simulation...", busy=True)

    def _simulation_finished(self) -> None:
        self._set_status("Simulation finished.")

    def _show_message(self, message: str) -> None:
        self._set_status(message, busy=self.is_busy)

    def _show_progress(self, percentage: int, message: str) -> None:
        self._set_status(message, busy=True, progress=percentage)

    def _clear_progress(self, message: str) -> None:
        self._set_status(message)

    def _simulation_error(self, message: str) -> None:
        self._return_to_settings()
        self._set_status(message)

    def _return_to_settings(self) -> None:
        self._discard_domain()
        self.preview_vm.show_normal_layouts()
        self._set_status("Ready.")
        self.settings_requested.emit()
