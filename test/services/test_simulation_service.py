"""Tests for the SimulationService."""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import ANY, MagicMock, Mock, patch

import pytest

from mnt.ode.models import (
    ApplicationSettingsModel,
    InputSignalEncoding,
    LayoutModel,
    OperationalCondition,
    SimulationEngine,
    SimulationSweepPointType,
    SinglePointResult,
    SweepDimension,
)
from mnt.ode.services import SimulationError, SimulationService
from mnt.pyfiction import (
    input_bdl_configuration,
    operational_status,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_simulation_result_100,
    sidb_simulation_result_111,
    sidb_technology,
)

# Path to the module being tested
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


# --- Fixtures ---
@pytest.fixture
def default_settings() -> ApplicationSettingsModel:
    """Provides a default ApplicationSettingsModel.

    Returns:
        A default ApplicationSettingsModel instance.
    """
    return ApplicationSettingsModel()


@pytest.fixture
def quicksim_settings(default_settings: ApplicationSettingsModel) -> ApplicationSettingsModel:
    """Provides settings configured for QuickSim.

    Args:
        default_settings: The default settings fixture.

    Returns:
        An ApplicationSettingsModel instance configured for QuickSim.
    """
    settings = default_settings.model_copy(deep=True)
    settings.physical_simulation.engine = SimulationEngine.QUICKSIM
    return settings


@pytest.fixture
def exgs_settings(default_settings: ApplicationSettingsModel) -> ApplicationSettingsModel:
    """Provides settings configured for ExGS.

    Args:
        default_settings: The default settings fixture.

    Returns:
        An ApplicationSettingsModel instance configured for ExGS.
    """
    settings = default_settings.model_copy(deep=True)
    settings.physical_simulation.engine = SimulationEngine.EXGS
    return settings


@pytest.fixture
def presence_encoding_settings(default_settings: ApplicationSettingsModel) -> ApplicationSettingsModel:
    """Provides settings configured for Presence Encoding.

    Args:
        default_settings: The default settings fixture.

    Returns:
        An ApplicationSettingsModel instance configured for Presence Encoding.
    """
    settings = default_settings.model_copy(deep=True)
    settings.gate_function.input_signal_encoding = InputSignalEncoding.PRESENCE
    return settings


@pytest.fixture
def parameter_point() -> SimulationSweepPointType:
    """Provides a sample parameter point.

    Returns:
        A dictionary representing a simulation parameter point.
    """
    return {SweepDimension.EPSILON_R: 4.0, SweepDimension.LAMBDA_TF: 6.0}


@pytest.fixture
def service() -> SimulationService:
    """Provides an instance of the SimulationService.

    Returns:
        An instance of SimulationService.
    """
    return SimulationService()


# --- Mocks Setup ---
mock_sim_result_pattern_0 = MagicMock(spec=sidb_simulation_result_100, name="sim_result_0")
mock_sim_result_pattern_1 = MagicMock(spec=sidb_simulation_result_100, name="sim_result_1")


def mock_pattern_results(iterator_cls: Mock, engine: Mock, *, input_pairs: int) -> tuple[list[Mock], list[Mock]]:
    """Make each input pattern resolve to its own layout and simulation result.

    Returns:
        Layouts and expected results indexed by input pattern.
    """
    count = 2**input_pairs
    layouts = [Mock(name=f"layout_{i}") for i in range(count)]
    results = [Mock(spec=sidb_simulation_result_100, name=f"result_{i}") for i in range(count)]
    selections = [Mock(get_layout=Mock(return_value=layout)) for layout in layouts]
    iterator = iterator_cls.return_value
    iterator.num_input_pairs.return_value = input_pairs
    iterator.__getitem__.side_effect = selections.__getitem__
    by_layout = dict(zip(layouts, results, strict=True))
    engine.side_effect = lambda layout, _params: by_layout[layout]
    return layouts, results


