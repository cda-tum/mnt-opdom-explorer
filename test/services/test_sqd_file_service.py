"""Round-trip both lattice reconstructions and surface native parsing errors."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from mnt.ode.services import LayoutLoadError, SQDFileService
from mnt.pyfiction.sidb import lattice, lattice_site, sidb_dot_tag, sidb_layout
from mnt.pyfiction.sidb.io import sqd_parsing_error, write_sqd_layout

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.mark.parametrize("make_surface", [lattice.si_100_2x1, lattice.si_111_1x1])
def test_native_orientation(tmp_path: Path, make_surface: Callable[[], lattice]) -> None:
    """Reading an SQD preserves its reconstruction and its tagged lattice sites."""
    path = tmp_path / "layout.sqd"
    surface = make_surface()
    layout = sidb_layout(surface)
    site = lattice_site(3, 4, 1)
    layout.assign_sidb(site, sidb_dot_tag.INPUT)
    write_sqd_layout(layout, str(path))
    result = SQDFileService.load_layout(path)
    assert result.source_file_path == path
    assert result.sidb_layout.get_lattice() == surface
    assert result.sidb_layout.get_dot_tag(site) == sidb_dot_tag.INPUT

    path.write_text(path.read_text(encoding="utf-8").replace("<latcoord n=", "<latcoord invalid="), encoding="utf-8")
    with pytest.raises(LayoutLoadError, match="Failed to parse SQD file") as error:
        SQDFileService.load_layout(path)
    assert isinstance(error.value.__cause__, sqd_parsing_error)


def test_missing_file(tmp_path: Path) -> None:
    """Report the name of the file that could not be opened."""
    with pytest.raises(LayoutLoadError, match=r"File not found: .*absent\.sqd"):
        SQDFileService.load_layout(tmp_path / "absent.sqd")
