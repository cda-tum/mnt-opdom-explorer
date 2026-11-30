"""Service for loading SiDB layouts from SQD files."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from mnt.pyfiction import read_sqd_layout_100, read_sqd_layout_111, sqd_parsing_error

from ..models import LayoutModel

if TYPE_CHECKING:
    from pathlib import Path

    from ..models import SiDBLayoutType

logger = logging.getLogger(__name__)


class LayoutLoadError(Exception):
    """Custom exception for errors during layout loading."""


def _read_sqd_layout(path: str) -> SiDBLayoutType:
    # pyfiction defaults unnamed lattices to Si(100) and reports a mismatch for Si(111).
    try:
        return read_sqd_layout_100(path)
    except sqd_parsing_error as exc:
        if str(exc) != "Error parsing SQD file: mismatch in lattice orientations":
            raise
    return read_sqd_layout_111(path)


class SQDFileService:
    """Handles reading and parsing of SQD layout files."""

    @staticmethod
    def load_layout(file_path: Path) -> LayoutModel:
        """Loads an SiDB layout from the specified SQD file.

        Preserves the Si(100) or Si(111) lattice orientation declared in the file.

        Args:
            file_path: The path to the SQD file.

        Returns:
            A LayoutModel instance containing the loaded layout and source path.

        Raises:
            LayoutLoadError: If the file is not found, cannot be parsed, or any other error occurs.
        """
        logger.info("Attempting to load layout from: %s", file_path)
        if not file_path.is_file():
            msg = f"File not found: {file_path}"
            logger.error(msg)
            raise LayoutLoadError(msg)

        try:
            layout = _read_sqd_layout(str(file_path))
            logger.info("Successfully loaded layout from: %s", file_path)

            # Create and return the LayoutModel
            return LayoutModel(source_file_path=file_path, sidb_layout=layout)

        except sqd_parsing_error as e:
            msg = f"Failed to parse SQD file {file_path}: {e!s}"
            logger.warning(msg)
            raise LayoutLoadError(msg) from e
        except Exception as e:
            msg = f"An unexpected error occurred while loading layout from {file_path}: {e!s}"
            logger.exception(msg)
            raise LayoutLoadError(msg) from e
