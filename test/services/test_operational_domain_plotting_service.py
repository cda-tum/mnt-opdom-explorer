"""Exercise native domain export and rendering of the worker's CSV payload."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from mnt.ode.models import OperationalDomainPlotOptions, OperationalDomainResultModel, SweepDimension
from mnt.ode.services import OperationalDomainPlottingService, PlottingError
from mnt.pyfiction import operational_domain, operational_status, parameter_point, sweep_parameter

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


def test_csv_status_and_axes(result: OperationalDomainResultModel, tmp_path: Path) -> None:
    """The serialized worker output retains numeric status tags and named axis order."""
    path = tmp_path / "domain.csv"
    OperationalDomainPlottingService.write_domain_csv(result, path)
    assert set(pd.read_csv(path)["operational status"]) == {0, 1}
    figure = OperationalDomainPlottingService.plot_csv(path.read_bytes(), OperationalDomainPlotOptions())
    operational, non_operational = figure.axes[0].lines
    np.testing.assert_equal(operational.get_xydata(), [[3.0, 2.0]])
    np.testing.assert_equal(non_operational.get_xydata(), [[5.0, 4.0]])


def test_plot_in_process_result(result: OperationalDomainResultModel) -> None:
    """Direct service callers receive the same operational data as the process path."""
    fig = OperationalDomainPlottingService.plot_operational_domain(result, OperationalDomainPlotOptions())
    assert fig is not None
    np.testing.assert_equal(fig.axes[0].lines[0].get_xydata(), [[3.0, 2.0]])


def test_3d_csv() -> None:
    """A 3D CSV is rendered with the selected third dimension."""
    fig = OperationalDomainPlottingService.plot_csv(
        b"mu_minus,epsilon_r,lambda_tf,operational status\n-0.3,3,2,1\n",
        OperationalDomainPlotOptions(z_param=SweepDimension.MU_MINUS),
    )
    assert fig.axes[0].name == "3d"
    assert len(fig.axes[0].collections) == 1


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
