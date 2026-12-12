"""Check GUI navigation while pyfiction is calculating a real operational domain."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PyQt6.QtCore import QProcess, QTimer

from mnt.ode.container import ServiceContainer
from mnt.ode.views.main_window import MainWindow

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


@pytest.mark.parametrize("action", ["back", "close"])
def test_navigation_interrupts_active_native_sweep(
    qtbot: QtBot, action: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A GUI timer fires during a real sweep and either exit gesture terminates its child."""
    # Record the interpreter doing the simulation, including when a venv uses an executable redirector.
    (tmp_path / "sitecustomize.py").write_text(
        'import os\nfrom pathlib import Path\nPath("worker.pid").write_text(str(os.getpid()))\n', encoding="utf-8"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path), prepend=os.pathsep)
    container = ServiceContainer()
    vm = container.create_main_window_viewmodel()
    window = MainWindow(vm)
    qtbot.addWidget(window)
    window.show()
    layout = Path(__file__).resolve().parents[1] / "resources" / "or_gate.sqd"
    with qtbot.waitSignal(vm.settings_requested, timeout=15000):
        vm.welcome_vm.select_file(str(layout))

    # The child acknowledges this bounded grid immediately before entering pyfiction.
    # Waiting on that signal excludes interpreter startup from the responsiveness check.
    settings = vm.settings_vm
    settings.set_boolean_function("OR")
    settings.set_sweep_field("x", "min_val", 1.0)
    settings.set_sweep_field("x", "max_val", 4.65)
    settings.set_sweep_field("x", "step_size", 0.01)
    settings.set_sweep_field("y", "min_val", 1.0)
    settings.set_sweep_field("y", "max_val", 4.65)
    settings.set_sweep_field("y", "step_size", 0.01)

    with (
        qtbot.waitSignal(
            vm.status_changed,
            timeout=30000,
            check_params_cb=lambda busy, progress, message: (
                busy and progress == 0 and message == "Calculating operational domain..."
            ),
        ),
        qtbot.waitSignal(vm.operational_domain_vm_ready) as created,
    ):
        window.settings_widget.run_button.click()
    domain = created.args[0]
    child = domain.findChild(QProcess)
    assert child is not None
    job = Path(child.workingDirectory())
    worker_pid = int((job / "worker.pid").read_text())
    managed_pid = child.processId()
    assert managed_pid not in {0, os.getpid()}

    heartbeat = QTimer()
    heartbeat.setSingleShot(True)
    with qtbot.waitSignal(heartbeat.timeout):
        heartbeat.start(0)
    assert child.state() == QProcess.ProcessState.Running

    with (
        qtbot.assertNotEmitted(domain.plot_ready),
        qtbot.assertNotEmitted(domain.error_occurred),
        qtbot.waitSignal(child.finished, timeout=5000) as stopped,
    ):
        if action == "back":
            window.back_button.click()
            assert window.welcome_widget.isVisible()
            assert not vm.can_run_simulation
        else:
            window.close()
            assert not window.isVisible()
    assert managed_pid == worker_pid
    assert not job.exists()
    exit_code, exit_status = stopped.args
    assert exit_code != 0 or exit_status == QProcess.ExitStatus.CrashExit
