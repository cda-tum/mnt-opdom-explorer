"""Exercise native domain export and rendering of the worker's NumPy archive."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING

import numpy as np
import pytest

from mnt.ode.models import OperationalDomainPlotOptions, SweepDimension
from mnt.ode.services import OperationalDomainPlottingService, PlottingError
from mnt.pyfiction.sidb.simulation import parameter_point, sweep_parameter
from mnt.pyfiction.sidb.simulation.logic import (
    critical_temperature_domain,
    operational_domain,
    operational_status,
)

if TYPE_CHECKING:
    from numpy.typing import ArrayLike, NDArray

    Grid = tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.bool_]]


@pytest.fixture
def result() -> operational_domain:
    """Create a small domain with its physical axes in reversed order.

    Returns:
        A real pyfiction domain with one point of each status.
    """
    domain = operational_domain([sweep_parameter.LAMBDA_TF, sweep_parameter.EPSILON_R])
    domain[parameter_point([2.0, 3.0])] = operational_status.OPERATIONAL
    domain[parameter_point([4.0, 5.0])] = operational_status.NON_OPERATIONAL
    return domain


def _archive(**columns: ArrayLike) -> bytes:
    """Return a NumPy archive in the simulation worker's format."""
    buffer = io.BytesIO()
    np.savez(buffer, allow_pickle=False, **columns)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("x_scale", "y_scale"), [("linear", "linear"), ("log", "linear"), ("linear", "log"), ("log", "log")]
)
def test_worker_status_and_axes(result: operational_domain, x_scale: str, y_scale: str) -> None:
    """Even a two-point domain retains its Boolean status mask and named axis order."""
    columns = OperationalDomainPlottingService.domain_arrays(result)
    assert columns["operational status"].dtype == np.bool_
    options = OperationalDomainPlotOptions(x_log=x_scale == "log", y_log=y_scale == "log", title="OR gate")
    plot = OperationalDomainPlottingService.plot_bytes(_archive(**columns), options)
    assert plot.options == options
    np.testing.assert_equal(plot.x[plot.operational], [3.0])
    np.testing.assert_equal(plot.y[plot.operational], [2.0])
    np.testing.assert_equal(plot.x[~plot.operational], [5.0])
    np.testing.assert_equal(plot.y[~plot.operational], [4.0])


def test_plot_in_process_result(result: operational_domain) -> None:
    """Direct service callers receive the same operational data as the process path."""
    plot = OperationalDomainPlottingService.plot_operational_domain(result, OperationalDomainPlotOptions())
    np.testing.assert_equal(plot.x[plot.operational], [3.0])
    np.testing.assert_equal(plot.y[plot.operational], [2.0])


def test_3d_archive() -> None:
    """Render a 3D archive with the selected third dimension."""
    plot = OperationalDomainPlottingService.plot_bytes(
        _archive(mu_minus=[-0.3], epsilon_r=[3.0], lambda_tf=[2.0], **{"operational status": [True]}),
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
    assert plot.options.y_log
    assert plot.options.z_log
    np.testing.assert_equal([plot.x, plot.y, plot.z], [[-0.3], [3.0], [2.0]])


def test_empty_domain_retains_3d_axes() -> None:
    """A native domain without samples still uses the selected projection."""
    plot = OperationalDomainPlottingService.plot_operational_domain(
        operational_domain([sweep_parameter.EPSILON_R, sweep_parameter.LAMBDA_TF, sweep_parameter.MU_MINUS]),
        OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS),
    )
    assert plot.z is not None
    assert not plot.z.size


@pytest.mark.parametrize("three_d", [False, True])
def test_temperature_domain_plots_kelvin_and_non_operational_points(*, three_d: bool) -> None:
    """The native export preserves temperatures, selected axis order and gray non-operational points."""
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
    plot = OperationalDomainPlottingService.plot_operational_domain(domain, options)
    assert plot.kelvin is not None
    assert set(plot.kelvin[plot.operational]) == {17.5, 22.25}
    assert plot.temperature_range == (17.5, 22.25)
    np.testing.assert_equal(plot.x[~plot.operational], [4.0])


def test_no_operational_temperatures_omit_color_scale() -> None:
    """An all-non-operational domain shows the failed samples without inventing a Kelvin range."""
    domain = critical_temperature_domain([sweep_parameter.EPSILON_R, sweep_parameter.LAMBDA_TF])
    domain[parameter_point([4.0, 5.0])] = (operational_status.NON_OPERATIONAL, 0.0)
    plot = OperationalDomainPlottingService.plot_operational_domain(domain, OperationalDomainPlotOptions())
    assert plot.temperature_range is None
    np.testing.assert_equal(plot.x, [4.0])


