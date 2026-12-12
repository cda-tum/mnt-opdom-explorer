"""Exercise the Settings panel through its controls and simulation request."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from mnt.ode.models import (
    ApplicationSettingsModel,
    AxisScale,
    BooleanFunction,
    InputSignalEncoding,
    OperationalCondition,
    OperationalDomainAlgorithm,
    ParameterRangeModel,
    SimulationEngine,
    SweepDimension,
)
from mnt.ode.viewmodels.settings import SettingsViewModel
from mnt.ode.views.settings import Settings
from mnt.ode.views.widgets import RangeSelectorWidget

if TYPE_CHECKING:
    from pytestqt.qtbot import QtBot


@pytest.fixture
def panel(qtbot: QtBot) -> Settings:
    """Build a panel with a real view model and Qt bindings.

    Returns:
        The panel registered with the Qt test harness.
    """
    view = Settings(SettingsViewModel())
    qtbot.addWidget(view)
    return view


def test_run_uses_selected_settings(panel: Settings) -> None:
    """Clicking Run yields the same options the user selected, even after further edits."""
    snapshots: list[ApplicationSettingsModel] = []
    vm = panel._vm
    vm.run_simulation_requested.connect(lambda: snapshots.append(vm.current_settings))
    assert not panel.random_samples_spinbox.isEnabled()
    panel.algorithm_combo.setCurrentText(OperationalDomainAlgorithm.RANDOM_SAMPLING.value)
    assert panel.random_samples_spinbox.isEnabled()
    assert panel.random_samples_spinbox.value() == 1000
    panel.random_samples_spinbox.setValue(567)
    panel.boolean_function_combo.setCurrentText(BooleanFunction.XOR.value)
    panel.engine_combo.setCurrentText(SimulationEngine.EXGS.value)
    panel.presence_encoding_radio.click()
    panel.reject_kinks_radio.click()
    panel.mu_minus_spinbox.setValue(-0.45)
    panel._x_range_selector_widget.step_spinbox.setValue(0.2)
    assert not panel.critical_temperature_checkbox.isChecked()
    panel.critical_temperature_checkbox.click()
    panel.run_button.click()
    panel.random_samples_spinbox.setValue(200)
    assert len(snapshots) == 1
    saved = snapshots[0]
    assert saved.physical_simulation.engine == SimulationEngine.EXGS
    assert saved.physical_simulation.mu_minus == pytest.approx(-0.45)
    assert saved.gate_function.boolean_function == BooleanFunction.XOR
    assert saved.gate_function.input_signal_encoding == InputSignalEncoding.PRESENCE
    assert saved.operational_domain.operational_condition == OperationalCondition.REJECT_KINKS
    assert saved.operational_domain.critical_temperature
    assert saved.operational_domain.algorithm == OperationalDomainAlgorithm.RANDOM_SAMPLING
    assert saved.operational_domain.random_samples == 567
    assert saved.operational_domain.x_sweep.parameter_range.step_size == pytest.approx(0.2)


def test_sampling_and_temperature_controls(panel: Settings, qtbot: QtBot) -> None:
    """Only enable relevant options and retain the full seed between searches."""
    assert not panel.seed_edit.isEnabled()
    assert not panel.confidence_spinbox.isEnabled()
    assert not panel.temperature_spinbox.isEnabled()
    panel.algorithm_combo.setCurrentText(OperationalDomainAlgorithm.ADAPTIVE_SAMPLING.value)
    assert panel.random_samples_spinbox.value() == 1000
    assert panel.seed_edit.isEnabled()
    qtbot.keyClicks(panel.seed_edit, "0")
    assert panel._vm.current_settings.operational_domain.seed == 0
    panel.seed_edit.clear()
    assert panel._vm.current_settings.operational_domain.seed is None
    qtbot.keyClicks(panel.seed_edit, str(2**64 - 1) + "0")
    assert panel.seed_edit.text() == str(2**64 - 1)
    panel.critical_temperature_checkbox.click()
    assert panel.confidence_spinbox.isEnabled()
    assert panel.temperature_spinbox.isEnabled()
    panel.confidence_spinbox.setValue(0.995)
    panel.temperature_spinbox.setValue(42.25)
    panel.algorithm_combo.setCurrentText(OperationalDomainAlgorithm.GRID_SEARCH.value)
    assert not panel.seed_edit.isEnabled()
    domain = panel._vm.current_settings.operational_domain
    assert domain.seed == 2**64 - 1
    assert domain.confidence_level == pytest.approx(0.995)
    assert domain.max_temperature == pytest.approx(42.25)


def test_switch_to_3d_publishes_one_compatible_configuration(panel: Settings) -> None:
    """The model resolves 2D-only options before notifying any subscriber."""
    vm = panel._vm
    panel._x_range_selector_widget.log_scale_checkbox.click()
    panel.algorithm_combo.setCurrentText(OperationalDomainAlgorithm.CONTOUR_TRACING.value)
    assert vm.current_settings.operational_domain.x_sweep.parameter_range.scale == AxisScale.LOGARITHMIC
    snapshots: list[ApplicationSettingsModel] = []
    vm.settings_changed.connect(snapshots.append)
    panel._z_param_combo.setCurrentIndex(panel._z_param_combo.findData(SweepDimension.MU_MINUS.value))
    assert len(snapshots) == 1
    domain = snapshots[0].operational_domain
    assert domain.z_sweep.dimension == SweepDimension.MU_MINUS
    assert domain.algorithm == OperationalDomainAlgorithm.CONTOUR_TRACING
    assert domain.x_sweep.parameter_range.scale == AxisScale.LINEAR
    assert panel.random_samples_spinbox.isEnabled()
    assert not panel.mu_minus_spinbox.isEnabled()
    assert not panel._x_range_selector_widget.log_scale_checkbox.isEnabled()
    assert not panel._z_range_selector_widget.log_scale_checkbox.isEnabled()
    panel._z_param_combo.setCurrentIndex(panel._z_param_combo.findData(SweepDimension.NONE.value))
    assert panel.mu_minus_spinbox.isEnabled()
    assert panel._x_range_selector_widget.log_scale_checkbox.isEnabled()


def test_sweep_header_owns_log_scale_without_an_empty_range_row(panel: Settings) -> None:
    """The axis header hosts log scale while the selector only lays out the numeric controls."""
    selector = panel._x_range_selector_widget
    assert selector.log_scale_checkbox.parentWidget() is panel.x_sweep_widget_container
    layout = selector.layout()
    assert layout is not None
    assert layout.count() == 1


def test_standalone_range_selector_controls_its_own_log_scale(qtbot: QtBot) -> None:
    """Standalone selectors display and publish changes from their local checkbox."""
    selector = RangeSelectorWidget()
    qtbot.addWidget(selector)
    assert selector.log_scale_checkbox.parentWidget() is selector
    with qtbot.waitSignal(selector.log_scale_toggled) as toggled:
        selector.log_scale_checkbox.click()
    assert toggled.args == [True]
    assert selector.is_log_scale_checked()


def test_range_and_dimension_controls_match_valid_settings(panel: Settings) -> None:
    """Invalid inputs must never leave the displayed range and the configuration out of sync."""
    x_range = panel._x_range_selector_widget
    vm = panel._vm
    x_range.min_spinbox.setValue(12.0)
    assert x_range.min_spinbox.value() == vm.current_settings.operational_domain.x_sweep.parameter_range.min_val
    vm.set_sweep_parameter("x", SweepDimension.LAMBDA_TF.value)
    assert vm.current_settings.operational_domain.x_sweep.dimension == SweepDimension.EPSILON_R
    panel._x_param_combo.setCurrentIndex(panel._x_param_combo.findData(SweepDimension.MU_MINUS.value))
    assert not x_range.log_scale_checkbox.isEnabled()
    assert x_range.step_spinbox.minimum() > 0
    assert panel.epsilon_r_spinbox.isEnabled()
    assert not panel.mu_minus_spinbox.isEnabled()
    x_range.max_spinbox.setValue(1)
    x_range.min_spinbox.setValue(0.1)
    assert x_range.log_scale_checkbox.isEnabled()


def test_invalid_commands_preserve_last_valid_simulation(panel: Settings) -> None:
    """Invalid commands leave the last published configuration intact."""
    vm = panel._vm
    original = vm.current_settings
    changes: list[ApplicationSettingsModel] = []
    vm.settings_changed.connect(changes.append)
    vm.set_physical_param_epsilon_r(-1)
    vm.set_random_samples(0)
    vm.set_sweep_field("x", "step_size", 0)
    vm.set_sweep_field("y", "min_val", 20)
    vm.set_sweep_parameter("y", "unknown")
    vm.set_sweep_field("z", "step_size", 0.5)
    assert not changes
    assert vm.current_settings == original


def test_reselecting_options_preserves_custom_settings(panel: Settings) -> None:
    """Selecting the current algorithm or sweep again preserves the user's edits silently."""
    vm = panel._vm
    vm.set_algorithm(OperationalDomainAlgorithm.RANDOM_SAMPLING.value)
    vm.set_random_samples(42)
    vm.set_sweep_field("y", "min_val", 2)
    original = vm.current_settings
    changes: list[ApplicationSettingsModel] = []
    vm.settings_changed.connect(changes.append)
    vm.set_algorithm(OperationalDomainAlgorithm.RANDOM_SAMPLING.value)
    vm.set_sweep_parameter("y", SweepDimension.LAMBDA_TF.value)
    vm.set_sweep_field("y", "scale", value=False)
    assert not changes
    assert vm.current_settings == original


