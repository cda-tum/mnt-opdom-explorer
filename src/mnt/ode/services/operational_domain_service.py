"""Compute operational status and critical temperature across a SiDB parameter sweep."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction.sidb.simulation import logic

from ..models import OperationalDomainAlgorithm as Algorithm
from ..models import OperationalDomainSettingsModel, SettingsToSymbols, SweepDimension
from .gate_specification import gate_specification
from .simulation_parameters import OperationalParameters, operational_parameters, physical_parameters

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..models import ApplicationSettingsModel, LayoutModel, OperationalDomainResultType


class _DomainParameters(OperationalParameters):
    sweep_dimensions: list[logic.operational_domain_value_range]
    on_progress: Callable[[str, int, int], None] | None


class _TemperatureParameters(_DomainParameters):
    confidence_level: float
    max_temperature: float


class OperationalDomainError(Exception):
    """The native operational-domain search failed."""


class OperationalDomainService:
    """Dispatch an operational or temperature search to fiction."""

    @staticmethod
    def calculate_operational_domain(
        layout_model: LayoutModel,
        settings: ApplicationSettingsModel,
        on_progress: Callable[[str, int, int], None] | None = None,
    ) -> OperationalDomainResultType:
        """Calculate the configured domain.

        Args:
            layout_model: The loaded gate.
            settings: The selected search and physics.
            on_progress: Native worker callback receiving task, completed count and total (zero if unknown).

        Returns:
            A native domain containing operational statuses and any requested temperatures.

        Raises:
            OperationalDomainError: If the configuration or native search fails.
        """
        layout = layout_model.sidb_layout
        try:
            config = OperationalDomainSettingsModel.model_validate(
                settings.operational_domain.model_dump(warnings=False)
            )
            target = gate_specification(layout, settings.gate_function.boolean_function)
            params = operational_parameters(layout, settings, physical_parameters(settings, {}, base=2))
            axes = [
                logic.operational_domain_value_range(
                    SettingsToSymbols.SWEEP_DIM_MAP[sweep.dimension],
                    sweep.parameter_range.min_val,
                    sweep.parameter_range.max_val,
                    sweep.parameter_range.step_size,
                )
                for sweep in (config.x_sweep, config.y_sweep, config.z_sweep)
                if sweep.dimension != SweepDimension.NONE
            ]
            common = _DomainParameters(**params, sweep_dimensions=axes, on_progress=on_progress)
            thermal = _TemperatureParameters(
                **common, confidence_level=config.confidence_level, max_temperature=config.max_temperature
            )
            if config.algorithm == Algorithm.GRID_SEARCH:
                if config.critical_temperature:
                    return logic.critical_temperature_domain_grid_search(layout, target, **thermal)
                return logic.operational_domain_grid_search(layout, target, **common)

            search, temperature_search = {
                Algorithm.RANDOM_SAMPLING: (
                    logic.operational_domain_random_sampling,
                    logic.critical_temperature_domain_random_sampling,
                ),
                Algorithm.ADAPTIVE_SAMPLING: (
                    logic.operational_domain_adaptive_sampling,
                    logic.critical_temperature_domain_adaptive_sampling,
                ),
                Algorithm.FLOOD_FILL: (
                    logic.operational_domain_flood_fill,
                    logic.critical_temperature_domain_flood_fill,
                ),
                Algorithm.CONTOUR_TRACING: (
                    logic.operational_domain_contour_tracing,
                    logic.critical_temperature_domain_contour_tracing,
                ),
            }[config.algorithm]
            if config.critical_temperature:
                return temperature_search(layout, target, config.random_samples, seed=config.seed, **thermal)
            return search(layout, target, config.random_samples, seed=config.seed, **common)
        except Exception as exc:
            msg = f"Operational domain calculation failed: {exc}"
            raise OperationalDomainError(msg) from exc
