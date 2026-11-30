"""Service for calculating the operational domain of SiDB layouts."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from mnt.pyfiction import (
    bdl_input_iterator_params,
    critical_temperature_domain_contour_tracing,
    critical_temperature_domain_flood_fill,
    critical_temperature_domain_grid_search,
    critical_temperature_domain_random_sampling,
    is_operational_params,
    operational_domain_contour_tracing,
    operational_domain_flood_fill,
    operational_domain_grid_search,
    operational_domain_params,
    operational_domain_random_sampling,
    operational_domain_stats,
    operational_domain_value_range,
    sidb_simulation_parameters,
)

from ..models import (
    ApplicationSettingsModel,
    OperationalDomainAlgorithm,
    OperationalDomainResultModel,
    SettingsToSymbols,
    SiDBLayoutType,
    SweepDimension,
)
from .gate_specification import gate_specification

if TYPE_CHECKING:
    from mnt.ode.models import LayoutModel

logger = logging.getLogger(__name__)


class OperationalDomainError(Exception):
    """Custom exception for errors during operational domain calculation."""


class OperationalDomainService:
    """Calculates the operational domain using mnt.pyfiction."""

    @staticmethod
    def calculate_operational_domain(
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
    ) -> OperationalDomainResultModel:
        """Calculates the operational domain for the given layout and settings.

        Args:
            layout_model: The layout model containing the SiDB layout.
            settings: The application settings specifying simulation and sweep parameters.

        Returns:
            An OperationalDomainResultModel containing the pyfiction.operational_domain
            object.

        Raises:
            OperationalDomainError: If configuration is invalid or calculation fails.
        """
        logger.info("Starting operational domain calculation...")

        if layout_model.sidb_layout is None:
            msg = "Layout object is missing in LayoutModel."
            raise OperationalDomainError(msg)

        lyt: SiDBLayoutType = layout_model.sidb_layout
        op_dom_settings = settings.operational_domain
        phys_sim_settings = settings.physical_simulation
        gate_func_settings = settings.gate_function

        try:
            # 1. Configure Simulation Parameters
            sim_params = sidb_simulation_parameters()
            sim_params.base = 2
            sim_params.epsilon_r = phys_sim_settings.epsilon_r
            sim_params.mu_minus = phys_sim_settings.mu_minus
            sim_params.lambda_tf = phys_sim_settings.lambda_tf

            # 2. Configure BDL Input Parameters
            bdl_input_params = bdl_input_iterator_params()
            bdl_input_params.input_bdl_config = SettingsToSymbols.BDL_ENCODING_MAP.get(
                gate_func_settings.input_signal_encoding
            )
            if bdl_input_params.input_bdl_config is None:
                msg = f"Invalid BDL input encoding: {gate_func_settings.input_signal_encoding}"
                raise OperationalDomainError(msg)  # noqa: TRY301 - Raising here is clear

            # 3. Configure Operationality Parameters
            is_op_params = is_operational_params()
            is_op_params.input_bdl_iterator_params = bdl_input_params
            is_op_params.op_condition = SettingsToSymbols.OP_CONDITION_MAP.get(op_dom_settings.operational_condition)
            is_op_params.simulation_parameters = sim_params
            is_op_params.sim_engine = SettingsToSymbols.ENGINE_MAP.get(phys_sim_settings.engine)

            if is_op_params.op_condition is None:
                msg = f"Invalid operational condition: {op_dom_settings.operational_condition}"
                raise OperationalDomainError(msg)  # noqa: TRY301 - Raising here is clear
            if is_op_params.sim_engine is None:
                msg = f"Invalid simulation engine: {phys_sim_settings.engine}"
                raise OperationalDomainError(msg)  # noqa: TRY301 - Raising here is clear

            # 4. Configure Operational Domain Parameters
            op_domain_params = operational_domain_params()
            op_domain_params.operational_params = is_op_params

            # 5. Configure Sweep Dimensions
            sweep_dimensions: list[operational_domain_value_range] = []
            for sweep_model in [op_dom_settings.x_sweep, op_dom_settings.y_sweep, op_dom_settings.z_sweep]:
                if sweep_model.dimension != SweepDimension.NONE:
                    fiction_dim = SettingsToSymbols.SWEEP_DIM_MAP.get(sweep_model.dimension)
                    if fiction_dim is None:
                        msg = f"Invalid sweep dimension: {sweep_model.dimension}"
                        raise OperationalDomainError(msg)  # noqa: TRY301 - Raising here is clear

                    dim_range = operational_domain_value_range(fiction_dim)
                    dim_range.min = sweep_model.parameter_range.min_val
                    dim_range.max = sweep_model.parameter_range.max_val
                    dim_range.step = sweep_model.parameter_range.step_size
                    sweep_dimensions.append(dim_range)

            if not sweep_dimensions or len(sweep_dimensions) > 3:
                msg = f"Invalid number of sweep dimensions: {len(sweep_dimensions)}. Must be 1, 2, or 3."
                raise OperationalDomainError(msg)  # noqa: TRY301 - Raising here is clear

            op_domain_params.sweep_dimensions = sweep_dimensions

            # 6. Get Target Boolean Function (Truth Table)
            target_tts = gate_specification(lyt, gate_func_settings.boolean_function)

            # 7. Select and Run Algorithm
            # Assignment to the settings model can supply an unvalidated algorithm name.
            algo: str = op_dom_settings.algorithm
            random_samples = op_dom_settings.random_samples
            op_domain_stats = operational_domain_stats()

            if algo == OperationalDomainAlgorithm.CONTOUR_TRACING and len(sweep_dimensions) > 2:
                msg = "Contour Tracing algorithm is not compatible with 3D sweeps."
                raise OperationalDomainError(msg)  # noqa: TRY301

            logger.info("Calling mnt.pyfiction domain search (%s)...", algo)
            temperature = op_dom_settings.critical_temperature
            samples = (random_samples,) if algo != OperationalDomainAlgorithm.GRID_SEARCH else ()
            if algo == OperationalDomainAlgorithm.GRID_SEARCH:
                search = critical_temperature_domain_grid_search if temperature else operational_domain_grid_search
            elif algo == OperationalDomainAlgorithm.RANDOM_SAMPLING:
                search = (
                    critical_temperature_domain_random_sampling if temperature else operational_domain_random_sampling
                )
            elif algo == OperationalDomainAlgorithm.FLOOD_FILL:
                search = critical_temperature_domain_flood_fill if temperature else operational_domain_flood_fill
            elif algo == OperationalDomainAlgorithm.CONTOUR_TRACING:
                search = (
                    critical_temperature_domain_contour_tracing if temperature else operational_domain_contour_tracing
                )
            else:
                msg = f"Unknown operational domain algorithm: {algo}"
                raise OperationalDomainError(msg)  # noqa: TRY301
            op_domain_result = search(lyt, target_tts, *samples, op_domain_params, op_domain_stats)

            msg = (
                f"Operational domain calculation completed: "
                f"{op_domain_stats.num_evaluated_parameter_combinations} parameter combinations evaluated, "
                f"{op_domain_stats.num_simulator_invocations} simulation engine calls."
            )
            logger.info(msg)
            result = OperationalDomainResultModel(op_domain=op_domain_result)

        except Exception as e:
            logger.exception("Error during operational domain calculation.")
            msg = f"Operational domain calculation failed: {e}"
            raise OperationalDomainError(msg) from e
        else:
            return result
