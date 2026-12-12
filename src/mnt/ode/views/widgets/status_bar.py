"""Custom status bar widget for displaying messages and progress."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSlot
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QStatusBar, QWidget

from ...utils.theme import get_theme_colors
from ..theme import PROGRESS_BAR_CHUNK_COLOR


class StatusBarWidget(QStatusBar):
    """Display the current workflow message and progress."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initializes the StatusBarWidget.

        Args:
            parent: Optional parent QWidget.
        """
        super().__init__(parent)
        self.message_label: QLabel = QLabel("Ready.", self)
        self.progress_bar: QProgressBar = QProgressBar(self)
        self.progress_bar.setMaximumHeight(15)
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(False)

        status_widget = QWidget(self)
        status_layout = QHBoxLayout(status_widget)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.addWidget(self.message_label, 1)
        status_layout.addWidget(self.progress_bar)

        self.addPermanentWidget(status_widget, 1)

        self._apply_styles()

    def _apply_styles(self) -> None:
        """Applies the application theme to the status bar and its widgets."""
        theme_colors = get_theme_colors()
        border_color = theme_colors["border_primary"].name()
        text_color = theme_colors["text_primary"].name()
        progress_bar_bg_color = theme_colors["background_tertiary"].name()

        self.setStyleSheet(f"""
            QStatusBar {{
                border-top: 1px solid {border_color};
                color: {text_color};
            }}
            QLabel {{
                color: {text_color};
                font-size: 9pt;
            }}
            QProgressBar {{
                border: 1px solid {border_color};
                border-radius: 5px;
                background-color: {progress_bar_bg_color};
                text-align: center;
            }}
            QProgressBar::chunk {{
                background-color: {PROGRESS_BAR_CHUNK_COLOR.name()};
                border-radius: 4px;
            }}
        """)

    @pyqtSlot(bool, int, str)
    def set_status(self, busy: bool, progress: int, message: str) -> None:  # noqa: FBT001
        """Display a message, with an activity indicator or percentage for ongoing work."""
        self.message_label.setText(message)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0 if progress < 0 else 100)
            if progress >= 0:
                self.progress_bar.setValue(progress)
