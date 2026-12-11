"""Service for generating plots of operational domain results."""

from __future__ import annotations

import csv
import io
import logging
import tempfile
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, TypeAlias, cast

from mnt.pyfiction import (
    critical_temperature_domain,
    write_critical_temperature_domain,
    write_operational_domain,
    write_operational_domain_params,
)

from ..models import OperationalDomainPlotOptions, OperationalDomainResultModel, SweepDimension

if TYPE_CHECKING:
    from collections.abc import Mapping

    import numpy as np
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from mpl_toolkits.mplot3d.axis3d import Axis

    NpFloatArray: TypeAlias = np.ndarray[Any, np.dtype[np.float64]]

logger = logging.getLogger(__name__)


class PlottingError(Exception):
    """Custom exception for errors during plotting."""


class OperationalDomainPlottingService:
    """Generates Matplotlib plots for operational domain results."""

    _LATEX_LABELS: ClassVar[Mapping[SweepDimension, str]] = {
        SweepDimension.EPSILON_R: r"$\epsilon_r$",
        SweepDimension.LAMBDA_TF: r"$\lambda_{\text{TF}}$ [nm]",
        SweepDimension.MU_MINUS: r"$\mu_{-}$ [eV]",
    }

    _COLUMN_MAP: ClassVar[Mapping[SweepDimension, str]] = {
        SweepDimension.EPSILON_R: "epsilon_r",
        SweepDimension.LAMBDA_TF: "lambda_tf",
        SweepDimension.MU_MINUS: "mu_minus",
    }

    @staticmethod
    def write_domain_csv(result: OperationalDomainResultModel, path: Path) -> None:
        """Write a native result using the numeric status tags consumed by the plotter."""
        params = write_operational_domain_params()
        params.operational_tag = "1"
        params.non_operational_tag = "0"
        if isinstance(result.op_domain, critical_temperature_domain):
            write_critical_temperature_domain(result.op_domain, str(path), params)
        else:
            write_operational_domain(result.op_domain, str(path), params)

    @staticmethod
    def plot_operational_domain(
        op_domain_result: OperationalDomainResultModel,
        plot_options: OperationalDomainPlotOptions,
    ) -> Figure | None:
        """Plot an in-process pyfiction result.

        Returns:
            An unmanaged figure or None if there is no domain.

        Raises:
            PlottingError: If the domain cannot be exported or plotted.
        """
        if op_domain_result.op_domain is None:
            return None
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "domain.csv"
                OperationalDomainPlottingService.write_domain_csv(op_domain_result, path)
                return OperationalDomainPlottingService.plot_csv(path, plot_options)
        except PlottingError:
            raise
        except Exception as exc:
            msg = f"Failed to plot operational domain: {exc}"
            raise PlottingError(msg) from exc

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
            columns = OperationalDomainPlottingService._COLUMN_MAP
            x, y = columns[plot_options.x_param], columns[plot_options.y_param]
            z = columns[plot_options.z_param] if plot_options.z_param is not None else None
            requested = [x, y, "operational status"]
            if z is not None:
                requested.append(z)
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
            operational = data[2] == 1
            show_non_operational = plot_options.include_non_operational and (z is None or has_temperature)
            non_operational = data[2] == 0 if show_non_operational else slice(0, 0)
            figure = OperationalDomainPlottingService._generate_plot_figure(
                data[0, operational],
                data[1, operational],
                data[3, operational] if z is not None else None,
                data[0, non_operational],
                data[1, non_operational],
                data[3, non_operational] if z is not None else None,
                data[-1, operational] if has_temperature else None,
                plot_options,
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
    def _generate_plot_figure(
        x_op: NpFloatArray,
        y_op: NpFloatArray,
        z_op: NpFloatArray | None,
        x_non_op: NpFloatArray,
        y_non_op: NpFloatArray,
        z_non_op: NpFloatArray | None,
        temperatures: NpFloatArray | None,
        plot_options: OperationalDomainPlotOptions,
    ) -> Figure:
        """Creates the Matplotlib figure and axes, and plots the data.

        Args:
            x_op: Operational X coordinates.
            y_op: Operational Y coordinates.
            z_op: Operational Z coordinates for a 3D plot.
            x_non_op: Non-operational X coordinates.
            y_non_op: Non-operational Y coordinates.
            z_non_op: Non-operational Z coordinates for a 3D plot.
            temperatures: Critical temperatures in kelvin at the operational points.
            plot_options: Configuration options for the plot.

        Returns:
            The Matplotlib figure.
        """
        import numpy as np  # noqa: PLC0415
        from matplotlib.figure import Figure  # noqa: PLC0415

        bg_color = plot_options.background_color
        axes_color = plot_options.axes_color
        label_color = plot_options.label_color
        title_color = plot_options.title_color

        fig = Figure(dpi=plot_options.figure_dpi, facecolor=bg_color)
        ax: Axes
        if z_op is not None:
            ax_3d = fig.add_subplot(111, projection="3d", facecolor=bg_color)
            ax = ax_3d
            if plot_options.z_range:
                ax_3d.set_zlim(*plot_options.z_range)
            if plot_options.z_range:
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

        if temperatures is not None:
            if temperatures.size:
                size = plot_options.operational_marker_size
                if z_op is None:
                    points = ax.scatter(x_op, y_op, c=temperatures, cmap="viridis", s=size)
                else:
                    points = ax.scatter(x_op, y_op, zs=z_op, c=temperatures, cmap="viridis", s=size)
                colorbar = fig.colorbar(points, ax=ax)
                colorbar.set_label("Critical temperature (K)", color=label_color)
                colorbar.ax.tick_params(colors=axes_color)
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
        if plot_options.include_non_operational:
            if z_non_op is None:
                ax.plot(
                    x_non_op,
                    y_non_op,
                    "o",
                    color=plot_options.non_operational_marker_color,
                    markersize=plot_options.non_operational_marker_size,
                    alpha=plot_options.non_operational_marker_alpha,
                    label="Non-Operational",
                )
            elif temperatures is not None and z_non_op.size:
                ax.scatter(
                    x_non_op,
                    y_non_op,
                    zs=z_non_op,
                    color=plot_options.non_operational_marker_color,
                    s=plot_options.non_operational_marker_size,
                    alpha=plot_options.non_operational_marker_alpha,
                )

        if plot_options.show_legend and temperatures is None:
            ax.legend(loc="upper left")

        if plot_options.title:
            ax.set_title(plot_options.title, color=title_color)

        return fig
