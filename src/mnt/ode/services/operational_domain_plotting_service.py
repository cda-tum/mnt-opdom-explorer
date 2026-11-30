"""Service for generating plots of operational domain results."""

from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, TypeAlias

import matplotlib.colors as mcolors
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from mnt.pyfiction import write_operational_domain, write_operational_domain_params

from ..models import OperationalDomainPlotOptions, OperationalDomainResultModel, SweepDimension

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from matplotlib.axes import Axes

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
        try:
            data = pd.read_csv(io.BytesIO(source) if isinstance(source, bytes) else source)
            columns = OperationalDomainPlottingService._COLUMN_MAP
            x, y = columns[plot_options.x_param], columns[plot_options.y_param]
            z = columns[plot_options.z_param] if plot_options.z_param is not None else None
            required = [x, y, "operational status"]
            if z is not None:
                required.append(z)
            missing = [name for name in required if name not in data.columns]
            if missing:
                msg = f"Required columns missing from data: {', '.join(missing)}"
                raise PlottingError(msg)  # noqa: TRY301
            status = pd.to_numeric(data["operational status"])
            operational, non_operational = data[status == 1], data[status == 0]
            figure, _ = OperationalDomainPlottingService._generate_plot_figure(
                x_op=[operational[x]],
                y_op=[operational[y]],
                z_op=[operational[z]] if z is not None else [],
                x_non_op=[non_operational[x]],
                y_non_op=[non_operational[y]],
                plot_options=plot_options,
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
        y_range = np.ptp(np.abs(y_values))
        z_range = np.ptp(np.abs(z_values))

        y_normalized = (np.abs(y_values) - np.abs(y_values).min()) / y_range if y_range > 0 else np.zeros_like(y_values)
        z_normalized = (np.abs(z_values) - np.abs(z_values).min()) / z_range if z_range > 0 else np.zeros_like(z_values)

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
    def _plot_data(
        ax: Axes,
        x_data: list[pd.Series[float]],
        y_data: list[pd.Series[float]],
        z_data: list[pd.Series[float]] | None,
        log_scale: tuple[bool, bool, bool],
        label: str | None,
        color: str | NpFloatArray,
        marker_size: int,
        alpha: float,
        *,
        color_by_coords: bool = False,
        options: OperationalDomainPlotOptions,
    ) -> None:
        """Plots data points on the given axes.

        Args:
            ax: The Matplotlib Axes object to plot on.
            x_data: List of X-axis data series.
            y_data: List of Y-axis data series.
            z_data: List of Z-axis data series (for 3D).
            log_scale: Tuple indicating log scale for X, Y, Z.
            label: Legend label for the data.
            color: Color for the markers (ignored if color_by_coords is True).
            marker_size: Size of the markers.
            alpha: Alpha transparency for the markers.
            color_by_coords: Whether to color 3D points by coordinates.
            options: Plotting options (needed for _calculate_colors).

        Raises:
            PlottingError: If z_data is provided but ax is not a 3D axis.
        """
        if not x_data or not y_data:
            return

        x_plot_data = np.concatenate(x_data)
        y_plot_data = np.concatenate(y_data)

        if z_data:
            if not hasattr(ax, "scatter"):
                msg = "Z data provided but axes are not 3D."
                raise PlottingError(msg)

            z_plot_data = np.concatenate(z_data)
            plot_colors: str | NpFloatArray = color
            if color_by_coords and z_plot_data.size:
                plot_colors = OperationalDomainPlottingService._calculate_colors(y_plot_data, z_plot_data, options)

            ax.scatter(x_plot_data, y_plot_data, zs=z_plot_data, c=plot_colors, s=marker_size, label=label, alpha=alpha)
            if log_scale[0]:
                ax.set_xscale("log")
            if log_scale[1]:
                ax.set_yscale("log")
            if log_scale[2]:
                ax.set_zscale("log")  # type: ignore[attr-defined]

        else:
            plot_func: Callable[..., Any] = ax.plot
            if log_scale[0] and log_scale[1]:
                plot_func = ax.loglog
            elif log_scale[0]:
                plot_func = ax.semilogx
            elif log_scale[1]:
                plot_func = ax.semilogy

            plot_func(x_plot_data, y_plot_data, "o", color=color, markersize=marker_size, label=label, alpha=alpha)

    @staticmethod
    def _generate_plot_figure(
        x_op: list[pd.Series[float]],
        y_op: list[pd.Series[float]],
        z_op: list[pd.Series[float]],
        x_non_op: list[pd.Series[float]],
        y_non_op: list[pd.Series[float]],
        plot_options: OperationalDomainPlotOptions,
    ) -> tuple[Figure, Axes]:
        """Creates the Matplotlib figure and axes, and plots the data.

        Args:
            x_op: List of operational X-data Series.
            y_op: List of operational Y-data Series.
            z_op: List of operational Z-data Series.
            x_non_op: List of non-operational X-data Series.
            y_non_op: List of non-operational Y-data Series.
            plot_options: Configuration options for the plot.

        Returns:
            A tuple containing the created Matplotlib Figure and Axes objects.
        """
        bg_color = plot_options.background_color
        axes_color = plot_options.axes_color
        label_color = plot_options.label_color
        title_color = plot_options.title_color

        fig = Figure(dpi=plot_options.figure_dpi, facecolor=bg_color)
        is_3d = bool(plot_options.z_param)
        log_scale = (plot_options.x_log, plot_options.y_log, plot_options.z_log)

        ax: Axes
        if is_3d:
            ax = fig.add_subplot(111, projection="3d", facecolor=bg_color)
            if plot_options.z_range:
                ax.set_zlim(plot_options.z_range[0], plot_options.z_range[1])  # type: ignore[attr-defined]
            if plot_options.x_range:
                ax.set_xticks(np.linspace(plot_options.x_range[0], plot_options.x_range[1], 6))
            if plot_options.y_range:
                ax.set_yticks(np.linspace(plot_options.y_range[0], plot_options.y_range[1], 6))  # type: ignore[operator]
            if plot_options.z_range:
                ax.set_zticks(np.linspace(plot_options.z_range[0], plot_options.z_range[1], 6))  # type: ignore[attr-defined]
            if plot_options.z_param is not None:
                ax.set_zlabel(  # type: ignore[attr-defined]
                    OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.z_param, f"{plot_options.z_param}"),
                    rotation=90,
                    color=label_color,
                )
                ax.zaxis.set_rotate_label(False)  # type: ignore[attr-defined]
            ax.view_init(elev=30, azim=45)  # type: ignore[attr-defined]
        else:
            ax = fig.add_subplot(111, facecolor=bg_color)
            if plot_options.x_range:
                ax.set_xticks(np.linspace(plot_options.x_range[0], plot_options.x_range[1], 6))
            if plot_options.y_range:
                ax.set_yticks(np.linspace(plot_options.y_range[0], plot_options.y_range[1], 6))  # type: ignore[operator]

        if plot_options.x_range:
            ax.set_xlim(plot_options.x_range[0], plot_options.x_range[1])
        if plot_options.y_range:
            ax.set_ylim(plot_options.y_range[0], plot_options.y_range[1])

        # Set axes (spines and ticks) color
        for spine in ax.spines.values():
            spine.set_color(axes_color)
        ax.tick_params(colors=axes_color, which="both")
        # For 3D, also set pane colors if needed
        if is_3d:
            ax.xaxis.line.set_color(axes_color)  # type: ignore[attr-defined]
            ax.yaxis.line.set_color(axes_color)  # type: ignore[attr-defined]
            ax.zaxis.line.set_color(axes_color)  # type: ignore[attr-defined]
            ax.xaxis.label.set_color(label_color)
            ax.yaxis.label.set_color(label_color)
            ax.zaxis.label.set_color(label_color)  # type: ignore[attr-defined]
        else:
            ax.xaxis.label.set_color(label_color)
            ax.yaxis.label.set_color(label_color)

        # Set axis labels
        ax.set_xlabel(
            OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.x_param, f"{plot_options.x_param}"),
            color=label_color,
        )
        ax.set_ylabel(
            OperationalDomainPlottingService._LATEX_LABELS.get(plot_options.y_param, f"{plot_options.y_param}"),
            color=label_color,
        )

        # Plot operational data
        OperationalDomainPlottingService._plot_data(
            ax,
            x_op,
            y_op,
            z_op if is_3d else None,
            log_scale,
            label="Operational",
            color=plot_options.operational_marker_color,
            marker_size=plot_options.operational_marker_size,
            alpha=1.0,
            color_by_coords=is_3d and plot_options.three_d_color_by_coords,
            options=plot_options,
        )

        # Plot non-operational data
        if plot_options.include_non_operational and not is_3d:
            OperationalDomainPlottingService._plot_data(
                ax,
                x_non_op,
                y_non_op,
                None,
                log_scale,
                label="Non-Operational",
                color=plot_options.non_operational_marker_color,
                marker_size=plot_options.non_operational_marker_size,
                alpha=plot_options.non_operational_marker_alpha,
                color_by_coords=False,
                options=plot_options,
            )

        if plot_options.show_legend:
            ax.legend(loc="upper left")

        if plot_options.title:
            ax.set_title(plot_options.title, color=title_color)

        return fig, ax
