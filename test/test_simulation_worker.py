"""Exercise the simulation worker's on-disk protocol with a real SiDB gate."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pytest

from mnt.ode import simulation_worker
from mnt.ode.models import ApplicationSettingsModel, BooleanFunction, LayoutModel, SinglePointResult, SweepDimension
from mnt.pyfiction.sidb import sidb_layout


@pytest.mark.parametrize(("mode", "temperature"), [("domain", False), ("domain", True), ("point", False)])
def test_worker_outputs(tmp_path: Path, mode: str, *, temperature: bool) -> None:
    """The child accepts the saved settings and produces results usable by the parent."""
    layout_path = Path(__file__).parent / "resources" / "or_gate.sqd"
    shutil.copyfile(layout_path, tmp_path / "layout.sqd")
    settings = ApplicationSettingsModel()
    settings.gate_function.boolean_function = BooleanFunction.OR
    settings.operational_domain.critical_temperature = temperature
    settings.operational_domain.x_sweep.parameter_range.min_val = 5.9
    settings.operational_domain.x_sweep.parameter_range.max_val = 6.1
    settings.operational_domain.y_sweep.parameter_range.min_val = 3.4
    settings.operational_domain.y_sweep.parameter_range.max_val = 3.6
    (tmp_path / "settings.json").write_text(settings.model_dump_json(), encoding="utf-8")
    point = {SweepDimension.EPSILON_R.value: 6.0, SweepDimension.LAMBDA_TF.value: 3.5}
    (tmp_path / "point.json").write_text(json.dumps(point), encoding="utf-8")

    process = subprocess.run(  # noqa: S603 - Exercise the installed module with fixed test arguments.
        [sys.executable, "-I", "-m", "mnt.ode.simulation_worker", mode],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    if mode == "domain":
        assert "PROGRESS 0 Calculating operational domain..." in process.stdout.splitlines()
        assert "PROGRESS 100 9/9 parameter points" in process.stdout.splitlines()
        with np.load(tmp_path / "domain.npz", allow_pickle=False) as arrays:
            status = arrays["operational status"]
            assert status.shape == (9,)
            assert status.dtype == np.bool_
            assert status.all()
            np.testing.assert_allclose(np.unique(arrays["epsilon_r"]), [5.9, 6.0, 6.1])
            np.testing.assert_allclose(np.unique(arrays["lambda_tf"]), [3.4, 3.5, 3.6])
            assert ("critical temperature" in arrays) == temperature
            if temperature:
                assert arrays["critical temperature"].shape == status.shape
                assert np.all(arrays["critical temperature"] > 0)
    else:
        assert "PROGRESS 100 " in process.stdout
        assert json.loads((tmp_path / "patterns.json").read_text(encoding="utf-8")) == 4
        for index in range(4):
            assert b"<svg" in (tmp_path / f"{index}.svg").read_bytes()


def test_partial_ground_states_keep_their_input_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing ground states leave holes, including following the last available SVG."""
    monkeypatch.chdir(tmp_path)
    pattern = Mock()
    pattern.groundstates.return_value = [Mock()]
    result = SinglePointResult((None, pattern, None), frozenset({1}), frozenset())
    layout = LayoutModel(source_file_path=tmp_path / "layout.sqd", sidb_layout=sidb_layout())
    with patch("mnt.ode.simulation_worker.LayoutVisualizationService.create_charge_distribution_svgs") as render:
        render.return_value = [None, b"<svg/>", None]
        simulation_worker._write_ground_states(layout, result)
        assert render.call_args.kwargs["charge_layouts"] == [None, pattern.groundstates.return_value[0], None]
    assert json.loads((tmp_path / "patterns.json").read_text(encoding="utf-8")) == 3
    assert [p.name for p in tmp_path.glob("*.svg")] == ["1.svg"]


def test_missing_ground_states_report_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty native result reports a failure without publishing an empty manifest."""
    monkeypatch.chdir(tmp_path)
    layout = LayoutModel(source_file_path=tmp_path / "layout.sqd", sidb_layout=sidb_layout())
    result = SinglePointResult((None,), frozenset(), frozenset())
    with (
        patch(
            "mnt.ode.simulation_worker.LayoutVisualizationService.create_charge_distribution_svgs", return_value=[None]
        ),
        pytest.raises(ValueError, match="No charge distributions"),
    ):
        simulation_worker._write_ground_states(layout, result)
    assert not (tmp_path / "patterns.json").exists()


def test_invalid_settings_report_the_field(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An invalid job identifies the setting that needs correction and publishes no result."""
    shutil.copyfile(Path(__file__).parent / "resources" / "or_gate.sqd", tmp_path / "layout.sqd")
    (tmp_path / "settings.json").write_text('{"physical_simulation": {"engine": "unknown"}}', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["simulation_worker", "domain"])

    assert simulation_worker.main() == 1
    assert "Invalid simulation input at physical_simulation.engine:" in capsys.readouterr().err
    assert not (tmp_path / "domain.npz").exists()
