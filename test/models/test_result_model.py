"""Validate native results carried between simulation and visualization."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mnt.ode.models import OperationalDomainResultModel, SinglePointResult, SweepDimension
from mnt.pyfiction import (
    critical_temperature_domain,
    operational_domain,
    operational_status,
    sidb_simulation_result_100,
    sidb_simulation_result_111,
)


@pytest.mark.parametrize("native", [sidb_simulation_result_100, sidb_simulation_result_111])
def test_native_point_results(native: type) -> None:
    """Keep both successful native results and gaps at their original indices."""
    state = native()
    result = SinglePointResult(
        parameter_point={SweepDimension.MU_MINUS: -0.32},
        results={0: state, 1: None},
        operational_patterns={0: operational_status.OPERATIONAL},
        kink_induced_patterns={1},
        positive_charges_occurred=False,
    )
    assert result.results == {0: state, 1: None}
    assert result.operational_patterns == {0: operational_status.OPERATIONAL}
    assert result.kink_induced_patterns == {1}
    assert result.parameter_point == {SweepDimension.MU_MINUS: -0.32}


@pytest.mark.parametrize("native", [operational_domain, critical_temperature_domain])
def test_native_domain_results(native: type) -> None:
    """Both kinds of native domain reach the plotter intact."""
    domain = native()
    assert OperationalDomainResultModel(op_domain=domain).op_domain is domain


@pytest.mark.parametrize(
    "payload", [{}, {"parameter_point": {"other": 1}}, {"parameter_point": {}, "results": {0: 42}}]
)
def test_invalid_point_results(payload: dict) -> None:
    """Reject missing points, unknown dimensions and invalid native result types."""
    with pytest.raises(ValidationError):
        SinglePointResult.model_validate(payload)
