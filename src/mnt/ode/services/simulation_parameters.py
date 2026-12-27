"""Translate saved settings and sweep overrides to fiction's native keyword arguments."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

from ..models import SettingsToSymbols, SweepDimension
from .gate_specification import input_wire_threshold

if TYPE_CHECKING:
    from mnt.pyfiction.sidb import sidb_layout
    from mnt.pyfiction.sidb.simulation import sidb_simulation_engine
    from mnt.pyfiction.sidb.simulation.logic import input_bdl_configuration, operational_condition

    from ..models import ApplicationSettingsModel, SimulationSweepPointType


class PhysicalParameters(TypedDict):
    """Physics shared by point simulation and operationality checks."""

    base: int
    mu_minus: float
    epsilon_r: float
    lambda_tf: float


class OperationalParameters(PhysicalParameters):
    """Additional parameters describing the gate and how to classify a sample."""

    sim_engine: sidb_simulation_engine
    op_condition: operational_condition
    threshold_bdl_interdistance: float
    input_bdl_config: input_bdl_configuration


def physical_parameters(
    settings: ApplicationSettingsModel, point: SimulationSweepPointType, *, base: int
) -> PhysicalParameters:
    """Build the engine arguments for this sweep point.

    Returns:
        Selected energies, dielectric constant, screening distance and simulation base.
    """
    physical = settings.physical_simulation
    return PhysicalParameters(
        base=base,
        epsilon_r=point.get(SweepDimension.EPSILON_R, physical.epsilon_r),
        lambda_tf=point.get(SweepDimension.LAMBDA_TF, physical.lambda_tf),
        mu_minus=point.get(SweepDimension.MU_MINUS, physical.mu_minus),
    )


def operational_parameters(
    layout: sidb_layout, settings: ApplicationSettingsModel, physics: PhysicalParameters
) -> OperationalParameters:
    """Build the operationality arguments for domain and individual input checks.

    Returns:
        The selected physics, engine, wire encoding and operational condition.
    """
    return OperationalParameters(
        **physics,
        sim_engine=SettingsToSymbols.ENGINE_MAP[settings.physical_simulation.engine],
        op_condition=SettingsToSymbols.OP_CONDITION_MAP[settings.operational_domain.operational_condition],
        threshold_bdl_interdistance=input_wire_threshold(layout),
        input_bdl_config=SettingsToSymbols.BDL_ENCODING_MAP[settings.gate_function.input_signal_encoding],
    )
