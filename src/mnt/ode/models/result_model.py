"""Typed inputs and results shared by the GUI and native simulation services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeAlias

from mnt.pyfiction.sidb.simulation.logic import critical_temperature_domain, operational_domain

from .settings_model import SweepDimension

if TYPE_CHECKING:
    from mnt.pyfiction.sidb.simulation import sidb_simulation_result

SimulationSweepPointType: TypeAlias = dict[SweepDimension, float]
OperationalDomainResultType: TypeAlias = operational_domain | critical_temperature_domain


@dataclass(frozen=True, slots=True)
class SinglePointResult:
    """Native states in input-pattern order and the indices passing each operationality check."""

    results: tuple[sidb_simulation_result | None, ...]
    operational_patterns: frozenset[int]
    kink_induced_patterns: frozenset[int]
