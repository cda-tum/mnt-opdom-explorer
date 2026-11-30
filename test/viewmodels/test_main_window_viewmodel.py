"""Regression tests for queued completions and navigation between layout sessions."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
from PyQt6.QtCore import QCoreApplication, QThreadPool

from mnt.ode.models import LayoutModel
from mnt.ode.viewmodels.main_window import MainWindowViewModel
from mnt.ode.views.main_window import MainWindow

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


@pytest.fixture
def window(qtbot: QtBot) -> tuple[MainWindow, MainWindowViewModel, Mock]:
    """Bind the real widgets and capture workers so late replies can be delivered on demand.

    Returns:
        The bound window, its ViewModel and its controlled worker pool.
    """
    pool = Mock(spec=QThreadPool)
    vm = MainWindowViewModel(Mock(), Mock(), Mock(), thread_pool=pool)
    widget = MainWindow(vm)
    qtbot.addWidget(widget)
    return widget, vm, pool


@pytest.mark.parametrize("close", [False, True], ids=["back-and-replace", "close"])
def test_retired_plot_cannot_publish(
    window: tuple[MainWindow, MainWindowViewModel, Mock],
    qtbot: QtBot,
    tmp_path: Path,
    *,
    close: bool,
) -> None:
    """Ignore old plot results after navigation, including when another layout is loading."""
    widget, vm, pool = window
    first = tmp_path / "first.sqd"
    first.touch()
    vm.welcome_vm.select_file(str(first))
    load = pool.start.call_args.args[0]
    load.signals.finished.emit(LayoutModel(source_file_path=first, sidb_layout=None), str(first), "")
    qtbot.waitUntil(lambda: pool.start.call_count == 2)
    plots = pool.start.call_args.args[0]
    if close:
        widget.close()
    else:
        vm.go_to_welcome()
        replacement = tmp_path / "replacement.sqd"
        replacement.touch()
        vm.welcome_vm.select_file(str(replacement))
    previous_status = vm.status_message
    plots.signals.finished.emit(1, b"old", "")
    QCoreApplication.processEvents()
    assert widget.stacked_widget.currentWidget() is widget.welcome_widget
    assert vm.status_message == previous_status
    assert not widget.run_op_domain_action.isEnabled()


def test_preview_failure_can_retry(window: tuple[MainWindow, MainWindowViewModel, Mock], qtbot: QtBot) -> None:
    """Surface preview errors on the welcome screen and enable the next open command."""
    widget, vm, pool = window
    vm.load_sqd_file("layout.sqd")
    load = pool.start.call_args.args[0]
    load.signals.finished.emit(LayoutModel(source_file_path=Path("layout.sqd"), sidb_layout=None), "layout.sqd", "")
    qtbot.waitUntil(lambda: pool.start.call_count == 2)
    plots = pool.start.call_args.args[0]
    plots.signals.finished.emit(0, None, "")
    qtbot.waitUntil(lambda: not vm.is_busy)
    assert not vm.current_file_name
    assert "No previews available" in widget.welcome_widget.loading_label.text()
    assert widget.open_action.isEnabled()
    assert not vm.can_run_simulation
    vm.load_sqd_file("retry.sqd")
    assert pool.start.call_count == 3


def test_retired_file_cannot_select_gate_for_replacement(window: tuple[MainWindow, MainWindowViewModel, Mock]) -> None:
    """Duplicate opens and late file completions cannot replace the active request or start a run."""
    widget, vm, pool = window
    old = Path("old_XOR.sqd")
    vm.load_sqd_file(str(old))
    load = pool.start.call_args.args[0]
    vm.load_sqd_file("duplicate.sqd")
    vm.settings_vm.request_run_simulation()
    assert pool.start.call_count == 1
    assert widget.operational_domain_plot_widget is None

    vm.go_to_welcome()
    vm.load_sqd_file("replacement_NOR.sqd")
    load.signals.finished.emit(LayoutModel(source_file_path=old, sidb_layout=None), str(old), "")
    assert pool.start.call_count == 2
    assert not vm.current_file_name
    assert vm.is_busy
    assert widget.settings_widget.boolean_function_combo.currentText() == "AND"


def test_invalid_replacement_keeps_active_layout(
    window: tuple[MainWindow, MainWindowViewModel, Mock], qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Opening a missing file from settings leaves the current layout usable and displays the error."""
    widget, vm, pool = window
    vm.load_sqd_file("layout.sqd")
    load = pool.start.call_args.args[0]
    load.signals.finished.emit(LayoutModel(source_file_path=Path("layout.sqd"), sidb_layout=None), "layout.sqd", "")
    qtbot.waitUntil(lambda: pool.start.call_count == 2)
    plots = pool.start.call_args.args[0]
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>'
    plots.signals.finished.emit(1, svg, "")
    qtbot.waitUntil(lambda: vm.can_run_simulation)
    monkeypatch.setattr("mnt.ode.views.welcome.QFileDialog.getOpenFileName", lambda *_args: ("missing.sqd", ""))
    widget.open_action.trigger()
    assert vm.can_run_simulation
    assert vm.current_file_name == "layout.sqd"
    assert widget.stacked_widget.currentWidget() is widget.main_analysis_container
    assert "missing.sqd" in widget.status_bar.message_label.text()
