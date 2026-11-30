"""Integration tests for native lattice input and charge previews."""

from __future__ import annotations

from pathlib import Path

import pytest
from matplotlib import rc_context

from mnt.ode.models import InputSignalEncoding, LayoutModel, LayoutVisualizationOptions
from mnt.ode.services import LayoutVisualizationError, LayoutVisualizationService
from mnt.pyfiction import charge_distribution_surface_111, sidb_111_lattice, sidb_charge_state, sidb_technology


def test_si111_input_and_charge_previews_share_pattern_labels() -> None:
    """The charge preview retains its input label and charge color when the preceding pattern is missing."""
    lattice = sidb_111_lattice((12, 8))
    lattice.assign_cell_type((3, 4), sidb_technology.cell_type.INPUT)
    lattice.assign_cell_type((5, 4), sidb_technology.cell_type.INPUT)
    lattice.assign_cell_type((9, 8), sidb_technology.cell_type.NORMAL)
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=lattice)
    charges = charge_distribution_surface_111(lattice)
    charges.assign_charge_state((9, 8), sidb_charge_state.POSITIVE)
    options = LayoutVisualizationOptions(
        show_grid_dots=False, negative_charge_color="#123456", positive_charge_color="#345678"
    )

    with rc_context({"svg.fonttype": "none"}):
        count, selected = LayoutVisualizationService.create_layout_preview(layout, InputSignalEncoding.PRESENCE, 1)
        missing, charged = LayoutVisualizationService.create_charge_distribution_svgs(
            lattice, [None, charges], options=options
        )

    assert count == 2
    assert selected is not None
    assert b">1</text>" in selected
    assert missing is None
    assert charged is not None
    assert b">1</text>" in charged
    assert b"#123456" in charged
    assert b"#345678" in charged


@pytest.mark.parametrize("index", [-1, 4])
def test_preview_rejects_out_of_range_input(gate_layout: LayoutModel, index: int) -> None:
    """Neither end of the range wraps around to a valid input pattern."""
    with pytest.raises(LayoutVisualizationError, match=rf"Input index {index} is outside the 4 available patterns"):
        LayoutVisualizationService.create_layout_preview(gate_layout, InputSignalEncoding.DISTANCE, index)
