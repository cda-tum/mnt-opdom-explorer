"""Validate the serialized sweep coordinates used across the native worker boundary."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from mnt.ode.models import SimulationSweepPointType, SweepDimension


def test_sweep_point_round_trip() -> None:
    """Keep the saved names and units for all three sweep dimensions."""
    adapter = TypeAdapter(SimulationSweepPointType)
    point = {SweepDimension.EPSILON_R: 5.6, SweepDimension.LAMBDA_TF: 5.0, SweepDimension.MU_MINUS: -0.32}
    assert adapter.validate_json(adapter.dump_json(point)) == point


@pytest.mark.parametrize("payload", ['{"unknown": 1}', '{"epsilon_r": "invalid"}'])
def test_invalid_point(payload: str) -> None:
    """Unknown dimensions and invalid parameter values cannot reach the simulator."""
    with pytest.raises(ValidationError):
        TypeAdapter(SimulationSweepPointType).validate_json(payload)
