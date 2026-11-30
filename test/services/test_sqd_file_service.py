"""Tests for the SQDFileService."""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from mnt.ode.models import LayoutModel
from mnt.ode.services import LayoutLoadError, SQDFileService
from mnt.pyfiction import sidb_100_lattice, sidb_111_lattice, sidb_technology, sqd_parsing_error, write_sqd_layout


@pytest.fixture
def mock_fiction_layout() -> Mock:
    """Provides a mock sidb_100_lattice object.

    Returns:
        A mock object simulating the behavior of sidb_100_lattice.
    """
    return Mock(spec=sidb_100_lattice)


@pytest.fixture
def service() -> SQDFileService:
    """Provides an instance of the SQDFileService.

    Returns:
        An instance of SQDFileService.
    """
    return SQDFileService()


@pytest.fixture
def dummy_path() -> Path:
    """Provides a dummy Path object.

    Returns:
        A Path object pointing to a fake SQD file.
    """
    return Path("/fake/path/layout.sqd")


# Use patch from unittest.mock to simulate file system and fiction calls
@patch("mnt.ode.services.sqd_file_service.read_sqd_layout_100")
@patch("pathlib.Path.is_file")
def test_load_layout_success(
    mock_is_file: Mock,
    mock_read_sqd: Mock,
    service: SQDFileService,
    dummy_path: Path,
    mock_fiction_layout: Mock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test successful layout loading."""
    # Arrange: Simulate file exists and reading is successful
    mock_is_file.return_value = True
    mock_read_sqd.return_value = mock_fiction_layout

    # Act
    caplog.set_level(logging.INFO)
    result = service.load_layout(dummy_path)

    # Assert
    assert isinstance(result, LayoutModel)
    assert result.source_file_path == dummy_path
    assert result.sidb_layout is mock_fiction_layout
    mock_is_file.assert_called_once_with()
    mock_read_sqd.assert_called_once_with(str(dummy_path))
    assert f"Attempting to load layout from: {dummy_path}" in caplog.text
    assert f"Successfully loaded layout from: {dummy_path}" in caplog.text


@patch("pathlib.Path.is_file")
def test_load_layout_file_not_found(
    mock_is_file: Mock, service: SQDFileService, dummy_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Test loading when the file does not exist and LayoutLoadError is raised."""
    # Arrange: Simulate file does not exist
    mock_is_file.return_value = False

    # Act & Assert
    caplog.set_level(logging.INFO)  # Set to INFO to capture the initial attempt log
    with pytest.raises(LayoutLoadError) as error:
        service.load_layout(dummy_path)
    assert str(error.value) == f"File not found: {dummy_path}"

    mock_is_file.assert_called_once_with()
    assert f"File not found: {dummy_path}" in caplog.text  # This is an ERROR message
    assert "Attempting to load layout" in caplog.text  # This is an INFO message


@patch("mnt.ode.services.sqd_file_service.read_sqd_layout_100")
@patch("pathlib.Path.is_file")
def test_load_layout_parsing_error(
    mock_is_file: Mock,
    mock_read_sqd: Mock,
    service: SQDFileService,
    dummy_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test loading when pyfiction raises sqd_parsing_error and LayoutLoadError is raised."""
    # Arrange: Simulate file exists but parsing fails with specific error
    mock_is_file.return_value = True
    parse_error_msg = "Invalid SQD format details"
    mock_read_sqd.side_effect = sqd_parsing_error(parse_error_msg)

    # Act & Assert
    caplog.set_level(logging.INFO)  # Set to INFO to capture the initial attempt log
    expected_error_msg = f"Failed to parse SQD file {dummy_path}: {parse_error_msg}"
    with pytest.raises(LayoutLoadError) as error:
        service.load_layout(dummy_path)
    assert str(error.value) == expected_error_msg

    mock_is_file.assert_called_once_with()
    mock_read_sqd.assert_called_once_with(str(dummy_path))
    assert expected_error_msg in caplog.text  # This is a WARNING message
    assert "Attempting to load layout" in caplog.text  # This is an INFO message


@patch("mnt.ode.services.sqd_file_service.read_sqd_layout_100")
@patch("pathlib.Path.is_file")
def test_load_layout_unexpected_error(
    mock_is_file: Mock,
    mock_read_sqd: Mock,
    service: SQDFileService,
    dummy_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test loading when an unexpected Exception occurs and LayoutLoadError is raised."""
    # Arrange: Simulate file exists but reading fails with a generic error
    mock_is_file.return_value = True
    runtime_error_msg = "Something else went wrong"
    mock_read_sqd.side_effect = RuntimeError(runtime_error_msg)

    # Act & Assert
    caplog.set_level(logging.INFO)  # Set to INFO to capture the initial attempt log
    expected_error_msg = f"An unexpected error occurred while loading layout from {dummy_path}: {runtime_error_msg}"
    with pytest.raises(LayoutLoadError) as error:
        service.load_layout(dummy_path)
    assert str(error.value) == expected_error_msg

    mock_is_file.assert_called_once_with()
    mock_read_sqd.assert_called_once_with(str(dummy_path))
    # The logger.exception call includes the error message and traceback
    assert f"An unexpected error occurred while loading layout from {dummy_path}" in caplog.text
    assert runtime_error_msg in caplog.text
    assert "Attempting to load layout" in caplog.text  # This is an INFO message


@pytest.mark.parametrize("lattice_type", [sidb_100_lattice, sidb_111_lattice])
def test_native_orientation(tmp_path: Path, lattice_type: type[sidb_100_lattice | sidb_111_lattice]) -> None:
    """The loader preserves the declared orientation and cell coordinates."""
    path = tmp_path / "layout.sqd"
    lattice = lattice_type()
    lattice.assign_cell_type((3, 4), sidb_technology.cell_type.NORMAL)
    write_sqd_layout(lattice, str(path))
    result = SQDFileService.load_layout(path)
    assert result.sidb_layout is not None
    assert isinstance(result.sidb_layout, lattice_type)
    assert result.sidb_layout.get_cell_type((3, 4)) == sidb_technology.cell_type.NORMAL


@pytest.mark.parametrize("lattice_type", [sidb_100_lattice, sidb_111_lattice])
def test_malformed_cell_reports_native_cause(
    tmp_path: Path, lattice_type: type[sidb_100_lattice | sidb_111_lattice]
) -> None:
    """An invalid SiDB coordinate reports its parse error in either lattice."""
    path = tmp_path / "layout.sqd"
    lattice = lattice_type()
    lattice.assign_cell_type((0, 0), sidb_technology.cell_type.NORMAL)
    write_sqd_layout(lattice, str(path))
    path.write_text(path.read_text(encoding="utf-8").replace("<latcoord n=", "<latcoord invalid="), encoding="utf-8")
    with pytest.raises(LayoutLoadError, match="no attribute 'n', 'm' or 'l'") as error:
        SQDFileService.load_layout(path)
    assert isinstance(error.value.__cause__, sqd_parsing_error)
