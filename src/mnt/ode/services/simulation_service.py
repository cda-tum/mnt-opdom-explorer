"""Service for running SiDB simulations for a single parameter point."""

from __future__ import annotations

import concurrent.futures
import logging
import threading
from typing import TYPE_CHECKING

from mnt.pyfiction import (
    automatic_base_number_detection,
    bdl_input_iterator_100,
    bdl_input_iterator_111,
    bdl_input_iterator_params,
    can_positive_charges_occur,
    exhaustive_ground_state_simulation,
    input_bdl_configuration,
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
    InputSignalEncoding,
    LayoutModel,
    OperationalCondition,
    SettingsToSymbols,
    SiDBLayoutType,
    SimulationEngine,
    SimulationPointResultType,
    SimulationSweepPointType,
    SinglePointResult,
    SweepDimension,
)
from .gate_specification import gate_specification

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

        This method is synchronous and designed to be run in a background thread.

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

        if isinstance(layout_model.sidb_layout, sidb_100_lattice):
            bdl_iterator_type = bdl_input_iterator_100
        elif isinstance(layout_model.sidb_layout, sidb_111_lattice):
            bdl_iterator_type = bdl_input_iterator_111
        else:
            msg = "Unsupported layout type for BDL iterator."
            raise SimulationError(msg)

        try:
            target = gate_specification(layout_model.sidb_layout, settings.gate_function.boolean_function)
        except ValueError as exc:
            raise SimulationError(str(exc)) from exc

        # 1. Configure Simulation Parameters
        engine_choice = settings.physical_simulation.engine
        sim_params = sidb_simulation_parameters()
        sim_params.base = 2 if engine_choice == SimulationEngine.QUICKSIM else 3
        sim_params.epsilon_r = settings.physical_simulation.epsilon_r
        sim_params.lambda_tf = settings.physical_simulation.lambda_tf
        sim_params.mu_minus = settings.physical_simulation.mu_minus
        sim_params.epsilon_r = parameter_point.get(SweepDimension.EPSILON_R, sim_params.epsilon_r)
        sim_params.lambda_tf = parameter_point.get(SweepDimension.LAMBDA_TF, sim_params.lambda_tf)
        sim_params.mu_minus = parameter_point.get(SweepDimension.MU_MINUS, sim_params.mu_minus)
        logger.debug("Simulation parameters configured: %s", sim_params)

        # 2. Check for Positive Charges
        positive_charges = can_positive_charges_occur(layout_model.sidb_layout, sim_params)
        if positive_charges:
            logger.warning("Positive charges may occur for parameter point: %s", parameter_point)

        # 3. Configure BDL Iterator
        bdl_params = bdl_input_iterator_params()
        if settings.gate_function.input_signal_encoding == InputSignalEncoding.DISTANCE:
            bdl_params.input_bdl_config = input_bdl_configuration.PERTURBER_DISTANCE_ENCODED
        else:
            bdl_params.input_bdl_config = input_bdl_configuration.PERTURBER_ABSENCE_ENCODED

        # Instantiate iterator to get num_input_pairs.
        iterator_instance = bdl_iterator_type(layout_model.sidb_layout, bdl_params)
        num_input_patterns = 2 ** iterator_instance.num_input_pairs()
        logger.info("BDL iterator created with %d input patterns.", num_input_patterns)

        # 4. Configure Simulation Engine
        engine_func: (
            Callable[
                [
                    SiDBLayoutType,
                    quickexact_params | quicksim_params | sidb_simulation_parameters,
                ],
                SimulationPointResultType,
            ]
            | None
        ) = None
        engine_params: quickexact_params | quicksim_params | sidb_simulation_parameters | None = None

        if engine_choice == SimulationEngine.QUICKEXACT:
            engine_params = quickexact_params()
            engine_params.simulation_parameters = sim_params
            engine_params.base_number_detection = automatic_base_number_detection.ON
            engine_func = quickexact
            logger.debug("Using QuickExact engine.")
        elif engine_choice == SimulationEngine.EXGS:
            engine_params = sim_params
            engine_func = exhaustive_ground_state_simulation
            logger.debug("Using ExGS engine.")
        elif engine_choice == SimulationEngine.QUICKSIM:
            engine_params = quicksim_params()
            engine_params.simulation_parameters = sim_params
            engine_func = quicksim
            logger.debug("Using QuickSim engine.")

        if engine_func is None:
            msg = "Simulation engine function not assigned."
            raise SimulationError(msg)
        if engine_params is None:
            msg = "Simulation engine parameters not assigned."
            raise SimulationError(msg)

        # 5. Run Simulation Loop
        simulation_results: dict[int, SimulationPointResultType | None] = {}
        results_lock = threading.Lock()
        completed_simulations = 0

        def _simulate_single_pattern(pattern_idx: int) -> None:
            nonlocal completed_simulations
            try:
                bdl_iter = bdl_iterator_type(layout_model.sidb_layout, bdl_params)[pattern_idx]
                current_layout = bdl_iter.get_layout()
                sim_result: SimulationPointResultType = engine_func(current_layout, engine_params)
                with results_lock:
                    simulation_results[pattern_idx] = sim_result
                logger.debug("Simulation successful for input pattern %d.", pattern_idx)

            except Exception:
                logger.exception("Simulation failed for input pattern %d at point %s", pattern_idx, parameter_point)
                with results_lock:
                    simulation_results[pattern_idx] = None
            finally:
                with results_lock:
                    completed_simulations += 1
                    if progress_callback:
                        progress_percent = int((completed_simulations / num_input_patterns) * 100)
                        progress_message = f"Simulating input pattern {completed_simulations}/{num_input_patterns}..."
                        progress_callback(progress_percent, progress_message)

        if num_input_patterns > 0:
            with concurrent.futures.ThreadPoolExecutor() as executor:
                futures = [executor.submit(_simulate_single_pattern, i) for i in range(num_input_patterns)]
                # Wait for all futures to complete
                for future in concurrent.futures.as_completed(futures):
                    future.result()
        elif progress_callback:  # Handle case with 0 input patterns for progress
            progress_callback(100, "No input patterns to simulate.")

        # 6. Track Operational Input Patterns
        is_op_params = is_operational_params()
        is_op_params.input_bdl_iterator_params = bdl_params
        is_op_params.op_condition = SettingsToSymbols.OP_CONDITION_MAP[
            settings.operational_domain.operational_condition
        ]
        is_op_params.simulation_parameters = sim_params
        is_op_params.sim_engine = SettingsToSymbols.ENGINE_MAP[engine_choice]

        patterns = operational_input_patterns(layout_model.sidb_layout, target, is_op_params)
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

        # 6. Return Results
        return SinglePointResult(
            parameter_point=parameter_point,
            results=simulation_results,
            operational_patterns=operational_patterns,
            kink_induced_patterns=kink_induced_patterns,
            positive_charges_occurred=positive_charges,
        )
