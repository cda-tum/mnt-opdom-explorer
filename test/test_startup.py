"""Startup tests for the installed application."""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def test_installed_gui_starts_and_closes(tmp_path: Path) -> None:
    """Launch the installed GUI entry point from outside the source tree."""
    program = """
import sys
import sysconfig
from importlib.metadata import distribution
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMainWindow

exec_event_loop = QApplication.exec

def close_after_startup():
    if sysconfig.get_config_var("Py_GIL_DISABLED"):
        assert not sys._is_gil_enabled(), "An imported GUI or simulation dependency enabled the GIL"
    window, = [w for w in QApplication.topLevelWidgets() if isinstance(w, QMainWindow)]
    assert window.isVisible()
    assert not window.windowIcon().isNull()
    assert QApplication.applicationVersion() == distribution("mnt-ode").version
    QTimer.singleShot(0, window.close)
    return exec_event_loop()

QApplication.exec = staticmethod(close_after_startup)
entry_point, = distribution("mnt-ode").entry_points.select(group="gui_scripts", name="mnt-ode")
raise SystemExit(entry_point.load()())
"""
    subprocess.run([sys.executable, "-I", "-c", program], cwd=tmp_path, check=True, timeout=30)  # noqa: S603
