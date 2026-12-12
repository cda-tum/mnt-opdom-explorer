"""Exercise native domain export and rendering of the worker's CSV payload."""

from __future__ import annotations

import csv
from typing import TYPE_CHECKING
from unittest.mock import patch

import numpy as np
import pytest
from mpl_toolkits.mplot3d import Axes3D

from mnt.ode.models import OperationalDomainPlotOptions, OperationalDomainResultModel, SweepDimension
from mnt.ode.services import OperationalDomainPlottingService, PlottingError
from mnt.pyfiction import (
    critical_temperature_domain,
    operational_domain,
    operational_status,
    parameter_point,
    sweep_parameter,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def result() -> OperationalDomainResultModel:
    """Create a small domain with its physical axes in reversed order.

    Returns:
        A real pyfiction domain with one point of each status.
    """
    domain = operational_domain([sweep_parameter.LAMBDA_TF, sweep_parameter.EPSILON_R])
    domain[parameter_point([2.0, 3.0])] = operational_status.OPERATIONAL
    domain[parameter_point([4.0, 5.0])] = operational_status.NON_OPERATIONAL
    return OperationalDomainResultModel(op_domain=domain)


@pytest.mark.parametrize(
    ("x_scale", "y_scale"), [("linear", "linear"), ("log", "linear"), ("linear", "log"), ("log", "log")]
)
def test_csv_status_and_axes(result: OperationalDomainResultModel, tmp_path: Path, x_scale: str, y_scale: str) -> None:
    """The serialized worker output retains numeric status tags and named axis order."""
    path = tmp_path / "domain.csv"
    OperationalDomainPlottingService.write_domain_csv(result, path)
    with path.open(newline="", encoding="utf-8") as stream:
        assert {row["operational status"] for row in csv.DictReader(stream)} == {"0", "1"}
    options = OperationalDomainPlotOptions(x_log=x_scale == "log", y_log=y_scale == "log", title="OR gate")
    figure = OperationalDomainPlottingService.plot_csv(path.read_bytes(), options)
    ax = figure.axes[0]
    assert (ax.xaxis.get_scale(), ax.yaxis.get_scale()) == (x_scale, y_scale)
    assert ax.get_title() == "OR gate"
    operational, non_operational = ax.lines
    np.testing.assert_equal(operational.get_xydata(), [[3.0, 2.0]])
    np.testing.assert_equal(non_operational.get_xydata(), [[5.0, 4.0]])


def test_csv_with_extra_quoted_column_and_blank_lines() -> None:
    """Select numeric columns by name in UTF-8 exports with optional metadata."""
    data = (
        '\ufeffnote,operational status,lambda_tf,epsilon_r\r\n\r\n"exported, locally",1,"2.75",3.25\r\n\r\n'
    ).encode()
    figure = OperationalDomainPlottingService.plot_csv(data, OperationalDomainPlotOptions())
    np.testing.assert_equal(figure.axes[0].lines[0].get_xydata(), [[3.25, 2.75]])


def test_plot_in_process_result(result: OperationalDomainResultModel) -> None:
    """Direct service callers receive the same operational data as the process path."""
    fig = OperationalDomainPlottingService.plot_operational_domain(result, OperationalDomainPlotOptions())
    assert fig is not None
    np.testing.assert_equal(fig.axes[0].lines[0].get_xydata(), [[3.0, 2.0]])


def test_3d_csv() -> None:
    """A 3D CSV is rendered with the selected third dimension."""
    fig = OperationalDomainPlottingService.plot_csv(
        b"mu_minus,epsilon_r,lambda_tf,operational status\n-0.3,3,2,1\n",
        OperationalDomainPlotOptions(
            x_param=SweepDimension.MU_MINUS,
            y_param=SweepDimension.EPSILON_R,
            z_param=SweepDimension.LAMBDA_TF,
            x_range=(-0.5, -0.1),
            z_range=(1, 4),
            y_log=True,
            z_log=True,
        ),
    )
    ax = fig.axes[0]
    assert isinstance(ax, Axes3D)
    assert len(ax.collections) == 1
    assert ax.yaxis.get_scale() == "log"
    assert ax.get_zaxis().get_scale() == "log"


def test_header_only_csv_retains_3d_axes() -> None:
    """A native domain without samples still uses the selected projection."""
    figure = OperationalDomainPlottingService.plot_csv(
        b"epsilon_r,lambda_tf,mu_minus,operational status\n",
        OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS),
    )
    assert figure.axes[0].name == "3d"
    assert len(figure.axes[0].collections) == 1


