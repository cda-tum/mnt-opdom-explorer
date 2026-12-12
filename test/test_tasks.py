"""Payloads delivered by background file, preview and plot tasks."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import numpy as np

from mnt.ode.models import InputSignalEncoding, LayoutModel, OperationalDomainPlotOptions
from mnt.ode.services import LayoutVisualizationService, SQDFileService
from mnt.ode.services.operational_domain_plotting_service import DomainPlot
from mnt.ode.tasks import GenerateLayoutPreviewTask, LoadFileTask, PlotOperationalDomainTask
from mnt.pyfiction.sidb import sidb_layout

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


def test_unexpected_file_error_identifies_the_failed_request(qtbot: QtBot) -> None:
    """Preserve the file name when the loader raises an unexpected exception."""
    service = Mock(spec=SQDFileService)
    service.load_layout.side_effect = RuntimeError("loader unavailable")
    task = LoadFileTask(service, "gate.sqd")
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    assert done.args == [None, "gate.sqd", "An unexpected error occurred during file loading: loader unavailable"]


def test_preview_error_returns_empty_selection(qtbot: QtBot) -> None:
    """Allow the preview consumer to clear the pattern count and image after a failure."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=sidb_layout())
    task = GenerateLayoutPreviewTask(LayoutVisualizationService(), layout, InputSignalEncoding.DISTANCE, 1)
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    count, image, message = done.args
    assert (count, image) == (0, None)
    assert "Input index 1 is outside" in message


def test_loaded_file_can_preview_last_input(qtbot: QtBot) -> None:
    """The layout returned by a file task can be passed directly to a preview task."""
    path = Path(__file__).parent / "resources" / "or_gate.sqd"
    load = LoadFileTask(SQDFileService(), str(path))
    with qtbot.waitSignal(load.signals.finished) as loaded:
        load.run()
    layout, source, error = loaded.args
    assert isinstance(layout, LayoutModel)
    assert layout.source_file_path == path
    assert (source, error) == (str(path), "")
    preview = GenerateLayoutPreviewTask(LayoutVisualizationService(), layout, InputSignalEncoding.DISTANCE, 3)
    with qtbot.waitSignal(preview.signals.finished) as rendered:
        preview.run()
    count, svg, error = rendered.args
    assert (count, error) == (4, "")
    assert b"<svg" in svg


def test_missing_file_returns_loader_message(qtbot: QtBot, tmp_path: Path) -> None:
    """A missing file preserves the actionable error from the SQD loader."""
    path = str(tmp_path / "missing.sqd")
    task = LoadFileTask(SQDFileService(), path)
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    assert done.args == [None, path, f"File not found: {path}"]


def test_plot_task_emits_plot(qtbot: QtBot) -> None:
    """The plot task delivers a plot containing the worker's operational point."""
    payload = io.BytesIO()
    np.savez(payload, epsilon_r=[3.0], lambda_tf=[2.0], allow_pickle=False, **{"operational status": [True]})
    task = PlotOperationalDomainTask(payload.getvalue(), OperationalDomainPlotOptions())
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    plot, error = done.args
    assert not error
    assert isinstance(plot, DomainPlot)
    np.testing.assert_equal([plot.x, plot.y, plot.operational], [[3.0], [2.0], [True]])


def test_plot_task_reports_missing_axis(qtbot: QtBot) -> None:
    """The view receives the missing column name in place of a plot."""
    payload = io.BytesIO()
    np.savez(payload, epsilon_r=[3.0], allow_pickle=False, **{"operational status": [True]})
    task = PlotOperationalDomainTask(payload.getvalue(), OperationalDomainPlotOptions())
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    assert done.args == [None, "Required columns missing from data: lambda_tf"]
