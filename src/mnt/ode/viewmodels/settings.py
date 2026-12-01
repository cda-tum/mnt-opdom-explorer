"""ViewModel for the Settings panel."""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import ValidationError
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from ..models import (
    ApplicationSettingsModel,
    AxisScale,
    OperationalDomainAlgorithm,
    SweepDimension,
    SweepDimensionModel,
)

logger = logging.getLogger(__name__)


class SettingsViewModel(QObject):
    """ViewModel for the Settings panel.

    Manages the application's settings state and provides an interface
    for the Settings view to interact with.
    """

    settings_changed = pyqtSignal(ApplicationSettingsModel, arguments=[])
    run_simulation_requested = pyqtSignal(arguments=[])

    def __init__(self, initial_settings: ApplicationSettingsModel | None = None, parent: QObject | None = None) -> None:
        """Initializes the SettingsViewModel.

        Args:
            initial_settings: The initial ApplicationSettingsModel. If None, defaults are used.
            parent: The parent QObject, if any.
        """
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._settings = (
            ApplicationSettingsModel.model_validate(initial_settings.model_dump())
            if initial_settings is not None
            else ApplicationSettingsModel()
        )

    @property
    def current_settings(self) -> ApplicationSettingsModel:
        """A detached snapshot of the current simulation configuration."""
        return self._settings.model_copy(deep=True)

    def _emit_settings_changed(self) -> None:
        """Publish a snapshot that callers can keep for a simulation."""
        self.settings_changed.emit(self.current_settings)

    def _set_setting(
        self,
        group: Literal["physical_simulation", "gate_function", "operational_domain"],
        field: str,
        value: str | float,
    ) -> None:
        settings = self._settings.model_dump()
        options = settings[group]
        if options[field] == value:
            return
        options[field] = value
        if field == "algorithm":
            # Each algorithm starts with its own default number of samples.
            del options["random_samples"]
        try:
            self._settings = ApplicationSettingsModel.model_validate(settings)
        except ValidationError:
            logger.warning("Invalid %s setting %s: %s", group, field, value)
            return
        self._emit_settings_changed()

    @pyqtSlot(str)
    def set_engine(self, engine_value: str) -> None:
        """Set the engine."""
        self._set_setting("physical_simulation", "engine", engine_value)

    @pyqtSlot(float)
    def set_physical_param_epsilon_r(self, value: float) -> None:
        """Set the epsilon r."""
        self._set_setting("physical_simulation", "epsilon_r", value)

    @pyqtSlot(float)
    def set_physical_param_lambda_tf(self, value: float) -> None:
        """Set the lambda tf."""
        self._set_setting("physical_simulation", "lambda_tf", value)

    @pyqtSlot(float)
    def set_physical_param_mu_minus(self, value: float) -> None:
        """Set the mu minus."""
        self._set_setting("physical_simulation", "mu_minus", value)

    @pyqtSlot(str)
    def set_boolean_function(self, function_value: str) -> None:
        """Set the boolean function."""
        self._set_setting("gate_function", "boolean_function", function_value)

    @pyqtSlot(str)
    def set_input_signal_encoding(self, encoding_value: str) -> None:
        """Set the input signal encoding."""
        self._set_setting("gate_function", "input_signal_encoding", encoding_value)

    @pyqtSlot(str)
    def set_algorithm(self, algorithm_value: str) -> None:
        """Set the algorithm."""
        self._set_setting("operational_domain", "algorithm", algorithm_value)

    @pyqtSlot(bool)
    def set_critical_temperature(self, enabled: bool) -> None:  # noqa: FBT001
        """Select whether to calculate each operational point's critical temperature."""
        self._set_setting("operational_domain", "critical_temperature", enabled)

    @pyqtSlot(int)
    def set_random_samples(self, value: int) -> None:
        """Set the random samples."""
        self._set_setting("operational_domain", "random_samples", value)

    @pyqtSlot(str)
    def set_operational_condition(self, condition_value: str) -> None:
        """Set the operational condition."""
        self._set_setting("operational_domain", "operational_condition", condition_value)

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

        domain = self._settings.operational_domain
        if self._get_sweep_model(axis).dimension == dimension:
            return
        if dimension in domain.swept_dimensions or (dimension == SweepDimension.NONE and axis != "z"):
            return

        self._set_sweep_model(axis, SweepDimensionModel.for_dimension(dimension))
        if domain.is_3d:
            if domain.algorithm == OperationalDomainAlgorithm.CONTOUR_TRACING:
                domain.algorithm = OperationalDomainAlgorithm.GRID_SEARCH
            for sweep in (domain.x_sweep, domain.y_sweep, domain.z_sweep):
                sweep.parameter_range.scale = AxisScale.LINEAR
        self._emit_settings_changed()

    def _set_sweep_field(
        self,
        axis: Literal["x", "y", "z"],
        field: Literal["min_val", "max_val", "step_size", "scale"],
        *,
        value: float | bool,
    ) -> None:
        sweep = self._get_sweep_model(axis).model_copy(deep=True)
        if sweep.dimension == SweepDimension.NONE:
            return
        parameter_range = sweep.parameter_range
        if field == "scale":
            if value and not self._settings.operational_domain.allows_log_scale(sweep):
                return
            scale = AxisScale.LOGARITHMIC if value else AxisScale.LINEAR
            if parameter_range.scale == scale:
                return
            parameter_range.scale = scale
        else:
            if getattr(parameter_range, field) == value:
                return
            setattr(parameter_range, field, value)
            if parameter_range.min_val <= 0:
                parameter_range.scale = AxisScale.LINEAR
        try:
            validated = SweepDimensionModel.model_validate(sweep.model_dump())
        except ValidationError:
            logger.warning("Invalid %s-axis %s: %s", axis, field, value)
            return
        self._set_sweep_model(axis, validated)
        self._emit_settings_changed()

    @pyqtSlot(str)
    def set_x_sweep_parameter(self, param_value: str) -> None:
        """Set the X sweep parameter."""
        self._set_sweep_parameter("x", param_value)

    @pyqtSlot(float)
    def set_x_sweep_min(self, value: float) -> None:
        """Set the X sweep minimum value."""
        self._set_sweep_field("x", "min_val", value=value)

    @pyqtSlot(float)
    def set_x_sweep_max(self, value: float) -> None:
        """Set the X sweep maximum value."""
        self._set_sweep_field("x", "max_val", value=value)

    @pyqtSlot(float)
    def set_x_sweep_step(self, value: float) -> None:
        """Set the X sweep step size."""
        self._set_sweep_field("x", "step_size", value=value)

    @pyqtSlot(bool)
    def set_x_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the X sweep uses logarithmic scale."""
        self._set_sweep_field("x", "scale", value=value)

    @pyqtSlot(str)
    def set_y_sweep_parameter(self, param_value: str) -> None:
        """Set the Y sweep parameter."""
        self._set_sweep_parameter("y", param_value)

    @pyqtSlot(float)
    def set_y_sweep_min(self, value: float) -> None:
        """Set the Y sweep minimum value."""
        self._set_sweep_field("y", "min_val", value=value)

    @pyqtSlot(float)
    def set_y_sweep_max(self, value: float) -> None:
        """Set the Y sweep maximum value."""
        self._set_sweep_field("y", "max_val", value=value)

    @pyqtSlot(float)
    def set_y_sweep_step(self, value: float) -> None:
        """Set the Y sweep step size."""
        self._set_sweep_field("y", "step_size", value=value)

    @pyqtSlot(bool)
    def set_y_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the Y sweep uses logarithmic scale."""
        self._set_sweep_field("y", "scale", value=value)

    @pyqtSlot(str)
    def set_z_sweep_parameter(self, param_value: str) -> None:
        """Set the Z sweep parameter."""
        self._set_sweep_parameter("z", param_value)

    @pyqtSlot(float)
    def set_z_sweep_min(self, value: float) -> None:
        """Set the Z sweep minimum value."""
        self._set_sweep_field("z", "min_val", value=value)

    @pyqtSlot(float)
    def set_z_sweep_max(self, value: float) -> None:
        """Set the Z sweep maximum value."""
        self._set_sweep_field("z", "max_val", value=value)

    @pyqtSlot(float)
    def set_z_sweep_step(self, value: float) -> None:
        """Set the Z sweep step size."""
        self._set_sweep_field("z", "step_size", value=value)

    @pyqtSlot(bool)
    def set_z_sweep_log_scale(self, value: bool) -> None:  # noqa: FBT001
        """Set whether the Z sweep uses logarithmic scale."""
        self._set_sweep_field("z", "scale", value=value)

    @pyqtSlot()
    def request_run_simulation(self) -> None:
        """Emits a signal to indicate that the simulation should be run."""
        self.run_simulation_requested.emit()
