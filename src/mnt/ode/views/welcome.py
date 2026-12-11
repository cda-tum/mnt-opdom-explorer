"""Welcome widget for the Operational Domain Explorer.

Provides a drag-and-drop area and a browse button for loading SQD files.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QDropEvent, QFont
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..utils import IconLoader, is_dark_mode
from ..utils.theme import get_theme_colors
from .constants import (
    BUTTON_MIN_HEIGHT,
    BUTTON_MIN_WIDTH,
    FONT_SIZE_NORMAL,
    FONT_SIZE_SUBTITLE,
    FONT_SIZE_TITLE,
    ICON_SIZE_LARGE,
    PROGRESS_BAR_HEIGHT,
    PROGRESS_BAR_MIN_WIDTH,
    WELCOME_DROP_AREA_SPACING,
    WELCOME_WIDGET_MARGIN,
)
from .theme import (
    BUTTON_BG_COLOR,
    BUTTON_TEXT_COLOR,
    PROGRESS_BAR_CHUNK_COLOR,
)

if TYPE_CHECKING:
    from ..viewmodels import WelcomeViewModel

logger = logging.getLogger(__name__)


class Welcome(QWidget):
    """Initial widget displayed to the user, prompting for SQD file input.

    Features a drag-and-drop area and a browse button.
    Emits a signal when a file is selected.
    """

    def __init__(self, view_model: WelcomeViewModel, parent: QWidget | None = None) -> None:
        """Initializes the Welcome widget.

        Args:
            view_model: The WelcomeViewModel instance.
            parent: The parent widget, if any.
        """
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._vm = view_model
        self._icon_loader = IconLoader()
        self._is_dark_mode = is_dark_mode()

        self._init_ui()
        self._apply_styles()
        self._connect_vm_to_ui()
        logger.debug("Welcome view initialized with ViewModel.")

    def _init_ui(self) -> None:
        """Initializes the user interface components."""
        self.setAcceptDrops(True)

        main_layout = QVBoxLayout(self)
        # Overall padding for the Welcome widget content
        main_layout.setContentsMargins(
            WELCOME_WIDGET_MARGIN, WELCOME_WIDGET_MARGIN, WELCOME_WIDGET_MARGIN, WELCOME_WIDGET_MARGIN
        )

        # --- Drop Area ---
        self.drop_area_frame = QFrame(self)
        self.drop_area_frame.setObjectName("dropAreaFrame")
        self.drop_area_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        drop_layout = QVBoxLayout(self.drop_area_frame)
        drop_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.setSpacing(WELCOME_DROP_AREA_SPACING)

        # Icon
        self.icon_label = QLabel(self)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        upload_icon = self._icon_loader.load_icon("file-upload")
        self.icon_label.setPixmap(upload_icon.pixmap(ICON_SIZE_LARGE, ICON_SIZE_LARGE))
        drop_layout.addWidget(self.icon_label)

        # Instructional Text
        self.drop_text_label = QLabel("Drag & Drop an SQD File Here", self)
        font = self.drop_text_label.font()
        font.setPointSize(FONT_SIZE_TITLE)
        font.setWeight(QFont.Weight.Bold)
        self.drop_text_label.setFont(font)
        self.drop_text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(self.drop_text_label)

        self.or_text_label = QLabel("or", self)
        font_or = self.or_text_label.font()
        font_or.setPointSize(FONT_SIZE_SUBTITLE)
        self.or_text_label.setFont(font_or)
        self.or_text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(self.or_text_label)

        # Browse Button
        self.browse_button = QPushButton(self)
        browse_icon = self._icon_loader.load_icon("folder-open")
        self.browse_button.setIcon(browse_icon)
        self.browse_button.setText("Browse Files...")
        self.browse_button.clicked.connect(self.open_file_dialog)
        self.browse_button.setObjectName("browseButton")
        self.browse_button.setMinimumHeight(BUTTON_MIN_HEIGHT)
        self.browse_button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.browse_button.setMinimumWidth(BUTTON_MIN_WIDTH)
        drop_layout.addWidget(self.browse_button, 0, Qt.AlignmentFlag.AlignCenter)

        # Make drop_area_frame the primary expanding widget
        main_layout.addWidget(self.drop_area_frame, 1)

        # --- Container for Loading Indicators ---
        self.loading_indicators_container = QWidget(self)
        loading_indicators_layout = QVBoxLayout(self.loading_indicators_container)
        loading_indicators_layout.setContentsMargins(0, 20, 0, 10)
        loading_indicators_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_indicators_layout.setSpacing(8)

        self.loading_label = QLabel("Loading...", self)
        font_loading = self.loading_label.font()
        font_loading.setPointSize(FONT_SIZE_NORMAL)
        self.loading_label.setFont(font_loading)
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_indicators_layout.addWidget(self.loading_label)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMaximumHeight(PROGRESS_BAR_HEIGHT)
        self.progress_bar.setMinimumWidth(PROGRESS_BAR_MIN_WIDTH)
        self.progress_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        loading_indicators_layout.addWidget(self.progress_bar)

        self.loading_indicators_container.setLayout(loading_indicators_layout)

        label_height = self.loading_label.fontMetrics().height()
        progress_bar_height = self.progress_bar.maximumHeight()
        container_spacing = loading_indicators_layout.spacing()
        margins = loading_indicators_layout.contentsMargins()
        min_container_height = label_height + progress_bar_height + container_spacing + margins.top() + margins.bottom()
        self.loading_indicators_container.setMinimumHeight(min_container_height)
        self.loading_indicators_container.setMaximumHeight(min_container_height + 10)
        # Allow loading container to expand horizontally
        self.loading_indicators_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.loading_label.setVisible(False)
        self.progress_bar.setVisible(False)

        # Add a loading container with no stretch, so it takes its fixed vertical size
        main_layout.addWidget(self.loading_indicators_container, 0)

        self.setLayout(main_layout)

    def _apply_styles(self) -> None:
        """Applies stylesheets for a consistent look using theme constants."""
        theme_colors = get_theme_colors()

        bg_color = theme_colors["background_primary"].name()
        border_color = theme_colors["border_primary"].name()
        text_color = theme_colors["text_primary"].name()
        drop_area_bg_color = theme_colors["background_secondary"].name()
        drop_area_accept_bg_color = (
            QColor(drop_area_bg_color).lighter(105).name()
            if not self._is_dark_mode
            else QColor(drop_area_bg_color).darker(105).name()
        )

        button_bg_color_name = BUTTON_BG_COLOR.name()
        button_text_color_name = BUTTON_TEXT_COLOR.name()
        progress_bar_bg_color_name = theme_colors["background_tertiary"].name()
        progress_bar_chunk_color_name = PROGRESS_BAR_CHUNK_COLOR.name()

        self.setStyleSheet(f"""
            Welcome {{
                background-color: {bg_color};
            }}
            #dropAreaFrame {{
                border: 2px dashed {border_color};
                border-radius: 15px;
                background-color: {drop_area_bg_color};
            }}
            #dropAreaFrameAccept {{
                border: 2px solid {button_bg_color_name};
                border-radius: 15px;
                background-color: {drop_area_accept_bg_color};
            }}
            QLabel {{
                color: {text_color};
            }}
            QPushButton#browseButton {{
                background-color: {button_bg_color_name};
                color: {button_text_color_name};
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 11pt;
                font-weight: bold;
            }}
            QPushButton#browseButton:hover {{
                background-color: {BUTTON_BG_COLOR.lighter(120).name()};
            }}
            QPushButton#browseButton:pressed {{
                background-color: {BUTTON_BG_COLOR.darker(120).name()};
            }}
            QProgressBar {{
                border: 1px solid {border_color};
                border-radius: 5px;
                background-color: {progress_bar_bg_color_name};
                text-align: center;
            }}
            QProgressBar::chunk {{
                background-color: {progress_bar_chunk_color_name};
                border-radius: 4px;
            }}
        """)

    def _connect_vm_to_ui(self) -> None:
        """Connects ViewModel signals to UI update slots."""
        self._vm.loading_state_changed.connect(self._update_loading_ui)
        self._vm.error_occurred.connect(self._show_error)

    @pyqtSlot(bool, str, object)
    def _update_loading_ui(self, loading: bool, message: str, progress: int | None) -> None:  # noqa: FBT001
        """Updates the UI based on the loading state from ViewModel.

        Args:
            loading: Whether the widget is in a loading state.
            message: Message to display during loading.
            progress: Progress value (0-100) or None for indeterminate.
        """
        self.browse_button.setEnabled(not loading)
        self.setAcceptDrops(not loading)

        if loading:
            self.loading_label.setText(message)
            self.loading_label.setVisible(True)
            self.progress_bar.setVisible(True)
            if progress is not None:
                self.progress_bar.setRange(0, 100)
                self.progress_bar.setValue(progress)
            else:
                self.progress_bar.setRange(0, 0)
        else:
            self.loading_label.setVisible(False)
            self.progress_bar.setVisible(False)
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

    @pyqtSlot(str)
    def _show_error(self, message: str) -> None:
        self.loading_label.setText(message)
        self.loading_label.setVisible(True)

    @pyqtSlot()
    def open_file_dialog(self) -> None:
        """Opens a file dialog to select an SQD file."""
        if self._vm.is_loading:
            logger.info("File dialog opening prevented: A file is already being processed.")
            return

        file_path_str, _ = QFileDialog.getOpenFileName(self, "Open SiDB Layout File", "", "SQD Files (*.sqd)")
        if file_path_str:
            logger.info("File selected via dialog: %s", file_path_str)
            self._vm.select_file(file_path_str)

    def _dropped_file(self, event: QDropEvent) -> Path | None:
        mime_data = event.mimeData()
        if not self._vm.is_loading and mime_data is not None:
            for url in mime_data.urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if self._vm.accepts_file(path):
                        return path
        return None

    def dragEnterEvent(self, event: QDragEnterEvent | None) -> None:  # noqa: N802
        """Highlight the drop area when it can accept a local SQD."""
        if event is None:
            return
        if self._dropped_file(event) is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self.drop_area_frame.setObjectName("dropAreaFrameAccept")
        self._update_frame_style()

    def dragLeaveEvent(self, event: QDragLeaveEvent | None) -> None:  # noqa: N802
        """Restore the normal appearance when the drag leaves."""
        self.drop_area_frame.setObjectName("dropAreaFrame")
        self._update_frame_style()
        if event is not None:
            event.accept()

    def dropEvent(self, event: QDropEvent | None) -> None:  # noqa: N802
        """Open the first supported layout in the drop."""
        self.drop_area_frame.setObjectName("dropAreaFrame")
        self._update_frame_style()
        if event is None:
            return
        path = self._dropped_file(event)
        if path is None:
            event.ignore()
            return
        event.acceptProposedAction()
        self._vm.select_file(str(path))

    def _update_frame_style(self) -> None:
        style = self.drop_area_frame.style()
        if style is not None:
            style.unpolish(self.drop_area_frame)
            style.polish(self.drop_area_frame)
        self.drop_area_frame.update()
