"""Prepare NumPy samples for the Qt domain views without creating widgets."""

from __future__ import annotations

import io
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

    from ..models import OperationalDomainPlotOptions, OperationalDomainResultType

    NpFloatArray: TypeAlias = NDArray[np.float64]
    DomainColumns: TypeAlias = dict[str, NpFloatArray | NDArray[np.bool_]]


@dataclass(frozen=True, slots=True)
class Grid:
    """Source row of each verified cell, plus the outer edges in physical units."""

    rows: NDArray[np.intp]
    extent: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class DomainPlot:
    """Sampled physical coordinates in display order and the matching sweep options."""

    options: OperationalDomainPlotOptions
    x: NpFloatArray
    y: NpFloatArray
    operational: NDArray[np.bool_]
    z: NpFloatArray | None
    kelvin: NpFloatArray | None
    grid: Grid | None = None

    @property
    def temperature_range(self) -> tuple[float, float] | None:
        """Return the Kelvin scale, excluding failed samples and expanding constant values."""
        if self.kelvin is None or not self.operational.any():
            return None
        import numpy as np  # noqa: PLC0415

        values = self.kelvin[self.operational]
        low, high = float(np.min(values)), float(np.max(values))
        return (low, high) if low != high else (low - 0.5, high + 0.5)


class PlottingError(Exception):
    """The selected domain cannot be plotted."""


class OperationalDomainPlottingService:
    """Convert native results or worker archives to aligned display data."""

    @staticmethod
    def domain_arrays(domain: OperationalDomainResultType) -> DomainColumns:
        """Export sampled points in one native pass.

        Returns:
            Named physical coordinates, operational flags and optional temperatures in kelvin.
        """
        coordinates, status, *temperatures = domain.to_numpy()
        columns: DomainColumns = {}
        for i in range(domain.get_number_of_dimensions()):
            columns[domain.get_dimension(i).name.lower()] = coordinates[:, i]
        columns["operational status"] = status
        if temperatures:
            columns["critical temperature"] = temperatures[0]
        return columns

    @staticmethod
    def plot_operational_domain(
        domain: OperationalDomainResultType, plot_options: OperationalDomainPlotOptions
    ) -> DomainPlot:
        """Prepare an in-process native result directly from its arrays.

        Returns:
            A plot ready for the GUI thread.
        """
        return OperationalDomainPlottingService._plot_arrays(
            OperationalDomainPlottingService.domain_arrays(domain), plot_options
        )

    @staticmethod
    def plot_bytes(payload: bytes, plot_options: OperationalDomainPlotOptions) -> DomainPlot:
        """Read the worker's NumPy archive on the plotting thread.

        Returns:
            Samples in the requested axis order.

        Raises:
            PlottingError: If the archive cannot be read or the requested axes cannot be plotted.
        """
        import numpy as np  # noqa: PLC0415

        try:
            with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
                columns = dict(archive)
        except Exception as exc:
            msg = f"Failed to read operational domain: {exc}"
            raise PlottingError(msg) from exc
        return OperationalDomainPlottingService._plot_arrays(columns, plot_options)

    @staticmethod
    def _plot_arrays(columns: DomainColumns, options: OperationalDomainPlotOptions) -> DomainPlot:
        """Select columns by name without stacking or converting the Boolean mask to floats."""
        import numpy as np  # noqa: PLC0415

        x, y = options.x_param.name.lower(), options.y_param.name.lower()
        z = options.z_param.name.lower() if options.z_param is not None else None
        required = [x, y, "operational status"]
        if z is not None:
            required.append(z)
        missing = [name for name in required if name not in columns]
        if missing:
            msg = f"Required columns missing from data: {', '.join(missing)}"
            raise PlottingError(msg)
        status = columns["operational status"]
        if status.dtype != np.bool_ or status.ndim != 1 or any(a.shape != status.shape for a in columns.values()):
            msg = "Expected aligned sample columns and a Boolean operational status."
            raise PlottingError(msg)
        try:
            data = DomainPlot(
                options=options,
                x=np.asarray(columns[x], dtype=np.float64),
                y=np.asarray(columns[y], dtype=np.float64),
                operational=np.asarray(status, dtype=np.bool_),
                z=np.asarray(columns[z], dtype=np.float64) if z is not None else None,
                kelvin=np.asarray(columns["critical temperature"], dtype=np.float64)
                if "critical temperature" in columns
                else None,
            )
            if data.z is not None:
                return data
            return replace(data, grid=OperationalDomainPlottingService._grid(data))
        except Exception as exc:
            msg = f"Failed to plot operational domain: {exc}"
            raise PlottingError(msg) from exc

    @staticmethod
    def _grid(data: DomainPlot) -> Grid | None:
        """Index a complete linear grid only when neighboring markers would overlap."""
        import numpy as np  # noqa: PLC0415

        options = data.options
        # Marker sizes are point-plot options. Keep their meaning when a caller customizes them.
        custom_sizes = any(
            getattr(options, field) != type(options).model_fields[field].default
            for field in ("operational_marker_size", "non_operational_marker_size")
        )
        if options.x_log or options.y_log or custom_sizes or data.operational.size == 0:
            return None

        # A complete Cartesian grid contains every x in its first sample's row and every y in its column.
        # Reject scattered points before allocating a Cartesian product or sorting the whole dataset.
        xs, ys = data.x, data.y
        has_temperature = data.kelvin is not None
        row, column = ys == ys[0], xs == xs[0]
        nx, ny = np.count_nonzero(row), np.count_nonzero(column)
        if min(nx, ny) < 2 or nx * ny != xs.size:
            return None
        x, y = np.sort(xs[row]), np.sort(ys[column])
        dx, dy = (x[-1] - x[0]) / (nx - 1), (y[-1] - y[0]) / (ny - 1)
        if not (0 < dx < np.inf and 0 < dy < np.inf):
            return None
        if not (np.allclose(np.diff(x), dx, atol=0) and np.allclose(np.diff(y), dy, atol=0)):
            return None
        x_span = np.ptp(options.x_range) if options.x_range else x[-1] - x[0]
        y_span = np.ptp(options.y_range) if options.y_range else y[-1] - y[0]
        marker_size = np.sqrt(options.operational_marker_size) if has_temperature else options.operational_marker_size
        marker_px = max(marker_size, options.non_operational_marker_size) * options.figure_dpi / 72
        # Use the same nominal 496 x 370 logical-pixel data area across resizes.
        if dx * 496 > x_span * marker_px or dy * 370 > y_span * marker_px:
            return None
        if (x[0], x[-1], y[0], y[-1]) != (np.min(xs), np.max(xs), np.min(ys), np.max(ys)):
            return None
        x_index = np.rint((xs - x[0]) / dx).astype(np.intp)
        y_index = np.rint((ys - y[0]) / dy).astype(np.intp)
        # Verify the exact coordinates and uniqueness: duplicates must never fill in missing measurements.
        if not (np.array_equal(x[x_index], xs) and np.array_equal(y[y_index], ys)):
            return None
        cells = y_index * nx + x_index
        rows = np.full(xs.size, -1, dtype=np.intp)
        rows[cells] = np.arange(xs.size)
        if np.min(rows) < 0:
            return None
        return Grid(rows.reshape(ny, nx), (x[0] - dx / 2, x[-1] + dx / 2, y[0] - dy / 2, y[-1] + dy / 2))