def test_reassign_screening_length_from_fixed_value_to_z_sweep(panel: Settings) -> None:
    """Switching the screening length to the Z axis enables its range and requires linear spacing."""
    panel._y_param_combo.setCurrentIndex(panel._y_param_combo.findData(SweepDimension.MU_MINUS.value))
    assert panel.lambda_tf_spinbox.isEnabled()
    panel.lambda_tf_spinbox.setValue(6.5)
    assert panel._vm.current_settings.physical_simulation.lambda_tf == pytest.approx(6.5)

    z_range = panel._z_range_selector_widget
    assert not z_range.isEnabled()
    panel._z_param_combo.setCurrentIndex(panel._z_param_combo.findData(SweepDimension.LAMBDA_TF.value))
    assert z_range.isEnabled()
    assert not panel.lambda_tf_spinbox.isEnabled()
    z_range.min_spinbox.setValue(2)
    z_range.max_spinbox.setValue(8)
    z_range.step_spinbox.setValue(0.5)
    panel._vm.set_sweep_field("z", "scale", value=True)
    sweep = panel._vm.current_settings.operational_domain.z_sweep
    assert sweep.dimension == SweepDimension.LAMBDA_TF
    assert sweep.parameter_range == ParameterRangeModel(min_val=2, max_val=8, step_size=0.5, scale=AxisScale.LINEAR)
