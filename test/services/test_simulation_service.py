"""Tests for the SimulationService."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from mnt.ode.models import (
    ApplicationSettingsModel,
    BooleanFunction,
    InputSignalEncoding,
    LayoutModel,
    OperationalCondition,
    SimulationEngine,
    SweepDimension,
)
from mnt.ode.services import SimulationError, SimulationService
from mnt.ode.services.gate_specification import input_iterator_params
from mnt.pyfiction import (
    bdl_input_iterator_100,
    input_bdl_configuration,
    operational_status,
    quickexact,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_simulation_result_100,
    sidb_simulation_result_111,
    sidb_technology,
)

MODULE_PATH = "mnt.ode.services.simulation_service"


def test_native_si111_simulation_returns_all_four_input_patterns() -> None:
    """Each input selection on a Si(111) lattice produces a native Si(111) ground state."""
    lattice = sidb_111_lattice((30, 8))
    for x, cell_type in (
        (3, sidb_technology.cell_type.INPUT),
        (13, sidb_technology.cell_type.INPUT),
        (23, sidb_technology.cell_type.OUTPUT),
    ):
        lattice.assign_cell_type((x, 4), cell_type)
        lattice.assign_cell_type((x + 2, 4), cell_type)
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=lattice)
    result = SimulationService.run_simulation_at_point(layout, ApplicationSettingsModel(), {})
    assert set(result.results) == set(result.operational_patterns) == {0, 1, 2, 3}
    for pattern in result.results.values():
        assert isinstance(pattern, sidb_simulation_result_111)
        assert pattern.groundstates()


@pytest.mark.parametrize("encoding", list(InputSignalEncoding))
def test_ground_states_at_swept_point(gate_layout: LayoutModel, encoding: InputSignalEncoding) -> None:
    """Use each wire encoding and apply swept physics to the input-specific layouts."""
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    settings.gate_function.input_signal_encoding = encoding
    point = {SweepDimension.EPSILON_R: 6.0, SweepDimension.LAMBDA_TF: 3.5}
    progress = Mock()
    with patch(f"{MODULE_PATH}.quickexact", wraps=quickexact) as engine:
        result = SimulationService.run_simulation_at_point(gate_layout, settings, point, progress)
    assert result.parameter_point == point
    assert set(result.results) == set(result.operational_patterns) == {0, 1, 2, 3}
    original = gate_layout.sidb_layout
    assert isinstance(original, sidb_100_lattice)
    params = input_iterator_params(original, encoding)
    for index, state in result.results.items():
        expected = set(bdl_input_iterator_100(original, params)[index].get_layout().cells())
        assert isinstance(state, sidb_simulation_result_100)
        groundstates = state.groundstates()
        assert groundstates
        assert all(set(distribution.cells()) == expected for distribution in groundstates)
    assert [call.args[0] for call in progress.call_args_list] == [25, 50, 75, 100]
    physics = engine.call_args.args[1].simulation_parameters
    assert (physics.epsilon_r, physics.lambda_tf, physics.mu_minus) == (6.0, 3.5, settings.physical_simulation.mu_minus)
    if encoding == InputSignalEncoding.DISTANCE:
        assert set(result.operational_patterns.values()) == {operational_status.OPERATIONAL}


@pytest.mark.parametrize(
    ("engine", "symbol", "base"),
    [
        (SimulationEngine.EXGS, "exhaustive_ground_state_simulation", 3),
        (SimulationEngine.QUICKSIM, "quicksim", 2),
    ],
)
def test_partial_engine_failure(gate_layout: LayoutModel, engine: SimulationEngine, symbol: str, base: int) -> None:
    """Keep other inputs after a simulator failure and classify positive charges and kinks separately."""
    settings = ApplicationSettingsModel()
    settings.physical_simulation.engine = engine
    settings.operational_domain.operational_condition = OperationalCondition.REJECT_KINKS
    settings.gate_function.input_signal_encoding = InputSignalEncoding.PRESENCE
    state = sidb_simulation_result_100()
    with (
        patch(f"{MODULE_PATH}.{symbol}", side_effect=[state, RuntimeError("native error"), state, state]) as run,
        patch(f"{MODULE_PATH}.can_positive_charges_occur", return_value=True),
        patch(f"{MODULE_PATH}.operational_input_patterns") as operational,
        patch(f"{MODULE_PATH}.kink_induced_non_operational_input_patterns", return_value={2}) as kinks,
    ):
        result = SimulationService.run_simulation_at_point(gate_layout, settings, {})
    assert result.results == {0: state, 1: None, 2: state, 3: state}
    assert result.positive_charges_occurred
    assert result.kink_induced_patterns == {2}
    assert set(result.operational_patterns.values()) == {operational_status.NON_OPERATIONAL}
    operational.assert_not_called()
    params = kinks.call_args.args[2]
    assert params.simulation_parameters.base == base
    assert params.input_bdl_iterator_params.input_bdl_config == input_bdl_configuration.PERTURBER_ABSENCE_ENCODED
    engine_params = run.call_args.args[1]
    assert (engine_params.base if engine == SimulationEngine.EXGS else engine_params.simulation_parameters.base) == base


def test_missing_point_layout() -> None:
    """Diagnose missing layout data before calling a native engine."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
    with pytest.raises(SimulationError, match="Layout object is missing"):
        SimulationService.run_simulation_at_point(layout, ApplicationSettingsModel(), {})
