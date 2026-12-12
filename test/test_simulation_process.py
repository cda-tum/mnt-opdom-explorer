"""Failure and retry through the same Qt simulation process controller."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from mnt.ode.models import ApplicationSettingsModel, LayoutModel
from mnt.ode.simulation_process import NativeSimulationProcess
from mnt.pyfiction import read_sqd_layout_100, sidb_100_lattice, sidb_technology

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


def test_failed_start_and_native_error_allow_retry(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Release each failed job's process and directory before accepting another job."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    controller = NativeSimulationProcess()
    settings = ApplicationSettingsModel()
    layout_path = Path(__file__).parent / "resources" / "or_gate.sqd"
    gate = LayoutModel(source_file_path=layout_path, sidb_layout=read_sqd_layout_100(str(layout_path)))

    with monkeypatch.context() as missing_python:
        missing_python.setattr(sys, "executable", str(tmp_path / "missing-python"))
        if sys.platform == "win32":
            missing_python.setattr(sys, "_base_executable", sys.executable)
        with qtbot.waitSignal(controller.failed) as failed_start:
            controller.start_domain(gate, settings)
        assert failed_start.args[0]
    assert not list(tmp_path.glob("mnt-ode-*"))

    lattice = sidb_100_lattice()
    lattice.assign_cell_type((0, 0), sidb_technology.cell_type.NORMAL)
    invalid_gate = LayoutModel(source_file_path=tmp_path / "invalid.sqd", sidb_layout=lattice)
    with qtbot.waitSignal(controller.failed, timeout=15000) as native_error:
        controller.start_domain(invalid_gate, settings)
    assert "Detected 0 input and 0 output pairs" in native_error.args[0]
    assert not list(tmp_path.glob("mnt-ode-*"))

    for sweep in (settings.operational_domain.x_sweep, settings.operational_domain.y_sweep):
        sweep.parameter_range.max_val = sweep.parameter_range.min_val + sweep.parameter_range.step_size
    with qtbot.waitSignal(controller.domain_ready, timeout=15000) as retried:
        controller.start_domain(gate, settings)
        with pytest.raises(RuntimeError, match="already running"):
            controller.start_domain(gate, settings)
    assert b"operational status" in retried.args[0]
    assert not list(tmp_path.glob("mnt-ode-*"))


def test_snapshot_write_failure_releases_job_directory(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A failed write after creating the layout snapshot cleans up the partial job."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    controller = NativeSimulationProcess()
    layout = LayoutModel(source_file_path=tmp_path / "gate.sqd", sidb_layout=sidb_100_lattice())
    with (
        patch.object(Path, "write_text", side_effect=OSError("disk full")),
        qtbot.waitSignal(controller.failed) as error,
    ):
        controller.start_domain(layout, ApplicationSettingsModel())
    assert error.args == ["disk full"]
    assert not list(tmp_path.glob("mnt-ode-*"))
