"""Real SiDB layouts exercise the native simulation entry-point preconditions."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from mnt.ode.models import ApplicationSettingsModel, BooleanFunction, LayoutModel, SweepDimension
from mnt.ode.services import OperationalDomainError, OperationalDomainService, SimulationError, SimulationService
from mnt.ode.services.gate_specification import input_wire_threshold
from mnt.pyfiction.sidb import lattice, lattice_site, sidb_dot_tag, sidb_layout


@pytest.mark.parametrize(
    ("inputs", "outputs", "message"), [(0, 1, "2 input"), (1, 1, "2 input"), (2, 0, "1 output"), (2, 2, "1 output")]
)
def test_invalid_gate_is_rejected_before_simulation(inputs: int, outputs: int, message: str) -> None:
    """Both services reject missing, extra or incompatible primary pairs before computation."""
    surface = sidb_layout()
    for i, kind in enumerate([sidb_dot_tag.INPUT] * inputs + [sidb_dot_tag.OUTPUT] * outputs):
        surface.assign_sidb(lattice_site(10 * i, 0), kind)
        surface.assign_sidb(lattice_site(10 * i + 3, 0), kind)
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=surface)
    settings = ApplicationSettingsModel()
    with (
        patch("mnt.ode.services.operational_domain_service.operational_domain_grid_search") as domain,
        patch("mnt.ode.services.simulation_service.can_positive_charges_occur") as point,
    ):
        with pytest.raises(OperationalDomainError, match=message):
            OperationalDomainService.calculate_operational_domain(layout, settings)
        with pytest.raises(SimulationError, match=message):
            SimulationService.run_simulation_at_point(layout, settings, {})
        domain.assert_not_called()
        point.assert_not_called()


@pytest.mark.parametrize("si111", [False, True])
@pytest.mark.parametrize("second_input", [7, 13])
def test_input_wire_spacing(second_input: int, *, si111: bool) -> None:
    """Preserve native spacing for separate inputs and diagnose inseparable inputs on either lattice."""
    surface = sidb_layout(lattice.si_111_1x1() if si111 else lattice.si_100_2x1())
    for x in (3, 5, second_input, second_input + 2):
        surface.assign_sidb(lattice_site(x, 4), sidb_dot_tag.INPUT)
    if second_input == 7:
        with pytest.raises(ValueError, match=r"2 input BDL pairs.*1 input wire"):
            input_wire_threshold(surface)
    else:
        assert input_wire_threshold(surface) == pytest.approx(2.0)


@pytest.mark.parametrize("reverse", [False, True])
def test_or_gate_input_wires(gate_layout: LayoutModel, *, reverse: bool) -> None:
    """The compact example has four operational input patterns regardless of SQD cell order."""
    original = gate_layout.sidb_layout
    surface = sidb_layout(original.get_lattice())
    cells = original.sidbs()
    for cell in reversed(cells) if reverse else cells:
        surface.assign_sidb(cell, original.get_dot_tag(cell))
    layout = LayoutModel(source_file_path=gate_layout.source_file_path, sidb_layout=surface)
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    assert input_wire_threshold(surface) == pytest.approx(1.5)
    point = {SweepDimension.EPSILON_R: 6.0, SweepDimension.LAMBDA_TF: 3.5}
    result = SimulationService.run_simulation_at_point(layout, settings, point)
    assert result.operational_patterns == set(range(4))
