"""Main window view for the Operational Domain Explorer."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, QUrl, pyqtSlot
from PyQt6.QtGui import QAction, QCloseEvent, QDesktopServices, QKeyEvent, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..utils.icon_loader import IconLoader
from ..utils.metadata import get_app_display_name, get_organization_name, get_package_metadata
from ..viewmodels.operational_domain import OperationalDomainViewModel
from .constants import (
    ICON_SIZE_SMALL,
    MAIN_WINDOW_HEIGHT,
    MAIN_WINDOW_SPACING,
    MAIN_WINDOW_TOP_BAR_MARGIN,
    MAIN_WINDOW_WIDTH,
)
from .layout_visualization import LayoutVisualizationWidget
from .operational_domain import OperationalDomainView
from .settings import Settings
from .welcome import Welcome
from .widgets import StatusBarWidget

if TYPE_CHECKING:
    from mnt.ode.viewmodels import MainWindowViewModel

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Main application window (View)."""

    def __init__(self, view_model: MainWindowViewModel) -> None:
        """Create the window and bind it to its application ViewModel."""
        super().__init__()
        self._vm = view_model
        self._icon_loader = IconLoader()

        logger.debug("Initializing MainWindow UI...")
        self._init_ui()
        self._create_actions()
        self._create_menus()
        self._connect_signals_and_bind_vm()
        self.run_op_domain_action.setEnabled(self._vm.can_run_simulation)
        self.settings_widget.run_button.setEnabled(self._vm.can_run_simulation)
        logger.info("MainWindow initialized.")

    def _init_ui(self) -> None:
        """Sets up the main UI structure."""
        self.setWindowTitle("MNT Operational Domain Explorer")
        self.resize(MAIN_WINDOW_WIDTH, MAIN_WINDOW_HEIGHT)

        self.stacked_widget = QStackedWidget()
        self.setCentralWidget(self.stacked_widget)

        # --- View 1: Welcome Widget ---
        self.welcome_widget = Welcome(view_model=self._vm.welcome_vm)
        self.stacked_widget.addWidget(self.welcome_widget)

        # --- View 2: Main Analysis View (Splitter) ---
        self.main_analysis_container = QWidget()
        self.main_analysis_container.setObjectName("main_analysis_container")

        # --- Main vertical layout ---
        self.main_analysis_layout = QVBoxLayout(self.main_analysis_container)
        self.main_analysis_layout.setContentsMargins(0, 0, 0, 0)
        self.main_analysis_layout.setSpacing(MAIN_WINDOW_SPACING)

        # --- Top bar with back button only (minimal height) ---
        top_bar = QWidget()
        top_bar_layout = QHBoxLayout(top_bar)
        top_bar_layout.setContentsMargins(
            MAIN_WINDOW_TOP_BAR_MARGIN, MAIN_WINDOW_TOP_BAR_MARGIN, MAIN_WINDOW_TOP_BAR_MARGIN, 0
        )
        top_bar_layout.setSpacing(MAIN_WINDOW_SPACING)
        self.back_button = QPushButton()
        self.back_button.setIcon(self._icon_loader.load_back_arrow_icon())
        self.back_button.setFlat(True)
        self.back_button.setToolTip("Back to Welcome Screen")
        self.back_button.setFixedSize(ICON_SIZE_SMALL, ICON_SIZE_SMALL)
        self.back_button.clicked.connect(self._vm.go_to_welcome)
        top_bar_layout.addWidget(self.back_button, alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        top_bar_layout.addStretch(1)
        self.main_analysis_layout.addWidget(top_bar, 0)

        # --- Main splitter (layout visualization + settings) ---
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter_container = QWidget()
        splitter_layout = QHBoxLayout(splitter_container)
        splitter_layout.setContentsMargins(0, 0, 0, 0)
        splitter_layout.setSpacing(0)
        splitter_layout.addWidget(self.main_splitter)
        self.main_analysis_layout.addWidget(splitter_container, 1)

        # Left Pane: Layout Visualization
        self.layout_visualization_widget = LayoutVisualizationWidget(self._vm.preview_vm)
        self.main_splitter.addWidget(self.layout_visualization_widget)

        # Right Pane: Use a QStackedWidget to switch between settings and plot
        self.right_pane_stack = QStackedWidget()
        self.settings_widget = Settings(self._vm.settings_vm)
        self.right_pane_stack.addWidget(self.settings_widget)
        self.main_splitter.addWidget(self.right_pane_stack)

        self.main_splitter.setSizes([600, 500])
        self.main_splitter.setStretchFactor(0, 0)  # Layout viz expands
        self.main_splitter.setStretchFactor(1, 1)  # Settings panel fixed width

        self.stacked_widget.addWidget(self.main_analysis_container)

        # --- Status Bar ---
        self.status_bar = StatusBarWidget()
        self.setStatusBar(self.status_bar)
        self.status_bar.set_status_message(self._vm.status_message)
        self.status_bar.setVisible(False)  # Hide status bar initially on welcome screen

        self.stacked_widget.setCurrentWidget(self.welcome_widget)

        # --- Operational Domain Plot View ---
        self.operational_domain_plot_widget: OperationalDomainView | None = None

    def _create_actions(self) -> None:
        """Creates QActions for menus and toolbars."""
        self.open_action = QAction("&Open Layout...", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)

        self.exit_action = QAction("E&xit", self)
        self.exit_action.triggered.connect(self.close)
        self.exit_action.setShortcut(QKeySequence.StandardKey.Quit)

        self.run_op_domain_action = QAction("&Run Operational Domain", self)
        self.run_op_domain_action.setEnabled(False)  # Initially disabled

        self.help_action = QAction("&Documentation", self)
        self.help_action.triggered.connect(self._open_documentation)

        self.report_issue_action = QAction("&Report an Issue...", self)
        self.report_issue_action.triggered.connect(self._open_issue_report)

        self.email_support_action = QAction("&Email Support...", self)
        self.email_support_action.triggered.connect(self._open_email)

        self.about_action = QAction("&About...", self)
        self.about_action.triggered.connect(self._show_about_dialog)

    def _create_menus(self) -> None:
        """Creates the main menu bar."""
        self.menu_bar = QMenuBar(self)
        self.setMenuBar(self.menu_bar)

        file_menu = QMenu("&File", self.menu_bar)
        self.menu_bar.addMenu(file_menu)
        file_menu.addAction(self.open_action)
        file_menu.addSeparator()
        file_menu.addAction(self.exit_action)

        run_menu = QMenu("&Run", self.menu_bar)
        self.menu_bar.addMenu(run_menu)
        run_menu.addAction(self.run_op_domain_action)

        help_menu = QMenu("&Help", self.menu_bar)
        self.menu_bar.addMenu(help_menu)
        help_menu.addAction(self.help_action)
        help_menu.addSeparator()
        help_menu.addAction(self.report_issue_action)
        help_menu.addAction(self.email_support_action)
        help_menu.addSeparator()
        help_menu.addAction(self.about_action)

    def _connect_signals_and_bind_vm(self) -> None:
        """Connect UI signals to ViewModel commands and ViewModel signals to UI slots."""
        self.open_action.triggered.connect(self.welcome_widget.open_file_dialog)
        self.run_op_domain_action.triggered.connect(self._vm.request_operational_domain_simulation)
        self._vm.status_changed.connect(self._show_status)
        self._vm.can_run_simulation_changed.connect(self.run_op_domain_action.setEnabled)
        self._vm.can_run_simulation_changed.connect(self.settings_widget.run_button.setEnabled)
        self._vm.welcome_requested.connect(self._show_welcome)
        self._vm.settings_requested.connect(self._show_settings)
        self._vm.operational_domain_vm_ready.connect(self._show_domain)
        self._vm.welcome_vm.loading_state_changed.connect(self.open_action.setDisabled)

    @pyqtSlot()
    def _show_about_dialog(self) -> None:
        """Displays the About dialog."""
        # Get metadata from package
        metadata = get_package_metadata()

        # Use QApplication metadata (which was set from package metadata)
        app_name = QApplication.applicationName() or get_app_display_name()
        app_version = QApplication.applicationVersion() or metadata["version"]
        org_name = QApplication.organizationName() or get_organization_name()

        # Build authors section from metadata
        authors_html = ""
        if isinstance(metadata.get("authors"), list):
            for author in metadata["authors"]:
                if isinstance(author, dict):
                    name = author.get("name", "")
                    email = author.get("email", "")
                    authors_html += f"{name} ({email})<br>"

        # Build about text with all metadata
        about_text = (
            f"<h2>{app_name}</h2>"
            f"<p><b>Version:</b> {app_version}</p>"
            f"<p>{metadata.get('description', 'An explorer for SiDB operational domains.')}</p>"
            f"<p><b>Developed by:</b><br>{org_name}</p>"
        )

        if authors_html:
            about_text += f"<p><b>Authors:</b><br>{authors_html}</p>"

        # Add license information if available
        license_name = metadata.get("license", "")
        license_url = metadata.get("license_url", "")
        if license_name:
            if license_url:
                about_text += f'<p><b>License:</b> <a href="{license_url}">{license_name}</a></p>'
            else:
                about_text += f"<p><b>License:</b> {license_name}</p>"

        # Add repository link if available
        repo_url = metadata.get("repository", "")
        if repo_url:
            about_text += f'<p>For more information, visit the <a href="{repo_url}">GitHub repository</a>.</p>'

        QMessageBox.about(self, f"About {app_name}", about_text)

    @pyqtSlot(bool, int, str)
    def _show_status(self, busy: bool, progress: int, message: str) -> None:  # noqa: FBT001
        """Display the workflow's latest status and progress."""
        if not busy:
            self.status_bar.hide_progress(message)
        elif progress < 0:
            self.status_bar.show_indeterminate(message)
        else:
            self.status_bar.show_progress(progress, 100, message)

    def _remove_domain_view(self) -> None:
        if self.operational_domain_plot_widget is not None:
            self.right_pane_stack.removeWidget(self.operational_domain_plot_widget)
            self.operational_domain_plot_widget.deleteLater()
            self.operational_domain_plot_widget = None

    @pyqtSlot()
    def _show_welcome(self) -> None:
        """Display the file picker for a new layout."""
        self._remove_domain_view()
        self.stacked_widget.setCurrentWidget(self.welcome_widget)
        self.setWindowTitle("MNT Operational Domain Explorer")
        self.status_bar.setVisible(False)

    @pyqtSlot()
    def _show_settings(self) -> None:
        """Display settings for the prepared layout."""
        self._remove_domain_view()
        self.right_pane_stack.setCurrentWidget(self.settings_widget)
        self.stacked_widget.setCurrentWidget(self.main_analysis_container)
        self.setWindowTitle(f"{self._vm.current_file_name} - MNT Operational Domain Explorer")
        self.status_bar.setVisible(True)

    @pyqtSlot(OperationalDomainViewModel)
    def _show_domain(self, domain: OperationalDomainViewModel) -> None:
        """Bind a new result view before the simulation starts."""
        self._remove_domain_view()
        self.operational_domain_plot_widget = OperationalDomainView(domain, parent=self.right_pane_stack)
        self.right_pane_stack.addWidget(self.operational_domain_plot_widget)
        self.right_pane_stack.setCurrentWidget(self.operational_domain_plot_widget)

    @staticmethod
    @pyqtSlot()
    def _open_documentation() -> None:
        """Open the project's usage guide."""
        QDesktopServices.openUrl(QUrl("https://github.com/cda-tum/mnt-opdom-explorer#readme"))

    @staticmethod
    @pyqtSlot()
    def _open_email() -> None:
        """Opens the default email client."""
        logger.info("Opening email client.")
        QDesktopServices.openUrl(QUrl("mailto:marcel.walter@tum.de?cc=jan.drewniok@tum.de"))

    @staticmethod
    @pyqtSlot()
    def _open_issue_report() -> None:
        """Opens the issue tracker URL in the default browser."""
        logger.info("Opening issue tracker.")
        QDesktopServices.openUrl(QUrl("https://github.com/cda-tum/mnt-opdom-explorer/issues"))

    def keyPressEvent(self, event: QKeyEvent | None) -> None:  # noqa: N802
        """Handles key press events (e.g., Escape to close)."""
        if event is not None and event.key() == Qt.Key.Key_Escape:
            logger.info("Escape key pressed, closing application.")
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent | None) -> None:  # noqa: N802
        """Handles the window close event."""
        logger.info("Close event triggered.")
        self._vm.shutdown()
        super().closeEvent(event)
