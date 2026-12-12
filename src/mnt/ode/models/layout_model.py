"""A loaded layout and its original SQD file."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from mnt.pyfiction.sidb import sidb_layout


@dataclass(frozen=True, slots=True)
class LayoutModel:
    """Keep the original file name alongside the parsed lattice."""

    source_file_path: Path
    sidb_layout: sidb_layout
