"""ViewModel for the Welcome screen."""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

logger = logging.getLogger(__name__)


class WelcomeViewModel(QObject):
    """ViewModel for the Welcome screen.

    Manages the loading state and file selection logic for the welcome screen.
    Decouples the view from business logic and state management.
    """

    loading_state_changed = pyqtSignal(bool, str, object, arguments=[])  # loading, message, progress (int or None)
    file_selected = pyqtSignal(str, arguments=[])  # file_path
    error_occurred = pyqtSignal(str, arguments=[])

    def __init__(self, parent: QObject | None = None) -> None:
        """Initializes the WelcomeViewModel.

        Args:
            parent: The parent QObject, if any.
        """
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._loading = False

    @property
    def is_loading(self) -> bool:
        """Whether the view model is loading a layout."""
        return self._loading

    def accepts_file(self, path: Path) -> bool:
        """Check a local drag or drop candidate.

        Returns:
            True if the picker is idle and the file is an SQD layout.
        """
        return not self._loading and path.suffix.lower() == ".sqd" and path.is_file()

    @pyqtSlot(str)
    def select_file(self, file_path: str) -> None:
        """Handles file selection.

        Args:
            file_path: The path to the selected SQD file.
        """
        if self._loading:
            logger.info("File selection prevented: A file is already being processed.")
            return

        path = Path(file_path)
        if not path.is_file():
            self.report_error(f"File does not exist: {file_path}")
            return

        if path.suffix.lower() != ".sqd":
            self.report_error(f"Invalid file extension: {file_path}. Expected .sqd")
            return

        logger.info("File selected: %s", file_path)
        self.set_loading_state(loading=True, message=f"Processing {path.name}...")
        self.file_selected.emit(file_path)

    def report_error(self, message: str) -> None:
        """Report a selection or loading failure wherever the picker was invoked."""
        logger.warning("%s", message)
        self.error_occurred.emit(message)

    def set_loading_state(self, *, loading: bool, message: str | None = None, progress: int | None = None) -> None:
        """Updates the loading state.

        Args:
            loading: Whether the application is in a loading state.
            message: Optional message to display during loading.
            progress: Optional progress value (0-100).
        """
        self._loading = loading
        message = message or ("Loading..." if loading else "Ready.")
        self.loading_state_changed.emit(loading, message, progress)
        logger.debug("Loading state changed: loading=%s, message=%s, progress=%s", loading, message, progress)

    @pyqtSlot()
    def reset_loading_state(self) -> None:
        """Resets the loading state to not loading."""
        self.set_loading_state(loading=False)
