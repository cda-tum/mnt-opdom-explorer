"""Integration tests for native lattice input and charge previews."""

from __future__ import annotations

from pathlib import Path

import pytest

from mnt.ode.models import InputSignalEncoding, LayoutModel, LayoutVisualizationOptions
from mnt.ode.services import LayoutVisualizationError, LayoutVisualizationService
from mnt.pyfiction.sidb import charge_distribution, lattice, sidb_dot_tag, sidb_layout, site_at_row
from mnt.pyfiction.sidb.model import sidb_charge_state


def test_si111_input_and_charge_previews_share_pattern_labels() -> None:
    """The charge preview retains its input label and charge color when the preceding pattern is missing."""
    native = sidb_layout(lattice.si_111_1x1())
    native.assign_sidb(site_at_row(3, 4), sidb_dot_tag.INPUT)
    native.assign_sidb(site_at_row(5, 4), sidb_dot_tag.INPUT)
    native.assign_sidb(site_at_row(9, 8))
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=native)
    charges = charge_distribution(native, sidb_charge_state.NEGATIVE)
    charges.assign_charge_state(site_at_row(9, 8), sidb_charge_state.POSITIVE)
    options = LayoutVisualizationOptions(
        show_grid_dots=False, negative_charge_color="#123456", positive_charge_color="#345678"
    )

    count, selected = LayoutVisualizationService.create_layout_preview(layout, InputSignalEncoding.PRESENCE, 1)
    missing, charged = LayoutVisualizationService.create_charge_distribution_svgs(
        native, [None, charges], options=options
    )

    assert count == 2
    assert selected is not None
    assert b'aria-label="Input 1"' in selected
    assert missing is None
    assert charged is not None
    assert b'aria-label="Input 1"' in charged
    assert b"#123456" in charged
    assert b"#345678" in charged


@pytest.mark.parametrize("index", [-1, 4])
def test_preview_rejects_out_of_range_input(gate_layout: LayoutModel, index: int) -> None:
    """Neither end of the range wraps around to a valid input pattern."""
    with pytest.raises(LayoutVisualizationError, match=rf"Input index {index} is outside the 4 available patterns"):
        LayoutVisualizationService.create_layout_preview(gate_layout, InputSignalEncoding.DISTANCE, index)
