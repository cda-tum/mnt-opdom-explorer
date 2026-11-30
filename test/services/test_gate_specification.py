"""Real SiDB layouts exercise the native simulation entry-point preconditions."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from mnt.ode.models import ApplicationSettingsModel, LayoutModel
from mnt.ode.services import OperationalDomainError, OperationalDomainService, SimulationError, SimulationService
from mnt.pyfiction import sidb_100_lattice, sidb_technology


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
