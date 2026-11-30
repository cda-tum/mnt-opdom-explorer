"""Error payloads used to finish background file and preview requests."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

from mnt.ode.models import InputSignalEncoding, LayoutModel
from mnt.ode.services import LayoutVisualizationService, SQDFileService
from mnt.ode.tasks import GenerateLayoutPreviewTask, LoadFileTask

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
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
    task = GenerateLayoutPreviewTask(LayoutVisualizationService(), layout, InputSignalEncoding.DISTANCE, 0)
    with qtbot.waitSignal(task.signals.finished) as done:
        task.run()
    assert done.args == [0, None, "SiDB layout cannot be None."]
