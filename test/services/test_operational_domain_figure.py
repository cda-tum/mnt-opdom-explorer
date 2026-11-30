"""Plot real pyfiction domains with unsorted axes and no operational samples."""

from __future__ import annotations

import matplotlib.pyplot as plt

from mnt.ode.models import OperationalDomainPlotOptions, OperationalDomainResultModel, SweepDimension
from mnt.ode.services import OperationalDomainPlottingService
from mnt.pyfiction import operational_domain, operational_status, parameter_point, sweep_parameter


def test_empty_operational_3d_series_builds_unmanaged_figure() -> None:
    """All-non-operational 3D sweeps produce an empty plot without creating a GUI manager."""
    domain = operational_domain([sweep_parameter.LAMBDA_TF, sweep_parameter.EPSILON_R, sweep_parameter.MU_MINUS])
    domain[parameter_point([2.0, 3.0, -0.3])] = operational_status.NON_OPERATIONAL
    options = OperationalDomainPlotOptions(
        x_param=SweepDimension.LAMBDA_TF, y_param=SweepDimension.EPSILON_R, z_param=SweepDimension.MU_MINUS, x_log=True
    )
    managers = plt.get_fignums()
    fig = OperationalDomainPlottingService.plot_operational_domain(
        OperationalDomainResultModel(op_domain=domain), options
    )
    assert fig is not None
    assert fig.axes[0].get_xscale() == "log"
    assert plt.get_fignums() == managers
