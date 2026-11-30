"""Real SiDB layouts exercise the native simulation entry-point preconditions."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from mnt.ode.models import ApplicationSettingsModel, BooleanFunction, InputSignalEncoding, LayoutModel, SweepDimension
from mnt.ode.services import OperationalDomainError, OperationalDomainService, SimulationError, SimulationService
from mnt.ode.services.gate_specification import input_iterator_params
from mnt.pyfiction import (
    bdl_input_iterator_params,
    operational_status,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_technology,
)


@pytest.mark.parametrize(
    ("inputs", "outputs", "message"), [(0, 1, "2 input"), (1, 1, "2 input"), (2, 0, "1 output"), (2, 2, "1 output")]
)
def test_invalid_gate_is_rejected_before_simulation(inputs: int, outputs: int, message: str) -> None:
    """Both services reject missing, extra or incompatible primary pairs before computation."""
    lattice = sidb_100_lattice()
    for i, kind in enumerate([sidb_technology.cell_type.INPUT] * inputs + [sidb_technology.cell_type.OUTPUT] * outputs):
        lattice.assign_cell_type((10 * i, 0), kind)
        lattice.assign_cell_type((10 * i + 3, 0), kind)
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=lattice)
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


@pytest.mark.parametrize("lattice_type", [sidb_100_lattice, sidb_111_lattice])
@pytest.mark.parametrize("second_input", [7, 13])
def test_input_wire_spacing(lattice_type: type, second_input: int) -> None:
    """Preserve native spacing for separate inputs and diagnose inseparable inputs on either lattice."""
    lattice = lattice_type()
    for x in (3, 5, second_input, second_input + 2):
        lattice.assign_cell_type((x, 4), sidb_technology.cell_type.INPUT)
    if second_input == 7:
        with pytest.raises(ValueError, match=r"2 input BDL pairs.*1 input wire"):
            input_iterator_params(lattice, InputSignalEncoding.DISTANCE)
    else:
        params = input_iterator_params(lattice, InputSignalEncoding.DISTANCE)
        default_spacing = bdl_input_iterator_params().bdl_wire_params.threshold_bdl_interdistance
        assert params.bdl_wire_params.threshold_bdl_interdistance == default_spacing


@pytest.mark.parametrize("reverse", [False, True])
def test_or_gate_input_wires(gate_layout: LayoutModel, *, reverse: bool) -> None:
    """The compact example has four operational input patterns regardless of SQD cell order."""
    original = gate_layout.sidb_layout
    assert isinstance(original, sidb_100_lattice)
    lattice = sidb_100_lattice()
    cells = list(original.cells())
    for cell in reversed(cells) if reverse else cells:
        lattice.assign_cell_type(cell, original.get_cell_type(cell))
    layout = LayoutModel(source_file_path=gate_layout.source_file_path, sidb_layout=lattice)
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    params = input_iterator_params(lattice, settings.gate_function.input_signal_encoding)
    assert params.bdl_wire_params.threshold_bdl_interdistance == pytest.approx(1.5)
    point = {SweepDimension.EPSILON_R: 6.0, SweepDimension.LAMBDA_TF: 3.5}
    result = SimulationService.run_simulation_at_point(layout, settings, point)
    assert result.operational_patterns == dict.fromkeys(range(4), operational_status.OPERATIONAL)
