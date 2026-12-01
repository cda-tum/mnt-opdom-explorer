"""Validate the selected gate function before invoking native SiDB simulators."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mnt.pyfiction import (
    bdl_input_iterator_params,
    bdl_wire_selection,
    detect_bdl_pairs,
    detect_bdl_wires_100,
    detect_bdl_wires_111,
    sidb_100_lattice,
    sidb_technology,
)

from ..models import SettingsToSymbols

if TYPE_CHECKING:
    from mnt.pyfiction import dynamic_truth_table

    from ..models import BooleanFunction, InputSignalEncoding, SiDBLayoutType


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


def input_iterator_params(layout: SiDBLayoutType, encoding: InputSignalEncoding) -> bdl_input_iterator_params:
    """Find one input wire per input BDL pair before constructing a native iterator.

    Returns:
        Iterator parameters shared by the preview, domain search and point simulation.

    Raises:
        ValueError: If independent input wires cannot be detected.
    """
    params = bdl_input_iterator_params()
    params.input_bdl_config = SettingsToSymbols.BDL_ENCODING_MAP[encoding]
    inputs = len(detect_bdl_pairs(layout, sidb_technology.cell_type.INPUT))
    detect_wires = detect_bdl_wires_100 if isinstance(layout, sidb_100_lattice) else detect_bdl_wires_111
    wire_params = params.bdl_wire_params
    if len(detect_wires(layout, wire_params, bdl_wire_selection.INPUT)) != inputs:
        # Compact gates such as the SiQAD OR need fiction's 1.5 nm spacing to separate their input wires.
        wire_params.threshold_bdl_interdistance = 1.5
        wires = len(detect_wires(layout, wire_params, bdl_wire_selection.INPUT))
        if wires != inputs:
            msg = f"Detected {inputs} input BDL pairs but {wires} input wires at 1.5 nm. Each input needs its own wire."
            raise ValueError(msg)
    return params
