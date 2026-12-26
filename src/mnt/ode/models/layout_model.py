"""Data model for representing the loaded SiDB layout."""

from __future__ import annotations

from pathlib import Path  # noqa: TC003 - Needed for Pydantic Field type

from pydantic import BaseModel, ConfigDict, Field

from mnt.pyfiction import sidb  # noqa: TC001 - Pydantic resolves the native type at runtime.


class LayoutModel(BaseModel):
    """A loaded SQD file and its native SiDB layout, including the lattice geometry."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    source_file_path: Path = Field(..., description="Path to the source SQD file")
    sidb_layout: sidb.sidb_layout = Field(..., description="Layout object from mnt.pyfiction")
