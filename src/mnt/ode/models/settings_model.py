"""Data models for Operational Domain Explorer settings using Pydantic."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Any, ClassVar

from pydantic import (
    BaseModel,
    Field,
    NonNegativeFloat,
    PositiveInt,
    field_validator,
    model_validator,
)

from mnt.pyfiction import (
    create_and_tt,
    create_nand_tt,
    create_nor_tt,
    create_or_tt,
    create_xnor_tt,
    create_xor_tt,
    dynamic_truth_table,
    input_bdl_configuration,
    operational_condition,
    sidb_simulation_engine,
    sweep_parameter,
)

from .settings_constants import (
    DEFAULT_EPSILON_R,
    DEFAULT_LAMBDA_TF,
    DEFAULT_MU_MINUS,
    DEFAULT_MU_SWEEP_MAX,
    DEFAULT_MU_SWEEP_MIN,
    DEFAULT_MU_SWEEP_STEP,
    DEFAULT_RANDOM_SAMPLES_BASE,
    DEFAULT_RANDOM_SAMPLES_RANDOM_SAMPLING,
    DEFAULT_RANGE_MAX,
    DEFAULT_RANGE_MIN,
    DEFAULT_RANGE_STEP,
    MAX_EPSILON_R,
    MAX_LAMBDA_TF,
    MAX_MU_MINUS,
    MAX_RANDOM_SAMPLES,
    MIN_EPSILON_R,
    MIN_LAMBDA_TF,
    MIN_MU_MINUS,
    MIN_RANDOM_SAMPLES,
    NONE_RANGE_MAX,
    NONE_RANGE_MIN,
    NONE_RANGE_STEP,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic_core.core_schema import FieldValidationInfo


# Enums for categorical settings
class SimulationEngine(str, Enum):
    """Enumeration of available physical simulation engines."""

    EXGS = "ExGS"
    QUICKEXACT = "QuickExact"
    QUICKSIM = "QuickSim"


class BooleanFunction(str, Enum):
    """Enumeration of supported Boolean functions."""

    AND = "AND"
    OR = "OR"
    NAND = "NAND"
    NOR = "NOR"
    XOR = "XOR"
    XNOR = "XNOR"


class InputSignalEncoding(str, Enum):
    """Enumeration of input signal perturber encoding methods."""

    DISTANCE = "Distance Encoding"
    PRESENCE = "Presence Encoding"


class OperationalDomainAlgorithm(str, Enum):
    """Enumeration of operational domain calculation algorithms."""

    GRID_SEARCH = "Grid Search"
    RANDOM_SAMPLING = "Random Sampling"
    FLOOD_FILL = "Flood Fill"
    CONTOUR_TRACING = "Contour Tracing"


class OperationalCondition(str, Enum):
    """Enumeration of conditions defining operational status."""

    TOLERATE_KINKS = "Tolerate Kinks"
    REJECT_KINKS = "Reject Kinks"


class SweepDimension(str, Enum):
    """Enumeration of parameters available for sweeping."""

    EPSILON_R = "epsilon_r"
    LAMBDA_TF = "lambda_TF"
    MU_MINUS = "μ_"
    NONE = "NONE"  # Only applicable for Z dimension


class AxisScale(str, Enum):
    """Enumeration for axis scale."""

    LINEAR = "Linear"
    LOGARITHMIC = "Logarithmic"


class SettingsToSymbols:
    """Mappings from Application Enums to pyfiction Enums/Values."""

    ENGINE_MAP: ClassVar[dict[SimulationEngine, sidb_simulation_engine]] = {
        SimulationEngine.EXGS: sidb_simulation_engine.EXGS,
        SimulationEngine.QUICKEXACT: sidb_simulation_engine.QUICKEXACT,
        SimulationEngine.QUICKSIM: sidb_simulation_engine.QUICKSIM,
    }

    OP_CONDITION_MAP: ClassVar[dict[OperationalCondition, operational_condition]] = {
        OperationalCondition.TOLERATE_KINKS: operational_condition.TOLERATE_KINKS,
        OperationalCondition.REJECT_KINKS: operational_condition.REJECT_KINKS,
    }

    SWEEP_DIM_MAP: ClassVar[dict[SweepDimension, sweep_parameter]] = {
        SweepDimension.EPSILON_R: sweep_parameter.EPSILON_R,
        SweepDimension.LAMBDA_TF: sweep_parameter.LAMBDA_TF,
        SweepDimension.MU_MINUS: sweep_parameter.MU_MINUS,
    }

    BDL_ENCODING_MAP: ClassVar[dict[InputSignalEncoding, input_bdl_configuration]] = {
        InputSignalEncoding.DISTANCE: input_bdl_configuration.PERTURBER_DISTANCE_ENCODED,
        InputSignalEncoding.PRESENCE: input_bdl_configuration.PERTURBER_ABSENCE_ENCODED,
    }

    BOOLEAN_FUNC_MAP: ClassVar[dict[BooleanFunction, Callable[[], dynamic_truth_table]]] = {
        BooleanFunction.AND: create_and_tt,
        BooleanFunction.OR: create_or_tt,
        BooleanFunction.NAND: create_nand_tt,
        BooleanFunction.NOR: create_nor_tt,
        BooleanFunction.XOR: create_xor_tt,
        BooleanFunction.XNOR: create_xnor_tt,
    }


# Pydantic Models
class PhysicalSimulationSettingsModel(BaseModel):
    """Model for physical simulation parameters."""

    engine: SimulationEngine = SimulationEngine.QUICKEXACT
    epsilon_r: float = Field(
        default=DEFAULT_EPSILON_R, ge=MIN_EPSILON_R, le=MAX_EPSILON_R, description="Dielectric constant [dimensionless]"
    )
    lambda_tf: float = Field(
        default=DEFAULT_LAMBDA_TF, ge=MIN_LAMBDA_TF, le=MAX_LAMBDA_TF, description="Thomas-Fermi screening length [nm]"
    )
    mu_minus: float = Field(
        default=DEFAULT_MU_MINUS, ge=MIN_MU_MINUS, le=MAX_MU_MINUS, description="Energy difference [eV]"
    )


class GateFunctionSettingsModel(BaseModel):
    """Model for gate function definition settings."""

    boolean_function: BooleanFunction = BooleanFunction.AND
    input_signal_encoding: InputSignalEncoding = InputSignalEncoding.DISTANCE


class ParameterRangeModel(BaseModel):
    """Model for defining a parameter range for sweeping."""

    min_val: float = Field(default=DEFAULT_RANGE_MIN)
    max_val: float = Field(default=DEFAULT_RANGE_MAX, validate_default=True)
    step_size: NonNegativeFloat = Field(default=DEFAULT_RANGE_STEP)
    scale: AxisScale = Field(default=AxisScale.LINEAR)

    @field_validator("max_val")
    @classmethod
    def check_max_greater_than_min(cls, v: float, info: FieldValidationInfo) -> float:
        """Validate that max_val is greater than or equal to min_val.

        Args:
            v: The value of max_val being validated.
            info: Pydantic validation information.

        Returns:
            The validated max_val.

        Raises:
            ValueError: If max_val is less than min_val.
        """
        if "min_val" in info.data and v < info.data["min_val"]:
            msg = "max_val must be greater than or equal to min_val"
            raise ValueError(msg)
        return v

    @field_validator("scale")
    @classmethod
    def check_scale_conditions(cls, v: AxisScale, info: FieldValidationInfo) -> AxisScale:
        """Validate conditions for using logarithmic scale.

        Args:
            v: The Scale enum value being validated.
            info: Pydantic validation information.

        Returns:
            The validated scale value.

        Raises:
            ValueError: If scale is Logarithmic but min_val or max_val are not positive.
        """
        if v == AxisScale.LOGARITHMIC and ("min_val" not in info.data or "max_val" not in info.data):
            return v
        if v == AxisScale.LOGARITHMIC and (
            info.data.get("min_val", NONE_RANGE_MIN) <= NONE_RANGE_MIN
            or info.data.get("max_val", NONE_RANGE_MIN) <= NONE_RANGE_MIN
        ):
            msg = "Logarithmic scale requires min_val and max_val to be positive"
            raise ValueError(msg)
        return v


class SweepDimensionModel(BaseModel):
    """Model for settings of a single sweep dimension (X, Y, or Z)."""

    dimension: SweepDimension
    parameter_range: ParameterRangeModel

    @classmethod
    def for_dimension(cls, dimension: SweepDimension) -> SweepDimensionModel:
        """Build a sweep for a newly selected dimension.

        Returns:
            The dimension with its standard minimum, maximum and step.
        """
        return cls.model_validate({"dimension": dimension, "parameter_range": None})

    @field_validator("parameter_range", mode="before")
    @classmethod
    def ensure_parameter_range(
        cls, v: ParameterRangeModel | dict[str, Any] | None, info: FieldValidationInfo
    ) -> ParameterRangeModel | dict[str, Any] | None:
        """Ensure parameter_range is provided or attempt default (though the default factory is preferred).

        Args:
            v: The potential existing ParameterRangeModel or dict.
            info: Pydantic validation information.

        Returns:
            The appropriate ParameterRangeModel instance or dict.
        """
        if v is None:
            dimension = info.data.get("dimension")
            if dimension == SweepDimension.MU_MINUS:
                return ParameterRangeModel(
                    min_val=DEFAULT_MU_SWEEP_MIN,
                    max_val=DEFAULT_MU_SWEEP_MAX,
                    step_size=DEFAULT_MU_SWEEP_STEP,
                    scale=AxisScale.LINEAR,
                )
            if dimension != SweepDimension.NONE:
                return ParameterRangeModel(
                    min_val=DEFAULT_RANGE_MIN,
                    max_val=DEFAULT_RANGE_MAX,
                    step_size=DEFAULT_RANGE_STEP,
                    scale=AxisScale.LINEAR,
                )
            return ParameterRangeModel(
                min_val=NONE_RANGE_MIN, max_val=NONE_RANGE_MAX, step_size=NONE_RANGE_STEP, scale=AxisScale.LINEAR
            )

        return v

    @model_validator(mode="after")
    def require_active_step(self) -> SweepDimensionModel:
        """Check the resolution of this sweep.

        Returns:
            The validated sweep dimension.

        Raises:
            ValueError: If an active dimension has zero step size.
        """
        if self.dimension != SweepDimension.NONE and self.parameter_range.step_size == 0:
            msg = "An active sweep requires a positive step size"
            raise ValueError(msg)
        return self


class OperationalDomainSettingsModel(BaseModel):
    """Model for operational domain calculation settings."""

    critical_temperature: bool = False
    algorithm: OperationalDomainAlgorithm = OperationalDomainAlgorithm.GRID_SEARCH
    # Provide a base default; the validator below will adjust it based on the algorithm.
    random_samples: PositiveInt = Field(
        default=DEFAULT_RANDOM_SAMPLES_BASE, ge=MIN_RANDOM_SAMPLES, le=MAX_RANDOM_SAMPLES
    )
    operational_condition: OperationalCondition = OperationalCondition.TOLERATE_KINKS
    x_sweep: SweepDimensionModel = Field(
        default_factory=lambda: SweepDimensionModel.for_dimension(SweepDimension.EPSILON_R)
    )
    y_sweep: SweepDimensionModel = Field(
        default_factory=lambda: SweepDimensionModel.for_dimension(SweepDimension.LAMBDA_TF)
    )
    z_sweep: SweepDimensionModel = Field(default_factory=lambda: SweepDimensionModel.for_dimension(SweepDimension.NONE))

    @property
    def is_3d(self) -> bool:
        """Whether the Z axis is active."""
        return self.z_sweep.dimension != SweepDimension.NONE

    @property
    def swept_dimensions(self) -> set[SweepDimension]:
        """Physical parameters varied by this sweep."""
        return {self.x_sweep.dimension, self.y_sweep.dimension, self.z_sweep.dimension} - {SweepDimension.NONE}

    def allows_log_scale(self, sweep: SweepDimensionModel) -> bool:
        """Determine if the sweep can be displayed on a logarithmic axis.

        Returns:
            True for a positive range on an active axis of a 2D plot.
        """
        return not self.is_3d and sweep.dimension != SweepDimension.NONE and sweep.parameter_range.min_val > 0

    @model_validator(mode="after")
    def set_samples_and_check_compatibility(self) -> OperationalDomainSettingsModel:
        """Set default samples based on the selected algorithm and check cross-field compatibility.

        Returns:
            The validated OperationalDomainModel instance.

        Raises:
            ValueError: If dimensions repeat or a requested axis or algorithm is incompatible.
        """
        if (
            "random_samples" not in self.model_fields_set
            and self.algorithm == OperationalDomainAlgorithm.RANDOM_SAMPLING
        ):
            self.random_samples = DEFAULT_RANDOM_SAMPLES_RANDOM_SAMPLING

        if SweepDimension.NONE in {self.x_sweep.dimension, self.y_sweep.dimension}:
            msg = "X and Y must each have a sweep dimension"
            raise ValueError(msg)
        if len(self.swept_dimensions) != (3 if self.is_3d else 2):
            msg = "Each active sweep dimension must be unique"
            raise ValueError(msg)

        if self.is_3d and self.algorithm == OperationalDomainAlgorithm.CONTOUR_TRACING:
            msg = "Contour Tracing algorithm is not compatible with 3D sweeps (Z dimension != NONE)"
            raise ValueError(msg)

        if self.is_3d and any(
            sweep.parameter_range.scale == AxisScale.LOGARITHMIC for sweep in (self.x_sweep, self.y_sweep, self.z_sweep)
        ):
            msg = "Logarithmic axes require a 2D sweep"
            raise ValueError(msg)
        return self


class ApplicationSettingsModel(BaseModel):
    """Top-level model aggregating all application settings."""

    physical_simulation: PhysicalSimulationSettingsModel = Field(default_factory=PhysicalSimulationSettingsModel)
    gate_function: GateFunctionSettingsModel = Field(default_factory=GateFunctionSettingsModel)
    operational_domain: OperationalDomainSettingsModel = Field(default_factory=OperationalDomainSettingsModel)
