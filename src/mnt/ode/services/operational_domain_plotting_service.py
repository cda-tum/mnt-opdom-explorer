"""Service for generating plots of operational domain results."""

from __future__ import annotations

import csv
import io
import logging
from itertools import chain
from typing import TYPE_CHECKING, ClassVar, TypeAlias, cast

from mnt.pyfiction.sidb.simulation.io import (
    write_critical_temperature_domain_to_string,
    write_operational_domain_to_string,
)
from mnt.pyfiction.sidb.simulation.logic import critical_temperature_domain, operational_domain

from ..models import OperationalDomainPlotOptions, SweepDimension

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    import numpy as np
    from matplotlib.axes import Axes
    from matplotlib.collections import PathCollection
    from matplotlib.figure import Figure
    from matplotlib.image import AxesImage
    from mpl_toolkits.mplot3d.axis3d import Axis
    from numpy.typing import NDArray

    from ..models import OperationalDomainResultType

    NpFloatArray: TypeAlias = NDArray[np.float64]

logger = logging.getLogger(__name__)

# Below this size CSV is cheaper than importing NumPy in a fresh simulation process.
_NUMPY_THRESHOLD = 65_536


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
    def domain_csv(domain: OperationalDomainResultType) -> str:
        """Serialize a native domain using fiction's numeric operational status tags.

        Returns:
            A CSV string including its sweep headers and any critical temperatures.
        """
        if isinstance(domain, critical_temperature_domain):
            return write_critical_temperature_domain_to_string(domain)
        return write_operational_domain_to_string(domain)

    @staticmethod
    def domain_bytes(domain: OperationalDomainResultType) -> bytes:
        """Encode a worker result, keeping only sampled points in either format.

        Returns:
            Named NumPy arrays for large status domains, otherwise fiction's UTF-8 CSV.
        """
        if not isinstance(domain, operational_domain) or len(domain) < _NUMPY_THRESHOLD:
            return OperationalDomainPlottingService.domain_csv(domain).encode()
        import numpy as np  # noqa: PLC0415 - Avoid NumPy startup for short jobs.

        coordinates, status = domain.to_numpy()
        columns = {domain.get_dimension(i).name.lower(): values for i, values in enumerate(coordinates.T)}
        columns["operational status"] = status
        buffer = io.BytesIO()
        np.savez(buffer, allow_pickle=False, **columns)
        return buffer.getvalue()

    @staticmethod
    def plot_operational_domain(
        domain: OperationalDomainResultType, plot_options: OperationalDomainPlotOptions
    ) -> Figure:
        """Plot an in-process native result.

        Returns:
            The operational or temperature figure.
        """
        data = OperationalDomainPlottingService.domain_bytes(domain)
        return OperationalDomainPlottingService.plot_bytes(data, plot_options)

    @staticmethod
    def _columns(options: OperationalDomainPlotOptions) -> list[str]:
        names = [options.x_param.name.lower(), options.y_param.name.lower(), "operational status"]
        if options.z_param is not None:
            names.append(options.z_param.name.lower())
        return names

    @staticmethod
    def plot_bytes(payload: bytes, plot_options: OperationalDomainPlotOptions) -> Figure:
        """Render a worker result on the plotting thread.

        Returns:
            A figure in the requested axis order.
        """
        if not payload.startswith(b"PK\x03\x04"):  # NPZ is a ZIP archive.
            return OperationalDomainPlottingService.plot_csv(payload, plot_options)
        import numpy as np  # noqa: PLC0415

        with np.load(io.BytesIO(payload), allow_pickle=False) as arrays:
            data = np.vstack([arrays[name] for name in OperationalDomainPlottingService._columns(plot_options)])
        return OperationalDomainPlottingService._generate_plot_figure(data, plot_options, has_temperature=False)

    @staticmethod
    def plot_csv(source: bytes | Path, plot_options: OperationalDomainPlotOptions) -> Figure:
        """Render a CSV returned by the simulation worker or exported locally.

        Returns:
            A 2D or 3D figure without a GUI canvas manager.

        Raises:
            PlottingError: If the CSV cannot be parsed or the requested axes cannot be plotted.
        """
        import numpy as np  # noqa: PLC0415 - A domain worker only needs the native CSV writer.

        try:
            requested = OperationalDomainPlottingService._columns(plot_options)
            with (
                io.TextIOWrapper(io.BytesIO(source), encoding="utf-8-sig", newline="")
                if isinstance(source, bytes)
                else source.open(encoding="utf-8-sig", newline="")
            ) as stream:
                header = next(csv.reader(stream), [])
                if not header:
                    msg = "No columns to parse"
                    raise PlottingError(msg)  # noqa: TRY301
                missing = [name for name in requested if name not in header]
                if missing:
                    msg = f"Required columns missing from data: {', '.join(missing)}"
                    raise PlottingError(msg)  # noqa: TRY301
                has_temperature = "critical temperature" in header
                if has_temperature:
                    requested.append("critical temperature")
                indices = [header.index(name) for name in requested]
                first = next((line for line in stream if line.strip()), None)
                data = (
                    np.loadtxt(
                        chain((first,), stream), delimiter=",", usecols=indices, ndmin=2, comments=None, quotechar='"'
                    ).T
                    if first is not None
                    else np.empty((len(indices), 0))
                )
            figure = OperationalDomainPlottingService._generate_plot_figure(
                data, plot_options, has_temperature=has_temperature
            )
        except PlottingError:
            raise
        except Exception as exc:
            msg = f"Failed to plot operational domain: {exc}"
            raise PlottingError(msg) from exc
        else:
            return figure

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
    def _grid_image(
        ax: Axes, data: NpFloatArray, options: OperationalDomainPlotOptions, *, has_temperature: bool
    ) -> AxesImage | None:
        """Color the cell centered on each sample when markers overlap on a complete uniform linear grid."""
        import numpy as np  # noqa: PLC0415
        from matplotlib import colormaps  # noqa: PLC0415
        from matplotlib.colors import ListedColormap, to_rgba  # noqa: PLC0415

        # Marker sizes are point-plot options. Keep their meaning when a caller customizes them.
        custom_sizes = any(
            getattr(options, field) != OperationalDomainPlotOptions.model_fields[field].default
            for field in ("operational_marker_size", "non_operational_marker_size")
        )
        if options.x_log or options.y_log or custom_sizes or data.shape[1] == 0:
            return None

        # A complete Cartesian grid contains every x in its first sample's row and every y in its column.
        # Reject scattered points before allocating a Cartesian product or sorting the whole dataset.
        xs, ys, status = data[:3]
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
        if (x[0], x[-1], y[0], y[-1]) != (xs.min(), xs.max(), ys.min(), ys.max()):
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
        if not np.all((status == 0) | (status == 1)):
            return None
        non_operational = (
            to_rgba(options.non_operational_marker_color, options.non_operational_marker_alpha)
            if options.include_non_operational
            else "none"
        )
        values = np.empty((ny, nx), dtype=float if has_temperature else np.uint8)
        if has_temperature:
            if not np.all(np.isfinite(data[-1, status == 1])):
                return None
            values.flat[cells] = np.where(status == 1, data[-1], np.nan)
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
            cmap=cmap,
            vmin=None if has_temperature else 0,
            vmax=None if has_temperature else 1,
        )

    @staticmethod
    def _generate_plot_figure(
        data: NpFloatArray, plot_options: OperationalDomainPlotOptions, *, has_temperature: bool
    ) -> Figure:
        """Plot sample columns in the user's axis order, followed by any depth and temperature data."""
        import numpy as np  # noqa: PLC0415
        from matplotlib.figure import Figure  # noqa: PLC0415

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

        image = (
            OperationalDomainPlottingService._grid_image(ax, data, plot_options, has_temperature=has_temperature)
            if ax_3d is None
            else None
        )
        if image is None:
            points = OperationalDomainPlottingService._draw_points(
                ax, data, plot_options, has_temperature=has_temperature
            )
        else:
            points = image if has_temperature and np.any(data[2] == 1) else None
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
    def _draw_points(
        ax: Axes, data: NpFloatArray, plot_options: OperationalDomainPlotOptions, *, has_temperature: bool
    ) -> PathCollection | None:
        """Draw individual samples and return the temperature scatter for its Kelvin scale."""
        operational = data[2] == 1
        x_op, y_op = data[0, operational], data[1, operational]
        z_op = data[3, operational] if plot_options.z_param is not None else None
        temperatures = data[-1, operational] if has_temperature else None
        points = None
        if temperatures is not None:
            if temperatures.size:
                size = plot_options.operational_marker_size
                if z_op is None:
                    points = ax.scatter(x_op, y_op, c=temperatures, cmap="viridis", s=size)
                else:
                    points = ax.scatter(x_op, y_op, zs=z_op, c=temperatures, cmap="viridis", s=size)
        elif z_op is not None:
            colors = (
                OperationalDomainPlottingService._calculate_colors(y_op, z_op, plot_options)
                if plot_options.three_d_color_by_coords and z_op.size
                else plot_options.operational_marker_color
            )
            ax.scatter(x_op, y_op, zs=z_op, c=colors, s=plot_options.operational_marker_size, label="Operational")
        else:
            ax.plot(
                x_op,
                y_op,
                "o",
                color=plot_options.operational_marker_color,
                markersize=plot_options.operational_marker_size,
                label="Operational",
            )
        if plot_options.include_non_operational and (z_op is None or has_temperature):
            failed = data[2] == 0
            x_non_op, y_non_op = data[0, failed], data[1, failed]
            if z_op is None:
                ax.plot(
                    x_non_op,
                    y_non_op,
                    "o",
                    color=plot_options.non_operational_marker_color,
                    markersize=plot_options.non_operational_marker_size,
                    alpha=plot_options.non_operational_marker_alpha,
                    label="Non-Operational",
                )
            elif x_non_op.size:
                ax.scatter(
                    x_non_op,
                    y_non_op,
                    zs=data[3, failed],
                    color=plot_options.non_operational_marker_color,
                    s=plot_options.non_operational_marker_size,
                    alpha=plot_options.non_operational_marker_alpha,
                )

        return points
