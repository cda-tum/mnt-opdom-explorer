"""Validate the selected gate function before invoking native SiDB simulators."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction.sidb import sidb_dot_tag
from mnt.pyfiction.sidb.simulation.logic import bdl_wire_selection, detect_bdl_pairs, detect_bdl_wires

from ..models import SettingsToSymbols

if TYPE_CHECKING:
    from mnt.pyfiction.sidb import sidb_layout
    from mnt.pyfiction.synthesis import dynamic_truth_table

    from ..models import BooleanFunction


def gate_specification(layout: sidb_layout, function: BooleanFunction) -> list[dynamic_truth_table]:
    """Build a single-output truth-table specification for the detected primary pairs.

    Returns:
        The specification accepted by pyfiction's operationality algorithms.

    Raises:
        ValueError: If the primary input or output BDL pairs do not fit the gate.
    """
    target = SettingsToSymbols.BOOLEAN_FUNC_MAP[function]()
    inputs = len(detect_bdl_pairs(layout, sidb_dot_tag.INPUT))
    outputs = len(detect_bdl_pairs(layout, sidb_dot_tag.OUTPUT))
    if inputs != target.num_vars() or outputs != 1:
        msg = (
            f"{function.value} requires {target.num_vars()} input BDL pairs and 1 output BDL pair. "
            f"Detected {inputs} input and {outputs} output pairs."
        )
        raise ValueError(msg)
    return [target]


def input_wire_threshold(layout: sidb_layout) -> float:
    """Find a wire separation that yields one independent wire per input pair.

    Returns:
        The native default separation or the tighter spacing needed by compact gates.

    Raises:
        ValueError: If the input pairs cannot be separated into distinct wires.
    """
    pairs = len(detect_bdl_pairs(layout, sidb_dot_tag.INPUT))
    for threshold in (2.0, 1.5):
        wires = detect_bdl_wires(layout, threshold_bdl_interdistance=threshold, wire_selection=bdl_wire_selection.INPUT)
        if len(wires) == pairs:
            return threshold
    msg = f"Detected {pairs} input BDL pairs but {len(wires)} input wires at 1.5 nm. Each input needs its own wire."
    raise ValueError(msg)
