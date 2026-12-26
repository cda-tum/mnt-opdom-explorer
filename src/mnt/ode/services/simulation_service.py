"""Simulate every encoded input layout at a selected parameter point."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from typing import TYPE_CHECKING

from mnt.pyfiction.sidb.simulation.analysis import can_positive_charges_occur
from mnt.pyfiction.sidb.simulation.engines import exhaustive_ground_state_simulation, quickexact, quicksim
from mnt.pyfiction.sidb.simulation.logic import (
    generate_bdl_input_pattern_layouts,
    kink_induced_non_operational_input_patterns,
    operational_input_patterns,
)

from ..models import OperationalCondition, SimulationEngine, SinglePointResult
from .gate_specification import gate_specification
from .simulation_parameters import operational_parameters, physical_parameters

if TYPE_CHECKING:
    from collections.abc import Callable

    from mnt.pyfiction.sidb import sidb_layout
    from mnt.pyfiction.sidb.simulation import sidb_simulation_result

    from ..models import ApplicationSettingsModel, LayoutModel, SimulationSweepPointType

logger = logging.getLogger(__name__)


class SimulationError(Exception):
    """The selected gate cannot be simulated."""


class SimulationService:
    """Run a point simulation inside the native worker."""

    @staticmethod
    def run_simulation_at_point(
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
        parameter_point: SimulationSweepPointType,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> SinglePointResult:
        """Calculate ground states and operationality for every input pattern.

        Returns:
            The native states and operationality for each input in pattern order.

        Raises:
            SimulationError: If the gate function or wire encoding cannot be applied.
        """
        layout = layout_model.sidb_layout
        engine = settings.physical_simulation.engine
        physics = physical_parameters(settings, parameter_point, base=2 if engine == SimulationEngine.QUICKSIM else 3)
        try:
            target = gate_specification(layout, settings.gate_function.boolean_function)
            params = operational_parameters(layout, settings, physics)
        except ValueError as exc:
            raise SimulationError(str(exc)) from exc

        positive = can_positive_charges_occur(layout, **physics)
        simulate = {
            SimulationEngine.QUICKEXACT: quickexact,
            SimulationEngine.EXGS: exhaustive_ground_state_simulation,
            SimulationEngine.QUICKSIM: quicksim,
        }[engine]
        inputs = generate_bdl_input_pattern_layouts(
            layout,
            threshold_bdl_interdistance=params["threshold_bdl_interdistance"],
            input_bdl_config=params["input_bdl_config"],
        )

        def simulate_input(index: int, pattern: sidb_layout) -> sidb_simulation_result | None:
            try:
                return simulate(pattern, **physics)
            except Exception:
                logger.exception("Simulation failed for input pattern %d at point %s", index, parameter_point)
                return None

        # ExGS releases the GIL and exhaustively enumerates states for each independent input.
        pool = ThreadPoolExecutor() if engine == SimulationEngine.EXGS else nullcontext()
        results: list[sidb_simulation_result | None] = []
        with pool as executor:
            indices = range(len(inputs))
            states = executor.map(simulate_input, indices, inputs) if executor else map(simulate_input, indices, inputs)
            for completed, state in enumerate(states, 1):
                results.append(state)
                if progress_callback:
                    progress_callback(
                        100 * completed // len(inputs), f"Simulating input pattern {completed}/{len(inputs)}..."
                    )

        operational = () if positive else operational_input_patterns(layout, target, **params)
        kinks = (
            kink_induced_non_operational_input_patterns(layout, target, **params)
            if settings.operational_domain.operational_condition == OperationalCondition.REJECT_KINKS
            else ()
        )
        return SinglePointResult(tuple(results), frozenset(operational), frozenset(kinks))
