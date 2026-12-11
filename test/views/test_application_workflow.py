"""Exercise a real SiDB layout through the desktop application's main workflow."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from matplotlib.backend_bases import MouseButton, MouseEvent
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QPushButton

from mnt.ode.container import ServiceContainer
from mnt.ode.viewmodels.welcome import WelcomeViewModel
from mnt.ode.views.main_window import MainWindow
from mnt.ode.views.welcome import Welcome
from mnt.pyfiction import sidb_100_lattice, sidb_technology, write_sqd_layout

if TYPE_CHECKING:
    import pytest
    from pytestqt.qtbot import QtBot


def test_explore_or_gate(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    """Open an SQD, run a small sweep, inspect a point and return to settings."""
    container = ServiceContainer()
    vm = container.create_main_window_viewmodel()
    window = MainWindow(vm)
    qtbot.addWidget(window)
    window.show()
    fixture = Path(__file__).resolve().parents[1] / "resources" / "or_gate.sqd"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_args: (str(fixture), ""))
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        window.open_action.trigger()

    assert window.settings_widget.isVisible()
    preview = window.layout_visualization_widget
    assert preview.input_slider.maximum() == 3
    assert not preview.pixmap_label.pixmap().isNull()
    preview.input_slider.setValue(3)
    assert window.settings_widget.boolean_function_combo.currentText() == "OR"
    vm.settings_vm.set_sweep_field("x", "min_val", 5.5)
    vm.settings_vm.set_sweep_field("x", "max_val", 5.7)
    vm.settings_vm.set_sweep_field("y", "min_val", 4.9)
    vm.settings_vm.set_sweep_field("y", "max_val", 5.1)

    with qtbot.waitSignal(vm.operational_domain_vm_ready) as created:
        window.settings_widget.run_button.click()
    domain = created.args[0]
    qtbot.waitUntil(lambda: domain.is_clickable, timeout=15000)
    result = window.operational_domain_plot_widget
    assert result is not None
    assert result.isVisible()
    canvas = result.findChild(FigureCanvasQTAgg)
    assert canvas is not None
    canvas.draw()
    axes = canvas.figure.axes[0]
    x, y = axes.transData.transform((5.64, 4.96))
    with qtbot.waitSignal(domain.single_point_layout_svgs_ready, timeout=30000) as charged:
        canvas.callbacks.process(
            "button_press_event", MouseEvent("button_press_event", canvas, x, y, button=MouseButton.LEFT)
        )
    np.testing.assert_equal(axes.collections[-1].get_offsets(), [[5.6, 5.0]])
    assert len(charged.args[0]) == 4
    assert all(charged.args[0])
    assert not preview.pixmap_label.pixmap().isNull()

    rerun = result.findChild(QPushButton, "runButton")
    assert rerun is not None
    with qtbot.waitSignal(vm.settings_requested):
        rerun.click()
    assert window.settings_widget.isVisible()
    window.back_button.click()
    assert window.welcome_widget.isVisible()
    assert not window.run_op_domain_action.isEnabled()


def test_drop_opens_first_supported_layout(qtbot: QtBot, tmp_path: Path) -> None:
    """Drag feedback and drop use the same file validation as the picker."""
    vm = WelcomeViewModel()
    view = Welcome(vm)
    qtbot.addWidget(view)
    view.show()
    layout = tmp_path / "gate.SQD"
    layout.touch()
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(tmp_path / "missing.sqd")), QUrl.fromLocalFile(str(layout))])
    action = Qt.DropAction.CopyAction
    button = Qt.MouseButton.LeftButton
    modifiers = Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPoint(10, 10), action, data, button, modifiers)
    QApplication.sendEvent(view, enter)
    assert enter.isAccepted()
    assert view.drop_area_frame.objectName() == "dropAreaFrameAccept"
    drop = QDropEvent(QPointF(10, 10), action, data, button, modifiers)
    with qtbot.waitSignal(vm.file_selected) as selected:
        QApplication.sendEvent(view, drop)
    assert selected.args == [str(layout)]
    assert view.drop_area_frame.objectName() == "dropAreaFrame"


def test_open_after_parser_error(qtbot: QtBot, tmp_path: Path) -> None:
    """A failed load explains the problem and lets the user open a valid layout."""
    vm = ServiceContainer().create_main_window_viewmodel()
    window = MainWindow(vm)
    qtbot.addWidget(window)
    window.show()
    damaged = tmp_path / "damaged.sqd"
    damaged.write_text("<broken", encoding="utf-8")

    with qtbot.waitSignal(vm.welcome_vm.error_occurred, timeout=15000) as error:
        vm.welcome_vm.select_file(str(damaged))
    assert damaged.name in error.args[0]
    assert window.welcome_widget.loading_label.isVisible()
    assert window.welcome_widget.loading_label.text() == error.args[0]
    assert not window.run_op_domain_action.isEnabled()

    fixture = Path(__file__).resolve().parents[1] / "resources" / "or_gate.sqd"
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        vm.welcome_vm.select_file(str(fixture))
    assert window.settings_widget.isVisible()
    assert window.run_op_domain_action.isEnabled()


def test_gate_override_survives_return_to_settings_until_next_load(qtbot: QtBot, tmp_path: Path) -> None:
    """Use the first named gate, retain an override for a retry, and default an unrecognized file to AND."""
    vm = ServiceContainer().create_main_window_viewmodel()
    window = MainWindow(vm)
    qtbot.addWidget(window)
    layout = tmp_path / "layout_nOr_OR.sqd"
    # Missing primary pairs make the simulator report which gate was used.
    lattice = sidb_100_lattice()
    lattice.assign_cell_type((0, 0), sidb_technology.cell_type.NORMAL)
    lattice.assign_cell_type((3, 3), sidb_technology.cell_type.NORMAL)
    write_sqd_layout(lattice, str(layout))
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        vm.welcome_vm.select_file(str(layout))
    gate = window.settings_widget.boolean_function_combo
    assert gate.currentText() == "NOR"
    gate.setCurrentText("XNOR")
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        window.settings_widget.run_button.click()
    assert "XNOR requires" in vm.status_message
    assert gate.currentText() == "XNOR"
    replacement = layout.rename(tmp_path / "sensor.sqd")
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        vm.welcome_vm.select_file(str(replacement))
    assert gate.currentText() == "AND"
