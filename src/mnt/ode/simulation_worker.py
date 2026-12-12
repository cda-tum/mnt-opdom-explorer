"""Run a native simulation in an isolated process using the job directory as its input and output."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from mnt.pyfiction.sidb.io import read_sqd_layout
from mnt.pyfiction.sidb.simulation.logic import operational_status

from .models import ApplicationSettingsModel, LayoutModel, SimulationSweepPointType
from .services import (
    LayoutVisualizationService,
    OperationalDomainPlottingService,
    OperationalDomainService,
    SimulationService,
)

if TYPE_CHECKING:
    from .models import SinglePointResult


def _progress(percent: int, message: str) -> None:
    """Notify the GUI immediately, including when stdout is a pipe."""
    print(f"PROGRESS {percent} {message}", flush=True)  # noqa: T201


def _domain_progress(task: str, done: int, total: int) -> None:
    """Report counts for open-ended searches and percentages for bounded searches."""
    if total:
        _progress(100 * done // total, f"{done}/{total} {task}")
    else:
        _progress(0, f"{done} {task}")


def _write_ground_states(layout: LayoutModel, result: SinglePointResult) -> None:
    """Write one ground-state SVG per available input, preserving empty positions.

    Raises:
        ValueError: If no input has a renderable charge distribution.
    """
    charge_layouts = []
    for pattern in result.results:
        states = pattern.groundstates() if pattern is not None else []
        charge_layouts.append(states[0] if states else None)
    indices = range(len(result.results))
    statuses = [
        operational_status.OPERATIONAL if i in result.operational_patterns else operational_status.NON_OPERATIONAL
        for i in indices
    ]
    kink_statuses = [operational_status.NON_OPERATIONAL if i in result.kink_induced_patterns else None for i in indices]
    svgs = LayoutVisualizationService.create_charge_distribution_svgs(
        original_layout=layout.sidb_layout,
        charge_layouts=charge_layouts,
        operational_statuses=statuses,
        kink_statuses=kink_statuses,
    )
    if not any(svgs):
        msg = "No charge distributions are available for the selected point."
        raise ValueError(msg)
    for index, svg in enumerate(svgs):
        if svg:
            Path(f"{index}.svg").write_bytes(svg)
    Path("patterns.json").write_text(json.dumps(len(svgs)), encoding="utf-8")


def main() -> int:
    """Execute the job in the current directory.

    Returns:
        Zero when the result files are ready, or one when the job failed.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("domain", "point"))
    args = parser.parse_args()
    try:
        layout_path = Path("layout.sqd")
        layout = LayoutModel(source_file_path=layout_path, sidb_layout=read_sqd_layout(str(layout_path)))
        settings = ApplicationSettingsModel.model_validate_json(Path("settings.json").read_bytes())
        if args.mode == "domain":
            _progress(0, "Calculating operational domain...")
            domain = OperationalDomainService.calculate_operational_domain(layout, settings, _domain_progress)
            import numpy as np  # noqa: PLC0415 - Point jobs do not need NumPy.

            np.savez("domain.npz", allow_pickle=False, **OperationalDomainPlottingService.domain_arrays(domain))
        else:
            point: SimulationSweepPointType = TypeAdapter(SimulationSweepPointType).validate_json(
                Path("point.json").read_bytes()
            )
            _progress(0, "Simulating selected point...")
            result = SimulationService.run_simulation_at_point(layout, settings, point, progress_callback=_progress)
            _progress(100, "Generating visualizations for selected point...")
            _write_ground_states(layout, result)
    except ValidationError as exc:
        first = exc.errors(include_url=False)[0]
        field = ".".join(str(part) for part in first["loc"]) or "JSON"
        print(f"Invalid simulation input at {field}: {first['msg']}", file=sys.stderr)  # noqa: T201
        return 1
    except Exception as exc:  # noqa: BLE001 - The process boundary reports native and IO errors to the GUI.
        print(str(exc) or type(exc).__name__, file=sys.stderr, flush=True)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