@pytest.mark.parametrize("three_d", [False, True])
def test_temperature_domain_plots_kelvin_and_non_operational_points(*, three_d: bool) -> None:
    """The native CSV preserves temperatures, selected axis order and gray non-operational points."""
    dims = [sweep_parameter.LAMBDA_TF, sweep_parameter.EPSILON_R]
    if three_d:
        dims.append(sweep_parameter.MU_MINUS)
    domain = critical_temperature_domain(dims)
    for x, status, kelvin in (
        (2.0, operational_status.OPERATIONAL, 17.5),
        (3.0, operational_status.OPERATIONAL, 22.25),
        (4.0, operational_status.NON_OPERATIONAL, 0.0),
    ):
        coords = [5.0, x, -0.3] if three_d else [5.0, x]
        domain[parameter_point(coords)] = (status, kelvin)
    options = OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS if three_d else None)
    figure = OperationalDomainPlottingService.plot_operational_domain(
        OperationalDomainResultModel(op_domain=domain), options
    )
    assert figure is not None
    ax, colorbar = figure.axes
    assert colorbar.get_ylabel() == "Critical temperature (K)"
    colors = ax.collections[0]
    temperatures = colors.get_array()
    assert temperatures is not None
    assert set(temperatures) == {17.5, 22.25}
    assert colors.get_clim() == (17.5, 22.25)
    if three_d:
        assert len(ax.collections) == 2
    else:
        np.testing.assert_equal(ax.lines[0].get_xydata(), [[4.0, 5.0]])


def test_no_operational_temperatures_omit_color_scale() -> None:
    """An all-non-operational domain shows the failed samples without inventing a Kelvin range."""
    fig = OperationalDomainPlottingService.plot_csv(
        b"epsilon_r,lambda_tf,operational status,critical temperature\n4,5,0,0\n", OperationalDomainPlotOptions()
    )
    assert len(fig.axes) == 1
    np.testing.assert_equal(fig.axes[0].lines[0].get_xydata(), [[4.0, 5.0]])


def test_missing_domain_returns_no_figure() -> None:
    """A missing domain has no plot."""
    result = OperationalDomainResultModel.model_construct(op_domain=None)
    assert OperationalDomainPlottingService.plot_operational_domain(result, OperationalDomainPlotOptions()) is None


def test_export_error(result: OperationalDomainResultModel) -> None:
    """Export errors are surfaced by the direct plotting entry point."""
    with (
        patch(
            "mnt.ode.services.operational_domain_plotting_service.write_operational_domain",
            side_effect=OSError("Disk full"),
        ),
        pytest.raises(PlottingError, match="Disk full"),
    ):
        OperationalDomainPlottingService.plot_operational_domain(result, OperationalDomainPlotOptions())


def test_requested_third_axis_is_absent_from_native_domain(result: OperationalDomainResultModel) -> None:
    """Direct callers receive the missing column diagnostic from the CSV plotter."""
    with pytest.raises(PlottingError, match=r"^Required columns missing from data: mu_minus$"):
        OperationalDomainPlottingService.plot_operational_domain(
            result, OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS)
        )


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "No columns to parse"),
        (b"epsilon_r,operational status\n1,0\n", "Required columns missing from data: lambda_tf"),
        (b"epsilon_r,lambda_tf\n1,2\n", "Required columns missing from data: operational status"),
    ],
)
def test_invalid_csv(data: bytes, message: str) -> None:
    """Invalid payloads surface a plotting error instead of an empty success."""
    with pytest.raises(PlottingError, match=message):
        OperationalDomainPlottingService.plot_csv(data, OperationalDomainPlotOptions())


def test_figure_error() -> None:
    """Artist creation errors reach the GUI as plotting errors."""
    with (
        patch("matplotlib.figure.Figure.add_subplot", side_effect=ValueError("bad figure")),
        pytest.raises(PlottingError, match="bad figure"),
    ):
        OperationalDomainPlottingService.plot_csv(
            b"epsilon_r,lambda_tf,operational status\n3,2,1\n", OperationalDomainPlotOptions()
        )


def test_calculate_colors() -> None:
    """The coordinate gradient produces a valid RGB triple per 3D point."""
    colors = OperationalDomainPlottingService._calculate_colors(
        np.array([1.0, 2.0, 3.0]), np.array([5.0, 5.0, 6.0]), OperationalDomainPlotOptions()
    )
    assert colors.shape == (3, 3)
    assert np.all((colors >= 0) & (colors <= 1))