# --- Test Cases ---
def test_missing_point_layout(default_settings: ApplicationSettingsModel) -> None:
    """A missing layout is diagnosed before starting any input simulation."""
    layout = LayoutModel(source_file_path=Path("gate.sqd"), sidb_layout=None)
    with pytest.raises(SimulationError, match="Layout object is missing"):
        SimulationService.run_simulation_at_point(layout, default_settings, {})


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.sidb_simulation_parameters")
@patch(f"{MODULE_PATH}.quickexact_params")
@patch(f"{MODULE_PATH}.quickexact")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
def test_run_simulation_quickexact_success(
    mock_bdl_iterator_cls: MagicMock,
    mock_can_pos_charge: MagicMock,
    mock_quickexact_func: MagicMock,
    mock_qe_params_cls: MagicMock,
    mock_sim_params_cls: MagicMock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: MagicMock,
    service: SimulationService,
    gate_layout: LayoutModel,
    default_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test the successful simulation using the QuickExact engine."""
    # Arrange mocks
    mock_op_patterns.return_value = set()
    mock_sim_params_instance = mock_sim_params_cls.return_value
    mock_qe_params_instance = mock_qe_params_cls.return_value
    (mock_layout_0, mock_layout_1), expected = mock_pattern_results(
        mock_bdl_iterator_cls, mock_quickexact_func, input_pairs=1
    )
    mock_can_pos_charge.return_value = False
    progress_calls = []

    def progress_callback(p: int, _: str) -> None:
        progress_calls.append(p)

    # Act
    caplog.set_level(logging.DEBUG)  # Set the log level to DEBUG to capture all logs
    default_settings.operational_domain.operational_condition = OperationalCondition.REJECT_KINKS
    with patch(f"{MODULE_PATH}.kink_induced_non_operational_input_patterns", return_value={1}) as kink_patterns:
        result = service.run_simulation_at_point(gate_layout, default_settings, parameter_point, progress_callback)
    kink_patterns.assert_called_once_with(*mock_op_patterns.call_args.args)
    assert result.kink_induced_patterns == {1}

    # Assert results
    assert isinstance(result, SinglePointResult)
    assert result.parameter_point == parameter_point
    assert result.positive_charges_occurred is False
    assert result.error_message is None
    assert len(result.results) == 2
    assert result.results[0] is expected[0]
    assert result.results[1] is expected[1]

    # Assert mocks called
    mock_can_pos_charge.assert_called_once_with(gate_layout.sidb_layout, mock_sim_params_instance)
    assert mock_quickexact_func.call_count == 2
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_called_once()
    assert mock_qe_params_instance.simulation_parameters.base == 3
    assert mock_op_patterns.call_args.args[2].simulation_parameters.base == 3

    # Use the separate mock layout variables in the assertions
    mock_quickexact_func.assert_any_call(mock_layout_0, mock_qe_params_instance)
    mock_quickexact_func.assert_any_call(mock_layout_1, mock_qe_params_instance)

    # Assert progress callback
    assert progress_calls == [50, 100]

    # Assert logging
    assert "Starting simulation" in caplog.text
    assert "BDL iterator created" in caplog.text
    assert "Using QuickExact engine" in caplog.text
    assert "Finished all simulations" in caplog.text
    assert "Positive charges may occur" not in caplog.text


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.sidb_simulation_parameters")
@patch(f"{MODULE_PATH}.exhaustive_ground_state_simulation")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
def test_run_simulation_exgs_success(
    mock_bdl_iterator_cls: MagicMock,
    mock_can_pos_charge: Mock,
    mock_exgs_func: Mock,
    mock_sim_params_cls: Mock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    exgs_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
) -> None:
    """Test the successful simulation using the ExGS engine."""
    # Arrange mocks
    mock_op_patterns.return_value = set()
    mock_sim_params_instance = mock_sim_params_cls.return_value
    (mock_layout_0, mock_layout_1), expected = mock_pattern_results(
        mock_bdl_iterator_cls, mock_exgs_func, input_pairs=1
    )
    mock_can_pos_charge.return_value = False

    # Act
    result = service.run_simulation_at_point(gate_layout, exgs_settings, parameter_point)

    # Assert results
    assert isinstance(result, SinglePointResult)
    assert result.results[0] is expected[0]
    assert result.results[1] is expected[1]

    # Assert mocks called
    assert mock_exgs_func.call_count == 2
    mock_exgs_func.assert_any_call(mock_layout_0, mock_sim_params_instance)
    mock_exgs_func.assert_any_call(mock_layout_1, mock_sim_params_instance)
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_called_once()
    assert mock_sim_params_instance.base == 3
    assert mock_op_patterns.call_args.args[2].simulation_parameters.base == 3


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.quicksim_params")
@patch(f"{MODULE_PATH}.quicksim")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
def test_run_simulation_quicksim_success(
    mock_bdl_iterator_cls: MagicMock,
    mock_can_pos_charge: Mock,
    mock_quicksim_func: Mock,
    mock_qs_params_cls: Mock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    quicksim_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
) -> None:
    """Test the successful simulation using the QuickSim engine."""
    # Arrange mocks
    mock_op_patterns.return_value = set()
    mock_qs_params_instance = mock_qs_params_cls.return_value
    (mock_layout_0, mock_layout_1), expected = mock_pattern_results(
        mock_bdl_iterator_cls, mock_quicksim_func, input_pairs=1
    )
    mock_can_pos_charge.return_value = False

    # Act
    result = service.run_simulation_at_point(gate_layout, quicksim_settings, parameter_point)

    # Assert results
    assert isinstance(result, SinglePointResult)
    assert result.results[0] is expected[0]
    assert result.results[1] is expected[1]

    # Assert mocks called
    assert mock_quicksim_func.call_count == 2
    mock_quicksim_func.assert_any_call(mock_layout_0, mock_qs_params_instance)
    mock_quicksim_func.assert_any_call(mock_layout_1, mock_qs_params_instance)
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_called_once()
    assert mock_qs_params_instance.simulation_parameters.base == 2
    assert mock_op_patterns.call_args.args[2].simulation_parameters.base == 2


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.quickexact_params")
@patch(f"{MODULE_PATH}.quickexact")
@patch(f"{MODULE_PATH}.bdl_input_iterator_params")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
def test_run_simulation_presence_encoding(
    mock_can_pos_charge: Mock,
    mock_bdl_iterator_cls: Mock,
    mock_bdl_params_cls: Mock,
    mock_quickexact_func: Mock,
    mock_qe_params_cls: Mock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    presence_encoding_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
) -> None:
    """Test simulation uses the correct BDL config for Presence Encoding."""
    # Arrange mocks
    mock_op_patterns.return_value = set()
    mock_can_pos_charge.return_value = False
    mock_qe_params_instance = mock_qe_params_cls.return_value

    mock_bdl_params_instance = mock_bdl_params_cls.return_value
    mock_layouts, mock_sim_results = mock_pattern_results(mock_bdl_iterator_cls, mock_quickexact_func, input_pairs=2)
    num_patterns = len(mock_layouts)

    # Act
    result = service.run_simulation_at_point(gate_layout, presence_encoding_settings, parameter_point)

    # Assert: Check the attribute on the *instance* that was created
    assert mock_bdl_params_instance.input_bdl_config == input_bdl_configuration.PERTURBER_ABSENCE_ENCODED
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_called_once()

    # Assert simulation function calls
    assert mock_quickexact_func.call_count == num_patterns
    for i in range(num_patterns):
        mock_quickexact_func.assert_any_call(mock_layouts[i], mock_qe_params_instance)

    # Assert results structure
    assert isinstance(result, SinglePointResult)
    assert len(result.results) == num_patterns
    for i in range(num_patterns):
        assert result.results[i] is mock_sim_results[i]


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
def test_run_simulation_positive_charges_warning(
    mock_bdl_iterator_cls: Mock,
    mock_can_pos_charge: Mock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    default_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test warning log when positive charges can occur."""
    # Arrange mocks
    mock_op_patterns.return_value = {0}
    mock_bdl_iterator_main_instance = mock_bdl_iterator_cls.return_value
    mock_bdl_iterator_main_instance.num_input_pairs.return_value = 0
    mock_can_pos_charge.return_value = True

    # Act
    caplog.set_level(logging.WARNING)
    result = service.run_simulation_at_point(gate_layout, default_settings, parameter_point)

    # Assert results
    assert isinstance(result, SinglePointResult)
    assert result.positive_charges_occurred is True
    assert result.operational_patterns == {0: operational_status.NON_OPERATIONAL}

    # Assert logging
    assert "Positive charges may occur" in caplog.text
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_not_called()


@patch(f"{MODULE_PATH}.operational_input_patterns")
@patch(f"{MODULE_PATH}.is_operational_params")
@patch(f"{MODULE_PATH}.quickexact")
@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
def test_run_simulation_pattern_error(
    mock_bdl_iterator_cls: MagicMock,
    mock_can_pos_charge: Mock,
    mock_quickexact_func: Mock,
    mock_is_op_params_cls: MagicMock,
    mock_op_patterns: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    default_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test handling of simulation error for a single input pattern."""
    # Arrange mocks
    mock_op_patterns.return_value = set()
    mock_bdl_iterator_main_instance = mock_bdl_iterator_cls.return_value
    mock_bdl_iterator_main_instance.num_input_pairs.return_value = 2

    mock_layouts = [MagicMock(name=f"layout_pattern_{i}") for i in range(4)]
    mock_indexed_bdl_iterators = []
    for i, layout in enumerate(mock_layouts):
        mock_indexed_bdl_iterator = MagicMock(name=f"indexed_bdl_iterator_{i}")
        mock_indexed_bdl_iterator.get_layout.return_value = layout
        mock_indexed_bdl_iterators.append(mock_indexed_bdl_iterator)

    def get_indexed_bdl_iterator(pattern_idx: int) -> MagicMock:
        return mock_indexed_bdl_iterators[pattern_idx]

    mock_bdl_iterator_main_instance.__getitem__.side_effect = get_indexed_bdl_iterator
    mock_can_pos_charge.return_value = False
    sim_error = RuntimeError("Simulation failed!")

    def quickexact_side_effect(layout: MagicMock, _: object) -> MagicMock:
        if layout is mock_layouts[0]:
            return mock_sim_result_pattern_0
        if layout is mock_layouts[1]:
            raise sim_error
        if layout in {mock_layouts[2], mock_layouts[3]}:
            return mock_sim_result_pattern_1
        pytest.fail(f"Unexpected layout passed to quickexact: {layout!r}")

    mock_quickexact_func.side_effect = quickexact_side_effect
    progress_calls = []

    def progress_callback(p: int, _: str) -> None:
        progress_calls.append(p)

    # Act
    caplog.set_level(logging.ERROR)
    result = service.run_simulation_at_point(gate_layout, default_settings, parameter_point, progress_callback)

    # Assert results
    assert isinstance(result, SinglePointResult)
    assert result.error_message is None
    assert len(result.results) == 4
    assert result.results[0] is mock_sim_result_pattern_0
    assert result.results[1] is None
    assert result.results[2] is mock_sim_result_pattern_1
    assert result.results[3] is mock_sim_result_pattern_1
    assert progress_calls == [25, 50, 75, 100]
    assert mock_quickexact_func.call_count == 4
    for layout in mock_layouts:
        mock_quickexact_func.assert_any_call(layout, ANY)

    # Assert logging
    assert "Simulation failed for input pattern 1" in caplog.text
    assert "RuntimeError: Simulation failed!" in caplog.text
    mock_is_op_params_cls.assert_called_once()
    mock_op_patterns.assert_called_once()


@patch(f"{MODULE_PATH}.can_positive_charges_occur")
@patch(f"{MODULE_PATH}.bdl_input_iterator_100")
@patch(f"{MODULE_PATH}.isinstance")
def test_run_simulation_unsupported_layout_type(
    mock_isinstance: Mock,
    mock_bdl_iterator_cls: Mock,
    mock_can_pos_charge: Mock,
    service: SimulationService,
    gate_layout: LayoutModel,
    default_settings: ApplicationSettingsModel,
    parameter_point: SimulationSweepPointType,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Test handling of an unsupported layout type."""
    # Arrange mocks
    mock_can_pos_charge.return_value = False

    # Configure mock_isinstance to make the service think the layout type is unsupported
    original_isinstance_func = isinstance  # Save the original isinstance

    def custom_isinstance_side_effect(obj: object, class_or_tuple_or_type: type | tuple[type, ...]) -> bool:
        # Check if this isinstance call is for the layout object within the service's type check
        if obj is gate_layout.sidb_layout and (class_or_tuple_or_type in {sidb_100_lattice, sidb_111_lattice}):
            return False  # Force the type check to fail for our specific layout object
        # For all other isinstance calls, use the original behavior
        return original_isinstance_func(obj, class_or_tuple_or_type)

    mock_isinstance.side_effect = custom_isinstance_side_effect

    # Act
    caplog.set_level(logging.ERROR)
    with pytest.raises(SimulationError) as excinfo:
        service.run_simulation_at_point(gate_layout, default_settings, parameter_point)

    # Assert
    assert "Unsupported layout type for BDL iterator." in str(excinfo.value)
    mock_bdl_iterator_cls.assert_not_called()
    assert "Failed to create BDL iterator" not in caplog.text
