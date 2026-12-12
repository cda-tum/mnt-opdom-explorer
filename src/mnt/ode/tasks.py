"""Background tasks for the application.

This module contains QRunnable task classes that execute background operations
in thread pools, keeping ViewModels focused on business logic and state management.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal, pyqtSlot

from .services import (
    LayoutLoadError,
    LayoutVisualizationService,
    OperationalDomainPlottingService,
    SQDFileService,
)

if TYPE_CHECKING:
    from .models import (
        InputSignalEncoding,
        LayoutModel,
        OperationalDomainPlotOptions,
    )

logger = logging.getLogger(__name__)


# --- File Loading Task ---


class LoadFileTask(QRunnable):
    """Task to load an SQD file in a background thread."""

    class Signals(QObject):
        """Signals available from a running worker thread."""

        finished = pyqtSignal(object, str, str, arguments=[])  # LayoutModel | None, file_path, error_message

    def __init__(self, sqd_file_service: SQDFileService, file_path: str) -> None:
        """Initialize the LoadFileTask.

        Args:
            sqd_file_service: Service instance for file loading.
            file_path: Path to the SQD file.
        """
        super().__init__()
        self.sqd_file_service = sqd_file_service
        self.file_path = file_path
        self.signals = LoadFileTask.Signals()

    @pyqtSlot()
    def run(self) -> None:
        """Execute the file-loading task."""
        layout_model_result: LayoutModel | None = None
        error_message_result = ""
        try:
            logger.info("LoadFileTask: Starting to load %s", self.file_path)
            # SQDFileService is expected to translate load/parsing failures into LayoutLoadError.
            layout_model_result = self.sqd_file_service.load_layout(Path(self.file_path))
            logger.info("LoadFileTask: Successfully loaded %s", self.file_path)
        except LayoutLoadError as e:
            logger.exception("LoadFileTask: LayoutLoadError for %s", self.file_path)
            error_message_result = str(e)
        except Exception as e:
            # Catch-all: this worker runs on a background thread; uncaught exceptions can
            # otherwise disappear silently, so log the traceback and surface the failure.
            logger.exception("LoadFileTask: Unexpected error loading %s", self.file_path)
            error_message_result = f"An unexpected error occurred during file loading: {e}"
        finally:
            self.signals.finished.emit(layout_model_result, self.file_path, error_message_result)


# --- Layout Visualization Tasks ---


class GenerateLayoutPreviewTask(QRunnable):
    """Render the selected input encoding and pattern on a worker."""

    class Signals(QObject):
        """Report pattern count, selected SVG and any preparation error."""

        finished = pyqtSignal(object, object, str, arguments=[])

    def __init__(
        self, service: LayoutVisualizationService, layout: LayoutModel, encoding: InputSignalEncoding, index: int
    ) -> None:
        """Capture one immutable preview request."""
        super().__init__()
        self.service = service
        self.layout = layout
        self.encoding = encoding
        self.index = index
        self.signals = self.Signals()

    def run(self) -> None:
        """Publish the rendered preview or report a worker error."""
        try:
            count, svg = self.service.create_layout_preview(self.layout, self.encoding, self.index)
        except Exception as exc:
            logger.exception("Layout preview failed for input %d", self.index)
            self.signals.finished.emit(0, None, str(exc))
        else:
            self.signals.finished.emit(count, svg, "")


# --- Operational Domain Tasks ---


class PlotOperationalDomainTask(QRunnable):
    """Build an unmanaged figure from the simulated domain on a worker thread."""

    class Signals(QObject):
        """Publish the finished figure or the plotting error."""

        finished = pyqtSignal(object, str, arguments=[])

    def __init__(self, payload: bytes, options: OperationalDomainPlotOptions) -> None:
        """Keep the domain bytes and requested appearance until plotting finishes."""
        super().__init__()
        self._payload = payload
        self._options = options
        self.signals = PlotOperationalDomainTask.Signals()

    def run(self) -> None:
        """Parse the returned samples and build the figure without a GUI canvas."""
        try:
            figure = OperationalDomainPlottingService.plot_bytes(self._payload, self._options)
        except Exception as exc:
            logger.exception("Operational domain plotting failed.")
            self.signals.finished.emit(None, str(exc))
        else:
            self.signals.finished.emit(figure, "")
