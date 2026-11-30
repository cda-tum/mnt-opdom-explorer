"""Validate the selected gate function before invoking native SiDB simulators."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction import detect_bdl_pairs, sidb_technology

from ..models import SettingsToSymbols

if TYPE_CHECKING:
    from mnt.pyfiction import dynamic_truth_table

    from ..models import BooleanFunction, SiDBLayoutType


def gate_specification(layout: SiDBLayoutType, function: BooleanFunction) -> list[dynamic_truth_table]:
    """Build a single-output truth-table specification for the detected primary pairs.

    Returns:
        The specification accepted by pyfiction's operationality algorithms.

    Raises:
        ValueError: If the primary input or output BDL pairs do not fit the gate.
    """
    target = SettingsToSymbols.BOOLEAN_FUNC_MAP[function]()
    inputs = len(detect_bdl_pairs(layout, sidb_technology.cell_type.INPUT))
    outputs = len(detect_bdl_pairs(layout, sidb_technology.cell_type.OUTPUT))
    if inputs != target.num_vars() or outputs != 1:
        msg = (
            f"{function.value} requires {target.num_vars()} input BDL pairs and 1 output BDL pair. "
            f"Detected {inputs} input and {outputs} output pairs."
        )
        raise ValueError(msg)
    return [target]
