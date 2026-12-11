"""Service for running SiDB simulations for a single parameter point."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from mnt.pyfiction import (
    automatic_base_number_detection,
    bdl_input_iterator_100,
    bdl_input_iterator_111,
    can_positive_charges_occur,
    exhaustive_ground_state_simulation,
    is_operational_params,
    kink_induced_non_operational_input_patterns,
    operational_input_patterns,
    operational_status,
    quickexact,
    quickexact_params,
    quicksim,
    quicksim_params,
    sidb_100_lattice,
    sidb_111_lattice,
    sidb_simulation_parameters,
)

from ..models import (
    ApplicationSettingsModel,
    LayoutModel,
    OperationalCondition,
    SettingsToSymbols,
    SimulationEngine,
    SimulationPointResultType,
    SimulationSweepPointType,
    SinglePointResult,
    SweepDimension,
)
from .gate_specification import gate_specification, input_iterator_params

if TYPE_CHECKING:
    from collections.abc import Callable


logger = logging.getLogger(__name__)


class SimulationError(Exception):
    """Custom exception for errors during simulation."""


class SimulationService:
    """Handles running simulations for a single parameter point."""

    @staticmethod
    def run_simulation_at_point(
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
        parameter_point: SimulationSweepPointType,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> SinglePointResult:
        """Runs simulations for all input patterns at a single parameter point.

        Args:
            layout_model: The layout model containing the base SiDB layout.
            settings: The application settings containing simulation parameters.
            parameter_point: The specific parameter values (epsilon_r, lambda_tf, mu_minus)
                             for this simulation run.
            progress_callback: An optional callback function to report progress (percentage, message).

        Returns:
            A SinglePointResult object containing the results and status.

        Raises:
            SimulationError: If the simulation engine function is not assigned or layout type is unsupported.
        """
        logger.info("Starting simulation for parameter point: %s", parameter_point)

        if layout_model.sidb_layout is None:
            msg = "Layout object is missing in LayoutModel."
            raise SimulationError(msg)

        if isinstance(layout_model.sidb_layout, sidb_100_lattice):
            bdl_iterator_type = bdl_input_iterator_100
        elif isinstance(layout_model.sidb_layout, sidb_111_lattice):
            bdl_iterator_type = bdl_input_iterator_111
        else:
            msg = "Unsupported layout type for BDL iterator."
            raise SimulationError(msg)

        try:
            target = gate_specification(layout_model.sidb_layout, settings.gate_function.boolean_function)
            bdl_params = input_iterator_params(layout_model.sidb_layout, settings.gate_function.input_signal_encoding)
        except ValueError as exc:
            raise SimulationError(str(exc)) from exc

        physical = settings.physical_simulation
        engine_choice = physical.engine
        sim_params = sidb_simulation_parameters()
        sim_params.base = 2 if engine_choice == SimulationEngine.QUICKSIM else 3
        sim_params.epsilon_r = parameter_point.get(SweepDimension.EPSILON_R, physical.epsilon_r)
        sim_params.lambda_tf = parameter_point.get(SweepDimension.LAMBDA_TF, physical.lambda_tf)
        sim_params.mu_minus = parameter_point.get(SweepDimension.MU_MINUS, physical.mu_minus)

        positive_charges = can_positive_charges_occur(layout_model.sidb_layout, sim_params)
        if positive_charges:
            logger.warning("Positive charges may occur for parameter point: %s", parameter_point)

        iterator = bdl_iterator_type(layout_model.sidb_layout, bdl_params)
        num_input_patterns = 2 ** iterator.num_input_pairs()

        if engine_choice == SimulationEngine.QUICKEXACT:
            engine_params = quickexact_params()
            engine_params.simulation_parameters = sim_params
            engine_params.base_number_detection = automatic_base_number_detection.ON
            engine_func = quickexact
        elif engine_choice == SimulationEngine.EXGS:
            engine_params = sim_params
            engine_func = exhaustive_ground_state_simulation
        elif engine_choice == SimulationEngine.QUICKSIM:
            engine_params = quicksim_params()
            engine_params.simulation_parameters = sim_params
            engine_func = quicksim
        else:
            msg = f"Unsupported simulation engine: {engine_choice}"
            raise SimulationError(msg)

        simulation_results: dict[int, SimulationPointResultType | None] = {}
        for index in range(num_input_patterns):
            try:
                # fiction 0.8.0 ground states share their input layout; advancing the iterator changes its sites.
                pattern_layout = iterator[index].get_layout().clone()
                simulation_results[index] = engine_func(pattern_layout, engine_params)
            except Exception:
                logger.exception("Simulation failed for input pattern %d at point %s", index, parameter_point)
                simulation_results[index] = None
            if progress_callback:
                completed = index + 1
                progress_callback(
                    100 * completed // num_input_patterns,
                    f"Simulating input pattern {completed}/{num_input_patterns}...",
                )

        is_op_params = is_operational_params()
        is_op_params.input_bdl_iterator_params = bdl_params
        is_op_params.op_condition = SettingsToSymbols.OP_CONDITION_MAP[
            settings.operational_domain.operational_condition
        ]
        is_op_params.simulation_parameters = sim_params
        is_op_params.sim_engine = SettingsToSymbols.ENGINE_MAP[engine_choice]

        patterns = (
            set() if positive_charges else operational_input_patterns(layout_model.sidb_layout, target, is_op_params)
        )
        kink_induced_patterns = (
            kink_induced_non_operational_input_patterns(layout_model.sidb_layout, target, is_op_params)
            if settings.operational_domain.operational_condition == OperationalCondition.REJECT_KINKS
            else set()
        )
        operational_patterns = {
            i: operational_status.OPERATIONAL if i in patterns else operational_status.NON_OPERATIONAL
            for i in range(num_input_patterns)
        }

        logger.info("Finished all simulations for parameter point: %s", parameter_point)

        return SinglePointResult(
            parameter_point=parameter_point,
            results=simulation_results,
            operational_patterns=operational_patterns,
            kink_induced_patterns=kink_induced_patterns,
            positive_charges_occurred=positive_charges,
        )
