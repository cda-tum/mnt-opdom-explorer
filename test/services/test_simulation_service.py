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
    SettingsToSymbols,
    SimulationEngine,
    SweepDimension,
)
from mnt.ode.services import SimulationService
from mnt.pyfiction.sidb import lattice, lattice_site, sidb_dot_tag, sidb_layout
from mnt.pyfiction.sidb.simulation import sidb_simulation_result
from mnt.pyfiction.sidb.simulation.engines import quickexact
from mnt.pyfiction.sidb.simulation.logic import (
    bdl_input_iterator,
    generate_bdl_input_pattern_layouts,
    input_bdl_configuration,
)

MODULE_PATH = "mnt.ode.services.simulation_service"


def test_native_si111_simulation_returns_all_four_input_patterns() -> None:
    """Each input selection on a Si(111) lattice produces a native Si(111) ground state."""
    surface = sidb_layout(lattice.si_111_1x1())
    for x, cell_type in (
        (3, sidb_dot_tag.INPUT),
        (13, sidb_dot_tag.INPUT),
        (23, sidb_dot_tag.OUTPUT),
    ):
        surface.assign_sidb(lattice_site(x, 4), cell_type)
        surface.assign_sidb(lattice_site(x + 2, 4), cell_type)
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=surface)
    result = SimulationService.run_simulation_at_point(layout, ApplicationSettingsModel(), {})
    assert len(result.results) == 4
    for pattern in result.results:
        assert isinstance(pattern, sidb_simulation_result)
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
    assert len(result.results) == 4
    for index, state in enumerate(result.results):
        iterator = bdl_input_iterator(
            gate_layout.sidb_layout,
            threshold_bdl_interdistance=1.5,
            input_bdl_config=SettingsToSymbols.BDL_ENCODING_MAP[encoding],
        )
        expected_sites = iterator[index].get_layout().sidbs()
        assert isinstance(state, sidb_simulation_result)
        groundstates = state.groundstates()
        assert groundstates
        assert all(distribution.sites() == expected_sites for distribution in groundstates)
    assert [call.args[0] for call in progress.call_args_list] == [25, 50, 75, 100]
    assert engine.call_args.kwargs == {
        "base": 3,
        "epsilon_r": 6.0,
        "lambda_tf": 3.5,
        "mu_minus": settings.physical_simulation.mu_minus,
    }
    assert result.operational_patterns == set(range(4))
    # Reference OR ground-state energies in eV for the selected screening length and permittivity.
    expected = (
        (0.362515459422, 0.441314480031, 0.441314480031, 0.548622111995)
        if encoding == InputSignalEncoding.DISTANCE
        else (0.179354894090, 0.344984432048, 0.344984432048, 0.548622111995)
    )
    assert [state.groundstates()[0].energy() for state in result.results if state] == pytest.approx(expected, abs=1e-10)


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
    state = sidb_simulation_result()
    failed_sites = generate_bdl_input_pattern_layouts(
        gate_layout.sidb_layout,
        threshold_bdl_interdistance=1.5,
        input_bdl_config=input_bdl_configuration.PERTURBER_ABSENCE_ENCODED,
    )[1].sidbs()

    def simulate(pattern: sidb_layout, **_physics: float) -> sidb_simulation_result:
        if pattern.sidbs() == failed_sites:
            msg = "native error"
            raise RuntimeError(msg)
        return state

    with (
        patch(f"{MODULE_PATH}.{symbol}", side_effect=simulate) as run,
        patch(f"{MODULE_PATH}.can_positive_charges_occur", return_value=True),
        patch(f"{MODULE_PATH}.operational_input_patterns") as operational,
        patch(f"{MODULE_PATH}.kink_induced_non_operational_input_patterns", return_value={2}) as kinks,
    ):
        result = SimulationService.run_simulation_at_point(gate_layout, settings, {})
    assert result.results == (state, None, state, state)
    assert result.kink_induced_patterns == {2}
    assert not result.operational_patterns
    operational.assert_not_called()
    assert kinks.call_args.kwargs["base"] == base
    assert kinks.call_args.kwargs["input_bdl_config"] == input_bdl_configuration.PERTURBER_ABSENCE_ENCODED
    assert run.call_args.kwargs["base"] == base
