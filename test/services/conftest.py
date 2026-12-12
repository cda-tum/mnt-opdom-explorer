"""Test layouts shared by simulation services."""

from __future__ import annotations

from pathlib import Path

import pytest

from mnt.ode.models import LayoutModel
from mnt.pyfiction.sidb.io import read_sqd_layout


@pytest.fixture
def gate_layout() -> LayoutModel:
    """Load the sample gate.

    Returns:
        A two-input, one-output SiDB layout.
    """
    path = Path(__file__).resolve().parents[1] / "resources" / "or_gate.sqd"
    return LayoutModel(source_file_path=path, sidb_layout=read_sqd_layout(str(path)))
