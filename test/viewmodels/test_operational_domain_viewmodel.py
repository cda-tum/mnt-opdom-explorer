"""Regression tests for the operational-domain process and plotting-worker handoff."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import numpy as np
import pytest
from PyQt6.QtCore import QThreadPool

from mnt.ode.models import (
    ApplicationSettingsModel,
    LayoutModel,
    OperationalDomainPlotOptions,
    ParameterRangeModel,
    SweepDimension,
    SweepDimensionModel,
)
from mnt.ode.services import OperationalDomainPlottingService, OperationalDomainService, SQDFileService
from mnt.ode.services.operational_domain_plotting_service import DomainPlot
from mnt.ode.viewmodels.operational_domain import OperationalDomainViewModel
from mnt.ode.views.operational_domain import OperationalDomainView
from mnt.pyfiction.sidb import sidb_layout

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


def _payload(*, valid: bool = True) -> bytes:
    """Return a single sample with an optional missing status mask for retry tests."""
    buffer = io.BytesIO()
    columns = {"operational status": [True]} if valid else {}
    np.savez(buffer, epsilon_r=[2.0], lambda_tf=[3.0], allow_pickle=False, **columns)
    return buffer.getvalue()


def test_failed_renderer_allows_retry(qtbot: QtBot) -> None:
    """A widget construction error must not escape the Qt slot or enable point inspection."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    options = OperationalDomainPlotOptions()
    vm = OperationalDomainViewModel(layout, ApplicationSettingsModel(), options)
    view = OperationalDomainView(vm)
    qtbot.addWidget(view)
    plot = OperationalDomainPlottingService.plot_bytes(_payload(), options)
    with (
        patch("mnt.ode.views.domain_plot.Domain2D", side_effect=ValueError("Invalid color")),
        qtbot.waitSignal(vm.error_occurred) as error,
    ):
        vm._on_plot_task_finished(plot, "")
    assert "Invalid color" in error.args[0]
    assert not vm.is_clickable
    assert view._rerun_button.isEnabled()
    with patch.object(vm._process, "start_domain") as start:
        vm.run_operational_domain()
    start.assert_called_once()


def test_inspect_processed_domain(qtbot: QtBot) -> None:
    """Plot the returned arrays, inspect a point once and recover from a failed point."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    settings = ApplicationSettingsModel()
    vm = OperationalDomainViewModel(layout, settings, OperationalDomainPlotOptions())
    view = OperationalDomainView(vm)
    qtbot.addWidget(view)
    with patch.object(vm._process, "start_domain") as domain, qtbot.waitSignal(vm.plot_ready):
        vm.run_operational_domain()
        vm._process.domain_ready.emit(_payload())
    domain.assert_called_once_with(layout, settings)
    with patch.object(vm._process, "start_point") as start:
        view.plot_clicked.emit(2.0, 3.0)
        view.plot_clicked.emit(4.0, 5.0)
        assert view._plane is not None
        assert view._plane.selection == (2.0, 3.0, "(2.00, 3.00)")
        start.assert_called_once_with(
            layout,
            settings,
            {
                SweepDimension.EPSILON_R: 2.0,
                SweepDimension.LAMBDA_TF: 3.0,
                SweepDimension.MU_MINUS: settings.physical_simulation.mu_minus,
            },
        )
        with qtbot.waitSignal(vm.status_clear_requested) as failure:
            vm._process.failed.emit("point could not be simulated")
        assert failure.args == ["point could not be simulated"]
        assert vm.is_clickable
        with (
            qtbot.waitSignal(vm.status_clear_requested) as empty,
            qtbot.assertNotEmitted(vm.single_point_layout_svgs_ready),
        ):
            view.plot_clicked.emit(2.0, 3.0)
            vm._process.point_ready.emit([None, None])
        assert empty.args == ["No charge distributions are available for the selected point."]
        assert vm.is_clickable
        with qtbot.waitSignal(vm.single_point_layout_svgs_ready) as ready:
            view.plot_clicked.emit(2.0, 3.0)
            vm._process.point_ready.emit([None, b"svg"])
        assert ready.args == [[None, b"svg"]]
    vm.clear_highlight()
    assert view._plane.selection is None


@pytest.mark.parametrize(
    ("clicked", "snapped"),
    [
        ((-0.3098, 1.42), (-0.3096, 1.33)),  # Exact X midpoint selects the higher grid coordinate.
        ((-0.32, 1.69), (-0.31, 1.53)),  # The Y maximum falls between steps.
        ((-0.29, 1.0), (-0.30, 1.13)),
    ],
)
def test_point_inspection_uses_configured_grid(
    qtbot: QtBot, clicked: tuple[float, float], snapped: tuple[float, float]
) -> None:
    """The simulation, plot marker and label must agree on the selected grid point."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    settings = ApplicationSettingsModel()
    domain = settings.operational_domain
    domain.x_sweep = SweepDimensionModel(
        dimension=SweepDimension.MU_MINUS,
        parameter_range=ParameterRangeModel(min_val=-0.31, max_val=-0.30, step_size=0.0004),
    )
    domain.y_sweep = SweepDimensionModel(
        dimension=SweepDimension.EPSILON_R,
        parameter_range=ParameterRangeModel(min_val=1.13, max_val=1.69, step_size=0.2),
    )
    options = OperationalDomainPlotOptions(x_param=domain.x_sweep.dimension, y_param=domain.y_sweep.dimension)
    vm = OperationalDomainViewModel(layout, settings, options)
    view = OperationalDomainView(vm)
    qtbot.addWidget(view)
    plot = DomainPlot(options, np.array([snapped[0]]), np.array([snapped[1]]), np.array([True]), None, None)
    vm._on_plot_task_finished(plot, "")

    with patch.object(vm._process, "start_point") as start:
        view.plot_clicked.emit(*clicked)
    point = start.call_args.args[2]
    selected = (point[SweepDimension.MU_MINUS], point[SweepDimension.EPSILON_R])
    assert selected == pytest.approx(snapped)
    assert point[SweepDimension.LAMBDA_TF] == settings.physical_simulation.lambda_tf
    assert view._plane is not None
    assert view._plane.selection is not None
    x, y, label = view._plane.selection
    assert (x, y) == selected
    assert tuple(map(float, label.strip("()").split(","))) == snapped


