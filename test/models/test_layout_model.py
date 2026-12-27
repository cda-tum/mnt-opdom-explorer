"""Tests for the Pydantic layout model in src/mnt/ode/models/layout_model.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from mnt.ode.models import LayoutModel
from mnt.pyfiction.sidb import sidb_layout


@pytest.fixture
def default_layout() -> sidb_layout:
    """Pytest fixture to provide an empty sidb_layout object.

    Returns:
        A default-constructed sidb_layout instance.
    """
    # Create a default instance of the layout
    return sidb_layout()


@pytest.fixture
def valid_path() -> Path:
    """Pytest fixture for a valid Path object.

    Returns:
        A Path object pointing towards a dummy file name in the test directory.
    """
    return Path(__file__).parent / "dummy_layout.sqd"


def test_layout_model_valid(valid_path: Path, default_layout: sidb_layout) -> None:
    """Test successful instantiation with valid data."""
    model = LayoutModel(source_file_path=valid_path, sidb_layout=default_layout)
    assert model.source_file_path == valid_path
    assert model.sidb_layout is default_layout
    assert isinstance(model.sidb_layout, sidb_layout)


def test_layout_model_missing_path(default_layout: sidb_layout) -> None:
    """Test ValidationError when source_file_path is missing."""
    with pytest.raises(ValidationError, match=R"Field required"):
        LayoutModel.model_validate({"sidb_layout": default_layout})


def test_layout_model_missing_layout(valid_path: Path) -> None:
    """Test ValidationError when sidb_layout is missing."""
    with pytest.raises(ValidationError, match=R"Field required"):
        LayoutModel.model_validate({"source_file_path": valid_path})


def test_layout_model_invalid_path_type(default_layout: sidb_layout) -> None:
    """Test ValidationError when source_file_path has the wrong type."""
    with pytest.raises(ValidationError, match=R"Input is not a valid path"):
        LayoutModel.model_validate({"source_file_path": 123, "sidb_layout": default_layout})

    # Accept both 'pathlib.Path' and 'pathlib._local.Path' (Python 3.13 compatibility)
    path_regex = r"Input is not a valid path for <class 'pathlib(\._local)?\.Path'>"
    with pytest.raises(ValidationError, match=path_regex):
        LayoutModel.model_validate({"source_file_path": None, "sidb_layout": default_layout})


def test_layout_model_rejects_null_layout(valid_path: Path) -> None:
    """Reject missing native data before starting a preview or simulation."""
    with pytest.raises(ValidationError, match="sidb_layout"):
        LayoutModel.model_validate({"source_file_path": valid_path, "sidb_layout": None})
