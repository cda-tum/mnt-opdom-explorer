"""Read SiDB layouts and their lattice reconstruction from SQD files."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction.sidb.io import read_sqd_layout, sqd_parsing_error

from ..models import LayoutModel

if TYPE_CHECKING:
    from pathlib import Path


class LayoutLoadError(Exception):
    """An SQD file could not be opened or parsed."""


class SQDFileService:
    """Load a native SiDB layout for the desktop workflow."""

    @staticmethod
    def load_layout(file_path: Path) -> LayoutModel:
        """Read the reconstruction and tagged sites recorded in an SQD file.

        Returns:
            The parsed layout and its source file.

        Raises:
            LayoutLoadError: The file is missing, unreadable, or malformed.
        """
        if not file_path.is_file():
            msg = f"File not found: {file_path}"
            raise LayoutLoadError(msg)
        try:
            return LayoutModel(source_file_path=file_path, sidb_layout=read_sqd_layout(str(file_path)))
        except sqd_parsing_error as exc:
            msg = f"Failed to parse SQD file {file_path}: {exc}"
            raise LayoutLoadError(msg) from exc
        except (OSError, RuntimeError, ValueError) as exc:
            msg = f"Could not load SQD file {file_path}: {exc}"
            raise LayoutLoadError(msg) from exc
