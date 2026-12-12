"""Main application entry point for the Operational Domain Explorer."""

from __future__ import annotations

import ctypes
import logging
import sys
from importlib.metadata import version
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from mnt.ode.container import ServiceContainer
from mnt.ode.utils.metadata import APP_DISPLAY_NAME, ORGANIZATION_DOMAIN, ORGANIZATION_NAME
from mnt.ode.views import MainWindow

if TYPE_CHECKING:
    from mnt.ode.utils import IconLoader

logger = logging.getLogger(__name__)


def set_platform_specifics(app: QApplication, icon_loader: IconLoader) -> None:
    """Set the application icon and window manager identity."""
    try:
        app.setWindowIcon(icon_loader.svg_to_icon(icon_loader.load_mnt_app_icon_path()))
    except (FileNotFoundError, RuntimeError):
        logger.exception("Failed to load the application icon.")

    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("cda-tum.mnt-ode.1.0")
        except OSError:
            logger.exception("Failed to set Windows AppUserModelID.")
    elif sys.platform == "linux":
        app.setDesktopFileName("mnt-opdom-explorer")


def run_app() -> int:
    """Initializes and runs the ODE application.

    Returns:
        The exit code of the application.
    """
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", stream=sys.stdout
    )
    # PyQtGraph reuses OpenGL shaders across successive result windows.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setApplicationVersion(version("mnt-ode"))
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setOrganizationDomain(ORGANIZATION_DOMAIN)

    container = ServiceContainer()
    set_platform_specifics(app, container.icon_loader)
    main_view_model = container.create_main_window_viewmodel()
    app.aboutToQuit.connect(main_view_model.shutdown)
    main_window = MainWindow(view_model=main_view_model)
    main_window.show()

    try:
        return int(app.exec())
    finally:
        container.thread_pool.clear()
        container.thread_pool.waitForDone()


if __name__ == "__main__":
    sys.exit(run_app())
