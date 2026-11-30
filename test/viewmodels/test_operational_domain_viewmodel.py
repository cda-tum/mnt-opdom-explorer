"""Regression tests for the operational-domain process and plotting-worker handoff."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

from PyQt6.QtCore import QThreadPool

from mnt.ode.models import ApplicationSettingsModel, LayoutModel, OperationalDomainPlotOptions, SweepDimension
from mnt.ode.viewmodels.operational_domain import OperationalDomainViewModel
from mnt.ode.views.operational_domain import OperationalDomainView

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


def test_inspect_processed_domain(qtbot: QtBot) -> None:
    """Plot returned CSV, inspect a point once and recover from a failed point."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
    settings = ApplicationSettingsModel()
    vm = OperationalDomainViewModel(layout, settings, OperationalDomainPlotOptions())
    view = OperationalDomainView(vm)
    qtbot.addWidget(view)
    with patch.object(vm._process, "start_domain") as domain, qtbot.waitSignal(vm.plot_ready):
        vm.run_operational_domain()
        vm._process.domain_ready.emit(b"epsilon_r,lambda_tf,operational status\n2,3,1\n")
    domain.assert_called_once_with(layout, settings)
    with patch.object(vm._process, "start_point") as start:
        view.plot_clicked.emit(2.0, 3.0)
        view.plot_clicked.emit(4.0, 5.0)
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
    assert view._highlight_dot is None


def test_failed_domain_and_plot_can_be_retried(qtbot: QtBot) -> None:
    """Release the busy state after either the native calculation or plotting fails."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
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
            vm._process.domain_ready.emit(b"epsilon_r,lambda_tf\n2,3\n")
        assert invalid_plot.args == ["Required columns missing from data: operational status"]
        assert not vm.is_clickable
        with qtbot.waitSignal(vm.plot_ready):
            vm.run_operational_domain()
            vm._process.domain_ready.emit(b"epsilon_r,lambda_tf,operational status\n2,3,1\n")
        assert start.call_count == 3
        assert vm.is_clickable


def test_disposed_vm_cancels_and_ignores_late_completions(qtbot: QtBot) -> None:
    """Navigation cancels the process before any late replies can update the screen."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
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