def test_inspection_bounds_match_the_native_grid(qtbot: QtBot) -> None:
    """The native grid includes an endpoint within its tolerance and drops one just outside."""
    layout = SQDFileService.load_layout(Path(__file__).resolve().parents[1] / "resources" / "or_gate.sqd")
    settings = ApplicationSettingsModel()
    x = ParameterRangeModel(min_val=5.1, max_val=5.3999995, step_size=0.1)
    y = ParameterRangeModel(min_val=4.8, max_val=4.999998, step_size=0.1)
    settings.operational_domain.x_sweep.parameter_range = x
    settings.operational_domain.y_sweep.parameter_range = y
    native = OperationalDomainService.calculate_operational_domain(layout, settings)
    endpoint = max(tuple(point.get_parameters()) for point in native)
    vm = OperationalDomainViewModel(layout, settings, OperationalDomainPlotOptions())
    vm._on_plot_task_finished(
        OperationalDomainPlottingService.plot_operational_domain(native, OperationalDomainPlotOptions()), ""
    )
    with patch.object(vm._process, "start_point"), qtbot.waitSignal(vm.highlight_point_changed) as selected:
        vm.on_plot_clicked(x.max_val, y.max_val)
    assert tuple(selected.args[:2]) == pytest.approx(endpoint, abs=1e-14, rel=0)


def test_failed_domain_and_plot_can_be_retried(qtbot: QtBot) -> None:
    """Release the busy state after either the native calculation or plotting fails."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    pool = Mock(spec=QThreadPool)
    pool.start.side_effect = lambda task: task.run()
    vm = OperationalDomainViewModel(
        layout, ApplicationSettingsModel(), OperationalDomainPlotOptions(), thread_pool=pool
    )
    with patch.object(vm._process, "start_domain") as start:
        vm.run_operational_domain()
        with qtbot.waitSignal(vm.simulation_finished), qtbot.waitSignal(vm.error_occurred) as failed:
            vm._process.failed.emit("calculation failed")
        assert failed.args == ["calculation failed"]
        vm.run_operational_domain()
        with qtbot.waitSignal(vm.simulation_finished), qtbot.waitSignal(vm.error_occurred) as invalid_plot:
            vm._process.domain_ready.emit(_payload(valid=False))
        assert invalid_plot.args == ["Required columns missing from data: operational status"]
        assert not vm.is_clickable
        with qtbot.waitSignal(vm.plot_ready):
            vm.run_operational_domain()
            vm._process.domain_ready.emit(_payload())
        assert start.call_count == 3
        assert vm.is_clickable


def test_disposed_vm_cancels_and_ignores_late_completions(qtbot: QtBot) -> None:
    """Navigation cancels the process before any late replies can update the screen."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    pool = Mock(spec=QThreadPool)
    vm = OperationalDomainViewModel(
        layout, ApplicationSettingsModel(), OperationalDomainPlotOptions(), thread_pool=pool
    )
    with patch.object(vm._process, "start_domain"):
        vm.run_operational_domain()
        vm._process.domain_ready.emit(b"pending plot")
    task = pool.start.call_args.args[0]
    with (
        patch.object(vm._process, "cancel") as cancel,
        qtbot.assertNotEmitted(vm.error_occurred),
        qtbot.assertNotEmitted(vm.simulation_started),
        qtbot.assertNotEmitted(vm.simulation_finished),
        qtbot.assertNotEmitted(vm.status_clear_requested),
        qtbot.assertNotEmitted(vm.status_progress_requested),
    ):
        vm.dispose()
        cancel.assert_called_once_with()
        task.signals.finished.emit(None, "old plot error")
        vm._process.domain_ready.emit(b"old domain")
        vm._process.point_ready.emit([b"old point"])
        vm._process.progress.emit(100, "done")
        vm._process.failed.emit("old failure")
        vm.run_operational_domain()
    pool.start.assert_called_once()
