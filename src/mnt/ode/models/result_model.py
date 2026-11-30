"""Data models for simulation results."""

from __future__ import annotations

from typing import TypeAlias

from pydantic import BaseModel, ConfigDict, Field

from mnt.pyfiction import (
    critical_temperature_domain,
    operational_domain,
    operational_status,
    sidb_simulation_result_100,
    sidb_simulation_result_111,
)

from .settings_model import SweepDimension

SimulationSweepPointType = dict[SweepDimension, float]
SimulationPointResultType: TypeAlias = sidb_simulation_result_100 | sidb_simulation_result_111
OperationalStatus: TypeAlias = operational_status
OperationalDomainResultType: TypeAlias = operational_domain | critical_temperature_domain


class SinglePointResult(BaseModel):
    """Represents the physical simulation results for all input patterns at a single parameter point.

    Attributes:
        parameter_point: The specific physical parameters (epsilon_r, lambda_tf, mu_minus)
                         used for this simulation run.
        results: The native Si(100) or Si(111) simulation result for each input pattern,
                 or None if that pattern's simulation failed.
        operational_patterns: The operational status of each input pattern.
        kink_induced_patterns: Indices of input patterns that are non-operational solely due to kinks.
        positive_charges_occurred: Indicates if pyfiction detected that positive
                                   charges could occur for this parameter point.
        error_message: An optional error message if the simulation failed before completing all input patterns.
    """

    # Allow arbitrary types, enabling the use of pyfiction's untyped objects
    model_config = ConfigDict(arbitrary_types_allowed=True)

    parameter_point: SimulationSweepPointType = Field(..., description="Parameter point used for simulation")
    results: dict[int, SimulationPointResultType | None] = Field(
        default_factory=dict, description="Simulation results per input pattern index"
    )
    operational_patterns: dict[int, OperationalStatus] = Field(
        default_factory=dict, description="Operational status per input pattern index"
    )
    kink_induced_patterns: set[int] = Field(
        default_factory=set, description="Inputs non-operational solely due to kinks"
    )
    positive_charges_occurred: bool | None = Field(
        default=None, description="Whether positive charges check was positive"
    )
    error_message: str | None = Field(default=None, description="Overall error message, if any")


class OperationalDomainResultModel(BaseModel):
    """Represents the calculated operational domain results.

    This model holds pyfiction operational_domain objects directly. This is intentional
    as the app is a GUI wrapper for mnt.pyfiction.

    Attributes:
        op_domain: The operational_domain object returned by mnt.pyfiction.
                   This object contains the parameter points and their corresponding
                   operational statuses, with temperatures when requested.
    """

    # Allow pyfiction objects (untyped C++ bindings) - intentional architectural decision
    model_config = ConfigDict(arbitrary_types_allowed=True)

    op_domain: OperationalDomainResultType = Field(
        ..., description="Operational domain obtained from a reconstruction algorithm"
    )