def test_invalid_gradient_uses_default_endpoints() -> None:
    """One invalid custom color restores both endpoints of the default 3D gradient."""
    colors = OperationalDomainPlottingService._calculate_colors(
        np.array([1.0, 2.0]),
        np.array([2.0, 3.0]),
        OperationalDomainPlotOptions(three_d_color_start="white", three_d_color_end="missing-color"),
    )
    np.testing.assert_allclose(colors, np.array([[128, 26, 153], [255, 0, 0]]) / 255)


@pytest.fixture
def dense_csv() -> bytes:
    """Provide an unordered asymmetric grid with two isolated operational cells.

    Returns:
        A small binary domain with overlapping markers at the default zoom.
    """
    rows = [
        f"{2 + x * 0.01:.2f},{4 + y * 0.02:.2f},{int((x, y) in {(2, 1), (4, 3)})}"
        for x in reversed(range(7))
        for y in range(5)
    ]
    return ("epsilon_r,lambda_tf,operational status\n" + "\n".join(rows)).encode()


@pytest.mark.parametrize("include_failed", [True, False])
def test_dense_domain_preserves_sample_centers(dense_csv: bytes, *, include_failed: bool) -> None:
    """Each native status occupies its own centered cell and retains its requested legend and alpha."""
    options = OperationalDomainPlotOptions(include_non_operational=include_failed, non_operational_marker_alpha=0.3)
    ax = OperationalDomainPlottingService.plot_csv(dense_csv, options).axes[0]
    (image,) = ax.images
    expected = np.zeros((5, 7), dtype=int)
    expected[1, 2] = expected[3, 4] = 1
    np.testing.assert_array_equal(image.get_array(), expected)
    np.testing.assert_allclose(image.get_extent(), [1.995, 2.065, 3.99, 4.09])
    assert (image.origin, image.get_interpolation()) == ("lower", "nearest")
    assert image.get_cmap()(0)[3] == (0.3 if include_failed else 0)
    assert ax.get_legend_handles_labels()[1] == (
        ["Operational", "Non-Operational"] if include_failed else ["Operational"]
    )


@pytest.mark.parametrize("all_failed", [True, False])
def test_dense_temperature_uses_only_operational_kelvin(dense_csv: bytes, *, all_failed: bool) -> None:
    """Unmeasured temperatures remain masked and do not influence the scale."""
    header, *rows = dense_csv.splitlines()
    payload = [header + b",critical temperature"]
    for row in rows:
        coords, status = row.rsplit(b",", 1)
        if all_failed or status == b"0":
            payload.append(coords + b",0,999")
        else:
            payload.append(row + (b",8.5" if coords.startswith(b"2.02,") else b",2.5"))
    fig = OperationalDomainPlottingService.plot_csv(b"\n".join(payload), OperationalDomainPlotOptions())
    (image,) = fig.axes[0].images
    temperatures = np.ma.asarray(image.get_array())
    if all_failed:
        assert temperatures.count() == 0
        assert len(fig.axes) == 1
    else:
        assert temperatures.count() == 2
        assert (temperatures[1, 2], temperatures[3, 4]) == (8.5, 2.5)
        assert image.get_clim() == (2.5, 8.5)
        assert fig.axes[1].get_ylabel() == "Critical temperature (K)"


@pytest.mark.parametrize("variant", ["missing", "duplicate", "uneven", "custom_marker", "log"])
def test_individual_markers_for_nonuniform_or_custom_plots(dense_csv: bytes, variant: str) -> None:
    """Missing or duplicated measurements, unequal spacing, and explicit marker settings stay point plots."""
    if variant == "missing":
        dense_csv = dense_csv.replace(b"2.02,4.04,0\n", b"")
    elif variant == "duplicate":
        dense_csv = dense_csv.replace(b"2.02,4.04,0", b"2.03,4.04,0")
    elif variant == "uneven":
        dense_csv = dense_csv.replace(b"2.02,", b"2.022,")
    options = OperationalDomainPlotOptions(x_log=variant == "log")
    if variant == "custom_marker":
        options.operational_marker_size = 7
    ax = OperationalDomainPlottingService.plot_csv(dense_csv, options).axes[0]
    assert not ax.images
    assert sum(np.size(line.get_xdata()) for line in ax.lines) == len(dense_csv.splitlines()) - 1
