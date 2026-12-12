"""Exercise the native parameter mapping and dispatch of operational-domain searches."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from mnt.ode.models import (
    ApplicationSettingsModel,
    BooleanFunction,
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
from mnt.pyfiction.sidb.simulation import parameter_point, sidb_simulation_engine, sweep_parameter
from mnt.pyfiction.sidb.simulation.logic import (
    critical_temperature_domain,
    input_bdl_configuration,
    operational_condition,
    operational_domain,
    operational_status,
)

MODULE_PATH = "mnt.pyfiction.sidb.simulation.logic"


@pytest.mark.parametrize("temperature", [False, True])
@pytest.mark.parametrize(
    ("algorithm", "suffix"),
    [
        (OperationalDomainAlgorithm.GRID_SEARCH, "grid_search"),
        (OperationalDomainAlgorithm.RANDOM_SAMPLING, "random_sampling"),
        (OperationalDomainAlgorithm.ADAPTIVE_SAMPLING, "adaptive_sampling"),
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
            algorithm=algorithm,
            random_samples=7,
            seed=0,
            critical_temperature=temperature,
            confidence_level=0.96,
            max_temperature=19.5,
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
    layout, truth_tables, *samples = search.call_args.args
    params = search.call_args.kwargs
    assert result is domain
    assert layout is gate_layout.sidb_layout
    assert len(truth_tables) == 1
    assert truth_tables[0].num_vars() == 2
    assert samples == ([] if algorithm == OperationalDomainAlgorithm.GRID_SEARCH else [7])
    if algorithm == OperationalDomainAlgorithm.GRID_SEARCH:
        assert "seed" not in params
    else:
        assert params["seed"] == 0
    if temperature:
        assert params["confidence_level"] == pytest.approx(0.96)
        assert params["max_temperature"] == pytest.approx(19.5)
    else:
        assert "confidence_level" not in params
        assert "max_temperature" not in params
    assert params["sim_engine"] == sidb_simulation_engine.QUICKSIM
    assert params["op_condition"] == operational_condition.REJECT_KINKS
    assert params["input_bdl_config"] == input_bdl_configuration.PERTURBER_ABSENCE_ENCODED
    assert params["base"] == 2
    assert params["epsilon_r"] == settings.physical_simulation.epsilon_r
    assert params["mu_minus"] == settings.physical_simulation.mu_minus
    assert params["lambda_tf"] == settings.physical_simulation.lambda_tf
    assert [axis.dimension for axis in params["sweep_dimensions"]] == [
        sweep_parameter.MU_MINUS,
        sweep_parameter.EPSILON_R,
    ]
    for axis, sweep in zip(
        params["sweep_dimensions"],
        (settings.operational_domain.x_sweep, settings.operational_domain.y_sweep),
        strict=True,
    ):
        bounds = sweep.parameter_range
        assert (axis.min, axis.max, axis.step) == pytest.approx((bounds.min_val, bounds.max_val, bounds.step_size))


@pytest.mark.parametrize("algorithm", list(OperationalDomainAlgorithm))
@pytest.mark.parametrize("temperature", [False, True])
def test_or_gate_domain(gate_layout: LayoutModel, algorithm: OperationalDomainAlgorithm, *, temperature: bool) -> None:
    """Exercise all eight native entry points inside the OR gate's operational region."""
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    config = settings.operational_domain
    config.algorithm = algorithm
    config.critical_temperature = temperature
    config.random_samples = 1
    config.x_sweep.parameter_range.min_val = 5.9
    config.x_sweep.parameter_range.max_val = 6.1
    config.y_sweep.parameter_range.min_val = 3.4
    config.y_sweep.parameter_range.max_val = 3.6

    domain = OperationalDomainService.calculate_operational_domain(gate_layout, settings)
    grid = {parameter_point([x, y]) for x in (5.9, 6.0, 6.1) for y in (3.4, 3.5, 3.6)}
    assert 0 < len(domain) <= len(grid)
    assert set(domain.keys()) <= grid
    if algorithm == OperationalDomainAlgorithm.GRID_SEARCH:
        assert len(domain) == len(grid)
    elif algorithm == OperationalDomainAlgorithm.RANDOM_SAMPLING:
        assert len(domain) == 1
    if temperature:
        assert isinstance(domain, critical_temperature_domain)
        assert all(status == operational_status.OPERATIONAL and kelvin > 0 for _, (status, kelvin) in domain.items())
    else:
        assert isinstance(domain, operational_domain)
        assert all(status == operational_status.OPERATIONAL for _, status in domain.items())


def test_invalid_search_configuration(gate_layout: LayoutModel) -> None:
    """Catch invalid mutable settings before handing them to pyfiction."""
    settings = ApplicationSettingsModel()
    config = settings.operational_domain
    config.y_sweep.dimension = config.x_sweep.dimension
    with pytest.raises(OperationalDomainError, match="Each active sweep dimension must be unique"):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)


@pytest.mark.parametrize("temperature", [False, True])
@pytest.mark.parametrize(
    "algorithm", [OperationalDomainAlgorithm.ADAPTIVE_SAMPLING, OperationalDomainAlgorithm.CONTOUR_TRACING]
)
def test_seeded_3d_search(
    gate_layout: LayoutModel, algorithm: OperationalDomainAlgorithm, *, temperature: bool
) -> None:
    """Compare sparse, seeded searches with a complete reference cube, including temperature ceilings."""
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    config = settings.operational_domain
    config.z_sweep = SweepDimensionModel.for_dimension(SweepDimension.MU_MINUS)
    for axis, center in zip((config.x_sweep, config.y_sweep, config.z_sweep), (6.0, 3.5, -0.28), strict=True):
        bounds = axis.parameter_range
        bounds.min_val, bounds.max_val = center - bounds.step_size, center + bounds.step_size
    config.critical_temperature = temperature
    config.max_temperature = 3.25
    compute = OperationalDomainService.calculate_operational_domain
    reference = compute(gate_layout, settings)
    assert len(reference) == 27
    config.algorithm = algorithm
    config.seed = 2**64 - 1
    config.random_samples = 5
    domain = compute(gate_layout, settings)
    assert domain.items()
    assert dict(domain.items()) == dict(compute(gate_layout, settings).items())
    assert all(value == reference[point] for point, value in domain.items())
    if algorithm == OperationalDomainAlgorithm.ADAPTIVE_SAMPLING:
        assert len(domain) == 5
    if isinstance(domain, critical_temperature_domain):
        assert max(kelvin for _, kelvin in domain.values()) == pytest.approx(3.25)


def test_search_errors(gate_layout: LayoutModel) -> None:
    """Report a native search failure to the caller."""
    settings = ApplicationSettingsModel()
    with (
        patch(f"{MODULE_PATH}.operational_domain_grid_search", side_effect=RuntimeError("Native search failed")),
        pytest.raises(OperationalDomainError, match="Operational domain calculation failed: Native search failed"),
    ):
        OperationalDomainService.calculate_operational_domain(gate_layout, settings)