def test_requested_third_axis_is_absent_from_native_domain(result: operational_domain) -> None:
    """Direct callers receive the missing column diagnostic from the plotter."""
    with pytest.raises(PlottingError, match=r"^Required columns missing from data: mu_minus$"):
        OperationalDomainPlottingService.plot_operational_domain(
            result, OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS)
        )


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "Failed to read operational domain"),
        (_archive(epsilon_r=[1], **{"operational status": [False]}), "Required columns missing from data: lambda_tf"),
        (_archive(epsilon_r=[1], lambda_tf=[2]), "Required columns missing from data: operational status"),
        (_archive(epsilon_r=[1], lambda_tf=[2], **{"operational status": [1]}), "Boolean operational status"),
        (_archive(epsilon_r=["bad"], lambda_tf=[2], **{"operational status": [True]}), "Failed to plot"),
        (_archive(epsilon_r=[1], lambda_tf=[], **{"operational status": [True]}), "aligned sample columns"),
        (
            _archive(epsilon_r=[1], lambda_tf=[2], **{"operational status": [True], "critical temperature": []}),
            "aligned sample columns",
        ),
    ],
)
def test_invalid_archive(data: bytes, message: str) -> None:
    """Invalid payloads surface a plotting error instead of an empty success."""
    with pytest.raises(PlottingError, match=message):
        OperationalDomainPlottingService.plot_bytes(data, OperationalDomainPlotOptions())


@pytest.fixture
def dense_grid() -> Grid:
    """Provide an unordered asymmetric grid with two isolated operational cells.

    Returns:
        Coordinates and a status mask with overlapping markers at the default zoom.
    """
    x, y = np.indices((7, 5)).reshape(2, -1)
    x = 6 - x
    status = ((x == 2) & (y == 1)) | ((x == 4) & (y == 3))
    return (2 + x * 0.01).astype(np.float64), (4 + y * 0.02).astype(np.float64), status


@pytest.mark.parametrize("include_failed", [True, False])
def test_dense_domain_preserves_sample_centers(dense_grid: Grid, *, include_failed: bool) -> None:
    """Each native status occupies its own centered cell with the original axis order."""
    options = OperationalDomainPlotOptions(include_non_operational=include_failed, non_operational_marker_alpha=0.3)
    x, y, status = dense_grid
    payload = _archive(epsilon_r=x, lambda_tf=y, **{"operational status": status})
    plot = OperationalDomainPlottingService.plot_bytes(payload, options)
    assert plot.grid is not None
    expected = np.zeros((5, 7), dtype=bool)
    expected[1, 2] = expected[3, 4] = True
    np.testing.assert_array_equal(plot.operational[plot.grid.rows], expected)
    np.testing.assert_allclose(plot.grid.extent, [1.995, 2.065, 3.99, 4.09])


@pytest.mark.parametrize("all_failed", [True, False])
def test_dense_temperature_uses_only_operational_kelvin(dense_grid: Grid, *, all_failed: bool) -> None:
    """Unmeasured temperatures remain masked and do not influence the scale."""
    x, y, status = dense_grid
    if all_failed:
        status[:] = False
    kelvin = np.where(status, np.where(x < 2.03, 8.5, 2.5), 999)
    payload = _archive(epsilon_r=x, lambda_tf=y, **{"operational status": status, "critical temperature": kelvin})
    plot = OperationalDomainPlottingService.plot_bytes(payload, OperationalDomainPlotOptions())
    assert plot.grid is not None
    if all_failed:
        assert plot.temperature_range is None
    else:
        assert plot.temperature_range == (2.5, 8.5)
        assert plot.kelvin is not None
        values = plot.kelvin[plot.grid.rows]
        assert (values[1, 2], values[3, 4]) == (8.5, 2.5)


@pytest.mark.parametrize("variant", ["missing", "duplicate", "uneven", "custom_marker", "log"])
def test_individual_markers_for_nonuniform_or_custom_plots(dense_grid: Grid, variant: str) -> None:
    """Missing or duplicated measurements, unequal spacing, and explicit marker settings stay point plots."""
    x, y, status = dense_grid
    cell = np.isclose(x, 2.02) & np.isclose(y, 4.04)
    if variant == "missing":
        x, y, status = x[~cell], y[~cell], status[~cell]
    elif variant == "duplicate":
        x[cell] = 2.03
    elif variant == "uneven":
        x[np.isclose(x, 2.02)] = 2.022
    payload = _archive(epsilon_r=x, lambda_tf=y, **{"operational status": status})
    options = OperationalDomainPlotOptions(x_log=variant == "log")
    if variant == "custom_marker":
        options.operational_marker_size = 7
    plot = OperationalDomainPlottingService.plot_bytes(payload, options)
    assert plot.grid is None
    assert plot.x.size == status.size
