"""Exercise the native parameter mapping and dispatch of operational-domain searches."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from mnt.ode.models import (
    ApplicationSettingsModel,
    InputSignalEncoding,
    LayoutModel,
    OperationalCondition,
    OperationalDomainAlgorithm,
    OperationalDomainSettingsModel,
    SimulationEngine,
    SweepDimension,
    SweepDimensionModel,
)
from mnt.ode.services import OperationalDomainError, OperationalDomainService
from mnt.pyfiction import (
    critical_temperature_domain,
    input_bdl_configuration,
    operational_condition,
    operational_domain,
    sidb_simulation_engine,
    sweep_parameter,
)

MODULE_PATH = "mnt.ode.services.operational_domain_service"


@pytest.mark.parametrize("temperature", [False, True])
@pytest.mark.parametrize(
    ("algorithm", "suffix"),
    [
        (OperationalDomainAlgorithm.GRID_SEARCH, "grid_search"),
        (OperationalDomainAlgorithm.RANDOM_SAMPLING, "random_sampling"),
        (OperationalDomainAlgorithm.FLOOD_FILL, "flood_fill"),
        (OperationalDomainAlgorithm.CONTOUR_TRACING, "contour_tracing"),
    ],
)
def test_native_search(
    gate_layout: LayoutModel, algorithm: OperationalDomainAlgorithm, suffix: str, *, temperature: bool
) -> None:
    """Dispatch each ordinary and temperature search with its selected physics, axes and sample budget."""
    settings = ApplicationSettingsModel(
        operational_domain=OperationalDomainSettingsModel(
            algorithm=algorithm, random_samples=7, critical_temperature=temperature
        )
    )
    settings.physical_simulation.engine = SimulationEngine.QUICKSIM
    settings.operational_domain.operational_condition = OperationalCondition.REJECT_KINKS
    settings.gate_function.input_signal_encoding = InputSignalEncoding.PRESENCE
    settings.operational_domain.x_sweep = SweepDimensionModel.for_dimension(SweepDimension.MU_MINUS)
    settings.operational_domain.y_sweep = SweepDimensionModel.for_dimension(SweepDimension.EPSILON_R)
    domain = critical_temperature_domain() if temperature else operational_domain()
    prefix = "critical_temperature_domain" if temperature else "operational_domain"
    with patch(f"{MODULE_PATH}.{prefix}_{suffix}", return_value=domain) as search:
        result = OperationalDomainService.calculate_operational_domain(gate_layout, settings)
    layout, truth_tables, *samples, params, _stats = search.call_args.args
    assert result.op_domain is domain
    assert layout is gate_layout.sidb_layout
    assert len(truth_tables) == 1
    assert truth_tables[0].num_vars() == 2
    assert samples == ([] if algorithm == OperationalDomainAlgorithm.GRID_SEARCH else [7])
    assert params.operational_params.sim_engine == sidb_simulation_engine.QUICKSIM
    assert params.operational_params.op_condition == operational_condition.REJECT_KINKS
    assert (
        params.operational_params.input_bdl_iterator_params.input_bdl_config
        == input_bdl_configuration.PERTURBER_ABSENCE_ENCODED
    )
    physics = params.operational_params.simulation_parameters
    assert (physics.base, physics.epsilon_r, physics.lambda_tf, physics.mu_minus) == (
        2,
        settings.physical_simulation.epsilon_r,
        settings.physical_simulation.lambda_tf,
        settings.physical_simulation.mu_minus,
    )
    assert [axis.dimension for axis in params.sweep_dimensions] == [sweep_parameter.MU_MINUS, sweep_parameter.EPSILON_R]
    for axis, sweep in zip(
        params.sweep_dimensions, (settings.operational_domain.x_sweep, settings.operational_domain.y_sweep), strict=True
    ):
        bounds = sweep.parameter_range
        assert (axis.min, axis.max, axis.step) == pytest.approx((bounds.min_val, bounds.max_val, bounds.step_size))


def test_invalid_search_configuration(gate_layout: LayoutModel) -> None:
    """Catch invalid mutable settings before handing them to pyfiction."""
    settings = ApplicationSettingsModel()
    config = settings.operational_domain
    config.z_sweep = SweepDimensionModel.for_dimension(SweepDimension.MU_MINUS)
    config.algorithm = OperationalDomainAlgorithm.CONTOUR_TRACING
    with pytest.raises(OperationalDomainError, match="Contour Tracing algorithm is not compatible with 3D sweeps"):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)
    settings.operational_domain = config.model_copy(update={"algorithm": "Other"})
    with pytest.raises(OperationalDomainError, match="Unknown operational domain algorithm: Other"):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)
    for axis in (config.x_sweep, config.y_sweep, config.z_sweep):
        axis.dimension = SweepDimension.NONE
    with pytest.raises(OperationalDomainError, match="Invalid number of sweep dimensions: 0"):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)


def test_search_errors(gate_layout: LayoutModel) -> None:
    """Report a missing layout or native search failure to the caller."""
    settings = ApplicationSettingsModel()
    with (
        patch(f"{MODULE_PATH}.operational_domain_grid_search", side_effect=RuntimeError("Native search failed")),
        pytest.raises(OperationalDomainError, match="Operational domain calculation failed: Native search failed"),
    ):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)
    empty = LayoutModel(source_file_path=Path("missing.sqd"), sidb_layout=None)
    with pytest.raises(OperationalDomainError, match="Layout object is missing"):
        OperationalDomainService.calculate_operational_domain(empty, settings)
