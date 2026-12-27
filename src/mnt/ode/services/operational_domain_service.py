"""Compute operational status and critical temperature across a SiDB parameter sweep."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction.sidb.simulation.logic import (
    critical_temperature_domain_contour_tracing,
    critical_temperature_domain_flood_fill,
    critical_temperature_domain_grid_search,
    critical_temperature_domain_random_sampling,
    operational_domain_contour_tracing,
    operational_domain_flood_fill,
    operational_domain_grid_search,
    operational_domain_random_sampling,
    operational_domain_value_range,
)

from ..models import OperationalDomainAlgorithm, SettingsToSymbols, SweepDimension
from .gate_specification import gate_specification
from .simulation_parameters import operational_parameters, physical_parameters

if TYPE_CHECKING:
    from ..models import ApplicationSettingsModel, LayoutModel, OperationalDomainResultType


class OperationalDomainError(Exception):
    """The native operational-domain search failed."""


class OperationalDomainService:
    """Dispatch an operational or temperature search to fiction."""

    @staticmethod
    def calculate_operational_domain(
        layout_model: LayoutModel, settings: ApplicationSettingsModel
    ) -> OperationalDomainResultType:
        """Calculate the configured domain.

        Returns:
            A native domain containing operational statuses and any requested temperatures.

        Raises:
            OperationalDomainError: If the configuration or native search fails.
        """
        layout = layout_model.sidb_layout
        config = settings.operational_domain
        try:
            target = gate_specification(layout, settings.gate_function.boolean_function)
            params = operational_parameters(layout, settings, physical_parameters(settings, {}, base=2))
            axes = [
                operational_domain_value_range(
                    SettingsToSymbols.SWEEP_DIM_MAP[sweep.dimension],
                    sweep.parameter_range.min_val,
                    sweep.parameter_range.max_val,
                    sweep.parameter_range.step_size,
                )
                for sweep in (config.x_sweep, config.y_sweep, config.z_sweep)
                if sweep.dimension != SweepDimension.NONE
            ]
            if not axes:
                msg = "At least one sweep dimension is required."
                raise OperationalDomainError(msg)  # noqa: TRY301
            if config.algorithm == OperationalDomainAlgorithm.CONTOUR_TRACING and len(axes) > 2:
                msg = "Contour Tracing algorithm is not compatible with 3D sweeps."
                raise OperationalDomainError(msg)  # noqa: TRY301
            if config.algorithm == OperationalDomainAlgorithm.GRID_SEARCH:
                grid = (
                    critical_temperature_domain_grid_search
                    if config.critical_temperature
                    else operational_domain_grid_search
                )
                return grid(layout, target, sweep_dimensions=axes, **params)
            searches = {
                OperationalDomainAlgorithm.RANDOM_SAMPLING: (
                    operational_domain_random_sampling,
                    critical_temperature_domain_random_sampling,
                ),
                OperationalDomainAlgorithm.FLOOD_FILL: (
                    operational_domain_flood_fill,
                    critical_temperature_domain_flood_fill,
                ),
                OperationalDomainAlgorithm.CONTOUR_TRACING: (
                    operational_domain_contour_tracing,
                    critical_temperature_domain_contour_tracing,
                ),
            }
            if config.algorithm not in searches:
                msg = f"Unknown operational domain algorithm: {config.algorithm}"
                raise OperationalDomainError(msg)  # noqa: TRY301
            ordinary, temperature = searches[config.algorithm]
            search = temperature if config.critical_temperature else ordinary
            return search(layout, target, config.random_samples, sweep_dimensions=axes, **params)
        except OperationalDomainError:
            raise
        except Exception as exc:
            msg = f"Operational domain calculation failed: {exc}"
            raise OperationalDomainError(msg) from exc
