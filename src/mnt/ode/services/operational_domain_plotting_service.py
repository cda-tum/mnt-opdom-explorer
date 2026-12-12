"""Service for generating plots of operational domain results."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from math import sqrt
from typing import TYPE_CHECKING, ClassVar, TypeAlias, cast

from ..models import OperationalDomainPlotOptions, SweepDimension

if TYPE_CHECKING:
    from collections.abc import Mapping

    import numpy as np
    from matplotlib.axes import Axes
    from matplotlib.collections import PathCollection
    from matplotlib.figure import Figure
    from matplotlib.image import AxesImage
    from mpl_toolkits.mplot3d.axis3d import Axis
    from numpy.typing import NDArray

    from ..models import OperationalDomainResultType

    NpFloatArray: TypeAlias = NDArray[np.float64]
    DomainColumns: TypeAlias = dict[str, NpFloatArray | NDArray[np.bool_]]

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _Samples:
    """Aligned columns in display order, containing only sampled points."""

    x: NpFloatArray
    y: NpFloatArray
    operational: NDArray[np.bool_]
    z: NpFloatArray | None
    kelvin: NpFloatArray | None


class PlottingError(Exception):
    """Custom exception for errors during plotting."""


class OperationalDomainPlottingService:
    """Generates Matplotlib plots for operational domain results."""

    _LATEX_LABELS: ClassVar[Mapping[SweepDimension, str]] = {
        SweepDimension.EPSILON_R: r"$\epsilon_r$",
        SweepDimension.LAMBDA_TF: r"$\lambda_{\text{TF}}$ [nm]",
        SweepDimension.MU_MINUS: r"$\mu_{-}$ [eV]",
    }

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
    ) -> Figure:
        """Plot an in-process native result directly from its arrays.

        Returns:
            The operational or temperature figure.
        """
        return OperationalDomainPlottingService._plot_arrays(
            OperationalDomainPlottingService.domain_arrays(domain), plot_options
        )

    @staticmethod
    def plot_bytes(payload: bytes, plot_options: OperationalDomainPlotOptions) -> Figure:
        """Render the worker's NumPy archive on the plotting thread.

        Returns:
            A figure in the requested axis order.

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
    def _plot_arrays(columns: DomainColumns, options: OperationalDomainPlotOptions) -> Figure:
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
            data = _Samples(
                x=np.asarray(columns[x], dtype=np.float64),
                y=np.asarray(columns[y], dtype=np.float64),
                operational=np.asarray(status, dtype=np.bool_),
                z=np.asarray(columns[z], dtype=np.float64) if z is not None else None,
                kelvin=np.asarray(columns["critical temperature"], dtype=np.float64)
                if "critical temperature" in columns
                else None,
            )
            return OperationalDomainPlottingService._generate_plot_figure(data, options)
        except Exception as exc:
            msg = f"Failed to plot operational domain: {exc}"
            raise PlottingError(msg) from exc

    @staticmethod
    def _calculate_colors(
        y_values: NpFloatArray, z_values: NpFloatArray, options: OperationalDomainPlotOptions
    ) -> NpFloatArray:
        """Calculate colors for the 3D scatter plot based on Y and Z values.

        Args:
            y_values: Y-axis values.
            z_values: Z-axis values.
            options: Plotting options containing start/end colors.

        Returns:
            An ndarray of RGB colors for each data point.
        """
        import matplotlib.colors as mcolors  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415

        y_values, z_values = np.abs(y_values), np.abs(z_values)
        y_range, z_range = np.ptp(y_values), np.ptp(z_values)

        y_normalized = (y_values - y_values.min()) / y_range if y_range > 0 else np.zeros_like(y_values)
        z_normalized = (z_values - z_values.min()) / z_range if z_range > 0 else np.zeros_like(z_values)

        try:
            color_start = np.array(mcolors.to_rgb(options.three_d_color_start))
            color_end = np.array(mcolors.to_rgb(options.three_d_color_end))
        except ValueError as e:
            logger.warning("Invalid color format in plot options, using defaults: %s", e)
            color_start = np.array([128, 26, 153]) / 255
            color_end = np.array([255, 0, 0]) / 255

        colors = color_start * (1 - z_normalized[:, np.newaxis]) + color_end * y_normalized[:, np.newaxis]

        return np.clip(colors, 0, 1)

    @staticmethod
    def _grid_image(ax: Axes, data: _Samples, options: OperationalDomainPlotOptions) -> AxesImage | None:
        """Color the cell centered on each sample when markers overlap on a complete uniform linear grid."""
        import numpy as np  # noqa: PLC0415
        from matplotlib import colormaps  # noqa: PLC0415
        from matplotlib.colors import ListedColormap, to_rgba  # noqa: PLC0415

        # Marker sizes are point-plot options. Keep their meaning when a caller customizes them.
        custom_sizes = any(
            getattr(options, field) != OperationalDomainPlotOptions.model_fields[field].default
            for field in ("operational_marker_size", "non_operational_marker_size")
        )
        if options.x_log or options.y_log or custom_sizes or data.operational.size == 0:
            return None

        # A complete Cartesian grid contains every x in its first sample's row and every y in its column.
        # Reject scattered points before allocating a Cartesian product or sorting the whole dataset.
        xs, ys, status = data.x, data.y, data.operational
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
        if dx * ax.bbox.width > x_span * marker_px or dy * ax.bbox.height > y_span * marker_px:
            return None
        if (x[0], x[-1], y[0], y[-1]) != (np.min(xs), np.max(xs), np.min(ys), np.max(ys)):
            return None
        x_index = np.rint((xs - x[0]) / dx).astype(np.intp)
        y_index = np.rint((ys - y[0]) / dy).astype(np.intp)
        # Verify the exact coordinates and uniqueness: duplicates must never fill in missing measurements.
        if not (np.array_equal(x[x_index], xs) and np.array_equal(y[y_index], ys)):
            return None
        cells = y_index * nx + x_index
        occupied = np.zeros(xs.size, dtype=bool)
        occupied[cells] = True
        if not np.all(occupied):
            return None
        non_operational = (
            to_rgba(options.non_operational_marker_color, options.non_operational_marker_alpha)
            if options.include_non_operational
            else "none"
        )
        values = np.empty((ny, nx), dtype=float if has_temperature else np.uint8)
        if data.kelvin is not None:
            if not np.all(np.isfinite(data.kelvin[status])):
                return None
            values.flat[cells] = np.where(status, data.kelvin, np.nan)
            cmap = colormaps["viridis"].with_extremes(bad=non_operational)
        else:
            values.flat[cells] = status
            cmap = ListedColormap([non_operational, options.operational_marker_color])
        return ax.imshow(
            values,
            extent=(x[0] - dx / 2, x[-1] + dx / 2, y[0] - dy / 2, y[-1] + dy / 2),
            origin="lower",
            aspect="auto",
            interpolation="nearest",
            # Reduce to screen resolution before allocating RGBA for a dense grid.
            interpolation_stage="data",
            cmap=cmap,
            vmin=None if has_temperature else 0,
            vmax=None if has_temperature else 1,
        )

    @staticmethod
    def _generate_plot_figure(data: _Samples, plot_options: OperationalDomainPlotOptions) -> Figure:
        """Plot sample columns in the user's axis order, followed by any depth and temperature data."""
        import numpy as np  # noqa: PLC0415
        from matplotlib.figure import Figure  # noqa: PLC0415

        has_temperature = data.kelvin is not None
        bg_color = plot_options.background_color
        axes_color = plot_options.axes_color
        label_color = plot_options.label_color
        title_color = plot_options.title_color

        fig = Figure(dpi=plot_options.figure_dpi, facecolor=bg_color)
        ax: Axes
        if plot_options.z_param is not None:
            ax_3d = fig.add_subplot(111, projection="3d", facecolor=bg_color)
            ax = ax_3d
            if plot_options.z_range:
                ax_3d.set_zlim(*plot_options.z_range)
                ax_3d.get_zaxis().set_ticks(np.linspace(plot_options.z_range[0], plot_options.z_range[1], 6))
            if plot_options.z_param is not None:
                ax_3d.set_zlabel(
                    OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.z_param, f"{plot_options.z_param}"),
                    rotation=90,
                    color=label_color,
                )
                ax_3d.get_zaxis().set_rotate_label(False)
            ax_3d.view_init(elev=30, azim=45)
        else:
            ax_3d = None
            ax = fig.add_subplot(111, facecolor=bg_color)

        if plot_options.x_range:
            ax.set_xticks(np.linspace(*plot_options.x_range, 6))
            ax.set_xlim(*plot_options.x_range)
        if plot_options.y_range:
            ax.set_yticks(np.linspace(*plot_options.y_range, 6))
            ax.set_ylim(*plot_options.y_range)

        # Set axes (spines and ticks) color
        for spine in ax.spines.values():
            spine.set_color(axes_color)
        ax.tick_params(colors=axes_color, which="both")
        if ax_3d is not None:
            # Axes3D replaces the inherited X and Y axis attributes with 3D axes.
            z_axis = ax_3d.get_zaxis()
            for axis in (cast("Axis", ax_3d.xaxis), cast("Axis", ax_3d.yaxis), z_axis):
                axis.line.set_color(axes_color)

        # Set axis labels
        ax.set_xlabel(
            OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.x_param, f"{plot_options.x_param}"),
            color=label_color,
        )
        ax.set_ylabel(
            OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.y_param, f"{plot_options.y_param}"),
            color=label_color,
        )

        if plot_options.x_log:
            ax.set_xscale("log")
        if plot_options.y_log:
            ax.set_yscale("log")
        if ax_3d is not None and plot_options.z_log:
            ax_3d.set_zscale("log")

        image = OperationalDomainPlottingService._grid_image(ax, data, plot_options) if ax_3d is None else None
        if image is None:
            points = OperationalDomainPlottingService._draw_points(ax, data, plot_options)
        else:
            points = image if has_temperature and np.any(data.operational) else None
            if plot_options.show_legend and not has_temperature:
                # Empty artists provide the same status legend as the individual samples.
                ax.plot([], [], "s", color=plot_options.operational_marker_color, label="Operational")
                if plot_options.include_non_operational:
                    ax.plot(
                        [],
                        [],
                        "s",
                        color=plot_options.non_operational_marker_color,
                        alpha=plot_options.non_operational_marker_alpha,
                        label="Non-Operational",
                    )

        if points is not None:
            colorbar = fig.colorbar(points, ax=ax)
            colorbar.set_label("Critical temperature (K)", color=label_color)
            colorbar.ax.tick_params(colors=axes_color)
        if plot_options.show_legend and not has_temperature:
            ax.legend(loc="upper left")
        if plot_options.title:
            ax.set_title(plot_options.title, color=title_color)

        return fig

    @staticmethod
    def _draw_points(ax: Axes, data: _Samples, plot_options: OperationalDomainPlotOptions) -> PathCollection | None:
        """Draw individual samples and return the temperature scatter for its Kelvin scale."""
        from matplotlib import rcParams  # noqa: PLC0415

        # The default outline is the same color as the fill. Draw a single disk
        # of the same outer diameter. Scatter takes areas, plot takes diameters.
        def scatter_area(size: int) -> float:
            return (sqrt(size) + rcParams["patch.linewidth"]) ** 2 if size else 0.0

        def diameter(size: int) -> float:
            return size + rcParams["lines.markeredgewidth"] if size else 0.0

        operational = data.operational
        x_op, y_op = data.x[operational], data.y[operational]
        z_op = data.z[operational] if data.z is not None else None
        temperatures = data.kelvin[operational] if data.kelvin is not None else None
        points = None
        if temperatures is not None:
            if temperatures.size:
                size = scatter_area(plot_options.operational_marker_size)
                if z_op is None:
                    points = ax.scatter(x_op, y_op, c=temperatures, cmap="viridis", s=size, linewidths=0)
                else:
                    points = ax.scatter(x_op, y_op, zs=z_op, c=temperatures, cmap="viridis", s=size, linewidths=0)
        elif z_op is not None:
            colors = (
                OperationalDomainPlottingService._calculate_colors(y_op, z_op, plot_options)
                if plot_options.three_d_color_by_coords and z_op.size
                else plot_options.operational_marker_color
            )
            ax.scatter(
                x_op,
                y_op,
                zs=z_op,
                c=colors,
                s=scatter_area(plot_options.operational_marker_size),
                linewidths=0,
                label="Operational",
            )
        else:
            ax.plot(
                x_op,
                y_op,
                "o",
                color=plot_options.operational_marker_color,
                markersize=diameter(plot_options.operational_marker_size),
                markeredgewidth=0,
                label="Operational",
            )
        if plot_options.include_non_operational and (z_op is None or temperatures is not None):
            failed = ~operational
            x_non_op, y_non_op = data.x[failed], data.y[failed]
            if data.z is None:
                ax.plot(
                    x_non_op,
                    y_non_op,
                    "o",
                    color=plot_options.non_operational_marker_color,
                    markersize=diameter(plot_options.non_operational_marker_size),
                    markeredgewidth=0,
                    alpha=plot_options.non_operational_marker_alpha,
                    label="Non-Operational",
                )
            elif x_non_op.size:
                ax.scatter(
                    x_non_op,
                    y_non_op,
                    zs=data.z[failed],
                    color=plot_options.non_operational_marker_color,
                    s=scatter_area(plot_options.non_operational_marker_size),
                    linewidths=0,
                    alpha=plot_options.non_operational_marker_alpha,
                )

        return points
