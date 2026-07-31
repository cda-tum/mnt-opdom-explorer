"""ViewModel for the Settings panel."""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import ValidationError
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from mnt.ode.models import (
    ApplicationSettingsModel,
    AxisScale,
    BooleanFunction,
    InputSignalEncoding,
    OperationalCondition,
    OperationalDomainAlgorithm,
    OperationalDomainSettingsModel,
    SimulationEngine,
    SweepDimension,
    SweepDimensionModel,
)

logger = logging.getLogger(__name__)


class SettingsViewModel(QObject):  # type: ignore[misc]
    """ViewModel for the Settings panel.

    Manages the application's settings state and provides an interface
    for the Settings view to interact with.
    """

    settings_changed = pyqtSignal(ApplicationSettingsModel)
    random_samples_enabled_changed = pyqtSignal(bool)
    log_scale_enabled_changed = pyqtSignal(str, bool)
    base_parameter_enabled_changed = pyqtSignal(str, bool)
    run_simulation_requested = pyqtSignal()
    contour_tracing_enabled_changed = pyqtSignal(bool)
    contour_tracing_option_enabled_changed = pyqtSignal(bool)

    def __init__(self, initial_settings: ApplicationSettingsModel | None = None, parent: QObject | None = None) -> None:
        """Initializes the SettingsViewModel.

        Args:
            initial_settings: The initial ApplicationSettingsModel. If None, defaults are used.
            parent: The parent QObject, if any.
        """
        super().__init__(parent)
        self._settings = initial_settings or ApplicationSettingsModel()
        self.update_dependent_ui_states()

    @property
    def current_settings(self) -> ApplicationSettingsModel:
        """Returns the current application settings model.

        Returns:
            ApplicationSettingsModel: The current settings.
        """
        return self._settings

    def _emit_settings_changed(self) -> None:
        """Emits the settings_changed signal, and updates dependent UI states."""
        self.settings_changed.emit(self._settings.model_copy(deep=True))
        self.update_dependent_ui_states()

    def update_dependent_ui_states(self) -> None:
        """Updates and emits signals for UI states that depend on current settings."""
        is_grid_search = self._settings.operational_domain.algorithm == OperationalDomainAlgorithm.GRID_SEARCH
        is_3d_sweep = self._settings.operational_domain.z_sweep.dimension != SweepDimension.NONE

        self.random_samples_enabled_changed.emit(not is_grid_search)

        contour_tracing_enabled = not is_3d_sweep
        self.contour_tracing_enabled_changed.emit(contour_tracing_enabled)
        self.contour_tracing_option_enabled_changed.emit(contour_tracing_enabled)

        for dim_prefix, sweep_model in [
            ("x", self._settings.operational_domain.x_sweep),
            ("y", self._settings.operational_domain.y_sweep),
            ("z", self._settings.operational_domain.z_sweep),
        ]:
            log_enabled = True if dim_prefix in {"x", "y"} else sweep_model.dimension != SweepDimension.NONE
            self.log_scale_enabled_changed.emit(dim_prefix, log_enabled)

        swept_dims = {
            self._settings.operational_domain.x_sweep.dimension,
            self._settings.operational_domain.y_sweep.dimension,
            self._settings.operational_domain.z_sweep.dimension,
        }
        self.base_parameter_enabled_changed.emit("epsilon_r", SweepDimension.EPSILON_R not in swept_dims)
        self.base_parameter_enabled_changed.emit("lambda_tf", SweepDimension.LAMBDA_TF not in swept_dims)
        self.base_parameter_enabled_changed.emit("mu_minus", SweepDimension.MU_MINUS not in swept_dims)

    @pyqtSlot(str)  # type: ignore[misc]
    def set_engine(self, engine_value: str) -> None:
        """Sets the simulation engine.

        Args:
            engine_value: The engine value as a string.
        """
        try:
            engine = SimulationEngine(engine_value)
            if self._settings.physical_simulation.engine != engine:
                self._settings.physical_simulation.engine = engine
                self._emit_settings_changed()
        except ValueError:
            logger.exception("Invalid engine value received: %s", engine_value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_physical_param_epsilon_r(self, value: float) -> None:
        """Sets the epsilon_r parameter.

        Args:
            value: The new epsilon_r value.
        """
        if self._settings.physical_simulation.epsilon_r != value:
            self._settings.physical_simulation.epsilon_r = value
            self._emit_settings_changed()

    @pyqtSlot(float)  # type: ignore[misc]
    def set_physical_param_lambda_tf(self, value: float) -> None:
        """Sets the lambda_tf parameter.

        Args:
            value: The new lambda_tf value.
        """
        if self._settings.physical_simulation.lambda_tf != value:
            self._settings.physical_simulation.lambda_tf = value
            self._emit_settings_changed()

    @pyqtSlot(float)  # type: ignore[misc]
    def set_physical_param_mu_minus(self, value: float) -> None:
        """Sets the mu_minus parameter.

        Args:
            value: The new mu_minus value.
        """
        if self._settings.physical_simulation.mu_minus != value:
            self._settings.physical_simulation.mu_minus = value
            self._emit_settings_changed()

    @pyqtSlot(str)  # type: ignore[misc]
    def set_boolean_function(self, function_value: str) -> None:
        """Sets the boolean function.

        Args:
            function_value: The boolean function as a string.
        """
        try:
            func = BooleanFunction(function_value)
            if self._settings.gate_function.boolean_function != func:
                self._settings.gate_function.boolean_function = func
                self._emit_settings_changed()
        except ValueError:
            logger.exception("Invalid boolean function value received: %s", function_value)

    @pyqtSlot(str)  # type: ignore[misc]
    def set_input_signal_encoding(self, encoding_value: str) -> None:
        """Sets the input signal encoding.

        Args:
            encoding_value: The encoding value as a string.
        """
        try:
            encoding = InputSignalEncoding(encoding_value)
            if self._settings.gate_function.input_signal_encoding != encoding:
                self._settings.gate_function.input_signal_encoding = encoding
                self._emit_settings_changed()
        except ValueError:
            logger.exception("Invalid input signal encoding value received: %s", encoding_value)

    @pyqtSlot(str)  # type: ignore[misc]
    def set_algorithm(self, algorithm_value: str) -> None:
        """Sets the operational domain algorithm.

        Args:
            algorithm_value: The algorithm value as a string.
        """
        try:
            algo = OperationalDomainAlgorithm(algorithm_value)
            if self._settings.operational_domain.algorithm != algo:
                self._settings.operational_domain.algorithm = algo
                # Only validate, do not overwrite algorithm or random_samples here.
                self._settings.operational_domain = OperationalDomainSettingsModel.model_validate(
                    self._settings.operational_domain.model_dump()
                )
                self._emit_settings_changed()
        except ValueError:
            logger.exception("Invalid algorithm value received: %s", algorithm_value)

    @pyqtSlot(int)  # type: ignore[misc]
    def set_random_samples(self, value: int) -> None:
        """Sets the number of random samples.

        Args:
            value: The number of random samples.
        """
        if self._settings.operational_domain.random_samples != value:
            self._settings.operational_domain.random_samples = value
            self._emit_settings_changed()

    @pyqtSlot(str)  # type: ignore[misc]
    def set_operational_condition(self, condition_value: str) -> None:
        """Sets the operational condition.

        Args:
            condition_value: The operational condition as a string.
        """
        try:
            condition = OperationalCondition(condition_value)
            if self._settings.operational_domain.operational_condition != condition:
                self._settings.operational_domain.operational_condition = condition
                self._emit_settings_changed()
        except ValueError:
            logger.exception("Invalid operational condition value received: %s", condition_value)

    def _get_sweep_model(self, axis: Literal["x", "y", "z"]) -> SweepDimensionModel:
        match axis:
            case "x":
                return self._settings.operational_domain.x_sweep
            case "y":
                return self._settings.operational_domain.y_sweep
            case "z":
                return self._settings.operational_domain.z_sweep

    def _set_sweep_model(self, axis: Literal["x", "y", "z"], sweep_model: SweepDimensionModel) -> None:
        match axis:
            case "x":
                self._settings.operational_domain.x_sweep = sweep_model
            case "y":
                self._settings.operational_domain.y_sweep = sweep_model
            case "z":
                self._settings.operational_domain.z_sweep = sweep_model

    def _set_sweep_parameter(self, axis: Literal["x", "y", "z"], param_value: str) -> None:
        try:
            dimension = SweepDimension(param_value)
        except ValueError:
            logger.exception("Invalid %s sweep parameter: %s", axis.upper(), param_value)
            return

        if self._get_sweep_model(axis).dimension != dimension:
            self._set_sweep_model(axis, SweepDimensionModel(dimension=dimension, parameter_range=None))
            self._emit_settings_changed()

    @staticmethod
    def _auto_adjust_scale(sweep_model: SweepDimensionModel, field: Literal["min_val", "max_val", "step_size"]) -> None:
        if field in {"min_val", "max_val"}:
            parameter_range = sweep_model.parameter_range
            if parameter_range.scale == AxisScale.LOGARITHMIC and (
                parameter_range.min_val <= 0 or parameter_range.max_val <= 0
            ):
                parameter_range.scale = AxisScale.LINEAR

    def _set_sweep_scale(
        self,
        axis: Literal["x", "y", "z"],
        sweep_model: SweepDimensionModel,
        value: bool,  # noqa: FBT001
    ) -> bool:
        parameter_range = sweep_model.parameter_range
        if value:
            if parameter_range.min_val <= 0 or parameter_range.max_val <= 0:
                self.settings_changed.emit(self._settings.model_copy(deep=True))
                logger.warning(
                    "Cannot enable log scale for %s_sweep: min_val (%s) and max_val (%s) must be > 0.",
                    axis,
                    parameter_range.min_val,
                    parameter_range.max_val,
                )
                return False

            if parameter_range.scale == AxisScale.LOGARITHMIC:
                return False

            parameter_range.scale = AxisScale.LOGARITHMIC
            return True

        if parameter_range.scale == AxisScale.LINEAR:
            return False

        parameter_range.scale = AxisScale.LINEAR
        return True

    @staticmethod
    def _validate_sweep_dimension(
        axis: Literal["x", "y", "z"],
        field: Literal["min_val", "max_val", "step_size", "scale"],
        sweep_model: SweepDimensionModel,
    ) -> SweepDimensionModel | None:
        try:
            return SweepDimensionModel.model_validate(sweep_model.model_dump())
        except ValidationError:
            logger.exception("Validation error updating sweep dimension %s_sweep.%s", axis, field)
            return None

    def _set_sweep_field(
        self,
        axis: Literal["x", "y", "z"],
        field: Literal["min_val", "max_val", "step_size", "scale"],
        *,
        value: float | bool,
    ) -> None:
        sweep_model = self._get_sweep_model(axis).model_copy(deep=True)

        if field == "scale":
            if not isinstance(value, bool):
                msg = f"scale updates require bool values, received {type(value).__name__}"
                raise TypeError(msg)
            if not self._set_sweep_scale(axis, sweep_model, value):
                return
        else:
            if isinstance(value, bool):
                msg = f"{field} updates require float values, received bool"
                raise TypeError(msg)
            if getattr(sweep_model.parameter_range, field) == value:
                return
            setattr(sweep_model.parameter_range, field, value)
            self._auto_adjust_scale(sweep_model, field)

        validated_sweep_model = self._validate_sweep_dimension(axis, field, sweep_model)
        if validated_sweep_model is None:
            return

        self._set_sweep_model(axis, validated_sweep_model)
        self._emit_settings_changed()

    @pyqtSlot(str)  # type: ignore[misc]
    def set_x_sweep_parameter(self, param_value: str) -> None:
        """Set the X sweep parameter."""
        self._set_sweep_parameter("x", param_value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_x_sweep_min(self, value: float) -> None:
        """Set the X sweep minimum value."""
        self._set_sweep_field("x", "min_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_x_sweep_max(self, value: float) -> None:
        """Set the X sweep maximum value."""
        self._set_sweep_field("x", "max_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_x_sweep_step(self, value: float) -> None:
        """Set the X sweep step size."""
        self._set_sweep_field("x", "step_size", value=value)

    @pyqtSlot(bool)  # type: ignore[misc]
    def set_x_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the X sweep uses logarithmic scale."""
        self._set_sweep_field("x", "scale", value=value)

    @pyqtSlot(str)  # type: ignore[misc]
    def set_y_sweep_parameter(self, param_value: str) -> None:
        """Set the Y sweep parameter."""
        self._set_sweep_parameter("y", param_value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_y_sweep_min(self, value: float) -> None:
        """Set the Y sweep minimum value."""
        self._set_sweep_field("y", "min_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_y_sweep_max(self, value: float) -> None:
        """Set the Y sweep maximum value."""
        self._set_sweep_field("y", "max_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_y_sweep_step(self, value: float) -> None:
        """Set the Y sweep step size."""
        self._set_sweep_field("y", "step_size", value=value)

    @pyqtSlot(bool)  # type: ignore[misc]
    def set_y_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the Y sweep uses logarithmic scale."""
        self._set_sweep_field("y", "scale", value=value)

    @pyqtSlot(str)  # type: ignore[misc]
    def set_z_sweep_parameter(self, param_value: str) -> None:
        """Set the Z sweep parameter."""
        self._set_sweep_parameter("z", param_value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_z_sweep_min(self, value: float) -> None:
        """Set the Z sweep minimum value."""
        self._set_sweep_field("z", "min_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_z_sweep_max(self, value: float) -> None:
        """Set the Z sweep maximum value."""
        self._set_sweep_field("z", "max_val", value=value)

    @pyqtSlot(float)  # type: ignore[misc]
    def set_z_sweep_step(self, value: float) -> None:
        """Set the Z sweep step size."""
        self._set_sweep_field("z", "step_size", value=value)

    @pyqtSlot(bool)  # type: ignore[misc]
    def set_z_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the Z sweep uses logarithmic scale."""
        self._set_sweep_field("z", "scale", value=value)

    @pyqtSlot()  # type: ignore[misc]
    def request_run_simulation(self) -> None:
        """Emits a signal to indicate that the simulation should be run."""
        self.run_simulation_requested.emit()
