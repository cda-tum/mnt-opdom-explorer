"""Provides standardized access to icons and logos for the application."""

from __future__ import annotations

import logging
from pathlib import Path

import qtawesome as qta
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtSvg import QSvgRenderer

from .palette_detection import is_dark_mode

logger = logging.getLogger(__name__)


class IconLoader:
    """Loads icons (via qtawesome) and logos (SVG files) for the application.

    Uses qtawesome with the Material Design Icons (MDI) font (mdi6).
    Automatically selects icon/logo colors based on detected light/dark mode.
    """

    _COLOR_LIGHT_MODE = QColor("#000000")  # Black for light mode
    _COLOR_DARK_MODE = QColor("#ffffff")  # White for dark mode

    def get_icon_color(self) -> QColor:
        """Returns the appropriate icon color based on the detected mode.

        Returns:
            The QColor to use for icons.
        """
        return self._COLOR_DARK_MODE if is_dark_mode() else self._COLOR_LIGHT_MODE

    def load_icon(self, icon_name: str, color: QColor | None = None, **kwargs: object) -> QIcon:
        """Loads an icon by its qtawesome name (mdi6 prefix assumed).

        Args:
            icon_name: The name of the MDI icon (e.g., 'cog', 'play').
            color: A QColor to override the default light/dark mode color.
            kwargs: Additional keyword arguments to pass to qtawesome.icon().

        Returns:
            The loaded QIcon.
        """
        final_color = color or self.get_icon_color()
        # Prepend mdi6 prefix if not already present
        qta_name = icon_name if icon_name.startswith("mdi6.") else f"mdi6.{icon_name}"
        try:
            icon: QIcon = qta.icon(qta_name, color=final_color, **kwargs)
        except Exception:
            logger.exception("Failed to load qtawesome icon: %s", qta_name)
            return QIcon()
        return icon

    @staticmethod
    def svg_to_icon(svg_path: Path) -> QIcon:
        """Load a scalable icon from a packaged SVG.

        Args:
            svg_path: Path to the SVG file.

        Returns:
            A QIcon generated from the SVG.

        Raises:
            FileNotFoundError: If the svg_path does not exist.
            RuntimeError: If the SVG rendering fails.
        """
        if not svg_path.is_file():
            msg = f"SVG file not found at {svg_path}"
            raise FileNotFoundError(msg)

        renderer = QSvgRenderer(str(svg_path))
        if not renderer.isValid():
            msg = f"Failed to load or render SVG: {svg_path}"
            raise RuntimeError(msg)

        return QIcon(str(svg_path))

    @staticmethod
    def _get_resource_path(*segments: str) -> Path:
        """Gets the path to a resource file within the package data.

        Args:
            segments: Path segments relative to the 'resources' directory.

        Returns:
            The resolved Path object for the resource.

        Raises:
            FileNotFoundError: If the resource cannot be located.
        """
        path = Path(__file__).resolve().parents[1].joinpath("resources", *segments)
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    @staticmethod
    def load_mnt_app_icon_path() -> Path:
        """Gets the path to the MNT application icon SVG.

        Returns:
            Path to the application icon SVG file.
        """
        return IconLoader._get_resource_path("icons", "mnt-app-icon.svg")

    def load_mnt_logo_path(self) -> Path:
        """Gets the path to the MNT logo SVG, selecting light/dark mode version.

        Returns:
            Path to the appropriate MNT logo SVG file.
        """
        logo_filename = f"nanotech-toolkit-{'dark' if is_dark_mode() else 'light'}-mode.svg"
        return IconLoader._get_resource_path("logos", "mnt", logo_filename)

    @staticmethod
    def load_tum_logo_path() -> Path:
        """Gets the path to the TUM logo SVG.

        Returns:
            Path to the TUM logo SVG file.
        """
        return IconLoader._get_resource_path("logos", "tum", "tum.svg")
