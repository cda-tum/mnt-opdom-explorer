"""Data model for representing the loaded SiDB layout."""

from __future__ import annotations

from pathlib import Path  # noqa: TC003 - Needed for Pydantic Field type
from typing import TypeAlias

from pydantic import BaseModel, ConfigDict, Field

from mnt.pyfiction import (
    charge_distribution_surface_100,
    charge_distribution_surface_111,
    sidb_100_lattice,
    sidb_111_lattice,
)

SiDBLayoutType: TypeAlias = sidb_100_lattice | sidb_111_lattice
SiDBChargeLayoutType: TypeAlias = charge_distribution_surface_100 | charge_distribution_surface_111


class LayoutModel(BaseModel):
    """A loaded SQD file and its native Si(100) or Si(111) lattice."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    source_file_path: Path = Field(..., description="Path to the source SQD file")
    sidb_layout: SiDBLayoutType | None = Field(..., description="Layout object from mnt.pyfiction")
